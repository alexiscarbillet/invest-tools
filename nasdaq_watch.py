"""
Nasdaq-100 stocks to watch: the 50 best performers of the year and the 20 worst of the day.

Members of the index come from Wikipedia's "List of NASDAQ-100 companies" (the table with Ticker
and Company columns); prices
from Yahoo Finance through yfinance, adjusted for splits and dividends. No API key needed.
Writes output/stocks_to_watch.md (git-ignored); the workflow nasdaq_watch.yml runs it after the US
market closes and shows the list in the run summary.
Not investment advice.
"""

from __future__ import annotations

import argparse
import io
import os
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
import requests

WIKIPEDIA = "https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies"
REPORT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "stocks_to_watch.md")
TOP, BOTTOM = 50, 20
# Wikipedia asks automated clients to identify themselves.
HEADERS = {"User-Agent": "invest-tools-nasdaq-watch/1.0 (+https://github.com/alexiscarbillet/invest-tools)"}


@dataclass(frozen=True)
class Row:
    ticker: str
    company: str
    ytd: float      # return since the last close of the previous year, e.g. 0.25 = +25 %
    day: float      # return of the last trading day versus the one before
    close: float


def constituents() -> dict[str, str]:
    """Ticker -> company name of the current Nasdaq-100 members."""
    response = requests.get(WIKIPEDIA, headers=HEADERS, timeout=30)
    response.raise_for_status()
    # Wikipedia's table ids are generated; pick the table by its columns instead.
    for table in pd.read_html(io.StringIO(response.text), flavor="lxml"):
        columns = {str(c).split("[")[0].strip().lower(): c for c in table.columns}
        ticker = columns.get("ticker") or columns.get("symbol")
        company = columns.get("company") or columns.get("security")
        if ticker is not None and company is not None and len(table) >= 90:
            break
    else:
        raise RuntimeError(f"no Nasdaq-100 member table on {WIKIPEDIA}")
    members = {str(t).strip().replace(".", "-"): str(n).strip() for t, n in zip(table[ticker], table[company])}
    if not 90 <= len(members) <= 110:
        raise RuntimeError(f"expected about 100 Nasdaq-100 members, found {len(members)}")
    return members


def closes(tickers: list[str], today: date) -> pd.DataFrame:
    """Daily adjusted closes (one column per ticker) from shortly before the year started."""
    import yfinance as yf

    start = date(today.year - 1, 12, 20)
    data = yf.download(tickers, start=start.isoformat(), end=(today + timedelta(days=1)).isoformat(),
                       auto_adjust=True, progress=False, threads=True)
    if data is None or data.empty:
        raise RuntimeError("Yahoo Finance returned no prices")
    return data["Close"]


def rank(prices: pd.DataFrame, names: dict[str, str], year: int) -> tuple[list[Row], list[Row], date]:
    """(top performers of the year, worst performers of the last day, last trading day)."""
    prices = prices.sort_index().dropna(how="all")
    before = prices[prices.index < pd.Timestamp(year, 1, 1)]
    during = prices[prices.index >= pd.Timestamp(year, 1, 1)]
    if before.empty or len(during) < 2:
        raise RuntimeError("not enough price history for this year yet")
    base, last, previous = before.ffill().iloc[-1], during.iloc[-1], during.iloc[-2]
    rows = []
    for ticker in prices.columns:
        values = (base[ticker], last[ticker], previous[ticker])
        if any(pd.isna(v) or v <= 0 for v in values):
            continue   # listed during the year, or no price today
        rows.append(Row(ticker, names.get(ticker, ticker), last[ticker] / base[ticker] - 1,
                        last[ticker] / previous[ticker] - 1, float(last[ticker])))
    top = sorted(rows, key=lambda r: r.ytd, reverse=True)[:TOP]
    bottom = sorted(rows, key=lambda r: r.day)[:BOTTOM]
    return top, bottom, during.index[-1].date()


def pct(value: float) -> str:
    return f"{value * 100:+.1f} %"


def markdown(top: list[Row], bottom: list[Row], day: date, members: int) -> str:
    lines = [
        "# Nasdaq-100: stocks to watch",
        "",
        f"_Closing prices of {day:%A %B %d, %Y}. {members} index members, prices adjusted for splits and "
        "dividends (Yahoo Finance). Updated every weekday after the US close. Not investment advice._",
        "",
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", default=REPORT, help=f"Markdown file to write (default: {REPORT})")
    args = parser.parse_args()
    today = date.today()
    names = constituents()
    top, bottom, day = rank(closes(sorted(names), today), names, today.year)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(markdown(top, bottom, day, len(names)))
    print(f"{args.output}: top {len(top)} of {day.year}, bottom {len(bottom)} of {day}")


if __name__ == "__main__":
    main()
