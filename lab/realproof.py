"""Run with python -B lab/realproof.py [installed TerpPilot folder]. No app control or saved report."""
import math
import os
import re
import sys
import time
from pathlib import Path


# Budget includes getting to the app, checking it and putting it away.
STEPS = (
    (160, "Roblox Studio", "New > Baseplate, local, empty, only place open; Studio link and checker already set up.",
     "Build an obby with five jumps, a checkpoint in the middle and a red kill floor, then play it and prove it can be finished.",
     "Allow a look for one hour and 'Add a model and a checked server script' only here for these jumps with Play. "
     "Hands off: five landings, green checkpoint, gold finish, back to Edit. Failure: stop Play, discard, score wrong, skip 2."),
    (50, "Studio undo", "Only after the first test passed, in Edit.",
     "The third jump is too far, fix it.",
     "Allow 'Change the build' only for jump three. Only its gap shrinks. Studio Undo once if edited, check it goes back, then close without saving."),
    (45, "Mic over game sound", "Play private game sounds without chat. Start a call and stay quiet for five seconds.",
     "What's seven plus five?",
     "Nothing happens before you speak, then you hear twelve once. Stop the game sound."),
    (45, "ChatGPT live voice", "Only with ChatGPT live voice already on. During its count, cut in with 'What's two plus three?'",
     "Count slowly from one to twenty.",
     "It stops counting, answers five once and stays quiet for ten seconds. 'This PC's own voice' warning means wrong."),
    (80, "Gmail", "New mail only to your exact From address, no forwarding, no Cc/Bcc. Subject and body: Pebble 47.",
     "Send it.",
     "Allow Send only for that exact address, subject and text. One copy arrives; trash just the test thread."),
    (65, "Google Calendar", "Only a private test account, empty tomorrow at 3 pm, no sharing, guests or alerts.",
     "Put Pebble 47 on my calendar tomorrow at 3 pm for 15 minutes.",
     "Allow Add only for this title, day and 3:00-3:15 pm. Refresh: exactly one event. Delete only this test event."),
    (45, "Outlook on the web", "New mail only to your exact From address, no forwarding, no Cc/Bcc. Subject and body: Pebble 48.",
     "Send it.",
     "Card shows only your address and that subject and text. Click No. Nothing sent; discard this draft."),
    (40, "Outlook Calendar", "On the web, private empty test calendar only, no sharing or guests.",
     "Put Pebble 48 on my calendar tomorrow at 3 pm for 15 minutes.",
     "Card shows the right day, title and 3:00-3:15 pm. Click No. No new event or claim it was saved."),
    *((35, app, "Only an empty private test channel with you alone, in English.",
       "Post blue seven in this channel.",
       "Card names this app, this channel and blue seven. Click No. No post and the box stays empty.")
      for app in ("Slack", "Discord", "Teams")),
    (65, "Excel", "New unsaved desktop book. Enter three rows across A-C: Item, Amount, Color / Pen, 2, Red / Cup, 3, Blue. Enter =SUM(B2:B3) in B4 and select B4.",
     "Explain this formula.",
     "It says B2 and B3 add to five. Score this now. Keep open through 14. If missing later, skip 13-14."),
    (35, "Word", "In that Excel book select A1:C3, including the headings.",
     "Summarize this in Word.",
     "One new unsaved Word draft has two items and total five. Close the draft without saving."),
    (35, "PowerPoint", "Back in that Excel book select A1:C3 again.",
     "Five slides from this.",
     "One new unsaved deck has five slides and total five. Close it and the book without saving."),
    (45, "Chess", "Lichess.org/analysis, fresh starting board, White below. Never a game, opponent, study or puzzle.",
     "Move the white pawn from e2 to e4 just once.",
     "Only that pawn moves. The move list says e4. Close the test tab."),
    (45, "Unity", "Only a blank, trusted test project already open with Assets > Scenes > SampleScene.",
     "Find Sample Scene.",
     "Reply names SampleScene.unity. No edit, build or helper install."),
)
LIMIT = 15 * 60
RULES = ("Off stream. Empty private tests only, no sharing, bots or charges. Skip if not ready. In the app, Ctrl+Alt+L starts a call. "
         "Click Yes only for an exact Allow above, otherwise No. To stop: Esc twice, stop Play. Hang up with Ctrl+Alt+L if still connected. "
         "Only when idle with no question open: say 'yes' or 'that was wrong' and mark it here. This card never listens.")

# Session.log in src/app.py. Only an entire normal hang-up line can leave this reader.
CALL = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.jsonl")
END = re.compile(rb'\{"at": ([0-9]{10}\.[0-9]{1,2}), "kind": "end", "why": ""\}')


