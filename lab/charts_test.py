"""Market pages and price alerts. No browser, trades, account or model."""
from here import ROOT
import sys
import threading
from unittest.mock import patch
import unittest
from types import SimpleNamespace

sys.path.insert(0, ROOT)
import charts
import habits
import horizon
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

    def test_words_about_a_chart_are_no_symbol(self):
        for text in ("show me this chart on TradingView", "open the live chart on TradingView", "open that chart on TradingView", "open a new chart on TradingView",
                     "open my chart on TradingView", "open the full chart on TradingView", "open the daily chart on TradingView"):
            self.assertIsNone(markets.destination(text), text)
        for text in ("open the BTC chart on TradingView", "open aapl chart on TradingView"):
            self.assertIsNotNone(markets.destination(text), text)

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


class Commands(unittest.TestCase):
    def test_no_community_script_or_duplicate(self):
        title = "relative strength index"
        rows = [dict(role=role, label=name) for role, name in (
            ("Text", "TECHNICALS"), ("Button", "RSI strategy"), ("Text", "COMMUNITY"), ("Button", title))]
        self.assertIsNone(charts.one(charts.builtin(rows, title)))
        official = dict(role="Button", label="Relative strength index")
        rows.insert(1, official)
        self.assertIs(charts.one(charts.builtin(rows, title)), official)
        rows.insert(1, dict(official))
        self.assertIsNone(charts.one(charts.builtin(rows, title)))

    def test_only_remove_the_matching_indicator(self):
        def pair(label, y):
            return [dict(role="Button", label="Remove", at=(80, y, 100, y+20)),
                    dict(role="Button", label="More options for " + label, at=(100, y, 120, y+20))]
        rows = pair("Vol · BTC", 300) + pair("MACD", 440) + pair("Stochastic RSI", 600)
        self.assertIs(charts.removal(rows, "volume"), rows[0])
        self.assertIs(charts.removal(rows, "macd"), rows[2])
        self.assertIsNone(charts.removal(rows, "rsi"))
        self.assertIsNone(charts.removal(rows + pair("MACD", 650), "macd"))
        self.assertIsNone(charts.removal([rows[0], rows[3]], "macd"))

    def test_not_a_trade_or_an_unrelated_chart(self):
        for words in ("sell SOLUSDT", "remove the chart", "put volume on and buy", "add macd strategy", "switch to SOLUSDT and trade"):
            self.assertIsNone(charts.request(words))
        p = SimpleNamespace(url=markets.CHART + "BTCUSDT", body=[dict(role="Image", label="Chart for BINANCE:BTCUSDT, 1 day")])
        intent = charts.request("put this on the five minute")
        self.assertTrue(charts.applies(p, intent))
        p.body *= 2
        self.assertFalse(charts.applies(p, intent))
        p.body.pop()
        p.url = "https://www.tradingview.com.example/chart/"
        self.assertFalse(charts.applies(p, intent))

    def test_a_chart_setting_is_not_a_symbol(self):
        for group, word in (("interval", "weekly"), ("type", "candles"), ("scale", "log"), ("appearance", "dark"),
                            ("type", "LINE"), ("type", "bars"), ("interval", "monthly"), ("appearance", "light")):
            with self.subTest(group=group, word=word):
                self.assertIsNone(charts.request("switch the chart to " + word))
        self.assertEqual(charts.request("change the chart to 1h"), ("interval", ("1h", "1 hour")))
        self.assertEqual(charts.request("switch the symbol to LINE"), ("symbol", "LINE"))
        self.assertEqual(charts.request("switch the chart to NASDAQ:LINE"), ("symbol", "NASDAQ:LINE"))
        self.assertEqual(charts.request("switch the chart to solusdt"), ("symbol", "SOLUSDT"))

    def test_verify_both_bounds_not_just_a_visit_or_a_filter_count(self):
        query = dict(maxAge=["1"], minLiq=["20000"])
        rows = [dict(role="Button", label=s) for s in ("TOKEN", "PRICE", "AGE", "Age: ≤1h", "Liquidity: >$20,000.00")]
        self.assertEqual(charts.filters(rows, query), "Age: ≤1h, Liquidity: >$20,000.00")
        self.assertIsNone(charts.filters(rows[:-1], query))
        self.assertIsNone(charts.filters(rows, dict(query, maxAge=["6"])))
        self.assertIsNone(charts.filters(rows, dict(query, minLiq=["2000"])))

    def test_only_the_displayed_candle_not_a_bid_or_a_watchlist(self):
        intent = charts.request("read me the high of this candle")
        self.assertEqual(intent, ("candle", "high"))
        rows = [dict(role="Text", label=s, at=(i*35, 10, i*35+32, 24))
                for i, s in enumerate(("O", "59.36", "H", "60.42", "L", "58.86", "C", "60.03", "SELL", "60.01"))]
        self.assertEqual(charts.candle(rows, "high"), "60.42")
        self.assertIsNone(charts.candle(rows + rows, "high"))
        rows[3]["at"] = (105, 70, 137, 84)
        self.assertIsNone(charts.candle(rows, "high"))
        self.assertIsNone(charts.request("what's the high of the week"))

    def test_only_distinct_holder_tab(self):
        rows = [dict(role="Text", label="Holders"), dict(role="Button", label="Holders (1.01M)"), dict(role="Button", label="Top Traders")]
        self.assertIs(charts.tab(rows, "holders"), rows[1])
        self.assertIs(charts.tab(rows, "top traders"), rows[2])
        self.assertIsNone(charts.tab(rows + [dict(role="TabItem", label="Holders")], "holders"))

    def test_no_remove_button_in_front_of_the_first_row(self):
        rows = [dict(role="Button", label="More options for RSI", at=(100, 300, 120, 320)),
                dict(role="Button", label="Remove", at=(80, 300, 100, 320))]
        self.assertIsNone(charts.removal(rows, "rsi"))


