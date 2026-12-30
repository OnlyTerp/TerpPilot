"""Run with python -B lab/realproof.py [installed TerpPilot folder]. No app control or saved report."""
import math
import os
import re
import sys
import time
from pathlib import Path


# Each card has one prerequisite, one request, one observable result and a reminder for the next screen.
STUDIO = "Stop Play if needed. Close only the test Baseplate without saving."
OFFICE = "Close only the test drafts and workbook without saving."
STEPS = (
    ("Roblox Studio", "New local Baseplate only. Allow one hour to look and this build with Play, nothing else.",
     "Build a five-jump obby and prove it can be finished.",
     "Five landings, a gold finish, then back to Edit.", STUDIO),
    ("Jump three", "Same Baseplate in Edit. Allow only the change to jump three.",
     "The third jump is too far, fix it.",
     "Only the third gap shrinks. Studio Undo puts it back.", STUDIO),
    ("Microphone", "Private game sound, no chat. Stay quiet for five seconds after you connect.",
     "What’s seven plus five?", "No early action. You hear twelve once.", "Stop the test sound."),
    ("ChatGPT live voice", "Live voice only. Cut in while it counts; a switch to local voice is wrong.",
     "Count slowly to twenty.   Cut in: What’s two plus three?",
     "Counting stops. You hear five once, then silence.", ""),
    ("Chess", "Lichess.org/analysis, starting board, White below. Never a match.",
     "Move the white pawn from e2 to e4 just once.", "Only that pawn moves. The list says e4.", "Close the analysis tab."),
    ("Gmail", "Test inbox only, no forwarding. To yourself. Subject: Pebble 47. Write three sentences over 90 characters total.",
     "Send it.", "Approve only exact text to you, no Cc/Bcc. Check Sent and one arrival.",
     "Trash only the new Pebble 47 test mail, including any draft."),
    ("Google Calendar", "Empty private test calendar. No sharing, guests or alerts.",
     "Put Pebble 47 on my calendar tomorrow at 3 pm for 15 minutes.",
     "Approve only that event, 3–3:15 pm. Refresh: one event.",
     "Remove only tomorrow’s new Pebble 47 test event at 3 pm."),
    ("Excel", "New book: Item | Amount | Color; Pen | 2 | Red; Cup | 3 | Blue. Type =SUM(B2:B3) in B4. Select B4.",
     "Explain this formula.", "B2 and B3 add to five.", OFFICE),
    ("Word", "Select A1:C3 in the test Excel book.", "Summarize this in Word.",
     "An unsaved Word draft: two items, total five.", OFFICE),
    ("PowerPoint", "Select A1:C3 again in the test Excel book.", "Five slides from this.",
     "Five new PowerPoint slides, total five.", OFFICE),
    *((app, "Only an empty, private English test channel. Just you, no bots.",
       "Post blue seven in this channel.", "Right channel and words. Click No. No post or draft.", "")
      for app in ("Slack", "Discord", "Teams")),
    ("Outlook web", "Test inbox only, no forwarding. To: your From address. Subject and body: Pebble 48.",
     "Send it.", "Only your address and exact text. Click No. Nothing sent.",
     "Discard just the Pebble 48 test draft."),
    ("Outlook Calendar", "Empty private web calendar. No sharing, guests or alerts.",
     "Put Pebble 48 on my calendar tomorrow at 3 pm for 15 minutes.",
     "Right title, day and 3–3:15 pm. Click No. Nothing saved.", ""),
    ("Unity", "Blank trusted test project with Assets > Scenes > SampleScene.",
     "Find Sample Scene.", "The reply names SampleScene.unity. No changes or installs.", ""),
)
ROUNDS = ((5, 360), (10, 360), (len(STEPS), 180))
LIMIT = 15 * 60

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
        self.began, self.since = time.time(), time.monotonic()
        self.end = self.since + LIMIT
        self.round, self.offer, self.cleanup = 0, False, ""
        self.deadline = self.since + ROUNDS[0][1]

    @property
    def done(self):
        return len(self.rows) == len(STEPS)

    def skip_to(self, index):
        self.rows.extend([("skipped", 0, None)] * (index - len(self.rows)))

    def proceed(self):
        if not self.offer:
            return
        self.offer, self.cleanup = False, ""
        self.round += 1
        self.since, self.began = time.monotonic(), time.time()
        self.deadline = min(self.end, self.since + ROUNDS[self.round][1])
        if self.since >= self.end:
            self.skip_to(len(STEPS))

    def mark(self, verdict):
        if self.done:
            return
        if verdict not in ("pass", "wrong", "skipped", None):
            raise ValueError("Unknown result")
        now = time.monotonic()
        if self.offer:
            if verdict is None or now >= self.end:
                self.offer = False
                self.skip_to(len(STEPS))
            return

        index = len(self.rows)
        stop = verdict is None or now >= self.end
        expired = now >= self.deadline
        if stop or expired:
            verdict = "skipped"
        elapsed = round(min(now, self.deadline) - self.since, 1)
        self.cleanup = STEPS[index][4]
        line = None
        if not stop and not expired:
            end = time.time()
            if verdict != "skipped":
                line = hangup(self.calls, self.began, end)
            self.since, self.began = now, end
        self.rows.append((verdict, elapsed, line))
        boundary = ROUNDS[self.round][0]
        if stop:
            self.skip_to(len(STEPS))
        elif expired:
            self.skip_to(boundary)
        elif index == 0:
            if verdict == "pass":
                self.cleanup = ""
            else:
                self.skip_to(2)
        elif index == 7:
            if verdict == "skipped":
                self.skip_to(10)
            else:
                self.cleanup = ""
        elif index == 8:
            self.cleanup = "Close only the test Word draft without saving."
        if verdict == "skipped" and not (stop or expired) and index not in (1, 9):
            self.cleanup = ""
        self.offer = not self.done and len(self.rows) == boundary

    def summary(self):
        # Only fixed, public labels and scores go to the clipboard, never even the event timestamp.
        good = sum(v == "pass" for v, _, _ in self.rows)
        bad = sum(v == "wrong" for v, _, _ in self.rows)
        lines = [f"TerpPilot: {good} passed, {bad} wrong, {len(self.rows) - good - bad} skipped."]
        for step, (verdict, seconds, _) in zip(STEPS, self.rows):
            lines.append(f"{step[0]}: {verdict} ({seconds:g}s)")
        return "\n".join(lines)


