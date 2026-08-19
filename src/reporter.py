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
        self, report_data: Dict[str, any], template_name: str = "weekly_report.html", subject: str = ""
    ) -> str:
        """Render analyzed report data to full HTML email."""
        template = self.env.get_template(template_name)
        return template.render(data=report_data, subject=subject)

    def render_text(self, report_data: Dict[str, any]) -> str:
        """Render a plain-text fallback summary of the weekly report."""
        lines = [
            f"=== WEEKLY MARKET & WATCHLIST DIGEST ({report_data['report_date']}) ===",
            "",
            f"Benchmark ({report_data['benchmark']['symbol']}): {report_data['benchmark']['change_1w_str']} (Price: {report_data['benchmark']['current_price_str']}, YTD: {report_data['benchmark']['change_ytd_str']})",
            f"Watchlist 1W Avg: {report_data['watchlist_avg_1w_str']} (Alpha: {report_data['outperformance_1w_str']})",
            "",
            "--- WATCHLIST PERFORMANCE ---",
        ]

        for t in report_data["tickers"]:
            if t["is_valid"]:
                lines.append(
                    f"{t['symbol']:<6} | {t['current_price_str']:<10} | 1W: {t['change_1w_str']:<8} | 1M: {t['change_1m_str']:<8} | 3M: {t['change_3m_str']:<8} | YTD: {t['change_ytd_str']}"
                )
            else:
                lines.append(f"{t['symbol']:<6} | Data unavailable ({t.get('error', 'Error')})")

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
