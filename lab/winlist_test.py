"""The list of windows: the driver is asked again only when Windows says that something changed, and a window that comes up is noticed at once. No window, no driver.

    python lab/winlist_test.py [times]        times: how long "open the calculator" takes in this pretended Windows, with a driver that needs 100 ms for its list
"""
from here import ROOT
import statistics, sys, time, types
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import desktop, effects, native, privacy
REAL_TITLES = native.titles
failed = []


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


class Winlist:
    """A Windows with some windows in it, and a driver that lists them slowly."""
    def __init__(self, took=0.0):
        self.rows, self.asked, self.took, self.due, self.shapes, self.fronted, self.ticks, self.late, self.new = {1: "Notes", 2: "Letters"}, 0, took, [], {}, [], False, 0, {}
    def come(self):
        for x in [x for x in self.due if x[0] <= time.perf_counter()]: self.due.remove(x); self.rows[x[1]] = x[2]; self.new[x[1]] = time.perf_counter()
        if self.ticks: self.rows[2] = f"{time.perf_counter():.3f} s"
    def titles(self): self.come(); return [(h, 10 + h, t) for h, t in self.rows.items()]
    def shape(self, h): return self.shapes.get(h, (0, 0, 800, 600, False, 0))
    def call(self, tool, **how):
        if tool == "list_apps": return dict(ok=True, data=dict(apps=[dict(name="Calculator", launch_path="calc")]))
        if tool == "bring_to_front": self.fronted.append((how["window_id"], time.perf_counter())); return dict(ok=True)
        self.asked += 1; got = [x for x in self.titles() if time.perf_counter() - self.new.get(x[0], -9) >= self.late]; time.sleep(self.took)
        return dict(ok=True, data=dict(windows=[dict(window_id=h, pid=p, title=t, app_name="explorer.exe" if t == "Downloads" else t + ".exe", minimized=self.shape(h)[4], is_on_screen=not self.shape(h)[4] and not self.shape(h)[5],
                                                     bounds=dict(width=self.shape(h)[2] - self.shape(h)[0]), z_index=100 - h) for h, p, t in got]))


def made(w):
    d = object.__new__(desktop.Desktop); desktop.Desktop.watch = lambda self: None; d.__init__(w, only=set(range(100))); d.front = 1
    d.at = lambda x: x["title"]; native.titles, native.shape = w.titles, w.shape; return d


def opens(took, starts, what=("open", "calculator"), ticks=False, late=0):
    """From the request until its window is in front, less what the app itself needs to come up. ticks: a title elsewhere counts all the time. late: seconds until the driver knows of a new window."""
    w = Winlist(took); w.ticks, w.late = ticks, late; d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; d.current(); at = []
    d.start = lambda path: (at.append(time.perf_counter() + starts), w.due.append((at[0], 9, "Calculator" if path == "calc" else "Downloads")))
    begun = time.perf_counter(); got = getattr(d, what[0])(what[1])
    return got, w.fronted[-1][1] - begun - starts, w.asked


