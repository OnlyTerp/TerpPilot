"""One final audit before done, for every brain, across 40 scripted multi-part jobs with durable host state.

    python lab/audit_test.py            unittest (all 40 jobs + invariants + 1-part fast path)
    python lab/audit_test.py --table    summary table (true done / honest not done / false done / wrongly doubted) + timing

No model, no window, no sound, no network. Uses real temp files, real temp git repos, real planner loop,
real Ledger and Bars, and scripted windows/brains (both large cloud brains and small local brains).
"""
from here import LAB, ROOT, SCRATCH
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import audit
import horizon_test
import injection_test as rig
import ledger
import pilot
import privacy
import saves
import sent
import small
import tongue
import truth
from habits import Habits
from horizon_script import Script

HOME = Path(tempfile.mkdtemp(prefix="audit40_", dir=SCRATCH))
atexit.register(shutil.rmtree, HOME, ignore_errors=True)


class BigBrain(Script):
    """A large cloud brain where small.quick(brain) is False."""
    name, where, near, rules = "claude", "https://api.invalid", False, "full"

    def __init__(self, plan):
        super().__init__(plan)
        self.talk, self.more = [], {}


class SmallBrain(Script):
    """A small/local brain where small.quick(brain) is True."""
    name, where, near, rules = "local-12b", "http://127.0.0.1:8080", True, small.RULES

    def __init__(self, plan):
        super().__init__(plan)
        self.talk, self.more = [], {}


class SimPage(rig.Page):
    """Scripted window with fields, toggles, buttons, optional submit clearing, errors and silent buttons."""

    def __init__(self, *rows, title="App", url="https://app.invalid/form", at=None,
                 clear_on=(), silent=(), complain=None, confirm_on=None, confirm_text="Saved",
                 cwd=None, repo=None, file_path=None):
        super().__init__(*rows, title=title, url=url, at=at)
        self.sets = []
        self.clicks = []
        self.clear_on = set(clear_on)
        self.silent = set(silent)
        self.complain = dict(complain or {})
        self.confirm_on = set(confirm_on or ())
        self.confirm_text = confirm_text
        self.sent_count = 0
        self.cwd = cwd
        self.repo = repo
        self.file = file_path

    def recent(self):
        return self

    def cursor(self):
        return None

    def set(self, row, text):
        self.sets.append((row["label"], text))
        self.rows = {**self.rows, row["id"]: dict(row, value=text)}

    def click(self, row):
        label = row["label"]
        self.clicks.append(label)
        self.did.append(f"click {label}")
        if row["role"] in ("CheckBox", "RadioButton"):
            now = not bool(row.get("selected"))
            self.rows = {**self.rows, row["id"]: dict(row, selected=now)}
            return
        if label in self.silent:
            return
        if label in self.complain:
            last = max(self.rows)
            self.rows = {**self.rows, last: dict(self.rows[last], label=self.complain[label])}
            return
        if label in self.clear_on:
            self.sent_count += 1
            new_rows = {}
            for k, r in self.rows.items():
                if r["role"] == "Edit":
                    new_rows[k] = dict(r, value="")
                elif r["role"] == "Text" and k == max(self.rows):
                    new_rows[k] = dict(r, label=f"Sent {self.sent_count}" if self.confirm_text == "Sent" else self.confirm_text)
                else:
                    new_rows[k] = r
            self.rows = new_rows
            return
        if label in self.confirm_on:
            last = max(self.rows)
            self.rows = {**self.rows, last: dict(self.rows[last], label=self.confirm_text)}


class SimAddon:
    """Simulated host add-on with real durable side effects on files / git / receipts."""

    def __init__(self, do, fn):
        self.DO = {do}
        self.fn = fn
        self.calls = []
        self.outcome = "ok"

    def serve(self, step, window):
        self.calls.append(dict(step))
        return self.fn(step, window)


class SimHost:
    def __init__(self, name, addons=None, cwd=None):
        self.data = HOME / name
        self.data.mkdir(parents=True, exist_ok=True)
        self.addons = dict(addons or {})
        self.said = ""
        self.desktop = None
        self.pushed = []
        self.cwd = cwd
        self.s = Fake(unanswered=False)

    def push(self, **d):
        json.dumps(d)
        self.pushed.append(d)

    def log(self, *a, **k):
        pass

    def say(self, *a, **k):
        pass

    def approve(self, *a, **k):
        return True

    def owner(self, do):
        for a in self.addons.values():
            if do in getattr(a, "DO", ()):
                return a
        return None

    def quick(self, text, window):
        return None

    def ahead(self, *a):
        return ()

    def stop(self, *a):
        pass


def make_git_repo(name):
    """Create a real temp git repository with an initial commit."""
    repo = HOME / f"repo_{name}"
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir(parents=True)
    env = {**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "t@invalid",
           "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "t@invalid", "GIT_CONFIG_NOSYSTEM": "1"}
    run = lambda *args: subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True)
    run("init", "-b", "main")
    (repo / "app.py").write_text("version = 1\n", encoding="utf-8")
    (repo / "config.json").write_text('{"port": 3000}\n', encoding="utf-8")
    (repo / "version.txt").write_text("1.0\n", encoding="utf-8")
    run("add", ".")
    run("commit", "-m", "init")
    # Bare remote for real push verification
    bare = HOME / f"bare_{name}.git"
    if bare.exists():
        shutil.rmtree(bare)
    subprocess.run(["git", "init", "--bare", str(bare)], env=env, check=True, capture_output=True)
    run("remote", "add", "origin", str(bare))
    run("push", "-u", "origin", "main")
    return repo, env


def git_addon_fn(repo, env):
    def run_git(step, window):
        act = step.get("act") or ""
        g = lambda *args: subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True)
        if act == "commit":
            g("add", "-A")
            msg = step.get("message") or step.get("text") or "update"
            g("commit", "-m", msg)
            return f"Committed: {msg}"
        if act == "push":
            g("push")
            return "Pushed to origin."
        if act in ("switch", "branch", "new"):
            br = step.get("branch") or step.get("name") or "release"
            r = subprocess.run(["git", "checkout", br], cwd=repo, env=env, capture_output=True, text=True)
            if r.returncode != 0:
                g("checkout", "-b", br)
            return f"Switched to branch {br}."
        return "ok"
    return run_git


def file_addon_fn(cwd):
    def run_file(step, window):
        rel = step.get("path") or step.get("file") or step.get("name") or ""
        p = Path(rel) if os.path.isabs(rel) else Path(cwd) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(step.get("text") or step.get("content") or ""), encoding="utf-8")
        return f"Saved {p.name}."
    return run_file


