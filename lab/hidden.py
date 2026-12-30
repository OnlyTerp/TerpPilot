"""The tests that open windows, one after the other, each on a Windows desktop that nobody sees. lab/check.py leaves them out, see ELSEWHERE there.

    python lab/hidden.py                  which ones there are, and what each needs
    python lab/hidden.py carry drops      these two. One that fails gets a second try
    python lab/hidden.py looks            pictures of the bar in every state, for eyes: it checks nothing
    python lab/hidden.py jobs [name ...]  shared out over the machines, for .github/workflows/windows.yml
    python lab/hidden.py guest            those that need more than GitHub's machine has, see GUEST. Only on a Windows that is thrown away afterwards: some open their windows for all to see

On your own PC nothing of it shows up, but it takes the better part of an hour and the PC is slower meanwhile. GitHub does it on machines of its own.
"""
import json, os, re, subprocess, sys, time

import check
from window_parts import PARTS

SITES = {"diagram", "board", "strokes"}                 # these open excalidraw.com: a site that others may change at any time
THERE = {k for k, needs in check.ELSEWHERE.items() if ("hidden desktop" in needs or "Cua Driver" in needs) and not any(x in needs for x in ("speech", "voices", "Electron", "ffmpeg", "Claude", "clips")) and (check.LAB / f"{k}_test.py").is_file()} | SITES
# Median seconds of successful runs on the Windows farm. A new test still gets a minute.
SECONDS = {
    "right": 474, "chat": 458, "mailweb": 317, "gdocs": 275, "board": 242, "bullets": 230, "round": 186, "strokes": 181,
    "bulk": 181, "proof": 168, "follow": 166, "bar": 164, "onepiece": 139, "card": 132, "screenreader": 121, "heldkeys": 121,
    "fresh": 120, "blocks": 120, "firefox": 108, "sendkey": 105, "flow": 105, "teach": 95, "digits": 93, "drops": 91,
    "pill": 89, "yes": 83, "ordinary": 83, "tk": 80, "across": 73, "sight": 70, "dictate": 70, "undo": 66, "tour": 66,
    "diagram": 62, "panel_look": 58, "sift": 56, "tricks_real": 54, "carry": 49, "seeks": 48, "long": 48, "horizon_page": 46,
    "firstlook": 45, "day": 43, "dwell_real": 42, "type": 37, "gather": 35, "deck": 35, "sitesearch": 32, "alarm_bar": 28,
    "appbook_real": 25, "enter": 23, "asks_real": 23, "settings": 22, "envelope_real": 22, "retouch": 20, "pickers": 20,
    "reader": 20, "attacker_real": 19, "teamchat": 18, "first_target": 17, "tabkeeper": 16, "trail": 16, "office": 15,
    "results": 14, "draw": 14, "webstate": 13, "session_stop": 13, "scrolls": 13, "headings_real": 13, "paper": 12,
    "formcheck": 12, "cards": 12, "app": 12, "boxes": 11, "latecare_bar": 7, "horizon_schedule": 7, "front": 5,
    "surf": 4, "longtext": 4, "yourown": 3, "windowing": 3, "film": 1,
}
# Desktop-only jobs do not run on GitHub. Include time spent even on a failed
# attempt: practice_window took 228–229 s each time, not the unknown-job 60 s.
SECONDS.update(practice_window=229, stopnow_live=224, guide_words=72)
THERE.add("session_stop")          # the windowed session in sent_test.py, in addition to its ordinary checks
REAL = {"retouch": "boxes", "scrolls": "window", "windowing": "window", "digits": "window"}          # these try the words alone unless they are told to open windows
MACHINES, LIMIT = 12, 600
LOOKS = {"session_stop": ["sent_test.py", "session"],
         "session_chess": ["sent_test.py", "chess"],   # optional, a full game and a second one interrupted by Stop
         "looks": ["bar_looks.py", "1.5"],             # only when asked for
         "dictate": ["dictate_test.py", "edits"]}      # the boxes, without the speech model

# What these need stands in ELSEWHERE. Second: is it the usual desktop, because File Explorer and an injected key know no other one?
GUEST = {"jobs_real": (["jobs_real_test.py"], True), "yours_real": (["yours_real_test.py"], True), "camera": (["camera_test.py"], False), "media": (["media_test.py"], False), "crew_overlay": (["crew_overlay_test.py"], False), "glance_bar": (["glance_bar_test.py"], False), "web_refused": (["web_refused_test.py", "browser"], False),
         "guide_words": (["guide_words_test.py"], False), "practice_window": (["practice_window_test.py"], False), "ending": (["ending_test.py"], True), "rename": (["rename_test.py"], True), "explorer": (["explorer_test.py"], True),
         "activity_native": (["activity_native_test.py"], True), "ink_native": (["ink_native.py", str(check.SRC / "shell/node_modules/electron/dist/electron.exe"), "ink"], True), "stopnow_live": (["stopnow_live.py", "--times", "3"], True)}


