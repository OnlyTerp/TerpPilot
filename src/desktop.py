"""The desktop: which windows are open, which one the user means, and starting apps.

Only installed apps can be started, by name. There is no way to run a command or a file from here.
"""
import difflib
import json
import re
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import native
import page
import reflex
from pilot import Stop, Window

WIN = sys.platform == "win32"
BROWSERS = (
    {"chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "opera.exe", "chromium.exe", "arc.exe"}
    if WIN
    else {"google chrome", "safari", "arc", "brave browser", "microsoft edge", "firefox", "vivaldi", "opera", "chromium", "dia", "zen"}
)
FOLDERS = (
    {k: "shell:" + v for k, v in dict(downloads="Downloads", documents="Personal", desktop="Desktop", pictures="My Pictures", videos="My Video",
                                      music="My Music").items()}
    if WIN
    else {k: str(Path.home() / v) for k, v in dict(downloads="Downloads", documents="Documents", desktop="Desktop", pictures="Pictures", videos="Movies",
                                                   music="Music").items()}
)
HIDDEN = (
    {"cua-driver.exe", "textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe"}
    if WIN
    else {"cua-driver", "cuadriver", "windowserver", "dock", "controlcenter", "control center", "notificationcenter", "notification center",
          "spotlight", "loginwindow", "systemuiserver"}
)


def plain(name):
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\.(?:exe|app)$", "", name.casefold())).strip()


class Desktop:
    def __init__(self, hands, memory=None, eyes=None, mine=lambda pid: False, only=None):
        self.hands, self.memory, self.eyes, self.mine = hands, memory, eyes, mine
        self.only = only            # tests: the only processes that may be seen or touched
        self.front, self.numbers, self.apps = None, {}, None
        self.rolling = lambda: False    # is a page scrolling by itself right now
        self.seen = {}              # when each title was last in front, to know which of two Twitch tabs he means
        self.watching, self.opener = True, native.launch
        self.eager, self.warmed = False, None       # during a call: get each page read as soon as it is in front
        self.more = None            # anything else worth knowing, added by the call
        threading.Thread(target=self.watch, daemon=True).start()

    def allowed(self, pid):
        return pid in self.only if self.only is not None else not self.mine(pid)

    def watch(self):
        """Remember the last window the user worked in, so clicking on TerpPilot itself does not change the target."""
        while self.watching:
            hwnd = native.foreground_window()
            if hwnd and hwnd != self.front:
                pid = native.window_pid(hwnd)
                if pid and self.allowed(pid):
                    self.front = hwnd
            if self.front:
                self.notice(self.front)
            if self.eager and self.apps is None:
                self.installed()                    # nearly a second, so not when he asks for one
            if self.eager and self.front:
                self.warm(self.front)
            time.sleep(.2)

    def notice(self, hwnd):
        raw = native.window_title(hwnd)
        title = reflex.bare(page.tab_name(re.sub(r" - (?:Google Chrome|Microsoft\W+Edge|Brave)$", "", raw)))
        self.seen.pop(title, None)
        self.seen[title] = time.time()
        while len(self.seen) > 200:
            self.seen.pop(next(iter(self.seen)))

    def warm(self, hwnd):
        """A browser only describes a page once somebody asks, and that takes a moment. So ask before the user does."""
        raw = native.window_title(hwnd)
        now = (hwnd, raw)
        if now != self.warmed and native.is_window(hwnd) and page.modern(hwnd):
            self.warmed = now
            try:
                page.Page(None, 0, hwnd).read()
            except Exception:       # it is only a head start
                pass

    def windows(self):
        r = self.hands.call("list_windows")
        if not r["ok"]:
            raise Stop("cannot list the windows: " + r["text"][:200])
        found = [x for x in r["data"].get("windows", [])
                 if x.get("title") and x["title"] != "Program Manager" and (x.get("app_name") or "").casefold() not in HIDDEN
                 and (x.get("is_on_screen", True) or x.get("minimized")) and (x.get("bounds") or {}).get("width", 0) > 60
                 and self.allowed(x["pid"])]
        found.sort(key=lambda x: (x["window_id"] != self.front, bool(x.get("minimized")), -(x.get("z_index") or 0)))
        for x in found:
            self.numbers.setdefault(x["window_id"], len(self.numbers) + 1)
        return found

    def at(self, x):
        made = (page.Page if page.modern(x["window_id"]) else Window)(self.hands, x["pid"], x["window_id"], self.memory, self.eyes)
        made.app = x.get("app_name", "")
        return made

    def front_of(self, x):
        self.hands.call("bring_to_front", pid=x["pid"], window_id=x["window_id"])
        self.front = x["window_id"]
        return self.at(x)

    def current(self):
        found = self.windows()
        return self.at(found[0]) if found and not found[0].get("minimized") else None

    def describe(self, window=None):
        here = window.at["window_id"] if window else None
        lines, browsers = [], 0
        for x in self.windows()[:30]:
            row = dict(window=self.numbers[x["window_id"]], app=x.get("app_name", ""), title=page.tab_name(x["title"])[:100])
            if x["window_id"] == here:
                row["current"] = True
            elif (x.get("app_name") or "").casefold() in BROWSERS and browsers < 4:
                browsers += 1
                tabs = page.tabs(x["window_id"])
                if tabs:
                    row["tabs"] = {t["id"]: t["label"][:80] for t in tabs[:40]}
            lines.append(json.dumps(row, ensure_ascii=False))
        return "Open windows:\n" + "\n".join(lines) + (self.more() if self.more else "")

    def view(self, number, show=False):
        for x in self.windows():
            if self.numbers[x["window_id"]] == number:
                return self.front_of(x).read() if show else self.at(x)
        raise Stop(f"there is no window {number}")

    # ---- the browser ------------------------------------------------------
    def tab(self, number, id, current=None, stay=True):
        """Show one open tab, and make sure it really is the one showing."""
        x = next((x for x in self.windows() if (self.numbers[x["window_id"]] == number if number is not None else
                                                current is not None and x["window_id"] == current.at["window_id"])), None)
        if x is None:
            raise Stop(f"there is no window {number}")
        hit = next((t for t in page.tabs(x["window_id"]) if t["id"] == id), None)
        if hit is None:
            raise Stop(f"window {number} has no tab {id}")
        made = self.front_of(x)
        made.click(hit)
        end = time.perf_counter() + 3
        while time.perf_counter() < end:
            if next((t["selected"] for t in page.tabs(x["window_id"]) if t["id"] == id), False):
                return made.settle(1.5) if stay else made.read()
            time.sleep(.05)
        raise Stop(f"the tab {hit['label'][:60]!r} did not come up")

    def go(self, url, stay=True, current=None):
        """Open an address in the user's own browser and wait for the page. A new tab, unless this site is the one in front."""
        parts = urlsplit(url if "//" in url else "https://" + url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or re.search(r"[\s\"<>|^`]", parts.geturl()):
            raise Stop("that is not a web address I can open")
        browsers = lambda: [x for x in self.windows() if (x.get("app_name") or "").casefold() in BROWSERS]
        site = lambda host: ".".join((host or "").casefold().removeprefix("www.").split(".")[-2:]).replace("twitter.com", "x.com")
        if current is not None and hasattr(current, "visit") and current.app.casefold() in BROWSERS:
            current.read()
            if site(urlsplit(current.url).hostname) == site(parts.hostname):        # already on this site: stay in the same tab
                current.visit(parts.geturl())
                return current.settle(1.2) if stay else current
        if not WIN:
            self.opener(parts.geturl())
            end = time.perf_counter() + 8
            while time.perf_counter() < end:
                time.sleep(.2)
                found = browsers()
                if found:
                    front = native.foreground_window()
                    pick = next((x for x in found if x["window_id"] == front), found[0])
                    return self.front_of(pick).read()
            raise Stop("the browser did not open")
        before = {(x["window_id"], t["id"]) for x in browsers() for t in page.tabs(x["window_id"])}
        self.opener(parts.geturl())
        end = time.perf_counter() + 12
        while time.perf_counter() < end:
            time.sleep(.05)
            for x in browsers():
                new = [t for t in page.tabs(x["window_id"]) if (x["window_id"], t["id"]) not in before]
                if not new:
                    continue
                made = self.front_of(x)
                if not any(t["selected"] for t in new):
                    made.click(new[-1])
                while time.perf_counter() < end:
                    try:
                        made.read()
                    except Stop:
                        pass
                    if made.url.startswith("http") and (len(made.body) > 1 or not stay):
                        return made.settle(1.2) if stay else made
                    if made.url.startswith("chrome-error"):
                        raise Stop(f"{parts.hostname} did not load")
                    time.sleep(.08)
                raise Stop(f"{parts.hostname} is taking too long to load")
        raise Stop("the browser did not open a new tab")

    def folder(self, name):
        before = {x["window_id"] for x in self.windows()}
        native.launch(FOLDERS[name])
        end = time.perf_counter() + 6
        target_app = "explorer.exe" if WIN else "finder"
        while time.perf_counter() < end:
            for x in self.windows():
                if (x.get("app_name") or "").casefold() == target_app and (x["window_id"] not in before or x["window_id"] == native.foreground_window()):
                    return self.front_of(x)
            time.sleep(.1)
        raise Stop(f"the {name} folder did not open")

    def installed(self):
        if self.apps is None:
            r = self.hands.call("list_apps")
            self.apps = {plain(a["name"]): a for a in r["data"].get("apps", [])
                         if a.get("name") and (a.get("launch_path") or a.get("bundle_id") or a.get("path"))}
        return self.apps

    def elsewhere(self, pick, here=None):
        """A tab in another browser window, as (window number, tab). With several, the window that was used last."""
        found = [(self.numbers[x["window_id"]], t) for x in self.windows()
                 if (x.get("app_name") or "").casefold() in BROWSERS and x["window_id"] != here for t in [pick(page.tabs(x["window_id"]))] if t]
        return found[0] if found else None

    def running(self, name):
        """The one open window of that app, if there is exactly one and it is not a browser with all its tabs."""
        want = plain(name)
        hits = [x for x in self.windows() if (x.get("app_name") or "").casefold() not in BROWSERS and
                (want in (plain(x.get("app_name", "")), plain(x["title"])) or plain(x["title"]).endswith(" " + want))]
        return hits[0] if len(hits) == 1 else None

    def has(self, name):
        """Is there exactly one app this can mean, running or installed?"""
        want = plain(name)
        if any(want in (plain(x.get("app_name", "")), plain(x.get("app_name", "")).removesuffix(" exe")) for x in self.windows()):
            return True
        self.installed()
        return want in self.apps or sum(k.endswith(" " + want) for k in self.apps) == 1

    def open(self, name):
        want = plain(name)
        if not want or re.search(r"[\\/:]", name):
            raise Stop("that is not the name of an app")
        if want.removeprefix("my ").removesuffix(" folder") in FOLDERS:
            return self.folder(want.removeprefix("my ").removesuffix(" folder"))
        running = [x for x in self.windows() if want in (plain(x.get("app_name", "")), plain(x["title"])) or
                   plain(x["title"]).endswith(" " + want)]
        if running:
            return self.front_of(running[0])
        self.installed()
        near = [k for k in self.apps if k == want] or [k for k in self.apps if k.startswith(want + " ") or k.endswith(" " + want)] \
            or difflib.get_close_matches(want, self.apps, 1, .8)
        if len(near) > 1:
            near.sort(key=len)
        if not near:
            raise Stop(f"no installed app is called {name!r}")
        app, before = self.apps[near[0]], {x["window_id"] for x in self.windows()}
        if not WIN and app.get("bundle_id"):
            self.hands.call("launch_app", bundle_id=app["bundle_id"])
        else:
            native.launch(app.get("launch_path") or app.get("path") or app["name"])
        end = time.perf_counter() + 12
        while time.perf_counter() < end:
            for x in self.windows():
                if x["window_id"] not in before and (want in plain(x["title"]) or want in plain(x.get("app_name", "")) or
                                                     near[0] in plain(x["title"])):
                    return self.front_of(x)
            time.sleep(.15)
        raise Stop(f"{app['name']} was started, but its window did not appear")
