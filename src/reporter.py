"""Report generation module using Jinja2 templates."""

import os
from pathlib import Path
from typing import Dict, Optional
from jinja2 import Environment, FileSystemLoader, select_autoescape


class ReportGenerator:
    """Renders structured report data into HTML and plain-text formats."""

    def __init__(self, template_dir: Optional[str] = None):
        if template_dir is None:
            base_dir = Path(__file__).resolve().parent.parent
            template_dir = str(base_dir / "templates")

        self.template_dir = template_dir
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def render_html(
        self,
        report_data: Dict[str, any],
        ai_recommendations_html: str = "",
        template_name: str = "weekly_report.html",
        subject: str = "",
    ) -> str:
        """Render analyzed report data to full HTML email."""
        template = self.env.get_template(template_name)
        return template.render(
            data=report_data,
            subject=subject,
            ai_recommendations_html=ai_recommendations_html,
        )

    def render_text(
        self, report_data: Dict[str, any], ai_recommendations_text: str = ""
    ) -> str:
        """Render a plain-text fallback summary of the daily briefing."""
        lines = [
            f"=== DAILY MARKET & WATCHLIST BRIEFING ({report_data['report_date']}) ===",
            "",
            f"Benchmark ({report_data['benchmark']['symbol']}): 1D={report_data['benchmark']['change_1d_str']}, 1W={report_data['benchmark']['change_1w_str']}, YTD={report_data['benchmark']['change_ytd_str']}",
            f"Watchlist 1D Avg: {report_data['watchlist_avg_1d_str']} (Alpha: {report_data['outperformance_1d_str']})",
            "",
            "--- WATCHLIST MATRIX (STOCKS & TIMEFRAMES) ---",
            f"{'Symbol':<8} | {'Price':<10} | {'1D %':<8} | {'1W %':<8} | {'1M %':<8} | {'3M %':<8} | {'YTD %':<8}",
            "-" * 70,
        ]

        for t in report_data["tickers"]:
            if t["is_valid"]:
                lines.append(
                    f"{t['symbol']:<8} | {t['current_price_str']:<10} | {t['change_1d_str']:<8} | {t['change_1w_str']:<8} | {t['change_1m_str']:<8} | {t['change_3m_str']:<8} | {t['change_ytd_str']:<8}"
                )
            else:
                lines.append(f"{t['symbol']:<8} | Data unavailable ({t.get('error', 'Error')})")

        if ai_recommendations_text:
            lines.extend([
                "",
                "=== GEMINI AI ANALYSIS & RECOMMENDATIONS ===",
                ai_recommendations_text,
            ])

        lines.extend([
            "",
            "Data source: Yahoo Finance via Invest Tools",
        ])

        return "\n".join(lines)

    def save_html(self, html_content: str, output_path: str = "output/report.html") -> str:
        """Save rendered HTML to a local file for inspection or browser preview."""
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(html_content, encoding="utf-8")
        return str(out_file.resolve())
