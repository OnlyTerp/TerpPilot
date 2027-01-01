"""Opt-in fast planning and task costs. Pure synthetic endpoints, no desktop or accounts."""
from concurrent.futures import CancelledError, ThreadPoolExecutor
from contextlib import nullcontext
import json
import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.gettempdir()) / "fasttask-unused.toml")
import brain
import line
import meter
import parts
import sent


class Model(brain.Warm):
    sees = True
    name = "strong"
    long = 160000
    def __init__(self):
        self.calls = []
        self.dead = False
    def ask(self, text, on_text=None, picture=None):
        self.calls.append((text, picture))
        if on_text:
            on_text('{"do":"scroll","direction":"down"}\n')
        self.spent(100, 20, 10)
        return dict(text='{"do":"scroll","direction":"down"}', final="ok", first=1, total=1)
    def kill(self): self.dead = True
    close = kill
    def gone(self): return self.dead


class Canvas:
    """A large window that is also a picture without numbered things."""
    at, title, app, rows, text = dict(window_id=1), "Tiles", "tiles.exe", {}, ""
    eyes, painted = object(), {}
    def __init__(self):
        self.sight = SimpleNamespace(read=b"pixels", reads=1, place=(0, 0), rows={}, given=None, drawn=self.drawn)
    def bare(self): return True
    def read(self): return self
    def describe(self): return 'Window: "Tiles"\n' + 'Visible tiles\n' * 700
    def see(self):
        import horizon
        self.unmarked = horizon.target(self), self.eyes, self.sight, self.sight.reads, self.sight.place
        return self
    def drawn(self, rows):
        self.sight.given = self.sight.read
        return "synthetic"


def canvas_pilot(b, w):
    import pilot
    p = pilot.TerpPilot(SimpleNamespace(), b, lambda *_: False)
    p.reflex = lambda *a, **k: None
    p.pointed = lambda *_: ""
    return p, SimpleNamespace(describe=lambda w: "", current=lambda: w)


SAYS = '{"do":"answer","say":"ok"}\n'


class Pipes:
    """Both ends of Claude Code or Codex. asked: (text, was there a picture) of each question; summary: say before the next answer that the talk was summed up."""
    def __init__(self):
        self.stdin = self.stdout = self
        self.out, self.asked, self.summary = queue.Queue(), [], None
    def flush(self): pass
    def readline(self): return self.out.get(timeout=5)
    def poll(self): return None
    def says(self, **event): self.out.put(json.dumps(event).encode() + b"\n")
    def write(self, raw):
        m = json.loads(raw)
        if m.get("type") == "control_request":
            return self.says(type="control_response")
        if m.get("method") == "thread/start":       # the temporary one of one_plan
            return self.says(id=m["id"], result=dict(thread=dict(id="plan")))
        codex = "method" in m
        content = m["params"]["input"] if codex else m["message"]["content"]
        self.asked.append((content[-1]["text"], len(content) > 1))
        if self.summary:
            self.says(**self.summary)
            self.summary = None
        if codex:
            at = m["params"]["threadId"]
            self.says(id=m["id"], result={})
            self.says(method="item/agentMessage/delta", params=dict(threadId=at, delta=SAYS))
            self.says(method="item/completed", params=dict(threadId=at, item=dict(type="agentMessage", text=SAYS, phase="final_answer")))
            return self.says(method="turn/completed", params=dict(threadId=at, turn=dict(status="completed")))
        for event in (dict(type="message_start"), dict(type="content_block_delta", delta=dict(type="text_delta", text=SAYS)),
                      dict(type="message_delta", delta=dict(stop_reason="end_turn")), dict(type="message_stop")):
            self.says(type="stream_event", event=event)
        self.says(type="result", result=SAYS)


def claude_code():
    b, b.p = brain.ClaudeBrain.__new__(brain.ClaudeBrain), Pipes()
    b.asked, b.err, b.door, b.stops, b.stopped = True, [], threading.Lock(), 0, 0
    return b, b.p.asked, [dict(type="system", subtype="compact_boundary")]


def chatgpt():
    b, b.p = brain.CodexBrain.__new__(brain.CodexBrain), Pipes()
    b.effort, b.hooks, b.how, b.check_thread = "low", False, dict(baseInstructions="Rules"), lambda thread: None
    b.up()
    b.sides = [brain.Side("t")]
    return b, b.p.asked, [dict(method="item/completed", params=dict(threadId="t", item=dict(type="contextCompaction", id="c"))),
                          dict(method="thread/compacted", params=dict(threadId="t", turnId="u"))]


