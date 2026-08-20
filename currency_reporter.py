"""Invest Tools - Currency & Forex Conversion Matrix Email Reporter."""

import argparse
import logging
import os
import sys
import webbrowser
from pathlib import Path
from dotenv import load_dotenv

from src.ai_advisor import GeminiStockAdvisor
from src.currency_fetcher import CurrencyFetcher
from src.mailer import EmailDispatcher
from src.reporter import ReportGenerator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("invest-tools.currency")


def main():
    parser = argparse.ArgumentParser(
        description="Fetch live Forex exchange rates (EUR, CAD, USD), build conversion matrix, and send email report."
    )
    parser.add_argument(
        "--currencies",
        type=str,
        default="EUR,CAD,USD",
        help="Comma-separated list of currencies for the matrix (default: EUR,CAD,USD)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch rates and render report without sending any email",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Save HTML report to output/currency_report.html and open in web browser",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="output/currency_report.html",
        help="Output path for HTML report (default: output/currency_report.html)",
    )
    parser.add_argument(
        "--to",
        type=str,
        default=None,
        help="Override recipient email address",
    )
    parser.add_argument(
        "--skip-ai",
        action="store_true",
        help="Skip Gemini AI macro analysis",
    )

    args = parser.parse_args()
    load_dotenv()

    logger.info("=== Starting Currency Conversion Matrix Report ===")

    # 1. Parse Currencies & Fetch Forex Data
    currencies = [c.strip().upper() for c in args.currencies.split(",") if c.strip()]
    fetcher = CurrencyFetcher(currencies=currencies)
    logger.info("Fetching exchange rates from Yahoo Finance for: %s", ", ".join(currencies))
    matrix_data = fetcher.fetch_matrix_data()

    # 2. Optional Gemini AI Macro Analysis
    ai_html = ""
    ai_text = ""
    if not args.skip_ai:
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            logger.info("Generating Gemini AI currency analysis...")
            prompt = (
                f"You are a foreign exchange macro analyst. Here are current exchange rates on {matrix_data['report_date']}:\n"
                f"- EUR/USD: {matrix_data['pairs_data'].get(('EUR','USD')).spot_rate:.4f} (1D: {matrix_data['pairs_data'].get(('EUR','USD')).change_1d_pct:+.2f}%, 1W: {matrix_data['pairs_data'].get(('EUR','USD')).change_1w_pct:+.2f}%)\n"
                f"- USD/CAD: {matrix_data['pairs_data'].get(('USD','CAD')).spot_rate:.4f} (1D: {matrix_data['pairs_data'].get(('USD','CAD')).change_1d_pct:+.2f}%, 1W: {matrix_data['pairs_data'].get(('USD','CAD')).change_1w_pct:+.2f}%)\n"
                f"- EUR/CAD: {matrix_data['pairs_data'].get(('EUR','CAD')).spot_rate:.4f} (1D: {matrix_data['pairs_data'].get(('EUR','CAD')).change_1d_pct:+.2f}%, 1W: {matrix_data['pairs_data'].get(('EUR','CAD')).change_1w_pct:+.2f}%)\n\n"
                "Please provide a concise 3-paragraph macro analysis:\n"
                "1. **Trend & Strength**: Which currency (EUR, CAD, USD) is showing relative strength vs weakness?\n"
                "2. **Macro Drivers**: Key central bank interest rate expectations (ECB vs Fed vs Bank of Canada) and oil/commodity factors impacting CAD.\n"
                "3. **Practical Guidance**: What exchange levels to watch for conversion or cross-border budgeting.\n"
            )
            advisor = GeminiStockAdvisor()
            try:
                raw_text = advisor._call_gemini_api(advisor.candidate_models[0], prompt)
                import markdown
                ai_html = markdown.markdown(raw_text, extensions=["extra", "sane_lists", "nl2br"])
                ai_text = raw_text
            except Exception as exc:
                logger.warning("Could not generate AI currency analysis: %s", exc)

    # 3. Render Template
    reporter = ReportGenerator()
    subject = os.getenv("CURRENCY_REPORT_SUBJECT", "Daily Currency Conversion Matrix (EUR / CAD / USD)")
    
    template = reporter.env.get_template("currency_report.html")
    html_content = template.render(
        data=matrix_data,
        subject=subject,
        ai_analysis_html=ai_html,
    )

    # Save HTML locally
    saved_path = reporter.save_html(html_content, output_path=args.output)
    logger.info("Saved currency report to: %s", saved_path)

    # 4. Console Summary
    print("\n" + "=" * 55)
    print(f"📊 FOREX CONVERSION MATRIX ({matrix_data['report_date']})")
    print("=" * 55)
    header_str = f"{'1 Base':<8}" + "".join([f"{c:>12}" for c in currencies])
    print(header_str)
    print("-" * len(header_str))
    for row in matrix_data["matrix_rows"]:
        line = f"1 {row['base']:<6}"
        for t in row["targets"]:
            line += f"{t['rate_str']:>12}"
        print(line)
    print("=" * 55 + "\n")

    # 5. Preview
    if args.preview:
        logger.info("Opening report preview in browser...")
        webbrowser.open(f"file://{os.path.abspath(saved_path)}")

    if args.dry_run:
        logger.info("[Dry Run] Skipping email delivery.")
        return

    # 6. Dispatch Email
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    use_tls = os.getenv("SMTP_USE_TLS", "True").lower() in ("true", "1", "yes")

    sender = os.getenv("REPORT_SENDER", smtp_user or "invest-tools@local")
    recipients = args.to or os.getenv("REPORT_RECIPIENTS")

    if not smtp_host or not smtp_user or not smtp_password or not recipients:
        logger.warning("SMTP credentials not configured. Skipping email dispatch. (Use --dry-run or configure .env)")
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
        subject=f"{subject} - {matrix_data['report_date']}",
        html_content=html_content,
        text_content=f"Forex Matrix as of {matrix_data['report_date']}\n\n" + ai_text,
    )

    if success:
        logger.info("Currency matrix report sent successfully.")
    else:
        logger.error("Failed to send currency matrix email.")
        sys.exit(1)


if __name__ == "__main__":
    main()
