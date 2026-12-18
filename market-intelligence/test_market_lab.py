import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from market_lab import demo_bars, write_bars, read_bars, News, sentiment, features, train_rows, run, simulate, drawdown, report

class MarketLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bars = demo_bars()

    def test_data_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bars.csv"
            write_bars(p, self.bars)
            self.assertEqual(len(read_bars(p)), len(self.bars))

    def test_reject_duplicate_days(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bars.csv"
            write_bars(p, [self.bars[0]] + self.bars)
            with self.assertRaises(ValueError):
                read_bars(p)

    def test_feature_ignores_future_price(self):
        changed = self.bars[:50] + [replace(b, close=b.close * 9) for b in self.bars[50:]]
        self.assertEqual(features(self.bars,49,[]), features(changed,49,[]))

    def test_news_cutoff(self):
        day = self.bars[50].day
        prior = News(datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc), "profit beat")
        same_day = News(datetime.combine(day, datetime.max.time(), tzinfo=timezone.utc), "loss downgrade")
        self.assertEqual(sentiment([prior, same_day], day), 2)

    def test_training_does_not_look_into_test_period(self):
        split = 294
        changed = self.bars[:split] + [replace(b, open=b.open * 5) for b in self.bars[split:]]
        self.assertEqual(train_rows(self.bars, split, []), train_rows(changed, split, []))

    def test_cash_no_short(self):
        result = simulate(self.bars, 290, {i:1.0 for i in range(290,420)}, cap=.25)
        self.assertTrue(all(x["cash"] >= 0 and x["virtual_shares"] >= 0 for x in result["equity"]))
        self.assertGreater(result["final_equity"], 0)

    def test_zero_exposure(self):
        s = simulate(self.bars, 290, {})
        self.assertAlmostEqual(s["final_equity"],100)
        self.assertEqual(s["trade_count"],0)

    def test_drawdown(self):
        self.assertAlmostEqual(drawdown([100,120,90,110]),.25)

    def test_end_to_end(self):
        r = run(self.bars, [])
        self.assertIn("Historical simulation only", report(r, "test"))
        self.assertTrue(all(j["signal_date"] < j["execution_date"] for j in r["prediction_journal"]))
        self.assertTrue(0 <= r["classification_accuracy_pct"] <=100)
        self.assertEqual(r["strategies"]["logistic_model"]["initial"],100)

if __name__ == "__main__":
    unittest.main()