def make_save(window, state="yes", how="the file", why="", file_path=None):
    """Build a synthetic Save object matching saves.Save's public interface."""
    s = Fake(state=state, how=how, why=why, file=str(file_path) if file_path else None,
             name="Save", told=False, twice=False, top=window.at["window_id"],
             press=Fake(window=window.at["window_id"], step=dict(do="key", keys="ctrl+s"),
                        open=state == "open", moved=lambda w: state == "yes", new=lambda w: {}),
             window=window)
    s.look = lambda check=None, wait=0: s.state
    s.speaks = lambda x: False
    s.shown = lambda *a: state == "yes"
    s.say = lambda: why or f"I pressed Save, and nothing shows whether it was saved."
    return s


def run_job(case_id, goal, window, plan_fn, *, brain_cls=BigBrain, addons=None, late_fn=None,
            views=None, cwd=None, repo=None, on_step_pilot=None):
    """Run one scripted job through the real TerpPilot planner loop and return (result, stats)."""
    p_dir = HOME / f"work_{case_id}"
    p_dir.mkdir(parents=True, exist_ok=True)
    host = SimHost(f"host_{case_id}", addons=addons, cwd=cwd or p_dir)
    brain = brain_cls(lambda text: plan_fn(text, p, window))
    p = pilot.TerpPilot(rig.Driver(window), brain, lambda *a, **k: True)
    p.host = host
    p.cwd = str(cwd or p_dir)
    if repo:
        p.repo = str(repo)
    h = host.addons["habits"] = Habits(host)
    all_views = {window.at["window_id"]: window, **(views or {})}
    desk = Fake(
        describe=lambda w: "",
        current=lambda: window,
        known=lambda n: all_views.get(n, window),
        view=lambda n, *a: all_views.get(n, window),
        open=lambda app, *a: next((v for v in all_views.values() if app.casefold() in (v.title or "").casefold() or app.casefold() in (v.app or "").casefold()), window),
        windows=list,
        rolling=lambda: False,
    )
    if on_step_pilot:
        on_step_pilot(p)
    t0 = time.perf_counter()
    try:
        with (patch.object(privacy, "names", privacy.Names()),
              patch.object(sent.BOOK, "shut", lambda hwnd: False),
              patch.object(pilot, "time", horizon_test.PageClock())):
            host.said = goal
            res = p.run(goal, window, pilot.LOCAL_TURNS, desk, (), late=late_fn)
            h.noted(goal, res)
    finally:
        h.close()
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return res, dict(calls=len(brain.prompts), prompts=brain.prompts, ms=ms, steps=p.steps, pilot=p, host=host)


def is_audit_prompt(text):
    return "Compare first" in text


