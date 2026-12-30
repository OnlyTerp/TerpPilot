"""A practice program the way classic Windows programs are made: a menu bar with shortcuts, a table of accelerators, a text box or a dialog. Says on its output what it was told to do.

    python lab/chords_desk.py editor | german | dialog | tk        "busy 3" on its input makes it hang for three seconds
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import ctypes as c, json, sys, threading, time
from ctypes import wintypes as w
KIND, out = sys.argv[1], lambda **d: print(json.dumps(d), flush=True)
u = c.WinDLL("user32"); todo = []


def tk():
    import tkinter
    r = tkinter.Tk(); r.title("Tk - Practice"); r.geometry("400x200+60+60"); t = tkinter.Text(r, undo=True); t.pack(); t.focus_force(); t.insert("1.0", "hello")
    for keys, what in (("<Control-s>", "Save"), ("<Control-N>", "New folder"), ("<Control-g>", "Go to")): r.bind(keys, lambda e, what=what: out(did=what))
    def tell(): out(text=t.get("1.0", "end-1c"), marked=len(t.tag_ranges("sel"))); r.after(40, tell)
    r.after(300, lambda: (out(ready=int(r.frame(), 16)), tell())); r.mainloop()


def classic():
    import win32con as k, win32gui as g
    texts = dict(editor=[("&File", ("&New\tCtrl+N", "&Save\tCtrl+S", "Save &As...\tCtrl+Shift+S", "&Open...\tCtrl+O", "De&lete note\tCtrl+D", "Slow &job\tCtrl+L", "E&xit\tAlt+F4")), ("&Edit", ("&Undo\tCtrl+Z", "Cl&ear history\tCtrl+K", "One\tCtrl+E", "Two\tCtrl+E")), ("F&ormat", ("&Bold\tCtrl+B",)), ("&View", ("&Refresh\tF5", "Zoom &in\tCtrl++"))],
                 german=[("&Datei", ("&Speichern\tStrg+S", "&Löschen\tStrg+D", "Speichern &unter\tStrg+Umschalt+S"))], dialog=[])[KIND]
    names, bar = {}, g.CreateMenu()
    for title, entries in texts:
        m = g.CreatePopupMenu(); g.AppendMenu(bar, 16, m, title)
        for e in entries: names[101 + len(names)] = e.partition("\t")[0].replace("&", ""); g.AppendMenu(m, 1 if "Save &As" in e else 0, 100 + len(names), e)
    names.update({201: "Go to", 202: "New folder", 203: "Quit"})
    def command(h, m, a, b):
        what = names.get(a & 0xFFFF) or (g.GetWindowText(b).replace("&", "") if a >> 16 == 0 and b else "")
        if what: out(did=what, way="key" if not b and a >> 16 else "menu")
        if what == "Open...": g.MessageBox(h, "Nothing to open.", "Practice", 0)
        if what == "Slow job": time.sleep(1.5); out(did="Slow job is over")
        return 0
    def app(h, m, a, b):
        what, _, n = todo.pop(0).partition(" ")
        if what == "busy": out(busy=1); time.sleep(float(n)); out(busy=0)
        return 0
    cl = g.WNDCLASS(); cl.lpszClassName, cl.hbrBackground, cl.lpfnWndProc = "PracticeEditor", 6, {k.WM_COMMAND: command, k.WM_APP: app, k.WM_CLOSE: lambda *a: (out(did="closed"), g.DestroyWindow(ROOT))[1] or 0, k.WM_DESTROY: lambda *a: g.PostQuitMessage(0) or 0}
    ROOT = g.CreateWindow(g.RegisterClass(cl), "Untitled - Practice", k.WS_OVERLAPPEDWINDOW | k.WS_VISIBLE, 80, 80, 520, 320, 0, bar if texts else 0, 0, None)
    child = lambda kind, text, style, *at: g.CreateWindow(kind, text, k.WS_CHILD | k.WS_VISIBLE | style, *at, ROOT, 0, 0, None)
    if KIND == "dialog":
        child("Static", "&Name:", 0, 10, 14, 60, 20); box = child("Edit", "hello", k.WS_BORDER | k.WS_TABSTOP, 80, 10, 200, 24)
        for i, t in enumerate(("&Save", "&Delete", "&One", "&Other")): child("Button", t, k.WS_TABSTOP, 10 + 100 * i, 60, 90, 28)
    else: box = child("Edit", "hello", k.ES_MULTILINE, 0, 0, 500, 250)
    g.SetFocus(box)
    class Key(c.Structure): _fields_ = [("held", c.c_ubyte), ("key", w.WORD), ("number", w.WORD)]
    number = lambda what: next((n for n, x in names.items() if x == what), 0); ctrl, shift = 9, 13
    table = [(ctrl, ord(l), number(t)) for l, t in zip("NSOLK", ("New", "Save", "Open...", "Slow job", "Clear history"))] + [(ctrl, ord("G"), 201), (shift, ord("N"), 202), (1, ord("Q"), 203), (1, 116, number("Refresh"))]
    u.CreateAcceleratorTableW.restype = w.HANDLE; u.TranslateAcceleratorW.argtypes = [w.HWND, w.HANDLE, c.c_void_p]
    keys, m = u.CreateAcceleratorTableW((Key * len(table))(*(Key(*x) for x in table)), len(table)), w.MSG()
    def listen():
        for line in sys.stdin: todo.append(line.strip()); u.PostMessageW(ROOT, k.WM_APP, 0, 0)
    threading.Thread(target=listen, daemon=True).start(); out(ready=ROOT, box=box)
    while u.GetMessageW(c.byref(m), 0, 0, 0) > 0:
        if not u.TranslateAcceleratorW(ROOT, keys, c.byref(m)): u.TranslateMessage(c.byref(m)); u.DispatchMessageW(c.byref(m))


tk() if KIND == "tk" else classic()
