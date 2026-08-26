"""Quarterly Earnings Data Extraction module using Yahoo Finance (yfinance)."""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
import yfinance as yf

from src.data_fetcher import YahooDataFetcher

logger = logging.getLogger(__name__)


@dataclass
class QuarterMetrics:
    period_date: str
    quarter_label: str
    revenue: Optional[float] = None
    revenue_str: str = "N/A"
    net_income: Optional[float] = None
    net_income_str: str = "N/A"
    eps: Optional[float] = None
    eps_estimate: Optional[float] = None
    eps_surprise_pct: Optional[float] = None
    operating_income: Optional[float] = None
    operating_margin_pct: Optional[float] = None
    revenue_yoy_pct: Optional[float] = None


@dataclass
class TickerEarningsHistory:
    symbol: str
    name: str
    category: str
    notes: str
    currency: str
    quarters: List[QuarterMetrics] = field(default_factory=list)
    avg_revenue: Optional[float] = None
    avg_net_income: Optional[float] = None
    revenue_growth_5q_pct: Optional[float] = None
    error: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        return self.error is None and len(self.quarters) > 0


class QuarterlyEarningsFetcher:
    """Extracts historical 5-quarter financial statement and earnings surprise data."""

    def __init__(self, db: Optional[any] = None):
        self.db = db

    @staticmethod
    def format_currency_amount(val: Optional[float], currency: str = "USD") -> str:
        """Format large numbers into B (Billions) or M (Millions)."""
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

    @staticmethod
    def format_quarter_label(dt_val) -> str:
        """Format date into 'Q1 2026' or 'YYYY-MM' label."""
        try:
            dt = pd.to_datetime(dt_val)
            quarter = (dt.month - 1) // 3 + 1
            return f"Q{quarter} {dt.year}"
        except Exception:
            return str(dt_val)[:10]

    def fetch_ticker_earnings(
        self, symbol: str, category: str = "", notes: str = "", display_name: str = "", num_quarters: int = 5
    ) -> TickerEarningsHistory:
        """Fetch past N quarters of income statement data and earnings surprise stats."""
        clean_symbol = YahooDataFetcher.normalize_symbol(symbol)
        
        try:
            ticker_obj = yf.Ticker(clean_symbol)
            stmt = ticker_obj.quarterly_income_stmt

            # Fallback to original symbol if clean returned nothing
            if (stmt is None or stmt.empty) and clean_symbol != symbol.upper():
                clean_symbol = symbol.upper()
                ticker_obj = yf.Ticker(clean_symbol)
                stmt = ticker_obj.quarterly_income_stmt

            if stmt is None or stmt.empty:
                # Try quarterly_financials as backup
                stmt = getattr(ticker_obj, "quarterly_financials", None)

            if stmt is None or stmt.empty:
                logger.warning("No quarterly income statement for %s", symbol)
                return TickerEarningsHistory(
                    symbol=symbol,
                    name=display_name or symbol,
                    category=category,
                    notes=notes,
                    currency="USD",
                    quarters=[],
                    error="No quarterly income statement available",
                )

            # Info / Currency
            info = {}
            try:
                info = ticker_obj.fast_info or {}
            except Exception:
                pass
            currency = getattr(info, "currency", "USD") or "USD"
            company_name = display_name or getattr(ticker_obj, "info", {}).get("shortName") or symbol

            # Earnings surprise lookup (if available)
            earnings_surprises = {}
            try:
                ed = ticker_obj.earnings_dates
                if ed is not None and not ed.empty:
                    for idx, row in ed.iterrows():
                        d_str = pd.to_datetime(idx).strftime("%Y-%m")
                        est = row.get("EPS Estimate")
                        surp = row.get("Surprise(%)")
                        rep = row.get("Reported EPS")
                        if pd.notna(surp) or pd.notna(est):
                            earnings_surprises[d_str] = {
                                "estimate": float(est) if pd.notna(est) else None,
                                "surprise_pct": float(surp) if pd.notna(surp) else None,
                                "reported": float(rep) if pd.notna(rep) else None,
                            }
            except Exception as exc:
                logger.debug("Could not fetch earnings_dates for %s: %s", symbol, exc)

            # Process up to num_quarters columns
            date_cols = list(stmt.columns)[:num_quarters]
            quarters_data: List[QuarterMetrics] = []

            for col in date_cols:
                date_str = pd.to_datetime(col).strftime("%Y-%m-%d")
                month_key = pd.to_datetime(col).strftime("%Y-%m")
                label = self.format_quarter_label(col)

                # Total Revenue
                rev = None
                for row_key in ["Total Revenue", "Operating Revenue"]:
                    if row_key in stmt.index and pd.notna(stmt.loc[row_key, col]):
                        rev = float(stmt.loc[row_key, col])
                        break

                # Net Income
                net_inc = None
                for row_key in ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"]:
                    if row_key in stmt.index and pd.notna(stmt.loc[row_key, col]):
                        net_inc = float(stmt.loc[row_key, col])
                        break

                # Operating Income
                op_inc = None
                for row_key in ["Operating Income", "Total Operating Income As Reported"]:
                    if row_key in stmt.index and pd.notna(stmt.loc[row_key, col]):
                        op_inc = float(stmt.loc[row_key, col])
                        break

                # Operating Margin
                op_margin = None
                if op_inc is not None and rev is not None and rev > 0:
                    op_margin = (op_inc / rev) * 100.0

                # EPS
                eps_val = None
                for row_key in ["Diluted EPS", "Basic EPS"]:
                    if row_key in stmt.index and pd.notna(stmt.loc[row_key, col]):
                        eps_val = float(stmt.loc[row_key, col])
                        break

                # Match Surprise & Estimate from earnings_dates if available
                surp_info = earnings_surprises.get(month_key, {})
                eps_est = surp_info.get("estimate")
                surp_pct = surp_info.get("surprise_pct")

                # Formatted values
                rev_str = self.format_currency_amount(rev, currency)
                net_inc_str = self.format_currency_amount(net_inc, currency)

                qm = QuarterMetrics(
                    period_date=date_str,
                    quarter_label=label,
                    revenue=rev,
                    revenue_str=rev_str,
                    net_income=net_inc,
                    net_income_str=net_inc_str,
                    eps=eps_val,
                    eps_estimate=eps_est,
                    eps_surprise_pct=surp_pct,
                    operating_income=op_inc,
                    operating_margin_pct=op_margin,
                )
                quarters_data.append(qm)

            # Compute YoY Revenue Growth per quarter (comparing to quarter 4 columns later if available)
            all_cols = list(stmt.columns)
            for i, qm in enumerate(quarters_data):
                if i + 4 < len(all_cols):
                    prior_col = all_cols[i + 4]
                    prior_rev = None
                    for row_key in ["Total Revenue", "Operating Revenue"]:
                        if row_key in stmt.index and pd.notna(stmt.loc[row_key, prior_col]):
                            prior_rev = float(stmt.loc[row_key, prior_col])
                            break
                    if qm.revenue and prior_rev and prior_rev > 0:
                        qm.revenue_yoy_pct = ((qm.revenue - prior_rev) / prior_rev) * 100.0

            # Calculate 5-Quarter aggregations
            valid_revs = [q.revenue for q in quarters_data if q.revenue is not None]
            valid_nets = [q.net_income for q in quarters_data if q.net_income is not None]

            avg_rev = sum(valid_revs) / len(valid_revs) if valid_revs else None
            avg_net = sum(valid_nets) / len(valid_nets) if valid_nets else None

            # Overall 5Q revenue growth from oldest to newest quarter available
            rev_growth_5q = None
            if len(valid_revs) >= 2 and valid_revs[-1] > 0:
                oldest_rev = valid_revs[-1]
                latest_rev = valid_revs[0]
                rev_growth_5q = ((latest_rev - oldest_rev) / oldest_rev) * 100.0

            return TickerEarningsHistory(
                symbol=symbol,
                name=company_name,
                category=category,
                notes=notes,
                currency=currency,
                quarters=quarters_data,
                avg_revenue=avg_rev,
                avg_net_income=avg_net,
                revenue_growth_5q_pct=rev_growth_5q,
            )

        except Exception as exc:
            logger.error("Error fetching quarterly earnings for %s: %s", symbol, exc)
            return TickerEarningsHistory(
                symbol=symbol,
                name=display_name or symbol,
                category=category,
                notes=notes,
                currency="USD",
                quarters=[],
                error=str(exc),
            )

    def fetch_all(self, watchlist_config: dict, num_quarters: int = 5) -> Dict[str, any]:
        """Fetch 5-quarter earnings history for all tickers in watchlist."""
        raw_tickers = watchlist_config.get("tickers", [])
        tickers_data: List[TickerEarningsHistory] = []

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

            logger.info("Fetching quarterly earnings history for %s...", sym)
            history = self.fetch_ticker_earnings(
                symbol=sym,
                category=cat,
                notes=notes,
                display_name=name,
                num_quarters=num_quarters,
            )
            tickers_data.append(history)

        if self.db:
            try:
                self.db.save_all_earnings(tickers_data)
            except Exception as exc:
                logger.warning("Failed to auto-save earnings to SQLite DB: %s", exc)

        return {
            "tickers": tickers_data,
            "num_quarters": num_quarters,
            "fetched_at": datetime.now(),
            "report_date": datetime.now().strftime("%Y-%m-%d"),
        }
