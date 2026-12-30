"""What broke in everyday apps (files, letters, sheets, documents, terminals), told again with a made-up app. No app and no desktop is needed. The real ones are in lab/real_apps.py."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake import FakeBrain, FakeDesktop, FakeScreen, row          # noqa: E402
from test_atspi import ON, Bus, Thing, rows, window           # noqa: E402
from test_desktop import Spi, desk                            # noqa: E402,F401
from test_gate import B, R, Win, step                         # noqa: E402

from terp import atspi as S                                   # noqa: E402
from terp import desktops as D                                # noqa: E402
from terp import gate, reflex, words                          # noqa: E402
from terp.core import Rect, Step, Trouble                     # noqa: E402
from terp.pilot import Pilot, describe, told                  # noqa: E402

PICK = ON | S.SELECTABLE | S.FOCUSABLE


class Lists(Bus):
    """An app whose lists can be chosen from, and which writes down what it was told to do."""
    def __init__(self, *a, **more):
        super().__init__(*a, **more)
        self.told, self.turn, self.end = [], None, None

    def answer(self, a, iface, method, sig="", *args):
        t = self.all.get(a)
        if t is not None and iface == S.SEL and method in ("SelectChild", "ClearSelection"):
            self.told.append((method, *args))
            if method == "ClearSelection":
                for k in t.kids:
                    k.states &= ~S.SELECTED
            else:
                t.kids[args[0]].states |= S.SELECTED            # whatever was chosen before stays chosen
            return True
        if t is not None and method == "Get" and args[1] == "NSelectedChildren":
            return sum(bool(k.states & S.SELECTED) for k in t.kids)
        if t is not None and method == "GrabFocus" and self.kit == "gtk" and not self.version.startswith("4"):
            self.told.append(("focus", t.name))
            return True
        if t is not None and method == "Set" and args[1] == "CurrentValue":
            t.num = float(args[2])
            self.told.append(("value", t.num))
            if self.turn:
                self.turn(t)
            return True
        if t is not None and method == "Get" and args[1] in ("MaximumValue", "MinimumValue") and t.num is not None:
            return float(self.end or 100) if args[1] == "MaximumValue" else 0.0
        return super().answer(a, iface, method, sig, *args)


class Hands:
    def __init__(self):
        self.did, self.then = [], lambda: None

    def click(self, *a):
        self.did.append(("click", *a))
        self.then()

    def key(self, k):
        self.did.append(("key", k))
        self.then()

    def type(self, t): self.did.append(("type", t))


def with_hands(monkeypatch, w, bus):
    hands = Hands()
    s = S.AtspiScreen(w.acc, hands=hands, frame=lambda: SimpleNamespace(frame=Rect(0, 0, 800, 600), title="", current=True))
    monkeypatch.setattr(s, "_ahead", lambda: True)
    monkeypatch.setattr(S, "act_all", bus.ask)
    monkeypatch.setattr(s, "_focused", lambda: next((a for a, t in bus.all.items() if t.states & S.FOCUSED), None))
    return s, hands


def names(s, *kinds):
    s.read()
    return [r.label for r in s.rows if not kinds or r.kind in kinds]


# ---- lists of files ----

def test_the_pieces_of_a_cell_are_one_name(monkeypatch):
    """GTK 3 makes a cell of a picture, a name and a gap. It was listed three times, and "open budget" had to ask which one."""
    cell = lambda name, y: Thing(56, "", (0, y, 100, 20), [Thing(56, "", (0, y, 16, 20)), Thing(56, name, (16, y, 80, 20)), Thing(56, name, (16, y, 80, 20))])
    w = window(Thing(55, "", (0, 0, 100, 40), [cell("Budget.txt", 0), cell("Letter.txt", 20)]))
    Bus(monkeypatch, w)
    assert names(S.AtspiScreen(w.acc)) == ["Budget.txt", "Letter.txt"]


def test_a_grid_of_gtk4_has_things_side_by_side(monkeypatch):
    """All files on one line were one row: "Budget.txt · Letter.txt · Photos"."""
    w = window(Thing(55, "", (0, 0, 300, 100), [Thing(56, "", (x, 0, 90, 90), [Thing(29, n, (x, 60, 90, 20))]) for x, n in ((0, "Budget.txt"), (100, "Letter.txt"), (200, "Photos"))]))
    Bus(monkeypatch, w, version="4.14")
    assert names(S.AtspiScreen(w.acc), "row") == ["Budget.txt", "Letter.txt", "Photos"]


def test_a_line_of_a_gtk4_table_and_of_a_side_bar(monkeypatch):
    """They were called by all of their columns in one, or by a tip that is written nowhere."""
    line = Thing(90, "Budget.txt2 kBToday", (0, 0, 300, 20), [Thing(56, "", (100 * i, 0, 100, 20), [Thing(29, t, (100 * i, 0, 100, 20))]) for i, t in enumerate(("Budget.txt", "2 kB", "Today"))])
    side = Thing(32, "Open your personal folder", (0, 100, 100, 20), [Thing(29, "Home", (0, 100, 100, 20))])
    w = window(Thing(55, "", (0, 0, 300, 90), [line]), Thing(31, "", (0, 100, 100, 100), [side]))
    Bus(monkeypatch, w, version="4.14")
    s = S.AtspiScreen(w.acc)
    got = {r.label: r for r in (s.read(), s.rows)[1] if r.kind == "row"}
    assert list(got) == ["Budget.txt · 2 kB · Today", "Home"] and got["Home"].hint == "Open your personal folder"


def files(monkeypatch, *names_, role=32, **more):
    lines = [Thing(role, n, (0, 20 * i, 100, 20), states=PICK, **more) for i, n in enumerate(names_)]
    w = window(Thing(31, "", (0, 0, 100, 400), lines), title="Papers")
    return w, lines, Lists(monkeypatch, w)


def test_only_the_file_that_was_named_is_chosen(monkeypatch):
    """The first file is chosen when a folder opens, and it stayed so. "Delete" was then about both."""
    w, (one, two), bus = files(monkeypatch, "Budget.txt", "Letter.txt")
    one.states |= S.SELECTED
    s = S.AtspiScreen(w.acc)
    monkeypatch.setattr(S, "act_all", bus.ask)
    s.press(rows(s)["Letter.txt"])
    assert two.states & S.SELECTED and not one.states & S.SELECTED


def test_the_cursor_goes_to_the_line_that_is_marked(monkeypatch):
    """Enter, F2 and Delete go to where the cursor is, not to what is marked."""
    w, _, bus = files(monkeypatch, "Budget.txt", "Letter.txt")
    s = S.AtspiScreen(w.acc)
    monkeypatch.setattr(S, "act_all", bus.ask)
    s.press(rows(s)["Letter.txt"])
    assert ("focus", "Letter.txt") in bus.told


def test_a_place_in_a_side_bar_needs_a_click(monkeypatch):
    """GTK 3 marks "Music" from outside, and goes on to show the folder from before."""
    w, _, bus = files(monkeypatch, "Home", "Music")
    s, hands = with_hands(monkeypatch, w, bus)
    clock = iter(range(10 ** 6))
    monkeypatch.setattr(S.time, "monotonic", lambda: next(clock) / 50)
    hands.then = lambda: setattr(w, "name", "Music")
    s.press(rows(s)["Music"])
    assert hands.did == [("click", 50, 30)] and w.name == "Music"
    hands.did.clear()
    usual = bus.answer
    def leads(a, iface, method, sig="", *args):               # one that goes there by itself is left alone
        if method == "SelectChild":
            w.name = "Home"
        return usual(a, iface, method, sig, *args)
    bus.answer = leads
    s.press(rows(s)["Home"])
    assert hands.did == []


@pytest.mark.parametrize("acts", [["activate"], None])
def test_open_opens(monkeypatch, acts):
    """ "Open budget" only marked the file, and said that it was done."""
    w, (budget, _), bus = files(monkeypatch, "Budget.txt", "Letter.txt", acts=acts)
    s, hands = with_hands(monkeypatch, w, bus)
    clock = iter(range(10 ** 6))
    monkeypatch.setattr(S.time, "monotonic", lambda: next(clock) / 50)
    s.open_row(rows(s)["Budget.txt"])
    assert budget.pressed == 1 and not any("double" in d for d in hands.did) if acts else ("click", 50, 10, "double") in hands.did


@pytest.mark.parametrize("version, waits", [("4.14", True), ("3.24", False)])
def test_nothing_overtakes_a_button_of_gtk4(monkeypatch, version, waits):
    """GTK 4 shows a button pressed for a quarter of a second before it does anything. "Save it" was faster, and saved the text from before "Replace All"."""
    w = window(Thing(43, "Replace All", (0, 0, 90, 20), acts=["click"]))
    bus = Lists(monkeypatch, w, version=version)
    s, hands = with_hands(monkeypatch, w, bus)
    now, slept = [100.0], []
    monkeypatch.setattr(S.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(S.time, "sleep", lambda t: (slept.append(t), now.__setitem__(0, now[0] + t)))
    s.press(rows(s)["Replace All"])
    slept.clear()
    s.key_press("ctrl+s")
    assert hands.did == [("key", "ctrl+s")] and (sum(slept) >= .25) == waits
    slept.clear()
    s.key_press("ctrl+s")
    assert not slept


def test_two_presses_on_one_file_are_no_double_click(monkeypatch):
    """Pressed twice within half a second, a file opened that nobody wanted to open."""
    w = window(Thing(55, "", (0, 0, 300, 100), [Thing(56, "Budget.txt", (0, 0, 90, 90), states=PICK)]))
    bus = Lists(monkeypatch, w, version="4.14")
    s, hands = with_hands(monkeypatch, w, bus)
    now, slept = [100.0], []
    monkeypatch.setattr(S.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(S.time, "sleep", lambda t: (slept.append(t), now.__setitem__(0, now[0] + t)))
    r = rows(s)["Budget.txt"]
    s.press(r)
    s.press(r)
    assert len(hands.did) == 2 and sum(slept) >= .55


def test_a_line_half_under_the_edge(monkeypatch):
    """The middle of a line at the edge of its list belongs to what is next to the list."""
    lines = [Thing(90, "", (0, y, 100, 40), [Thing(29, n, (0, 0, 100, 40))], states=PICK) for n, y in (("One", 0), ("Two", 40), ("Three", 80))]
    w = window(Thing(49, "", (0, 0, 100, 60), [Thing(31, "", (0, 0, 100, 120), lines)]), Thing(43, "Delete all", (0, 60, 100, 30)))
    bus = Lists(monkeypatch, w, version="4.14")
    s, hands = with_hands(monkeypatch, w, bus)
    got = rows(s)
    assert "Three" not in got
    s.press(got["Two"])
    assert 40 <= hands.did[0][2] < 60                         # the button begins at 60
    lines[1].at = (0, 50, 100, 40)                            # only a sliver of it is left
    assert names(s, "row") == ["One"]


def test_a_list_as_a_whole_can_have_the_cursor(monkeypatch):
    w = window(Thing(31, "Papers", (0, 0, 100, 400), [Thing(32, "Budget.txt", (0, 0, 100, 20), states=PICK)], states=ON | S.FOCUSABLE | S.FOCUSED))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    s.rows = [r for r in s.rows if r.kind != "other"]
    assert s.focused().kind == "row"


def test_icons_that_tell_nothing(monkeypatch):
    """The icons of Thunar say nothing about themselves. That part of the window is read in its picture."""
    icons = Thing(39, "", (150, 50, 600, 500), states=ON | S.FOCUSABLE)
    w = window(Thing(43, "Up"), icons)
    w.at = (0, 0, 800, 600)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc, frame=lambda: SimpleNamespace(frame=Rect(0, 0, 800, 600), title="", current=True))
    s.read()
    assert s.silent == Rect(150, 50, 600, 500)
    icons.name = "Drawing"
    s.read()
    assert s.silent is None


# ---- names ----

def test_a_button_keeps_its_name(monkeypatch):
    """With "Find" as its name and "Find and replace in the document" as its tip, "press find" found nothing."""
    w = window(Thing(43, "Find", about="Find and replace in the document"), Thing(43, "edit-copy", (0, 30, 20, 20), about="Edit: Copy"))
    Bus(monkeypatch, w)
    got = rows(S.AtspiScreen(w.acc))
    assert got["Find"].hint == "Find and replace in the document" and "Edit: Copy" in got


def test_a_name_of_several_lines(monkeypatch):
    w = window(Thing(43, "Play\nIf the list is empty, open a medium"))
    Bus(monkeypatch, w, kit="Qt", version="5.15")
    assert names(S.AtspiScreen(w.acc)) == ["Play"]


def test_the_letter_for_alt_is_no_part_of_a_name(monkeypatch):
    w = window(Thing(7, "_Match Case"), Thing(43, "snake_case", (0, 30, 100, 20)), Thing(7, "a_b_c", (0, 60, 100, 20)))
    Bus(monkeypatch, w, version="4.14")
    assert names(S.AtspiScreen(w.acc)) == ["Match Case", "snake_case", "a_b_c"]


def test_a_tab_is_not_called_like_its_page(monkeypatch):
    w = window(Thing(38, "", (0, 0, 800, 600), [Thing(37, "", (0, 0, 800, 600), [Thing(43, "Delete everything", (0, 100, 200, 20)), Thing(29, "All your files", (0, 200, 200, 20))])]))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    assert not any(r.kind == "tab" and r.label for r in s.rows) and "Delete everything" in names(s, "button")


def test_what_stands_beside_a_box(monkeypatch):
    """Many a dialog never says which words belong to which box."""
    box = lambda at, **m: Thing(61, "", at, text="", states=ON | S.EDITABLE | S.FOCUSABLE, **m)
    w = window(Thing(29, "File name", (0, 0, 80, 20)), box((90, 0, 200, 20)), Thing(29, "Notes:", (0, 40, 80, 20)), box((0, 62, 200, 20)),
               Thing(29, "Saved a minute ago", (0, 100, 80, 20)), box((0, 122, 200, 20)), Thing(29, "Far away", (0, 160, 80, 20)), box((400, 160, 200, 20)))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    assert [r.label for r in s.rows if r.kind == "field"] == ["File name", "Notes:", "", ""]          # the words in the middle are no caption: no colon


def test_a_password_box_known_by_the_words_beside_it(monkeypatch):
    w = window(Thing(29, "Password:", (0, 0, 80, 20)), Thing(61, "", (90, 0, 200, 20), text="hunter2", states=ON | S.EDITABLE | S.FOCUSABLE))
    Bus(monkeypatch, w, version="4.14")
    s = S.AtspiScreen(w.acc)
    s.read()
    box = next(r for r in s.rows if r.kind == "field")
    assert box.secret and "hunter2" not in repr(s.rows)
    with pytest.raises(Trouble, match="password"):
        s.set(box, "x")


# ---- boxes ----

def test_a_popup_that_takes_other_words(monkeypatch):
    """The search box of Mousepad remembers old searches, so it is a popup, and nothing new could be written there."""
    box = Thing(61, "", (0, 0, 100, 20), text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    w = window(Thing(11, "Find", (0, 0, 120, 20), [Thing(33, "", kids=[Thing(35, "old words", states=0)], states=0), box]))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.set(next(r for r in (s.read(), s.rows)[1] if r.kind == "popup"), "apples")
    assert box.text == "apples"


@pytest.mark.parametrize("label, value, enters", [("Page", "3", 1), ("Zoom", "150%", 1), ("Page", "the third", 0), ("Search", "3", 0)])
def test_a_page_number_is_entered(monkeypatch, label, value, enters):
    """The number stood in the box, and the document stayed where it was."""
    box = Thing(61, label, text="1", acts=["activate"], states=ON | S.EDITABLE | S.FOCUSABLE)
    w = window(box)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.set(rows(s)[label], value)
    assert box.text == value and box.pressed == enters


@pytest.mark.parametrize("app, keys", [("xfce4-terminal", ["enter"]), ("shop", [])])
def test_a_new_line_in_a_terminal(monkeypatch, app, keys):
    """A command stayed on its line, because a terminal doesn't say that it has more than one. Only where the approval rules see a terminal, and so have asked."""
    w = window(Thing(60, "", (0, 0, 800, 600), text="$ ", states=ON | S.FOCUSABLE | S.FOCUSED), title="Shop")
    bus = Lists(monkeypatch, w)
    s, hands = with_hands(monkeypatch, w, bus)
    s.read()
    s.bundle = s.app = app
    s.type("ls\n")
    assert [d[1] for d in hands.did if d[0] == "key"] == keys and hands.did[0][1].startswith("ls")


