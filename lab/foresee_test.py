"""What an act has to do, worked out before it: a made-up editor that does it right, or wrong in ways that real ones did. No window, no model."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import foresee

TEXT = "flask==3.0.3\nrequests==2.31.0\npillow==11.3.0\n"


class Label:
    def __init__(self):
        self.CurrentName = "Ln 1, Col 1"


class Editor:
    """VS Code as far as the twin sees it: a title, and the line where it says where the cursor is."""

    def __init__(self, path):
        self.path, self.text, self.marked, self.at = path, path.read_text(), None, 0
        self.label, self.clip = Label(), "old words"
        self.body, self.rows = [dict(label="Ln 1, Col 1", el=self.label)], {}
        self.show()

    @property
    def title(self):
        return "\u25cf " * (self.text != self.path.read_text()) + f"{self.path.name} - shop - Visual Studio Code"

    def show(self):
        line, column = foresee.place(self.text, self.at)
        self.label.CurrentName = f"Ln {line}, Col {column}" + (f" ({len(self.text)} selected)" if self.marked else "")

    def do(self, step, joins=False, stale=False, writes=None):
        keys = step.get("keys")
        if step["do"] == "type":
            put = step["text"].replace("\n", " ") if joins else step["text"]
            self.text, self.at = (put, len(put)) if self.marked else (self.text[:self.at] + put + self.text[self.at:], self.at + len(put))
            self.marked = None
        elif keys == "ctrl+a":
            self.marked, self.at = True, len(self.text)
        elif keys == "ctrl+home":
            self.marked, self.at = None, 0
        elif keys == "ctrl+c" and not stale:
            self.clip = self.text
        elif keys == "ctrl+s":
            self.path.write_text(self.text, newline="\n")
        if writes:
            writes.write_text("somebody else")
        self.show()


def run(*steps, **last):
    """The steps one after the other, the last one with a fault. Gives what the twin said to each."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "requirements.txt"
        path.write_text(TEXT, newline="\n")
        (Path(folder) / "app.py").write_text("print(1)\n")
        window, out = Editor(path), []
        twin = foresee.Foresee([folder], lambda: window.clip)
        if "writes" in last:
            last["writes"] = Path(folder) / last["writes"]
        for n, step in enumerate(steps):
            twin.before(step, window, window.title)
            window.do(step, **(last if n == len(steps) - 1 else {}))
            out.append((twin.after() or ("",))[0])
        return out


key, typed = lambda k: dict(do="key", keys=k), lambda t: dict(do="type", text=t)
foresee.SETTLE, foresee.SLOW, foresee.STEADY = .05, .1, .02
new = TEXT.replace("2.31.0", "2.32.4")
for name, want, got in (
        ("a right job says nothing", ["", "", ""], lambda: run(key("ctrl+a"), typed(new), key("ctrl+s"))),
        ("lines that arrive as one", ["", "cursor"], lambda: run(key("ctrl+a"), typed(new), joins=True)),
        ("a copy that copied nothing", ["", "clipboard"], lambda: run(key("ctrl+a"), key("ctrl+c"), stale=True)),
        ("a right copy", ["", ""], lambda: run(key("ctrl+a"), key("ctrl+c"))),
        ("a file it has nothing to do with", ["", "elsewhere"], lambda: run(key("ctrl+home"), typed("# mine\n"), writes="app.py")),
        ("a new file nobody spoke of", ["", "elsewhere"], lambda: run(key("ctrl+home"), typed("# mine\n"), writes="stray.txt")),
        ("text at the start", ["", "", ""], lambda: run(key("ctrl+home"), typed("# mine\n"), key("ctrl+s")))):
    assert (said := got()) == want, f"{name}: {said}, not {want}"
    print("ok", name)

# the program shows the old line a moment longer, and the next step must not count from there
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "requirements.txt"
    path.write_text(TEXT, newline="\n")
    window = Editor(path)
    window.at = len(TEXT)
    window.show()
    twin = foresee.Foresee([folder])
    twin.before(key("ctrl+home"), window, window.title)
    window.at = 0                       # done, but not shown yet
    assert twin.after()[0] == "cursor", "an old line was taken for the new one"
print("ok an old line is waited for")

# an add-on wrote into the file in between: what stands there now is not known, so the save is not compared with an old text
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "requirements.txt"
    path.write_text(TEXT, newline="\n")
    window, twin = Editor(path), foresee.Foresee([folder])
    for step in (key("ctrl+home"), key("ctrl+s")):
        twin.before(step, window, window.title)
        window.do(step)
        assert not twin.after(), "a change by somebody else was taken for a fault"
        window.text = TEXT.replace("3.0.3", "3.1.0")
print("ok a change by somebody else is no fault")
