"""Invest Tools - Monthly Watchlist Dividend Yield Reporter."""

import argparse
import json
import logging
import os
import sys
import webbrowser
from pathlib import Path

from dotenv import load_dotenv

from src.dividend_fetcher import DividendFetcher
from src.mailer import EmailDispatcher
from src.reporter import ReportGenerator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("invest-tools.dividends")


def load_watchlist(config_path: str) -> dict:
    path = Path(config_path)
    if not path.exists():
        logger.error("Watchlist configuration file not found at: %s", config_path)
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def main():
    parser = argparse.ArgumentParser(
        description="Fetch five years of Yahoo Finance dividend history and email a monthly yield report."
    )
    parser.add_argument("--config", default="config/watchlist.json", help="Watchlist JSON path")
    parser.add_argument("--years", type=int, default=5, help="Number of calendar years to report")
    parser.add_argument("--dry-run", action="store_true", help="Render without sending email")
    parser.add_argument("--preview", action="store_true", help="Open the saved HTML report in a browser")
    parser.add_argument("--output", default="output/monthly_dividend_report.html", help="HTML output path")
    parser.add_argument("--to", default=None, help="Override recipient email address")
    args = parser.parse_args()

    load_dotenv()
    watchlist = load_watchlist(args.config)
    report_data = DividendFetcher(years=args.years).fetch_all(watchlist)
    reporter = ReportGenerator()
    subject = os.getenv("DIVIDEND_REPORT_SUBJECT", "Monthly Watchlist Dividend Yield Report")
    template = reporter.env.get_template("monthly_dividend_report.html")
    html_content = template.render(report_data=report_data, subject=subject)
    saved_path = reporter.save_html(html_content, output_path=args.output)

    print(f"\n=== MONTHLY WATCHLIST DIVIDEND YIELDS ({report_data['report_date']}) ===")
    print(f"Years: {', '.join(str(year) for year in report_data['years'])}")
    print(f"Valid tickers: {report_data['valid_tickers_count']} / {report_data['total_tickers']}")
    print(f"Saved HTML report: {saved_path}\n")

    if args.preview:
        webbrowser.open(f"file://{os.path.abspath(saved_path)}")
    if args.dry_run:
        logger.info("[Dry Run] Skipping email dispatch.")
        return

    smtp_host = os.getenv("SMTP_HOST")
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    recipients = args.to or os.getenv("REPORT_RECIPIENTS")
    if not smtp_host or not smtp_user or not smtp_password or not recipients:
        logger.warning("SMTP credentials or recipients not configured. Skipping email delivery.")
        return

    mailer = EmailDispatcher(
        smtp_host=smtp_host,
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=smtp_user,
        smtp_password=smtp_password,
        use_tls=os.getenv("SMTP_USE_TLS", "True").lower() in ("true", "1", "yes"),
    )
    success = mailer.send_report(
        sender=os.getenv("REPORT_SENDER", smtp_user),
        recipients=recipients,
        subject=f"{subject} - {report_data['report_date']}",
        html_content=html_content,
        text_content=f"Monthly dividend yield report as of {report_data['report_date']}",
    )
    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()