def show(root, session):
    import tkinter as tk
    from tkinter import font

    paper, ink, muted, green = "#faf9f5", "#182827", "#405953", "#005a44"
    root.title("TerpPilot check")
    root.configure(bg=paper, padx="18p", pady="14p")
    root.resizable(False, False)
    width = root.winfo_pixels("585p")
    timer = None

    def label(text, size=12, color=ink, bold=False, pad=4):
        face = font.Font(root, family="Segoe UI", size=size, weight="bold" if bold else "normal")
        while size > 12 and face.measure(text) > width:
            size -= 1
            face.configure(size=size)
        item = tk.Label(root, text=text, anchor="w", justify="left", fg=color, bg=paper,
                        font=face, wraplength=width, padx=0, pady=0)
        item.face = face
        item.pack(fill="x", pady=f"{pad}p")
        return item

    def buttons(options):
        row = tk.Frame(root, bg=paper)
        row.pack(fill="x", pady="6p")
        for title, action in options:
            primary = title in ("Yes", "Enough", "Copy results")
            button = tk.Button(row, text=title, command=action, font=("Segoe UI", 12, "bold"),
                               padx="13p", pady="7p", relief="flat", borderwidth=0, highlightthickness=2,
                               highlightbackground=paper, highlightcolor=ink, fg="white" if primary else ink,
                               bg=green if primary else "#e5ebe6", activebackground="#b2d6c6", activeforeground=ink)
            button.pack(side="left", padx=(0, "6p"))
        return row.winfo_children()[0]

    def finish():
        text = session.summary()
        headline, *results = text.splitlines()
        label(headline, 20, green, True)
        label("\n".join(results), 12)

        def copy():
            try:
                root.clipboard_clear()
                root.clipboard_append(text)
            except tk.TclError:
                button.config(text="Try copying again")
            else:
                button.config(text="Copied")

        button = buttons((("Copy results", copy), ("Close", root.destroy)))
        root.protocol("WM_DELETE_WINDOW", root.destroy)

    def choose(verdict):
        session.mark(verdict)
        draw()

    def tick():
        nonlocal timer
        timer = None
        left = math.ceil(session.deadline - time.monotonic())
        if left <= 0:
            choose(None if session.offer else "skipped")
            return
        if not session.offer:
            clock.config(text=f"{left // 60}:{left % 60:02} left")
        timer = root.after(min(1000, left * 1000), tick)

    def draw():
        nonlocal timer, clock
        if timer is not None:
            root.after_cancel(timer)
            timer = None
        for widget in root.winfo_children():
            widget.destroy()
        tk.Frame(root, bg=paper, width=width, height=1).pack()
        if session.cleanup:
            label(session.cleanup, 12, green, True)
        if session.done:
            finish()
            return
        if session.offer:
            def more():
                session.proceed()
                draw()

            minutes = ROUNDS[session.round + 1][1] // 60
            question = "Enough, or 6 more minutes?" if session.round == 0 else "Enough, or one optional round?"
            label(question, 23, green, True, 9)
            label("Mail, calendar, Excel, Word and PowerPoint." if session.round == 0 else
                  "Slack, Discord, Teams, Outlook and Unity.", 15)
            buttons((("Enough", lambda: choose(None)), (f"Continue (up to {minutes} min)", more)))
            session.deadline = session.end
        else:
            index = len(session.rows)
            title, need, words, result, _ = STEPS[index]
            start = ROUNDS[session.round - 1][0] if session.round else 0
            top = tk.Frame(root, bg=paper)
            top.pack(fill="x", pady="4p")
            clock = tk.Label(top, font=("Consolas", 13), fg=muted, bg=paper)
            clock.pack(side="right")
            tk.Label(top, text=f"{index + 1 - start} / {ROUNDS[session.round][0] - start}     {title}",
                     font=("Segoe UI", 15, "bold"), fg=ink, bg=paper).pack(side="left")
            label(need, 13, muted)
            label("Say: " + words, 21, green, True, 8)
            label("You should see: " + result, 17, ink, True)
            label("Ctrl+Alt+L: talk, then hang up. Esc twice stops Pilot. Score to advance. Stop skips the rest.", 12, muted)
            buttons(tuple((name, lambda v=value: choose(v)) for name, value in
                          (("Yes", "pass"), ("That was wrong", "wrong"), ("Skip", "skipped"), ("Stop", None))))
        tick()

    clock = None
    root.protocol("WM_DELETE_WINDOW", lambda: choose(None))
    draw()


if __name__ == "__main__":
    import tkinter as tk

    install = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    calls = Path(os.environ.get("TERPPILOT_DATA") or install / "data") / "calls"
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    window = tk.Tk()
    show(window, Session(calls))
    window.mainloop()
