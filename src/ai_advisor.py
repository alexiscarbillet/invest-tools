"""AI analysis module using Google Gemini with retry & model fallback."""

import logging
import os
import time
from typing import Callable, Dict, Optional
import markdown

logger = logging.getLogger(__name__)

# Preferred fallback models in order of speed/availability
DEFAULT_MODEL_FALLBACKS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
    "gemini-2.5-pro",
    "gemini-1.5-pro",
]


class GeminiStockAdvisor:
    """Generates Gemini analysis with automatic retries and model fallbacks."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        max_retries_per_model: int = 3,
        backoff_factor: float = 2.0,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        configured_model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        
        # Build candidate list starting with the configured model, followed by fallbacks
        candidate_models = [configured_model] + [
            m for m in DEFAULT_MODEL_FALLBACKS if m != configured_model
        ]
        self.candidate_models = candidate_models
        self.max_retries_per_model = max_retries_per_model
        self.backoff_factor = backoff_factor

    def generate_earnings_recommendations(self, earnings_data: Dict[str, any]) -> Dict[str, str]:
        """Generate quarterly earnings analysis with automatic retries across candidate models."""
        return self._generate(
            lambda: self._build_earnings_prompt(earnings_data),
            "quarterly AI earnings analysis",
        )

    def generate_index_recommendations(self, report: Dict[str, any]) -> Dict[str, str]:
        """Generate next-session recommendations from an index watch report (src/index_watch.py)."""
        return self._generate(
            lambda: self._build_index_prompt(report),
            f"{report['index'].name} AI recommendations",
        )

    def _generate(self, build_prompt: Callable[[], str], what: str) -> Dict[str, str]:
        """Run a prompt through the candidate models with retries; returns raw text and HTML."""
        if not self.api_key:
            logger.info("No GEMINI_API_KEY found. Skipping %s.", what)
            return {
                "raw_text": f"Gemini API key not configured. Add GEMINI_API_KEY to your repository secrets or .env to enable {what}.",
                "html": f"<p><em>Gemini API key not configured. Add <code>GEMINI_API_KEY</code> to enable {what}.</em></p>",
            }

        prompt = build_prompt()
        last_error = None

        for model_idx, model_name in enumerate(self.candidate_models):
            logger.info("Attempting %s with model: %s (model %d/%d)", what, model_name, model_idx + 1, len(self.candidate_models))

            for attempt in range(1, self.max_retries_per_model + 1):
                try:
                    ai_text = self._call_gemini_api(model_name, prompt)
                    if ai_text and ai_text.strip():
                        logger.info("Successfully generated %s using model: %s", what, model_name)
                        html_output = markdown.markdown(
                            ai_text,
                            extensions=["extra", "sane_lists", "nl2br"],
                        )
                        return {
                            "raw_text": ai_text,
                            "html": html_output,
                        }
                except Exception as exc:
                    last_error = exc
                    err_str = str(exc)
                    is_transient = any(
                        code in err_str
                        for code in ["503", "429", "500", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "high demand", "timed out"]
                    )

                    if attempt < self.max_retries_per_model and is_transient:
                        sleep_seconds = (self.backoff_factor ** attempt) + (attempt * 0.5)
                        logger.warning(
                            "[%s] Transient error on attempt %d/%d: %s. Retrying in %.1fs...",
                            model_name,
                            attempt,
                            self.max_retries_per_model,
                            exc,
                            sleep_seconds,
                        )
                        time.sleep(sleep_seconds)
                    else:
                        logger.warning(
                            "[%s] Exhausted attempts for %s: %s",
                            model_name,
                            what,
                            exc,
                        )
                        break

        logger.error("All Gemini candidate models failed for %s. Last error: %s", what, last_error)
        return {
            "raw_text": f"Failed to generate Gemini {what}: {last_error}",
            "html": f"<p style='color: #dc2626;'><strong>Gemini Generation Error:</strong> {last_error}<br><small>Tried models: {', '.join(self.candidate_models)}</small></p>",
        }

    def _build_index_prompt(self, report: Dict[str, any]) -> str:
        """Construct the index watch prompt: index context, year leaders and day laggards."""
        from src.index_watch import pct

        index = report["index"]
        bench = report.get("benchmark")
        lines = [
            "You are an expert quantitative financial analyst and personal portfolio advisor.",
            f"Here is today's {index.name} briefing for the close of {report['day']:%A %B %d, %Y} "
            f"({report['members']} members, prices in {index.currency}).",
            "Review the tables below (returns over 1 day, 1 week, 1 month and year to date) and provide "
            "actionable recommendations for tomorrow's trading session.",
            "",
            "### INDEX CONTEXT",
        ]
        if bench:
            lines.append(
                f"- {index.name} ({index.benchmark}): 1D={pct(bench.day)}, 1W={pct(bench.week)}, "
                f"1M={pct(bench.month)}, YTD={pct(bench.ytd)}"
            )
        lines.append(
            f"- Breadth today: {report['advancers']} advancers, {report['decliners']} decliners, "
            f"median member move {pct(report.get('median_day'))}"
        )

        def table(title: str, rows) -> None:
            lines.extend([
                "",
                f"### {title}",
                f"{'Ticker':<10} | {'Company':<32} | {'Close':>10} | {'1D %':>8} | {'1W %':>8} | {'1M %':>8} | {'YTD %':>8}",
                "-" * 100,
            ])
            for r in rows:
                lines.append(
                    f"{r.ticker:<10} | {r.company[:32]:<32} | {r.close:>10,.2f} | {pct(r.day):>8} | "
                    f"{pct(r.week):>8} | {pct(r.month):>8} | {pct(r.ytd):>8}"
                )

        table(f"TOP {len(report['top'])} OF THE YEAR (year to date)", report["top"])
        table(f"BOTTOM {len(report['bottom'])} OF THE DAY", report["bottom"])

        lines.extend([
            "",
            "### INSTRUCTIONS FOR YOUR ANALYSIS & RECOMMENDATIONS:",
            f"1. **Market Context & Sentiment**: Briefly summarize how the {index.name} traded today and this year, using the index returns and breadth.",
            "2. **Top Setups & Opportunities (For Tomorrow)**: Highlight 2 to 4 specific stocks from the tables with strong momentum, trend continuation, or attractive risk/reward entry points (a sharp one-day drop in a strong yearly leader counts).",
            "3. **Risks & Pullbacks**: Identify tickers showing significant weakness, overextension, or potential support breakdowns.",
            "4. **Actionable Checklist for Tomorrow**: 3 concise bullet points outlining key catalysts or price levels to watch tomorrow morning.",
            "",
            "Keep the tone direct, professional, highly analytical, and easy to read in under 2 minutes. Use bold formatting and clean bullet points.",
        ])
        return "\n".join(lines)

    def _build_earnings_prompt(self, data: Dict[str, any]) -> str:
        """Construct prompt summarizing 5-quarter financial performance across watchlist."""
        q_labels = data.get("quarter_labels", [])
        q_str = ", ".join(q_labels)
        
        prompt_lines = [
            "You are a Senior Equity Research Analyst and Portfolio Strategist.",
            f"Here is the 5-Quarter Financial Performance Briefing for our stock watchlist as of {data.get('report_date', 'Today')}.",
            f"Analyzed Quarters: {q_str}",
            "",
            "### 🏆 TOP 5-QUARTER REVENUE GROWTH LEADERS",
        ]

        for leader in data.get("top_growth_leaders", []):
            growth_pct = f"{leader.revenue_growth_5q_pct:+.1f}%" if leader.revenue_growth_5q_pct is not None else "N/A"
            prompt_lines.append(f"- {leader.symbol} ({leader.name}): 5-Quarter Revenue Growth = {growth_pct}, Latest Rev = {leader.quarters[0].revenue_str if leader.quarters else 'N/A'}")

        prompt_lines.extend([
            "",
            "### 📊 WATCHLIST EARNINGS MATRIX BY CATEGORY",
        ])

        for cat in data.get("categories", []):
            prompt_lines.append(f"\n#### Category: {cat['name']}")
            for t in cat.get("tickers", []):
                if not t.is_valid:
                    continue
                q_summary = []
                for q in t.quarters:
                    rev = q.revenue_str
                    eps = f"EPS ${q.eps:.2f}" if q.eps is not None else "EPS N/A"
                    surp = f"Surprise {q.eps_surprise_pct:+.1f}%" if q.eps_surprise_pct is not None else ""
                    q_summary.append(f"{q.quarter_label}: Rev {rev}, {eps} {surp}".strip())
                prompt_lines.append(f"- **{t.symbol}** ({t.name}): " + " | ".join(q_summary))

        prompt_lines.extend([
            "",
            "### INSTRUCTIONS FOR YOUR QUARTERLY EARNINGS ANALYSIS:",
            "1. **5-Quarter Macro & Sector Trajectory**: Analyze overall revenue, earnings, and margin momentum across categories (e.g. Semiconductors & AI vs Canadian Banks vs Industrials).",
            "2. **Top Performers & Revenue Acceleration**: Highlight top 3 companies demonstrating extraordinary growth acceleration, margin expansion, or EPS beat consistency.",
            "3. **Deceleration & Red Flags**: Identify any companies showing revenue stagnation, shrinking profit margins, or consecutive earnings misses over the past 5 quarters.",
            "4. **Strategic Trimester Portfolio Checklist**: 3 actionable key priorities for the upcoming 3-month period.",
            "",
            "Keep the analysis concise, quantitative, professional, and visually structured with clear headers and bullet points.",
        ])

        return "\n".join(prompt_lines)

    def _call_gemini_api(self, model_name: str, prompt: str) -> str:
        """Call Gemini API using either google-genai or google-generativeai."""
        try:
            from google import genai
            
            client = genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            return response.text or ""
        except ImportError:
            import google.generativeai as legacy_genai
            legacy_genai.configure(api_key=self.api_key)
            model = legacy_genai.GenerativeModel(model_name)
            response = model.generate_content(prompt)
            return response.text or ""