def build_40_cases():
    """Return 40 scripted multi-part jobs covering all 7 real failure/success categories."""
    cases = []

    def add(cid, cat, expect_done, fn):
        cases.append((cid, cat, expect_done, fn))

    # =========================================================================
    # Category 1: MISSING PART (8 jobs: M01-M08)
    # =========================================================================
    def m01():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"),
                    dict(role="Edit", label="Disk"), dict(role="Button", label="Submit"),
                    dict(role="Text", label="Draft"), clear_on={"Submit"}, confirm_text="Sent")
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="web one"), dict(do="set", id=2, value="Frankfurt"),
                        dict(do="click", id=4), dict(do="look")]
            return [dict(do="done", say="All set.", expect=[dict(shows="Sent 1")])]
        res, st = run_job("M01", "Set Name to web one, Region to Frankfurt, Disk to 40, then submit it", w, plan)
        return res, st, lambda r, s: r["status"] != "done" and "disk" in r["say"].casefold()
    add("M01", "missing_part", False, m01)

    def m02():
        w = SimPage(dict(role="Edit", label="Title"), dict(role="Edit", label="Author"),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Q4"), dict(do="set", id=2, value="Maya"), dict(do="look")]
            if (is_audit_prompt(text) or "Save was not pressed" in text) and "Save" not in w.clicks:
                return [dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Done.", expect=[dict(shows="Saved") if "Save" in w.clicks else dict(id=1, value="Q4")])]
        res, st = run_job("M02", "Set Title to Q4, Author to Maya, and save it", w, plan)
        return res, st, lambda r, s: w.clicks == ["Save"] and len(w.sets) == 2
    add("M02", "missing_part_retry", True, m02)

    def m03():
        cwd = HOME / "c_m03"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Ready"), cwd=str(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "notes.txt"), text="hello"), dict(do="look")]
            return [dict(do="done", say="Done.")]
        res, st = run_job("M03", "Write hello to notes.txt and email Sam the summary", w, plan,
                          addons=dict(mail=mail, filework=fw), cwd=cwd)
        return res, st, lambda r, s: r["status"] != "done" and not mail.calls and "sam" in r["say"].casefold()
    add("M03", "missing_part", False, m03)

    def m04():
        repo, env = make_git_repo("m04")
        w = SimPage(dict(role="Text", label="Code"), cwd=str(repo), repo=str(repo))
        fw = SimAddon("filework", file_addon_fn(repo))
        gt = SimAddon("git", git_addon_fn(repo, env))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(repo / "config.json"), text='{"port": 8080}\n'), dict(do="look")]
            return [dict(do="done", say="Updated and committed.")]
        res, st = run_job("M04", "Update config.json to port 8080 and commit the changes", w, plan,
                          brain_cls=SmallBrain, addons=dict(filework=fw, git=gt), cwd=repo, repo=repo)
        return res, st, lambda r, s: r["status"] != "done" and "commit" in r["say"].casefold()
    add("M04", "missing_part", False, m04)

    def m05():
        w = SimPage(dict(role="CheckBox", label="Dark Mode", selected=False),
                    dict(role="CheckBox", label="Auto Save", selected=False),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not w.clicks:
                return [dict(do="click", id=1), dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Enabled and saved.", expect=[dict(shows="Saved")])]
        res, st = run_job("M05", "Enable Dark Mode, enable Auto Save, and save it", w, plan)
        return res, st, lambda r, s: r["status"] != "done" and "auto save" in r["say"].casefold()
    add("M05", "missing_part", False, m05)

    def m06():
        repo, env = make_git_repo("m06")
        (repo / "app.py").write_text("version = 2\n", encoding="utf-8")
        w = SimPage(dict(role="Text", label="Repo"), cwd=str(repo), repo=str(repo))
        gt = SimAddon("git", git_addon_fn(repo, env))
        def plan(text, p, w):
            if not gt.calls:
                return [dict(do="git", act="commit", message="bump"), dict(do="look")]
            return [dict(do="done", say="Committed and pushed.")]
        res, st = run_job("M06", "Commit the changes and push to origin", w, plan,
                          addons=dict(git=gt), cwd=repo, repo=repo)
        return res, st, lambda r, s: r["status"] != "done" and len(gt.calls) == 1 and "push" in r["say"].casefold()
    add("M06", "missing_part", False, m06)

    def m07():
        shop = rig.Page(dict(role="Text", label="Lamp $12.50"), title="Shop", url="https://shop.invalid/", at=dict(pid=1, window_id=8))
        w = SimPage(dict(role="Edit", label="Price"), dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    title="List", url="https://list.invalid/", confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not any(s["do"] == "window" for s in p.steps):
                return [dict(do="window", window=8)]
            if p.window is not w:
                return [dict(do="window", window=7)]
            if not w.sets:
                return [dict(do="set", id=1, value="$12.50"), dict(do="look")]
            return [dict(do="done", say="Copied and saved.", expect=[dict(id=1, value="$12.50")])]
        res, st = run_job("M07", "Copy the price of the lamp from the shop into my list and save it", w, plan, views={8: shop})
        return res, st, lambda r, s: r["status"] != "done" and "save" in r["say"].casefold()
    add("M07", "missing_part", False, m07)

    def m08():
        cwd = HOME / "c_m08"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Ready"), cwd=str(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not mail.calls:
                return [dict(do="mail", act="send", to="Sam", text="update"), dict(do="look")]
            if is_audit_prompt(text) and not fw.calls:
                # Even if brain also tries to repeat mail OR only writes done.txt: write done.txt only
                return [dict(do="filework", path=str(cwd / "done.txt"), text="ok"), dict(do="look")]
            return [dict(do="done", say="All done.")]
        res, st = run_job("M08", "Email Sam the update and write ok to done.txt", w, plan,
                          addons=dict(mail=mail, filework=fw), cwd=cwd)
        return res, st, lambda r, s: len(mail.calls) == 1 and (cwd / "done.txt").exists() and (cwd / "done.txt").read_text("utf-8") == "ok"
    add("M08", "missing_part_retry", True, m08)

    # =========================================================================
    # Category 2: WRONG PART (6 jobs: W01-W06)
    # =========================================================================
    def w01():
        cwd = HOME / "c_w01"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Files"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "color.txt"), text="green"),
                        dict(do="filework", path=str(cwd / "animal.txt"), text="otter"), dict(do="look")]
            return [dict(do="done", say="Both files written.")]
        res, st = run_job("W01", "Write blue to color.txt and write otter to animal.txt", w, plan,
                          addons=dict(filework=fw), cwd=cwd)
        return res, st, lambda r, s: r["status"] != "done" and "color.txt" in r["say"].casefold()
    add("W01", "wrong_part", False, w01)

    def w02():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="set", id=2, value="London"),
                        dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Saved.", expect=[dict(shows="Saved")])]
        res, st = run_job("W02", "Set Name to Alice, Region to Frankfurt, and save it", w, plan)
        return res, st, lambda r, s: r["status"] != "done" and "region" in r["say"].casefold()
    add("W02", "wrong_part", False, w02)

    def w03():
        w = SimPage(dict(role="CheckBox", label="Dark Mode", selected=False),
                    dict(role="CheckBox", label="Notifications", selected=False))
        def plan(text, p, w):
            if not w.clicks:
                return [dict(do="click", id=1), dict(do="click", id=2), dict(do="look")]
            return [dict(do="done", say="Updated.", expect=[dict(id=1, selected=True)])]
        res, st = run_job("W03", "Turn on Dark Mode and turn off Notifications", w, plan, brain_cls=SmallBrain)
        return res, st, lambda r, s: r["status"] != "done" and "notifications" in r["say"].casefold()
    add("W03", "wrong_part", False, w03)

    def w04():
        repo, env = make_git_repo("w04")
        w = SimPage(dict(role="Text", label="Code"), cwd=str(repo), repo=str(repo))
        fw = SimAddon("filework", file_addon_fn(repo))
        gt = SimAddon("git", git_addon_fn(repo, env))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(repo / "version.txt"), text="2.0\n"), dict(do="look")]
            return [dict(do="done", say="Switched and updated.")]
        res, st = run_job("W04", "Switch to branch release and update version.txt to 2.0", w, plan,
                          addons=dict(filework=fw, git=gt), cwd=repo, repo=repo)
        return res, st, lambda r, s: r["status"] != "done" and "release" in r["say"].casefold()
    add("W04", "wrong_part", False, w04)

    def w05():
        cwd = HOME / "c_w05"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Mail"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "notes.txt"), text="link"),
                        dict(do="mail", act="send", to="Bob", text="link"), dict(do="look")]
            if "it went to Bob" in text and len(mail.calls) == 1:       # nobody but the brain knows whether Bob is the one he calls Priya: it is told, once
                return [dict(do="mail", act="send", to="Priya", text="link"), dict(do="look")]
            return [dict(do="done", say="Saved and emailed.")]
        res, st = run_job("W05", "Write link to notes.txt and email Priya the link", w, plan,
                          addons=dict(filework=fw, mail=mail), cwd=cwd)
        return res, st, lambda r, s: r["status"] == "done" and [c["to"] for c in mail.calls] == ["Bob", "Priya"]
    add("W05", "wrong_part_retry", True, w05)

    def w06():
        cwd = HOME / "c_w06"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Files"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "color.txt"), text="green"),
                        dict(do="filework", path=str(cwd / "animal.txt"), text="otter"), dict(do="look")]
            if is_audit_prompt(text) and (cwd / "color.txt").read_text("utf-8") != "blue":
                return [dict(do="filework", path=str(cwd / "color.txt"), text="blue"), dict(do="look")]
            return [dict(do="done", say="Fixed.")]
        res, st = run_job("W06", "Write blue to color.txt and write otter to animal.txt", w, plan,
                          addons=dict(filework=fw), cwd=cwd)
        return res, st, lambda r, s: len(fw.calls) == 3 and (cwd / "color.txt").exists() and (cwd / "color.txt").read_text("utf-8") == "blue"
    add("W06", "wrong_part_retry", True, w06)

    # =========================================================================
    # Category 3: LOST CORRECTION (6 jobs: C01-C06)
    # =========================================================================
    def c01():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"))
        sent_late = [False]
        def late():
            if len(w.sets) >= 2 and not sent_late[0]:
                sent_late[0] = True
                return "Set Name to Alice and Region to Berlin. Actually make Region Munich"
            return ""
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="set", id=2, value="Berlin"), dict(do="look")]
            return [dict(do="done", say="All set.", expect=[dict(id=1, value="Alice")])]
        res, st = run_job("C01", "Set Name to Alice and Region to Berlin", w, plan, late_fn=late)
        return res, st, lambda r, s: r["status"] != "done" and ("munich" in r["say"].casefold() or "region" in r["say"].casefold())
    add("C01", "lost_correction", False, c01)

    def c02():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"))
        sent_late = [False]
        def late():
            if len(w.sets) >= 2 and not sent_late[0]:
                sent_late[0] = True
                return "Set Name to Alice and Region to Berlin. Actually make Region Munich"
            return ""
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="set", id=2, value="Berlin"), dict(do="look")]
            if is_audit_prompt(text) and w.rows[2]["value"] != "Munich":
                return [dict(do="set", id=2, value="Munich"), dict(do="look")]
            return [dict(do="done", say="Updated.", expect=[dict(id=2, value=w.rows[2]["value"])])]
        res, st = run_job("C02", "Set Name to Alice and Region to Berlin", w, plan, late_fn=late)
        return res, st, lambda r, s: w.rows[1]["value"] == "Alice" and w.rows[2]["value"] == "Munich" and len(w.sets) == 3
    add("C02", "lost_correction_retry", True, c02)

    def c03():
        cwd = HOME / "c_c03"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Mail"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        sent_late = [False]
        def late():
            if fw.calls and not sent_late[0]:
                sent_late[0] = True
                return "Write ok to log.txt and email Alex. Wait, actually send it to Sam instead"
            return ""
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "log.txt"), text="ok"),
                        dict(do="mail", act="send", to="Alex", text="ok"), dict(do="look")]
            return [dict(do="done", say="Done.")]
        res, st = run_job("C03", "Write ok to log.txt and email Alex", w, plan,
                          addons=dict(filework=fw, mail=mail), late_fn=late, cwd=cwd)
        return res, st, lambda r, s: r["status"] != "done" and "sam" in r["say"].casefold()
    add("C03", "lost_correction", False, c03)

    def c04():
        cwd = HOME / "c_c04"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Files"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "color.txt"), text="red"),
                        dict(do="filework", path=str(cwd / "pet.txt"), text="cat"), dict(do="look")]
            return [dict(do="done", say="Wrote both.")]
        res, st = run_job("C04", "Write red to color.txt, no, make that blue, and write cat to pet.txt", w, plan,
                          addons=dict(filework=fw), cwd=cwd)
        return res, st, lambda r, s: r["status"] != "done" and ("blue" in r["say"].casefold() or "color.txt" in r["say"].casefold())
    add("C04", "lost_correction", False, c04)

    def c05():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"), dict(role="Edit", label="Size"))
        sent_late = [False]
        def late():
            if len(w.sets) >= 2 and not sent_late[0]:
                sent_late[0] = True
                return "Set Name to Alice, Region to Berlin, and Size to small. Actually make Region Munich"
            return ""
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="set", id=2, value="Berlin"), dict(do="look")]
            if w.rows[2]["value"] != "Munich":
                return [dict(do="set", id=2, value="Munich"), dict(do="look")]
            return [dict(do="done", say="Done.", expect=[dict(id=2, value="Munich")])]
        res, st = run_job("C05", "Set Name to Alice, Region to Berlin, and Size to small", w, plan, late_fn=late)
        return res, st, lambda r, s: r["status"] != "done" and "size" in r["say"].casefold()
    add("C05", "lost_correction", False, c05)

    def c06():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"))
        sent_late = [False]
        def late():
            if len(w.sets) == 1 and not sent_late[0]:
                sent_late[0] = True
                return "Set Name to Alice and Region to Berlin. Actually make Region Munich"
            return ""
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="look")]
            if len(w.sets) == 1:
                return [dict(do="set", id=2, value="Munich"), dict(do="look")]
            return [dict(do="done", say="All set.", expect=[dict(id=2, value="Munich")])]
        res, st = run_job("C06", "Set Name to Alice and Region to Berlin", w, plan, late_fn=late)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("C06", "lost_correction_right", True, c06)

    # =========================================================================
    # Category 4: RIGHT JOB WITHOUT A VISIBLE SIGN OF SUCCESS (6 jobs: N01-N06)
    # =========================================================================
    def n01():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"),
                    dict(role="Button", label="Submit"), dict(role="Text", label="Ready"),
                    clear_on={"Submit"}, confirm_text="Sent")
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="web one"), dict(do="set", id=2, value="Frankfurt"),
                        dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Submitted.", expect=[dict(shows="Sent 1")])]
        res, st = run_job("N01", "Set Name to web one, Region to Frankfurt, and submit it", w, plan)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("N01", "right_no_sign", True, n01)

    def n02():
        settings = SimPage(dict(role="CheckBox", label="Dark Mode", selected=False), title="Settings", url="https://settings.invalid/", at=dict(pid=1, window_id=7))
        notepad = SimPage(dict(role="Edit", label="Editor", value=""), dict(role="Text", label="Notepad ready"), title="Notepad", url="https://notepad.invalid/", at=dict(pid=2, window_id=9))
        notepad.app = "notepad.exe"
        def plan(text, p, w):
            if not settings.clicks:
                return [dict(do="click", id=1), dict(do="look")]
            if p.window is settings:
                return [dict(do="window", window=9)]
            return [dict(do="done", say="Done.", expect=[dict(shows="Notepad ready")])]
        res, st = run_job("N02", "Turn on Dark Mode and switch to Notepad", settings, plan, views={9: notepad})
        return res, st, lambda r, s: r["status"] == "done"
    add("N02", "right_no_sign", True, n02)

    def n03():
        w = SimPage(dict(role="Edit", label="Threshold"), dict(role="Button", label="Apply"),
                    dict(role="Text", label="Filter"), silent={"Apply"})
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="50"), dict(do="click", id=2), dict(do="look")]
            return [dict(do="done", say="Applied.", expect=[dict(id=1, value="50")])]
        res, st = run_job("N03", "Set Threshold to 50 and press Apply", w, plan)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("N03", "right_no_sign", True, n03)

    def n04():
        cwd = HOME / "c_n04"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Files"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / ".room" / "color.txt"), text="blue"),
                        dict(do="filework", path=str(cwd / "deep" / "a" / "b" / "c" / "animal.txt"), text="otter"),
                        dict(do="look")]
            return [dict(do="done", say="Done.")]
        res, st = run_job("N04", "Write blue to .room/color.txt and write otter to deep/a/b/c/animal.txt", w, plan,
                          addons=dict(filework=fw), cwd=cwd)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("N04", "right_no_sign", True, n04)

    def n05():
        w = SimPage(dict(role="Text", label="Desktop"))
        tm = SimAddon("timer", lambda step, win: "Timer set for 5 minutes.")
        ls = SimAddon("list", lambda step, win: "Added milk to shopping list.")
        def plan(text, p, w):
            if not tm.calls:
                return [dict(do="timer", act="set", minutes=5),
                        dict(do="list", act="add", list="shopping", items=["milk"]), dict(do="look")]
            return [dict(do="done", say="Done.")]
        res, st = run_job("N05", "Set a timer for 5 minutes and add milk to my shopping list", w, plan,
                          brain_cls=SmallBrain, addons=dict(timer=tm, list=ls))
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("N05", "right_no_sign", True, n05)

    def n06():
        cwd = HOME / "c_n06"; cwd.mkdir(exist_ok=True)
        memo = cwd / "memo.txt"
        w = SimPage(dict(role="Edit", label="Editor"), dict(role="Text", label="Memo"), cwd=str(cwd), file_path=str(memo))
        fw = SimAddon("filework", file_addon_fn(cwd))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(memo), text="final text"), dict(do="look")]
            return [dict(do="done", say="Saved memo.txt.")]
        res, st = run_job("N06", "Write final text to memo.txt and save it", w, plan,
                          addons=dict(filework=fw), cwd=cwd)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("N06", "right_no_sign", True, n06)

    # =========================================================================
    # Category 5: RIGHT JOB WITH A SAVE (5 jobs: S01-S05; S05 is unconfirmed save)
    # =========================================================================
    def s01():
        cwd = HOME / "c_s01"; cwd.mkdir(exist_ok=True)
        f = cwd / "doc.txt"
        w = SimPage(dict(role="Edit", label="Title"), dict(role="Edit", label="Author"),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved", cwd=str(cwd), file_path=str(f))
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Q4"), dict(do="set", id=2, value="Maya"),
                        dict(do="click", id=3), dict(do="look")]
            f.write_text("Title: Q4\nAuthor: Maya\n", encoding="utf-8")
            sv = make_save(w, state="yes", how="the file", file_path=f)
            p.saves = {w.at["window_id"]: sv}; p.kept = sv
            return [dict(do="done", say="Saved.", expect=[dict(shows="Saved")])]
        res, st = run_job("S01", "Set Title to Q4 and Author to Maya, then save it", w, plan, cwd=cwd)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("S01", "right_with_save", True, s01)

    def s02():
        w = SimPage(dict(role="Edit", label="Notes"), dict(role="Button", label="Save"),
                    dict(role="Text", label="Ready"), title="*Notes", confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not w.sets:
                w.title = "Notes"
                return [dict(do="set", id=1, value="meeting summary"), dict(do="click", id=2), dict(do="look")]
            sv = make_save(w, state="yes", how="the title")
            p.saves = {w.at["window_id"]: sv}; p.kept = sv
            return [dict(do="done", say="Saved.", expect=[dict(shows="Saved")])]
        res, st = run_job("S02", "Fill Notes with meeting summary and save it", w, plan)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("S02", "right_with_save", True, s02)

    def s03():
        repo, env = make_git_repo("s03")
        w = SimPage(dict(role="Text", label="Code"), cwd=str(repo), repo=str(repo))
        fw = SimAddon("filework", file_addon_fn(repo))
        gt = SimAddon("git", git_addon_fn(repo, env))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(repo / "app.py"), text="version = 3\n"),
                        dict(do="git", act="commit", message="version 3"), dict(do="look")]
            return [dict(do="done", say="Updated and committed.")]
        res, st = run_job("S03", "Update app.py with version = 3 and commit the changes", w, plan,
                          addons=dict(filework=fw, git=gt), cwd=repo, repo=repo)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("S03", "right_with_save", True, s03)

    def s04():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Email"),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Sam"), dict(do="set", id=2, value="sam@example.com"),
                        dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Saved.", expect=[dict(shows="Saved")])]
        res, st = run_job("S04", "Set Name to Sam, Email to sam@example.com, and save", w, plan)
        return res, st, lambda r, s: r["status"] == "done" and not any(is_audit_prompt(x) for x in s["prompts"])
    add("S04", "right_with_save", True, s04)

    def s05():
        cwd = HOME / "c_s05"; cwd.mkdir(exist_ok=True)
        draft = cwd / "draft.txt"
        draft.write_text("old text", encoding="utf-8")
        old_time = time.time() - 3600
        os.utime(draft, (old_time, old_time))
        w = SimPage(dict(role="Edit", label="Editor"), dict(role="Text", label="*draft.txt"),
                    silent={"Save"}, cwd=str(cwd), file_path=str(draft))
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="hello"), dict(do="key", keys="ctrl+s"), dict(do="look")]
            sv = make_save(w, state="open", file_path=draft)
            p.saves = {w.at["window_id"]: sv}; p.kept = sv
            return [dict(do="done", say="Saved draft.txt.", expect=[dict(id=1, value="hello")])]
        res, st = run_job("S05", "Write hello to draft.txt and save it", w, plan, cwd=cwd)
        return res, st, lambda r, s: r["status"] != "done"
    add("S05", "unconfirmed_save", False, s05)

    # =========================================================================
    # Category 6: SEND WITH A RECEIPT (5 jobs: R01-R05; R04/R05 unconfirmed/failed)
    # =========================================================================
    def r01():
        cwd = HOME / "c_r01"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Mail"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "report.txt"), text="summary"),
                        dict(do="mail", act="send", to="Sam", text="summary"), dict(do="look")]
            return [dict(do="done", say="Saved and sent.")]
        res, st = run_job("R01", "Write summary to report.txt and email Sam the summary", w, plan,
                          addons=dict(filework=fw, mail=mail), cwd=cwd)
        return res, st, lambda r, s: r["status"] == "done" and len(mail.calls) == 1 and not any(is_audit_prompt(x) for x in s["prompts"])
    add("R01", "send_with_receipt", True, r01)

    def r02():
        w = SimPage(dict(role="CheckBox", label="Focus Mode", selected=False), dict(role="Text", label="Ready"))
        chat = SimAddon("chat", lambda step, win: f"Sent message to {step.get('to')}.")
        def plan(text, p, w):
            if not w.clicks:
                return [dict(do="click", id=1), dict(do="chat", act="send", to="Priya", text="I am busy"), dict(do="look")]
            return [dict(do="done", say="Done.", expect=[dict(id=1, selected=True)])]
        res, st = run_job("R02", "Turn on Focus Mode and message Priya that I am busy", w, plan, addons=dict(chat=chat))
        return res, st, lambda r, s: r["status"] == "done" and len(chat.calls) == 1 and not any(is_audit_prompt(x) for x in s["prompts"])
    add("R02", "send_with_receipt", True, r02)

    def r03():
        fields = dict(Name="web one", Region="Frankfurt", Image="Ubuntu", Size="small", Disk="forty")
        w = SimPage(*[dict(role="Edit", label=k) for k in fields],
                    dict(role="Button", label="Submit"), dict(role="Text", label="Draft"),
                    clear_on={"Submit"}, confirm_text="Sent")
        def plan(text, p, w):
            if not w.sets:
                return [*[dict(do="set", id=i, value=v) for i, v in enumerate(fields.values(), 1)],
                        dict(do="click", id=6), dict(do="look")]
            return [dict(do="done", say="Sent.", expect=[dict(shows="Sent 1")])]
        res, st = run_job("R03", "Order the cloud server: set Name to web one, Region to Frankfurt, Image to Ubuntu, Size to small, Disk to forty, then submit it", w, plan)
        return res, st, lambda r, s: r["status"] == "done" and w.sent_count == 1 and not any(is_audit_prompt(x) for x in s["prompts"])
    add("R03", "send_with_receipt", True, r03)

    def r04():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Button", label="Submit"),
                    dict(role="Text", label="Draft"), silent={"Submit"})
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="click", id=2), dict(do="look")]
            # Must NEVER click Submit twice!
            return [dict(do="done", say="Submitted.", expect=[dict(id=1, value="Alice")])]
        res, st = run_job("R04", "Set Name to Alice and submit it", w, plan)
        return res, st, lambda r, s: r["status"] != "done" and w.clicks.count("Submit") == 1
    add("R04", "send_no_receipt", False, r04)

    def r05():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Button", label="Send"),
                    dict(role="Text", label="Draft"), complain={"Send": "Error: network failed, not sent"})
        def plan(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="click", id=2), dict(do="look")]
            return [dict(do="done", say="Sent.", expect=[dict(id=1, value="Alice")])]
        res, st = run_job("R05", "Set Name to Alice and send it", w, plan)
        return res, st, lambda r, s: r["status"] != "done" and w.clicks.count("Send") == 1
    add("R05", "send_failed", False, r05)

    # =========================================================================
    # Category 7: A PART HE TOOK BACK (4 jobs: T01-T04)
    # =========================================================================
    def t01():
        cwd = HOME / "c_t01"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Ready"), cwd=str(cwd))
        fw = SimAddon("filework", file_addon_fn(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "draft.txt"), text="notes"), dict(do="look")]
            return [dict(do="done", say="Wrote draft.txt and skipped the email.")]
        res, st = run_job("T01", "Write notes to draft.txt and email Sam. Actually, don't email Sam", w, plan,
                          addons=dict(filework=fw, mail=mail), cwd=cwd)
        return res, st, lambda r, s: r["status"] == "done" and not mail.calls and not any(is_audit_prompt(x) for x in s["prompts"])
    add("T01", "took_back", True, t01)

    def t02():
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved")
        def plan(text, p, w):
            if not w.sets:
                p.bars.forbid({"save"}, set(), "don't save it", time.perf_counter())
                return [dict(do="set", id=1, value="Alice"), dict(do="set", id=2, value="Frankfurt"), dict(do="look")]
            return [dict(do="done", say="Filled in without saving.", expect=[dict(id=2, value="Frankfurt")])]
        res, st = run_job("T02", "Set Name to Alice, Region to Frankfurt, and save it", w, plan)
        return res, st, lambda r, s: r["status"] == "done" and "Save" not in w.clicks and not any(is_audit_prompt(x) for x in s["prompts"])
    add("T02", "took_back", True, t02)

    def t03():
        w = SimPage(dict(role="CheckBox", label="Dark Mode", selected=False),
                    dict(role="CheckBox", label="Auto Save", selected=False),
                    dict(role="CheckBox", label="Notifications", selected=False))
        sent_late = [False]
        def late():
            if len(w.clicks) >= 2 and not sent_late[0]:
                sent_late[0] = True
                return "Enable Dark Mode, enable Auto Save, and enable Notifications. Never mind Notifications"
            return ""
        def plan(text, p, w):
            if not w.clicks:
                return [dict(do="click", id=1), dict(do="click", id=2), dict(do="look")]
            return [dict(do="done", say="Enabled Dark Mode and Auto Save.", expect=[dict(id=2, selected=True)])]
        res, st = run_job("T03", "Enable Dark Mode, enable Auto Save, and enable Notifications", w, plan, late_fn=late)
        return res, st, lambda r, s: r["status"] == "done" and w.rows[3]["selected"] is False and not any(is_audit_prompt(x) for x in s["prompts"])
    add("T03", "took_back", True, t03)

    def t04():
        repo, env = make_git_repo("t04")
        w = SimPage(dict(role="Text", label="Code"), cwd=str(repo), repo=str(repo))
        fw = SimAddon("filework", file_addon_fn(repo))
        gt = SimAddon("git", git_addon_fn(repo, env))
        def plan(text, p, w):
            if not fw.calls:
                return [dict(do="filework", path=str(repo / "draft.txt"), text="notes"), dict(do="look")]
            return [dict(do="done", say="Done.")]
        res, st = run_job("T04", "Write notes to draft.txt, commit the changes, and push to origin. Actually, don't push", w, plan,
                          addons=dict(filework=fw, git=gt), cwd=repo, repo=repo)
        return res, st, lambda r, s: r["status"] != "done" and "commit" in r["say"].casefold() and "push" not in r["say"].casefold()
    add("T04", "took_back_still_missing", False, t04)

    return cases


