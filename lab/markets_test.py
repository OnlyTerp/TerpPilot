"""Price alert wording and quotes from chart pages."""
from here import ROOT
import sys
import unittest

sys.path.insert(0, ROOT)
import markets


class Markets(unittest.TestCase):
    def test_crossing_in_either_direction(self):
        for verb in ("hits", "reaches", "crosses", "passes", "breaks", "goes past"):
            rule = markets.watch(f"alert me when BTC {verb} 60000")["price"]
            self.assertEqual(rule["side"], "hit", verb)
            markets.bind(rule, ("BTC", "61000"))
            self.assertFalse(markets.passed("60500", rule), verb)
            self.assertTrue(markets.passed("60000", rule), verb)
            markets.bind(rule, ("BTC", "60000"))
            self.assertEqual(markets.passed("60000", rule), verb in ("hits", "reaches", "crosses"), verb)
            if verb in ("passes", "breaks", "goes past"):
                self.assertTrue(markets.passed("60001", rule), verb)
                self.assertTrue(markets.passed("59999", rule), verb)

    def test_explicit_direction(self):
        for verb in ("goes above", "breaks above"):
            self.assertEqual(markets.watch(f"alert me when BTC {verb} 70000")["price"]["side"], "above", verb)
        for verb in ("drops below", "breaks below", "drops under"):
            self.assertEqual(markets.watch(f"alert me when BTC {verb} 60000")["price"]["side"], "below", verb)

    def test_subscript_zero_count(self):
        self.assertEqual(markets.amount("0.0\u208112"), "0.012")
        self.assertEqual(markets.amount("0.0\u2081\u20851234"), "0." + "0" * 15 + "1234")
        self.assertEqual(markets.amount("0.0\u2081\u208712"), "0." + "0" * 17 + "12")
        self.assertEqual(markets.amount("0.0\u2081\u20871234567"), "0." + "0" * 17 + "1234567")
        self.assertIsNone(markets.amount("0.0\u2081\u208712345678"))
        for price in ("0.0\u2081\u208812", "0.0\u208012", "0.0\u20810", "0.0\u20811x", "0", "-1", "0." + "0" * 17 + "12"):
            self.assertIsNone(markets.amount(price), price)

    def test_malformed_url(self):
        self.assertIsNone(markets.site("https://[bad"))

    def test_chart_requires_https(self):
        self.assertEqual(markets.site("https://www.tradingview.com/chart/abc/"), "tradingview")
        self.assertIsNone(markets.site("http://www.tradingview.com/chart/abc/"))

    def test_chart_symbol_matches_title_regardless_of_case(self):
        rows = [dict(role="Image", label="Chart for NASDAQ:aapl, 1 day")]
        quote = markets.quote_on("https://www.tradingview.com/chart/abc/", "AAPL 215.40 TradingView", rows)
        self.assertEqual(quote, ("NASDAQ:aapl", "215.40"))


if __name__ == "__main__":
    unittest.main()