# ---- documents ----

def test_the_words_of_a_pdf(monkeypatch):
    """Evince counts wrong where a page is, and a page was no control. So the document was empty."""
    w = window(Thing(49, "", (0, 0, 800, 600), [Thing(82, "", (0, 0, 800, 600), [Thing(84, "", (900, 900, 600, 800), text="Invoice 2048\n\nTotal: 19.99 euros\n"), Thing(84, "", (900, 1800, 600, 800), text="Page two", states=ON & ~S.SHOWING)])]))
    Bus(monkeypatch, w)
    got = names(S.AtspiScreen(w.acc), "text")
    assert "Invoice 2048" in got and "Total: 19.99 euros" in got and "Page two" not in got


def test_a_long_list_grows_while_it_is_scrolled(monkeypatch):
    bar = Thing(48, "", (780, 0, 20, 600), num=0.0)
    w = window(Thing(23, "", (0, 0, 800, 600), [Thing(31, "", (0, 0, 780, 600)), bar]))                 # and there is no pane, only a bar, as in LibreOffice
    bus = Lists(monkeypatch, w)
    bus.end = 100
    bus.turn = lambda t: setattr(bus, "end", min(300, bus.end + 100))
    s = S.AtspiScreen(w.acc)
    s.read()
    s.scroll("bottom")
    assert bar.num == 300


