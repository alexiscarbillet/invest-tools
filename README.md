# Invest Tools 📈💱🤖

A modular suite of automated financial tools for personal investing, equity portfolio tracking, currency conversion analysis, and quarterly earnings tracking.

---

## 🛠️ Modules Overview

### 1. 💱 Forex Currency Conversion Matrix (`currency_reporter.py`)
- Generates an $N \times N$ **cross-currency conversion matrix** between **Euro (EUR)**, **Canadian Dollar (CAD)**, and **US Dollar (USD)**.
- Tracks 1-Day, 1-Week, 1-Month, and YTD exchange rate momentum and 52-week ranges.
- Includes a **Quick Conversion Reference Guide** ($10, $50, $100, $500, $1,000, $5,000).
- Includes **Gemini AI FX Macro Analysis** (central bank interest rate divergence, oil/commodity impact on CAD, and budget conversion levels).

### 2. 🗓️ 5-Quarter Watchlist Earnings Briefing (`quarterly_earnings_reporter.py`)
- Scheduled **once every 3 months** (1st day of Jan, Apr, Jul, Oct at 7:00 PM Eastern / 23:00 UTC).
- Fetches financial statement data for the **past 5 quarters** from **Yahoo Finance** for every stock in `watchlist.json`.
- **Persistent SQLite Database (`data/earnings.db`)**: Automatically records and upserts every quarter's financial metrics into SQLite so you maintain a permanent multi-year timeline even as Yahoo Finance rolls off older quarters.
- Displays side-by-side quarterly comparisons for **Revenue ($B/$M)**, **YoY Revenue Growth %**, **Net Income**, **Operating Margins %**, **Diluted EPS**, and **EPS Surprise / Beat %**.
- Includes **Gemini AI Quarterly Synthesis**: sector trajectory, top 5-quarter revenue growth leaders, profit margin expansion trends, and strategic checklist for the upcoming trimester.

### 3. 📋 Nasdaq-100 & TSX Stocks to Watch (`index_watch.py`)
- Two separate weekday newsletters, after the close: **Nasdaq-100** (21:30 UTC) and **S&P/TSX Composite** (21:45 UTC).
- Takes the current index members from Wikipedia and their adjusted closes from **Yahoo Finance**.
- Lists the **top 50 of the year** (year to date) and the **bottom 20 of the day**, with 1-week and 1-month returns, the index's own move and breadth (advancers / decliners).
- **Gemini AI** recommendations for the next session: market context, top setups, risks and a checklist for tomorrow.
- Both emails share one template (`templates/index_watch.html`); the list is also shown in the workflow run's summary and never committed.

```mermaid
flowchart TD
    subgraph S2 [Module 1: Currency Conversion Matrix]
        A2[GitHub Action: Daily] --> B2[Forex Tickers EUR/CAD/USD]
        B2 --> C2[Yahoo Finance FX Engine]
        C2 --> D2[Cross-Rate Matrix Generator]
        D2 --> E2[Gemini AI Macro FX Insights]
        E2 --> F2[Email HTML Matrix Digest]
    end

    subgraph S3 [Module 2: 5-Quarter Watchlist Earnings]
        A3[GitHub Action: Every 3 Months] --> B3[watchlist.json]
        B3 --> C3[Yahoo Finance Quarterly Statements]
        C3 --> DB[(SQLite DB data/earnings.db)]
        DB --> D3[5-Quarter Financial Matrix]
        D3 --> E3[Gemini AI Quarterly Synthesis]
        E3 --> F3[Email HTML Earnings Briefing]
    end
```

---

## 🆓 Free Data Sources & AI