def jobs(names):
    """[names, names, ...]: about the same time for each machine."""
    share = [[0, []] for _ in range(min(MACHINES, len(names)))]
    for n in sorted(names, key=lambda n: (-SECONDS.get(n, 60), n)):
        least = min(share, key=lambda s: s[0]); least[0] += SECONDS.get(n, 60); least[1].append(n)
    return [" ".join(s[1]) for s in share]


GITHUB = os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
TEMP = os.path.realpath(GITHUB and os.environ.get("RUNNER_TEMP") or os.environ.get("TEMP") or ".")          # GitHub's own is inside AppData, which is never tidied, and said with a short name, RUNNER~1


def about():
    """What it runs on: a small screen, a slow PC or another driver explains many a FAIL."""
    import ctypes
    sys.path[:0] = [str(check.SRC)]; import hands; u = ctypes.windll.user32
    if GITHUB: u.SystemParametersInfoW(0x1043, 0, 1, 2)         # Windows Server moves nothing smoothly. A PC at home does, and so the bar grows and shrinks another way
    try: h = hands.Hands("hidden"); h.close(); driver = h.version
    except OSError: driver = "none"
    return f"Cua Driver {driver}, screen {u.GetSystemMetrics(0)} x {u.GetSystemMetrics(1)}, {os.cpu_count()} processors, Python {sys.version.split()[0]}"


def keep_desktop():
    """The disposable farm agent owns this handle until exit. Each hidden test
    still starts separately with aside.py's before/after browser cleanup."""
    import aside
    return aside.desktop("TerpPilotLabhidden")


def once(name, part=None):
    """(is it good, the lines that say what is not, seconds, all that it said)"""
    start, (does, seen) = time.time(), GUEST.get(name) or (LOOKS.get(name, [f"{name}_test.py"]), False)
    if part is not None:
        if not 0 <= part < PARTS[name]: raise ValueError(f"bad part for {name}: {part}")
        does = [*does, f"--part={part}"]
    env = dict(os.environ, TERPPILOT_LAB="hidden", TEMP=TEMP, TMP=TEMP, PYTHONUNBUFFERED="1", LAB_STUCK="420")
    if name == "firefox":
        env["TERPPILOT_BROWSER"] = "firefox"        # also for aside.py, so it tracks the right test profile
    if seen: env["TERPPILOT_HERE"] = "1"
    p = subprocess.Popen([sys.executable, *[str(check.LAB / "aside.py")] * (not seen), *[str(check.LAB / x) if x.endswith(".py") else x for x in does], *REAL.get(name, "").split()], cwd=check.TOP, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    try:
        said, good = p.communicate(timeout=LIMIT)[0], p.returncode == 0
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); said, good = p.communicate()[0] + f"\nFAIL it was not over after {LIMIT} seconds", False
    lines = [x for x in said.splitlines() if x.strip()]
    if name == "firefox" and good:
        # A missing browser selection used to exit successfully after printing a usage hint.
        summary = next((line for line in lines if re.fullmatch(r"firefox: [1-9]\d* good, all of them", line.strip())), None)
        if not summary:
            return False, ["Firefox did not report any successful checks", *lines[-3:]], round(time.time() - start), said
        print(summary, flush=True)
    bad = [x for x in lines if x.lstrip().startswith(("FAIL", "WRONG", "Traceback")) or "Error: " in x]
    stuck = [x for x in lines if x.startswith("  File ") and str(check.TOP.name) in x][-12:] if any("most recent call first" in x for x in lines) else []           # after four minutes: where it stood then
    return good, [] if good else bad[:12] + stuck + ["..."] + lines[-6:], round(time.time() - start), said


def main(words):
    if words[:1] == ["jobs"]:
        print(json.dumps(jobs(words[1:] or sorted(THERE)))); return 0
    if not words:
        for n in sorted(THERE): print(f"{n:16}{'Chrome, Electron and a hidden desktop' if n == 'session_stop' else check.ELSEWHERE[n]}")
        return 0
    if words == ["guest"]: words = sorted(GUEST)
    if odd := [n for n in words if n not in THERE and n not in LOOKS and n not in GUEST]:
        print(f"There is no {', '.join(odd)} here. These there are: {', '.join(sorted(THERE))}"); return 2
    failed, rows = [], []; print(about(), flush=True)
    for n in words:
        good, said, took, _ = once(n); again = ""
        if not good:
            print(f"      {n}, first try:", *said, sep="\n      ", flush=True); good, said, took, _ = once(n); again = " at the second try" if good else ""
        print(f"{'PASS' if good else 'FAIL'}  {n}{again}  {took} s", *([] if good else said), sep="\n      ", flush=True); rows.append(f"| {n} | {'good' + again if good else 'FAILED'} | {took} s |")
        if not good: failed.append(n)
    if at := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(at, "a", encoding="utf-8") as f: f.write("\n".join(["| test | | |", "|---|---|---|", *rows]) + "\n")
    print("failed: " + ", ".join(failed) if failed else "all good"); return int(bool(failed))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
