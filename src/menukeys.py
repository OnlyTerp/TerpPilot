"""Menu bars that the driver can see but cannot operate through UI Automation.

Read just the bar and its open branch through MSAA. Never send a guessed Alt
letter or count positions: the marked entry must answer for itself before
Enter. If the keyboard cannot select it, use the same live item directly.
"""
import ctypes as c
import re
import threading
import time
from dataclasses import dataclass

import deaf
import knobs
import native
import page                                  # set up the shared COM apartment before importing comtypes
from comtypes import COMError, CoInitializeEx, CoUninitialize    # noqa: E402
from comtypes.automation import VARIANT                         # noqa: E402

BAR, POPUP, ITEM = 2, 11, 12
DISABLED, MARKED, CHECKED, HIDDEN, MORE = 1, 2 | 4 | 128, 16, 0x18000, 0x40000000


def refused(result):
    """Only failures before the driver even opened the first menu."""
    data = result.get("data") or {}
    if (result["ok"] or result.get("private") or data.get("effect", "refused") != "refused"
            or data.get("status", "refused") != "refused"):
        return False
    reason = (data.get("refusal") or {}).get("message") or result["text"]
    if data.get("code") == "menu_path_unavailable" and data.get("effect") == data.get("status") == "refused":
        reason = reason.removeprefix("menu_path_unavailable: ")
    return bool(re.match(r"(?:menu path segment 0: )?(?:menu path segment 0 (?:is exposed only through MSAA|was not found)|this window has no menu bar)\b", reason, re.I))


@dataclass
class Entry:
    obj: object
    child: int
    role: int
    label: str
    state: int

    @property
    def visible(self):
        return not self.state & HIDDEN

    def children(self):
        if self.child:
            return []
        total = self.obj.accChildCount
        if not total or not 0 < total <= 256:
            return []
        values, count = (VARIANT * total)(), c.c_long()
        c.oledll.oleacc.AccessibleChildren(self.obj, 0, total, values, c.byref(count))
        if count.value != total:
            raise ValueError("the menu changed as I read it")
        out = []
        for v in values:
            part = v.value
            if isinstance(part, int):
                obj, child = self.obj, part
            elif part:
                obj, child = part.QueryInterface(page.U.IAccessible), 0
            else:
                continue
            role = obj.accRole(child)
            if role in (BAR, ITEM, POPUP, 9, 10, 16):  # window, client and pane can contain the bar
                label = (obj.accName(child) or "") if role in (BAR, ITEM, POPUP) else ""
                out.append(Entry(obj, child, role, label, obj.accState(child)))
        return out

    def entries(self):
        parts = self.children()
        menus = [p for p in parts if p.role == POPUP and p.visible]
        if len(menus) == 1:
            parts = menus[0].children()
        return [p for p in parts if p.role == ITEM and p.label and p.visible]

    def accelerator(self):
        try:
            key = self.obj.accKeyboardShortcut(self.child) or ""
        except COMError:
            return None
        # LibreOffice gives just the mnemonic, on a second line. Only a
        # direct child of the menu bar ever gets asked for this.
        hit = re.fullmatch(r"(?:alt\s*\+\s*)?([a-z0-9])", key.strip(), re.I | re.ASCII)
        return ord(hit[1].upper()) if hit else None


def bar(hwnd):
    """An application menu bar, never the system menu or a menu inside a document."""
    try:
        root = Entry(page.old_way(hwnd), 0, 10, "", 0)
        parts = root.children()
        bars = [p for p in parts if p.role == BAR and p.visible]
        if not bars:
            bars = [p for box in parts[:12] if box.role in (9, 10, 16) and box.visible
                    for p in box.children() if p.role == BAR and p.visible]
        if len(bars) == 1:
            return bars[0].entries()
    except (COMError, OSError):                    # no MSAA provider
        pass
    return []


def signature(entries):
    return [(e.label, e.state & (DISABLED | CHECKED | MORE)) for e in entries]


def marked(entries):
    hits = [i for i, e in enumerate(entries) if e.state & MARKED]
    return hits[0] if len(hits) == 1 else None


def select(hand, read, items, index):
    """A queued Down may still move the selection. Wait for each change, never guess."""
    expected, seen = signature(items), set()
    while (at := marked(items)) != index:
        if at in seen or at is None:
            return False
        seen.add(at)
        hand.chord([knobs.DOWN])
        end = time.monotonic() + .6
        while True:
            hand.pause(.02)
            items = read()
            if signature(items) != expected:
                raise ValueError("the menu changed before I could choose that entry")
            if marked(items) != at:
                break
            if time.monotonic() >= end:
                raise ValueError("the menu didn't move, so I didn't press Enter")
    return True


