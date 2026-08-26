"""AI analysis and daily recommendations module using Google Gemini with retry & model fallback."""

import logging
import os
import time
from typing import Dict, List, Optional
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
    """Generates daily stock analysis and recommendations with automatic retries and model fallbacks."""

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

    def generate_recommendations(self, report_data: Dict[str, any]) -> Dict[str, str]:
        """Generate daily stock recommendations with automatic retries across candidate models."""
        if not self.api_key:
            logger.info("No GEMINI_API_KEY found. Skipping Gemini AI recommendations.")
            return {
                "raw_text": "Gemini API key not configured. Add GEMINI_API_KEY to your repository secrets or .env to enable daily AI recommendations.",
                "html": "<p><em>Gemini API key not configured. Add <code>GEMINI_API_KEY</code> to enable daily AI recommendations.</em></p>",
            }

        prompt = self._build_prompt(report_data)
        last_error = None

        for model_idx, model_name in enumerate(self.candidate_models):
            logger.info("Attempting AI generation with model: %s (model %d/%d)", model_name, model_idx + 1, len(self.candidate_models))
            
            for attempt in range(1, self.max_retries_per_model + 1):
                try:
                    ai_text = self._call_gemini_api(model_name, prompt)
                    if ai_text and ai_text.strip():
                        logger.info("Successfully generated insights using model: %s", model_name)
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
                            "[%s] Exhausted attempts (or non-retryable error): %s",
                            model_name,
                            exc,
                        )
                        break

            logger.info("Switching to next fallback model in list...")

        logger.error("All Gemini candidate models failed. Last error: %s", last_error)
        fallback_msg = f"Failed to generate Gemini AI insights after testing models ({', '.join(self.candidate_models)}): {last_error}"
        return {
            "raw_text": fallback_msg,
            "html": f"<p style='color: #dc2626;'><strong>Gemini Generation Error:</strong> {last_error}<br><small>Tried models: {', '.join(self.candidate_models)}</small></p>",
        }

    def generate_earnings_recommendations(self, earnings_data: Dict[str, any]) -> Dict[str, str]:
        """Generate quarterly earnings analysis with automatic retries across candidate models."""
        if not self.api_key:
            logger.info("No GEMINI_API_KEY found. Skipping Gemini AI earnings analysis.")
            return {
                "raw_text": "Gemini API key not configured. Add GEMINI_API_KEY to your repository secrets or .env to enable quarterly AI earnings analysis.",
                "html": "<p><em>Gemini API key not configured. Add <code>GEMINI_API_KEY</code> to enable quarterly AI earnings analysis.</em></p>",
            }

        prompt = self._build_earnings_prompt(earnings_data)
        last_error = None

        for model_idx, model_name in enumerate(self.candidate_models):
            logger.info("Attempting AI earnings analysis with model: %s (model %d/%d)", model_name, model_idx + 1, len(self.candidate_models))
            
            for attempt in range(1, self.max_retries_per_model + 1):
                try:
                    ai_text = self._call_gemini_api(model_name, prompt)
                    if ai_text and ai_text.strip():
                        logger.info("Successfully generated earnings insights using model: %s", model_name)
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
                            "[%s] Exhausted attempts for earnings analysis: %s",
                            model_name,
                            exc,
                        )
                        break

        logger.error("All Gemini candidate models failed for earnings analysis. Last error: %s", last_error)
        fallback_msg = f"Failed to generate Gemini AI earnings insights: {last_error}"
        return {
            "raw_text": fallback_msg,
            "html": f"<p style='color: #dc2626;'><strong>Gemini Generation Error:</strong> {last_error}</p>",
        }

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

    def _build_prompt(self, data: Dict[str, any]) -> str:
        """Construct a structured prompt with the market table for Gemini."""
        prompt_lines = [
            "You are an expert quantitative financial analyst and personal portfolio advisor.",
            f"Here is today's stock market performance briefing data for {data.get('report_date', 'Today')}.",
            "Review the performance table below containing returns across multiple timeframes (1-Day, 1-Week, 1-Month, 3-Months, and YTD) and provide actionable daily recommendations for tomorrow's trading session.",
            "",
            "### 📊 BENCHMARK PERFORMANCE",
        ]

        for b in data.get("benchmarks", []):
            prompt_lines.append(
                f"- {b['symbol']} ({b['name']}): Price={b['current_price_str']}, 1D={b['change_1d_str']}, 1W={b['change_1w_str']}, 1M={b['change_1m_str']}, 3M={b['change_3m_str']}, YTD={b['change_ytd_str']}"
            )

        prompt_lines.extend([
            "",
            "### 📈 WATCHLIST TABLE (Stocks & Timeframes)",
            f"{'Symbol':<8} | {'Category':<24} | {'Price':<10} | {'1D %':<8} | {'1W %':<8} | {'1M %':<8} | {'3M %':<8} | {'YTD %':<8} | Notes",
            "-" * 110,
        ])

        for t in data.get("tickers", []):
            if t.get("is_valid"):
                prompt_lines.append(
                    f"{t['symbol']:<8} | {t.get('category',''):<24} | {t['current_price_str']:<10} | {t['change_1d_str']:<8} | {t['change_1w_str']:<8} | {t['change_1m_str']:<8} | {t['change_3m_str']:<8} | {t['change_ytd_str']:<8} | {t.get('notes', '')}"
                )

        prompt_lines.extend([
            "",
            "### INSTRUCTIONS FOR YOUR ANALYSIS & RECOMMENDATIONS:",
            "1. **Market Context & Sentiment**: Briefly summarize overall market conditions based on benchmarks and 1D/1W average return.",
            "2. **Top Setups & Opportunities (For Tomorrow)**: Highlight 2 to 4 specific stocks from the watchlist with strong momentum, trend continuation, or attractive risk/reward entry points.",
            "3. **Watchlist Risks & Pullbacks**: Identify any tickers experiencing significant weakness, overextension, or potential support breakdowns.",
            "4. **Actionable Checklist for Tomorrow**: 3 concise bullet points outlining key catalysts or price levels to watch tomorrow morning.",
            "",
            "Keep the tone direct, professional, highly analytical, and easy to read in under 2 minutes. Use bold formatting and clean bullet points.",
        ])

        return "\n".join(prompt_lines)