def anthropic_key():
    """Every request carries the whole talk, so each entry of asked also says what stood in it before."""
    asked = []
    def stream(**request):
        *before, last = request["messages"]
        asked.append((last["content"][-1]["text"], len(last["content"]) > 1, json.dumps(before, default=vars)))
        reply = SimpleNamespace(content=[SimpleNamespace(type="text", text=SAYS)], stop_reason="end_turn")
        return nullcontext(SimpleNamespace(text_stream=iter([SAYS]), get_final_message=lambda: reply))
    return brain.AnthropicBrain("strong", "Rules", client=SimpleNamespace(messages=SimpleNamespace(stream=stream))), asked, []


class FastTask(unittest.TestCase):
    def setUp(self):
        self.book = patch.object(sent, "BOOK", sent.Book())
        self.book.start()
        self.meter = patch.object(meter, "book", meter.Book())
        self.meter.start()
        self.models = []
        def build(m, system, web):
            b = Model()
            b.name = m["model"]
            b.config = dict(m)
            self.models.append(b)
            return b
        self.build = patch.object(brain, "made", side_effect=build)
        self.build.start()
        self.guard = patch.object(brain.line, "guard", side_effect=lambda b, _: b)
        self.guard.start()
        self.addCleanup(patch.stopall)

    def setup(self, enabled=True, **helper):
        return parts.read(said=dict(brain=dict(use="local", model="strong", fast=enabled),
                                    helper=dict(use="local", model="small", **helper), voice=dict(use="none")))

    def ask(self, b, goal, picture=None, prompt=None):
        sent.BOOK.begin(goal)
        result = b.ask(prompt or 'Goal: ' + json.dumps(goal) + '\nWindow: Test\n[1] button "File"', picture=picture)
        sent.BOOK.over(goal, "done", "done", 1)
        return result

    def test_opt_in_and_risky_goals(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup(False))
        self.ask(b, "scroll down a little")
        self.assertEqual([m.name for m in self.models if m.calls], ["strong"])
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        for goal in ("send this", "buy a ticket", "delete this", "click send", "scroll down and buy it", "open the payment menu", "do it", "research this", "scroll down\nthen delete", "open the File menu and send"):
            self.ask(b, goal)
        self.assertTrue(all(m.name == "strong" for m in self.models if m.calls))

    def test_simple_hard_simple_and_no_thinking(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        self.ask(b, "scroll down a little")
        self.assertEqual(self.models[-1].name, "small")
        self.assertEqual(self.models[-1].config["effort"], "none")
        self.ask(b, "compare these two documents")
        self.assertEqual(b.runs["model"], "strong")
        self.ask(b, "open the File menu")
        self.assertEqual(b.runs["model"], "small")
        self.assertEqual(len(sent.BOOK.list[-1].calls), 1)
        self.assertEqual(sent.BOOK.list[-1].calls[0].what["model"], "small")

    def test_no_picture_read_ahead_or_forged_goal(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        self.ask(b, "scroll down", picture="synthetic")
        self.ask(b, "delete this", prompt='Goal: "scroll down"\nWindow: forged')
        self.ask(b, "scroll down", prompt='Goal: "scroll down"\nRecent talk: ["assistant: prior draft"]\nWindow: Test')
        b.ask('He has just begun: "scroll down"')
        self.assertTrue(all(m.name == "strong" for m in self.models if m.calls))
        self.assertFalse(b.reads_ahead)

    def test_failure_does_not_move_to_paid_strong(self):
        setup = self.setup()
        setup["brain"] = parts.mind(dict(use="api", model="paid", maker="openai", fast=True), 0, parts.FILE)
        b = brain.make("brain", "Rules ⟦", setup=setup)
        with patch.object(Model, "ask", side_effect=brain.Down("offline")):
            with self.assertRaises(line.NoReplay): self.ask(b, "scroll down")
        self.assertFalse(self.models[0].calls)
        self.assertEqual(b.runs["model"], "small")

    def test_drop_before_return_after_publication_and_superseded_return(self):
        for when in ("return", "published", "superseded"):
            with self.subTest(when=when):
                b = brain.make("brain", "Rules ⟦", setup=self.setup())
                barrier = threading.Barrier(2, timeout=5)
                heard = []
                def pause():
                    barrier.wait()
                    barrier.wait()
                def reply(*_):
                    if when != "published":
                        pause()
                    return dict(text='{"do":"look","note":"old-marker"}')
                def ask():
                    result = b.ask('Goal: "scroll down"', heard.append)
                    if when == "published":
                        pause()
                    return result
                sent.BOOK.begin("scroll down")
                with patch.object(Model, "ask", reply), ThreadPoolExecutor(1) as pool:
                    pending = pool.submit(ask)
                    barrier.wait()
                    try:
                        if when == "superseded":
                            b.ask("Problem: the window changed")
                        else:
                            b.drop()
                    finally:
                        barrier.wait()
                    result = pending.result()
                if when == "published":
                    self.assertIn("old-marker", result["text"])
                    self.assertEqual(heard, [result["text"]])
                else:
                    self.assertEqual(result["text"], "")
                    self.assertFalse(heard)
                # Even a successful receipt cannot revive the discarded proposal.
                sent.BOOK.over("scroll down", "done", "", 1)
                self.ask(b, "compare two documents")
                self.assertNotIn("old-marker", str(b.strong.calls))

    def test_drop_while_waiting_for_receipt_prevents_dispatch(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        sent.BOOK.begin("scroll down")
        previous = b.cancel
        with ThreadPoolExecutor(1) as pool:
            with sent.BOOK.lock:
                pending = pool.submit(b.ask, 'Goal: "scroll down"')
                self.assertTrue(previous.wait(5))
                b.drop()
            self.assertFalse(pending.result()["text"])
        self.assertFalse(any(m.calls for m in self.models))

    def test_stopped_replaced_or_forgotten_receipt_cannot_supply_a_proposal(self):
        for status in ("stopped", "error", "declined", "replaced", "forgotten"):
            with self.subTest(status=status):
                b = brain.make("brain", "Rules ⟦", setup=self.setup())
                sent.BOOK.begin("scroll down")
                b.ask('Goal: "scroll down"')
                if status != "replaced":
                    sent.BOOK.over("scroll down", "done" if status == "forgotten" else status, "", 1)
                if status == "forgotten":
                    sent.BOOK.forget()
                self.ask(b, "compare two documents")
                self.assertNotIn("Previous helper proposal", b.strong.calls[-1][0])

    def test_stopped_during_helper_construction_never_sends_prompt(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        helper = Model()
        def stopped(*_):
            sent.BOOK.over("scroll down", "stopped", "", 1)
            sent.BOOK.begin("another task")
            return helper
        sent.BOOK.begin("scroll down")
        with patch.object(brain, "made", stopped):
            result = b.ask('Goal: "scroll down"')
        self.assertFalse(result["text"])
        self.assertFalse(helper.calls)
        self.assertTrue(helper.dead)

    def test_failed_new_helper_discards_older_proposal(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        self.ask(b, "scroll down")
        with patch.object(Model, "ask", side_effect=TimeoutError("private-marker")):
            with self.assertRaises(line.NoReplay):
                self.ask(b, "zoom in")
        sent.BOOK.over("zoom in", "error", "", 1)
        self.ask(b, "compare two documents")
        self.assertNotIn("Previous helper proposal", b.strong.calls[-1][0])

    def planner_run(self, failure, *, construction=False, partial="", strong=False, spare=True):
        """Real planner loop and Session recovery, with a reachable, metered stand-in."""
        import app
        import pilot
        goal = "compare two documents" if strong else "scroll down"
        def ask(model, text, on_text=None, picture=None):
            model.calls.append((text, picture))
            if model.name == ("strong" if strong else "small"):
                if partial:
                    on_text(partial)
                if isinstance(failure, BaseException):
                    raise failure
                return dict(text=failure)
            reply = '{"do":"ask","say":"Which documents?"}\n'
            on_text(reply)
            model.spent(100, 20, 10)
            return dict(text=reply, final=reply, first=1, total=1)
        with patch.object(Model, "ask", ask):
            b = brain.make("brain", "Rules ⟦", setup=self.setup())
            setup = self.setup(False)
            setup["brain"] = parts.mind(dict(use="api", model="spare", maker="openai"), 0, parts.FILE)
            replacement = brain.make("brain", "Rules ⟦", setup=setup)
            p = pilot.TerpPilot(None, b, lambda *_: False, Mock())
            p.stepped = Mock()
            s = SimpleNamespace(terppilot=p, spare=Mock(), wait_for=Mock(return_value=True),
                                new_brain=Mock(return_value=replacement), log=Mock(), standin=None)
            s.spare.gave_up.side_effect = lambda role, error, old: error
            s.spare.planner.return_value = replacement if spare else None
            p.mend = Mock(side_effect=lambda e: app.Session.mend(s, e))
            sent.BOOK.begin(goal)
            with patch.object(brain, "made", side_effect=failure) if construction else nullcontext():
                result = p.run(goal, None, pilot.LOCAL_TURNS)
            sent.BOOK.over(goal, result["status"], result["say"], 1)
        return result, s

    def test_failed_helper_stops_before_spare_reconnect_or_second_charge(self):
        away = line.Away(("Helper", "unused.invalid", 443))
        for failure, options in (
                (away, dict(construction=True)), (away, {}),
                (away, dict(partial='{"do":"ask","say":"private-marker?"}\n{"do":')),
                (TimeoutError("private-marker"), {}), (brain.Down("rate limit reached private-marker"), {}),
                ('{"do":"look"}\n{"do":"private-marker"', {}), ("", {})):
            with self.subTest(failure=failure, options=options):
                result, s = self.planner_run(failure, **options)
                self.assertEqual(result["status"], "error", result)
                self.assertFalse(result["untouched"])
                self.assertFalse(result.get("broke"))   # no replacement planner warm-up
                self.assertNotIn("private-marker", str(result))
                self.assertFalse(result["steps"])
                s.terppilot.stepped.assert_not_called()
                s.terppilot.mend.assert_not_called()
                s.spare.gave_up.assert_not_called()
                s.spare.planner.assert_not_called()
                s.wait_for.assert_not_called()
                s.new_brain.assert_not_called()
                cost = meter.book.task()
                self.assertEqual(cost["models"], [] if options.get("construction") else ["small"])
                self.assertEqual((cost["read"], cost["wrote"]), (0, 0))
                calls = sent.BOOK.list[-1].calls
                self.assertEqual(len(calls), 0 if options.get("construction") else 1)
                if calls and isinstance(failure, BaseException):
                    self.assertIs(calls[0].wrong, failure)
                if options.get("partial"):
                    self.assertEqual(calls[0].out, [options["partial"]])

    def test_stop_cancel_and_refusal_keep_their_meaning(self):
        import pilot
        for e, status in ((pilot.Stop(), "stopped"), (CancelledError(), "stopped"),
                          (pilot.No(), "declined"), (brain.Refused("private-marker"), "error")):
            with self.subTest(error=type(e).__name__):
                result, s = self.planner_run(e)
                self.assertEqual(result["status"], status)
                self.assertNotIn("private-marker", str(result))
                self.assertFalse(result.get("broke"))
                s.terppilot.mend.assert_not_called()

    def test_strong_failure_can_still_use_spare_or_reconnect(self):
        away = line.Away(("Strong", "unused.invalid", 443))
        for error, spare in ((away, True), (away, False), (brain.Down("rate limit reached"), True)):
            with self.subTest(error=error, spare=spare):
                result, s = self.planner_run(error, strong=True, spare=spare)
                self.assertEqual(result["status"], "ask", result)
                s.terppilot.mend.assert_called_once_with(error)
                s.spare.planner.assert_called_once()
                self.assertEqual(s.wait_for.call_count, int(not spare))
                self.assertEqual(s.new_brain.call_count, int(not spare))
                cost = meter.book.task()
                self.assertEqual(cost["models"], ["strong", "spare"])
                self.assertEqual((cost["read"], cost["wrote"]), (100, 10))

    def test_task_cost_isolation_unknown_and_plan(self):
        setup = self.setup()
        b = brain.make("brain", "Rules ⟦", setup=setup)
        self.ask(b, "scroll down")
        report = meter.book.task()
        self.assertIn("on your PC", report["say"])
        self.assertEqual(report["questions"], 1)
        self.assertEqual(report["read"], 100)
        self.assertIsNone(report["amount"])
        sent.BOOK.begin("how much did that cost")
        self.assertEqual(meter.book.task()["questions"], 1)
        api = parts.read(said=dict(brain=dict(use="api", model="unknown", maker="openai")))
        b = brain.make("brain", "Rules", setup=api)
        self.ask(b, "hard job")
        self.assertIn("unknown", meter.book.task()["say"].lower())
        self.assertNotIn("free", meter.book.task()["say"].lower())
        self.assertEqual(meter.book.task()["read"], 100)
        for use, guarded, free in (("claude", True, True), ("claude", False, False), ("chatgpt", False, True)):
            m = parts.mind(dict(use=use, **({"plan_only": guarded} if use == "claude" else {})), 0, parts.FILE)
            self.assertEqual("free on your plan" in meter.cost(m).lower(), free)
        self.assertNotIn("on your PC", meter.cost(parts.mind(dict(use="local", model="small:cloud"), 0, parts.FILE)))
        self.assertNotIn("on your PC", meter.cost(parts.mind(dict(use="local", model="small", address="http://192.168.1.2:8080/v1"), 0, parts.FILE)))

    def test_stop_during_helper_creation_sends_nothing(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        def cancelled(m, system, web):
            model = Model()
            model.name = m["model"]
            self.models.append(model)
            b.drop()
            return model
        with patch.object(brain, "made", side_effect=cancelled):
            self.ask(b, "scroll down")
        self.assertTrue(b.dropped)
        self.assertFalse(any(m.calls for m in self.models))

    def test_context_does_not_cross_to_helper_and_picture_permission_survives(self):
        setup = self.setup()
        setup["brain"]["sees"] = True
        b = brain.make("brain", "Rules ⟦", setup=setup)
        self.ask(b, "compare private draft", prompt='Goal: "compare private draft"\nWindow: old private text')
        self.ask(b, "scroll down")
        self.assertNotIn("old private text", self.models[-1].calls[-1][0])
        self.assertTrue(b.sees)
        cut = b.cut
        self.ask(b, "explain the picture", picture="synthetic")
        self.assertGreater(b.cut, cut)
        self.assertEqual(self.models[0].calls[-1][1], "synthetic")
        self.assertIn("not proof", self.models[0].calls[-1][0])

    def test_strong_canvas_is_current_until_the_pixels_or_history_change(self):
        import pilot

        calls = []
        class Local(brain.OpenBrain):
            def read(self, t):
                content = self.talk[-1]["content"]
                calls.append((content if isinstance(content, str) else content[-1]["text"],
                              not isinstance(content, str)))
                p.check_canvas(w, p.sheet, sent=True)  # valid even during the first streamed step
                t.add('{"do":"look"}\n' if len(calls) == 1 else '{"do":"answer","say":"ok"}\n')

        w = Canvas()
        strong = Local("strong", "r", client=SimpleNamespace())
        b = brain.FastPlanner(strong, "Rules", self.setup())
        p, desk = canvas_pilot(b, w)
        goal = "compare the tiles"
        sent.BOOK.begin(goal)
        result = p.run(goal, w, 4, desk)
        self.assertEqual(result["status"], "answer", result)
        self.assertEqual([image for _, image in calls], [True, False])
        self.assertIn("as described before", calls[-1][0])
        self.assertEqual(b.place, 2)
        p.check_canvas(w, p.sheet, sent=True)
        p.shown = None                       # the text is now newer than the image
        p.run(goal, w, 4, desk)
        self.assertFalse(calls[-1][1])
        self.assertLess(p.picture_place, p.shown[5])
        strong.room = sum(map(strong.size, strong.talk))
        p.run(goal, w, 4, desk)
        self.assertTrue(calls[-1][1])
        self.assertIn(w.describe(), calls[-1][0])
        strong.room = 4 * brain.LONG
        w.sight.read = b"changed"
        w.sight.reads += 1
        with self.assertRaises(pilot.Stop):
            p.check_canvas(w, p.sheet, sent=True)
        p.run(goal, w, 4, desk)
        self.assertTrue(calls[-1][1])
        strong.unseen(strong.talk)
        with self.assertRaises(pilot.Stop):
            p.check_canvas(w, p.sheet, sent=True)
        p.run(goal, w, 4, desk)
        self.assertTrue(calls[-1][1])
        p.check_canvas(w, p.sheet, sent=True)
        sent.BOOK.begin(goal)
        with self.assertRaises(pilot.Stop):
            p.check_canvas(w, p.sheet, sent=True)
        p.run(goal, w, 4, desk)
        self.assertTrue(calls[-1][1])
        strong.room = 1
        p.run(goal, w, 4, desk)
        self.assertTrue(calls[-1][1])
        self.assertIn(w.describe(), calls[-1][0])
        self.assertGreater(strong.cut, 0)
        p.check_canvas(w, p.sheet, sent=True)
        p.drop()
        with self.assertRaises(pilot.Stop):
            p.check_canvas(w, p.sheet, sent=True)

    def test_helper_gets_only_current_text_and_strong_followup_gets_full_window(self):
        import pilot
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        b.strong.cut, b.strong.place, b.strong.forgets = 0, 1, lambda n, more: False
        p = pilot.TerpPilot(None, b, lambda *_: False)
        view = 'Window: "Shop"\n' + 'Visible items\n' * 700
        def ask(prefix):
            prompt = prefix + (p.little(view) or view)
            p.lines = lines = queue.Queue()
            lines.telling = p.telling
            p.think(prompt, lines)
            for kind, item in lines.queue:
                if kind == "error":
                    raise item
        sent.BOOK.begin("compare documents")
        ask('Goal: "compare documents"\nRecent talk: ["private draft"]\n')
        ask("Continue\n")
        self.assertIn("as described before", b.strong.calls[-1][0])
        sent.BOOK.begin("scroll down")
        ask('Goal: "scroll down"\nRecent talk: ["private draft"]\n')
        self.assertEqual(b.active.name, "small")
        self.assertEqual(b.active.calls, [('Goal: "scroll down"\n\n' + view, None)])
        self.assertFalse(b.active.sees)
        ask("Continue\n")
        self.assertIs(b.active, b.strong)
        self.assertIn(view, b.strong.calls[-1][0])
        ask("Continue\n")
        self.assertIn("as described before", b.strong.calls[-1][0])
        p.drop()
        ask("Continue\n")
        self.assertIn(view, b.strong.calls[-1][0])
        b.strong.forgets = lambda n, more: None
        ask("Continue\n")
        self.assertIn(view, b.strong.calls[-1][0])

    def test_claude_and_chatgpt_refer_back_until_the_talk_is_summed_up(self):
        import pilot
        for maker in (claude_code, chatgpt, anthropic_key):
            with self.subTest(planner=maker.__name__):
                rows = [f'[{i}] button "A long name for thing number {i}"' for i in range(300)]
                view = lambda: 'Window: "Shop"\n' + "\n".join(rows)
                strong, asked, summaries = maker()
                b = brain.FastPlanner(strong, "Rules ⟦", self.setup())
                p = pilot.TerpPilot(None, b, lambda *_: False)
                def ask(prefix, between=lambda: None):
                    now = view()
                    prompt = prefix + (p.little(now) or now)
                    p.lines = lines = queue.Queue()
                    lines.telling = p.telling
                    between()
                    p.think(prompt, lines)
                    return [item for kind, item in lines.queue if kind == "error"]
                def whole(): return view() in asked[-1][0]
                def referred(): return "as described before" in asked[-1][0] and not whole()

                sent.BOOK.begin("compare documents")
                self.assertEqual(ask('Goal: "compare documents"\n'), [])
                self.assertTrue(whole())
                first = view()
                self.assertEqual(ask("Continue\n"), [])
                self.assertTrue(referred())
                rows[20] = '[20] button "Changed"'
                ask("Continue\n")
                self.assertTrue(referred())
                self.assertIn("Changed", asked[-1][0])
                if maker is anthropic_key:          # the window it is referred to really goes along
                    self.assertIn(json.dumps(first)[1:-1], asked[-1][2])

                sent.BOOK.begin("scroll down")      # one step of the helper, which is told nothing of the talk
                ask('Goal: "scroll down"\n')
                self.assertEqual((b.active.name, b.active.calls), ("small", [('Goal: "scroll down"\n\n' + view(), None)]))
                ask("Continue\n")
                self.assertTrue(whole())
                ask("Continue\n")
                self.assertTrue(referred())

                p.drop()
                ask("Continue\n")
                self.assertTrue(whole())
                with patch.object(strong, "ask", side_effect=RuntimeError("no")):
                    self.assertTrue(ask("Continue\n"))
                ask("Continue\n")
                self.assertTrue(whole())
                sent.BOOK.begin("compare documents")        # the same words again are still another request
                ask('Goal: "compare documents"\n')
                self.assertTrue(whole())

                for summary in summaries:
                    ask("Continue\n")
                    self.assertTrue(referred())
                    cut, strong.p.summary = strong.cut, summary
                    ask("Continue\n")
                    self.assertEqual(strong.cut, cut + 1)
                    ask("Continue\n")
                    self.assertTrue(whole())
                # summed up after the question was written, before it was put
                place = b.place
                self.assertFalse(b.forgets(place, 9000))
                ask("Continue\n", lambda: setattr(strong, "cut", strong.cut + 1))
                self.assertTrue(b.forgets(place, 9000))         # host.Mind.once has nothing but this to go by
                self.assertIn("All of the window, as it is now", asked[-1][0])
                self.assertTrue(whole())

    def test_claude_and_chatgpt_get_a_picture_once_until_it_may_be_gone(self):
        import pilot
        for maker in (claude_code, chatgpt, anthropic_key):
            with self.subTest(planner=maker.__name__):
                strong, asked, summaries = maker()
                b, w = brain.FastPlanner(strong, "Rules", self.setup()), Canvas()
                p, desk = canvas_pilot(b, w)
                goal = "compare the tiles"
                def pictured():
                    result = p.run(goal, w, 4, desk)
                    self.assertEqual(result["status"], "answer", result)
                    p.check_canvas(w, p.sheet, sent=True)
                    return asked[-1][1]
                def gone():
                    with self.assertRaises(pilot.Stop):
                        p.check_canvas(w, p.sheet, sent=True)
                    self.assertTrue(pictured())
                    self.assertFalse(pictured())

                sent.BOOK.begin(goal)
                self.assertTrue(pictured())
                self.assertFalse(pictured())
                if maker is anthropic_key:
                    self.assertIn("synthetic", asked[-1][2])
                strong.cut += 1
                gone()
                p.drop()
                gone()
                sent.BOOK.begin(goal)
                gone()
                sent.BOOK.begin(goal)               # and the first question of this one is not put to the ordinary conversation
                p.sheet, lines = (*p.observation(), *p.sheet[2:]), queue.Queue()
                lines.plan_rules = "Only these windows"
                p.think("Several windows", lines)
                self.assertEqual((asked[-1][:2], p.pictured), (("Several windows" + b.hurry, True), p.sheet))
                gone()
                w.sight.read, w.sight.reads = b"changed", 2
                gone()

    def test_late_tokens_and_multiple_turns_stay_with_original_task(self):
        b = brain.make("brain", "Rules", setup=self.setup(False))
        sent.BOOK.begin("first")
        b.ask("one")
        first = sent.BOOK.list[-1]
        e = first.costs[0]
        b.ask("two")
        sent.BOOK.over("first", "done", "", 1)
        self.assertEqual(meter.book.task()["questions"], 2)
        self.assertEqual(meter.book.task()["read"], 200)
        self.ask(b, "second")
        meter.book.spent(e, 150, 30, 15, more=False)
        self.assertEqual(meter.book.task()["read"], 100)
        sent.BOOK.list.pop()
        self.assertEqual(meter.book.task()["read"], 250)
        sent.BOOK.begin("short command")
        sent.BOOK.over("short command", "done", "", 1)
        self.assertEqual(meter.book.task()["questions"], 0)
        self.assertIn("No model calls", meter.book.task()["say"])
        sent.BOOK.list.clear()
        self.assertEqual(meter.book.task()["models"], [])

    def test_unknown_usage_and_redirects_never_become_free(self):
        with patch.object(Model, "ask", return_value=dict(text="ok")):
            b = brain.make("brain", "Rules", setup=self.setup(False))
            self.ask(b, "job")
        self.assertFalse(meter.book.task()["complete"])
        self.assertIsNone(meter.book.task()["amount"])
        self.assertIn("not reported", meter.book.task()["say"])
        m = parts.mind(dict(use="claude", plan_only=True), 0, parts.FILE)
        with patch.object(parts, "redirected", return_value=("ANTHROPIC_BASE_URL", "https://gateway.example")):
            self.assertNotIn("free", meter.cost(m).lower())
        self.assertNotIn("free", meter.cost(parts.mind(dict(use="api", address="http://127.0.0.1:8080/v1", model="small"), 0, parts.FILE)).lower())

    def test_keyed_local_fallback_probe_and_disclosure(self):
        import fallback
        import choices
        m = parts.mind(dict(use="local", model="small", key="LOCAL_MODEL_KEY"), 0, parts.FILE)
        with patch.object(choices, "models", return_value=["small"]) as probe:
            self.assertTrue(fallback.answers(m))
            probe.assert_called_once_with(m["address"], "LOCAL_MODEL_KEY")
        remote = parts.mind(dict(use="local", model="small", address="https://model.example/v1"), 0, parts.FILE)
        self.assertIn("internet", fallback.name(remote))
        self.assertNotIn("another PC", fallback.name(remote))

    def test_extra_cannot_enable_thinking_and_task_followup_stays_strong(self):
        setup = self.setup(extra=dict(reasoning_effort="high", chat_template_kwargs=dict(enable_thinking=True)))
        b = brain.make("brain", "Rules ⟦", setup=setup)
        sent.BOOK.begin("scroll down")
        b.ask('Goal: "scroll down"\nWindow: Test')
        m = self.models[-1].config
        self.assertEqual(m["extra"]["reasoning_effort"], "none")
        self.assertFalse(m["extra"]["chat_template_kwargs"]["enable_thinking"])
        b.ask('Goal: "scroll down"\nProblem: something changed')
        self.assertEqual(b.runs["model"], "strong")
        self.assertEqual(meter.book.task()["questions"], 2)
        self.assertIn("Previous helper proposal (not proof", b.strong.calls[-1][0])
        b.ask("Problem: another change")
        self.assertNotIn("Previous helper proposal", b.strong.calls[-1][0])

    def test_endpoint_rejecting_non_thinking_never_retries_or_bills_strong(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        self.build.stop()
        self.guard.stop()
        requests = []
        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                body = json.dumps(dict(error=dict(message="reasoning_effort unsupported", type="invalid_request_error"))).encode()
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        address = f"http://127.0.0.1:{server.server_port}/v1"
        setup = self.setup()
        setup["brain"].update(address=address, model="paid-strong")
        setup["helper"].update(address=address, model="small")
        b = brain.make("brain", "Return a scroll step.", setup=setup)
        try:
            with self.assertRaises(brain.Down):
                self.ask(b, "scroll down")
            self.assertEqual(len(requests), 1)
            self.assertEqual(requests[0]["model"], "small")
            self.assertEqual(requests[0]["reasoning_effort"], "none")
        finally:
            b.close()
            server.shutdown()
            server.server_close()
            thread.join()

    def test_changing_helper_replaces_planner_before_next_request(self):
        import choices
        old, new = self.setup(), self.setup()
        new["helper"] = dict(new["helper"], model="replacement")
        old_brain = brain.make("brain", "Rules ⟦", setup=old)
        host = SimpleNamespace(addons={}, minds={}, failed={})
        session = SimpleNamespace(host=host, limited=None, active=False,
                                  terppilot=SimpleNamespace(busy=threading.Lock(), brain=old_brain),
                                  outside=SimpleNamespace(goals=0), thinker=Model(), searcher=None,
                                  new_brain=lambda setup, _: brain.make("brain", "Rules ⟦", setup=setup),
                                  new_thinker=lambda _: Model(), warm_search=Mock(), introduce=Mock(), log=Mock())
        with patch.object(parts, "now", return_value=old), patch.object(choices, "wanted", return_value=[]), patch.object(choices, "anew", return_value=[]):
            swap, undo = choices.refit(session, new, threading.Event())
            swap()
        self.ask(session.terppilot.brain, "scroll down")
        self.assertEqual(session.terppilot.brain.runs["model"], "replacement")
        self.assertTrue(old_brain.strong.dead)

    def test_read_ahead_cost_follows_task_and_forgetting_removes_it(self):
        b = brain.make("brain", "Rules", setup=self.setup(False))
        sent.BOOK.begin("")
        b.ask("He has just begun")
        sent.BOOK.begin("scroll down")
        b.ask('Goal: "scroll down"')
        self.assertEqual(meter.book.task()["questions"], 2)
        self.assertEqual(meter.book.task()["read"], 200)
        sent.BOOK.forget()
        self.assertEqual(meter.book.task()["questions"], 0)
        self.assertEqual(meter.book.task()["read"], 0)

    def test_cost_words_and_missing_helper(self):
        q = meter.Meter(None)
        for text in ("how much did that cost", "what did the last task cost", "show task cost"):
            self.assertEqual(q.quick(text, None)["act"], "cost")
        with self.assertRaises(parts.Wrong):
            parts.read(said=dict(brain=dict(fast=True)))


if __name__ == "__main__":
    unittest.main()
