"""Market and portfolio performance analysis module."""

from datetime import datetime
from typing import Dict, List, Optional
from src.data_fetcher import TickerPerformance


class ReportAnalyzer:
    """Analyzes raw ticker data and prepares structured statistics for the report."""

    @staticmethod
    def format_pct(val: Optional[float], include_sign: bool = True) -> str:
        if val is None:
            return "N/A"
        prefix = "+" if (val > 0 and include_sign) else ""
        return f"{prefix}{val:.2f}%"

    @staticmethod
    def format_currency(val: Optional[float], currency: str = "USD") -> str:
        if val is None or val == 0:
            return "N/A"
        sym = "$" if currency in ("USD", "CAD") else ("€" if currency == "EUR" else f"{currency} ")
        return f"{sym}{val:,.2f}"

    @staticmethod
    def get_color_class(val: Optional[float]) -> str:
        if val is None:
            return "muted"
        if val > 0.001:
            return "positive"
        if val < -0.001:
            return "negative"
        return "neutral"

    def analyze(self, raw_data: Dict[str, any]) -> Dict[str, any]:
        """Aggregate, sort, and group performance metrics for reporting."""
        benchmark: TickerPerformance = raw_data["benchmark"]
        secondary_benchmarks: List[TickerPerformance] = raw_data.get("secondary_benchmarks", [])
        tickers: List[TickerPerformance] = raw_data["tickers"]
        fetched_at: datetime = raw_data.get("fetched_at", datetime.now())

        valid_tickers = [t for t in tickers if t.is_valid and t.change_1d_pct is not None]

        # Sorted lists for leaders/laggards (by 1-Day change)
        sorted_by_1d = sorted(valid_tickers, key=lambda t: t.change_1d_pct, reverse=True)
        top_1d_gainer = sorted_by_1d[0] if sorted_by_1d and sorted_by_1d[0].change_1d_pct > 0 else None
        top_1d_loser = sorted_by_1d[-1] if sorted_by_1d and sorted_by_1d[-1].change_1d_pct < 0 else None

        # Sorted lists for 1-Week change
        valid_1w_tickers = [t for t in tickers if t.is_valid and t.change_1w_pct is not None]
        sorted_by_1w = sorted(valid_1w_tickers, key=lambda t: t.change_1w_pct, reverse=True)
        top_1w_gainer = sorted_by_1w[0] if sorted_by_1w and sorted_by_1w[0].change_1w_pct > 0 else None
        top_1w_loser = sorted_by_1w[-1] if sorted_by_1w and sorted_by_1w[-1].change_1w_pct < 0 else None

        # Watchlist average 1D return
        avg_1d = (
            sum(t.change_1d_pct for t in valid_tickers) / len(valid_tickers)
            if valid_tickers
            else 0.0
        )
        benchmark_1d = benchmark.change_1d_pct if benchmark.is_valid else 0.0
        outperformance_1d = avg_1d - (benchmark_1d or 0.0)

        # Watchlist average 1W return
        avg_1w = (
            sum(t.change_1w_pct for t in valid_1w_tickers) / len(valid_1w_tickers)
            if valid_1w_tickers
            else 0.0
        )
        benchmark_1w = benchmark.change_1w_pct if benchmark.is_valid else 0.0
        outperformance_1w = avg_1w - (benchmark_1w or 0.0)

        # Categorized breakdown
        categories: Dict[str, List[dict]] = {}
        for t in tickers:
            cat = t.category or "General"
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(self._format_ticker_row(t))

        formatted_tickers = [self._format_ticker_row(t) for t in tickers]
        formatted_benchmarks = [self._format_ticker_row(benchmark)] + [
            self._format_ticker_row(sb) for sb in secondary_benchmarks if sb.is_valid
        ]

        return {
            "report_date": fetched_at.strftime("%B %d, %Y"),
            "report_time": fetched_at.strftime("%H:%M UTC"),
            "total_tracked": len(tickers),
            "valid_tracked": len(valid_tickers),
            "benchmark": self._format_ticker_row(benchmark),
            "benchmarks": formatted_benchmarks,
            "tickers": formatted_tickers,
            "categories": categories,
            "watchlist_avg_1d_pct": avg_1d,
            "watchlist_avg_1d_str": self.format_pct(avg_1d),
            "watchlist_avg_1d_class": self.get_color_class(avg_1d),
            "outperformance_1d_pct": outperformance_1d,
            "outperformance_1d_str": self.format_pct(outperformance_1d),
            "outperformance_1d_class": self.get_color_class(outperformance_1d),
            "watchlist_avg_1w_pct": avg_1w,
            "watchlist_avg_1w_str": self.format_pct(avg_1w),
            "watchlist_avg_1w_class": self.get_color_class(avg_1w),
            "outperformance_1w_pct": outperformance_1w,
            "outperformance_1w_str": self.format_pct(outperformance_1w),
            "outperformance_1w_class": self.get_color_class(outperformance_1w),
            "top_1d_gainer": self._format_ticker_row(top_1d_gainer) if top_1d_gainer else None,
            "top_1d_loser": self._format_ticker_row(top_1d_loser) if top_1d_loser else None,
            "top_1w_gainer": self._format_ticker_row(top_1w_gainer) if top_1w_gainer else None,
            "top_1w_loser": self._format_ticker_row(top_1w_loser) if top_1w_loser else None,
        }

    def _format_ticker_row(self, t: Optional[TickerPerformance]) -> Optional[dict]:
        if not t:
            return None
        return {
            "symbol": t.symbol,
            "name": t.name,
            "category": t.category,
            "notes": t.notes,
            "currency": t.currency,
            "current_price": t.current_price,
            "current_price_str": self.format_currency(t.current_price, t.currency),
            "change_1d_pct": t.change_1d_pct,
            "change_1d_str": self.format_pct(t.change_1d_pct),
            "change_1d_class": self.get_color_class(t.change_1d_pct),
            "change_1w_pct": t.change_1w_pct,
            "change_1w_str": self.format_pct(t.change_1w_pct),
            "change_1w_class": self.get_color_class(t.change_1w_pct),
            "change_1m_pct": t.change_1m_pct,
            "change_1m_str": self.format_pct(t.change_1m_pct),
            "change_1m_class": self.get_color_class(t.change_1m_pct),
            "change_3m_pct": t.change_3m_pct,
            "change_3m_str": self.format_pct(t.change_3m_pct),
            "change_3m_class": self.get_color_class(t.change_3m_pct),
            "change_ytd_pct": t.change_ytd_pct,
            "change_ytd_str": self.format_pct(t.change_ytd_pct),
            "change_ytd_class": self.get_color_class(t.change_ytd_pct),
            "week_52_high": t.week_52_high,
            "week_52_high_str": self.format_currency(t.week_52_high, t.currency),
            "week_52_low": t.week_52_low,
            "week_52_low_str": self.format_currency(t.week_52_low, t.currency),
            "is_valid": t.is_valid,
            "error": t.error,
        }