def test_the_end_of_a_sheet(monkeypatch):
    """The bar of a sheet grows with every step, so its end is no end. The keys know it."""
    w = window(title="Prices")
    bus = Lists(monkeypatch, w)
    s, hands = with_hands(monkeypatch, w, bus)
    monkeypatch.setattr(s, "read", lambda: None)
    s._cells = {w.acc: "A1"}
    places = iter(range(100))
    monkeypatch.setattr(s, "_shown_now", lambda: next(places))
    s.scroll("bottom")
    s.scroll("top")
    assert hands.did == [("key", "ctrl+end"), ("key", "ctrl+home")]


# ---- menus ----

def test_greyed_out_until_the_menu_opens(monkeypatch):
    """LibreOffice only looks what is possible when a menu opens, so Undo stayed grey after something was written."""
    undo = Thing(35, "Undo", states=0, acts=["Click"])
    w = window(Thing(34, "", kids=[Thing(33, "Edit", kids=[undo])]))
    bus = Lists(monkeypatch, w)
    s, _ = with_hands(monkeypatch, w, bus)
    s.read()
    opened = []
    monkeypatch.setattr(s, "_lazy_menu", lambda path: opened.append(path) or True)
    s.menu(["Edit", "Undo"])
    assert opened == [["Edit", "Undo"]]
    s.hands, s._menus = None, None                            # without keys an open menu would stay open
    with pytest.raises(Trouble, match="greyed"):
        s.menu(["Edit", "Undo"])


