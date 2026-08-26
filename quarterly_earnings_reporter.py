"""Invest Tools - 5-Quarter Watchlist Earnings Briefing Email Reporter."""

import argparse
import json
import logging
import os
import sys
import webbrowser
from pathlib import Path
from dotenv import load_dotenv

from src.ai_advisor import GeminiStockAdvisor
from src.earnings_analyzer import QuarterlyEarningsAnalyzer
from src.earnings_db import QuarterlyEarningsDB
from src.earnings_fetcher import QuarterlyEarningsFetcher
from src.mailer import EmailDispatcher
from src.reporter import ReportGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("invest-tools.quarterly")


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
        description="Fetch 5-quarter financial earnings history for watchlist stocks, generate Gemini AI analysis, and dispatch quarterly email briefing."
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/watchlist.json",
        help="Path to watchlist configuration JSON file (default: config/watchlist.json)",
    )
    parser.add_argument(
        "--quarters",
        type=int,
        default=5,
        help="Number of past quarters to analyze (default: 5)",
    )
    parser.add_argument(
        "--db",
        type=str,
        default="data/earnings.db",
        help="Path to SQLite database file for persistent historical storage (default: data/earnings.db)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data, analyze, and render report without sending any email",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Save HTML report to output/quarterly_report.html and open in default web browser",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="output/quarterly_report.html",
        help="Output filepath for HTML report (default: output/quarterly_report.html)",
    )
    parser.add_argument(
        "--to",
        type=str,
        default=None,
        help="Override recipient email address (comma-separated for multiples)",
    )
    parser.add_argument(
        "--skip-ai",
        action="store_true",
        help="Skip Gemini AI quarterly earnings analysis",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable detailed debug logs",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    load_dotenv()

    logger.info("=== Starting Invest Tools 5-Quarter Watchlist Earnings Briefing ===")

    # 1. Load Watchlist & Initialize Database
    logger.info("Loading watchlist from %s", args.config)
    watchlist_config = load_watchlist(args.config)

    db = QuarterlyEarningsDB(db_path=args.db)
    db_stats = db.get_db_stats()
    logger.info(
        "Database connected (%s). Total stored records: %d across %d tickers.",
        args.db,
        db_stats["total_records"],
        db_stats["distinct_symbols"],
    )

    # 2. Fetch 5-Quarter Earnings History via Yahoo Finance & Auto-Save to DB
    fetcher = QuarterlyEarningsFetcher(db=db)
    logger.info("Fetching past %d quarters of earnings data from Yahoo Finance...", args.quarters)
    raw_earnings = fetcher.fetch_all(watchlist_config, num_quarters=args.quarters)

    # 3. Analyze 5-Quarter Performance
    analyzer = QuarterlyEarningsAnalyzer()
    report_data = analyzer.analyze(raw_earnings)
    logger.info(
        "Earnings analysis complete. Total Tickers: %d | Valid: %d",
        report_data["total_tickers"],
        report_data["valid_tickers_count"],
    )

    # 4. Generate Gemini AI Quarterly Earnings Synthesis
    ai_recs = {"raw_text": "", "html": ""}
    if not args.skip_ai:
        advisor = GeminiStockAdvisor()
        ai_recs = advisor.generate_earnings_recommendations(report_data)

    # 5. Render Templates
    reporter = ReportGenerator()
    subject = os.getenv("QUARTERLY_REPORT_SUBJECT", "5-Quarter Watchlist Earnings Briefing")
    
    template = reporter.env.get_template("quarterly_earnings_report.html")
    html_content = template.render(
        report_data=report_data,
        subject=subject,
        ai_analysis_html=ai_recs["html"],
    )

    # Console Text Summary
    text_lines = [
        f"=== 📊 5-QUARTER WATCHLIST EARNINGS BRIEFING ({report_data['report_date']}) ===",
        f"Analyzed Quarters: {', '.join(report_data['quarter_labels'])}",
        f"Valid Tickers: {report_data['valid_tickers_count']} / {report_data['total_tickers']}",
        "",
        "--- TOP 5-QUARTER REVENUE GROWTH LEADERS ---",
    ]
    for leader in report_data.get("top_growth_leaders", []):
        growth_str = f"+{leader.revenue_growth_5q_pct:.1f}%" if leader.revenue_growth_5q_pct is not None else "N/A"
        text_lines.append(f"- {leader.symbol} ({leader.name}): 5Q Rev Growth = {growth_str}")

    text_lines.extend([
        "",
        "--- GEMINI AI QUARTERLY SYNTHESIS ---",
        ai_recs["raw_text"] or "(Skipped AI analysis)",
    ])
    text_content = "\n".join(text_lines)

    # Save HTML locally
    saved_path = reporter.save_html(html_content, output_path=args.output)
    logger.info("Saved HTML quarterly report to: %s", saved_path)

    # Ensure UTF-8 output encoding for console print on Windows
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    # Print summary to console safely
    try:
        print("\n" + text_content + "\n")
    except UnicodeEncodeError:
        print("\n" + text_content.encode("ascii", "replace").decode("ascii") + "\n")

    # 6. Browser Preview
    if args.preview:
        logger.info("Opening quarterly report preview in web browser...")
        webbrowser.open(f"file://{os.path.abspath(saved_path)}")

    # 7. Email Dispatch
    if args.dry_run:
        logger.info("[Dry Run] Skipping email dispatch.")
        return

    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    use_tls = os.getenv("SMTP_USE_TLS", "True").lower() in ("true", "1", "yes")

    sender = os.getenv("REPORT_SENDER", smtp_user or "invest-tools@local")
    recipients = args.to or os.getenv("REPORT_RECIPIENTS")

    if not smtp_host or not smtp_user or not smtp_password or not recipients:
        logger.warning(
            "SMTP credentials or recipients not configured in .env. "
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
        logger.info("Quarterly earnings briefing dispatched successfully.")
    else:
        logger.error("Failed to send quarterly earnings briefing email.")
        sys.exit(1)


if __name__ == "__main__":
    main()
