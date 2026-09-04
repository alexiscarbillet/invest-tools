"""Historical dividend yield extraction using Yahoo Finance."""

import logging
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

import pandas as pd
import yfinance as yf

from src.data_fetcher import YahooDataFetcher

logger = logging.getLogger(__name__)


@dataclass
class DividendTickerHistory:
    symbol: str
    name: str
    category: str
    notes: str
    currency: str
    years: List[int]
    annual_dividends: Dict[int, Optional[float]] = field(default_factory=dict)
    annual_yields: Dict[int, Optional[float]] = field(default_factory=dict)
    current_price: Optional[float] = None
    error: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        return self.error is None and self.current_price is not None


class DividendFetcher:
    """Fetches five calendar years of dividend payments and yield estimates."""

    def __init__(self, years: int = 5):
        if years < 1:
            raise ValueError("years must be at least 1")
        self.years = years

    def fetch_ticker_dividends(
        self, symbol: str, category: str = "", notes: str = "", display_name: str = ""
    ) -> DividendTickerHistory:
        clean_symbol = YahooDataFetcher.normalize_symbol(symbol)
        end_year = date.today().year
        years = list(range(end_year - self.years + 1, end_year + 1))
        result = DividendTickerHistory(
            symbol=symbol,
            name=display_name or symbol,
            category=category,
            notes=notes,
            currency="USD",
            years=years,
            annual_dividends={year: None for year in years},
            annual_yields={year: None for year in years},
        )

        try:
            ticker = yf.Ticker(clean_symbol)
            history = ticker.history(period="6y", interval="1d", auto_adjust=False)
            if history is None or history.empty or "Close" not in history:
                raise ValueError("No price history returned")

            info = getattr(ticker, "fast_info", None) or {}
            result.currency = getattr(info, "currency", "USD") or "USD"
            result.current_price = self._latest_price(history)

            dividends = ticker.dividends
            if dividends is None or dividends.empty:
                return result

            dividend_series = pd.Series(dividends).dropna()
            dividend_series.index = pd.to_datetime(dividend_series.index).tz_localize(None)
            for year in years:
                payments = dividend_series[dividend_series.index.year == year]
                if payments.empty:
                    result.annual_dividends[year] = 0.0
                    continue

                total = float(payments.sum())
                result.annual_dividends[year] = total
                price = self._year_end_price(history, year)
                if price and price > 0:
                    result.annual_yields[year] = (total / price) * 100.0

            return result
        except Exception as exc:
            logger.warning("Failed to fetch dividends for %s: %s", symbol, exc)
            result.error = str(exc)
            return result

    @staticmethod
    def _latest_price(history: pd.DataFrame) -> Optional[float]:
        closes = history["Close"].dropna()
        return float(closes.iloc[-1]) if not closes.empty else None

    @staticmethod
    def _year_end_price(history: pd.DataFrame, year: int) -> Optional[float]:
        year_history = history[history.index.year == year]
        closes = year_history["Close"].dropna()
        return float(closes.iloc[-1]) if not closes.empty else None

    def fetch_all(self, watchlist_config: dict) -> dict:
        tickers = watchlist_config.get("tickers", [])
        histories = [
            self.fetch_ticker_dividends(
                ticker.get("symbol", ""),
                category=ticker.get("category", ""),
                notes=ticker.get("notes", ""),
                display_name=ticker.get("name", ""),
            )
            for ticker in tickers
            if ticker.get("symbol")
        ]
        return {
            "report_date": date.today().isoformat(),
            "years": list(range(date.today().year - self.years + 1, date.today().year + 1)),
            "tickers": histories,
            "total_tickers": len(histories),
            "valid_tickers_count": sum(item.is_valid for item in histories),
        }