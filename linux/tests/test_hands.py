import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import clipboard, hands  # noqa: E402
from terp.core import Halt, Rect, Trouble  # noqa: E402
from terp.hands import combo, keymap, uinput  # noqa: E402
from terp.hands.base import KeyHands  # noqa: E402

try:
    keymap.Keymap.named("us")
except Trouble:
    pytest.skip("no libxkbcommon", allow_module_level=True)


class Fake(KeyHands):
    def __init__(self, *layout, sure=True):
        super().__init__()
        self._map = keymap.Keymap.named(*layout or ("us",))
        self._map.sure = sure
        self.seen = []

    def _code(self, code, down): self.seen.append((code, down))
    def _move(self, x, y): self.seen.append(("to", round(x), round(y)))
    def _button(self, code, down): self.seen.append((hex(code), down))
    def _wheel(self, dx, dy): self.seen.append(("wheel", dx, dy))

    @property
    def pressed(self):
        out = [c for c, down in self.seen if down]
        assert sorted(c for c, d in self.seen if d) == sorted(c for c, d in self.seen if not d)     # all that went down came up
        self.seen.clear()
        return out


def test_layouts():
    us, de, fr, ru = (keymap.Keymap.named(x) for x in ("us", "de", "fr", "ru"))
    assert us.typed("a") == [(30, ())] and us.typed("A") == [(30, (42,))] and us.typed("ä") == []
    assert de.typed("z") == [(21, ())] and de.typed("@") == [(16, (100,))] and de.typed("ä") == [(40, ())]
    assert de.typed("ê") == [(41, ()), (18, ())] and de.typed("^") == [(41, ()), (57, ())]
    assert fr.code("a") == 16 and fr.typed("1") == [(2, (42,))]
    assert ru.typed("ж") == [(39, ())] and ru.code("c") == 46 and ru.code("ctrl") == 29 and ru.code("enter") == 28


def test_unsure():
    k = keymap.Keymap.named("us,fr")
    k.sure = False
    assert k.code("c") == 46
    with pytest.raises(Trouble, match="layout"):
        k.code("a")
    k.sure = True
    k.use(1)
    assert k.code("a") == 16


def test_keys():
    h = Fake()
    h.key("ctrl+shift+s")
    assert h.pressed == [29, 42, 31]
    h.key("ctrl+plus")
    assert h.pressed == [29, 42, 13]
    h.key("super")
    assert h.pressed == [125]
    h.type("Ab\nc\x1b")
    assert h.pressed == [42, 30, 48, 28, 46]
    h = Fake("fr")
    h.key("ctrl+a")
    assert h.pressed == [29, 16]


def test_paste_or_number(monkeypatch):
    lent = []
    monkeypatch.setattr(clipboard, "lend", lent.append)
    h = Fake()
    h.type("Grüße\nok")
    assert lent == ["Grüße"] and h.pressed == [29, 47, 28, 24, 37]
    h = Fake("us,ru", sure=False)
    h.type("ab")
    assert lent[1:] == ["ab"]

    def no(text):
        raise Trouble("no clipboard")
    monkeypatch.setattr(clipboard, "lend", no)
    h = Fake()
    h.type("aü")
    assert h.pressed == [30, 29, 42, 22, 33, 46, 57]         # ctrl+shift+u, f, c, space


def test_mouse_lets_go():
    h = Fake()
    h.place = lambda x, y: (x / 2, y / 2)
    h.click(100, 50, "right")
    assert h.seen == [("to", 49, 24), ("to", 50, 25), ("0x111", True), ("0x111", False)]
    h.seen.clear()
    n = [0]

    def check():
        n[0] += 1
        if n[0] > 12:
            raise Halt()
    h.check = check
    with pytest.raises(Halt):
        h.drag([(0, 0), (500, 500)], 3)
    assert h.seen[-1] == ("0x110", False)
    with pytest.raises(Trouble):
        Fake().click(1, 1, "sideways")
    with pytest.raises(Trouble):
        Fake().wheel(None, None, "inwards")


def test_uinput(monkeypatch, tmp_path):
    evdev = pytest.importorskip("evdev")
    calls, f = [], tmp_path / "uinput"
    f.touch()
    monkeypatch.setattr(uinput, "DEVICE", str(f))
    monkeypatch.setattr(uinput.fcntl, "ioctl", lambda fd, call, arg=0: calls.append((call, arg)))
    monkeypatch.setattr(uinput.time, "sleep", lambda s: None)
    h = uinput.UinputHands()
    assert h.here()
    h._map = keymap.Keymap.named("us")
    h.desktop = lambda: Rect(-1920, 0, 3840, 1080)
    h.key("a")
    h.move(0, 540)
    h.wheel(None, None, "down", 1)
    with pytest.raises(Trouble, match="outside"):
        h.move(5000, 1)
    raw, size = f.read_bytes(), 24
    e = evdev.ecodes
    got = [uinput.struct.unpack("@llHHi", raw[i:i + size])[2:] for i in range(0, len(raw), size)]
    # Both devices write into the same file here, each from its own start, so only the last ones are whole.
    assert (e.EV_REL, e.REL_WHEEL, -1) in got or (e.EV_ABS, e.ABS_X, 32776) in got
    assert (uinput.CREATE, 0) in calls and uinput.CREATE == 0x5501 and uinput.SETUP == 0x405c5503 and uinput.SET_KEY == 0x40045565 and uinput.ABS_SETUP == 0x401c5504
    h.close()
    monkeypatch.setattr(uinput, "DEVICE", str(tmp_path / "none"))
    assert not h.here()
    with pytest.raises(Trouble, match="uinput"):
        uinput.UinputHands().key("a")


