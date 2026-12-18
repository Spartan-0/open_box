import unittest
from market_lab import demo_bars
from scan_market import parse_symbols,describe,scan
class TestScan(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_symbols(" nvda,MSFT,nvda,005930.KS "),["NVDA","MSFT","005930.KS"])
        for s in ["","https://example.com","A/B","A,B,C,D,E,F,G,H,I"]:
            with self.assertRaises(ValueError): parse_symbols(s)
    def test_metrics(self):
        bars=demo_bars()
        result=describe("TEST",bars)
        self.assertAlmostEqual(result["return_60d_pct"],100*(bars[-1].close/bars[-61].close-1),places=2)
        self.assertEqual(result["as_of"],str(bars[-1].day))
    def test_missing(self):
        result=scan(["TEST","FAIL"],lambda t:demo_bars() if t=="TEST" else [],"demo")
        self.assertEqual(len(result["rows"]),1)
        self.assertEqual(result["errors"][0]["ticker"],"FAIL")
if __name__=="__main__":unittest.main()
