import unittest

import pandas as pd

import nasdaq_watch as nasdaq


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
        top, bottom, day = nasdaq.rank(self.data, self.names, 2026)
        self.assertEqual(day.isoformat(), "2026-12-07")
        self.assertEqual([r.ticker for r in top], ["AAA", "CCC", "BBB"])  # NEW has no 2025 close
        self.assertAlmostEqual(top[0].ytd, 1.7)   # 100 -> 270
        self.assertAlmostEqual(top[0].day, -0.1)  # 300 -> 270
        self.assertEqual([r.ticker for r in bottom], ["AAA", "CCC", "BBB"])

    def test_limits(self):
        many = {f"T{i:03}": {"2025-12-31": 100, "2026-01-02": 100 + i, "2026-01-05": 100 + 2 * i - (i % 7)}
                for i in range(1, 101)}
        frame = pd.DataFrame(many).set_index(pd.to_datetime(["2025-12-31", "2026-01-02", "2026-01-05"]))
        top, bottom, _ = nasdaq.rank(frame, {}, 2026)
        self.assertEqual((len(top), len(bottom)), (50, 20))
        self.assertEqual(top[0].ticker, "T100")
        self.assertTrue(all(a.day <= b.day for a, b in zip(bottom, bottom[1:])))

    def test_needs_history(self):
        with self.assertRaises(RuntimeError):
            nasdaq.rank(self.data.iloc[:2], self.names, 2026)

    def test_markdown(self):
        top, bottom, day = nasdaq.rank(self.data, self.names, 2026)
        text = nasdaq.markdown(top, bottom, day, 4)
        self.assertIn("## Top 3 of 2026 (year to date)", text)
        self.assertIn("| 1 | AAA | Alpha | +170.0 % | -10.0 % | 270.00 |", text)
        self.assertIn("## Bottom 3 of the day", text)
        self.assertIn("Not investment advice", text)


if __name__ == "__main__":
    unittest.main()
