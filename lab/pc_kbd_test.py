"""Keyboards that are not American: a German, Polish, Russian or Hebrew one, two on one PC, Caps Lock on.

    python lab/pc_kbd_test.py          what Windows says of these keyboards is told by stand-ins. No key is pressed or taken, and nothing on this PC changes
"""
from here import LAB, ROOT
import ctypes, sys
from contextlib import contextmanager
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, chords, knobs, native, page, strokes
u, all_ = native.u, ctypes.windll.user32            # app.py takes its keys through the second
good = bad = 0
US, GERMAN, RUSSIAN, HEBREW, POLISH, CZECH, WAITS = 0x4090409, 0x4070407, 0x4190419, 0x40D040D, 0x4150415, 0x4050405, 0x7770777
INTL, LATVIAN, POLISH_US, KHMER, ARABIC = 0xFFFFFFFFF0010409, 0x4260426, 0x4150409, 0x4530453, 0x4010401
# Which key writes a character there: its number, + 0x100 with shift, + 0x600 with AltGr. As Windows' own VkKeyScanEx tells it
KEYS = {US: {",": 0xBC, ".": 0xBE, "/": 0xBF, "[": 0xDB, "#": 0x133, "@": 0x132}, GERMAN: {",": 0xBC, ".": 0xBE, "/": 0x137, "#": 0xBF, "[": 0x638, "@": 0x651, "\u00fc": 0xBA},
        RUSSIAN: {",": 0x1BF, ".": 0xBF, "/": 0x1DC, "\u0432": 0x44, "\u0431": 0xBC}, HEBREW: {",": 0xDE, ".": 0xBF, "/": 0x51}, ARABIC: {"{": 0x143, "~": 0x15A}}
LATIN = {US, GERMAN}
ALTGR = {POLISH: {"L": "\u0142"}, CZECH: {"L": "\u0141", "K": "\u0142", "J": "j", "H": "h"}, WAITS: {"K": -1},
         INTL: {"L": "\u00f8"}, LATVIAN: {"L": "\u013c", "K": "\u0137"}, POLISH_US: {"L": "\u0142"}, KHMER: {"L": "\u17b0", "K": "\u17ad", "J": "\u17ae"}}       # what ctrl+alt and the key write


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


@contextmanager
def instead(what, **fakes):
    was = {k: getattr(what, k) for k in fakes}
    try:
        for k, f in fakes.items(): setattr(what, k, f)
        yield
    finally:
        for k, f in was.items(): setattr(what, k, f)


def of(ch, keyboard): return KEYS[keyboard].get(ch, ord(ch.upper()) if ch.isascii() and ch.isalnum() and (keyboard in LATIN or ch.isdigit()) else -1)


def pressed(keys, there, here=US):
    """What a program is sent whose window has this keyboard, while TerpPilot itself has another."""
    sent = []; nothing = lambda *a: None
    with instead(u, VkKeyScanW=lambda ch: of(ch, here), VkKeyScanExW=lambda ch, k: of(ch, k), GetKeyboardLayout=lambda thread: there if thread == 77 else here, GetWindowThreadProcessId=lambda h, p: 77, IsWindow=lambda h: 1, IsWindowEnabled=lambda h: 1), \
         instead(chords, awake=lambda h: True, focus=nothing, only=nothing, says=nothing, meant=nothing, looks=lambda h: len(sent), strike=lambda h, held, code: sent.append((sorted(held), code))), \
         instead(chords.gaming, closed=nothing), instead(knobs, java=nothing):
        try: chords.press(Fake(at=dict(window_id=5)), keys)
        except ValueError as e: return str(e)
    return sent[0] if sent else None


def shortcuts():
    for keys, there, want, why in (("ctrl+/", GERMAN, (["ctrl", "shift"], 0x37), "the window's own keyboard counts: / is shift+7 on a German one"), ("ctrl+#", GERMAN, (["ctrl"], 0xBF), "and # is a key of its own"),
                                   ("ctrl+,", RUSSIAN, (["ctrl"], 0xBC), "Russian: ctrl+, is the key that programs call the comma, not shift and the slash"), ("ctrl+/", RUSSIAN, (["ctrl"], 0xBF), "Russian: ctrl+/"),
                                   ("ctrl+/", HEBREW, (["ctrl"], 0xBF), "Hebrew: / is on the Q, and ctrl+q would close the program"), ("ctrl+[", RUSSIAN, (["ctrl"], 0xDB), "Russian: a key for [ that writes no [")):
        got = pressed(keys, there, US if there == GERMAN else there); check(why, got == want, got)
    for keys, there, want in (("ctrl+c", RUSSIAN, (["ctrl"], 67)), ("ctrl+z", GERMAN, (["ctrl"], 90)), ("ctrl+1", HEBREW, (["ctrl"], 49)), ("ctrl+plus", RUSSIAN, (["ctrl"], 0xBB)), ("ctrl+/", US, (["ctrl"], 0xBF))):
        got = pressed(keys, there); check(f"{keys} as before", got == want, got)
    got = pressed("ctrl+@", GERMAN); check("ctrl+@ is still no ctrl+q", "no key" in str(got), got)
    got = pressed("ctrl+\u0432", RUSSIAN, RUSSIAN); check("a Russian letter is not a way around what is asked about ctrl+d", isinstance(got, str) and "key d" in got, got)
    for keys in ("ctrl+{", "alt+~"):
        got = pressed(keys, ARABIC, ARABIC); check(f"nor an Arabic {keys} one around its letter", isinstance(got, str) and "is on the key" in got, got)
    with instead(u, GetKeyboardLayout=lambda t: 0 if t else US): got = chords.number({"ctrl"}, "/", 5); check("a window that does not say its keyboard: the one here", got[1] == 0xBF, got)
    got = chords.read("Ctrl+Skift+S"), chords.read("Ctrl+Vaihto+S"); check("shift in Swedish, Danish, Norwegian and Finnish menus", got == ((frozenset({"ctrl", "shift"}), "s"),) * 2, got)
    check("and in the name of a button", knobs.bare(knobs.flat("Spara som Ctrl+Skift+S")) == "spara som", knobs.bare(knobs.flat("Spara som Ctrl+Skift+S")))