def test_the_menu_bar_of_gtk4_opens_for_the_mouse(monkeypatch):
    """What is in it is only there while it is open, and it has no action to open it."""
    new = Thing(35, "New Folder", (0, 40, 100, 20), acts=["click"])
    file = Thing(35, "File", (0, 0, 50, 20), states=ON | S.HAS_POPUP)
    w = window(Thing(34, "", (0, 0, 800, 20), [file]))
    bus = Lists(monkeypatch, w, version="4.14")
    s, hands = with_hands(monkeypatch, w, bus)

    def opens():
        file.states |= S.EXPANDED
        if not file.kids:
            file.kids = [Thing(33, "", (0, 20, 200, 200), [new])]
            file.kids[0].up = file
            bus.note(file.kids[0])
    hands.then = opens
    s.read()
    s.menu(["File", "New Folder"])
    assert hands.did[0][0] == "click" and new.pressed == 1


def test_gtk4_counts_from_below_its_title_bar(monkeypatch):
    """Without a compositor GTK 4 draws a border around itself, and doesn't count it. Every click was a little off."""
    w = window(Thing(43, "Save", (0, 0, 100, 20)))
    w.at = (0, 0, 780, 580)
    Bus(monkeypatch, w, version="4.14")
    s = S.AtspiScreen(w.acc, frame=lambda: SimpleNamespace(frame=Rect(100, 100, 802, 632), surface=Rect(101, 130, 800, 600), title="", current=True))
    s.read()
    assert next(r for r in s.rows if r.label == "Save").frame == Rect(111, 140, 100, 20)