def check_foreground_window():
    orig_u, orig_titles, orig_shape, orig_program = native.u, native.titles, native.shape, privacy.program

    class FakeUser32:
        def __init__(self):
            self.enumerated = [1, 2]
            self.front = 99
            self.meta = {
                1: (11, "Notes", True),
                2: (12, "Letters", True),
                99: (50, "Windows Security", True),
                98: (50, "", True),
                97: (50, "Hidden Dialog", False),
                96: (200, "Admin Tool", True),
                95: (55, "Unlock 1Password", True),
                94: (54, "Quick settings", True),
                93: (53, "Unknown Elevated", True),
            }

        def EnumWindows(self, callback, lparam):
            for h in list(self.enumerated):
                if not callback(h, lparam):
                    break
            return 1

        def GetForegroundWindow(self):
            return self.front

        def IsWindowVisible(self, hwnd):
            h = getattr(hwnd, "value", hwnd)
            return int(bool(self.meta.get(h, (0, "", False))[2]))

        def GetWindowTextW(self, hwnd, buf, n):
            h = getattr(hwnd, "value", hwnd)
            text = self.meta.get(h, (0, "", False))[1]
            buf.value = text[:max(0, n - 1)]
            return len(buf.value)

        def GetWindowThreadProcessId(self, hwnd, pid_ptr):
            h = getattr(hwnd, "value", hwnd)
            pid = self.meta.get(h, (0, "", False))[0]
            pid_ptr._obj.value = pid
            return 1

        def __getattr__(self, name):
            return getattr(orig_u, name)

    fake_u = FakeUser32()
    programs = {
        11: "Notes.exe",
        12: "Letters.exe",
        50: "CredentialUIBroker.exe",
        53: "",
        54: "ShellHost.exe",
        55: "1Password.exe",
        200: "AdminTool.exe",
    }

    class DriverMissingFront(Winlist):
        def call(self, tool, **how):
            if tool == "list_windows":
                self.asked += 1
                return dict(ok=True, data=dict(windows=[
                    dict(window_id=h, pid=fake_u.meta[h][0], title=fake_u.meta[h][1], app_name=programs[fake_u.meta[h][0]],
                         minimized=False, is_on_screen=True, bounds=dict(width=800), z_index=100 - h)
                    for h in fake_u.enumerated
                ]))
            return super().call(tool, **how)

    try:
        native.u = fake_u
        native.titles = REAL_TITLES
        native.shape = lambda h: (0, 0, 800, 600, False, 0)
        privacy.program = lambda pid: programs.get(pid, "")

        # 1. missing visible titled foreground window is listed first
        listed_titles = native.titles()
        check("missing visible titled foreground window is listed first in native.titles",
              listed_titles[0] == (99, 50, "Windows Security") and [h for h, _, _ in listed_titles] == [99, 1, 2], listed_titles)
        w = DriverMissingFront()
        d = object.__new__(desktop.Desktop); desktop.Desktop.watch = lambda self: None; d.__init__(w, only=set(range(100))); d.front = 1
        found = d.windows()
        asked_once = w.asked
        found_again = d.windows()
        check("missing visible titled foreground window is listed first in desktop.windows without re-asking",
              found[0]["window_id"] == 99 and found[0]["title"] == "Windows Security" and found[0]["app_name"] == "CredentialUIBroker.exe"
              and w.asked == asked_once and found_again[0]["window_id"] == 99, (found[:2], asked_once, w.asked))

        # 6. security prompt / OS_ASKS rules still apply to it
        sec_win = d.at(found[0])
        check("security prompt and OS_ASKS rules still apply to missing foreground dialog",
              bool(effects.OS_ASKS.fullmatch(sec_win.app))
              and bool(effects.security_prompt(sec_win, label="Yes"))
              and bool(effects.security_prompt(sec_win, label="OK"))
              and bool(effects.security_prompt(sec_win, keys="enter"))
              and effects.security_prompt(sec_win, label="Cancel") is None
              and effects.security_prompt(sec_win, keys="esc") is None,
              (sec_win.app, effects.security_prompt(sec_win, label="Yes")))

        # 2. already listed foreground window produces no duplicate
        fake_u.front = 2
        dup_titles = native.titles()
        dup_windows = d.windows()
        check("already listed foreground window produces no duplicate",
              [h for h, _, _ in dup_titles] == [1, 2] and [x["window_id"] for x in dup_windows].count(2) == 1,
              (dup_titles, [x["window_id"] for x in dup_windows]))

        # 3. untitled or invisible foreground window is not added
        fake_u.front = 98
        untitled_ok = all(h != 98 for h, _, _ in native.titles()) and all(x["window_id"] != 98 for x in d.windows())
        fake_u.meta[98] = (50, "   ", True)
        spaces_ok = all(h != 98 for h, _, _ in native.titles()) and all(x["window_id"] != 98 for x in d.windows())
        fake_u.front = 97
        invisible_ok = all(h != 97 for h, _, _ in native.titles()) and all(x["window_id"] != 97 for x in d.windows())
        check("untitled or invisible foreground window is not added", untitled_ok and spaces_ok and invisible_ok,
              (untitled_ok, spaces_ok, invisible_ok))

        # 4. disallowed or private process stays hidden
        fake_u.front = 96
        disallowed_ok = all(x["window_id"] != 96 for x in d.windows())
        fake_u.front = 95
        private_ok = all(x["window_id"] != 95 for x in d.windows())
        fake_u.front = 94
        hidden_host_ok = all(x["window_id"] != 94 for x in d.windows())
        fake_u.front = 93
        unknown_app_ok = all(x["window_id"] != 93 for x in d.windows())
        check("disallowed or private process stays hidden",
              disallowed_ok and private_ok and hidden_host_ok and unknown_app_ok,
              (disallowed_ok, private_ok, hidden_host_ok, unknown_app_ok))

        # 5. new-window wait notices the foreground window
        fake_u.front = 1
        d.windows(0)
        before = {1, 2}
        appeared_at = time.perf_counter() + .05
        orig_get_fg = fake_u.GetForegroundWindow
        def delayed_fg():
            if time.perf_counter() >= appeared_at:
                fake_u.front = 99
            return orig_get_fg()
        fake_u.GetForegroundWindow = delayed_fg
        noticed, noticed_at = None, None
        for some in d.arriving(before, 1.0):
            if some and some[0]["window_id"] == 99:
                noticed, noticed_at = some[0], time.perf_counter()
                break
        fake_u.GetForegroundWindow = orig_get_fg
        check("new-window wait notices the foreground window",
              noticed is not None and noticed["title"] == "Windows Security" and noticed_at - appeared_at < .15,
              (noticed, None if noticed_at is None else round(1000 * (noticed_at - appeared_at))))

        # 7. a driver that is missing or only just starting lists nothing: then no window can be worked in, the one in front neither
        fake_u.front = 99
        for name, rows in (("no window", []), ("only windows that Windows does not know", [dict(window_id=7, pid=11, title="Old", app_name="Notes.exe", minimized=False, is_on_screen=True, bounds=dict(width=800), z_index=1)])):
            bare = object.__new__(desktop.Desktop); bare.__init__(type("Hands", (), dict(call=lambda self, tool, **how: dict(ok=True, data=dict(windows=rows))))(), only=set(range(100)))
            got = [x["window_id"] for x in bare.windows()]
            check(f"a driver that lists {name}: the window in front is not offered", got == [x["window_id"] for x in rows], got)

        # 8. a window whose title is only spaces stays in the list as EnumWindows gives it, or the driver's list would never count as complete
        fake_u.front, fake_u.meta[3] = 1, (11, " ", True); fake_u.enumerated.append(3)
        d.windows(0); asked_once = w.asked; d.windows()
        check("a listed window with a blank title does not make every look ask the driver again", 3 in [h for h, _, _ in native.titles()] and w.asked == asked_once, (native.titles(), asked_once, w.asked))
        fake_u.enumerated.remove(3)

        # 9. other tests put a stand-in there that knows only some calls of Windows
        calls = {n: getattr(fake_u, n) for n in ("EnumWindows", "IsWindowVisible", "GetWindowTextW", "GetWindowThreadProcessId")}
        native.u = types.SimpleNamespace(**calls)
        try: got = [h for h, _, _ in native.titles()], [x["window_id"] for x in d.windows(0)]
        except AttributeError as e: got = repr(e)
        check("a stand-in without GetForegroundWindow: the windows it lists, and no error", got == ([1, 2], [1, 2]), got)
        native.u = types.SimpleNamespace(EnumWindows=lambda *a: 1, GetForegroundWindow=lambda: 99, IsWindowVisible=lambda h: 1)
        try: got = native.titles()
        except AttributeError as e: got = repr(e)
        check("a stand-in that cannot say a title: no window, and no error", got == [], got)
    finally:
        native.u, native.titles, native.shape, privacy.program = orig_u, orig_titles, orig_shape, orig_program


