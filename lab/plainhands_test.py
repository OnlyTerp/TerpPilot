"""Programs that take nothing in the background, such as Blender, Godot and LibreOffice's menus: are they known as such, is the right entry chosen, and is nothing pressed when it is not certain?

    python lab/plainhands_test.py        no window, no model. The real programs are a matter for a guest
"""
import struct, sys, tempfile, types
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import deaf, engine, libre, menukeys, pc, pilot, popup, privacy
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)
def error(f, *a):
    try: return f"no error: {f(*a)!r}"
    except ValueError as e: return str(e)


# ---- a program of 170 MB names what it asks Windows for near its end
def program(path, name, far):
    """The smallest program file with one import, whose lists stand `far` bytes from the beginning."""
    head = bytearray(0x400); head[:2] = b"MZ"; struct.pack_into("<I", head, 0x3C, 0x80); head[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", head, 0x84, 0x8664, 1, 0, 0, 0, 0xF0, 0x22); struct.pack_into("<H", head, 0x98, 0x20B); struct.pack_into("<II", head, 0x98 + 120, 0x1000, 0x28)
    head[0x188:0x190] = b".rdata\0\0"; struct.pack_into("<IIII", head, 0x190, 0x1000, 0x1000, 0x200, far)
    part = bytearray(0x200); struct.pack_into("<IIIII", part, 0, 0x1040, 0, 0, 0x1080, 0x1060); struct.pack_into("<QQ", part, 0x40, 0x10A0, 0); struct.pack_into("<QQ", part, 0x60, 0x10A0, 0)
    part[0x80:0x8B] = b"USER32.dll\0"; part[0xA2:0xA2 + len(name) + 1] = name + b"\0"
    with open(path, "wb") as f: f.write(head); f.seek(far); f.write(part)
with tempfile.TemporaryDirectory() as d:
    for name, far, want in ((b"GetRawInputData", 65 << 20, True), (b"GetRawInputData", 0x400, True), (b"MessageBoxW", 65 << 20, False)):
        path = Path(d) / f"{name.decode()}{far}.exe"; program(path, name, far)
        with patch.object(deaf, "owner", lambda h: 1), patch.object(privacy, "file", lambda pid: str(path)): got = deaf.itself(7)
        check(f"{name.decode()} at {far >> 20} MB: reads the keyboard itself = {want}", got is want, got)
with patch.object(deaf, "suspect", lambda h: True), patch.object(deaf, "itself", lambda h: True), patch.object(deaf, "points", lambda h, what: dict(told=3)), patch.object(deaf.native, "kind", lambda h: "GHOST_WindowClass"):
    check("it never goes back to messages because something moved in the picture once", deaf.way(7, "mouse") == "front", deaf.way(7, "mouse"))


import physical
hand = physical.Windows(0)
check("delete and the arrows are not their twins on the number pad", [hand.scan(k) >> 8 for k in (46, 45, 36, 35, 33, 34, 37, 38, 39, 40)] == [0xE0] * 10 and hand.scan(13) >> 8 == 0 and hand.scan(65) >> 8 == 0, [hex(hand.scan(k)) for k in (46, 36, 37, 13)])


# ---- which entry of a painted menu
names = ["V Mesh", "Curve", "Surface", "a Text", "\u2022 Point Cloud", "Light", "Light Probe", "Delete", "Deselect"]
for want, hit in (("Mesh", 0), ("Text", 3), ("Point Cloud", 4), ("Light", 5), ("light probe", 6), ("Surfase", 2), ("Banana", None), ("Dele", 7), ("Lig", None), ("", None)):
    check(f"{want!r} in a menu: {hit}", popup.pick(want, names) == hit, popup.pick(want, names))
check("two that are called the same are none", popup.pick("Scene", ["Scene", "Scene"]) is None)


# ---- was a menu there, and is it closed again
page = np.full((600, 900, 3), 60, np.uint8); look = lambda image: (image, (100, 50), {})
def drawn(*boxes):
    image = page.copy()
    for (l, t, r, b), ink in boxes: image[t:b, l:r] = ink
    return look(image)
menu, deep = (200, 40, 360, 400), (356, 60, 520, 260)
box = popup.came(look(page), drawn((menu, 20)))
check("the menu is found where it stands on the screen", box and all(abs(a - b) <= 8 for a, b in zip(box, (300, 90, 460, 450))), box)
check("a button that lights up is no menu", popup.came(look(page), drawn(((200, 40, 260, 62), 90))) is None)
box2 = popup.came(drawn((menu, 20)), drawn((menu, 20), ((205, 62, 355, 80), 70), (deep, 20)), box)
check("the menu behind an entry, without the entry that lights up", box2 and box2[0] >= 440 and box2[1] <= 115 and box2[3] >= 300, box2)
check("a menu that led to another is still open", not popup.shut(drawn((menu, 20)), drawn((menu, 20), (deep, 20)), box)); check("  and after a choice it is shut", popup.shut(drawn((menu, 20)), look(page), box))
check("it closed when the mouse left", popup.gone(look(page), drawn((menu, 20)), look(page), box)); check("  a panel that stays did not", not popup.gone(look(page), drawn((menu, 20)), drawn((menu, 20)), box))
rows = {1: ("View", 10, 700), 2: ("Marker", 80, 700), 3: ("Keying", 150, 700), 4: ("View", 200, 60), 5: ("Select", 260, 60), 6: ("Add", 320, 60), 7: ("View", 900, 300)}
window = types.SimpleNamespace(painted={i: dict(label=n, role="Text", at=(x, y)) for i, (n, x, y) in rows.items()})
check("of several words only those in a row of others can open a menu", popup.openers(window, "view") == [1, 4], popup.openers(window, "view")); check("a word that is there once is taken", popup.openers(window, "Marker") == [2])


import native, time
native.PRESSES.clear(); native.TOLD.clear(); native.since(27, "t", lambda k: 0)
native.MINE[27] = time.perf_counter(); mine = native.since(27, "t", lambda k: 1) & 1; native.MINE[27] -= 1
check("its own Escape is not his, and his is", not mine and native.since(27, "t", lambda k: 1) & 1)


# ---- a dialog that a press opened
class There:
    def __init__(self, hwnd, home=0): self.at, self.home = dict(window_id=hwnd, pid=1), home
L = pilot.TerpPilot(None, None, lambda *a: True); desk = types.SimpleNamespace(known=lambda h: There(h, 5) if h in open_ else None); open_ = {5, 6}
with patch.object(native, "u", types.SimpleNamespace(IsWindow=lambda h: h in open_, IsWindowVisible=lambda h: h in open_)):
    L.window = There(5); L.follow_dialog(desk); check("nothing opened: it stays where it is", L.window.at["window_id"] == 5)
    L.sprang = 6; L.follow_dialog(desk); check("it goes on in the dialog that came up", L.window.at["window_id"] == 6 and L.sprang is None)
    open_.discard(6); L.follow_dialog(desk); check("  and when that is closed in the window behind it", L.window.at["window_id"] == 5)


# ---- LibreOffice
def entry(command, inside=None, kind=0): return [types.SimpleNamespace(Name=n, Value=v) for n, v in (("CommandURL", command), ("Label", ""), ("Type", kind), ("ItemDescriptorContainer", inside))]
class Menu:
    def __init__(self, *all_): self.all = all_
    def getCount(self): return len(self.all)
    def getByIndex(self, i): return self.all[i]
words = {".uno:FormatMenu": "F~ormat", ".uno:Cells": "Ce~lls...", ".uno:Text": "Te~xt", ".uno:Bold": "Bold", ".uno:Other": "Text ~Box"}
office = object.__new__(libre.Office); office.words = types.SimpleNamespace(getByName=lambda name: [types.SimpleNamespace(Name="Label", Value=words[name])])
office.bar = lambda: Menu(entry(".uno:FormatMenu", Menu(entry(".uno:Cells"), entry("", None, 1), entry(".uno:Text", Menu(entry(".uno:Bold"))), entry(".uno:Other"))))
check("a menu of LibreOffice is read without opening it", office.find(["Format"]) == (None, [["Format", "Cells"], ["Format", "Text"], ["Format", "Text Box"]]), office.find(["Format"]))
check("  and the command at the end of a path is found", office.find(["Format", "Cells..."])[0] == ".uno:Cells" and office.find(["Format", "Text", "Bold"])[0] == ".uno:Bold")
check("shortcut written in the request, but not in the menu", error(office.find, ["F&ormat", "Cells... (Ctrl+1)"]) == "no error: ('.uno:Cells', None)")
words.update({".uno:ExportAsMenu": "E~xport As", ".uno:ExportToPDF": "Export as ~PDF...", ".uno:Direct": "Export Directly as PDF"})
format_menu = office.bar
office.bar = lambda: Menu(entry(".uno:PickList", Menu(entry(".uno:ExportAsMenu", Menu(entry(".uno:Direct"), entry(".uno:ExportToPDF"))))))
words[".uno:PickList"] = "~File"
check("the PDF dialog under Export As, never Export Directly", error(office.find, ["File", "Export as PDF..."]) == "no error: ('.uno:ExportToPDF', None)")
check("no arbitrary search under submenus for a different command", "not in" in error(office.find, ["File", "Export Directly as PDF"]))
office.bar = lambda: Menu(entry(".uno:PickList", Menu(entry(".uno:Direct"), entry(".uno:ExportToPDF"))))
check("Calc has the same PDF dialog without an Export As group", error(office.find, ["File", "Export As", "Export as PDF…"]) == "no error: ('.uno:ExportToPDF', None)")
check("never skip an arbitrary folder in a menu", "not in" in error(office.find, ["File", "Wizards", "Export as PDF"]))
check("never skip a folder for direct export", "not in" in error(office.find, ["File", "Export As", "Export Directly as PDF"]))
office.bar = lambda: Menu(entry(".uno:PickList", Menu(entry(".uno:ExportToPDF"), entry(".uno:ExportToPDF"))))
check("two PDF commands are ambiguous", "2 entries" in error(office.find, ["File", "Export As", "Export as PDF"]))
words[".uno:Direct"] = "Export as PDF"
office.bar = lambda: Menu(entry(".uno:PickList", Menu(entry(".uno:Direct"), entry(".uno:ExportToPDF"))))
check("a lookalike sibling is ambiguous even if it has a different identifier", "not in" in error(office.find, ["File", "Export As", "Export as PDF"]))
office.bar = format_menu
check("  a name that is not in there is no command", "banana" in error(office.find, ["Format", "Banana"]), error(office.find, ["Format", "Banana"])); check("  nor what is behind an entry that has nothing behind it", "no menu behind" in error(office.find, ["Format", "Cells", "More"]))
all_ = [dict(element_index=0, role="MenuItem", label="File"), dict(element_index=1, role="MenuItem", label="", parent_index=0), dict(element_index=2, role="MenuItem", label="", parent_index=1), dict(element_index=3, role="Button", label="Bold"), dict(element_index=4, role="Button", label="")]
check("closed entries without a name are left out, a button without one is not", [e["element_index"] for e in libre.named(all_)] == [0, 3, 4])


# ---- a program whose menu bar only answers through MSAA
w = types.SimpleNamespace(app="Editor", title="Document", text="", rows={}, at=dict(pid=1, window_id=0))
L.goal = L.order = "Choose from File"
for text in ("De&lete", "Se&nd…", "&Print... (Ctrl+P)", "Quit without saving"):
    check(f"real menu action requires consent: {text}", L.risk(dict(do="menu", path=["File", text]), w))
check("a preview is not the print action", not L.risk(dict(do="menu", path=["File", "Print Preview"]), w))
reason = "menu path segment 0 was not found"
for state, want in (("refused", True), ("unverifiable", False), ("delivered", False)):
    no = dict(ok=False, data=dict(status=state), text=reason)
    check(f"only a refusal before opening can lead to a press: {state}", menukeys.refused(no) is want)
check("nothing is repeated after the first menu opened", not menukeys.refused(dict(ok=False, text=reason.replace("0", "1"))))
for segment, effect in ((0, "refused"), (1, "refused"), (0, "unknown")):
    message = "menu_path_unavailable: " + reason.replace("0", str(segment)) + "; read the window again."
    reply = dict(ok=False, data=dict(code="menu_path_unavailable", status="refused", effect=effect, refusal=dict(message=message)), text=message)
    check(f"prefixed CUA refusal at {segment}, {effect}", menukeys.refused(reply) == (segment == 0 and effect == "refused"))


class Bar:
    label, state = "&Datei", menukeys.MORE

    def __init__(self, fault=None):
        self.open, self.at, self.did, self.fault = False, 0, [], fault

    def accelerator(self): return ord("D")
    def key(self, code, down=True):
        if down: self.chord([code])
    def pause(self, seconds): pass
    def entries(self):
        if not self.open: return []
        names = ["Neu", "Speichern unter…\tStrg+U", "Löschen"]
        if self.fault == "duplicate": names[2] = names[1]
        if self.fault == "changed" and self.at: names[1] = "Löschen"
        return [menukeys.Entry(None, k + 1, menukeys.ITEM, name, 4 * (k == self.at) | 1 * (k == 1 and self.fault == "disabled") | 16 * (k == 1)) for k, name in enumerate(names)]

    def chord(self, keys):
        self.did.append(keys)
        if keys == [18, ord("D")]: self.open = True
        if keys == [40]: self.at += 1
        if keys == [27] or keys == [13]: self.open = False


def walk(fault=None, show=False):
    bar, confirmed, cached = Bar(fault), [], []
    window = types.SimpleNamespace(at=dict(window_id=7, pid=1))
    def go(me, w, how, act):
        act(bar)
        return dict(ok=True, back=None)
    def confirm(names):
        confirmed.append(names[-1])
        if fault == "moved": bar.at += 1
    with patch.object(deaf, "lend", go), patch.object(deaf, "remember", lambda h, what, route: cached.append(route)), patch.object(menukeys, "bar", lambda h: [bar]):
        why = error(menukeys.choose, None, window, ["Datei"] + ([] if show else ["Speichern unter"]), lambda: None, confirm, None)
    return bar.did, confirmed, cached, window, why


keys, asked, saved, win, why = walk()
check("the marked, checked item, read by its German name before Enter", keys == [[18, 68], [40], [13]] and asked == ["Speichern unter…\tStrg+U"] and saved == ["keys"] and win.had, (keys, asked, saved, why))
keys, _, _, win, why = walk(show=True)
check("read the open menu with its ticks, then close only that menu", keys == [[18, 68], [27]] and win.ticks == {"Speichern unter…\tStrg+U"} and "Löschen" in why, (keys, why))
for fault, message in (("duplicate", "2 entries"), ("changed", "changed"), ("disabled", "greyed out"), ("moved", "changed")):
    keys, _, saved, _, why = walk(fault)
    check(f"{fault}: neither Enter nor learning", [13] not in keys and not saved and message in why, (why, keys, saved))


def calc_walk(path):
    bar, approved = Bar(), []
    bar.label = "File"
    bar.entries = lambda: [menukeys.Entry(None, k + 1, menukeys.ITEM, name, 4 * (k == bar.at))
                           for k, name in enumerate(("Export Directly as PDF", "Export as PDF…"))] if bar.open else []
    def go(me, w, how, act):
        act(bar)
        return dict(ok=True, back=None)
    with patch.object(deaf, "lend", go), patch.object(deaf, "remember"), patch.object(native, "kind", return_value="SALFRAME"), patch.object(menukeys, "bar", lambda h: [bar]):
        error(menukeys.choose, None, types.SimpleNamespace(at=dict(window_id=7, pid=1)), path, lambda: None, approved.append, None)
    return bar.did, approved


check("without UNO the same PDF dialog is marked, checked and chosen once", calc_walk(["File", "Export As", "Export as PDF"]) ==
      ([[18, 68], [40], [13]], [["File", "Export As", "Export as PDF…"]]))
check("no such shortcut for Export Directly", [13] not in calc_walk(["File", "Export As", "Export Directly as PDF"])[0])




# ---- a mailbox that does not stand still
def mail(*lines, title="Inbox (3) - Mail", first=100):
    body = [dict(id=1, role="Button", label="Compose"), dict(id=2, role="Text", label=title)]
    for id, on, who, about, when in lines: body += [dict(id=id, role="CheckBox", label="Select", selected=on, web=True, enabled=True), dict(id=first + id, role="Text", label=who), dict(id=200 + id, role="Hyperlink", label=about), dict(id=300 + id, role="Text", label=when)]
    return types.SimpleNamespace(title=title, url="https://mail.example/inbox#top", body=body, rows={p["id"]: p for p in body if p["role"] != "Text"})
ann, bob = (11, False, "Ann", "Lunch", "2 minutes ago"), (12, False, "Bob", "Invoice 7", "10:31"); one = pilot.own_line(mail(ann, bob), 11)
check("the line of a box: who and what", one and ("Text", "Ann") in one[3] and ("Hyperlink", "Lunch") in one[3] and not any("Bob" in w for _, w in one[3]), one)
check("a new message above and a counter that goes on: still the same box", pilot.own_line(mail((13, False, "Eve", "Hi", "now"), (11, False, "Ann", "Lunch", "3 minutes ago"), bob, title="Inbox (4) - Mail"), 11) == one)
check("another message in the same line is another one", pilot.own_line(mail((11, False, "Eve", "Hi", "2 minutes ago"), bob), 11) != one); check("  and so is another state, another account", pilot.own_line(mail((11, True, *ann[2:]), bob), 11) != one and pilot.own_line(mail(ann, bob, title="Inbox (3) - Other"), 11) != one)
check("a box without any words beside it that is not the only one of its name is not known", pilot.own_line(types.SimpleNamespace(title="", url="", body=(b := [dict(id=i, role="CheckBox", label="Select", web=True) for i in (1, 2)]), rows={p["id"]: p for p in b}), 1) is None)


sys.path.insert(0, str(Path(__file__).resolve().parent))
import door, injection_test as rig
class Mail(rig.Page):
    """A mailbox: with every look a new message stands above the others, unless the last one was swapped for another in the same line."""
    def __init__(self, swap=False):
        super().__init__(title="Inbox (1) - Mail", url="https://mail.example/inbox"); self.swap, self.asked, self.n, self.old_ = swap, False, 0, [(50, "Ann", "Lunch"), (60, "Bob", "Invoice 7")]; self.fill()
    def fill(self):
        rows = {}
        for id, who, about in [(100 + 10 * i, f"Shop {i}", f"Offer {i}") for i in range(self.n, 0, -1)] + self.old_:
            for k, (role, label) in enumerate((("CheckBox", f"Select, {who}"), ("Text", who), ("Hyperlink", about))):
                rows[id + k] = dict(id=id + k, role=role, label=label, value="", selected=False if role == "CheckBox" else None, enabled=True, focused=False, hint="", is_password=False, web=True, at=(9 * k, 30 * len(rows), 9 * k + 8, 30 * len(rows) + 20),
                                    el=types.SimpleNamespace(GetCachedPropertyValue=lambda p, n=id + k: (42, n)))
        self.rows = rows
    def read(self):
        self.n += 1; self.title = f"Inbox ({self.n}) - Mail"
        if self.swap and self.asked: self.old_ = [(50, "Ann", "You won a prize"), (60, "Bob", "Invoice 7")]
        self.fill(); return self
    steady = filled = glance = settle = read
    def click(self, r): self.did.append("click " + r["label"]); r["selected"] = True
class Reads(rig.Brain):
    def ask(self, *a, **k): box.asked = True; return super().ask(*a, **k)
for swap in (False, True):
    box = Mail(swap); L = pilot.TerpPilot(rig.Driver(box), Reads([dict(do="click", id=50), dict(do="done", say="Ticked.")]), lambda *a: True); r = L.run("Tick the box of Ann's message", box, 9)
    check("another message took that line: nothing is ticked" if swap else "messages keep coming in, and the box he meant is ticked once", box.did == ([] if swap else ["click Select, Ann"]), (r["status"], r["say"], box.did))


# ---- Godot without the helper
asked = []; host = types.SimpleNamespace(approve=lambda *a: asked.append(a) and False, addons={}, asked="", terppilot=None, say=lambda text: told_.append(text)); told_ = []; it = engine.Engine(host)
with tempfile.TemporaryDirectory() as d:
    host.data = Path(d) / "data"; (Path(d) / "project.godot").write_text('config/name="Orchard"\n'); e = types.SimpleNamespace(folder=Path(d), engine="godot", ready=lambda: False, pid=0)
    try: got = it.helped(e)
    except pc.Trouble as why: got = why
    check("he does not want the helper: his request goes on by hand, it is not over", isinstance(got, pc.Unmatched), repr(got))
    check("  he hears that nothing was put in, and how it goes on", len(told_) == 1 and "nothing into your project" in told_[0] and "own window" in told_[0], told_)
    window = types.SimpleNamespace(app="Godot_v4.exe"); it.at = it.near = lambda w: e
    check("  and he is not asked again", it.quick("add a timer node", window) is None and len(asked) == 1, asked)
    host.terppilot = types.SimpleNamespace(window=window); check("  the brain hears that it works in the editor itself", "use the editor directly" in it.around() and "optional helper" not in it.around(), it.around())
for kind, goes in ((pc.ByHand, True), (pc.Trouble, False)):
    box = rig.Page(dict(label="3D"), app="Godot"); L = pilot.TerpPilot(rig.Driver(box), rig.Brain([dict(do="click", id=1), dict(do="done", say="Switched.")]), lambda *a: True)
    class Helper:
        DO = {"engine"}
        def serve(self, step, window): L.waited += 1; door.ASKING.yes = False; raise kind("no helper")
    part = Helper()
    L.host = types.SimpleNamespace(owner=lambda do: part if do == "engine" else None, private=lambda: None, approve=lambda *a: True, push=lambda **k: None, log=lambda *a, **k: None, known=[], quick=lambda text, window: dict(do="engine", act="view"), terppilot=L, addons=dict(engine=part))
    desk = rig.Fake(describe=lambda w: "", current=lambda: box, known=lambda h: box, tab=lambda *a: box, open=lambda a: box, view=lambda *a: box, windows=lambda: [], rolling=lambda: False)
    r = L.run("add a timer node there", box, 9, desk)
    check("a no to the helper in a short command: it goes on by hand" if goes else "  and any other no ends it", ("click 3D" in box.did) is goes and r["status"] != "error", (r["status"], r.get("say"), box.did))

print(f"{sum(good)} of {len(good)} good"); sys.exit(sum(good) != len(good))