# ---- windows ----

def test_a_dialog_belongs_to_its_app(desk):
    """The dialogs of LibreOffice call themselves "soffice", so "the app" was another one while a dialog was open."""
    desk.comp.add("Alpha", "Letter", pid=77)
    desk.comp.add("soffice", "Save changes?", pid=77, bundle="soffice")
    desk.comp.add("strange", "Alone", pid=78)
    assert {w.title: w.app for w in desk.stack()} == {"Letter": "Alpha", "Save changes?": "Alpha", "Alone": "strange"}
    Spi.speaks = {"Save changes?": ""}
    assert desk.screen(next(w for w in desk.stack() if w.title == "Save changes?")).app == "Alpha"


def test_a_message_that_is_called_something_else(desk, monkeypatch):
    """GTK 3 tells the name "Question", and on the title bar stands the name of the program."""
    known = [("main", 77, "Alpha", "Letter", False), ("ask", 77, "Alpha", "Question", True)]
    monkeypatch.setattr(Spi, "windows", classmethod(lambda c: list(known)))
    monkeypatch.setattr(Spi, "find", classmethod(lambda c, pid, title="", app="": "main"))
    desk.comp.add("Alpha", "Letter", pid=77)
    desk.comp.add("Alpha", "Alpha", pid=77)
    assert desk.current().node == "ask"
    known.append(("other", 77, "Alpha", "Warning", False))    # now it could be either of them
    desk._made.clear()
    assert isinstance(desk.current(), D.BlindScreen)


