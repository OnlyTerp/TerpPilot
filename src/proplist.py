"""The list of properties beside a scene, a form or a design: Material on the left, Concrete on the right.

What the driver tells of such a window has the tree and the buttons, but no properties, or their names and values as unrelated lines. Two kinds of list say more when they
are asked in their own way: the PropertyGrid of .NET programs (Visual Studio's designer, many level editors and tools) through the older accessibility, and trees with two
columns in Qt programs (Roblox Studio is one). A list that is read here can also be written, one property at a time, and each is read back.
Not shown on a real Roblox Studio: only on lists of both kinds made for the test.
"""
import ctypes as c
import json
import re
import threading
import time

import knobs
import native
import pc
import privacy

HEADS = re.compile(r"(?i)propert|inspector|attribut|eigenschaft|propiedad|propri[eé]")
MOST, ROOM = 160, 7000
ON, OFF = ("true", "on", "yes", "checked", "1"), ("false", "off", "no", "unchecked", "0")


class Row:
    """One property. put: writes a value, or nothing when the list does not let it be changed."""
    def __init__(self, group, name, value, put=None):
        self.group, self.name, self.value, self.put = group, name, value, put


def flat(name):
    return re.sub(r"[\W_]+", "", str(name)).casefold()


def grid(hwnd):
    """The rows of a PropertyGrid. Each property is a row (28) in a table (24); a heading can be opened (0x600) and has no value."""
    import page
    try:
        top = page.old_way(hwnd)
        if top.accRole(0) != 24 or not 0 < (n := top.accChildCount) <= 2000:
            return []
        out, group = [], ""
        for i in range(1, min(n, MOST) + 1):
            kid = top.accChild(i)
            kid = kid and kid.QueryInterface(page.U.IAccessible)
            if not kid or kid.accRole(0) != 28:
                return []
            name, value, state = kid.accName(0) or "", kid.accValue(0), kid.accState(0) or 0
            if not value and state & 0x600:
                group = name
            elif name:
                out.append(Row(group, name, str(value or ""), None if state & 0x40 else lambda text, kid=kid: put_grid(hwnd, kid, text)))
        return out if len(out) > 1 else []
    except (page.comtypes.COMError, OSError, AttributeError, TypeError, ValueError):
        return []


def put_grid(hwnd, kid, text):
    """As a person does it: the row, its box, enter. Setting the row's value changes the object too, but then the program itself never hears of it, and saves and draws the old one."""
    kid.accSelect(3, 0)                         # focus and selection
    boxes = [h for h in knobs.children(hwnd) if ".EDIT." in native.kind(h).upper() and native.u.IsWindowVisible(native.w.HWND(h))]
    if len(boxes) != 1 or not kid.accState(0) & 6:
        raise pc.Unmatched("I could not get to the box of that property. Click its row and type there")
    box = native.w.HWND(boxes[0])
    native.send(boxes[0], 0xB1, 0, -1)
    words = c.create_unicode_buffer(text)
    native.send(boxes[0], 0xC2, 1, c.addressof(words))              # in place of all that is marked
    for message, more in ((0x100, 0x1C0001), (0x102, 0x1C0001), (0x101, 0xC01C0001)):
        native.u.PostMessageW(box, message, native.w.WPARAM(13), native.w.LPARAM(more))


def qt(hwnd):
    """Trees with two columns under a heading that says properties. Qt gives a name and its value as two items on one line."""
    import page
    a, out = page.client(), []
    try:
        root = a.ElementFromHandle(hwnd)
        want = a.CreateCacheRequest()
        for x in (30001, 30005, 30003, 30010, 30086):          # where, name, kind, enabled, toggle state
            want.AddProperty(x)
        trees = root.FindAll(4, a.CreateOrCondition(a.CreatePropertyCondition(30003, 50023), a.CreatePropertyCondition(30003, 50036)))
        for tree in map(trees.GetElement, range(min(trees.Length, 12))):
            heads = tree.FindAll(4, a.CreateOrCondition(a.CreatePropertyCondition(30003, 50034), a.CreatePropertyCondition(30003, 50035)))
            named = " ".join((heads.GetElement(i).CurrentName or "") for i in range(min(heads.Length, 4)))
            up = tree
            for _ in range(6):
                if HEADS.search(named) or not up:
                    break
                named, up = named + " " + (up.CurrentName or ""), a.RawViewWalker.GetParentElement(up)
                if up and a.CompareElements(up, root):
                    break
            if not HEADS.search(named):
                continue
            cells = tree.FindAllBuildCache(4, a.CreateOrCondition(a.CreatePropertyCondition(30003, 50024), a.CreatePropertyCondition(30003, 50029)), want)
            lines = {}
            for e in map(cells.GetElement, range(min(cells.Length, 3 * MOST))):
                r = e.CachedBoundingRectangle
                if r.right > r.left:
                    lines.setdefault(r.top, []).append((r.left, e))
            group, mine = "", []
            for _, line in sorted(lines.items()):
                line.sort(key=lambda x: x[0])
                if len(line) == 1:
                    group = line[0][1].CachedName or group
                    continue
                if len(line) != 2:
                    mine = []
                    break
                name, cell = line[0][1].CachedName or "", line[1][1]
                value, tick = cell.CachedName or "", None
                if not value:
                    toggle = pattern(cell, 10015, page.U.IUIAutomationTogglePattern)
                    tick = toggle and toggle.CurrentToggleState
                    value = "" if tick is None else "True" if tick == 1 else "False" if tick == 0 else "mixed"
                if name and value:
                    mine.append(Row(group, name, value, lambda text, cell=cell: put_qt(hwnd, cell, text)))
                elif name:
                    group = name
            out += mine
    except (page.comtypes.COMError, OSError, AttributeError, ValueError):
        return []
    return out[:MOST] if len(out) > 1 else []


