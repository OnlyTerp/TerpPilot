"""Hands and eyes on a real X screen, for programs that run for themselves: python3 xhand.py :DISPLAY, one order a line, "ok" back.

    key ctrl+shift+s    type "text as JSON"    click X Y [left|middle|right] [times]    drag X Y X Y    wheel X Y N    focus TITLE    shot FILE"""
import ctypes as c, json, re, subprocess, sys, time

X, T = c.CDLL("libX11.so.6"), c.CDLL("libXtst.so.6"); P, U = c.c_void_p, c.c_ulong
X.XOpenDisplay.restype, X.XStringToKeysym.restype, X.XKeysymToKeycode.argtypes, X.XKeycodeToKeysym.restype, X.XKeycodeToKeysym.argtypes = P, U, [P, U], U, [P, c.c_ubyte, c.c_int]
X.XDefaultRootWindow.restype, X.XDefaultRootWindow.argtypes, X.XSync.argtypes, X.XRaiseWindow.argtypes, X.XSetInputFocus.argtypes = U, [P], [P, c.c_int], [P, U], [P, U, c.c_int, U]
X.XQueryTree.argtypes, X.XFetchName.argtypes = [P, U, c.POINTER(U), c.POINTER(U), c.POINTER(c.POINTER(U)), c.POINTER(c.c_uint)], [P, U, c.POINTER(c.c_char_p)]
T.XTestFakeKeyEvent.argtypes, T.XTestFakeButtonEvent.argtypes, T.XTestFakeMotionEvent.argtypes = [P, c.c_uint, c.c_int, U], [P, c.c_uint, c.c_int, U], [P, c.c_int, c.c_int, c.c_int, U]
NAMES = {"enter": "Return", "tab": "Tab", "escape": "Escape", "space": "space", "backspace": "BackSpace", "delete": "Delete", "up": "Up", "down": "Down", "left": "Left", "right": "Right", "pageup": "Prior", "pagedown": "Next", "home": "Home", "end": "End", "ctrl": "Control_L", "shift": "Shift_L", "alt": "Alt_L", "win": "Super_L", "plus": "plus", "minus": "minus"}
SIGNS = {" ": "space", "\n": "Return", "\t": "Tab", ".": "period", ",": "comma", "-": "minus", "_": "underscore", "/": "slash", ":": "colon", ";": "semicolon", "'": "apostrophe", '"': "quotedbl", "=": "equal", "+": "plus", "*": "asterisk", "(": "parenleft", ")": "parenright", "[": "bracketleft", "]": "bracketright", "!": "exclam", "?": "question", "#": "numbersign", "@": "at", "&": "ampersand", "%": "percent", "$": "dollar", "<": "less", ">": "greater", "`": "grave", "\\": "backslash", "|": "bar", "{": "braceleft", "}": "braceright", "~": "asciitilde", "^": "asciicircum"}
d = X.XOpenDisplay(sys.argv[1].encode()) or sys.exit("no display"); NEVER = c.CFUNCTYPE(c.c_int, P, P)(lambda *a: 0); X.XSetErrorHandler(NEVER)          # a window that is gone or not there yet is no reason to end
down = lambda k, on: (T.XTestFakeKeyEvent(d, k, on, 0), X.XSync(d, 0), time.sleep(.012))


def code(name):
    """(key, does it need shift)"""
    s = X.XStringToKeysym((NAMES.get(name) or SIGNS.get(name) or (name.upper() if re.fullmatch(r"f\d+", name) else name)).encode()); k = X.XKeysymToKeycode(d, s); return k, bool(k) and X.XKeycodeToKeysym(d, k, 0) != s


def press(name, held=()):
    k, more = code(name); held = [code(h)[0] for h in held] + ([code("shift")[0]] if more and "shift" not in held else [])
    if not k: return
    for h in held: down(h, 1)
    down(k, 1); down(k, 0)
    for h in held[::-1]: down(h, 0)


def windows(w=None):
    a, b, kids, n = U(), U(), c.POINTER(U)(), c.c_uint(); w = w or X.XDefaultRootWindow(d); X.XQueryTree(d, w, a, b, kids, n)
    for i in range(n.value):
        name = c.c_char_p(); X.XFetchName(d, kids[i], name); yield kids[i], (name.value or b"").decode("utf-8", "replace"); yield from windows(kids[i])


def to(x, y): T.XTestFakeMotionEvent(d, -1, int(x), int(y), 0); X.XSync(d, 0); time.sleep(.05)
def button(n, on): T.XTestFakeButtonEvent(d, n, on, 0); X.XSync(d, 0); time.sleep(.03)


for line in sys.stdin:
    what, _, rest = line.rstrip("\n").partition(" "); a = rest.split()
    if what == "key": *held, name = re.split(r"\+(?=.)", rest); press(name, held)
    elif what == "type": [press(x) for x in json.loads(rest)]
    elif what == "click": to(*a[:2]); n = dict(left=1, middle=2, right=3)[a[2] if a[2:] else "left"]; [(button(n, 1), button(n, 0)) for _ in range(int(a[3]) if a[3:] else 1)]
    elif what == "drag": to(*a[:2]); button(1, 1); [to(int(a[0]) + (int(a[2]) - int(a[0])) * i / 8, int(a[1]) + (int(a[3]) - int(a[1])) * i / 8) for i in range(1, 9)]; button(1, 0)
    elif what == "wheel": to(*a[:2]); [(button(4 if int(a[2]) > 0 else 5, 1), button(4 if int(a[2]) > 0 else 5, 0)) for _ in range(abs(int(a[2])))]
    elif what == "focus":
        w = next((w for w, n in windows() if rest.lower() in n.lower()), None)
        if w: X.XRaiseWindow(d, w); X.XSetInputFocus(d, w, 1, 0); X.XSync(d, 0)
    elif what == "shot": subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-i", sys.argv[1], "-frames:v", "1", rest], check=False)
    print("ok", flush=True)
