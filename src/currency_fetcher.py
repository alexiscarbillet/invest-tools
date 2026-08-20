"""Currency exchange rate fetcher and matrix computation module using Yahoo Finance."""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

SUPPORTED_CURRENCIES = ["EUR", "CAD", "USD"]


@dataclass
class ForexPairData:
    base: str
    target: str
    symbol: str
    spot_rate: float
    change_1d_pct: Optional[float]
    change_1w_pct: Optional[float]
    change_1m_pct: Optional[float]
    change_ytd_pct: Optional[float]
    week_52_high: Optional[float]
    week_52_low: Optional[float]
    error: Optional[str] = None

    @property
    def pair_name(self) -> str:
        return f"{self.base}/{self.target}"


class CurrencyFetcher:
    """Fetches real-time and historical forex rates from Yahoo Finance and builds conversion matrices."""

    def __init__(self, currencies: Optional[List[str]] = None):
        self.currencies = [c.upper() for c in (currencies or SUPPORTED_CURRENCIES)]

    def fetch_matrix_data(self) -> Dict[str, any]:
        """Fetch all currency pairs and construct a full N x N exchange matrix."""
        pairs_data: Dict[Tuple[str, str], ForexPairData] = {}
        fetched_at = datetime.now()

        # Iterate through all directional pairs (e.g. EUR->USD, EUR->CAD, USD->CAD, etc.)
        for base in self.currencies:
            for target in self.currencies:
                if base == target:
                    # Identity (1.0 rate)
                    pairs_data[(base, target)] = ForexPairData(
                        base=base,
                        target=target,
                        symbol=f"{base}{target}=X",
                        spot_rate=1.0,
                        change_1d_pct=0.0,
                        change_1w_pct=0.0,
                        change_1m_pct=0.0,
                        change_ytd_pct=0.0,
                        week_52_high=1.0,
                        week_52_low=1.0,
                    )
                else:
                    pair_info = self._fetch_pair(base, target)
                    pairs_data[(base, target)] = pair_info

        # Build matrix representation
        matrix_rows = []
        for base in self.currencies:
            row_entries = []
            for target in self.currencies:
                pair = pairs_data[(base, target)]
                row_entries.append({
                    "target": target,
                    "rate": pair.spot_rate,
                    "rate_str": f"{pair.spot_rate:.4f}" if pair.spot_rate else "N/A",
                    "change_1d_pct": pair.change_1d_pct,
                    "change_1d_str": self._format_pct(pair.change_1d_pct),
                    "change_1d_class": self._get_color_class(pair.change_1d_pct),
                    "change_1w_pct": pair.change_1w_pct,
                    "change_1w_str": self._format_pct(pair.change_1w_pct),
                    "change_1w_class": self._get_color_class(pair.change_1w_pct),
                })
            matrix_rows.append({
                "base": base,
                "targets": row_entries,
            })

        # Key highlighted pairs
        highlighted_pairs = [
            pairs_data.get(("EUR", "USD")),
            pairs_data.get(("EUR", "CAD")),
            pairs_data.get(("USD", "CAD")),
            pairs_data.get(("CAD", "USD")),
            pairs_data.get(("CAD", "EUR")),
            pairs_data.get(("USD", "EUR")),
        ]
        highlighted_pairs = [p for p in highlighted_pairs if p is not None]

        # Quick conversion reference table ($10, $50, $100, $500, $1,000, $5,000)
        conversion_amounts = [10, 50, 100, 500, 1000, 5000]
        quick_conversions = []
        for amt in conversion_amounts:
            quick_conversions.append({
                "amount": amt,
                "eur_to_usd": amt * pairs_data[("EUR", "USD")].spot_rate if ("EUR", "USD") in pairs_data else 0,
                "eur_to_cad": amt * pairs_data[("EUR", "CAD")].spot_rate if ("EUR", "CAD") in pairs_data else 0,
                "usd_to_eur": amt * pairs_data[("USD", "EUR")].spot_rate if ("USD", "EUR") in pairs_data else 0,
                "usd_to_cad": amt * pairs_data[("USD", "CAD")].spot_rate if ("USD", "CAD") in pairs_data else 0,
                "cad_to_eur": amt * pairs_data[("CAD", "EUR")].spot_rate if ("CAD", "EUR") in pairs_data else 0,
                "cad_to_usd": amt * pairs_data[("CAD", "USD")].spot_rate if ("CAD", "USD") in pairs_data else 0,
            })

        return {
            "report_date": fetched_at.strftime("%B %d, %Y"),
            "report_time": fetched_at.strftime("%H:%M UTC"),
            "currencies": self.currencies,
            "matrix_rows": matrix_rows,
            "pairs_data": pairs_data,
            "highlighted_pairs": highlighted_pairs,
            "quick_conversions": quick_conversions,
        }

    def _fetch_pair(self, base: str, target: str) -> ForexPairData:
        """Fetch historical and spot FX data from Yahoo Finance."""
        symbol = f"{base}{target}=X"
        try:
            ticker = yf.Ticker(symbol)
            history = ticker.history(period="1y", interval="1d", auto_adjust=True)

            # If direct symbol returned empty, try inverse pair (target/base) and invert
            if history.empty or len(history) < 2:
                inverse_symbol = f"{target}{base}=X"
                inv_ticker = yf.Ticker(inverse_symbol)
                inv_history = inv_ticker.history(period="1y", interval="1d", auto_adjust=True)
                
                if not inv_history.empty and len(inv_history) >= 2:
                    closes = 1.0 / inv_history["Close"].dropna()
                    highs = 1.0 / inv_history["Low"].dropna()
                    lows = 1.0 / inv_history["High"].dropna()
                    return self._process_closes(base, target, symbol, closes, highs, lows)

                logger.warning("No forex history for %s", symbol)
                return ForexPairData(
                    base=base, target=target, symbol=symbol, spot_rate=0.0,
                    change_1d_pct=None, change_1w_pct=None, change_1m_pct=None,
                    change_ytd_pct=None, week_52_high=None, week_52_low=None,
                    error="No price data returned",
                )

            closes = history["Close"].dropna()
            highs = history["High"].dropna() if "High" in history else closes
            lows = history["Low"].dropna() if "Low" in history else closes

            return self._process_closes(base, target, symbol, closes, highs, lows)

        except Exception as exc:
            logger.error("Error fetching pair %s: %s", symbol, exc)
            return ForexPairData(
                base=base, target=target, symbol=symbol, spot_rate=0.0,
                change_1d_pct=None, change_1w_pct=None, change_1m_pct=None,
                change_ytd_pct=None, week_52_high=None, week_52_low=None,
                error=str(exc),
            )

    def _process_closes(
        self, base: str, target: str, symbol: str, closes: pd.Series, highs: pd.Series, lows: pd.Series
    ) -> ForexPairData:
        current_rate = float(closes.iloc[-1])
        change_1d = self._calc_pct_change(closes, lookback_days=1)
        change_1w = self._calc_pct_change(closes, lookback_days=5)
        change_1m = self._calc_pct_change(closes, lookback_days=21)
        change_ytd = self._calc_ytd_pct(closes)
        high_52w = float(highs.max()) if not highs.empty else current_rate
        low_52w = float(lows.min()) if not lows.empty else current_rate

        return ForexPairData(
            base=base,
            target=target,
            symbol=symbol,
            spot_rate=current_rate,
            change_1d_pct=change_1d,
            change_1w_pct=change_1w,
            change_1m_pct=change_1m,
            change_ytd_pct=change_ytd,
            week_52_high=high_52w,
            week_52_low=low_52w,
        )

    @staticmethod
    def _calc_pct_change(closes: pd.Series, lookback_days: int) -> Optional[float]:
        if len(closes) < 2:
            return None
        idx = max(0, len(closes) - 1 - lookback_days)
        past_val = float(closes.iloc[idx])
        curr_val = float(closes.iloc[-1])
        if past_val <= 0:
            return None
        return ((curr_val - past_val) / past_val) * 100.0

    @staticmethod
    def _calc_ytd_pct(closes: pd.Series) -> Optional[float]:
        if closes.empty:
            return None
        current_year = datetime.now().year
        ytd_series = closes[closes.index.year == current_year]
        if ytd_series.empty:
            start_val = float(closes.iloc[0])
        else:
            start_val = float(ytd_series.iloc[0])
        curr_val = float(closes.iloc[-1])
        if start_val <= 0:
            return None
        return ((curr_val - start_val) / start_val) * 100.0

    @staticmethod
    def _format_pct(val: Optional[float]) -> str:
        if val is None:
            return "N/A"
        prefix = "+" if val > 0 else ""
        return f"{prefix}{val:.2f}%"

    @staticmethod
    def _get_color_class(val: Optional[float]) -> str:
        if val is None:
            return "muted"
        if val > 0.001:
            return "positive"
        if val < -0.001:
            return "negative"
        return "neutral"
