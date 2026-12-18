import unittest
from datetime import date

import pandas as pd

from src import index_watch
from src.ai_advisor import GeminiStockAdvisor
from src.reporter import ReportGenerator


def prices(rows):
    """{date: {ticker: close}} -> DataFrame like yfinance's Close."""
    return pd.DataFrame.from_dict(rows, orient="index").set_index(pd.to_datetime(list(rows)))


class RankTest(unittest.TestCase):
    def setUp(self):
        self.names = {"AAA": "Alpha", "BBB": "Beta", "CCC": "Gamma", "NEW": "Newcomer"}
        self.data = prices({
            "2025-12-30": {"AAA": 100, "BBB": 100, "CCC": 50, "NEW": None},
            "2025-12-31": {"AAA": 100, "BBB": 200, "CCC": 50, "NEW": None},
            "2026-06-01": {"AAA": 150, "BBB": 220, "CCC": 60, "NEW": 10},
            "2026-12-04": {"AAA": 300, "BBB": 180, "CCC": 75, "NEW": 12},
            "2026-12-07": {"AAA": 270, "BBB": 189, "CCC": 75, "NEW": 13},
        })

    def test_year_to_date_and_day(self):
        top, bottom, day = index_watch.rank(self.data, self.names, 2026)
        self.assertEqual(day.isoformat(), "2026-12-07")
        self.assertEqual([r.ticker for r in top], ["AAA", "CCC", "BBB"])  # NEW has no 2025 close
        self.assertAlmostEqual(top[0].ytd, 1.7)   # 100 -> 270
        self.assertAlmostEqual(top[0].day, -0.1)  # 300 -> 270
        self.assertIsNone(top[0].week)            # fewer than 6 closes
        self.assertEqual([r.ticker for r in bottom], ["AAA", "CCC", "BBB"])

    def test_labels_replace_yahoo_symbols(self):
        top, _, _ = index_watch.rank(self.data, self.names, 2026, labels={"AAA": "AAA.B"})
        self.assertEqual(top[0].ticker, "AAA.B")

    def test_week_and_month(self):
        days = pd.bdate_range("2025-12-01", periods=40)
        frame = pd.DataFrame({"X": [100 + i for i in range(40)]}, index=days)
        top, _, _ = index_watch.rank(frame, {}, 2026)
        self.assertAlmostEqual(top[0].week, 139 / 134 - 1)
        self.assertAlmostEqual(top[0].month, 139 / 118 - 1)

    def test_limits(self):
        many = {f"T{i:03}": {"2025-12-31": 100, "2026-01-02": 100 + i, "2026-01-05": 100 + 2 * i - (i % 7)}
                for i in range(1, 101)}
        frame = pd.DataFrame(many).set_index(pd.to_datetime(["2025-12-31", "2026-01-02", "2026-01-05"]))
        top, bottom, _ = index_watch.rank(frame, {}, 2026)
        self.assertEqual((len(top), len(bottom)), (50, 20))
        self.assertEqual(top[0].ticker, "T100")
        self.assertTrue(all(a.day <= b.day for a, b in zip(bottom, bottom[1:])))

    def test_needs_history(self):
        with self.assertRaises(RuntimeError):
            index_watch.rank(self.data.iloc[:2], self.names, 2026)

    def test_breadth(self):
        b = index_watch.breadth(self.data)
        self.assertEqual((b["advancers"], b["decliners"]), (2, 1))  # NEW and BBB up, AAA down, CCC flat


class IndexTest(unittest.TestCase):
    def test_yahoo_symbols(self):
        self.assertEqual(index_watch.INDEXES["tsx"].yahoo_symbol("BBD.B"), "BBD-B.TO")
        self.assertEqual(index_watch.INDEXES["tsx"].yahoo_symbol("AP.UN"), "AP-UN.TO")
        self.assertEqual(index_watch.INDEXES["nasdaq"].yahoo_symbol(" AAPL "), "AAPL")


class OutputTest(unittest.TestCase):
    def setUp(self):
        Row = index_watch.Row
        self.report = {
            "index": index_watch.INDEXES["tsx"],
            "day": date(2026, 12, 7),
            "members": 220,
            "benchmark": Row("^GSPTSE", "S&P/TSX Composite", 0.12, -0.004, 25000.0, 0.01, 0.03),
            "top": [Row("AAA.B", "Alpha & Co", 1.7, -0.1, 270.0, 0.05, None)],
            "bottom": [Row("BBB", "Beta", -0.055, -0.2, 189.0)],
            "advancers": 120, "decliners": 95, "median_day": 0.002,
        }

    def test_markdown(self):
        text = index_watch.markdown(self.report)
        self.assertIn("# S&P/TSX Composite: stocks to watch", text)
        self.assertIn("## Top 1 of 2026 (year to date)", text)
        self.assertIn("| 1 | AAA.B | Alpha & Co | +170.0 % | -10.0 % | 270.00 |", text)
        self.assertIn("120 up, 95 down", text)
        self.assertIn("Not investment advice", text)

    def test_shared_template(self):
        for key in ("nasdaq", "tsx"):
            report = dict(self.report, index=index_watch.INDEXES[key])
            html = ReportGenerator().env.get_template("index_watch.html").render(
                subject="s", ai_html="<p>Buy the dip</p>", pct=index_watch.pct, tone=index_watch.tone, **report)
            self.assertIn(f"{index_watch.INDEXES[key].name.replace('&', '&amp;')}: stocks to watch", html)
            self.assertIn('<td class="up">+170.0 %</td>', html)
            self.assertIn("<p>Buy the dip</p>", html)
            self.assertIn("Alpha &amp; Co", html)

    def test_prompt(self):
        prompt = GeminiStockAdvisor(api_key="x")._build_index_prompt(self.report)
        self.assertIn("S&P/TSX Composite (^GSPTSE): 1D=-0.4 %", prompt)
        self.assertIn("AAA.B", prompt)
        self.assertIn("BOTTOM 1 OF THE DAY", prompt)
        self.assertIn("Actionable Checklist for Tomorrow", prompt)

    def test_no_key_skips_gemini(self):
        result = GeminiStockAdvisor(api_key="")
        result.api_key = None
        self.assertIn("not configured", result.generate_index_recommendations(self.report)["raw_text"])


if __name__ == "__main__":
    unittest.main()
