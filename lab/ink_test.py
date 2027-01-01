"""Streaming ink and live anchors, without importing Windows or opening a window.

The production classes are compiled unchanged; only the OS and clock are supplied.
    python lab/ink_test.py
"""
import ast
import ctypes as c
import json
import math
import os
import re
import sys
import threading
import time
import unittest
from ctypes import wintypes as w
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import easel
import scene
import things

SOURCE = Path(os.environ.get('INK_SOURCE', ROOT / 'src/draw.py'))
TREE = ast.parse(SOURCE.read_text(encoding='utf-8'))
NAMES = {'Lesson', 'Glue', 'Draw', 'flat', 'corners', 'unquoted', 'plain_words', 'address', 'boxes'}
ENV = dict(c=c, w=w, json=json, math=math, os=os, re=re, threading=threading, time=time,
           scene=scene, easel=easel, things=things, monitors=N(NAME='screen'), native=N(stretch=lambda h: 1),
           pc=N(Trouble=RuntimeError), PACE=2.75, VALUE=30045,
           sent=N(BOOK=N(shut=lambda h: False)),
           ARTIST=next(ast.literal_eval(n.value) for n in TREE.body if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'ARTIST' for t in n.targets)),
           frame=lambda h: (0, 0, 1920, 1080), address=lambda d: None,
           u=N(IsWindowVisible=lambda h: True, IsIconic=lambda h: False,
               WindowFromPoint=lambda p: 1, GetAncestor=lambda h, k: 1))
exec(compile(ast.Module([n for n in TREE.body if getattr(n, 'name', None) in NAMES or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('LINE', 'PAIR')], []), str(SOURCE), 'exec'), ENV)
Lesson, Glue, Draw = (ENV[k] for k in ('Lesson', 'Glue', 'Draw'))
SCREEN = dict(id=0, x=0, y=0, w=1920, h=1080, scale=1)


def lesson():
    host = N(engaged=True, log=lambda *a, **k: None, say=lambda *a, **k: None, know=lambda *a: None,
             brain=lambda *a: N(close=lambda: None))
    d = N(batch=1, host=host, trim=lambda *a: None)
    out = Lesson(d, 'Water flows downhill', None, SCREEN, title='Water')
    out.asked = time.perf_counter()
    return out


