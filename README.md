# Invest Tools 📈💱🤖

A modular suite of automated financial tools for personal investing, equity portfolio tracking, currency conversion analysis, and quarterly earnings tracking.

---

## 🛠️ Modules Overview

### 1. 📊 Daily Stock Market & Watchlist Briefing (`main.py`)
- Scheduled daily at **7:00 PM Montreal / Eastern Time** (23:00 UTC).
- Queries **Yahoo Finance (`yfinance`)** for 100% free market data.
- Generates a **Matrix Table** with timeframes in columns (**1-Day**, **1-Week**, **1-Month**, **3-Months**, **YTD**) and stocks in rows.
- Computes Alpha vs **S&P 500 (`^GSPC`)**, **S&P/TSX Composite (`^GSPTSE`)**, and **Nasdaq 100 (`^NDX`)**.
- Uses **Google Gemini AI** to deliver high-conviction next-day recommendations and checklists.

### 2. 💱 Forex Currency Conversion Matrix (`currency_reporter.py`)
- Generates an $N \times N$ **cross-currency conversion matrix** between **Euro (EUR)**, **Canadian Dollar (CAD)**, and **US Dollar (USD)**.
- Tracks 1-Day, 1-Week, 1-Month, and YTD exchange rate momentum and 52-week ranges.
- Includes a **Quick Conversion Reference Guide** ($10, $50, $100, $500, $1,000, $5,000).
- Includes **Gemini AI FX Macro Analysis** (central bank interest rate divergence, oil/commodity impact on CAD, and budget conversion levels).

### 3. 🗓️ 5-Quarter Watchlist Earnings Briefing (`quarterly_earnings_reporter.py`)
- Scheduled **once every 3 months** (1st day of Jan, Apr, Jul, Oct at 7:00 PM Eastern / 23:00 UTC).
- Fetches financial statement data for the **past 5 quarters** from **Yahoo Finance** for every stock in `watchlist.json`.
- **Persistent SQLite Database (`data/earnings.db`)**: Automatically records and upserts every quarter's financial metrics into SQLite so you maintain a permanent multi-year timeline even as Yahoo Finance rolls off older quarters.
- Displays side-by-side quarterly comparisons for **Revenue ($B/$M)**, **YoY Revenue Growth %**, **Net Income**, **Operating Margins %**, **Diluted EPS**, and **EPS Surprise / Beat %**.
- Includes **Gemini AI Quarterly Synthesis**: sector trajectory, top 5-quarter revenue growth leaders, profit margin expansion trends, and strategic checklist for the upcoming trimester.

```mermaid
flowchart TD
    subgraph S1 [Module 1: Stock Market Briefing]
        A1[GitHub Action: Daily 7:00 PM] --> B1[watchlist.json]
        B1 --> C1[Yahoo Finance API]
        C1 --> D1[Performance Analyzer]
        D1 --> E1[Gemini AI Stock Recs]
        E1 --> F1[Email HTML Delivery]
    end

    subgraph S2 [Module 2: Currency Conversion Matrix]
        A2[GitHub Action: Daily] --> B2[Forex Tickers EUR/CAD/USD]
        B2 --> C2[Yahoo Finance FX Engine]
        C2 --> D2[Cross-Rate Matrix Generator]
        D2 --> E2[Gemini AI Macro FX Insights]
        E2 --> F2[Email HTML Matrix Digest]
    end

    subgraph S3 [Module 3: 5-Quarter Watchlist Earnings]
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
2. Select **Daily Stock Market Briefing**, **Daily Currency & Forex Matrix**, or **5-Quarter Watchlist Earnings Briefing** on the left.
3. Click the **Run workflow** dropdown button on the right → click **Run workflow**.

---

## 📁 Repository Structure

```text
invest-tools/
├── .github/
│   └── workflows/
│       ├── daily_report.yml          # Scheduled stock briefing (7:00 PM Montreal)
│       ├── currency_report.yml       # Scheduled currency matrix briefing
│       └── quarterly_report.yml      # Scheduled 5-quarter earnings briefing (Every 3 Months)
├── config/
│   └── watchlist.json                # Monitored stock tickers & benchmarks
├── data/
│   └── earnings.db                   # Persistent SQLite quarterly earnings database
├── src/
│   ├── __init__.py
│   ├── ai_advisor.py                 # Gemini AI stock & earnings recommendations
│   ├── analyzer.py                   # Return metrics & statistics calculator
│   ├── currency_fetcher.py           # Forex exchange rates & cross-rate matrix
│   ├── data_fetcher.py               # Free Yahoo Finance stock data extraction
│   ├── earnings_analyzer.py          # 5-quarter earnings history analyzer
│   ├── earnings_db.py                # Persistent SQLite database manager for earnings history
│   ├── earnings_fetcher.py           # Yahoo Finance quarterly statements & EPS surprise fetcher
│   ├── mailer.py                     # SMTP email dispatcher
│   └── reporter.py                   # Jinja2 HTML email renderer
├── templates/
│   ├── weekly_report.html            # Responsive stock briefing HTML template
│   ├── currency_report.html          # Responsive currency matrix HTML template
│   └── quarterly_earnings_report.html# Responsive 5-quarter earnings HTML template
├── .env.example                      # Environment variables template
├── main.py                           # Stock briefing CLI entrypoint
├── currency_reporter.py              # Currency matrix CLI entrypoint
├── quarterly_earnings_reporter.py    # 5-Quarter Watchlist Earnings CLI entrypoint
├── pyproject.toml / uv.lock          # dependencies; uv.lock pins exact versions with hashes
└── README.md                         # Project documentation
```

---

## 💻 Local Testing & Usage

```bash
# 1. Install the locked dependencies (needs uv: https://docs.astral.sh/uv/)
uv sync --locked

# 2. Preview Stock Briefing in browser (no email sent):
uv run python main.py --dry-run --preview

# 3. Preview Currency Conversion Matrix in browser (no email sent):
uv run python currency_reporter.py --dry-run --preview

# 4. Preview 5-Quarter Watchlist Earnings Briefing & save to SQLite DB (no email sent):
uv run python quarterly_earnings_reporter.py --dry-run --preview

# 5. Run Earnings Briefing for custom quarter length or custom DB file:
python quarterly_earnings_reporter.py --quarters 4 --db data/earnings.db --dry-run --preview
```

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.