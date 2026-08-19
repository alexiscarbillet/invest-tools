"""Invest Tools - Weekly Stock Market Performance Reporter Entrypoint."""

import argparse
import json
import logging
import os
import sys
import webbrowser
from pathlib import Path
from dotenv import load_dotenv

from src.analyzer import ReportAnalyzer
from src.data_fetcher import YahooDataFetcher
from src.mailer import EmailDispatcher
from src.reporter import ReportGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("invest-tools")


def load_watchlist(config_path: str) -> dict:
    """Load watchlist JSON file."""
    path = Path(config_path)
    if not path.exists():
        logger.error("Watchlist configuration file not found at: %s", config_path)
        sys.exit(1)
    
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(
        description="Fetch Yahoo Finance stock data and generate/send weekly performance email reports."
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/watchlist.json",
        help="Path to watchlist configuration JSON file (default: config/watchlist.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data, analyze, and render report without sending any email",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Save HTML report to output/report.html and open in default web browser",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="output/report.html",
        help="Output filepath for HTML report (default: output/report.html)",
    )
    parser.add_argument(
        "--to",
        type=str,
        default=None,
        help="Override recipient email address (comma-separated for multiples)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed debug logs",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Load environment variables from .env if present
    load_dotenv()

    logger.info("=== Starting Invest Tools Weekly Report ===")

    # 1. Load Watchlist
    logger.info("Loading watchlist from %s", args.config)
    watchlist_config = load_watchlist(args.config)

    # 2. Fetch Data from Yahoo Finance
    fetcher = YahooDataFetcher()
    logger.info("Fetching market data via Yahoo Finance API...")
    raw_data = fetcher.fetch_all(watchlist_config)

    # 3. Analyze Performance
    analyzer = ReportAnalyzer()
    report_data = analyzer.analyze(raw_data)
    logger.info(
        "Analysis complete. Benchmark 1W: %s | Watchlist 1W Avg: %s",
        report_data["benchmark"]["change_1w_str"],
        report_data["watchlist_avg_1w_str"],
    )

    # 4. Generate Reports
    reporter = ReportGenerator()
    subject = os.getenv("REPORT_SUBJECT", "Weekly Market & Watchlist Digest")
    html_content = reporter.render_html(report_data, subject=subject)
    text_content = reporter.render_text(report_data)

    # Always save report output locally
    saved_path = reporter.save_html(html_content, output_path=args.output)
    logger.info("Saved HTML report to: %s", saved_path)

    # Print summary to console
    print("\n" + text_content + "\n")

    # 5. Browser Preview
    if args.preview:
        logger.info("Opening report preview in web browser...")
        webbrowser.open(f"file://{os.path.abspath(saved_path)}")

    # 6. Email Dispatch
    if args.dry_run:
        logger.info("[Dry Run] Skipping email dispatch.")
        return

    # SMTP Configuration
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    use_tls = os.getenv("SMTP_USE_TLS", "True").lower() in ("true", "1", "yes")

    sender = os.getenv("REPORT_SENDER", smtp_user or "invest-tools@local")
    recipients = args.to or os.getenv("REPORT_RECIPIENTS")

    if not smtp_host or not smtp_user or not smtp_password or not recipients:
        logger.warning(
            "SMTP credentials or recipients not fully configured in .env. "
            "Skipping email delivery. (Use --dry-run or configure .env to send)"
        )
        return

    mailer = EmailDispatcher(
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
        use_tls=use_tls,
    )

    success = mailer.send_report(
        sender=sender,
        recipients=recipients,
        subject=f"{subject} - {report_data['report_date']}",
        html_content=html_content,
        text_content=text_content,
    )

    if success:
        logger.info("Weekly report dispatched successfully.")
    else:
        logger.error("Failed to send weekly report email.")
        sys.exit(1)


if __name__ == "__main__":
    main()
