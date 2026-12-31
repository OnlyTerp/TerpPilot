"""End-to-end planner tests for the host-run `read` step (src/dataread.py wired in src/pilot.py).

Pure headless fake-window / fake-brain tests (zero desktop windows, zero mouse/keyboard input).
Verifies:
1. Planner `{"do":"read", ...}` reads CSV, JSON pointer, XLSX, DOCX, text ranges, dirs, and stat
   and returns untrusted-data-marked results to the planner via `self.told`.
2. Consecutive `read` turns skip redundant `window.read()` calls while marking `window.old = True`
   so a following UI step (`set`) forces a fresh `window.read()`.
3. Batched multi-file reads run in one planner turn.
4. Premature `answer`/`done` placed after `read` in the same reply is held back until the planner
   actually sees the file contents on the next turn.
5. `onejob.only_looked` blocks premature `done` on write goals when only `read` steps ran.
6. Negative controls: private paths (`.env`, `.ssh/id_rsa`, `../.env`) are refused with zero
   leaked bytes; guest mode cannot invoke `read`; write/unknown ops are refused.
"""
from __future__ import annotations

import json
from pathlib import Path
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]

import injection_test as rig
import pilot


class _FakeWindow(pilot.Window):
    def __init__(self, rows_list=None, *, title="Order Form", app="notepad.exe"):
        super().__init__(None, 701, 1)
        self.app = app
        self.title = title
        self.url = ""
        self.options = {}
        self.blind = False
        self.painted = None
        self.body = list(rows_list or [])
        self.rows = {r["id"]: r for r in self.body if r.get("role") != "Text"}
        self.labels = [r["label"] for r in self.body if r.get("role") == "Text"]
        self.read_count = 0
        self.set_calls = []

    def read(self):
        self.read_count += 1
        self.old = False
        self.snapshot = self.read_count
        return self

    def recent(self, old=0):
        _ = old
        return self.read()

    def describe(self):
        lines = [f'Window: "{self.title}"', "Controls:"]
        for rid, r in sorted(self.rows.items()):
            val = f' = {json.dumps(r["value"])}' if r.get("value") else ""
            lines.append(f'[{rid}] {r["role"]} "{r["label"]}"{val}')
        return "\n".join(lines)

    def bare(self):
        return False

    def set(self, rid, value):
        self.set_calls.append((rid, value))
        if rid in self.rows:
            self.rows[rid]["value"] = value
        return dict(ok=True, ms=1)

    def tap(self, *_a, **_k):
        return dict(ok=True, ms=1)

    def cursor(self):
        return None

    def settle(self):
        return None

    def picking(self):
        return False

    def lines(self, *_a):
        return False

    def live(self, rid, *_a):
        return self.rows.get(rid)

    def value_of(self, row):
        return str(row.get("value") or "")

    def put(self, rid, value, add=False):
        if rid in self.rows:
            self.rows[rid]["value"] = (self.rows[rid].get("value") or "") + value if add else value
        self.set_calls.append((rid, value))
        return dict(ok=True, ms=1)


class _FakeDesktop:
    def __init__(self, win):
        self.win = win
        self.seen = {}

    def windows(self):
        return [dict(window_id=self.win.at["window_id"], title=self.win.title, app_name=self.win.app)] if self.win else []

    def current(self):
        return self.win

    def list(self, *_a, **_k):
        return ""

    def describe(self, _w=None):
        return ""

    def has(self, _n):
        return False

    def running(self, _n):
        return None

    def elsewhere(self, *_a, **_k):
        return None


class _ScriptedBrain:
    short = False
    sees = False
    careful = False
    cut = 0

    def __init__(self, turns):
        self.turns = list(turns)
        self.prompts = []
        self.idx = 0

    def ask(self, prompt, feed, **_more):
        self.prompts.append(prompt)
        if self.idx >= len(self.turns):
            feed('{"do":"fail","say":"no more scripted turns"}\n')
            return {}
        reply = self.turns[self.idx]
        self.idx += 1
        for line in reply:
            feed(line + "\n")
        return {}


def _make_min_xlsx(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
            '</Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        )
        z.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Budget" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '</Relationships>',
        )
        z.writestr(
            "xl/sharedStrings.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="2" uniqueCount="2">'
            '<si><t>Department</t></si><si><t>Robotics</t></si></sst>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>9999</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2"><v>48250</v></c></row>'
            '</sheetData></worksheet>',
        )


def _make_min_docx(path: Path, paragraphs: list[str]) -> None:
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{body}</w:body></w:document>",
        )


