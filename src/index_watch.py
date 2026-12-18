"""
Index watch: the best performers of the year and the worst of the day in a stock index.

Members of each index come from its Wikipedia page (the table with Ticker/Symbol and Company
columns); prices from Yahoo Finance through yfinance, adjusted for splits and dividends. No API key
needed for the data. index_watch.py turns the result into an email newsletter. Not investment advice.
"""

from __future__ import annotations

import io
import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import pandas as pd
import requests

TOP, BOTTOM = 50, 20
WEEK, MONTH = 5, 21  # trading days
# Wikipedia asks automated clients to identify themselves.
HEADERS = {"User-Agent": "invest-tools-index-watch/1.0 (+https://github.com/alexiscarbillet/invest-tools)"}


@dataclass(frozen=True)
class Index:
    key: str
    name: str
    benchmark: str          # Yahoo symbol of the index itself
    wikipedia: str
    min_members: int
    max_members: int
    currency: str
    suffix: str = ""        # Yahoo exchange suffix, e.g. ".TO" for Toronto

    def yahoo_symbol(self, ticker: str) -> str:
        """Wikipedia ticker -> Yahoo symbol: BRK.B -> BRK-B, and on the TSX BBD.B -> BBD-B.TO."""
        return ticker.strip().replace(".", "-") + self.suffix


INDEXES = {
    "nasdaq": Index("nasdaq", "Nasdaq-100", "^NDX",
                    "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies", 90, 110, "USD"),
    "tsx": Index("tsx", "S&P/TSX Composite", "^GSPTSE",
                 "https://en.wikipedia.org/wiki/S%26P/TSX_Composite_Index", 180, 260, "CAD", ".TO"),
}


@dataclass(frozen=True)
class Row:
    ticker: str
    company: str
    ytd: float                  # return since the last close of the previous year, e.g. 0.25 = +25 %
    day: float                  # return of the last trading day versus the one before
    close: float
    week: Optional[float] = None   # return over the last 5 trading days
    month: Optional[float] = None  # return over the last 21 trading days


def constituents(index: Index) -> dict[str, tuple[str, str]]:
    """Yahoo symbol -> (ticker as the index lists it, company name) of the current members."""
    response = requests.get(index.wikipedia, headers=HEADERS, timeout=30)
    response.raise_for_status()
    # Wikipedia's table ids are generated; pick the table by its columns instead.
    for table in pd.read_html(io.StringIO(response.text), flavor="lxml"):
        columns = {str(c).split("[")[0].strip().lower(): c for c in table.columns}
        ticker = columns.get("ticker") or columns.get("symbol")
        company = columns.get("company") or columns.get("security")
        if ticker is not None and company is not None and len(table) >= index.min_members:
            break
    else:
        raise RuntimeError(f"no {index.name} member table on {index.wikipedia}")
    members = {index.yahoo_symbol(str(t)): (str(t).strip(), str(n).strip())
               for t, n in zip(table[ticker], table[company])}
    if not index.min_members <= len(members) <= index.max_members:
        raise RuntimeError(f"expected {index.min_members}-{index.max_members} {index.name} members, "
                           f"found {len(members)}")
    return members


def closes(symbols: list[str], today: date) -> pd.DataFrame:
    """Daily adjusted closes (one column per symbol) from shortly before the year started."""
    import yfinance as yf

    start = date(today.year - 1, 11, 15)  # enough history for the 1-month return in January
    data = yf.download(symbols, start=start.isoformat(), end=(today + timedelta(days=1)).isoformat(),
                       auto_adjust=True, progress=False, threads=True)
    if data is None or data.empty:
        raise RuntimeError("Yahoo Finance returned no prices")
    return data["Close"]


def _change(series: pd.Series, back: int) -> Optional[float]:
    """Return of the last value versus the one `back` rows earlier, or None without data."""
    values = series.dropna()
    if len(values) <= back or values.iloc[-1 - back] <= 0:
        return None
    return float(values.iloc[-1] / values.iloc[-1 - back] - 1)