class InkTests(unittest.TestCase):
    def test_first_shape_before_words_finish(self):
        l = lesson()
        l.feed('{"draw":[{"k":"free","points":[[20,20],[80,60]]}],"say":"Water')
        got = threading.Event()
        l.sketch = lambda shapes: got.set()
        t = threading.Thread(target=l.play)
        t.start()
        try:
            self.assertTrue(got.wait(.15), 'first finished stroke waited for the rest of say')
        finally:
            l.over.set(); t.join(1)

    def test_first_thing_is_drawn_before_its_own_bracket_closes(self):
        l, put = lesson(), []
        l.draw.lock, l.draw.made = threading.RLock(), []
        def keep(groups, *a, **k):
            ids = []
            for g in groups:
                ids.append(g.get("same") or str(len(put)))
                put.append(g)
                l.draw.made.append(dict(id=ids[-1], batch=1, name=g["id"]))
            return ids
        l.draw.put = keep
        l.plate(); put.clear()
        t = threading.Thread(target=l.play); t.start()
        words = lambda: {p["v"] for g in put for p in g["parts"] if p["k"] == "text"}
        try:
            l.feed('{"form":"scene","draw":[{"k":"thing","id":"sun","look":"sun",')
            end = time.time() + 1
            while not put and time.time() < end: time.sleep(.01)
            self.assertTrue(any(p["k"] == "ink" for g in put for p in g["parts"]), "nothing is drawn while its words are still being written")
            l.feed('"text":"Sunlight","at":"left"}],"say":"Sun')
            end = time.time() + 1
            while "Sunlight" not in words() and time.time() < end: time.sleep(.01)
            self.assertIn("Sunlight", words())
            self.assertEqual({g.get("same") for g in put[1:]}, {l.there["t0"][0]}, "the thing was drawn a second time")
        finally:
            l.over.set(); t.join(1)

    def test_later_stroke_waits_for_its_words(self):
        l = lesson()
        l.feed('{"draw":[{"k":"ring","on":1},{"k":"underline","on":2,"when":"outlet"}],"say":"The water')
        got = []
        l.sketch = lambda shapes: got.extend(shapes)
        t = threading.Thread(target=l.play); t.start()
        try:
            time.sleep(.06)
            self.assertEqual([s['k'] for s in got], ['ring'])
        finally:
            l.over.set(); t.join(1)

    def test_ink_does_not_run_ahead_of_a_paused_voice(self):
        l = lesson()
        l.feed(json.dumps(dict(draw=[dict(k='ring',on=1), dict(k='point',on=2,when='outlet')],
                               say='Water moves through the filter and only later reaches the outlet.')))
        drawn, now, sleeps = [], [100.], [0]
        l.sketch = lambda shapes: drawn.extend(shapes)
        l.host.say = lambda *a, **k: l.heard('Water')
        def sleep(_):
            sleeps[0] += 1
            now[0] += 10
            if sleeps[0] == 2: l.over.set()
        with patch.dict(ENV, time=N(perf_counter=lambda: now[0], sleep=sleep)):
            l.play()
        self.assertEqual([s['k'] for s in drawn], ['ring'])

    def cut_off(self, silent):
        """Two lines. He cuts in at the first word of the first one; silent: seconds until his question and its answer are over, None: never. When each line was said, what was drawn, and how long it took."""
        l = lesson()
        for n, word in enumerate(('filter', 'outlet')):
            l.feed(json.dumps(dict(draw=[dict(k='ring', on=n, when=word)], say=f'Water moves on and reaches the {word}.')))
        l.ended = True
        drawn, said, now = [], [], [100.]
        l.sketch = lambda shapes: drawn.extend(s['on'] for s in shapes)
        def say(text, **k):
            said.append(now[0] - 100)
            if len(said) == 1: l.heard('Water')
        l.host.say = say
        def sleep(_):
            now[0] += .1
            l.host.engaged = silent is None or now[0] < 100 + silent
            if now[0] > 400: l.over.set()
        with patch.dict(ENV, time=N(perf_counter=lambda: now[0], sleep=sleep)):
            l.play()
        return said, drawn, now[0] - 100

    def test_a_lesson_goes_on_after_he_cut_in(self):
        said, drawn, took = self.cut_off(1)
        self.assertEqual((len(said), drawn), (2, [0, 1]))
        self.assertLess(took, 20)

    def test_its_next_line_waits_for_his_question_and_the_answer(self):
        said, drawn, took = self.cut_off(30)
        self.assertEqual((len(said), drawn), (2, [0, 1]))
        self.assertGreater(said[1], 30)
        self.assertLess(took, 50)

    def test_a_slow_voice_holds_it_for_two_minutes_and_not_for_good(self):
        said, drawn, took = self.cut_off(None)
        self.assertEqual((len(said), drawn), (2, [0, 1]))
        self.assertGreater(said[1], 110)

    def test_pretty_json_chunk_boundaries_and_quoted_braces(self):
        l = lesson()
        text = json.dumps(dict(draw=[dict(k='text', text='A } and "B"'), dict(k='ring', on=7)], say='Read the label.'), indent=2)
        for char in text:
            l.feed(char)
        self.assertEqual(len(l.beats), 1)
        self.assertEqual(l.beats[0]['say'], 'Read the label.')
        self.assertEqual(l.beats[0]['shapes'], [dict(k='text', text='A } and "B"'), dict(k='ring', on=7)])
        self.assertTrue(l.beats[0]['done'])

    def test_every_shape_of_a_whole_answer_is_read_once(self):
        from drawings import ASKED
        for name, (_, _, beats) in ASKED.items():
            l = lesson()
            for i in range(0, len(text := "\n".join(json.dumps(b, ensure_ascii=False) for b in beats) + "\n"), 4):
                l.feed(text[i:i + 4])
            self.assertEqual([b["shapes"] for b in l.beats], [b["draw"] for b in beats], name)
            self.assertEqual([b["say"] for b in l.beats], [b["say"] for b in beats], name)
            self.assertEqual(l.head, {k: v for k, v in beats[0].items() if k not in ("draw", "say")}, name)

    def test_small_slips_in_the_brackets_cost_one_shape_at_most(self):
        l = lesson()
        l.feed('{"form":"talk","draw":[{"k":"thing","id":"pc","look":"laptop"}]],"say":"One."}\n'                                # one ] too many
               '{"draw":[{"k":"thing","id":"a","text":"A"},{"k":"arrow","from":"pc","to":"a","text":"asks" xx],"say":"Two."}\n'    # a slip in the last shape
               '{"draw":[{"k":"thing","id":"b","text":"B"}],"say":"Three.\n'                                                       # never closed
               '{"draw":[{"k":"thing","id":"c","text":"C"},"{"k":"thing","id":"d","text":"D"}],"say":"Four."}\n'                  # a stray quote
               '{"draw":[{"k":"ring","on":"c"}],"say":"Five."}\n')
        self.assertEqual([b["say"] for b in l.beats], ["One.", "Two.", "Three.", "Four.", "Five."])
        self.assertTrue(all(b["done"] for b in l.beats))
        self.assertEqual([[s.get("id") or s["k"] for s in b["shapes"]] for b in l.beats], [["pc"], ["a", "arrow"], ["b"], ["c", "d"], ["ring"]])
        self.assertEqual(l.beats[1]["shapes"][1], {"k": "arrow", "from": "pc", "to": "a", "text": "asks"})
        self.assertEqual(l.head, dict(form="talk"))

    def test_simple_shape_and_single_draw(self):
        l = lesson()
        l.feed('```json\n{"k":"ring","on":7}\n{"draw":{"k":"underline","on":8},"say":"Below."}\n```')
        self.assertEqual([s for b in l.beats for s in b['shapes']], [dict(k='ring', on=7), dict(k='underline', on=8)])
        self.assertTrue(all(b['done'] for b in l.beats))

    def test_text_only_model_can_explain_controls_without_capture(self):
        l = lesson()
        l.window = N(at=dict(window_id=1), describe=lambda: '[7] button Save')
        l.host.private = lambda: None
        calls = []
        def ask(text, feed, *, prepare):
            prompt, picture = prepare(N(sees=False))
            calls.append((prompt, picture))
            feed('{"draw":[{"k":"ring","on":7}],"say":"Save here."}')
        l.host.brain = lambda *a: N(ask=ask)
        l.write()
        self.assertEqual(len(calls), 1)
        self.assertIn('[7] button Save', calls[0][0])
        self.assertIsNone(calls[0][1])
        self.assertEqual(l.beats[0]['shapes'], [dict(k='ring', on=7)])

    def test_stopped_stream_cannot_add_ink(self):
        l = lesson(); l.over.set()
        with self.assertRaises(InterruptedError): l.feed('{"draw":[{"k":"ring","on":7}]}')
        self.assertEqual(l.beats, [])

    def test_reused_control_is_not_its_previous_mark(self):
        el = N(CurrentName='Save', CurrentAutomationId='save', CurrentBoundingRectangle=N(left=30, top=40, right=80, bottom=60))
        g = Glue(1, [(30, 40, 80, 60)], el=el)
        el.CurrentName = 'Delete'
        with self.assertRaises(ValueError): g.now()

    def test_hidden_native_child_does_not_keep_its_mark(self):
        el = N(CurrentName='Save', CurrentNativeWindowHandle=2, CurrentIsOffscreen=False)
        g = Glue(1, [(30,40,80,60)], el=el)
        with patch.dict(ENV, u=N(IsWindowVisible=lambda h: h.value == 1, IsIconic=lambda h: False,
                                 WindowFromPoint=lambda p: 1, GetAncestor=lambda h, k: 1)):
            self.assertFalse(g.seen(g.first))

    def test_scroll_and_move_use_physical_control_bounds(self):
        for scale in (1, 1.25, 1.5, 1.75, 2):
            for origin in (-1920, 0, 2560):
                el = N(CurrentName='Save', CurrentBoundingRectangle=N(left=origin+30, top=400, right=origin+130, bottom=440))
                g = Glue(1, [(origin+30, 400, origin+130, 440)], el=el)
                el.CurrentBoundingRectangle = N(left=origin+round(60*scale), top=240, right=origin+round(160*scale), bottom=280)
                self.assertEqual(g.now(), [(origin+round(60*scale), 240, origin+round(160*scale), 280)])

    def test_ambiguous_control_names_are_not_guessed(self):
        rows = {i: dict(id=i, label='Save', role='Button', el=N(CurrentBoundingRectangle=N(left=i*100, top=100, right=i*100+80, bottom=140))) for i in (1, 2)}
        d = Draw.__new__(Draw); d.words = lambda *a: None
        window = N(at=dict(window_id=1), body=list(rows.values()), rows=rows, doc=None)
        self.assertIsNone(d.locate(window, 'Save'))
        self.assertIsNotNone(d.locate(window, 2))
        self.assertIsNone(d.locate(window, 'Svae'))

    def test_stale_anchor_hides_on_first_failed_read(self):
        class Missing:
            hwnd, doc, lost = 1, None, 0
            def now(self): raise ValueError('gone')
        d = Draw.__new__(Draw)
        d.lock, d.closed, d.follower = threading.RLock(), False, None
        d.made = [dict(glue=Missing(), id='mark', screen=0, show=True, dx=0, dy=0)]
        d.screens = lambda: None
        sent = []
        d.host = N(push=lambda **m: sent.append(m))
        fake_time = N(perf_counter=lambda: 1., sleep=lambda _: setattr(d, 'closed', True))
        with patch.dict(sys.modules, page=N(client=lambda: None)), patch.dict(ENV, time=fake_time, u=N(IsWindow=lambda h: True)):
            d.watch()
        self.assertEqual(sent, [dict(t='draw', op='move', screen=0, moves=[['mark', 0, 0, False]])])


