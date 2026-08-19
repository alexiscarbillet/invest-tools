"""Market data extraction module using Yahoo Finance (yfinance)."""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional
import yfinance as yf
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class TickerPerformance:
    symbol: str
    name: str
    category: str
    notes: str
    currency: str
    current_price: float
    change_1d_pct: Optional[float]
    change_1w_pct: Optional[float]
    change_1m_pct: Optional[float]
    change_3m_pct: Optional[float]
    change_ytd_pct: Optional[float]
    week_52_high: Optional[float]
    week_52_low: Optional[float]
    volume: Optional[int]
    error: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        return self.error is None and self.current_price > 0


class YahooDataFetcher:
    """Extracts historical stock market data and computes multi-period performance."""

    def __init__(self):
        pass

    @staticmethod
    def normalize_symbol(symbol: str) -> str:
        """Normalize ticker symbols to Yahoo Finance compatible format."""
        s = symbol.strip().upper()
        # Handle dot notations for Canadian share classes (e.g. BBD.A -> BBD-A.TO, HPS.A -> HPS-A.TO)
        if s == "BBD.A":
            return "BBD-A.TO"
        if s == "HPS.A":
            return "HPS-A.TO"
        if s == "PNG":
            return "PNG.V"
        if s == "NA":
            return "NA.TO"
        # Convert any other '.A' or '.B' suffix if not ending in .TO
        if s.endswith(".A") and not s.endswith(".TO"):
            return f"{s[:-2]}-A.TO"
        if s.endswith(".B") and not s.endswith(".TO"):
            return f"{s[:-2]}-B.TO"
        return s

    def fetch_ticker_data(
        self, symbol: str, category: str = "", notes: str = "", display_name: str = ""
    ) -> TickerPerformance:
        """Fetch historical data for a single ticker and compute return metrics."""
        clean_symbol = self.normalize_symbol(symbol)
        try:
            ticker_obj = yf.Ticker(clean_symbol)
            
            # Fetch 1 year of daily history to compute 1W, 1M, 3M, YTD
            history = ticker_obj.history(period="1y", interval="1d", auto_adjust=True)
            
            # If empty and symbol had a fallback, try original symbol as backup
            if (history.empty or len(history) < 2) and clean_symbol != symbol.upper():
                clean_symbol = symbol.upper()
                ticker_obj = yf.Ticker(clean_symbol)
                history = ticker_obj.history(period="1y", interval="1d", auto_adjust=True)

            
            if history.empty or len(history) < 2:
                logger.warning("No price history returned for symbol %s", symbol)
                return TickerPerformance(
                    symbol=symbol,
                    name=display_name or symbol,
                    category=category,
                    notes=notes,
                    currency="USD",
                    current_price=0.0,
                    change_1d_pct=None,
                    change_1w_pct=None,
                    change_1m_pct=None,
                    change_3m_pct=None,
                    change_ytd_pct=None,
                    week_52_high=None,
                    week_52_low=None,
                    volume=None,
                    error="No price history returned",
                )

            # Metadata
            info = {}
            try:
                info = ticker_obj.fast_info or {}
            except Exception:
                pass

            company_name = (
                display_name
                or (getattr(info, "currency", None) and getattr(ticker_obj, "info", {}).get("shortName"))
                or symbol
            )
            currency = getattr(info, "currency", "USD") or "USD"

            # Prices series (Close)
            closes = history["Close"].dropna()
            current_price = float(closes.iloc[-1])
            latest_volume = int(history["Volume"].iloc[-1]) if "Volume" in history else None

            # Calculate Percentage Returns
            # 1 Day (Yesterday's close to today's close)
            change_1d = self._calculate_pct_change(closes, lookback_days=1)

            # 1 Week (~5 trading days ago)
            change_1w = self._calculate_pct_change(closes, lookback_days=5)

            # 1 Month (~21 trading days ago)
            change_1m = self._calculate_pct_change(closes, lookback_days=21)

            # 3 Months / Trimester (~63 trading days ago)
            change_3m = self._calculate_pct_change(closes, lookback_days=63)

            # YTD (from first trading day of the current calendar year)
            change_ytd = self._calculate_ytd_pct_change(history["Close"])

            # 52-week High/Low
            high_52w = float(history["High"].max()) if "High" in history else None
            low_52w = float(history["Low"].min()) if "Low" in history else None

            return TickerPerformance(
                symbol=symbol,
                name=company_name,
                category=category,
                notes=notes,
                currency=currency,
                current_price=current_price,
                change_1d_pct=change_1d,
                change_1w_pct=change_1w,
                change_1m_pct=change_1m,
                change_3m_pct=change_3m,
                change_ytd_pct=change_ytd,
                week_52_high=high_52w,
                week_52_low=low_52w,
                volume=latest_volume,
            )

        except Exception as exc:
            logger.error("Failed to fetch data for %s: %s", symbol, exc)
            return TickerPerformance(
                symbol=symbol,
                name=display_name or symbol,
                category=category,
                notes=notes,
                currency="USD",
                current_price=0.0,
                change_1d_pct=None,
                change_1w_pct=None,
                change_1m_pct=None,
                change_3m_pct=None,
                change_ytd_pct=None,
                week_52_high=None,
                week_52_low=None,
                volume=None,
                error=str(exc),
            )

    def fetch_all(self, watchlist_config: dict) -> Dict[str, any]:
        """Fetch data for benchmark and all tickers in the watchlist."""
        benchmark_info = watchlist_config.get("benchmark", {"symbol": "^GSPC", "name": "S&P 500"})
        if isinstance(benchmark_info, str):
            benchmark_symbol = benchmark_info
            benchmark_name = "S&P 500" if benchmark_symbol == "^GSPC" else benchmark_symbol
        else:
            benchmark_symbol = benchmark_info.get("symbol", "^GSPC")
            benchmark_name = benchmark_info.get("name", benchmark_symbol)

        logger.info("Fetching benchmark data: %s", benchmark_symbol)
        benchmark_perf = self.fetch_ticker_data(
            symbol=benchmark_symbol,
            category="Benchmark",
            display_name=benchmark_name,
        )

        tickers_data: List[TickerPerformance] = []
        raw_tickers = watchlist_config.get("tickers", [])

        for item in raw_tickers:
            if isinstance(item, str):
                sym = item
                cat = "General"
                notes = ""
                name = sym
            else:
                sym = item.get("symbol")
                cat = item.get("category", "General")
                notes = item.get("notes", "")
                name = item.get("name", sym)

            if not sym:
                continue

            logger.info("Fetching data for %s...", sym)
            perf = self.fetch_ticker_data(
                symbol=sym, category=cat, notes=notes, display_name=name
            )
            tickers_data.append(perf)

        # Secondary benchmarks if any
        secondary_benchmarks = []
        for sec in watchlist_config.get("secondary_benchmarks", []):
            sec_sym = sec if isinstance(sec, str) else sec.get("symbol")
            sec_name = sec if isinstance(sec, str) else sec.get("name", sec_sym)
            if sec_sym:
                secondary_benchmarks.append(
                    self.fetch_ticker_data(
                        symbol=sec_sym, category="Benchmark", display_name=sec_name
                    )
                )

        return {
            "benchmark": benchmark_perf,
            "secondary_benchmarks": secondary_benchmarks,
            "tickers": tickers_data,
            "fetched_at": datetime.now(),
        }

    @staticmethod
    def _calculate_pct_change(closes: pd.Series, lookback_days: int) -> Optional[float]:
        """Calculate percentage change from `lookback_days` ago to latest close."""
        if len(closes) < 2:
            return None
        
        idx = max(0, len(closes) - 1 - lookback_days)
        past_price = float(closes.iloc[idx])
        current_price = float(closes.iloc[-1])
        
        if past_price <= 0:
            return None
        return ((current_price - past_price) / past_price) * 100.0

    @staticmethod
    def _calculate_ytd_pct_change(closes: pd.Series) -> Optional[float]:
        """Calculate Year-To-Date return from the first available trading day of the current year."""
        if closes.empty:
            return None
        
        current_year = datetime.now().year
        # Handle timezone-aware or naive datetime index
        year_series = closes.index.year
        ytd_closes = closes[year_series == current_year]
        
        if ytd_closes.empty:
            # Fallback to earliest available in 1y history
            start_price = float(closes.iloc[0])
        else:
            start_price = float(ytd_closes.iloc[0])
            
        current_price = float(closes.iloc[-1])
        if start_price <= 0:
            return None
        return ((current_price - start_price) / start_price) * 100.0