def anywhere():
    """Which key starts a call. Nothing is really taken: Windows is only pretended to."""
    def name(*have, taken=""):
        def layouts(n, out):
            for i, k in enumerate(have): out[i] = k
            return len(have)
        def writes(code, scan, down, out, size, flags, k):
            it = ALTGR.get(getattr(k, "value", k), {}).get(chr(code), 0) if down[17] and down[18] else 0
            if isinstance(it, str): out[0] = it
            return 1 if isinstance(it, str) else it
        with instead(all_, GetKeyboardLayoutList=layouts, ToUnicodeEx=writes, MapVirtualKeyExW=lambda *a: 38, RegisterHotKey=lambda h, i, how, code: chr(code) not in taken, GetMessageW=lambda *a: 0):
            return [app.hotkey(lambda: None, *keys)[-1:] for keys in (("L", "J"), ("K", "H"))]
    for have, want, why in (((US,), ["L", "K"], "American: as in the guide"), ((POLISH,), ["J", "K"], "Polish: AltGr+L stays the letter it is"), ((US, POLISH), ["J", "K"], "also when Polish is the second keyboard"),
                            ((WAITS,), ["L", "K"], "an accent is no letter of any language"), ((CZECH,), ["L", "K"], "Czech: the Polish letters there are not its own, so his keys stay"),
                            ((INTL,), ["L", "K"], "US-International: \u00f8 moves nobody's key"), ((LATVIAN,), ["J", "H"], "Latvian: \u013c and \u0137 are its own"), ((POLISH_US,), ["J", "K"], "a Polish keyboard under English"),
                            ((KHMER,), ["L", "H"], "Khmer: letters on all three, so the call stays at the first")):
        got = name(*have); check(why, got == want, got)
    got = name(POLISH, taken="J"); check("the other one belongs to another program: still a key", got == ["L", "K"], got)


def pages():
    p = page.Page.__new__(page.Page); p.at, p.stir, sent, states, typed = dict(window_id=5), lambda: None, [], [], []; p.chars = lambda text, *more: typed.append(text)
    def state(out): out[0x14] = 1; return 1
    with instead(u, AttachThreadInput=lambda *a: 1, GetKeyboardState=state, SetKeyboardState=lambda s: states.append(bytes(s)), GetWindowThreadProcessId=lambda h, x: 77, SendMessageTimeoutW=lambda h, m, a, *more: m and sent.append((m, a)) or 1):
        p.writes_in = lambda: False
        p.key("j"); check("Caps Lock is on: the page sees a small j", states[0][0x14] == 0 and sent[0] == (0x100, 74), (states[0][0x14], sent)); check("and Caps Lock is on afterwards", states[-1][0x14] == 1)
        sent.clear(); p.key("\u00fc"); check("\u00fc on a page is that letter, and not the key with its number", not sent and typed == ["\u00fc"], (sent, typed))
        sent.clear()
        try: p.chord("ctrl+\u00fc"); check("nor with ctrl", False, sent)
        except page.Stop: check("nor with ctrl", not sent, sent)


def board():
    """Excalidraw goes by the place of the key (event.code), which a browser takes from the scan code in the message."""
    pen, sent = strokes.Pen.__new__(strokes.Pen), []; pen.send = lambda messages, hold=(): sent.append((messages[0][1], messages[0][2] >> 16 & 0xFF))
    with instead(u, MapVirtualKeyW=lambda code, how: {0xBB: 27, 0xBD: 53, 0xDB: 12, 0x30: 11}[code]):           # as a German keyboard has them
        for key in ("plus", "minus", "back", "0"): pen.key(key, ("ctrl",))
    check("bigger, smaller and to the back on a German keyboard", sent[:3] == [(0xBB, 13), (0xBD, 12), (0xDB, 26)], sent); check("any other key is where it is", sent[3] == (0x30, 11), sent)


shortcuts(); anywhere(); pages(); board()
print(f"{good}/{good + bad}"); sys.exit(bad > 0)