def activate(entry):
    """A default action can block until its dialog is answered. Use page's shared apartment."""
    bad = []

    def go():
        CoInitializeEx(0)
        try:
            entry.obj.accDoDefaultAction(entry.child)
        except (COMError, OSError) as e:
            bad.append(e)
        finally:
            CoUninitialize()

    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(.6)
    if bad:
        raise ValueError(f"The menu didn't take that choice ({type(bad[0]).__name__}).")


def choose(me, window, path, still, confirm, preferred):
    """None only before any input. Once a menu opens all further work stays on its own branch."""
    hwnd = window.at["window_id"]
    items = bar(hwnd)
    if not items:
        return None
    first = knobs.one(path[0], [e.label for e in items], "in the menu bar")
    expected = signature(items)
    route, offers = None, []

    def walk(hand):
        nonlocal route
        targets = path
        still()
        roots = bar(hwnd)
        if signature(roots) != expected:
            raise ValueError("the menu bar changed")
        parent = roots[first]
        if parent.state & DISABLED:
            raise ValueError(f"{parent.label!r} is greyed out right now")
        # A UIA refusal can leave this exact menu open through MSAA.
        # Never toggle it shut or press a second opener in that case.
        showing = parent.entries()
        vk = parent.accelerator()
        if vk and sum(e.accelerator() == vk for e in roots) != 1:
            vk = None
        route = "keys" if (vk or showing) and preferred != "msaa" else "msaa"
        said, opened = [parent.label], 0
        still()
        if not showing:
            if not (parent.state & MORE or parent.children()):
                raise ValueError("that entry does not say it opens a menu")
            if route == "keys":
                hand.chord([18, vk])
            else:
                activate(parent)
        while True:
            end = time.monotonic() + .9
            while not (items := parent.entries()):
                if time.monotonic() >= end:
                    raise ValueError(f"I couldn't read the open menu {parent.label!r}")
                hand.pause(.03)
            opened += 1
            if len(said) == len(targets):
                window.ticks = {e.label for e in items if e.state & CHECKED}
                offers.extend(path + [e.label] for e in items)
                for _ in range(opened):
                    hand.chord([knobs.ESCAPE])
                    hand.pause(.04)
                    if not roots[first].entries():
                        break
                if roots[first].entries():
                    raise ValueError("the menu is still open")
                return
            labels = [e.label for e in items]
            if (len(said) == 1 and knobs.flat(parent.label) == "file" and knobs.bare(knobs.flat(path[-1])) == "export as pdf"
                    and native.kind(hwnd) == "SALFRAME"):
                # Same two layouts as libre.Office.find. Never shorten the
                # command to Export, or choose Export Directly as PDF.
                available = {knobs.bare(knobs.flat(label)) for label in labels}
                if len(path) == 2 and "export as pdf" not in available:
                    targets = [path[0], "Export As", path[1]]
                elif len(path) == 3 and knobs.bare(knobs.flat(path[1])) == "export as" and "export as" not in available:
                    targets = [path[0], path[2]]
            i = knobs.one(targets[len(said)], labels, "in this menu")
            chosen = items[i]
            if chosen.state & DISABLED:
                raise ValueError(f"{chosen.label!r} is greyed out right now")
            said.append(chosen.label)
            deep = bool(chosen.state & MORE or chosen.children())
            if len(said) < len(targets) and not deep:
                raise ValueError(f"{chosen.label!r} has no menu behind it")
            if route == "keys" and not any(e.state & MARKED for e in items):
                # A mouse-opened menu has no highlight until the first arrow.
                hand.chord([knobs.DOWN])
                hand.pause(.05)
                fresh = parent.entries()
                if signature(fresh) != signature(items):
                    raise ValueError("the menu changed before the first selection")
                items = fresh
            if route == "keys" and not select(hand, parent.entries, items, i):
                route = "msaa"
            if len(said) == len(targets):
                confirm(said if targets is path else [said[0], *path[1:-1], said[-1]])
            still()
            now = parent.entries()
            if signature(now) != signature(items) or route == "keys" and marked(now) != i:
                raise ValueError("the menu changed before that could be chosen")
            chosen = now[i]
            still()
            if route != "keys":
                hand.guard()
                activate(chosen)
            elif deep:
                hand.chord([knobs.RIGHT])
            else:
                # The dialog can take focus on key-down. Release immediately;
                # never hold Enter, wait in it, or send another key afterwards.
                hand.key(knobs.ENTER)
                hand.key(knobs.ENTER, False)
            if not deep:
                window.had = bool(chosen.state & CHECKED)
                return
            parent = chosen

    result = deaf.lend(me, window, "keys", walk)
    if not result["ok"]:
        raise ValueError(result["text"])
    if not offers and result["back"]:
        raise ValueError("I tried that menu entry once but couldn't confirm what changed")
    deaf.remember(hwnd, "menu", route)
    return offers
