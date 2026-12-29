"""A disposable lesson. No desktop driver, model, network or saved user data.

The real assistant passes only explicitly named practice orders to a separate
window. Everything else typed here stays here, including unrecognised orders.
"""
import json
import queue
import subprocess
import sys
import threading
from pathlib import Path

ORDERS = ("write hello", "change it to hello there", "send practice note", "yes", "no",
          "start counting", "stop", "restart", "skip")


def command(text):
    text = text.strip().lower().rstrip(".!?")
    if text in ("let me practise", "let me practice", "open practice", "open practise"):
        return "open"
    for prefix in ("practice ", "practise "):
        if text.startswith(prefix):
            return text[len(prefix):] if text[len(prefix):] in ORDERS else "unknown"
    if text.startswith(("let me practise ", "let me practice ")):
        return "unknown"
    return None


class Lesson:
    def __init__(self):
        self.stage = self.count = 0
        self.text, self.sent = "", []
        self.pending = self.running = False
        self.note = "Nothing here can send a real message or change another app."

    def order(self, text):
        text = text.strip().lower().rstrip(".!?")
        text = command(text) or text
        if text == "restart":
            self.__init__()
        elif text in ("stop", "no", "skip"):
            if self.running:
                self.stage = 4
            self.pending = self.running = False
            self.note = "Stopped. Nothing is waiting for your yes. You can retry or leave."
        elif self.stage == 0 and text == "write hello":
            self.text, self.stage = "Hello", 1
            self.note = "You asked; the practice form changed. Now correct it."
        elif self.stage == 1 and text == "change it to hello there":
            self.text, self.stage = "Hello there", 2
            self.note = "Corrected. Check the words before you approve anything."
        elif self.stage == 2 and text == "send practice note":
            self.pending = True
            self.note = "Add ‘Hello there’ to the practice list? Nothing leaves this window. Waiting is not a yes."
        elif self.pending and text == "yes":
            self.pending = False
            self.sent.append(self.text)
            self.stage = 3
            self.note = "Added to this practice list only. Your three tasks are done. Next: stopping."
        elif self.stage == 3 and text == "start counting":
            self.running = True
            self.note = "Counting here only. Stop it now; you do not have to wait for a task to finish."
        else:
            self.note = "That did nothing. Use the example below, Restart, or Skip practice."

    def tick(self):
        if self.running:
            self.count += 1


class Practice:
    """One child with a bounded ready check; never imports Tk into the app thread."""
    def __init__(self):
        self.proc = None
        self.lock = threading.RLock()

    def order(self, order):
        with self.lock:
            if order != "open" and order not in ORDERS:
                return "That is not a practice order. Use the example in the practice window, or say ‘let me practise’."
            if self.proc is None or self.proc.poll() is not None:
                if order != "open":
                    return "Practice is closed. Say ‘let me practise’ to open it again."
                self.close()
                ready = queue.Queue()
                try:
                    self.proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--window"],
                                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                 text=True, encoding="utf-8", bufsize=1,
                                                 creationflags=0x08000000 if sys.platform == "win32" else 0)
                except OSError:
                    return "Practice could not open. Try again, or keep using TerpPilot without it."
                proc = self.proc
                threading.Thread(target=lambda: ready.put(proc.stdout.readline()), daemon=True).start()
                try:
                    opened = ready.get(timeout=5).strip() == "ready"
                except queue.Empty:
                    opened = False
                if not opened:
                    self.close()
                    return "Practice could not open. Try again, or keep using TerpPilot without it."
            try:
                self.proc.stdin.write(json.dumps(order) + "\n")
                self.proc.stdin.flush()
            except (OSError, ValueError):
                return "Practice closed. Say ‘let me practise’ to start again."
            return ("Practice is open in its own window. Follow its examples or choose Skip practice." if order == "open"
                    else "Practice received your order. Check its window for the result.")

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.order("stop")

    def close(self):
        with self.lock:
            if self.proc is not None:
                if self.proc.poll() is None:
                    self.proc.terminate()
                    try:
                        self.proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        self.proc.kill()
                        self.proc.wait(timeout=2)
                for pipe in (self.proc.stdin, self.proc.stdout):
                    pipe.close()
                self.proc = None