def test_a_window_that_has_just_opened_is_waited_for(desk, monkeypatch):
    """Opened by the user a moment ago, it told nothing yet, and was taken for one that never does."""
    monkeypatch.setattr(desk, "_talks", lambda pid: True)
    asked = []
    monkeypatch.setattr(Spi, "find", classmethod(lambda c, pid, title="", app="": asked.append(title) or ("one" if len(asked) > 3 else None)))
    desk.comp.add("Alpha", "one", pid=77)
    assert not isinstance(desk.current(), D.BlindScreen)


# ---- short commands ----

class Plain(FakeScreen):
    host, cursor = "", None


def says(text, *rows_, menus=(), title="Papers", app="Files", **more):
    s = Plain(list(rows_), title=title, app=app)
    s.menus = [list(p) for p in menus]
    s.__dict__.update(more)
    got = reflex.match(text, s, FakeDesktop(s, apps=()), {"look": lambda: s.rows})
    return [dict(x) for x in got] if got else None


BUDGET = row(1, "row", "Budget.txt · 2 kB · Today"), row(2, "row", "Letter.odt · 9 kB · Today"), row(3, "button", "Open")


@pytest.mark.parametrize("text, want", [("open budget", dict(do="click", id=1, open=True)), ("open budget.txt", dict(do="click", id=1, open=True)), ("double click letter", dict(do="click", id=2, open=True)), ("click budget", dict(do="click", id=1))])
def test_open_and_click_are_not_the_same_in_a_list(text, want):
    assert says(text, *BUDGET) == [want]


@pytest.mark.parametrize("text", ["go up", "go up a folder", "up one level", "go to the parent folder", "one folder up"])
def test_up_is_the_folder_above_in_a_file_manager(text):
    assert says(text, *BUDGET, app="Files", bundle="org.gnome.nautilus") == [dict(do="key", keys="alt+up")]


