"""Reading data without a window, receipts of commands, and waiting for a condition: src/dataread.py, src/cmdreceipt.py and src/condwait.py.

    python lab/dataread_receipt_test.py -v

Real files in a folder of its own beside the project, because AppData, where the usual temp folder is, is private here. No window, model, network or command.
"""
from here import ROOT
import contextlib
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [ROOT]
import _winapi
import dataread
import letgo
import papers  # loaded before anything is watched: dataread loads it with the first Office file
import privacy
from cmdreceipt import FailureMemory, build_receipt
from condwait import ConditionSpec, ConditionWaiter

KEY = "sk-" + "a1B2c3D4" * 4            # put together here, so that nothing in this file looks like a real one
PEM = "-----BEGIN " + "RSA PRIVATE KEY-----\n" + "MIIEabcdefgh\n" * 5 + "-----END " + "RSA PRIVATE KEY-----"
CHANGES, WATCHING = [], []


def hook(event, args):
    """What Python itself tells of every file that is opened for writing, and of everything that is started, moved or deleted."""
    if WATCHING:
        if event == "open" and (args[2] or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND) or event in (
                "subprocess.Popen", "os.system", "os.startfile", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.link", "os.symlink", "os.chmod", "os.utime", "os.truncate", "_winapi.CreateProcess", "_winapi.CreateJunction"):
            CHANGES.append((event, str(args[0])))


sys.addaudithook(hook)


@contextlib.contextmanager
def watched():
    CHANGES.clear()
    WATCHING.append(1)
    try:
        yield CHANGES
    finally:
        WATCHING.clear()


def xlsx(path, sheets, shared=()):
    """sheets: {name: the XML of its rows}."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns="m" xmlns:r="r"><sheets>' + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="p">' + "".join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + "</Relationships>")
        z.writestr("xl/sharedStrings.xml", '<sst xmlns="m">' + "".join(f"<si><t>{x}</t></si>" for x in shared) + "</sst>")
        z.writestr("xl/styles.xml", '<styleSheet xmlns="m"><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
        for i, rows in enumerate(sheets.values(), 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'<worksheet xmlns="m"><sheetData>{rows}</sheetData></worksheet>')


def docx(path, body):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body>{body}</w:body></w:document>')


said = lambda *texts: "".join(f"<w:p><w:r><w:t>{x}</w:t></w:r></w:p>" for x in texts)


class Files(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp(prefix=".check-", dir=Path(ROOT).parent))
        self.addCleanup(shutil.rmtree, self.top, True)
        self.put(".gitignore", "*\n")

    def put(self, name, text):
        p = self.top / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode())
        return p

    def good(self, result, kind, path, cut=False):
        self.assertTrue(result.ok, result.error)
        at = os.stat(path)
        self.assertEqual((result.kind, result.size_bytes, result.mtime, result.truncated, result.untrusted_data, result.error), (kind, at.st_size, at.st_mtime, cut, True, ""))
        self.assertTrue(os.path.samefile(result.path, path))
        return result.data

    def refused(self, result, word="refused"):
        self.assertFalse(result.ok)
        self.assertIn(word, result.error)
        self.assertIsNone(result.data)
        self.assertIsNone(result.size_bytes)
        self.assertIs(result.untrusted_data, True)


class Private(Files):
    def every(self, path, **more):
        for name, (call, _) in dataread.OPS.items():
            with self.subTest(op=name, path=str(path)):
                self.refused(call(path, **more))

    def test_what_is_private_is_refused_by_every_call(self):
        for name in (".env", ".env.local", ".ssh/id_rsa", ".ssh/known_hosts", ".aws/config", ".gnupg/pubring.kbx", "id_rsa", "id_ed25519", "secret.pem", "server.KEY",
                     "credentials", "credentials.json", "secrets.yaml", "secrets/plain.txt", ".git/config", "my passwords.txt"):
            self.every(self.put(name, "TOP=1"))
            self.assertTrue(dataread.is_private_path(self.top / name), name)
        self.refused(dataread.list_dir(self.top / ".ssh"))

    def test_ordinary_names_are_not(self):
        for name in ("a.txt", "env.txt", "environment.md", "secretary.txt", "keyboard.txt", "monkey.csv", "token_count.csv", "src/config"):
            self.assertFalse(dataread.is_private_path(self.put(name, "x")), name)

    def test_no_other_way_of_writing_it(self):
        self.put(".env", "TOP=1")
        self.put("sub/a.txt", "x")
        top = str(self.top)
        for path in (f"{top}\\sub\\..\\.env", f"{top}/sub/../.env", f"{top}\\.ENV", f"{top}\\.env.", f"{top}\\.env ", f"{top}\\.env::$DATA", f"{top}\\sub\\a.txt:hidden", f"\\\\?\\{top}\\sub\\a.txt", "\\\\server\\share\\a.txt",
                     "//server/share/a.txt", "\\\\.\\COM1", "NUL", "C:a.txt", "", "  ", "a\0b", None, 7, b"a.txt"):
            with self.subTest(path=path):
                self.assertTrue(dataread.is_private_path(path))
                self.refused(dataread.read_text(path))
        had = os.getcwd()
        self.addCleanup(os.chdir, had)
        os.chdir(self.top / "sub")
        self.refused(dataread.read_text("../.env"))
        self.assertEqual(dataread.read_text("a.txt").data["text"], "x")          # the same place, and nothing private
        os.chdir(had)

    def test_links_are_followed_first(self):
        self.put(".ssh/config.txt", "Host x")
        _winapi.CreateJunction(str(self.top / ".ssh"), str(self.top / "harmless"))
        self.addCleanup(os.rmdir, self.top / "harmless")
        self.every(self.top / "harmless/config.txt")
        self.refused(dataread.list_dir(self.top / "harmless"))
        there = dataread.list_dir(self.top).data
        self.assertNotIn("harmless", [x["name"] for x in there["entries"]])

    def test_a_link_to_one_file(self):
        self.put(".env", "TOP=1")
        try:
            os.symlink(self.top / ".env", self.top / "notes.txt")
        except OSError:
            self.skipTest("Windows lets only an administrator or developer mode make links to files")
        self.every(self.top / "notes.txt")

    def test_a_file_that_is_swapped_after_the_check(self):
        a, b = self.put("a.txt", "mine"), self.put("b.txt", "other")
        real = open
        with patch.object(dataread, "open", lambda p, *more: real(b if str(p).endswith("a.txt") else p, *more), create=True):
            self.refused(dataread.read_text(a), "changed")

    def test_a_folder_that_becomes_a_link_after_the_check(self):
        self.put("box/a.txt", "mine"), self.put(".ssh/a.txt", "other")
        real, calls, box = dataread._resolve, [], self.top / "box"
        self.addCleanup(lambda: os.path.isdir(box) and os.rmdir(box))

        def resolve(path):
            found = real(path)
            calls.append(1)
            if len(calls) == 2:          # after the check, and before it is opened
                shutil.rmtree(box)
                _winapi.CreateJunction(str(self.top / ".ssh"), str(box))
            return found
        with patch.object(dataread, "_resolve", resolve):
            self.refused(dataread.read_text(box / "a.txt"), "changed")
        self.assertEqual(len(calls), 2)

    def test_windows_own_stores_and_his_profile(self):
        home = os.path.expanduser("~")
        for path in (home + r"\AppData\Roaming\Microsoft\Credentials\x", r"C:\Users\name\AppData\Local\x.txt", r"C:\ProgramData\Microsoft\Vault\x", r"C:\Windows\System32\config\SAM", home + r"\NTUSER.DAT", "~/.ssh/x", "~/.codex/a.txt",
                     str(Path(ROOT).parent / "data/settings.txt")):
            with self.subTest(path=path):
                self.assertTrue(dataread.is_private_path(path))

    def test_no_less_than_what_agents_are_kept_from(self):
        import workers
        samples = [*workers.PRIVATE, *(p / "x.txt" for p in workers.PRIVATE), *(Path("C:/work") / n for n in (
            ".env", ".env.prod", "a.pem", "a.key", "a.pfx", "a.p12", "a.kdbx", "a.ppk", "a.jks", "a.keystore", "id_dsa", "id_ecdsa.pub", "credentials", ".credentials.json", "client_secret.json", "client_secrets.json", "token", "tokens.json", "auth-token.txt",
            "refresh_tokens.yaml", "cookies", "cookies.sqlite", "Login Data", "Login Data For Account", "Web Data", ".netrc", "_netrc", ".npmrc", ".pypirc", ".git-credentials", "wallet.dat", "password.txt", "passwords", "seed-phrase.txt", ".git/config"))]
        for path in samples:
            self.assertTrue(workers.private(path), path)          # else this sample proves nothing
            self.assertTrue(dataread.is_private_path(path), path)

    def test_what_he_blocks_himself(self):
        a, b, c = self.put("pay/2026/a.txt", "x"), self.put("notes/a.txt", "x"), self.put("notes/diary-1.txt", "x")
        for blocked, hit in ((self.top / "pay", {a}), ([str(self.top / "pay").upper()], {a}), ([str(self.top / "notes/../pay")], {a}), (["diary*"], {c}), ("notes", {b, c}), (["*/notes/*.txt"], {b, c}), ([str(self.top) + "/p*"], {a}), (["", "nothing"], set())):
            for p in (a, b, c):
                with self.subTest(blocked=str(blocked), path=p.name):
                    self.assertEqual(dataread.is_private_path(p, blocked), p in hit)
                    self.assertEqual(dataread.dispatch({"op": "read_text", "path": str(p)}, extra_blocked=blocked).ok, p not in hit)
        self.assertEqual([x["name"] for x in dataread.list_dir(self.top / "notes", extra_blocked=["diary*"]).data["entries"]], ["a.txt"])

    def test_his_private_list(self):
        p, listed = self.put("Chase.csv", "a,b\n1,2\n"), self.put("private.txt", "chase\n")
        with patch.object(privacy, "names", privacy.Names(listed)):
            self.refused(dataread.read_csv(p))
        self.assertTrue(dataread.read_csv(p).ok)

    def test_it_does_not_tell_whether_a_private_file_exists(self):
        self.put(".env", "TOP=1")
        there, missing = dataread.file_stat(self.top / ".env"), dataread.file_stat(self.top / ".env.none")
        self.assertEqual(there.error, missing.error)
        self.refused(missing)


class Dispatch(Files):
    def test_unknown_and_writing_is_refused_and_changes_nothing(self):
        p = self.put("a.txt", "mine")
        with watched() as changes:
            for request in ({"op": "write_text", "path": str(p), "data": "x"}, {"op": "delete", "path": str(p)}, {"op": "run", "path": "cmd"}, {"op": "READ_TEXT", "path": str(p)}, {"op": "_look", "path": str(p)}, {"op": ["read_text"], "path": str(p)},
                            {"op": "read_text", "path": str(p), "write": "x"}, {"op": "read_text", "path": str(p), "extra_blocked": []}, {"op": "read_text"}, {"op": "read_text", "path": 5}, {"path": str(p)}, {}, None, "read_text", [],
                            {"op": "read_text", "path": str(p), "max_lines": "9"}, {"op": "read_text", "path": str(p), "max_lines": True}, {"op": "read_text", "path": str(p), "start_line": 0}, {"op": "read_json", "path": str(p), "pointer": 1}):
                with self.subTest(request=request):
                    self.refused(dataread.dispatch(request))
        self.assertEqual((p.read_text(), changes), ("mine", []))

    def test_every_call_reads_and_nothing_else(self):
        self.put("a.txt", "one\ntwo"), self.put("a.json", '{"a": [1]}'), self.put("a.csv", "a,b\n1,2")
        xlsx(self.top / "a.xlsx", {"S": '<row r="1"><c r="A1"><v>7</v></c></row>'})
        docx(self.top / "a.docx", said("Hello"))
        state = lambda: {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.top.iterdir()}
        before = state()
        with watched() as changes:
            for op, name, more in (("read_text", "a.txt", {"start_line": 2}), ("read_json", "a.json", {"pointer": "/a/0"}), ("read_csv", "a.csv", {}), ("read_xlsx", "a.xlsx", {"sheet": None}), ("read_docx", "a.docx", {}), ("list_dir", ".", {}), ("file_stat", "a.txt", {})):
                result = dataread.dispatch({"op": op, "path": str(self.top / name), **more})
                self.assertTrue(result.ok, f"{op}: {result.error}")
                json.dumps(result.as_dict())          # it can go to a model as it is
        self.assertEqual((state(), changes), (before, []))
        with watched() as changes:          # and this would have been seen
            (self.top / "new.txt").write_text("x")
        self.assertTrue(changes)


class Reads(Files):
    def test_a_range_of_text(self):
        p = self.put("log.txt", "".join(f"line {n}\r\n" for n in range(1, 501)))
        self.assertEqual(self.good(dataread.read_text(p, 499), "text", p), {"text": "line 499\nline 500", "start_line": 499, "end_line": 500, "total_lines": 500})
        self.assertEqual(self.good(dataread.read_text(p, 10, 2), "text", p, True), {"text": "line 10\nline 11", "start_line": 10, "end_line": 11, "total_lines": None})
        self.assertEqual(self.good(dataread.read_text(p, 600), "text", p)["total_lines"], 500)
        self.assertEqual(len(self.good(dataread.read_text(p, max_lines=500, max_chars=50), "text", p, True)["text"]), 50)
        self.assertEqual(self.good(dataread.read_text(self.put("no.txt", "")), "text", self.top / "no.txt")["text"], "")

    def test_how_it_was_saved_does_not_matter(self):
        for code in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
            with self.subTest(code=code), patch.object(dataread, "ansi", lambda: "cp1252"):
                self.assertEqual(dataread.read_text(self.put("a.txt", "Grüße\nok".encode(code))).data["text"], "Grüße\nok")
        self.refused(dataread.read_text(self.put("a.bin", b"MZ\0\0")), "not a text file")

    def test_secrets_in_an_ordinary_file(self):
        text = f"hello\nOPENAI={KEY}\nmy password is swordfish\npassword:\nhunter2345\nend"
        p = self.put("notes.txt", text)
        self.assertIn(KEY, p.read_text())
        shown = self.good(dataread.read_text(p), "text", p)["text"].split("\n")
        self.assertEqual((shown[0], shown[5], len(shown)), ("hello", "end", 6))          # every line keeps its number
        for secret in (KEY, "swordfish", "hunter2345"):
            self.assertNotIn(secret, "\n".join(shown))
        for n in range(1, 7):          # and no way of cutting brings one out
            one = dataread.read_text(p, n, 1).data["text"]
            self.assertFalse(any(x in one for x in (KEY, "swordfish", "hunter2345")), one)
        for most in range(1, 60):
            self.assertNotIn(KEY[:12], dataread.read_text(p, max_chars=most).data["text"])

    def test_the_middle_of_a_key(self):
        p = self.put("deploy.txt", f"first\n{PEM}\nlast")
        for start in range(1, 9):
            text = dataread.read_text(p, start).data["text"]
            self.assertNotIn("MIIE", text)
            self.assertTrue(text.endswith("\nlast"))
        self.assertEqual(dataread.read_text(p, 9).data["text"], "last")

    def test_one_endless_line(self):
        p = self.put("min.txt", "word " * 13_104 + KEY * 30 + " tail\nnext")
        data = self.good(dataread.read_text(p, max_chars=100_000), "text", p, True)
        self.assertNotIn(KEY[:12], data["text"])
        self.assertEqual((data["text"].split("\n")[1], data["total_lines"]), ("next", 2))

    def test_json(self):
        value = {"a/b": {"m~n": [10, {"x": None}]}, "": "empty", "password": "swordfish", "db": {"credentials": {"user": "bob"}}, "max_tokens": 4096, "note": f"use {KEY}", "ok": True, "card": 4111111111111111}
        p = self.put("a.json", json.dumps(value))
        at = lambda pointer: self.good(dataread.read_json(p, pointer), "json", p)
        self.assertEqual([at("/a~1b/m~0n/0"), at("/a~1b/m~0n/1/x"), at("/"), at("/ok")], [10, None, "empty", True])
        whole = at("")
        self.assertEqual((whole["a/b"], whole["max_tokens"], whole["ok"]), (value["a/b"], 4096, True))
        self.assertEqual([whole["password"], whole["db"]["credentials"]["user"], at("/password"), at("/db/credentials/user"), at("/card")], [privacy.GONE] * 5)
        self.assertNotIn(KEY, json.dumps(whole))
        for pointer, why in (("a", "begins with /"), ("/a~1b/m~2n", "~0"), ("/none", "nothing stands"), ("/a~1b/m~0n/00", "nothing stands"), ("/a~1b/m~0n/-", "nothing stands"), ("/a~1b/m~0n/9", "nothing stands"), ("/ok/x", "nothing stands")):
            with self.subTest(pointer=pointer):
                self.refused(dataread.read_json(p, pointer), why)
        self.refused(dataread.read_json(self.put("b.json", "{oops")), "not valid JSON")
        self.refused(dataread.read_json(self.put("c.json", "[" * 100_000)), "nested")
        big = self.put("d.json", json.dumps(["x" * 90] * 5000))
        self.assertLess(len(json.dumps(self.good(dataread.read_json(big), "json", big, True))), 60_000)

    def test_csv(self):
        p = self.put("a.csv", 'name;password;"a;b"\nBob;swordfish;1\n\nAnn;letmein;"2\n3"\n' + "x;y;z\n" * 300)
        data = self.good(dataread.read_csv(p, 2), "csv", p, True)
        self.assertEqual(data, {"headers": ["name", "password", "a;b"], "row_count": 302, "rows": [["Bob", privacy.GONE, "1"], ["Ann", privacy.GONE, "2\n3"]], "delimiter": ";"})
        p = self.put("b.csv", "a,b\n1,2\n")
        self.assertEqual(self.good(dataread.read_csv(p), "csv", p)["rows"], [["1", "2"]])
        p = self.put("c.csv", "")
        self.assertEqual(self.good(dataread.read_csv(p), "csv", p)["row_count"], 0)

    def test_xlsx(self):
        p = self.top / "book.xlsx"
        rows = ('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c><c r="D1" t="s"><v>3</v></c></row>'
                '<row r="2"><c r="A2" t="inlineStr"><is><t>Bolts</t></is></c><c r="B2"><v>2.5</v></c><c r="C2"><f t="shared" ref="C2:C3" si="0">B2*2</f><v>5</v></c><c r="D2" t="str"><v>swordfish</v></c></row>'
                '<row r="3"><c r="A3" s="1"><v>46387</v></c><c r="B3"><v>4</v></c><c r="C3"><f t="shared" si="0"/><v>8</v></c><c r="D3" t="str"><f>"let"&amp;"mein"</f><v>letmein</v></c></row>'
                '<row r="5"><c r="C5"><f>SUM(C2:C3)</f></c></row>')
        xlsx(p, {"Sales": rows, "Other": '<row r="1"><c r="B1" t="str"><v>Password</v></c><c r="C1" t="str"><v>abc123</v></c></row>'}, ["Item", "Price", "Double", "Password"])
        data = self.good(dataread.read_xlsx(p), "xlsx", p)
        self.assertEqual((data["sheet"], data["sheets"], data["row_count"]), ("Sales", ["Sales", "Other"], 4))
        self.assertEqual(data["rows"], [{"row": 1, "values": ["Item", "Price", "Double", "Password"]}, {"row": 2, "values": ["Bolts", "2.5", "5", privacy.GONE]},
                                        {"row": 3, "values": ["2026-12-31", "4", "8", privacy.GONE]}, {"row": 5, "values": ["", "", ""]}])
        self.assertEqual(data["formulas"], {"C2": "=B2*2", "C3": "=B2*2 (shared from C2)", "D3": privacy.GONE, "C5": "=SUM(C2:C3)"})
        part = self.good(dataread.read_xlsx(p, "sales", "$B$3:D2"), "xlsx", p)
        self.assertEqual(part["rows"], [{"row": 2, "values": ["2.5", "5", privacy.GONE]}, {"row": 3, "values": ["4", "8", privacy.GONE]}])          # what the column is called stands outside of the range
        self.assertEqual(self.good(dataread.read_xlsx(p, max_rows=1), "xlsx", p, True)["row_count"], 4)
        self.assertEqual(self.good(dataread.read_xlsx(p, "Other", "C1"), "xlsx", p)["rows"], [{"row": 1, "values": [privacy.GONE]}])
        self.refused(dataread.read_xlsx(p, "None"), "Sales, Other")
        self.refused(dataread.read_xlsx(p, cell_range="A:B"), "A1:C10")
        self.refused(dataread.read_xlsx(self.put("bad.xlsx", "no zip")), "damaged")

    def test_docx(self):
        p = self.top / "letter.docx"
        cell = lambda *x: "<w:tr>" + "".join(f"<w:tc>{said(t)}</w:tc>" for t in x) + "</w:tr>"
        docx(p, said("Dear Ann,", "", f"the key is {KEY}") + "<w:p><w:r><w:t>one</w:t><w:tab/><w:t>two</w:t></w:r><w:del><w:r><w:delText>struck</w:delText></w:r></w:del></w:p><w:tbl>" + cell("User", "Password") + cell("Bob", "swordfish") + "</w:tbl>")
        data = self.good(dataread.read_docx(p), "docx", p)
        self.assertEqual(data["paragraph_count"], 5)
        self.assertEqual([data["paragraphs"][0], *data["paragraphs"][2:]], ["Dear Ann,", "one two", "User | Password", "Bob | " + privacy.GONE])
        self.assertNotIn(KEY, data["paragraphs"][1])
        self.assertEqual(self.good(dataread.read_docx(p, 1), "docx", p, True), {"paragraphs": ["Dear Ann,"], "paragraph_count": 5})
        self.refused(dataread.read_docx(self.put("bad.docx", b"PK\3\4")), "damaged")

    def test_a_folder(self):
        for name in ("b.txt", "A.txt", "c.md", ".env", "sub/x.txt"):
            self.put("box/" + name, name)
        box = self.top / "box"
        data = self.good(dataread.list_dir(box), "dir", box)
        self.assertEqual([(x["name"], x["is_dir"]) for x in data["entries"]], [("A.txt", False), ("b.txt", False), ("c.md", False), ("sub", True)])
        self.assertEqual((data["total"], data["private"]), (5, 1))
        self.assertEqual((data["entries"][1]["size"], data["entries"][1]["mtime"]), (5, (box / "b.txt").stat().st_mtime))
        self.assertEqual([x["name"] for x in self.good(dataread.list_dir(box, "*.txt"), "dir", box)["entries"]], ["A.txt", "b.txt"])
        self.assertEqual(len(self.good(dataread.list_dir(box, max_entries=2), "dir", box, True)["entries"]), 2)
        self.refused(dataread.list_dir(box / "b.txt"), "not a folder")
        self.refused(dataread.list_dir(box / "none"), "not found")
        self.refused(dataread.read_text(box), "not a file")

    def test_facts(self):
        p = self.put("a.txt", "abc")
        data = self.good(dataread.file_stat(p), "stat", p)
        self.assertEqual(data, {"exists": True, "is_dir": False, "size": 3, "mtime": p.stat().st_mtime, "sha256": hashlib.sha256(b"abc").hexdigest()})
        none = dataread.file_stat(self.top / "none.txt")
        self.assertTrue(none.ok)
        self.assertEqual((none.data["exists"], none.size_bytes), (False, None))
        self.assertIsNone(self.good(dataread.file_stat(self.top), "stat", self.top)["sha256"])
        big = self.top / "big.bin"
        with open(big, "wb") as f:
            f.truncate(dataread.HASH_MOST + 1)
        self.assertIsNone(self.good(dataread.file_stat(big), "stat", big)["sha256"])
        self.refused(dataread.read_text(self.top / "none.txt"), "not found")


class Receipts(unittest.TestCase):
    def test_an_error_in_the_middle(self):
        rows = [f"compiled module number {n} without a word" for n in range(500)]
        rows[250] = "src/app.ts(12,5): error TS2322: Type 'string' is not assignable"
        out = "\n".join(rows)
        self.assertGreater(len(out), 20_000)
        r = build_receipt("npm run build", out, exit_code=2, duration_ms=1500)
        self.assertEqual(r.error_lines, [rows[250]])
        self.assertTrue(r.truncated and r.failed)
        self.assertTrue(out.startswith(r.stdout_head) and out.endswith(r.stdout_tail) and r.stdout_head and r.stdout_tail)
        self.assertNotIn("TS2322", r.stdout_head + r.stdout_tail)
        for part in ("TS2322", "exit: 2, 1.5 s", "cut:", "left out"):
            self.assertIn(part, r.text())
        self.assertLess(len(r.text()), 4500)

    def test_a_short_one_is_whole(self):
        r = build_receipt("echo hi", "hi\r\n\x1b[32mthere\x1b[0m\r\n", "warn", 0, 5)
        self.assertEqual((r.stdout_head, r.stdout_tail, r.stderr_tail, r.truncated, r.error_lines, r.doubt_on_zero_exit), ("hi\nthere", "", "warn", False, [], False))
        self.assertNotIn("cut:", r.text())

    def test_errors_behind_exit_0_are_a_doubt(self):
        trace = 'start\nTraceback (most recent call last):\n  File "a.py", line 3, in <module>\n    go()\nshop.NotFound: no such order\ndone'
        for out, err in ((trace, ""), ("", trace), ("x\nFAILED tests/a_test.py::test_b\n", ""), ("1 failed, 9 passed", "")):
            r = build_receipt("run", out, err, exit_code=0)
            self.assertTrue(r.doubt_on_zero_exit, out)
            self.assertFalse(r.failed)
        self.assertEqual(build_receipt("run", trace, exit_code=0).error_lines, ["Traceback (most recent call last):", 'File "a.py", line 3, in <module>', "shop.NotFound: no such order"])
        self.assertFalse(build_receipt("run", trace, exit_code=1).doubt_on_zero_exit)
        self.assertFalse(build_receipt("run", trace).doubt_on_zero_exit)

    def test_what_only_sounds_like_one(self):
        for out in ("0 errors, 0 failed", "Found 0 errors.", "error: 0", "FAILED: 0", "no errors", "All 12 tests passed", "wrote error_handler.py", "FAIL: 0 PASS: 3"):
            self.assertFalse(build_receipt("run", out, exit_code=0).doubt_on_zero_exit, out)

    def test_unknown_stays_unknown(self):
        r = build_receipt("a && b", "Error: x")
        self.assertIsNone(r.exit_code)
        self.assertEqual((r.exit, r.as_dict()["exit"], r.failed, r.doubt_on_zero_exit), ("unknown", "unknown", False, False))
        self.assertIn("exit: unknown", r.text())
        self.assertEqual(build_receipt("a", "", exit_code=0).exit, "0")

    def test_of_many_errors_the_first_and_the_last(self):
        out = "\n".join(["Error: the cause", *(f"Error: follows from it, number {n}" for n in range(5000)), "5001 failed"])
        r = build_receipt("run", out, exit_code=1)
        self.assertEqual((r.error_lines[0], r.error_lines[-1], r.truncated), ("Error: the cause", "5001 failed", True))
        self.assertLessEqual(sum(map(len, r.error_lines)), 1000)
        r = build_receipt("run", "\n".join(["could not open it"] * 3 + ["disk missing"]), exit_code=1)          # words that count only because it failed
        self.assertEqual(r.error_lines, ["could not open it", "disk missing"])

    def test_one_line_without_an_end(self):
        r = build_receipt("run", "ab " * 7000 + "Error: broken pipe " + "cd " * 7000, exit_code=1)
        self.assertIn("Error: broken pipe", r.error_lines[0])
        self.assertLess(len(r.error_lines[0]), 320)

    def test_no_secret_in_it(self):
        for before in range(900, 1100, 7):          # wherever the cut falls
            for out in ("a" * 20 + "\n" + "b " * (before // 2) + KEY + " c" * 3000, "c " * 3000 + KEY + " b" * (before // 2), "x\n" * 900 + PEM + "\n" + "x\n" * (before // 2)):
                r = build_receipt(f"curl -H {KEY}", out, f"Error: bad key {KEY}", 1)
                self.assertNotIn(KEY[8:20], r.text())
                self.assertNotIn("MIIE", r.text())

    def test_a_card_that_the_cut_goes_through(self):
        for before in range(975, 1000):          # three quarters of its number are no card, and would be shown
            r = build_receipt("run", "b" * before + " 4111 1111 1111 1111 " + "c " * 3000, exit_code=0)
            self.assertNotIn("4111", r.text())

    def test_the_same_failure_again(self):
        clock = [0.0]
        memory = FailureMemory(clock=lambda: clock[0])
        cmd = "python build.py --all"
        self.assertFalse(memory.should_refuse_exact_repeat(cmd, "C:/x"))
        memory.record(build_receipt(cmd, "Error: x", exit_code=1), "C:/x", "tree1")
        self.assertTrue(memory.should_refuse_exact_repeat(cmd, "c:\\X\\", "tree1"))
        for other in ((cmd + " -v", "C:/x", "tree1"), (cmd.replace(" --", "  --"), "C:/x", "tree1"), (cmd, "C:/y", "tree1"), (cmd, "C:/x", "tree2")):
            self.assertFalse(memory.should_refuse_exact_repeat(*other), other)
        clock[0] = 601
        self.assertFalse(memory.should_refuse_exact_repeat(cmd, "C:/x", "tree1"))
        memory.record(build_receipt(cmd, "", exit_code=1))
        self.assertTrue(memory.should_refuse_exact_repeat(cmd))
        memory.changed()
        self.assertFalse(memory.should_refuse_exact_repeat(cmd))

    def test_only_a_known_failure_is_remembered(self):
        memory = FailureMemory(most=2)
        for code in (None, 0):
            memory.record(build_receipt("a", "Traceback (most recent call last):", exit_code=code))
            self.assertFalse(memory.should_refuse_exact_repeat("a"))
        memory.record(build_receipt("a", "", exit_code=1))
        memory.record(build_receipt("a", "", exit_code=None))
        self.assertTrue(memory.should_refuse_exact_repeat("a"))
        memory.record(build_receipt("a", "", exit_code=0))
        self.assertFalse(memory.should_refuse_exact_repeat("a"))
        for x in "bcd":
            memory.record(build_receipt(x, "", exit_code=1))
        self.assertEqual([memory.should_refuse_exact_repeat(x) for x in "bcd"], [False, True, True])

    def test_a_large_output_is_quick(self):
        out = "ordinary line of a build with some words in it\n" * 100_000
        start = time.perf_counter()
        build_receipt("run", out, exit_code=0)
        self.assertLess(time.perf_counter() - start, 15)          # about two seconds; cleaning all of it would be more, and a slip in a pattern minutes


class Waits(Files):
    def test_other_rows_wake_nobody(self):
        reads, rows = [], ["Building"]

        def log():
            reads.append(1)
            rows.append(f"row {len(reads)}, 12:00:{len(reads)}")
            if len(reads) == 8:
                rows.append("BUILD   finished")
            return "\n".join(rows)
        done = ConditionWaiter({"log": log, "clock": lambda: str(time.time())}, poll_ms=5).wait(ConditionSpec("text_shown", "Build finished"), 20_000)
        self.assertEqual((done.matched, done.timed_out, done.stopped, done.place, done.errors), (True, False, False, "log", {}))
        self.assertEqual(len(reads), 9)          # it held at the eighth, and then all places were read once more
        self.assertEqual(set(done.final_sweep), {"log", "clock"})
        self.assertIn("row 9", done.final_sweep["log"])

    def test_words_are_whole(self):
        for text, shown in (("abandoned", False), ("Done.", True), ("not\n  done", True)):
            self.assertEqual(ConditionWaiter({"a": lambda: text}).wait(ConditionSpec("text_shown", "done"), 0).matched, shown, text)

    def test_the_deadline_with_a_look_everywhere(self):
        reads = {"a": 0, "b": 0}

        def read(name):
            reads[name] += 1
            return f"{name} {reads[name]}"
        out = ConditionWaiter({"a": lambda: read("a"), "b": lambda: read("b")}, poll_ms=10).wait(ConditionSpec("text_shown", "never", places="a"), 150)
        self.assertEqual((out.matched, out.timed_out, out.stopped, out.place), (False, True, False, None))
        self.assertGreaterEqual(out.elapsed_ms, 150)
        self.assertEqual(reads["b"], 1)          # it was not asked for before the end
        self.assertEqual(out.final_sweep, {"a": f"a {reads['a']}", "b": "b 1"})

    def test_it_comes_true_at_the_last_look(self):
        out = ConditionWaiter({"a": lambda: "ready"}).wait(ConditionSpec("text_shown", "ready"), 0)
        self.assertEqual((out.matched, out.timed_out, out.place), (True, False, "a"))

    def test_gone_means_everywhere_and_seen(self):
        texts = {"a": ["Loading", "Loading", "ok"], "b": ["Loading", "ok"]}
        left = lambda name: lambda: texts[name].pop(0) if len(texts[name]) > 1 else texts[name][0]
        out = ConditionWaiter({"a": left("a"), "b": left("b")}, poll_ms=5).wait(ConditionSpec("text_gone", "loading"), 20_000)
        self.assertEqual((out.matched, out.place, out.final_sweep), (True, "a", {"a": "ok", "b": "ok"}))

        def closed():
            raise OSError("the window is closed")
        for unread in (closed, lambda: None):
            out = ConditionWaiter({"a": lambda: "ok", "b": unread}, poll_ms=5).wait(ConditionSpec("text_gone", "loading"), 60)
            self.assertTrue(out.timed_out)          # what cannot be read is not gone
        out = ConditionWaiter({"a": lambda: "ok", "b": closed}, poll_ms=5).wait(ConditionSpec("text_shown", "ok"), 60)
        self.assertEqual((out.matched, out.final_sweep, out.errors), (True, {"a": "ok"}, {"b": "OSError: the window is closed"}))

    def test_a_file_that_is_still_written(self):
        p = self.top / "a.zip"
        ended = []

        def write():
            for n in range(6):
                with open(p, "ab") as f:
                    f.write(b"x" * n)          # empty at first
                time.sleep(.05)
            ended.append(time.monotonic())
        writer = threading.Thread(target=write)
        waiter = ConditionWaiter({"download": lambda: p}, poll_ms=10)
        writer.start()
        out = waiter.wait(ConditionSpec("file_stable", stable_ms=400), 20_000)
        now = time.monotonic()
        writer.join()
        self.assertEqual((out.matched, out.place, p.stat().st_size), (True, "download", 15))
        self.assertGreater(now - ended[0], .3)
        self.assertTrue(ConditionWaiter({"none": lambda: self.top / "none"}, poll_ms=5).wait(ConditionSpec("file_stable", stable_ms=0), 50).timed_out)

    def test_a_question_of_the_host(self):
        numbers = iter(range(100))
        out = ConditionWaiter({"n": lambda: next(numbers)}, poll_ms=1).wait(ConditionSpec("predicate", predicate=lambda n: n >= 5), 20_000)
        self.assertEqual((out.matched, out.final_sweep), (True, {"n": 6}))

    def stops(self, places, stop, begin):
        out = []
        t = threading.Thread(target=lambda: out.append(ConditionWaiter(places, poll_ms=30_000).wait(ConditionSpec("text_shown", "never"), 60_000, stop)))
        t.start()
        self.assertTrue(begin.wait(10))
        time.sleep(.05)
        now = time.monotonic()
        stop.set()
        t.join(20)
        self.assertLess(time.monotonic() - now, 2)          # it would have been 30 seconds to the next look
        self.assertEqual((out[0].stopped, out[0].matched, out[0].timed_out, out[0].final_sweep), (True, False, False, {}))

    def test_stop_between_two_looks(self):
        begun = threading.Event()
        self.stops({"a": lambda: begun.set() or "x"}, threading.Event(), begun)

    def test_stop_while_a_program_does_not_answer(self):
        begun, never = threading.Event(), threading.Event()
        self.addCleanup(never.set)
        self.stops({"a": lambda: begun.set() or never.wait(60)}, threading.Event(), begun)

    def test_stop_comes_before_everything(self):
        reads, stop = [], threading.Event()
        waiter = ConditionWaiter({"a": lambda: reads.append(1) or stop.set() or "ready"})
        self.assertTrue(waiter.wait(ConditionSpec("text_shown", "ready"), 1000, stop).stopped)          # said while it was read: that it holds counts no more
        self.assertTrue(waiter.wait(ConditionSpec("text_shown", "ready"), 1000, stop).stopped)
        self.assertEqual(len(reads), 1)

    def test_his_stop_of_the_request(self):
        stop = threading.Event()
        threading.Timer(.1, stop.set).start()
        with letgo.under(letgo.Watch(stop.is_set)):
            out = ConditionWaiter({"a": lambda: "x"}, poll_ms=30_000).wait(ConditionSpec("text_shown", "never"), 60_000)
        self.assertTrue(out.stopped)
        self.assertLess(out.elapsed_ms, 5000)

    def test_one_that_hangs_holds_up_nobody(self):
        never, asked = threading.Event(), []
        self.addCleanup(never.set)
        seen = iter(["x"] * 5 + ["ready"] * 9)
        out = ConditionWaiter({"stuck": lambda: asked.append(1) or never.wait(60), "b": lambda: next(seen)}, poll_ms=5, read_ms=100).wait(ConditionSpec("text_shown", "ready"), 30_000)
        self.assertEqual((out.matched, out.place, list(out.final_sweep), list(out.errors)), (True, "b", ["b"], ["stuck"]))
        self.assertEqual(len(asked), 1)          # it is not asked again while it still owes an answer
        self.assertLess(out.elapsed_ms, 10_000)

    def test_what_makes_no_sense_is_said_at_once(self):
        for make in (lambda: ConditionSpec("text_show", "x"), lambda: ConditionSpec("text_shown", " "), lambda: ConditionSpec("predicate"), lambda: ConditionWaiter({}),
                     lambda: ConditionWaiter({"a": str}).wait(ConditionSpec("text_shown", "x", places=("b",)), 10), lambda: ConditionWaiter({"a": str}).wait(ConditionSpec("text_shown", "x"), float("inf"))):
            self.assertRaises(ValueError, make)


if __name__ == "__main__":
    unittest.main()