class Runs(unittest.TestCase):
    """charts.run on a page that shows the next of these screens after each step."""
    CHART = dict(role="Image", label="Chart for BINANCE:BTCUSDT, 1 day")
    TOOL = dict(role="Button", label=charts.TOOL, id=1)
    LEGEND = dict(role="Button", label="More options for RSI · 14", id=2)
    UNDO = dict(role="Button", label="Undo toggle log scale", id=3)
    JOIN = dict(role="Button", label="Join for free", id=4)
    SEARCH = dict(role="Edit", label="Search", hint="indicators-dialog-search-input", focused=True, id=5)
    FOUND = [dict(role="Text", label="TECHNICALS"), dict(role="Button", label="Relative strength index", id=6)]

    def run_on(self, said, *screens):
        screens, acts = iter(screens), []
        window = SimpleNamespace(at=dict(window_id=88), url=markets.CHART + "BTCUSDT", tabs=[], body=next(screens), writes_in=lambda: False)
        window.steady = lambda: window

        def act(step, page, bound, pair_ready=lambda step: True):
            self.assertEqual(bound, horizon.target(window))
            self.assertTrue(pair_ready(step))
            acts.append(step)
            window.body = next(screens)
        ended = charts.run(SimpleNamespace(act=act, check=lambda: None), window, charts.request(said))
        self.assertEqual(list(screens), [])
        return ended, acts

    def add_rsi(self, *last):
        start = [self.CHART, self.TOOL]
        ended, acts = self.run_on("add rsi", start, start + [self.SEARCH], start + [self.SEARCH] + self.FOUND, list(last))
        self.assertEqual(acts, [dict(do="click", id=1), dict(do="set", id=5, value="rsi"), dict(do="click", id=6)])
        return ended

    def test_added_when_its_legend_is_the_first_thing_on_the_page(self):
        self.assertEqual(self.add_rsi(self.LEGEND, self.CHART, self.TOOL), ("done", "Added rsi."))

    def test_an_account_wall_counts_before_a_legend_that_is_first(self):
        self.assertEqual(self.add_rsi(self.LEGEND, self.CHART, self.TOOL, self.JOIN),
                         ("unproven", "TradingView asks for an account to add rsi."))

    def test_already_there_when_its_legend_is_first(self):
        ended, acts = self.run_on("add RSI", [self.LEGEND, self.CHART, self.TOOL])
        self.assertEqual((ended[0], ended[1].lower(), acts), ("answer", "rsi is already on the chart.", []))

    def test_first_log_toggle_is_pressed_and_verified(self):
        ended, acts = self.run_on("toggle log scale", [self.CHART, self.TOOL], [self.CHART, self.TOOL, self.UNDO])
        self.assertEqual(ended, ("done", "Toggled log scale."))
        self.assertEqual(acts, [dict(do="key", keys="alt+l")])

    def test_no_second_log_toggle_that_nothing_could_prove(self):
        ended, acts = self.run_on("toggle log scale", [self.CHART, self.TOOL, self.UNDO])
        self.assertEqual((ended[0], acts), ("unproven", []))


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

    def test_watch_can_read_a_subscript_inside_an_unnamed_text_wrapper(self):
        eye = habits.Eye.__new__(habits.Eye)
        eye.url = markets.GECKO + "/solana/pools/" + "A" * 40
        eye.tabs, eye.title, eye.quote = [], "Bonk/SOL", None
        labels = [("Bonk Price (Bonk)", (919, 554, 1019, 568)), ("by", (919, 572, 933, 586)),
                  ("creator", (948, 572, 1030, 586)), ("$0.0", (919, 597, 973, 624)),
                  ("", (972, 606, 985, 628)), ("5", (972, 606, 985, 628)), ("1976", (984, 597, 1040, 624))]
        elements = [SimpleNamespace(CachedName=s, CachedBoundingRectangle=SimpleNamespace(left=l, top=t, right=r, bottom=b))
                    for s, (l, t, r, b) in labels]
        found = SimpleNamespace(Length=len(elements), GetElement=elements.__getitem__)
        eye.doc = SimpleNamespace(FindAllBuildCache=lambda *args: found)
        with patch.object(page, "client"):
            self.assertEqual(eye.price(), ("A" * 40, "0.000001976"))
            elements.pop(5)
            eye.quote, found.Length = None, len(elements)
            self.assertFalse(eye.price())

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
