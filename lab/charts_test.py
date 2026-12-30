"""Market pages and price alerts. No browser, trades, account or model."""
from here import ROOT
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, ROOT)
import markets
import page
import reflex
import stepfresh


def letters(name, invoke=True):
    el = SimpleNamespace(GetCachedPropertyValue=lambda k: invoke and k == page.CANINVOKE)
    rows = [dict(role="Group", label="", at=(0, 0, 340, 30), selected=None, web=True, enabled=True, el=el, id=100)]
    for i, c in enumerate(name):
        rows.append(dict(role="Text", label=c.strip(), at=(10 + 7*i, 7, 18 + 7*i, 23), web=True, enabled=True, id=i))
    return rows


class Results(unittest.TestCase):
    def test_use_the_whole_control_not_a_letter(self):
        rows = letters("Average true range")
        seen = page.tidy(rows)
        self.assertEqual([(r["label"], r["id"]) for r in seen], [("Average true range", 100)])
        self.assertIs(reflex.on_page("average true range", seen), seen[0])

    def test_no_press_on_a_plain_heading_or_two_adjacent_words(self):
        for rows in (letters("Sign", False), letters("Sign")):
            if rows[0]["el"].GetCachedPropertyValue(page.CANINVOKE):
                rows[-1]["at"] = (370, 7, 378, 23)
            self.assertFalse(any(reflex.usable(r) for r in page.tidy(rows)))

    def test_same_name_in_a_replacement_or_different_position_is_not_the_result(self):
        row = page.tidy(letters("Moving average"))[0]
        step = SimpleNamespace(row=row, full=False, mine=True)
        self.assertTrue(stepfresh.Step.agrees(step, row))
        for changed in (dict(id=900), dict(at=(0, 30, 340, 60)), dict(letters=(666,)), dict(label="Moving average 2")):
            self.assertFalse(stepfresh.Step.agrees(step, dict(row, **changed)))

    def test_bad_filter_must_not_open_unfiltered_pairs(self):
        for text in ("new pairs with -20k liquidity", "new pairs under 2 minutes", "new pairs then sell", "new pairs over $1,20 liquidity"):
            self.assertIsNone(markets.destination(text + " on dexscreener"))
        self.assertIsNone(markets.destination("open screener on TradingView"))
        pool = "AQj" * 14
        self.assertEqual(markets.destination(f"open pool {pool} on GeckoTerminal"), "https://www.geckoterminal.com/solana/pools/" + pool)
        self.assertIsNone(markets.destination(f"open token {pool} on GeckoTerminal"))

    def test_charts_and_pairs(self):
        for said, url in (
            ("new pairs on dex screener under 3 hours old with over $25,000 liquidity", "https://dexscreener.com/new-pairs?maxAge=3&minLiq=25000"),
            ("show me new solana pairs under an hour old with at least 20k liquidity on dex screener", "https://dexscreener.com/new-pairs/solana?maxAge=1&minLiq=20000"),
            ("open the solana pools on gecko terminal", "https://www.geckoterminal.com/solana/pools"),
            ("pull up BTCUSD on tradingview", "https://www.tradingview.com/chart/?symbol=BTCUSD"),
            ("open birdeye on solana", "https://birdeyeterminal.com/solana")):
            with self.subTest(said=said):
                found = reflex.find(said, None)
                self.assertEqual(found and (found.kind, found.value), ("go", url))


if __name__ == "__main__":
    unittest.main()