class Window:
    BG, PANEL, INK, DIM, LIME = "#0e100e", "#1b1e1a", "#f5f6ef", "#b2b5aa", "#b6ff3b"
    STEPS = (("1 of 3 · Talk or type", "write hello"),
             ("2 of 3 · Correct", "change it to hello there"),
             ("3 of 3 · Approve", "send practice note"),
             ("One more thing · Stop", "start counting"),
             ("You’re ready", ""))

    def __init__(self, root, scale=None):
        import tkinter as tk
        self.tk, self.root, self.lesson = tk, root, Lesson()
        self.scale = scale or max(1, root.winfo_fpixels("1i") / 96)
        self.inbox = queue.Queue()
        self.poll_id = self.tick_id = None
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.title("TerpPilot · Practice only")
        root.configure(bg=self.BG)
        width = min(self.px(620), root.winfo_screenwidth() - 40)
        height = min(self.px(690), root.winfo_screenheight() - 60)
        root.geometry(f"{width}x{height}")
        root.minsize(min(self.px(420), width), min(self.px(420), height))
        # No animation, even when reduced motion is off. A small screen scrolls;
        # the two escape controls stay outside the scrolling lesson.
        foot = tk.Frame(root, bg=self.BG)
        foot.pack(side="bottom", fill="x", padx=self.px(20), pady=self.px(12))
        self.button(foot, "Skip practice", self.close).pack(side="right")
        self.button(foot, "Restart", lambda: self.order("restart")).pack(side="left")
        self.stop_button = self.button(foot, "Stop practice", lambda: self.order("stop"))
        self.stop_button.pack(side="left", padx=self.px(6))
        self.canvas = tk.Canvas(root, bg=self.BG, highlightthickness=0)
        scroll = tk.Scrollbar(root, command=self.canvas.yview)
        scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=self.BG, padx=self.px(24), pady=self.px(18))
        self.inner = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", self.resize)
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.labels = []
        self.label("Practise with TerpPilot", 26, self.INK)
        self.label("A safe place to try. No real messages, files or accounts. Close or skip at any time.", 14)
        self.heading = self.label("", 20, self.INK)
        self.instruction = self.label("", 14)
        self.example = self.label("", 16, self.LIME)
        self.entry_label = self.label("Type the example here, then press Enter", 14, self.INK)
        self.entry = tk.Entry(self.body, bg=self.PANEL, fg=self.INK, insertbackground=self.INK,
                              font=self.font(16), relief="flat", highlightthickness=2,
                              highlightbackground=self.PANEL, highlightcolor=self.LIME)
        self.entry.pack(fill="x", ipady=self.px(8), pady=self.px(5))
        self.entry.bind("<Return>", self.submit)
        self.label("Practice form · Message", 14, self.INK)
        self.value = tk.StringVar()
        self.form = tk.Entry(self.body, textvariable=self.value, state="readonly", readonlybackground=self.PANEL,
                             fg=self.INK, font=self.font(16), relief="flat", takefocus=True,
                             highlightthickness=2, highlightbackground=self.PANEL, highlightcolor=self.LIME)
        self.form.pack(fill="x", pady=self.px(5), ipady=self.px(8))
        self.label("Practice list · only in this window", 14, self.INK)
        self.items = tk.Listbox(self.body, height=1, bg=self.PANEL, fg=self.INK, font=self.font(15),
                               relief="flat", highlightthickness=1, highlightcolor=self.LIME,
                               highlightbackground=self.PANEL, exportselection=False)
        self.items.pack(fill="x", pady=self.px(5))
        self.send = self.button(self.body, "Send practice note", lambda: self.order("send practice note"))
        self.send.pack(anchor="w", pady=self.px(5))
        self.approval = tk.Frame(self.body, bg=self.BG)
        self.button(self.approval, "No", lambda: self.order("no")).pack(side="left", padx=(0, self.px(8)))
        self.button(self.approval, "Yes — practice only", lambda: self.order("yes")).pack(side="left")
        self.status = self.label("", 14)
        self.counter = self.label("", 16, self.INK)
        root.bind("<Escape>", self.escape)
        root.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        root.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        root.bind("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))
        root.bind("<FocusIn>", self.reveal, add="+")
        self.stopped = False
        self.render()
        self.entry.focus_set()
        self.poll_id = root.after(40, self.poll)
        self.tick_id = root.after(1000, self.tick)

    def px(self, n):
        return round(n * self.scale)

    def font(self, n):
        return ("Segoe UI", -self.px(n))

    def label(self, text, size, color=None):
        label = self.tk.Label(self.body, text=text, bg=self.BG, fg=color or self.DIM,
                              font=self.font(size), anchor="w", justify="left", wraplength=self.px(550))
        label.pack(fill="x", pady=self.px(3))
        self.labels.append(label)
        return label

    def button(self, parent, text, action):
        button = self.tk.Button(parent, text=text, command=action, bg=self.PANEL, fg=self.INK,
                                activebackground="#282d25", activeforeground=self.INK, relief="flat",
                                font=self.font(14), padx=self.px(12), pady=self.px(8),
                                highlightthickness=2, highlightbackground=self.BG, highlightcolor=self.LIME)
        button.bind("<Return>", lambda e: button.invoke())
        return button

    def resize(self, event):
        self.canvas.itemconfigure(self.inner, width=event.width)
        for label in self.labels:
            label.configure(wraplength=max(100, event.width - self.px(52)))

    def reveal(self, event):
        if event.widget is self.body or not str(event.widget).startswith(str(self.body) + "."):
            return
        self.root.update_idletasks()
        y = event.widget.winfo_rooty() - self.body.winfo_rooty()
        top = self.canvas.canvasy(0)
        height = event.widget.winfo_height()
        if y < top or y + height > top + self.canvas.winfo_height():
            self.canvas.yview_moveto(max(0, y - self.px(12)) / max(1, self.body.winfo_height()))

    def submit(self, event=None):
        text = self.entry.get()
        self.entry.delete(0, "end")
        self.order(text)
        return "break"

    def order(self, text):
        if text == "open":
            self.root.deiconify()
            self.root.lift()
            self.entry.focus_set()
            return
        if text.strip().lower() in ("skip", "practice skip", "practise skip"):
            self.close()
            return
        self.lesson.order(text)
        self.stopped = False
        self.render()

    def render(self):
        lesson = self.lesson
        heading, example = self.STEPS[lesson.stage]
        self.heading.configure(text=heading)
        if lesson.pending:
            example = "yes (or no to cancel)"
        if lesson.running:
            example = "stop"
        hint = "Say ‘practice " + example.split(" (")[0] + "’ in a call, or type below."
        if lesson.stage == 3:
            hint = "Say ‘practice " + example + "’ or type below. In real work, say ‘stop’ or press Escape twice. Stopping is not undo."
        elif lesson.stage == 4:
            example = "restart"
            hint = "You talked, corrected, approved and stopped. Open this again with ‘let me practise’, or Practice in the main window."
        self.entry_label.configure(text="Try again below, or close with Skip practice" if lesson.stage == 4 else "Type the example here, then press Enter")
        self.instruction.configure(text=hint)
        self.example.configure(text=example)
        self.value.set(lesson.text)
        self.items.delete(0, "end")
        for item in lesson.sent:
            self.items.insert("end", item)
        self.send.configure(state="normal" if lesson.stage == 2 and not lesson.pending else "disabled")
        if lesson.pending:
            self.approval.pack(after=self.send, anchor="w", pady=self.px(5))
        else:
            self.approval.pack_forget()
        self.status.configure(text=lesson.note)
        self.counter.configure(text=f"Practice counter: {lesson.count}" if lesson.stage >= 3 else "")

    def escape(self, event=None):
        if self.stopped:
            self.close()
        else:
            self.lesson.order("stop")
            self.stopped = True
            self.render()
            self.status.configure(text="Stopped. Escape again closes practice. Restart tries again.")
        return "break"

    def tick(self):
        self.lesson.tick()
        if self.lesson.stage >= 3:
            self.counter.configure(text=f"Practice counter: {self.lesson.count}")
        self.tick_id = self.root.after(1000, self.tick)

    def poll(self):
        try:
            while True:
                order = self.inbox.get_nowait()
                if order is None:
                    self.close()
                    return
                self.order(order)
                if order == "skip":
                    return
        except queue.Empty:
            pass
        self.poll_id = self.root.after(40, self.poll)

    def close(self):
        for timer in (self.poll_id, self.tick_id):
            if timer is not None:
                self.root.after_cancel(timer)
        self.root.destroy()


def main():
    import tkinter as tk
    root = tk.Tk()
    window = Window(root)
    def incoming():
        for line in sys.stdin:
            try:
                order = json.loads(line)
            except ValueError:
                continue
            if order == "open" or order in ORDERS:
                window.inbox.put(order)
        window.inbox.put(None)
    threading.Thread(target=incoming, daemon=True).start()
    root.update()
    print("ready", flush=True)
    root.mainloop()


if __name__ == "__main__":
    main()
