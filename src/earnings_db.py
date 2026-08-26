"""Persistent SQLite Storage Module for Quarterly Earnings History."""

import logging
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd

from src.earnings_fetcher import QuarterMetrics, TickerEarningsHistory

logger = logging.getLogger(__name__)


class QuarterlyEarningsDB:
    """Manages SQLite storage for historical quarterly earnings statement data."""

    def __init__(self, db_path: str = "data/earnings.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Create a database connection with row factory."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initialize SQLite database tables and indexes."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS quarterly_earnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    company_name TEXT,
                    category TEXT,
                    period_date TEXT NOT NULL,
                    quarter_label TEXT,
                    currency TEXT DEFAULT 'USD',
                    revenue REAL,
                    net_income REAL,
                    operating_income REAL,
                    operating_margin_pct REAL,
                    eps REAL,
                    eps_estimate REAL,
                    eps_surprise_pct REAL,
                    revenue_yoy_pct REAL,
                    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, period_date) ON CONFLICT REPLACE
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_symbol_period ON quarterly_earnings(symbol, period_date DESC)
            """)
            conn.commit()
        logger.debug("Initialized SQLite database at %s", self.db_path)

    def save_ticker_earnings(self, history: TickerEarningsHistory) -> int:
        """Upsert quarters for a single ticker into SQLite database."""
        if not history.quarters:
            return 0

        saved_count = 0
        with self._get_connection() as conn:
            cursor = conn.cursor()
            for q in history.quarters:
                cursor.execute(
                    """
                    INSERT INTO quarterly_earnings (
                        symbol, company_name, category, period_date, quarter_label,
                        currency, revenue, net_income, operating_income, operating_margin_pct,
                        eps, eps_estimate, eps_surprise_pct, revenue_yoy_pct
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, period_date) DO UPDATE SET
                        company_name=excluded.company_name,
                        category=excluded.category,
                        quarter_label=excluded.quarter_label,
                        currency=excluded.currency,
                        revenue=COALESCE(excluded.revenue, quarterly_earnings.revenue),
                        net_income=COALESCE(excluded.net_income, quarterly_earnings.net_income),
                        operating_income=COALESCE(excluded.operating_income, quarterly_earnings.operating_income),
                        operating_margin_pct=COALESCE(excluded.operating_margin_pct, quarterly_earnings.operating_margin_pct),
                        eps=COALESCE(excluded.eps, quarterly_earnings.eps),
                        eps_estimate=COALESCE(excluded.eps_estimate, quarterly_earnings.eps_estimate),
                        eps_surprise_pct=COALESCE(excluded.eps_surprise_pct, quarterly_earnings.eps_surprise_pct),
                        revenue_yoy_pct=COALESCE(excluded.revenue_yoy_pct, quarterly_earnings.revenue_yoy_pct),
                        fetched_at=CURRENT_TIMESTAMP
                    """,
                    (
                        history.symbol.upper(),
                        history.name,
                        history.category,
                        q.period_date,
                        q.quarter_label,
                        history.currency,
                        q.revenue,
                        q.net_income,
                        q.operating_income,
                        q.operating_margin_pct,
                        q.eps,
                        q.eps_estimate,
                        q.eps_surprise_pct,
                        q.revenue_yoy_pct,
                    ),
                )
                saved_count += 1
            conn.commit()
        return saved_count

    def save_all_earnings(self, tickers_data: List[TickerEarningsHistory]) -> int:
        """Save earnings history for all tickers in watchlist."""
        total_saved = 0
        for history in tickers_data:
            if history.is_valid:
                total_saved += self.save_ticker_earnings(history)
        logger.info("Saved/updated %d quarterly records in database (%s)", total_saved, self.db_path)
        return total_saved

    def get_ticker_earnings(self, symbol: str, limit: Optional[int] = None) -> List[QuarterMetrics]:
        """Fetch historical quarters for a symbol from SQLite database."""
        query = """
            SELECT * FROM quarterly_earnings
            WHERE symbol = ?
            ORDER BY period_date DESC
        """
        if limit:
            query += f" LIMIT {int(limit)}"

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (symbol.upper(),))
            rows = cursor.fetchall()

        quarters = []
        for r in rows:
            rev_str = self._format_amount(r["revenue"], r["currency"] or "USD")
            net_str = self._format_amount(r["net_income"], r["currency"] or "USD")
            
            qm = QuarterMetrics(
                period_date=r["period_date"],
                quarter_label=r["quarter_label"] or r["period_date"][:7],
                revenue=r["revenue"],
                revenue_str=rev_str,
                net_income=r["net_income"],
                net_income_str=net_str,
                eps=r["eps"],
                eps_estimate=r["eps_estimate"],
                eps_surprise_pct=r["eps_surprise_pct"],
                operating_income=r["operating_income"],
                operating_margin_pct=r["operating_margin_pct"],
                revenue_yoy_pct=r["revenue_yoy_pct"],
            )
            quarters.append(qm)
        return quarters

    def get_db_stats(self) -> Dict[str, any]:
        """Get summary statistics of stored earnings database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as cnt FROM quarterly_earnings")
            total_records = cursor.fetchone()["cnt"]

            cursor.execute("SELECT COUNT(DISTINCT symbol) as cnt FROM quarterly_earnings")
            distinct_symbols = cursor.fetchone()["cnt"]

            cursor.execute("SELECT MIN(period_date) as min_d, MAX(period_date) as max_d FROM quarterly_earnings")
            dates = cursor.fetchone()
            min_date = dates["min_d"]
            max_date = dates["max_d"]

        return {
            "total_records": total_records,
            "distinct_symbols": distinct_symbols,
            "min_date": min_date,
            "max_date": max_date,
            "db_path": str(self.db_path.resolve()),
        }

    @staticmethod
    def _format_amount(val: Optional[float], currency: str = "USD") -> str:
        """Format numbers into B (Billions) or M (Millions)."""
        if val is None or pd.isna(val) or val == 0:
            return "N/A"
        symbol_map = {"USD": "$", "CAD": "CA$", "EUR": "€", "GBP": "£"}
        prefix = symbol_map.get(currency.upper(), "$")
        abs_val = abs(val)
        sign = "-" if val < 0 else ""
        if abs_val >= 1e9:
            return f"{sign}{prefix}{abs_val / 1e9:.2f}B"
        elif abs_val >= 1e6:
            return f"{sign}{prefix}{abs_val / 1e6:.1f}M"
        elif abs_val >= 1e3:
            return f"{sign}{prefix}{abs_val / 1e3:.1f}K"
        else:
            return f"{sign}{prefix}{abs_val:.2f}"
