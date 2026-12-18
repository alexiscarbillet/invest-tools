"""Invest Tools - weekday index watch newsletter (Nasdaq-100 or S&P/TSX Composite).

Top 50 of the year and bottom 20 of the day, with Gemini recommendations for the next session.
Writes output/<index>_watch.html and output/<index>_watch.md, then emails the HTML.

    uv run python index_watch.py nasdaq --dry-run --preview
    uv run python index_watch.py tsx --skip-ai --dry-run
"""

import argparse
import logging
import os
import sys
import webbrowser
from pathlib import Path

from dotenv import load_dotenv

from src.ai_advisor import GeminiStockAdvisor
from src.index_watch import INDEXES, build_report, markdown, pct, tone
from src.mailer import EmailDispatcher
from src.reporter import ReportGenerator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("invest-tools.index-watch")


def main():
    parser = argparse.ArgumentParser(description="Email the top of the year and bottom of the day of a stock index.")
    parser.add_argument("index", choices=sorted(INDEXES), help="Which index to report on")
    parser.add_argument("--dry-run", action="store_true", help="Render without sending email")
    parser.add_argument("--preview", action="store_true", help="Open the saved HTML report in a browser")
    parser.add_argument("--skip-ai", action="store_true", help="Leave out the Gemini recommendations")
    parser.add_argument("--output-dir", default="output", help="Where to write the HTML and Markdown (default: output)")
    parser.add_argument("--to", default=None, help="Override recipient email address")
    args = parser.parse_args()

    load_dotenv()
    index = INDEXES[args.index]
    logger.info("Ranking the %s...", index.name)
    report = build_report(index)

    ai = {"raw_text": "", "html": ""}
    if not args.skip_ai:
        ai = GeminiStockAdvisor().generate_index_recommendations(report)

    subject = os.getenv(f"{args.index.upper()}_WATCH_SUBJECT", f"{index.name}: stocks to watch")
    reporter = ReportGenerator()
    html_content = reporter.env.get_template("index_watch.html").render(
        subject=subject, ai_html=ai["html"], pct=pct, tone=tone, **report
    )
    text_content = markdown(report)
    if ai["raw_text"]:
        text_content += "\n## Gemini analysis for tomorrow\n\n" + ai["raw_text"] + "\n"

    out = Path(args.output_dir)
    saved_path = reporter.save_html(html_content, output_path=str(out / f"{args.index}_watch.html"))
    (out / f"{args.index}_watch.md").write_text(text_content, encoding="utf-8", newline="\n")
    logger.info("Saved %s and %s_watch.md", saved_path, args.index)
    print(f"{index.name}: top {len(report['top'])} of {report['day'].year}, bottom {len(report['bottom'])} of {report['day']}")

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
        subject=f"{subject} - {report['day']:%Y-%m-%d}",
        html_content=html_content,
        text_content=text_content,
    )
    if not success:
        logger.error("Failed to send the %s newsletter.", index.name)
        sys.exit(1)
    logger.info("%s newsletter sent.", index.name)


if __name__ == "__main__":
    main()
