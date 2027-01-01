"""First the Windows side with real copying, on a clipboard that is not the user's, then everything else on a pretend one."""
import ctypes
import json
import time
import sys
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load, own_clipboard

own_clipboard()
a, host = load(__file__)
clipboard = a.module.clipboard


def copy_private(text):
    """The text and the mark on it in one go, as a password manager does it."""
    clipboard.held()
    for kind, raw in ((clipboard.SHY[0], bytes(4)), (clipboard.TEXT, text.encode("utf-16-le") + b"\0\0")):
        h = clipboard.k.GlobalAlloc(2, len(raw))
        ctypes.memmove(clipboard.k.GlobalLock(h), raw, len(raw))
        clipboard.k.GlobalUnlock(h)
        assert clipboard.u.SetClipboardData(kind, h)
    clipboard.u.CloseClipboard()


def windows():
    was = clipboard.turn()
    clipboard.put("Grüße 👋\nsecond line")
    assert clipboard.read() == "Grüße 👋\nsecond line" and clipboard.turn() != was
    end = time.time() + 10
    while "Grüße 👋\nsecond line" not in [x[1] for x in a.real.past]:
        assert time.time() < end, "it did not notice the copy"
        time.sleep(.05)
    copy_private("hunter2")
    clipboard.held()
    there = clipboard.data(clipboard.TEXT)
    clipboard.u.CloseClipboard()
    assert there.startswith("hunter2".encode("utf-16-le")) and clipboard.read() is None, "a private text was read"


for again in range(5):                          # another test may copy something at the same moment
    try:
        windows()
        break
    except (AssertionError, RuntimeError):
        if again == 4:
            raise
        time.sleep(1)
a.close()


class Pretend:
    text, turns = "", 0
    turn = lambda self: self.turns
    read = lambda self: None if self.text.startswith("private: ") else self.text

    def put(self, text):
        self.text, self.turns = text, self.turns + 1


a, host = load(__file__)
clipboard = a.module.clipboard = Pretend()


def fails(says, *what):
    try:
        a.serve(*what, None)
    except RuntimeError as e:
        assert says in str(e), e
    else:
        raise SystemExit(f"{what} should not have worked")


def copy(text):
    """Another program copies something, and the add-on has seen that it did."""
    clipboard.put(text)
    end = time.time() + 20
    while a.real.seen != clipboard.turns:
        assert time.time() < end, "it did not notice the copy"
        time.sleep(.02)


copy("https://example.com/pricing?plan=2")
copy("Invoice 4471 is due on Friday")
copy("Grüße 👋\nsecond line")
copy("private: hunter2")
past = [x[1] for x in a.real.past]
assert past == ["Grüße 👋\nsecond line", "Invoice 4471 is due on Friday", "https://example.com/pricing?plan=2"], past

found = a.serve(dict(do="clips", act="find"), None)
assert found.count("\n") == 2 and "1. " in found and "hunter2" not in found, found
assert "Invoice" in a.serve(dict(do="clips", act="take", n=2), None) and clipboard.read() == "Invoice 4471 is due on Friday"
a.serve(dict(do="clips", act="take", kind="link"), None)
assert clipboard.read() == "https://example.com/pricing?plan=2"
a.serve(dict(do="clips", act="take", kind="Links"), None)
assert clipboard.read() == "https://example.com/pricing?plan=2"
a.serve(dict(do="clips", act="take", words="the invoice"), None)
assert clipboard.read() == "Invoice 4471 is due on Friday"
fails("nothing like that", dict(act="take", kind="email"))
copy("the other thing")
a.serve(dict(do="clips", act="take", words="the invoice"), None)
assert clipboard.read() == "Invoice 4471 is due on Friday", "a text that only has 'the' in it was taken"
fails("nothing like that", dict(act="take", words="the contract"))
copy("x" * 300_000)
copy("x" * 300_000)
assert sum(x[1].startswith("xxx") for x in a.real.past) == 1, "a long copy was duplicated"
assert "Only its first" in a.serve(dict(do="clips", act="take", words="xxx"), None), "it was cut and nobody was told"
fails("no number 9", dict(act="take", n=9))
fails("no number two", dict(act="take", n="two"))
fails("no number True", dict(act="take", n=True))
fails("say which one", dict(act="take"))
fails("cannot save", dict(act="save"))

# kept ones: they survive a restart, and nothing is replaced or deleted without a yes
copy("1 Main Street")
a.serve(dict(do="clips", act="keep", name="Shipping address"), None)
assert not host.asked
copy("2 Side Road")
assert a.serve(dict(do="clips", act="keep", name="shipping address"), None) == "Left as it was."
assert a.serve(dict(do="clips", act="drop", name="address"), None) == "Still kept."
assert a.serve(dict(do="clips", act="clear"), None) == "Nothing was forgotten." and a.real.past
assert [x.split()[0] for x in host.asked] == ["Replace", "Delete", "Forget"], host.asked
again = type(a.real)(a.real.host)
assert again.kept == {"shipping address": "1 Main Street"} and "shipping address" in again.around()
again.close()
a.serve(dict(do="clips", act="take", name="address"), None)
assert clipboard.read() == "1 Main Street"
fails("which kept text", dict(act="take", name="   "))
fails("which kept text", dict(act="drop"))
fails("which kept text", dict(act="drop", name="   "))
copy("private: hunter3")
fails("marked as private", dict(act="keep", name="note"))
fails("password manager", dict(act="keep", name="bank password"))
host.yes = True
a.serve(dict(do="clips", act="drop", name="address"), None)
assert json.loads(a.real.file.read_text("utf-8")) == {}
a.serve(dict(do="clips", act="clear"), None)
assert not a.real.past and "since I started" in a.serve(dict(do="clips", act="find"), None)

assert a.quick("show me my clipboard history", None) and not a.quick("what did i copy", None)
print("ok")