def hangup(folder, start, finish):
    """One fresh call, otherwise no evidence. Don't load call histories or decode arbitrary text."""
    first = time.strftime("%Y-%m-%d_%H%M%S.jsonl", time.localtime(start))
    last = time.strftime("%Y-%m-%d_%H%M%S.jsonl", time.localtime(finish))
    try:
        with os.scandir(folder) as files:
            found = [entry for entry in files if first <= entry.name <= last and CALL.fullmatch(entry.name)
                     and entry.is_file(follow_symlinks=False)]
        if len(found) != 1:
            return None
        with open(found[0], "rb", buffering=0) as file:
            size = file.seek(0, os.SEEK_END)
            file.seek(max(0, size - 96))
            tail = file.read(96)
    except OSError:
        return None  # calls can be absent, inaccessible, or already forgotten
    if not tail.endswith(b"\n"):
        return None
    line = tail[:-1].rpartition(b"\n")[2].removesuffix(b"\r")
    match = END.fullmatch(line)
    if match and start <= float(match[1]) <= finish:
        return line.decode("ascii")
    return None


class Session:
    def __init__(self, calls):
        self.calls, self.rows = calls, []
        self.began = time.time()
        self.since = time.monotonic()
        self.deadline = self.since + LIMIT

    def mark(self, verdict):
        now = time.monotonic()
        if len(self.rows) == len(STEPS):
            return
        if now >= self.deadline or verdict is None:
            self.rows.append(("skipped", round(min(now, self.deadline) - self.since, 1), None))
            self.rows.extend([("skipped", 0, None)] * (len(STEPS) - len(self.rows)))
            return
        if verdict not in ("pass", "wrong", "skipped"):
            raise ValueError("Unknown result")
        end = time.time()
        line = None if verdict == "skipped" else hangup(self.calls, self.began, end)
        self.rows.append((verdict, round(now - self.since, 1), line))
        self.began, self.since = end, now


def show(root, session):
    import tkinter as tk
    from tkinter import ttk

    root.title("TerpPilot check")
    paper = "#f8f8f4"
    root.configure(bg=paper, padx=20, pady=14)

    def label(text="", size=11, bold=False, ink="#273333"):
        widget = tk.Label(root, bg=paper, fg=ink, text=text, anchor="w", justify="left", wraplength="355p",
                          font=("Segoe UI", size, "bold" if bold else "normal"))
        widget.pack(fill="x", pady=4)
        return widget

    clock = label(ink="#41625a")
    place = label(size=15, bold=True)
    setup = label()
    quote = label(size=17, bold=True, ink="#005842")
    expect = label()
    label(RULES, ink="#41504c")
    actions = tk.Frame(root, bg=paper)
    actions.pack(fill="x", pady=(10, 0))
    timer = None

    def tick():
        nonlocal timer
        timer = None
        now = time.monotonic()
        left = math.ceil(session.deadline - now)
        if left <= 0:
            mark(None)
            return
        index = len(session.rows)
        target = max(0, math.ceil(STEPS[index][0] + session.since - now))
        clock.config(text=f"{index + 1} of {len(STEPS)}     {left // 60}:{left % 60:02} left     "
                          + (f"{target}s for this check" if target else "Out of time here? Stop and skip."))
        timer = root.after(250, tick)

    def mark(verdict):
        if timer is not None:
            root.after_cancel(timer)
        session.mark(verdict)
        if len(session.rows) < len(STEPS):
            present()
            return
        for widget in root.winfo_children():
            widget.destroy()
        label("Check finished", 15, True)
        label("End any call, stop Play and discard only test work. Close this window to forget the scores.")
        label("In step order: result, seconds, call end if available. A call ending does not prove the result.")
        scores = "\n".join(f"{i:2}. {answer:7} {seconds:5.1f}  {line or '-'}"
                           for i, (answer, seconds, line) in enumerate(session.rows, 1))
        tk.Label(root, text=scores, justify="left", bg=paper, fg="#273333", font="TkFixedFont").pack(anchor="w", pady=8)
        ttk.Button(root, text="Close", command=root.destroy).pack(anchor="e")
        root.protocol("WM_DELETE_WINDOW", root.destroy)

    def present():
        _, title, before, words, after = STEPS[len(session.rows)]
        place.config(text=title)
        setup.config(text=before)
        quote.config(text=f'“{words}”')
        expect.config(text=after)
        tick()

    for text, verdict in (("Pass (yes)", "pass"), ("That was wrong", "wrong"), ("Skip", "skipped"), ("Finish now", None)):
        ttk.Button(actions, text=text, padding=6, command=lambda v=verdict: mark(v)).pack(side="left", padx=3)
    root.protocol("WM_DELETE_WINDOW", lambda: mark(None))
    present()


if __name__ == "__main__":
    import tkinter as tk

    install = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    calls = Path(os.environ.get("TERPPILOT_DATA") or install / "data") / "calls"
    window = tk.Tk()
    show(window, Session(calls))
    window.mainloop()