- **Yahoo Finance (`yfinance`)**: **100% Free** — No subscription, no credit card, and **no API key** required for stock quotes, quarterly financial statements, and forex rates.
- **SQLite Database (`sqlite3`)**: **100% Free & Local** — Built into Python standard library for zero-dependency historical earnings storage.
- **Google Gemini AI**: Free tier via [Google AI Studio](https://aistudio.google.com/) with built-in **exponential retries** and an **automatic model fallback chain** (`gemini-2.5-flash` → `gemini-2.0-flash` → `gemini-1.5-flash` → `gemini-2.5-pro` → `gemini-1.5-pro`) to handle peak-demand 503 errors smoothly.

---

## ⚙️ How to Configure Your GitHub Repository

To run the automated emails, configure your GitHub repository secrets:

### Step 1: Add GitHub Repository Secrets
1. Go to your GitHub repository.
2. Click **Settings** (top menu bar).
3. In the left sidebar, click **Secrets and variables** → **Actions**.
4. Click the green **New repository secret** button.
5. Add the following secrets:

| Secret Name | Required | Description / Where to Get It |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | **Yes** | Free API key from [Google AI Studio](https://aistudio.google.com/) |
| `SMTP_HOST` | **Yes** | SMTP server (e.g. `smtp.gmail.com` for Gmail or `smtp-mail.outlook.com` for Outlook) |
| `SMTP_PORT` | **Yes** | `587` (standard TLS port) |
| `SMTP_USER` | **Yes** | Your email address (e.g. `your_email@gmail.com`) |
| `SMTP_PASSWORD` | **Yes** | Your email **App Password** *(see tip below)* |
| `REPORT_RECIPIENTS` | **Yes** | Recipient email address(es) to receive briefings (comma-separated for multiple: e.g. `alice@example.com, bob@example.com`) |

> [!TIP]
> **How to create a Gmail App Password:**
> 1. Go to your [Google Account Security Settings](https://myaccount.google.com/security).
> 2. Ensure **2-Step Verification** is enabled.
> 3. Go to [App Passwords](https://myaccount.google.com/apppasswords).
> 4. Create an App Password named `Invest Tools` and paste the 16-character code into `SMTP_PASSWORD` in GitHub.

---

### Step 2: Ensure GitHub Actions Permissions Are Enabled
1. Go to **Settings** → **Actions** → **General**.
2. Under **Actions permissions**, select:  
   🔘 **Allow all actions and reusable workflows**
3. Under **Workflow permissions**, select:  
   🔘 **Read repository contents and packages permissions**
4. Click **Save**.

---

### Step 3: Trigger a Manual Test Run
1. Go to the **Actions** tab in your GitHub repository.
2. Select **Daily Currency & Forex Matrix**, **5-Quarter Watchlist Earnings Briefing**, **Nasdaq-100 stocks to watch**, or **TSX stocks to watch** on the left.
3. Click the **Run workflow** dropdown button on the right → click **Run workflow**.

---

## 📁 Repository Structure

```text
invest-tools/
├── .github/
│   └── workflows/
│       ├── currency_report.yml       # Scheduled currency matrix briefing
│       ├── nasdaq_watch.yml          # Weekday Nasdaq-100 newsletter
│       ├── quarterly_report.yml      # Scheduled 5-quarter earnings briefing (Every 3 Months)
│       └── tsx_watch.yml             # Weekday S&P/TSX Composite newsletter
├── config/
│   └── watchlist.json                # Monitored stock tickers & benchmarks
├── data/
│   └── earnings.db                   # Persistent SQLite quarterly earnings database
├── src/
│   ├── __init__.py
│   ├── ai_advisor.py                 # Gemini AI index & earnings analysis (retries + model fallback)
│   ├── currency_fetcher.py           # Forex exchange rates & cross-rate matrix
│   ├── data_fetcher.py               # Free Yahoo Finance stock data extraction
│   ├── earnings_analyzer.py          # 5-quarter earnings history analyzer
│   ├── earnings_db.py                # Persistent SQLite database manager for earnings history
│   ├── earnings_fetcher.py           # Yahoo Finance quarterly statements & EPS surprise fetcher
│   ├── index_watch.py                # Index members, ranking and Markdown for the index watch
│   ├── mailer.py                     # SMTP email dispatcher
│   └── reporter.py                   # Jinja2 HTML email renderer
├── templates/
│   ├── currency_report.html          # Responsive currency matrix HTML template
│   ├── index_watch.html              # Shared Nasdaq-100 / TSX newsletter template
│   └── quarterly_earnings_report.html# Responsive 5-quarter earnings HTML template
├── .env.example                      # Environment variables template
├── currency_reporter.py              # Currency matrix CLI entrypoint
├── quarterly_earnings_reporter.py    # 5-Quarter Watchlist Earnings CLI entrypoint
├── index_watch.py                    # Index watch CLI: index_watch.py nasdaq | tsx
├── tests/                            # unittest coverage (python -m unittest discover -s tests)
├── pyproject.toml / uv.lock          # dependencies; uv.lock pins exact versions with hashes
└── README.md                         # Project documentation
```

---

## 💻 Local Testing & Usage

```bash
# 1. Install the locked dependencies (needs uv: https://docs.astral.sh/uv/)
uv sync --locked

# 2. Preview Currency Conversion Matrix in browser (no email sent):
uv run python currency_reporter.py --dry-run --preview

# 3. Preview 5-Quarter Watchlist Earnings Briefing & save to SQLite DB (no email sent):
uv run python quarterly_earnings_reporter.py --dry-run --preview

# 4. Run Earnings Briefing for custom quarter length or custom DB file:
python quarterly_earnings_reporter.py --quarters 4 --db data/earnings.db --dry-run --preview

# 5. Preview the Nasdaq-100 or TSX newsletter (writes output/<index>_watch.html and .md, no email sent):
uv run python index_watch.py nasdaq --dry-run --preview
uv run python index_watch.py tsx --dry-run --preview --skip-ai
```

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.