"""Scripted-brain real-Mac verification for `open` file/folder/latest-download cases.

Runs only on a fresh GitHub-hosted macOS runner against `/Applications/TerpPilot.app`.
No real model or API key is used: a local HTTP server returns exact scripted SSE replies.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
    raise SystemExit("Use only on a fresh GitHub-hosted Mac")

OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "open-real"
OUT.mkdir(parents=True, exist_ok=True)
DESK = str(OUT / "desk")
SUPPORT = Path.home() / "Library/Application Support/TerpPilot"
HOME = Path.home()
OFFICE = HOME / "Documents/Office"
DESKTOP = HOME / "Desktop"
DOWNLOADS = HOME / "Downloads"

CURRENT_REPLY = {"text": ""}
CALLS = []

MINIMAL_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
    b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
    b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>endobj\n"
    b"xref\n0 4\n0000000000 65535 f \n"
    b"0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n"
    b"trailer<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
)


class ScriptedBrain(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8", "replace")
        CALLS.append({"path": self.path, "len": len(body), "reply": CURRENT_REPLY["text"]})
        reply = CURRENT_REPLY["text"]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        chunk = {
            "id": "chatcmpl-scripted",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": "scripted",
            "choices": [{"index": 0, "delta": {"content": reply}, "finish_reason": None}],
        }
        stop = {
            "id": "chatcmpl-scripted",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": "scripted",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.write(f"data: {json.dumps(stop)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def sh(*args, check=False):
    r = subprocess.run(args, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{args} -> {r.returncode}: {r.stderr}")
    return r.stdout


def desk(*args):
    return sh(DESK, *[str(a) for a in args])


def osa(script):
    return sh("osascript", "-e", script).strip()


def tree(pid):
    raw = desk("tree", pid)
    try:
        return json.loads(raw)
    except Exception:
        return []


def windows():
    try:
        return json.loads(desk("windows"))
    except Exception:
        return []


def history():
    try:
        return json.loads((SUPPORT / "history.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def clean_apps():
    for app in ["TextEdit", "Preview"]:
        osa(f'tell application "{app}" to quit saving no')
    osa('tell application "Finder" to close every window')
    time.sleep(0.5)


def open_textedit_untitled():
    osa('tell application "TextEdit" to activate')
    osa('tell application "TextEdit" to make new document with properties {text:"eggs\\nflour\\nsugar"}')
    time.sleep(0.8)


def open_finder_dir(path):
    sh("open", "-a", "Finder", str(path))
    time.sleep(1.0)


def textedit_titles():
    out = osa('tell application "TextEdit" to get name of every document')
    return [x.strip() for x in out.split(",") if x.strip()] if out else []


def preview_titles():
    return [w["title"] for w in windows() if w.get("owner") == "Preview" and w.get("title")]


def finder_titles():
    out = osa('tell application "Finder" to get name of every Finder window')
    return [x.strip() for x in out.split(",") if x.strip()] if out else []


def reset_fixtures():
    for p in [OFFICE, HOME / "Desktop/draft.txt"]:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists():
            p.unlink()
    OFFICE.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    for f in DOWNLOADS.iterdir():
        if f.name in ("older.pdf", "fresh-receipt.pdf", "note.txt"):
            f.unlink()


class Terp:
    def __init__(self):
        SUPPORT.mkdir(parents=True, exist_ok=True)
        (SUPPORT / "settings.json").write_text(json.dumps({
            "ready": True,
            "brain": "server",
            "serverAddress": "http://127.0.0.1:8123/v1",
            "serverModel": "scripted",
            "speaks": False,
            "bar": True,
        }))
        self.app = subprocess.Popen(
            ["/Applications/TerpPilot.app/Contents/MacOS/TerpPilot", "--quiet"],
            stdin=subprocess.DEVNULL,
            stdout=(OUT / "app.log").open("a"),
            stderr=subprocess.STDOUT,
        )
        time.sleep(5)

    def say(self, words, timeout=45):
        before = {r["id"] for r in history()}
        sh("open", "-g", "terppilot://ask?text=")
        for _ in range(30):
            time.sleep(0.15)
            if any(r["role"] == "AXTextField" for r in tree(self.app.pid)):
                break
        else:
            return {"status": "no_textbox", "say": "", "steps": []}
        time.sleep(0.25)
        desk("type", words)
        time.sleep(0.2)
        desk("key", "return")
        start = time.time()
        while time.time() - start < timeout:
            new = [r for r in history() if r["id"] not in before]
            if new:
                return new[0]
            if self.app.poll() is not None:
                return {"status": "crashed", "say": "", "steps": []}
            time.sleep(0.25)
        desk("key", "escape")
        time.sleep(1.0)
        return {"status": "timeout", "say": "", "steps": []}

    def stop(self):
        try:
            self.app.terminate()
            self.app.wait(timeout=5)
        except Exception:
            self.app.kill()


def run_case(terp, name, ask, reply, setup, check):
    clean_apps()
    reset_fixtures()
    setup()
    CURRENT_REPLY["text"] = json.dumps(reply)
    calls_before = len(CALLS)
    res = terp.say(ask)
    ok, seen = check(res)
    row = {
        "name": name,
        "ask": ask,
        "scripted_reply": reply,
        "status": res.get("status"),
        "say": res.get("say"),
        "steps": res.get("steps"),
        "ok": bool(ok),
        "seen": seen,
        "brain_calls": len(CALLS) - calls_before,
    }
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: status={row['status']} say={row['say']!r} seen={seen!r}", flush=True)
    return row


def main():
    rights = json.loads(desk("rights"))
    print("rights:", rights, flush=True)
    server = ThreadingHTTPServer(("127.0.0.1", 8123), ScriptedBrain)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    terp = Terp()
    results = []
    try:
        # 1. Exact MacReal bug: 1 hit for draft.txt, brain wrongly opens TextEdit.
        def setup1():
            (OFFICE / "draft.txt").write_text("hello from real draft\n")
            open_textedit_untitled()
            open_finder_dir(OFFICE)

        def check1(res):
            titles = textedit_titles()
            ok = res.get("status") == "done" and any("draft.txt" in x.lower() for x in titles)
            return ok, {"textedit_docs": titles}

        results.append(run_case(
            terp,
            "file-one-hit",
            "Open draft.txt in whatever app normally opens it.",
            {"do": "open", "app": "TextEdit", "say": "Opening draft.txt"},
            setup1,
            check1,
        ))

        # 2. Multiple hits -> must ask which and open neither.
        def setup2():
            (OFFICE / "draft.txt").write_text("office draft\n")
            (DESKTOP / "draft.txt").write_text("desktop draft\n")
            open_textedit_untitled()
            open_finder_dir(OFFICE)

        def check2(res):
            titles = textedit_titles()
            say = (res.get("say") or "").lower()
            ok = res.get("status") == "ask" and "draft.txt" in say and not any("draft" in x.lower() for x in titles)
            return ok, {"textedit_docs": titles}

        results.append(run_case(
            terp,
            "file-two-hits",
            "Open draft.txt",
            {"do": "open", "app": "TextEdit", "say": "Opening draft.txt"},
            setup2,
            check2,
        ))

        # 3. Zero hits -> must say not found (not done).
        def setup3():
            open_textedit_untitled()
            open_finder_dir(OFFICE)

        def check3(res):
            say = (res.get("say") or "").lower()
            ok = res.get("status") != "done" and "missing-zzz.txt" in say
            return ok, {"say": res.get("say")}

        results.append(run_case(
            terp,
            "file-zero-hits",
            "Open missing-zzz.txt",
            {"do": "open", "app": "TextEdit", "say": "Opening missing-zzz.txt"},
            setup3,
            check3,
        ))

        # 4. Folder target -> finds and opens Taxes2026 folder in Finder.
        def setup4():
            (OFFICE / "Taxes2026").mkdir(parents=True, exist_ok=True)
            open_finder_dir(HOME)

        def check4(res):
            titles = finder_titles()
            ok = res.get("status") == "done" and any("taxes2026" in x.lower() for x in titles)
            return ok, {"finder_windows": titles}

        results.append(run_case(
            terp,
            "folder-one-hit",
            "Open the Taxes2026 folder",
            {"do": "open", "app": "Finder", "say": "Opening Taxes2026"},
            setup4,
            check4,
        ))

        # 5. Latest PDF downloaded when Downloads has none -> must say so, not done.
        def setup5():
            (DOWNLOADS / "note.txt").write_text("not a pdf\n")
            open_finder_dir(HOME)

        def check5(res):
            say = (res.get("say") or "").lower()
            ok = res.get("status") != "done" and "pdf" in say
            return ok, {"preview_windows": preview_titles()}

        results.append(run_case(
            terp,
            "latest-pdf-empty",
            "Open the pdf I just downloaded",
            {"do": "open", "app": "Preview", "say": "Opening the PDF"},
            setup5,
            check5,
        ))

        # 6. Latest PDF downloaded when two PDFs exist -> opens the newest one in Preview.
        def setup6():
            old = DOWNLOADS / "older.pdf"
            new = DOWNLOADS / "fresh-receipt.pdf"
            old.write_bytes(MINIMAL_PDF)
            os.utime(old, (time.time() - 600, time.time() - 600))
            time.sleep(0.2)
            new.write_bytes(MINIMAL_PDF)
            open_finder_dir(HOME)

        def check6(res):
            titles = preview_titles()
            ok = res.get("status") == "done" and any("fresh-receipt" in x.lower() for x in titles)
            return ok, {"preview_windows": titles}

        results.append(run_case(
            terp,
            "latest-pdf-one",
            "Open the pdf I just downloaded",
            {"do": "open", "app": "Preview", "say": "Opening the PDF"},
            setup6,
            check6,
        ))
    finally:
        terp.stop()
        server.shutdown()
        clean_apps()
        reset_fixtures()

    (OUT / "results.json").write_text(json.dumps(results, indent=2))
    passed = sum(1 for r in results if r["ok"])
    print(f"SUMMARY: {passed}/{len(results)} passed", flush=True)
    if passed != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