def test_up_is_the_page_everywhere_else():
    assert says("go up", *BUDGET, app="Writer", bundle="libreoffice-writer") == [dict(do="scroll", way="up")]
    assert says("go up a folder", *BUDGET, app="Writer", bundle="libreoffice-writer") != [dict(do="key", keys="alt+up")]
    assert says("scroll up", *BUDGET, app="Files", bundle="org.gnome.nautilus") == [dict(do="scroll", way="up")]


@pytest.mark.parametrize("text", ["redo", "redo that", "redo it"])
def test_redo_as_people_say_it(text):
    assert says(text, app="Writer", menus=(("Edit", "Undo"), ("Edit", "Redo"))) == [dict(do="menu", path=["Edit", "Redo"])]
    assert says("redo that") is None


def test_two_that_fit_are_not_opened():
    assert (says("open budget", row(1, "row", "Budget.txt"), row(2, "row", "Budget.ods")) or [{"do": "ask"}])[0]["do"] != "click"


def test_icons_that_are_only_seen():
    seen = row(90001, "text", "Photos", hint="seen")
    assert says("open photos", seen, silent=Rect(0, 0, 9, 9)) == [dict(do="click", id=90001, open=True)]


@pytest.mark.parametrize("text, value", [("go to page 3", "3"), ("page three", "3"), ("next page", "3"), ("previous page", "1")])
def test_pages_of_a_document(text, value):
    assert says(text, row(1, "field", "Page", "2"), app="Document Viewer") == [dict(do="set", id=1, value=value)]


def test_pages_without_a_box_for_them():
    assert says("go to page 3", row(1, "field", "Name", "2"), app="Shop") is None


def test_pictures():
    assert says("next picture", title="beach.jpg", app="Image Viewer") == [dict(do="key", keys="right")] and says("previous photo", title="beach.jpg") == [dict(do="key", keys="left")]
    assert says("next picture", title="Shop") is None


OFFICE = ("File", "Save"), ("File", "Print…"), ("Format", "Image", "Save"), ("Insert", "Page Break"), ("Table", "Insert Table…"), ("Edit", "Delete")


@pytest.mark.parametrize("text, path", [("save", 0), ("save the document", 0), ("print this letter", 1), ("insert a page break", 3), ("insert a table", 4)])
def test_commands_of_a_menu_as_people_say_them(text, path):
    assert says(text, app="Writer", menus=OFFICE) == [dict(do="menu", path=list(OFFICE[path]))]


def test_saving_where_there_is_no_menu():
    assert says("save the file", row(1, "area", "", "hello"), app="Text Editor") == [dict(do="key", keys="ctrl+s")]
    assert says("save the file", row(1, "area", "", "hello"), app="Terminal", bundle="gnome-terminal") is None


def test_buttons_for_what_is_selected():
    bold = row(1, "button", "Bold"), row(2, "button", "Center")
    assert says("make it bold", *bold) == [dict(do="click", id=1)] and says("center this", *bold) == [dict(do="click", id=2)]
    assert says("make it bold", *bold, is_browser=True) is None and says("make it blue", *bold) is None
    assert says("send it", row(1, "button", "Send")) is None              # what "it" is, a model has to see


def test_names_of_files():
    assert words.lead("Budget.txt · 2 kB") == "budget txt"
    assert [r.id for r in words.rows_named("letter", list(BUDGET))] == [2]


# ---- the pilot ----

def pilot(s, *answers, **more):
    p = Pilot(FakeDesktop(s), None, lambda: FakeBrain(*answers), lambda web: FakeBrain(*answers), gate=gate, **more)
    p.PROOF = .1, .1
    return p


class Opens(FakeScreen):
    def open_row(self, r):
        self.did.append(f"open {r.label}")
        self.title = r.label


def test_the_pilot_opens_what_it_was_told_to_open():
    s = Opens([row(1, "row", "Budget.txt")], app="Files", title="Papers")
    p = pilot(s, [dict(do="click", id=1, open=True), dict(do="done", expect=[dict(changed=0)])])
    p.run("show me the budget file please")
    assert s.did == ["open Budget.txt"]
    assert told(Step(do="click", id=1, open=True), "Budget.txt").startswith("Opened") and told(Step(do="click", id=1), "Budget.txt").startswith("Pressed")