def main():
    if sys.argv[1:] == ["times"]:
        for what in (("open", "calculator"), ("folder", "downloads")):
            ms = [1000 * opens(.1, .3 + n * .013, what)[1] for n in range(16)]; print(f"{what[0]} {what[1]}: {statistics.median(ms):.0f} ms on top of what the app itself needs, {min(ms):.0f} to {max(ms):.0f}")
        return
    w = Winlist(); d = made(w)
    d.windows(); d.windows(); d.current(); d.has("notes"); d.running("letters"); check("nothing changed: the driver is asked once", w.asked == 1, w.asked)
    w.rows[3] = "Paint"; check("a new window is in the list at once", any(x["title"] == "Paint" for x in d.windows()) and w.asked == 2, w.asked)
    w.rows[2] = "Letters to Ada"; check("so is a new title", any(x["title"] == "Letters to Ada" for x in d.windows()))
    w.shapes[1] = (0, 0, 800, 600, True, 0); check("he made the one in front small: it is not the current one", d.windows()[0]["minimized"] and d.current() is None)
    w.shapes.clear(); d.front = 2; check("he went to another one: that is the current one", d.current() == "Letters to Ada")
    del w.rows[3]; check("a closed one is gone", len(d.windows()) == 2)
    n = w.asked; d.windows(0); check("whoever wants it fresh gets it fresh", w.asked == n + 1)
    w.shape = lambda h: (0, 0, 8, 8, False, 0); d.windows(); w.shape = Winlist.shape.__get__(w); check("too small to be a window, then grown", len(d.windows()) == 2)
    d.only = {11}; check("what may not be seen is left out, also of a list that is known", [x["window_id"] for x in d.windows()] == [1])
    got, late, asked = opens(0, .2); check("an app that starts is brought up when its window comes", got == "Calculator" and late < .1, f"{1000 * late:.0f} ms, asked {asked} times"); check("and the driver is not asked over and over meanwhile", asked < 6, asked)
    got, late, asked = opens(0, .2, ("folder", "downloads")); check("so is a folder", got == "Downloads" and late < .1, f"{1000 * late:.0f} ms")
    got, late, asked = opens(0, .5, ticks=True); check("a title elsewhere that counts does not keep the driver busy", got == "Calculator" and late < .1 and asked < 14, f"{1000 * late:.0f} ms, asked {asked} times")
    got, late, asked = opens(0, .2, late=.1); check("a driver that hears of a window later than Windows says it", got == "Calculator" and late < .4, f"{1000 * late:.0f} ms, asked {asked} times")
    for what, hidden, title in (("a hidden window that blinks", True, lambda t: ("New message", "Chat")[int(40 * t) % 2]), ("an app that counts while it loads", False, lambda t: f"Loading {t:.3f}%")):
        w = Winlist(); d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; w.shapes[5] = (0, 0, 800, 600, False, 2 * hidden); at = []
        if hidden: w.rows[5] = "Chat"
        def titles(w=w, title=title, hidden=hidden, at=at):
            if hidden or at: w.rows[5] = title(time.perf_counter())
            return Winlist.titles(w)
        native.titles = titles; d.start = lambda path: (at.append(time.perf_counter() + .5), w.due.append((at[0], 9, "Calculator")))
        got = d.open("calculator"); late = w.fronted[-1][1] - at[0]; check(f"{what} does not keep the driver busy either", got == "Calculator" and late < .1 and w.asked < 14, f"{1000 * late:.0f} ms, asked {w.asked} times")
    w = Winlist(); d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; call, was = w.call, native.uncover
    d.start = lambda path: [w.due.append((time.perf_counter() + s, h, t)) for s, h, t in ((.05, 8, "Calculator starts"), (.3, 9, "Calculator"))]
    def gone(tool, **how):
        if tool == "bring_to_front" and how["window_id"] == 8: stays or w.rows.pop(8, None); return dict(ok=False)
        return call(tool, **how)
    w.call, native.uncover, stays = gone, lambda h: False, False
    check("a first picture that is gone before it is in front: its window is waited for", d.open("calculator") == "Calculator" and w.fronted[-1][0] == 9)
    w = Winlist(); d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; call, w.call, stays = w.call, gone, True
    d.start = lambda path: w.due.append((time.perf_counter() + .05, 8, "Calculator"))
    try: d.open("calculator"); check("a window that Windows keeps behind is not called opened", False)
    except desktop.Stop as e: check("a window that Windows keeps behind is not called opened", "in front" in str(e))
    native.uncover = was
    check_foreground_window()
    print("all good" if not failed else f"{len(failed)} failed: {failed}"); sys.exit(bool(failed))


if __name__ == "__main__":
    main()
