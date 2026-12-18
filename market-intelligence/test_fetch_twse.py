import unittest
from fetch_twse import date_iso,refresh
class TestTwse(unittest.TestCase):
    def test_roc_date(self):
        self.assertEqual(date_iso("1151217"),"2026-12-17")
        self.assertIsNone(date_iso("1150231"))
    def test_snapshot_filters_old_values(self):
        prices=[{"Date":"1151217","Code":str(1000+i),"Name":"example","ClosingPrice":"10","MonthlyAveragePrice":"12"} for i in range(100)]
        prices.append({"Date":"1151216","Code":"旧","Name":"old","ClosingPrice":"10"})
        vals=[{"Date":"1151217","Code":"1000","PEratio":"9"},{"Date":"1151216","Code":"1001","PEratio":"8"}]
        r=refresh(prices,vals)
        self.assertEqual(len(r["prices"]),100)
        self.assertEqual(len(r["valuations"]),1)
        self.assertEqual(r["trading_date"],"2026-12-17")
    def test_incomplete(self):
        with self.assertRaises(ValueError):refresh([],[])