def test_pick(monkeypatch):
    monkeypatch.setattr(hands, "ORDER", {"plain": (("terp.hands.nothing", "X"),)})
    h = hands.pick("gnome")
    assert h.name == "nobody"
    with pytest.raises(Trouble, match="portal"):
        h.click(1, 2)
    monkeypatch.setattr(hands, "ORDER", {"plain": (("terp.hands.nothing", "X"), ("terp.hands", "Nobody"))})
    assert hands.pick("what").name == "nobody"
    assert combo.parse("ctrl+a")


def test_settings_that_are_no_utf8(tmp_path, monkeypatch):
    from terp.hands import keymap
    (tmp_path / "kxkbrc").write_bytes(b"[Layout]\n# Tastatur f\xfcr Zuhause\nLayoutList=de\n")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert keymap._settings()[0] == "de"
    assert "f" in keymap._run("printf", r"f\374r")


# ---- the admission gate: what may leave while a word of the user is still being read ----
def _owner(job, pilot=None, halting=False, closing=False):
    from types import SimpleNamespace
    return SimpleNamespace(job=job, halting=halting, closing=closing, parts=SimpleNamespace(pilot=pilot))


def test_a_revoked_job_presses_nothing_but_releases_what_it_holds():
    from terp import dispatch
    admission, job = dispatch.Admission(), object()
    with dispatch.working(_owner(job), job, admission):
        h = Fake()
        admission.revoke(job)
        with pytest.raises(Halt):
            h.key("ctrl+s")
        assert h.seen == []                                     # nothing of the chord left
        with pytest.raises(Halt):
            h.click(10, 10)
        assert not any(str(e[0]).startswith("0x") for e in h.seen)      # the pointer may move, but no button goes down
    admission2, job2 = dispatch.Admission(), object()
    with dispatch.working(_owner(job2), job2, admission2):
        h2 = Fake()
        h2._hold(30)                                            # a key of the job is down
        assert (30, True) in h2.seen
        admission2.revoke(job2)
        h2._let_go()                                            # must not raise, and the release must leave
        assert (30, False) in h2.seen


def test_filling_goes_on_but_the_commit_waits():
    """Typing into the box is filling: it does not wait for unrelated words. The Enter after it does, and leaves once they are read."""
    import threading
    from terp import dispatch
    admission, job = dispatch.Admission(), object()
    owner = _owner(job)
    ticket = object()
    with dispatch.working(owner, job, admission):
        h = Fake()
        with admission._cond:
            admission.tickets.add(ticket)
        try:
            h.type("hi")                                        # filling may go on while the word is read
            assert h.pressed                                    # the keys of h and i went out and came up again
            went = []

            def enter():
                with dispatch.working(owner, job, admission):
                    try:
                        h.key("enter")
                        went.append("sent")
                    except Exception as e:
                        went.append(type(e).__name__)
            t = threading.Thread(target=enter)
            began = time.monotonic()
            t.start()
            time.sleep(.15)
            assert not went                                     # still waiting: the word is not read yet
            with admission._cond:
                admission.tickets.discard(ticket)
                admission._cond.notify_all()
            t.join(2)
            assert went == ["sent"] and time.monotonic() - began < 1.4
        finally:
            with admission._cond:
                admission.tickets.discard(ticket)


def test_a_word_that_stays_unread_turns_the_press_away(monkeypatch):
    """After the bounded wait the press counts as not sent: nothing of it left, and the error says so."""
    from terp import dispatch
    from terp.core import Unsent
    monkeypatch.setattr(dispatch, "WAIT", .2)
    admission, job = dispatch.Admission(), object()
    with admission._cond:
        admission.tickets.add(object())
    with dispatch.working(_owner(job), job, admission):
        h = Fake()
        with pytest.raises(Unsent, match="not sent"):
            h.key("ctrl+s")
        assert h.seen == []
        with pytest.raises(Unsent):
            h.click(5, 5)
        assert not any(str(e[0]).startswith("0x") for e in h.seen)


def test_typing_after_revocation_writes_nothing():
    from terp import dispatch
    admission, job = dispatch.Admission(), object()
    with dispatch.working(_owner(job), job, admission):
        h = Fake()
        admission.revoke(job)
        with pytest.raises(Halt):
            h.type("hello")
        assert h.seen == []


def test_without_a_job_nothing_changes():
    """No worker context: the gate is not there, as before."""
    h = Fake()
    h.key("ctrl+shift+s")
    assert h.pressed == [29, 42, 31]
    h.click(10, 10)
    assert ("0x110", True) in h.seen and ("0x110", False) in h.seen
