# Invest Tools

A modular suite of Python tools designed for personal investing, market monitoring, portfolio tracking, and automated reporting.

---

## 📌 Project Overview

**Invest Tools** automates market analysis workflows for retail investors. The primary module is an **Automated Weekly Stock Reporting System** that tracks a custom watchlist, fetches market performance data using **Yahoo Finance (`yfinance`)**, compiles a summary with HTML email templating, and dispatches weekly digests.

```mermaid
flowchart LR
    A[Watchlist\nstocks.json] --> B[Yahoo Finance Engine\nyfinance API]
    B --> C[Performance Analyzer\n1W, 1M, 3M, YTD %]
    C --> D[Email Template Engine\nJinja2 / HTML]
    D --> E[Email Dispatcher\nSMTP / SendGrid]
    E --> F[Weekly Inbox Delivery\nEvery Weekend]
```

---

## 🚀 Key Features

- **Custom Watchlist Management**: Define and categorize assets (stocks, ETFs, indices, crypto) via JSON configuration.
- **Yahoo Finance Data Engine**: Leverages `yfinance` for fast market data retrieval (closing prices, volume, multi-timeframe percentage changes, 52-week high/low).
- **Multi-Timeframe Performance Analysis**:
  - **1 Week (1W)**: Short-term momentum
  - **1 Month (1M)**: Monthly trajectory
  - **1 Quarter / Trimester (3M)**: Medium-term trend
  - **Year-To-Date (YTD)** & **52-Week Range**: Macro context
  - **Benchmark Comparison**: Relative performance against S&P 500 (`^GSPC`) or Nasdaq 100 (`^NDX`).
- **Responsive HTML Email Reports**: Clean, color-coded visual digest (green/red badges, summary cards, sortable performance tables).
- **Scheduled Automation**: Ready for automated execution via GitHub Actions, cron job, or Windows Task Scheduler.

---

## 🛠️ Architecture & Workflow

### 1. Data Sources
- **Watchlist (`config/watchlist.json`)**: Configurable list of tickers with custom tags (e.g., Tech, Dividend, Growth, Value).
- **Market Data Provider**: [Yahoo Finance](https://finance.yahoo.com/) via the [`yfinance`](https://github.com/ranaroussi/yfinance) library.

### 2. Execution Pipeline
1. **Load Watchlist**: Parse target tickers and user configurations.
2. **Fetch Historical Data**: Query Yahoo Finance for historical OHLCV data across required lookback periods (7d, 30d, 90d, 1y).
3. **Compute Metrics**:
   $$\Delta\% = \frac{P_{\text{current}} - P_{\text{start}}}{P_{\text{start}}} \times 100$$
4. **Generate HTML Report**: Render dynamic Jinja2 template with styled tables, KPIs, top gainers/losers, and benchmark metrics.
5. **Send Email**: Dispatch the HTML email via secure SMTP (e.g., Gmail, Outlook) or transactional email APIs.

---

## 📁 Repository Structure

```text
invest-tools/
├── config/
│   ├── watchlist.json         # List of monitored tickers & categories
│   └── settings.yaml          # Email recipient & reporting settings
├── src/
│   ├── __init__.py
│   ├── data_fetcher.py        # Yahoo Finance data extraction layer
│   ├── analyzer.py            # Return calculations & performance metrics
│   ├── reporter.py            # HTML template rendering
│   └── mailer.py              # SMTP email dispatcher
├── templates/
│   └── weekly_report.html     # Responsive HTML email template
├── .env.example               # Environment variable template
├── main.py                    # Entrypoint script
├── requirements.txt           # Python dependencies
└── README.md                  # Project documentation
```

---

## ⚙️ Configuration

### 1. Watchlist Definition (`config/watchlist.json`)
```json
{
  "benchmark": "^GSPC",
  "tickers": [
    { "symbol": "AAPL", "category": "Tech / Growth", "notes": "Core position" },
    { "symbol": "MSFT", "category": "Tech / Growth", "notes": "Cloud & AI" },
    { "symbol": "NVDA", "category": "Semiconductors", "notes": "AI Infrastructure" },
    { "symbol": "SCHD", "category": "ETF / Dividend", "notes": "Income bucket" },
    { "symbol": "SPY",  "category": "Index / Benchmark", "notes": "S&P 500" }
  ]
}
```

### 2. Environment Variables (`.env`)
```env
# Email Configuration (SMTP)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
REPORT_RECIPIENTS=your_email@gmail.com

# Report Settings
REPORT_TITLE=Weekly Market & Watchlist Digest
BENCHMARK_TICKER=^GSPC
```

---

## 🚦 Getting Started

### Prerequisites
- Python 3.10+
- A Yahoo Finance compatible network connection

### Installation
```bash
# 1. Clone the repository
git clone https://github.com/your-username/invest-tools.git
cd invest-tools

# 2. Create and activate a virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Sample `requirements.txt`
```text
yfinance>=0.2.40
pandas>=2.2.0
jinja2>=3.1.4
python-dotenv>=1.0.1
pydantic>=2.7.0
```

### Usage
```bash
# Run the weekly report generator and send email
python main.py

# Preview HTML report locally without sending email
python main.py --dry-run --preview
```

---

## ⏱️ Automation / Scheduling

### Option A: GitHub Actions (Recommended)
Set up a weekly workflow in `.github/workflows/weekly_report.yml` to trigger every Saturday at 08:00 UTC:
```yaml
name: Weekly Stock Report

on:
  schedule:
    - cron: '0 8 * * 6' # Saturdays at 08:00 UTC
  workflow_dispatch:

jobs:
  report:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run Report
        env:
          SMTP_HOST: ${{ secrets.SMTP_HOST }}
          SMTP_PORT: ${{ secrets.SMTP_PORT }}
          SMTP_USER: ${{ secrets.SMTP_USER }}
          SMTP_PASSWORD: ${{ secrets.SMTP_PASSWORD }}
          REPORT_RECIPIENTS: ${{ secrets.REPORT_RECIPIENTS }}
        run: python main.py
```

### Option B: Linux Cron Job
```bash
# Run every Saturday at 9:00 AM
0 9 * * 6 cd /path/to/invest-tools && ./venv/bin/python main.py >> report.log 2>&1
```

---

## 🗺️ Roadmap & Future Tools

- [x] **Reporting Module**: Yahoo Finance data pipeline & weekly email digest.


---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.