def test_a_save_that_wakes_up_a_moment_later():
    """The button was grey for a blink after the last box was filled in, and the request ended with "Save is disabled"."""
    def form(wakes):
        s = FakeScreen([row(1, "field", "Name"), row(2, "button", "Save", enabled=False)])
        reads = []
        def read(s):
            if s.rows[0].value:
                reads.append(1)
            if wakes and len(reads) > 3:
                s.swap(2, enabled=True)
        s.on_read = read
        p = pilot(s, [dict(do="set", id=1, value="Ada"), dict(do="click", id=2), dict(do="done", expect=[dict(changed=0)])])
        p.run("write ada into the name and keep it")
        return s.did
    assert "press Save" in form(True) and "press Save" not in form(False)


def test_f2_is_a_press_like_any_other():
    """After F2 or F5 something can come up, such as the box for a new name. Nobody looked for it, and the next step went into the wrong window."""
    p = pilot(FakeScreen([row(1, "field", "Name", "Old")]), [dict(do="key", keys="f2"), dict(do="done", expect=[dict(changed=0)])], approve=lambda q: True)
    p.run("give it another name please")
    assert "f2" in str(p.ran) and p.last is not None and p.last.step.get("keys") == "f2"


def test_a_window_that_told_nothing_at_first():
    """It is asked again before the next request, and not taken for a silent one for good."""
    blind, now = FakeScreen([], title="Papers"), FakeScreen([row(1, "button", "Up")], title="Papers")
    blind.blind = True
    blind.bare = blind
    p = pilot(now)
    p.screen = blind
    p._wake()
    assert p.screen is now


# ---- eyes ----

def test_only_the_silent_part_is_read_in_its_picture():
    eyes = pytest.importorskip("terp.eyes")
    s = Opens([row(1, "button", "Up", frame=Rect(0, 0, 50, 20))], frame=Rect(0, 0, 800, 600))
    s.blind, s.silent = False, Rect(100, 100, 600, 400)
    p = eyes.Painted(s, SimpleNamespace(sight=lambda w: None))
    p._drawn = [row(90001, "text", "Photos", hint="seen", frame=Rect(200, 200, 60, 20)), row(90002, "text", "Free space", hint="seen", frame=Rect(200, 550, 60, 20))]
    assert [r.label for r in p.rows] == ["Up", "Photos"] and p.told
    assert "A part of this window tells nothing" in describe(p)
    p.type("hello")
    assert s.did == ["type hello"]                            # it knows where the cursor is, so no words of the picture hold it up
    s.silent = None
    p._look()
    assert [r.label for r in p.rows] == ["Up"]


# ---- programs ----

@pytest.mark.parametrize("label, asks", [("setup.sh", True), ("setup.sh · 2 kB · Today", True), ("Tool.AppImage, 90 MB", True), ("Budget.txt · 2 kB", False), ("Photos", False)])
def test_opening_a_program_asks(label, asks):
    s = Win(R("row", label), app="Files", bundle="org.gnome.nautilus")
    s.at = 1
    assert bool(gate.risk(step("click", id=1, open=True), s)) == asks == ("can run as a program" in str(gate.risk(step("key", keys="enter"), s)))
    assert bool(gate.risk(step("click", id=1, open=True), Win(R("row", label), app="Archive Manager", bundle="file-roller"))) == asks


# ---- tabs ----

def test_new_is_a_new_tab_where_a_tab_can_be_closed():
    """Mousepad knows no "New Tab", and Ctrl+T does something else there."""
    pytest.importorskip("gi")
    from terp.services.system import System
    did = []
    w = lambda *menus: SimpleNamespace(is_browser=False, bundle="mousepad", app="Mousepad", menu_commands=lambda: [list(m) for m in menus], menu=did.append, key_press=did.append)
    System._page(None, "new tab", w(("File", "New"), ("File", "New Window"), ("File", "Detach Tab")))
    assert did == [["File", "New"]]
    with pytest.raises(Trouble):
        System._page(None, "new tab", w(("File", "New"), ("File", "Close")))
