# Invest Tools 📈🤖

An automated stock market monitoring, performance matrix tracking, and AI advisory tool designed for daily investment decision-making.

Every day after market close (at **7:00 PM Montreal / Eastern Time**), a scheduled **GitHub Action** runs automatically to:
1. Query **Yahoo Finance (`yfinance`)** for 100% **free market data** (no API key required).
2. Calculate performance returns across multiple timeframes (**1-Day / Today**, **1-Week**, **1-Month**, **3-Months / Trimester**, **Year-to-Date / YTD**).
3. Benchmark your watchlist against the **S&P 500 (`^GSPC`)**, **S&P/TSX Composite (`^GSPTSE`)**, and **Nasdaq 100 (`^NDX`)**.
4. Generate actionable next-day trading recommendations and setups using **Google Gemini AI**.
5. Dispatch a responsive HTML briefing email directly to your inbox.

```mermaid
flowchart TD
    A[🕒 Scheduled GitHub Action\nEvery Day at 7:00 PM Montreal] --> B[📋 Load Watchlist\nconfig/watchlist.json]
    B --> C[🆓 Yahoo Finance Data Engine\nFree & No API Key Required]
    C --> D[📐 Matrix Performance Analyzer\n1D, 1W, 1M, 3M, YTD Returns]
    D --> E[⚡ Google Gemini AI Advisor\nAnalyzes Table & Generates Daily Recs]
    E --> F[📧 HTML Template Renderer\nJinja2 Email Digest]
    F --> G[🚀 SMTP Dispatcher\nDelivers Daily Briefing to Inbox]
```

---

## 🆓 Free Stock Market Data Source

This project uses **Yahoo Finance via the `yfinance` library**:
- ✅ **100% Free**: No subscription, no credit card, and **no API key needed** for stock market quotes.
- ✅ **Global & Canadian Asset Coverage**: Supports US equities (`NVDA`, `AMD`, `VRT`), Canadian TSX & TSX Venture equities (`RY.TO`, `TD.TO`, `PNG.V`, `HPS-A.TO`), ETFs (`QTUM`, `SPY`), and major indices (`^GSPC`, `^GSPTSE`).
- ✅ **Multi-Timeframe Returns**: Automatically calculates 1-Day, 1-Week, 1-Month, 3-Month, and YTD performance.

> [!NOTE]
> For the **AI Recommendations**, the project uses **Google Gemini** on the **free tier** via [Google AI Studio](https://aistudio.google.com/). It includes **built-in exponential backoff retries** and an **automatic model fallback chain** (`gemini-2.5-flash` → `gemini-2.0-flash` → `gemini-1.5-flash` → `gemini-2.5-pro` → `gemini-1.5-pro`) to seamlessly handle temporary high-demand spikes (503 / 429 errors).

---

## ⚙️ How to Configure Your GitHub Repository

To run the automated briefing every day at 7:00 PM Montreal time, configure your GitHub repository settings as follows:

### Step 1: Add GitHub Repository Secrets
1. Open your repository on GitHub.
2. Click **Settings** (top menu bar).
3. In the left sidebar, click **Secrets and variables** → **Actions**.
4. Click the green **New repository secret** button.
5. Add each of the following secrets:

| Secret Name | Required | What to Enter / Where to Get It |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | **Yes** | Your free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/) |
| `SMTP_HOST` | **Yes** | SMTP server address (e.g. `smtp.gmail.com` for Gmail or `smtp-mail.outlook.com` for Outlook) |
| `SMTP_PORT` | **Yes** | `587` (standard TLS port) |
| `SMTP_USER` | **Yes** | Your email address (e.g. `your_email@gmail.com`) |
| `SMTP_PASSWORD` | **Yes** | Your email **App Password** *(see instructions below)* |
| `REPORT_RECIPIENTS` | **Yes** | Destination email address to receive reports (e.g. `your_email@gmail.com`) |

> [!TIP]
> **How to create a Gmail App Password:**
> 1. Go to your [Google Account Security Settings](https://myaccount.google.com/security).
> 2. Ensure **2-Step Verification** is turned ON.
> 3. Go to [App Passwords](https://myaccount.google.com/apppasswords).
> 4. Create a new App Password named `Invest Tools` and copy the 16-character code into the `SMTP_PASSWORD` secret in GitHub.

---

### Step 2: Ensure GitHub Actions Permissions Are Enabled
1. In your GitHub repository, go to **Settings** → **Actions** → **General**.
2. Under **Actions permissions**, select:  
   🔘 **Allow all actions and reusable workflows**
3. Under **Workflow permissions**, select:  
   🔘 **Read repository contents and packages permissions**
4. Click **Save**.

---

### Step 3: Trigger a Test Run in GitHub Actions
You do not need to wait until 7:00 PM to test:
1. Click the **Actions** tab at the top of your GitHub repository.
2. In the left sidebar, click **Daily Stock Market Briefing**.
3. On the right side, click the **Run workflow** button → click **Run workflow**.
4. The Action will run and send the daily briefing email with the table and Gemini AI recommendations.

---

## 📊 Daily Email Briefing Structure

The email delivered to your inbox contains:

1. **KPI Overview**: Today's benchmark return vs your watchlist average 1D return, top gainer, and top pullback.
2. **Benchmarks & Indices Table**: Multi-timeframe performance of the **S&P 500**, **S&P/TSX Composite**, and **Nasdaq 100**.
3. **Monitored Stocks Matrix Table**:
   - **Columns**: Timeframes (**Current Price**, **1-Day / Today**, **1-Week**, **1-Month**, **3-Months**, **Year-to-Date / YTD**).
   - **Rows**: Monitored stocks categorized by sector.
4. **⚡ Gemini AI Analysis & Recommendations Section**:
   - **Market Sentiment & Context**: Macro summary comparing market indices and watchlist momentum.
   - **Opportunities for Tomorrow**: 2–4 high-conviction momentum, breakout, or bounce setups.
   - **Watchlist Risks**: Stocks experiencing weakness, volume exhaustion, or breakdown risks.
   - **Actionable Next-Day Checklist**: Key price levels and catalysts to monitor tomorrow morning.

---

## 📁 Repository Structure

```text
invest-tools/
├── .github/
│   └── workflows/
│       └── daily_report.yml   # Scheduled GitHub Action (7:00 PM Montreal / 23:00 UTC)
├── config/
│   └── watchlist.json         # Configurable stock list (30 target stocks + benchmarks)
├── src/
│   ├── __init__.py
│   ├── ai_advisor.py          # Gemini AI market analysis & daily recommendations
│   ├── analyzer.py            # Return metrics & statistics calculator
│   ├── data_fetcher.py        # Free Yahoo Finance data extraction layer
│   ├── mailer.py              # SMTP email dispatcher
│   └── reporter.py            # Jinja2 HTML email renderer
├── templates/
│   └── weekly_report.html     # Responsive HTML email template
├── .env.example               # Environment variables template
├── main.py                    # Main CLI entrypoint
├── requirements.txt           # Python dependencies
└── README.md                  # Project documentation
```

---

## 💻 Local Testing & Usage

If you wish to test or run the script on your local computer:

```bash
# 1. Clone the repository
git clone https://github.com/your-username/invest-tools.git
cd invest-tools

# 2. Create virtual environment
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Preview report in browser with Gemini AI recommendations (no email sent):
python main.py --dry-run --preview

# 5. Quick test without calling Gemini AI:
python main.py --dry-run --preview --skip-ai
```

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.