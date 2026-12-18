"""Report generation module using Jinja2 templates."""

import os
from pathlib import Path
from typing import Optional
from jinja2 import Environment, FileSystemLoader, select_autoescape


class ReportGenerator:
    """Loads the Jinja2 templates and saves rendered HTML reports."""

    def __init__(self, template_dir: Optional[str] = None):
        if template_dir is None:
            base_dir = Path(__file__).resolve().parent.parent
            template_dir = str(base_dir / "templates")

        self.template_dir = template_dir
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def save_html(self, html_content: str, output_path: str = "output/report.html") -> str:
        """Save rendered HTML to a local file for inspection or browser preview."""
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(html_content, encoding="utf-8")
        return str(out_file.resolve())
