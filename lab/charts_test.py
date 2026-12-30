"""Market pages and price alerts. No browser, trades, account or model."""
from here import ROOT
import sys
import threading
from unittest.mock import patch
import unittest
from types import SimpleNamespace

sys.path.insert(0, ROOT)
import habits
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


class Alerts(unittest.TestCase):
    def test_ordinary_price_requests_still_go_to_the_brain(self):
        h = habits.Habits.__new__(habits.Habits)
        h.sign, h.names, h.state = "", {}, {"routines": {}, "watchers": []}
        for ask in (h.whole, h.quick):
            for said in ("Tell me when the price drops below 50", "Let me know when it is over 5"):
                with self.subTest(ask=ask.__name__, said=said):
                    self.assertIsNone(ask(said))
                    self.assertIsNone(ask(said, SimpleNamespace(url="https://shop.example/product")))
                    self.assertEqual(ask(said, SimpleNamespace(url=markets.CHART + "SOLUSD"))["act"], "watch")

    def test_one_spoken_condition_no_orders(self):
        h = habits.Habits.__new__(habits.Habits)
        h.sign, h.names, h.state = "", {}, {"routines": {}, "watchers": []}
        for said, level in (("ping me when SOLUSDT breaks 150", "150"),
                            ("tell me when BTCUSD drops below 60,000", "60000"),
                            ("watch this and tell me when it goes under 0.01", "0.01")):
            with self.subTest(said=said):
                window = SimpleNamespace(url=markets.CHART + "SOLUSDT")
                step = h.quick(said, window)
                self.assertTrue(step and step.get("act") == "watch")
                self.assertEqual(step["price"]["level"], level)
                self.assertEqual(h.whole(said, window), step)
                self.assertNotIn("then", step)
                self.assertIsNone(h.quick(said + " then buy", window))


    def test_only_the_chart_price(self):
        url = markets.CHART + "SOLUSD"
        chart = dict(role="Image", label="Chart for BINANCE:SOLUSD, 1 hour")
        self.assertIsNone(markets.quote_on(url, "BTCUSD 84,300", [chart]))
        self.assertIsNone(markets.quote_on(url, "SOLUSD 85", [chart, chart]))
        self.assertIsNone(markets.quote_on("https://tradingview.com.example/chart/", "SOLUSD 85", [chart]))
        url = markets.DEX + "/solana/" + "A" * 40
        rows = [dict(role="Text", label=s, at=at) for s, at in (
            ("PRICE USD", (0, 0, 80, 14)), ("$0.0", (0, 16, 24, 36)), ("5", (24, 24, 34, 40)), ("1894", (34, 16, 74, 36)))]
        self.assertEqual(markets.quote_on(url, "Coin $123M", rows)[1], "0.000001894")
        rows[2]["at"] = (24, 16, 34, 36)
        self.assertIsNone(markets.quote_on(url, "Coin $123M", rows))
        self.assertIsNone(markets.quote_on(url, "Coin $123M", rows[1:]))

    def test_crossing_once_only_on_the_original_tab_and_instrument(self):
        for said, base, instrument, before, after in (
            ("ping me when SOLUSDT breaks 150", markets.CHART, "SOLUSDT", "150", "150.001"),
            ("tell me when BTCUSD drops below 60,000", markets.CHART, "BTCUSD", "60,001.50", "59,999"),
            ("alert me when this hits $0.000025", markets.DEX + "/solana/", "", "0.00002499", "0.000025"),
            ("let me know when the price goes above $0.0025", markets.GECKO + "/solana/pools/", "", "0.0025", "0.00251"),
            ("watch this and tell me when it goes under 0.01", markets.BIRD + "/solana/token/", "", "0.01", "0.0₃98")):
            with self.subTest(said=said):
                self.run_crossing(said, base, instrument, before, after)

    def run_crossing(self, said, base, instrument, before, after):
        url = base + (instrument or "A" * 40)
        tab = dict(id=8, label="Coin $200M", selected=True)
        eye = habits.Eye.__new__(habits.Eye)
        eye.hwnd, eye.url, eye.title, eye.tabs, eye.text = 88, url, tab["label"], [tab], "Volume 123.00"
        eye.at, eye.quiet, eye.loud = None, 0, True
        eye.read = lambda *args: eye
        def displayed(value, ticker=instrument):
            if ticker:
                tab["label"] = f"{ticker} {value} +2%"
                rows = [dict(role="Image", label=f"Chart for TEST:{ticker}, 5 minutes")]
            else:
                rows = [dict(role="Text", label=s) for s in ("Coin Price (ABC)" if base.startswith(markets.GECKO) else "Price USD", "$", value)]
            eye.price = lambda: markets.quote_on(eye.url, tab["label"], rows)
        notices, spoken, heard = [], [], threading.Event()
        h = habits.Habits.__new__(habits.Habits)
        h.host = SimpleNamespace(said=said, push=lambda **data: notices.append(data), log=lambda *a, **k: None,
                                 say=lambda words: (spoken.append(words), heard.set()))
        h.names, h.sign = {}, ""
        h.state, h.live, h.returned, h.lock, h.wake = dict(next=1, watchers=[], routines={}), {}, {}, threading.RLock(), None
        h.save = h.show = h.note = h.arm = lambda *a: None
        window = SimpleNamespace(at=dict(window_id=88), url=url)
        with (patch.object(habits, "Eye", return_value=eye), patch.object(habits, "owner", return_value=1),
              patch.object(habits, "born", return_value=1), patch.object(habits.sent.BOOK, "shut", return_value=False),
              patch.object(habits.k, "SetEvent"), patch.object(habits.u, "IsWindow", return_value=True)):
            displayed(before)
            step = h.quick(said, window)
            with self.assertRaises(habits.Trouble):
                h.serve(dict(step, then="buy"), window)
            h.serve(step, window)
            x, = h.state["watchers"]
            def observe():
                eye.due = 0
                h.check_window(eye, [(x, h.live[x["id"]])])
            observe()
            displayed(after)
            tab["selected"] = False
            observe()
            observe()
            tab["selected"] = True
            eye.url += "Z"
            observe()
            observe()
            eye.url = url
            if instrument:
                displayed(after, "OTHER")
                observe()
                observe()
                displayed(after)
            observe()
            self.assertEqual(notices, [])
            observe()
            observe()
            self.assertEqual(h.state["watchers"], [])
            self.assertEqual(len(notices), 1)
            self.assertEqual((notices[0]["do"], notices[0]["then"]), ("fired", None))
            self.assertIn(f"Now {markets.amount(after)}.", notices[0]["text"])
            self.assertTrue(heard.wait(1))
            self.assertEqual(spoken, [notices[0]["text"]])


if __name__ == "__main__":
    unittest.main()