def pattern(el, number, kind):
    import page
    try:
        got = el.GetCurrentPattern(number)
        return got.QueryInterface(kind) if got else None
    except (page.comtypes.COMError, ValueError):
        return None


def put_qt(hwnd, cell, text):
    import page
    toggle = pattern(cell, 10015, page.U.IUIAutomationTogglePattern)
    if toggle and not cell.CurrentName:
        if flat(text) not in ON + OFF:
            raise pc.Trouble("that one is only on or off")
        if (toggle.CurrentToggleState == 1) != (flat(text) in ON):
            toggle.Toggle()
            if (toggle.CurrentToggleState == 1) != (flat(text) in ON):         # most Qt lists only draw their tick and leave this out, so it is pressed where it stands
                r, zoom = cell.CurrentBoundingRectangle, native.zoom(hwnd)
                if not native.unsafe_point(hwnd, x := r.left + round(11 * zoom), y := (r.top + r.bottom) // 2):
                    knobs.tap(native.w.HWND(hwnd), x, y)
        return
    value = pattern(cell, 10002, page.U.IUIAutomationValuePattern)
    if value and not value.CurrentIsReadOnly:
        value.SetValue(text)
        return
    raise pc.Unmatched("this list does not let me write into it by itself. Double-click the value in the picture, type the new one and press enter")


def rows(window):
    """The properties in this window, or nothing."""
    if not window or hasattr(window, "tap") or not (hwnd := (getattr(window, "at", None) or {}).get("window_id")):
        return []
    kind = native.kind(hwnd)
    if re.fullmatch(r"Qt\d+QWindow\w*", kind):
        return qt(hwnd)
    return next((got for h in knobs.children(hwnd)[:400] if native.kind(h).startswith("WindowsForms10.Window.") and native.u.IsWindowVisible(native.w.HWND(h)) and (got := grid(h))), [])


def told(row):
    """Never what a private one holds."""
    return "(private)" if privacy.secret(row.name) or privacy.secret(row.value) or re.search(r"(?i)passw|secret|token|api.?key|connection.?string", row.name) else row.value


def note(window):
    """For the brain."""
    got = rows(window)
    if not got:
        return ""
    listed = json.dumps({r.name: told(r)[:200] for r in got}, ensure_ascii=False)[:ROOM]
    return (f"\nThis window has a list with the properties of what is selected. It says now: {listed}\n"
            "- He means what is selected, also when he calls it a wall or a lamp and the list has another name for it. Do not ask about that.\n"
            "- He asks about one of them, in whatever words: answer from this list, with done or answer, and no other step.\n"
            '- He wants one to be different: {"do":"props","name":"Material","value":"Neon"}, the name and the way of writing as the list has them (on is True, a colour like "180, 20, 30" if it stands there like that). '
            "One step for each, no clicks, then done with no expect: each is read back by itself.")


def same(a, b):
    if flat(a) in ON[:4] + OFF[:4] and flat(b) in ON + OFF:
        return (flat(a) in ON) == (flat(b) in ON)
    numbers = lambda x: [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", x)]
    bare = lambda x: re.sub(r"[\W\d_]+", "", x).casefold()
    return numbers(a) == numbers(b) and bare(a) == bare(b)


def find(window, name):
    got = [r for r in rows(window) if flat(r.name) == flat(name)]
    if len(got) != 1:
        raise pc.Unmatched(f"there is no property {name!r} in that list" if not got else f"{name!r} stands more than once in that list")
    return got[0]


def change(window, name, value):
    """Write one and read it back. Gives (what stood there, what stands there now)."""
    row, value = find(window, name), str(value)
    if told(row) == "(private)" and row.value != "(private)":
        raise pc.Trouble(f"{row.name} is private, so it is his to change")
    if same(row.value, value):
        return row, row.value, row.value
    if flat(row.value) in ("true", "false") and flat(value) in ON + OFF:
        value = "True" if flat(value) in ON else "False"
    if not row.put:
        raise pc.Trouble(f"{row.name} can only be read in that list")
    failed, boxes = [], len(native.popups(window.at["window_id"]))

    def go():
        import page
        try:
            native.c.windll.ole32.CoInitializeEx(None, 0)
            find(window, name).put(value)
        except pc.Trouble as e:
            failed.append(e)
        except (page.comtypes.COMError, OSError, ValueError) as e:
            failed.append(pc.Trouble(f"the list did not take {value!r} for {row.name}"))
    # A program that shows a message about a wrong value does not come back until somebody closes that
    hand = threading.Thread(target=go, daemon=True)
    hand.start()
    hand.join(4)
    end = time.monotonic() + (1.2 if not failed else 0)
    while not same(now := find(window, name).value, value) and time.monotonic() < end:
        time.sleep(.05)
    if same(now, value):
        return row, row.value, now
    if failed:
        raise failed[0]
    raise pc.Trouble(f"{row.name} still says {now!r}, not {value!r}" + (". The program shows a message about it" if hand.is_alive() or len(native.popups(window.at["window_id"])) > boxes else ""))


def serve(host, step, window):
    import undo
    if not step.get("name"):
        raise pc.Trouble('props needs the name of the property and its new "value"')
    if step.get("value") is None:
        return f"{step['name']}: {told(find(window, step['name']))}"
    host.private()
    row, old, now = change(window, step["name"], step["value"])
    if old == now:
        return f"{row.name} was {now} already."
    undo.note(host, "other", f"{row.name} from {old} to {now}", lambda: change(window, row.name, old) and None, do="props")
    return f"{row.name} is {now} now. It was {old}."
