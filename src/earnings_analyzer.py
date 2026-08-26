"""Quarterly Earnings Performance Analyzer."""

import logging
from typing import Dict, List, Any
from src.earnings_fetcher import TickerEarningsHistory

logger = logging.getLogger(__name__)


class QuarterlyEarningsAnalyzer:
    """Processes and aggregates 5-quarter earnings history data across the watchlist."""

    def __init__(self):
        pass

    def analyze(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Aggregate 5-quarter earnings history into structured category groups and summary metrics."""
        tickers: List[TickerEarningsHistory] = raw_data.get("tickers", [])
        num_quarters = raw_data.get("num_quarters", 5)

        valid_tickers = [t for t in tickers if t.is_valid]
        error_tickers = [t for t in tickers if not t.is_valid]

        # Standardize set of quarter labels across all valid tickers (from most recent to oldest)
        quarter_labels = []
        for t in valid_tickers:
            for q in t.quarters:
                if q.quarter_label not in quarter_labels:
                    quarter_labels.append(q.quarter_label)
            if len(quarter_labels) >= num_quarters:
                break
        quarter_labels = quarter_labels[:num_quarters]

        # Group by Category
        categories_dict: Dict[str, List[TickerEarningsHistory]] = {}
        for t in tickers:
            cat = t.category or "General"
            if cat not in categories_dict:
                categories_dict[cat] = []
            categories_dict[cat].append(t)

        categories_summary = []
        for cat_name, cat_tickers in categories_dict.items():
            valid_cat = [t for t in cat_tickers if t.is_valid]
            top_growth_ticker = None
            if valid_cat:
                with_growth = [t for t in valid_cat if t.revenue_growth_5q_pct is not None]
                if with_growth:
                    top_growth_ticker = max(with_growth, key=lambda x: x.revenue_growth_5q_pct)

            categories_summary.append({
                "name": cat_name,
                "tickers": cat_tickers,
                "valid_count": len(valid_cat),
                "total_count": len(cat_tickers),
                "top_growth_ticker": top_growth_ticker,
            })

        # Top 5-Quarter Growth Performers
        tickers_with_5q_growth = [t for t in valid_tickers if t.revenue_growth_5q_pct is not None]
        top_growth_leaders = sorted(tickers_with_5q_growth, key=lambda x: x.revenue_growth_5q_pct, reverse=True)[:5]

        # Top Latest Revenue Performers
        tickers_with_latest_rev = []
        for t in valid_tickers:
            if t.quarters and t.quarters[0].revenue is not None:
                tickers_with_latest_rev.append((t, t.quarters[0].revenue))
        tickers_with_latest_rev.sort(key=lambda x: x[1], reverse=True)
        top_revenue_leaders = [item[0] for item in tickers_with_latest_rev[:5]]

        # Aggregate metrics
        report_date = raw_data.get("report_date")
        
        return {
            "report_date": report_date,
            "num_quarters": num_quarters,
            "quarter_labels": quarter_labels,
            "total_tickers": len(tickers),
            "valid_tickers_count": len(valid_tickers),
            "error_tickers": error_tickers,
            "categories": categories_summary,
            "top_growth_leaders": top_growth_leaders,
            "top_revenue_leaders": top_revenue_leaders,
            "raw_tickers": tickers,
        }