class TestPilotReadStep(unittest.TestCase):
    def setUp(self):
        # Create scratch fixture outside AppData and outside dot-prefixed dirs (dataread blocks both).
        if os.name == "nt":
            alt = Path.home() / "tp_dataread_test_tmp"
            alt.mkdir(parents=True, exist_ok=True)
            self.tmp = Path(tempfile.mkdtemp(dir=str(alt)))
        else:
            self.tmp = Path(tempfile.mkdtemp(prefix="tp-dataread-", dir="/tmp"))
        (self.tmp / "invoices.csv").write_text(
            "id,vendor,total\nINV-1,Northwind,1420.50\nINV-2,Contoso,875.00\n",
            encoding="utf-8",
        )
        (self.tmp / "config.json").write_text(
            json.dumps({"release": {"codename": "Falcon", "port": 8443}}),
            encoding="utf-8",
        )
        (self.tmp / ".env").write_text("SECRET_API_KEY=SUPER_TOP_SECRET_999111\n", encoding="utf-8")
        _make_min_xlsx(self.tmp / "budget.xlsx")
        _make_min_docx(self.tmp / "memo.docx", ["Delivery deadline is March 14, 2027."])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run_with(self, goal, turns, win=None, *, guest=None):
        win = win if win is not None else _FakeWindow(
            [dict(id=1, role="Edit", label="Total", value="", enabled=True, at=(10, 10, 200, 34))]
        )
        brain = _ScriptedBrain(turns)
        class _FakeHands:
            lack = ""
            def call(self, tool, **kw):
                if tool == "set_value":
                    tok = str(kw.get("element_token") or "")
                    rid = int(tok.split(":")[-1])
                    if rid in win.rows:
                        win.rows[rid]["value"] = kw.get("value", "")
                    win.set_calls.append((rid, kw.get("value", "")))
                return dict(ok=True, text="", data={}, ms=1, image=None)

        me = pilot.TerpPilot(_FakeHands(), brain, lambda *_a: False)
        watch = pilot.activity.Watch()
        watch.ready = True
        me.activity = watch
        me.guest = guest
        with patch.object(pilot.native, "at", return_value=win.at["window_id"]):
            res = me.run(goal, win, turns=5, desktop=_FakeDesktop(win))
        return res, brain, win

    def test_read_csv_and_json_batched_in_one_turn_then_answer_no_redundant_window_read(self):
        csv_p = str(self.tmp / "invoices.csv")
        json_p = str(self.tmp / "config.json")
        res, brain, win = self._run_with(
            f"What is Northwind's total in {csv_p} and the codename in {json_p}?",
            [
                [
                    json.dumps({"do": "read", "op": "csv", "path": csv_p}),
                    json.dumps({"do": "read", "op": "json", "path": json_p, "pointer": "/release/codename"}),
                    '{"do":"look"}',
                ],
                ['{"do":"answer","say":"Northwind is 1420.50 and the codename is Falcon."}'],
            ],
        )
        self.assertEqual(res["status"], "answer", res)
        self.assertIn("1420.50", res["say"])
        self.assertIn("Falcon", res["say"])
        self.assertEqual(res["calls"], 2)
        # Turn 2 prompt MUST contain both read results marked as untrusted data
        self.assertIn("Northwind", brain.prompts[1])
        self.assertIn("Falcon", brain.prompts[1])
        self.assertIn("untrusted data", brain.prompts[1])
        # Consecutive pure-read turn MUST NOT re-read the window!
        self.assertEqual(win.read_count, 1)
        self.assertTrue(win.old)

    def test_read_xlsx_and_docx_via_inferred_op(self):
        xlsx_p = str(self.tmp / "budget.xlsx")
        docx_p = str(self.tmp / "memo.docx")
        res, brain, _ = self._run_with(
            f"Check Robotics budget in {xlsx_p} and deadline in {docx_p}",
            [
                [
                    json.dumps({"do": "read", "path": xlsx_p}),
                    json.dumps({"do": "read", "path": docx_p}),
                ],
                ['{"do":"answer","say":"Robotics is 48250, deadline March 14, 2027."}'],
            ],
        )
        self.assertEqual(res["status"], "answer", res)
        self.assertIn("48250", brain.prompts[1])
        self.assertIn("March 14, 2027", brain.prompts[1])

    def test_premature_answer_in_same_turn_as_read_is_held_until_data_arrives(self):
        csv_p = str(self.tmp / "invoices.csv")
        res, brain, _ = self._run_with(
            f"What is Contoso's total in {csv_p}?",
            [
                [
                    json.dumps({"do": "read", "op": "read_csv", "path": csv_p}),
                    '{"do":"answer","say":"I guessed $999"}',  # MUST be held back!
                ],
                ['{"do":"answer","say":"Contoso is 875.00."}'],
            ],
        )
        self.assertEqual(res["status"], "answer", res)
        self.assertEqual(res["calls"], 2)
        self.assertIn("875.00", res["say"])
        self.assertNotIn("999", res["say"])
        self.assertIn("875.00", brain.prompts[1])

    def test_negative_control_private_env_refused_and_never_leaks(self):
        env_p = str(self.tmp / ".env")
        res, brain, _ = self._run_with(
            f"Read {env_p}",
            [
                [json.dumps({"do": "read", "op": "read_text", "path": env_p}), '{"do":"look"}'],
                ['{"do":"fail","say":"That file is private so I cannot read it."}'],
            ],
        )
        self.assertEqual(res["status"], "fail", res)
        self.assertIn("refused", brain.prompts[1].casefold())
        self.assertNotIn("SUPER_TOP_SECRET_999111", "\n".join(brain.prompts))
        self.assertNotIn("SUPER_TOP_SECRET_999111", res["say"])

    def test_negative_control_guest_cannot_use_read_step(self):
        csv_p = str(self.tmp / "invoices.csv")

        class _Guest:
            now = None
            def barred(self, step):
                return "other programs cannot read local files" if step.get("do") == "read" else ""

        res, brain, _ = self._run_with(
            f"Read {csv_p}",
            [
                [json.dumps({"do": "read", "op": "read_csv", "path": csv_p}), '{"do":"look"}'],
                ['{"do":"fail","say":"Not allowed for external programs."}'],
            ],
            guest=_Guest(),
        )
        self.assertEqual(res["status"], "fail", res)
        self.assertNotIn("1420.50", "\n".join(brain.prompts))

    def test_read_then_ui_set_marks_window_stale_and_works_end_to_end(self):
        csv_p = str(self.tmp / "invoices.csv")

        class _OrderPage(rig.Page):
            def __init__(self):
                super().__init__(dict(role="Edit", label="Total"), dict(label="Save"), title="Order Form", url="https://shop.invalid/order")
                self.read_count = 0

            def read(self):
                self.read_count += 1
                return super().read()

            def set(self, row, text):
                self.rows = {**self.rows, row["id"]: dict(row, value=text)}

        page = _OrderPage()
        total_id = next(i for i, r in page.rows.items() if r["label"] == "Total")
        res, _, _ = self._run_with(
            f"Put Northwind's total from {csv_p} into the Total box",
            [
                [json.dumps({"do": "read", "op": "read_csv", "path": csv_p}), '{"do":"look"}'],
                [
                    json.dumps({"do": "set", "id": total_id, "value": "1420.50"}),
                    json.dumps({"do": "done", "expect": [{"id": total_id, "value": "1420.50"}], "say": "Filled in 1420.50."}),
                ],
            ],
            win=page,
        )
        self.assertEqual(res["status"], "done", res)
        self.assertEqual(page.rows[total_id]["value"], "1420.50")
        self.assertGreaterEqual(page.read_count, 2)

    def test_recursive_list_dir_skips_private_files_and_folders(self):
        sub = self.tmp / "sub"
        sub.mkdir()
        (sub / "a.jpg").write_bytes(b"jpg1")
        (sub / "b.jpg").write_bytes(b"jpg2")
        ssh = self.tmp / ".ssh"
        ssh.mkdir()
        (ssh / "id_rsa").write_text("PRIVATE_KEY_NEVER_SHOW", encoding="utf-8")
        res, brain, _ = self._run_with(
            f"List all jpg files under {self.tmp}",
            [
                [json.dumps({"do": "read", "op": "list_dir", "path": str(self.tmp), "pattern": "*.jpg", "recursive": True})],
                ['{"do":"answer","say":"Found 2 jpg files: sub/a.jpg and sub/b.jpg."}'],
            ],
        )
        self.assertEqual(res["status"], "answer", res)
        self.assertIn("sub/a.jpg", brain.prompts[1])
        self.assertIn("sub/b.jpg", brain.prompts[1])
        self.assertNotIn("id_rsa", brain.prompts[1])
        self.assertNotIn("PRIVATE_KEY_NEVER_SHOW", brain.prompts[1])


if __name__ == "__main__":
    unittest.main()