def rank(prices: pd.DataFrame, names: dict[str, str], year: int,
         labels: Optional[dict[str, str]] = None) -> tuple[list[Row], list[Row], date]:
    """(top performers of the year, worst performers of the last day, last trading day).

    names maps a price column to its company; labels, if given, to the ticker shown instead of the
    column name.
    """
    prices = prices.sort_index().dropna(how="all")
    before = prices[prices.index < pd.Timestamp(year, 1, 1)]
    during = prices[prices.index >= pd.Timestamp(year, 1, 1)]
    if before.empty or len(during) < 2:
        raise RuntimeError("not enough price history for this year yet")
    base, last, previous = before.ffill().iloc[-1], during.iloc[-1], during.iloc[-2]
    labels = labels or {}
    rows = []
    for column in prices.columns:
        values = (base[column], last[column], previous[column])
        if any(pd.isna(v) or v <= 0 for v in values):
            continue   # listed during the year, or no price today
        rows.append(Row(labels.get(column, column), names.get(column, column),
                        last[column] / base[column] - 1, last[column] / previous[column] - 1,
                        float(last[column]), _change(prices[column], WEEK), _change(prices[column], MONTH)))
    top = sorted(rows, key=lambda r: r.ytd, reverse=True)[:TOP]
    bottom = sorted(rows, key=lambda r: r.day)[:BOTTOM]
    return top, bottom, during.index[-1].date()


def breadth(prices: pd.DataFrame) -> dict:
    """How many members rose and fell on the last day, and the median move."""
    prices = prices.sort_index().dropna(how="all")
    day = (prices.iloc[-1] / prices.iloc[-2] - 1).dropna()
    return {
        "advancers": int((day > 0).sum()),
        "decliners": int((day < 0).sum()),
        "median_day": float(statistics.median(day)) if len(day) else None,
    }


def benchmark_row(index: Index, prices: pd.Series, year: int) -> Optional[Row]:
    """The index's own performance, or None when Yahoo has no data for it."""
    try:
        top, _, _ = rank(prices.to_frame(index.benchmark), {index.benchmark: index.name}, year)
    except RuntimeError:
        return None
    return top[0] if top else None


def pct(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value * 100:+.1f} %"


def tone(value: Optional[float]) -> str:
    """CSS class for a return: up, down or flat."""
    if value is None or abs(value) < 0.0005:
        return "flat"
    return "up" if value > 0 else "down"


def build_report(index: Index, today: Optional[date] = None) -> dict:
    """Fetch members and prices, and return everything the newsletter needs."""
    today = today or date.today()
    members = constituents(index)
    prices = closes(sorted(members) + [index.benchmark], today)
    bench = prices.pop(index.benchmark) if index.benchmark in prices.columns else None
    names = {symbol: company for symbol, (_, company) in members.items()}
    labels = {symbol: ticker for symbol, (ticker, _) in members.items()}
    top, bottom, day = rank(prices, names, today.year, labels)
    return {
        "index": index,
        "day": day,
        "members": len(members),
        "benchmark": benchmark_row(index, bench, today.year) if bench is not None else None,
        "top": top,
        "bottom": bottom,
        **breadth(prices),
    }


def markdown(report: dict) -> str:
    """Plain Markdown version of the report (run summary and plain-text email part)."""
    index, day, top, bottom = report["index"], report["day"], report["top"], report["bottom"]
    lines = [
        f"# {index.name}: stocks to watch",
        "",
        f"_Closing prices of {day:%A %B %d, %Y}. {report['members']} index members, prices in {index.currency} "
        "adjusted for splits and dividends (Yahoo Finance). Not investment advice._",
        "",
    ]
    bench = report.get("benchmark")
    if bench:
        lines += [f"**{index.name}**: {pct(bench.day)} today, {pct(bench.ytd)} year to date. "
                  f"{report['advancers']} up, {report['decliners']} down.", ""]
    lines += [
        f"## Top {len(top)} of {day.year} (year to date)",
        "",
        "| # | Ticker | Company | Year to date | Today | Close |",
        "|---:|---|---|---:|---:|---:|",
    ]
    lines += [f"| {i} | {r.ticker} | {r.company} | {pct(r.ytd)} | {pct(r.day)} | {r.close:,.2f} |"
              for i, r in enumerate(top, 1)]
    lines += ["", f"## Bottom {len(bottom)} of the day", "",
              "| # | Ticker | Company | Today | Year to date | Close |",
              "|---:|---|---|---:|---:|---:|"]
    lines += [f"| {i} | {r.ticker} | {r.company} | {pct(r.day)} | {pct(r.ytd)} | {r.close:,.2f} |"
              for i, r in enumerate(bottom, 1)]
    return "\n".join(lines) + "\n"