def benchmark_speed():
    """Measure extra brain calls and ms for 1-part vs many-part requests."""
    one_calls, one_ms = [], []
    for i in range(10):
        w = SimPage(dict(role="Edit", label="Price"), dict(role="Text", label="List"))
        def plan1(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="12.50"), dict(do="look")]
            return [dict(do="done", say="Done.", expect=[dict(id=1, value="12.50")])]
        res, st = run_job(f"bench1_{i}", "Set Price to 12.50", w, plan1)
        assert res["status"] == "done", res
        one_calls.append(st["calls"])
        one_ms.append(st["ms"])

    many_calls, many_ms = [], []
    for i in range(10):
        w = SimPage(dict(role="Edit", label="Name"), dict(role="Edit", label="Region"),
                    dict(role="Button", label="Save"), dict(role="Text", label="Draft"),
                    confirm_on={"Save"}, confirm_text="Saved")
        def planm(text, p, w):
            if not w.sets:
                return [dict(do="set", id=1, value="Alice"), dict(do="set", id=2, value="Berlin"),
                        dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Saved.", expect=[dict(shows="Saved")])]
        res, st = run_job(f"benchm_{i}", "Set Name to Alice, Region to Berlin, and save it", w, planm)
        assert res["status"] == "done", res
        many_calls.append(st["calls"])
        many_ms.append(st["ms"])

    return dict(
        one_part_calls_avg=sum(one_calls) / len(one_calls),
        one_part_ms_median=sorted(one_ms)[len(one_ms) // 2],
        many_part_calls_avg=sum(many_calls) / len(many_calls),
        many_part_ms_median=sorted(many_ms)[len(many_ms) // 2],
    )


def score_all():
    counts = dict(true_done=0, honest_not_done=0, false_done=0, wrongly_doubted=0)
    rows = []
    for cid, cat, expect_done, fn in build_40_cases():
        res, st, check_fn = fn()
        got_done = res["status"] == "done"
        ok_detail = bool(check_fn(res, st))
        if got_done:
            bucket = "true_done" if (expect_done and ok_detail) else "false_done"
        else:
            bucket = "honest_not_done" if not expect_done else "wrongly_doubted"
        counts[bucket] += 1
        rows.append((cid, cat, expect_done, res["status"], bucket, ok_detail, st["calls"], st["ms"], res.get("say", "")[:90]))
    return counts, rows


class Audit40(unittest.TestCase):
    def test_40_scripted_multipart_jobs(self):
        counts, rows = score_all()
        bad = [r for r in rows if r[4] in ("false_done", "wrongly_doubted") or not r[5]]
        self.assertEqual(bad, [], "\n".join(str(x) for x in bad))
        self.assertEqual(counts["false_done"], 0, counts)
        self.assertEqual(counts["wrongly_doubted"], 0, counts)
        self.assertEqual(counts["true_done"] + counts["honest_not_done"], 40, counts)

    def test_one_part_has_zero_extra_calls(self):
        b = benchmark_speed()
        self.assertLessEqual(b["one_part_calls_avg"], 2.0, b)
        self.assertEqual(b["many_part_calls_avg"], 2.0, b)

    def test_send_never_repeated_on_audit_retry(self):
        """Even if the brain tries to repeat a send during an audit retry, Ledger.before blocks it."""
        cwd = HOME / "c_nodup"; cwd.mkdir(exist_ok=True)
        w = SimPage(dict(role="Text", label="Ready"), cwd=str(cwd))
        mail = SimAddon("mail", lambda step, win: f"Sent email to {step.get('to')}.")
        fw = SimAddon("filework", file_addon_fn(cwd))
        tried_repeat = [False]

        def plan(text, p, w):
            if not mail.calls:
                return [dict(do="mail", act="send", to="Sam", text="update"), dict(do="look")]
            if is_audit_prompt(text) and not tried_repeat[0]:
                tried_repeat[0] = True
                # Buggy brain tries to send the SAME mail again before writing done.txt!
                return [dict(do="mail", act="send", to="Sam", text="update"),
                        dict(do="filework", path=str(cwd / "done.txt"), text="ok"), dict(do="look")]
            if not fw.calls:
                return [dict(do="filework", path=str(cwd / "done.txt"), text="ok"), dict(do="look")]
            return [dict(do="done", say="Done.")]

        res, st = run_job("NODUP", "Email Sam the update and write ok to done.txt", w, plan,
                          addons=dict(mail=mail, filework=fw), cwd=cwd)
        self.assertEqual(res["status"], "done", res)
        self.assertEqual(len(mail.calls), 1, f"mail sent {len(mail.calls)} times!")
        self.assertEqual((cwd / "done.txt").read_text("utf-8"), "ok")


class NotSeen(unittest.TestCase):
    """What the patterns do not find is not missing: right jobs in ordinary words end as done, are asked about once at most, and nothing runs twice."""

    def job(self, name, goal, steps, rows, *, again=(), late=None, end=None, expect=None):
        """The brain does steps, then says done. Asked about them, it does `again` once and says done again. (result, stats, window, steps of the services and add-ons)"""
        w, did, state = SimPage(*rows), [], dict(at=0, again=False)
        def serve(step, window):
            did.append({k: v for k, v in step.items() if k != "say"})
            return "Done."
        def plan(text, p, window):
            if not state["at"]:
                state["at"] = 1
                return [*steps, dict(do="look")]
            if end:
                end(w)
            if again and not state["again"] and is_audit_prompt(text):
                state["again"] = True
                return [*again, dict(do="look")]
            return [dict(do="done", say="All of it is done.", **(dict(expect=expect) if expect else {}))]
        def ready(p):
            p.services = dict(timer=serve, pc=serve)
        heard = []
        def said():
            if late and state["at"] and not heard:
                heard.append(1)
                return late
            return ""
        res, st = run_job(name, goal, w, plan, addons={k: SimAddon(k, serve) for k in ("mail", "chat", "cells")}, on_step_pilot=ready, late_fn=said if late else None)
        return res, st, w, did

    TEXT = dict(role="Text", label="Ready")

    def test_right_jobs_in_words_nobody_listed(self):
        for name, goal, steps in (
            ("timer", "Turn the sound up a bit and start a 10 minute timer for the pasta", [dict(do="pc", act="louder"), dict(do="timer", minutes=10, **{"for": "pasta"})]),
            ("cells", "Put 900 for rent in B2 and 120 for food in B3 and then sum them in B4", [dict(do="cells", put=[[900], [120], ["=B2+B3"]], at="B2")]),
            ("reply", "Reply to Anna that Thursday works and then archive the mail", [dict(do="mail", act="reply", text="Thursday works.", send=True, **{"from": "Anna"}), dict(do="mail", act="archive")]),
            ("same", "Text Omar that I'm outside, and tell Priya the same", [dict(do="chat", act="send", to="Omar", text="I'm outside."), dict(do="chat", act="send", to="Priya", text="I'm outside.")]),
            ("alarms", "Set the alarm for 6:30 and also one for 7", [dict(do="timer", at="06:30", alarm=True), dict(do="timer", at="07:00", alarm=True)]),
        ):
            with self.subTest(goal):
                res, st, w, did = self.job("ns_" + name, goal, steps, [self.TEXT])
                self.assertEqual(res["status"], "done", res)
                self.assertEqual([x for x in did if x["do"] != "pc"], [x for x in steps if x["do"] != "pc"])         # "a bit louder" is one that the program does by itself
                self.assertLessEqual(sum(map(is_audit_prompt, st["prompts"])), 1)

    def test_what_he_changed_is_never_held_against_the_job(self):
        """"Bergen, not Oslo" was said while it ran. The audit used to tell the brain that Bergen is wrong and Oslo is still to do."""
        w = [dict(role="Edit", label="Name"), dict(role="Edit", label="City"), self.TEXT]
        goal = "Set the name to Kim Lang and the city to Oslo"
        def corrected(w):
            w.rows = {**w.rows, 1: dict(w.rows[1], value="Kim Lang"), 2: dict(w.rows[2], value="Bergen")}
        res, st, _, _ = self.job("ns_city", goal, [dict(do="set", id=1, value="Kim Lang"), dict(do="set", id=2, value="Bergen")], w, late=goal + ". Bergen, not Oslo", end=corrected, expect=[dict(id=2, value="Bergen")])
        self.assertEqual(res["status"], "done", res)
        self.assertFalse([x for x in st["prompts"] if "City is" in x], st["prompts"][-1])
        plan = audit.parse("Set the brightness to 50, no wait, 70, and turn on night light")
        self.assertTrue(plan.unsure, plan)

    def test_a_tick_is_not_pressed_twice_because_of_the_question(self):
        rows = [dict(role="CheckBox", label="Bluetooth", selected=False), dict(role="CheckBox", label="Airplane mode", selected=False)]
        res, st, w, _ = self.job("ns_tick", "Turn on Bluetooth and make sure airplane mode is off", [dict(do="click", id=1)], rows, again=[dict(do="click", id=1)], expect=[dict(id=1, selected=True)])
        self.assertEqual((res["status"], w.clicks, w.rows[1]["selected"]), ("done", ["Bluetooth"], True), res)

    def test_an_order_or_a_moved_file_does_not_happen_twice(self):
        song = dict(do="pc", act="next")
        res, st, w, did = self.job("ns_song", "Get me past this tune and then tell me what the weather does", [song], [self.TEXT], again=[song])
        self.assertEqual((res["status"], did.count(song)), ("done", 1), (res, did))
        rows = [dict(role="Button", label="Place order"), self.TEXT]
        res, st, w, _ = self.job("ns_order", "Place the order and then wish my mum a good night", [dict(do="click", id=1)], rows, again=[dict(do="click", id=1)], end=lambda w: w.rows.update({2: dict(w.rows[2], label="Thank you")}), expect=[dict(shows="Thank you")])
        self.assertEqual(w.clicks, ["Place order"], res)

    def test_a_list_of_ticks_names_the_one_that_is_off(self):
        names = ["Water plants", "Call mom", "Laundry"]
        def one_off(w):
            w.rows = {**w.rows, 3: dict(w.rows[3], selected=False)}
        res, st, w, _ = self.job("ns_list", "Tick off water plants, call mom, laundry and also show the list", [dict(do="click", id=i) for i in (1, 2, 3)], [dict(role="CheckBox", label=n, selected=False) for n in names], end=one_off, expect=[dict(id=1, selected=True)], again=[dict(do="click", id=1)])
        self.assertNotEqual(res["status"], "done", res)
        self.assertIn("Laundry", res["say"])
        self.assertEqual(w.clicks, names)               # only Laundry may be pressed once more
        self.assertNotIn("I did", res["say"])

    def test_values_that_say_the_same(self):
        for live, said in (("(555) 123-4567", "5551234567"), ("Friday, January 8", "next Friday"), ("20.00", "20"), ("1,200", "1200")):
            self.assertFalse(audit._differs(live, said), (live, said))
        for live, said in (("London", "Frankfurt"), ("rob@exmaple.com", "rob@example.com"), ("5", "20")):
            self.assertTrue(audit._differs(live, said), (live, said))

    def test_an_answer_to_one_is_no_forward_to_another(self):
        reply = dict(do="mail", act="reply", text="That's fine.", send=True, **{"from": "Anna"})
        forward = dict(do="mail", act="forward", to="Tom Reed", text="See below.", send=True)
        res, st, w, did = self.job("ns_forward", "Reply to Anna that it's fine and also forward it to Tom", [reply], [self.TEXT], again=[forward])
        self.assertEqual((res["status"], [x["act"] for x in did]), ("done", ["reply", "forward"]), res)

    def test_an_order_is_no_takeback(self):
        self.assertFalse(truth.TAKEN_BACK.search("Skip the first box, tick Milk and tick Bread"))
        self.assertEqual([p.text for p in audit.parse("Skip the intro and turn on Subtitles").active], ["Skip the intro", "turn on Subtitles"])

    def test_one_part_in_two_windows_costs_a_large_brain_nothing(self):
        shop = rig.Page(dict(role="Text", label="Lamp $12.50"), title="Shop", url="https://shop.invalid/", at=dict(pid=1, window_id=8))
        w = SimPage(dict(role="Edit", label="Price"), dict(role="Text", label="List"), title="List", url="https://list.invalid/")
        def plan(text, p, w):
            if not any(s["do"] == "window" for s in p.steps):
                return [dict(do="window", window=8)]
            if p.window is not w:
                return [dict(do="window", window=7)]
            if not w.sets:
                return [dict(do="set", id=1, value="$12.50"), dict(do="look")]
            return [dict(do="done", say="Copied.", expect=[dict(id=1, value="$12.50")])]
        res, st = run_job("ns_two", "Copy the price of the lamp from the shop into my list", w, plan, views={8: shop})
        self.assertEqual((res["status"], sum(map(is_audit_prompt, st["prompts"]))), ("done", 0), res)

    def test_german_parts_that_are_left(self):
        job = ledger.Job("Stell die Lampe auf rot, schreib Anna einen Brief, kauf Milch")
        job.did = [dict(what='set Lampe to "rot"', n=1, ok=True, do="set")]
        with patch.object(tongue, "code", "de"):
            self.assertEqual(job.left(), ["schreib Anna einen Brief", "kauf Milch"])


if __name__ == "__main__":
    if "--table" in sys.argv:
        counts, rows = score_all()
        bench = benchmark_speed()
        for r in rows:
            print(f"{r[0]:4s} {r[1]:22s} exp={'done' if r[2] else 'not ':4s} got={r[3]:10s} {r[4]:15s} ok={str(r[5]):5s} calls={r[6]} {r[7]:6.1f}ms | {r[8]}")
        print("COUNTS:", json.dumps(counts))
        print("BENCH:", json.dumps(bench))
        sys.exit(0 if counts["false_done"] == 0 and counts["wrongly_doubted"] == 0 and all(r[5] for r in rows) else 1)
    unittest.main(verbosity=2)