class Formulas(unittest.TestCase):
    def test_a_root_keeps_its_degree(self):
        """The cube root of 8 was drawn as the square root of 8."""
        signs = lambda tex: [b['v'] for b in scene.formula(tex, 40)[3] if 'v' in b]
        self.assertEqual(signs(r'\sqrt{8}=2'), ['8', '=', '2'])
        self.assertEqual(signs(r'\sqrt[3]{8}=2'), ['3', '8', '=', '2'])
        self.assertEqual(signs(r'\sqrt[n+1]{x}'), ['n', '+', '1', 'x'])
        for tex in (r'\sqrt[3]{8}', r'\sqrt[n+1]{x}', r'\sqrt[3]{\frac{1}{8}}'):
            width, up, down, bits = scene.formula(tex, 40)
            small, root = [b for b in bits if 'v' in b and b['s'] == 20], next(b for b in bits if 'p' in b and len(b['p']) == 5)
            hook = root['p'][2]
            for b in small:
                self.assertLessEqual(b['x'] + b['w'], root['p'][3][0], tex)          # left of what stands under the root
                self.assertLess(b['y'], root['p'][0][1] - 2, tex)                   # over the hook and not on it
                self.assertLessEqual(-up, b['y'] - .72 * b['s'] + .01, tex)         # and inside what is kept free for it
            self.assertGreaterEqual(width, root['p'][4][0], tex)
            self.assertGreater(hook[0], root['p'][0][0])


if __name__ == '__main__':
    unittest.main()
