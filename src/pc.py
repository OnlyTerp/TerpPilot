"""The PC itself: sound, whatever is playing, the window in front, timers, and what TerpPilot remembers.

Everything here is done and then read back by this program, so "done" is a fact and not a guess.
"""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import native

MEDIA = {"play", "pause", "next", "previous"}
SOUND = {"volume", "louder", "quieter", "mute", "unmute"}
FRAME = {"minimize": 6, "maximize": 3, "restore": 9}


class Trouble(Exception):
    pass


if sys.platform == "win32":
    from native import u, w

    class Player:
        """A warm helper that talks to Windows' own media controls, so it works for Spotify, YouTube and anything else that plays."""

        def __init__(self):
            self.p, self.lock, self.lines = None, threading.Lock(), None

        def ask(self, what, wait=5):
            with self.lock:
                if self.p is None or self.p.poll() is not None:
                    exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
                    self.p = subprocess.Popen([str(exe), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                                               str(Path(__file__).with_name("player.ps1"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                              stderr=subprocess.DEVNULL, creationflags=0x08000000)
                    self.lines = lines = queue.Queue()
                    threading.Thread(target=lambda out=self.p.stdout: [lines.put(x) for x in out], daemon=True).start()
                    wait += 8
                try:
                    self.p.stdin.write(what.encode() + b"\n")
                    self.p.stdin.flush()
                    r = json.loads(self.lines.get(timeout=wait))
                except (OSError, ValueError, queue.Empty):
                    self.p.kill()
                    raise Trouble("Windows' media controls did not answer")
            if not r.pop("ok"):
                raise Trouble(r.get("why") or "that did not work")
            return r

        def close(self):
            if self.p:
                self.p.kill()

    player = Player()

    def playing():
        """What is playing: dict(title, by, playing), or nothing."""
        try:
            return player.ask("now")
        except Trouble:
            return {}

    def media(act):
        player.ask(act)

    def speaker():
        import page
        page.client()
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        d = AudioUtilities.GetSpeakers()
        if hasattr(d, "EndpointVolume"):
            return d.EndpointVolume
        return d.Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume)

    def volume():
        try:
            s = speaker()
            return round(100 * s.GetMasterVolumeLevelScalar()), bool(s.GetMute())
        except Exception:
            return None

    def sound(act, to=None):
        s = speaker()
        if act in ("mute", "unmute"):
            s.SetMute(act == "mute", None)
            if bool(s.GetMute()) != (act == "mute"):
                raise Trouble("the sound did not change")
            return
        now = round(100 * s.GetMasterVolumeLevelScalar())
        want = now + 10 if act == "louder" else now - 10 if act == "quieter" else int(float(to))
        want = max(0, min(100, want))
        s.SetMasterVolumeLevelScalar(want / 100, None)
        if want:
            s.SetMute(False, None)
        if abs(round(100 * s.GetMasterVolumeLevelScalar()) - want) > 1:
            raise Trouble("the volume did not change")

    def frame(act, window_id):
        if act == "close":
            u.PostMessageW(w.HWND(window_id), 0x10, 0, 0)
            end = time.time() + 2.5
            while time.time() < end:
                if not u.IsWindow(w.HWND(window_id)) or not u.IsWindowVisible(w.HWND(window_id)):
                    return
                time.sleep(.05)
            raise Trouble("the window is still open; it may be asking something first")
        u.ShowWindowAsync(w.HWND(window_id), FRAME[act])
        end = time.time() + 1.5
        while time.time() < end:
            small, big = bool(u.IsIconic(w.HWND(window_id))), bool(u.IsZoomed(w.HWND(window_id)))
            if small if act == "minimize" else big if act == "maximize" else not small and not big:
                return
            time.sleep(.04)
        raise Trouble("the window did not change")

    def screens():
        found = []

        class Info(native.c.Structure):
            _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]

        def visit(handle, *_):
            i = Info(size=native.c.sizeof(Info))
            u.GetMonitorInfoW(w.HMONITOR(handle), native.c.byref(i))
            found.append((handle, i.all, i.work, bool(i.flags & 1)))
            return True
        u.EnumDisplayMonitors(None, None, native.c.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, native.c.POINTER(w.RECT), w.LPARAM)(visit), 0)
        return sorted(found, key=lambda s: s[1].left)

    def screen_of(window_id):
        u.MonitorFromWindow.restype = w.HMONITOR
        return u.MonitorFromWindow(w.HWND(window_id), 2)

    def covers(window_id):
        r, now = w.RECT(), next((s for s in screens() if s[0] == screen_of(window_id)), None)
        u.GetWindowRect(w.HWND(window_id), native.c.byref(r))
        return bool(now) and (r.left, r.top, r.right, r.bottom) == (now[1].left, now[1].top, now[1].right, now[1].bottom)

    def pick_screen(all_, now, where):
        if len(all_) < 2:
            raise Trouble("there is only one screen")
        at, main = next(i for i, s in enumerate(all_) if s[0] == now), next(i for i, s in enumerate(all_) if s[3])
        away = [i for i in range(len(all_)) if i != at]
        where = str(where or "over").split()[0]
        if where in ("main", "primary", "first") or where == "over" and at != main:
            return all_[main]
        if where == "second" and at == main:
            away = [i for i in away if i != main]
        if where == "second" and at != main and len(all_) == 2:
            return all_[at]
        if where in ("left", "right"):
            side = [i for i in away if (i < at) == (where == "left")]
            if not side:
                return all_[0 if where == "left" else -1]
            return all_[max(side) if where == "left" else min(side)]
        return all_[away[0]]

    def shift(window_id, where):
        h, to = w.HWND(window_id), pick_screen(screens(), screen_of(window_id), where)
        if screen_of(window_id) == to[0] and not u.IsIconic(h):
            return
        full, r, area = bool(u.IsZoomed(h)), w.RECT(), to[2]
        if full or u.IsIconic(h):
            u.ShowWindow(h, 4)
        rect = lambda: (u.GetWindowRect(h, native.c.byref(r)), (r.right - r.left, r.bottom - r.top))[1]
        wide, high = rect()
        u.SetWindowPos(h, None, area.left + 40, area.top + 40, 0, 0, 0x11)
        time.sleep(.05)
        wide, high = (min(a, b) for a, b in zip(rect(), (area.right - area.left, area.bottom - area.top)))
        u.SetWindowPos(h, None, (area.left + area.right - wide) // 2, (area.top + area.bottom - high) // 2, wide, high, 0x10)
        if full:
            u.ShowWindowAsync(h, 3)
        end = time.time() + 1.5
        while time.time() < end:
            if screen_of(window_id) == to[0] and bool(u.IsZoomed(h)) == full:
                return
            time.sleep(.03)
        raise Trouble("the window did not move")

else:
    class Player:
        def close(self):
            pass

    player = Player()

    def _osascript(script, timeout=3):
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            raise Trouble((r.stderr or "osascript failed").strip()[:160])
        return r.stdout.strip()

    def playing():
        """What is playing in Music or Spotify on macOS, or {}."""
        for app_name in ("Spotify", "Music"):
            try:
                out = _osascript(
                    f'if application "{app_name}" is running then\n'
                    f'  tell application "{app_name}"\n'
                    f'    set st to (player state as string)\n'
                    f'    if st is "playing" or st is "paused" then\n'
                    f'      return st & "\t" & (name of current track) & "\t" & (artist of current track)\n'
                    f'    end if\n'
                    f'  end tell\n'
                    f'end if',
                    timeout=1.5,
                )
                if out and "\t" in out:
                    st, title, by = (out.split("\t") + ["", ""])[:3]
                    return dict(title=title, by=by, playing=st == "playing")
            except Exception:
                continue
        return {}

    def media(act):
        verb = {"play": "play", "pause": "pause", "next": "next track", "previous": "previous track"}.get(act)
        if not verb:
            raise Trouble(f"unknown media action {act!r}")
        for app_name in ("Spotify", "Music"):
            try:
                running = _osascript(f'application "{app_name}" is running', timeout=1.5)
                if running == "true":
                    _osascript(f'tell application "{app_name}" to {verb}', timeout=2)
                    return
            except Exception:
                continue
        raise Trouble("no supported media player is running (Spotify or Music)")

    def volume():
        try:
            out = _osascript("set s to get volume settings\nreturn (output volume of s) & \",\" & (output muted of s)", timeout=1.5)
            parts = [p.strip() for p in out.split(",")]
            return int(parts[0]), parts[1].lower() == "true"
        except Exception:
            return None

    def sound(act, to=None):
        if act in ("mute", "unmute"):
            muted = "true" if act == "mute" else "false"
            _osascript(f"set volume output muted {muted}")
            now = volume()
            if now is None or now[1] != (act == "mute"):
                raise Trouble("the sound did not change")
            return
        cur = volume()
        now = cur[0] if cur else 50
        want = now + 10 if act == "louder" else now - 10 if act == "quieter" else int(float(to))
        want = max(0, min(100, want))
        cmd = f"set volume output volume {want}" + (" output muted false" if want else "")
        _osascript(cmd)

    def _ax_window(window_id):
        import ApplicationServices as AS
        pid = native.window_pid(window_id)
        if not pid:
            return None
        app_ref = AS.AXUIElementCreateApplication(pid)
        err, windows = AS.AXUIElementCopyAttributeValue(app_ref, "AXWindows", None)
        if err or not windows:
            return None
        title = native.window_title(window_id)
        for win in windows:
            err_t, t = AS.AXUIElementCopyAttributeValue(win, "AXTitle", None)
            if not err_t and str(t or "") == title:
                return win
        return windows[0]

    def frame(act, window_id):
        import ApplicationServices as AS
        win = _ax_window(window_id)
        if win is None:
            raise Trouble("could not access that window")
        if act == "close":
            err, btn = AS.AXUIElementCopyAttributeValue(win, "AXCloseButton", None)
            if not err and btn:
                AS.AXUIElementPerformAction(btn, "AXPress")
                return
            raise Trouble("this window has no close button")
        if act == "minimize":
            AS.AXUIElementSetAttributeValue(win, "AXMinimized", True)
        elif act == "restore":
            AS.AXUIElementSetAttributeValue(win, "AXMinimized", False)
            AS.AXUIElementSetAttributeValue(win, "AXFullScreen", False)
        elif act == "maximize":
            err, btn = AS.AXUIElementCopyAttributeValue(win, "AXZoomButton", None)
            if not err and btn:
                AS.AXUIElementPerformAction(btn, "AXPress")
            else:
                all_s = screens()
                if all_s:
                    _, _, work, _ = all_s[0]
                    _set_ax_frame(win, work["left"], work["top"], work["right"] - work["left"], work["bottom"] - work["top"])

    def _set_ax_frame(win, x, y, width, height):
        import ApplicationServices as AS
        import Quartz
        pos = AS.AXValueCreate(AS.kAXValueCGPointType, Quartz.CGPointMake(x, y))
        size = AS.AXValueCreate(AS.kAXValueCGSizeType, Quartz.CGSizeMake(width, height))
        AS.AXUIElementSetAttributeValue(win, "AXPosition", pos)
        AS.AXUIElementSetAttributeValue(win, "AXSize", size)

    def screens():
        from AppKit import NSScreen
        all_s = NSScreen.screens() or []
        if not all_s:
            return []
        primary_h = float(all_s[0].frame().size.height)
        found = []
        for idx, s in enumerate(all_s):
            f = s.frame()
            v = s.visibleFrame()
            full = dict(left=int(f.origin.x), top=int(primary_h - f.origin.y - f.size.height),
                        right=int(f.origin.x + f.size.width), bottom=int(primary_h - f.origin.y))
            work = dict(left=int(v.origin.x), top=int(primary_h - v.origin.y - v.size.height),
                        right=int(v.origin.x + v.size.width), bottom=int(primary_h - v.origin.y))
            found.append((idx, full, work, idx == 0))
        return sorted(found, key=lambda s: s[1]["left"])

    def screen_of(window_id):
        info = native._window_info(window_id)
        if not info:
            return 0
        b = info.get("kCGWindowBounds") or {}
        cx = float(b.get("X", 0)) + float(b.get("Width", 0)) / 2
        cy = float(b.get("Y", 0)) + float(b.get("Height", 0)) / 2
        for idx, full, _, _ in screens():
            if full["left"] <= cx < full["right"] and full["top"] <= cy < full["bottom"]:
                return idx
        return 0

    def covers(window_id):
        info = native._window_info(window_id)
        if not info:
            return False
        b = info.get("kCGWindowBounds") or {}
        now = next((s for s in screens() if s[0] == screen_of(window_id)), None)
        if not now:
            return False
        f = now[1]
        return (int(b.get("X", 0)), int(b.get("Y", 0)), int(b.get("X", 0) + b.get("Width", 0)),
                int(b.get("Y", 0) + b.get("Height", 0))) == (f["left"], f["top"], f["right"], f["bottom"])

    def pick_screen(all_, now, where):
        if len(all_) < 2:
            raise Trouble("there is only one screen")
        at = next((i for i, s in enumerate(all_) if s[0] == now), 0)
        main = next((i for i, s in enumerate(all_) if s[3]), 0)
        away = [i for i in range(len(all_)) if i != at]
        where = str(where or "over").split()[0]
        if where in ("main", "primary", "first") or where == "over" and at != main:
            return all_[main]
        if where == "second" and at == main:
            away = [i for i in away if i != main]
        if where == "second" and at != main and len(all_) == 2:
            return all_[at]
        if where in ("left", "right"):
            side = [i for i in away if (i < at) == (where == "left")]
            if not side:
                return all_[0 if where == "left" else -1]
            return all_[max(side) if where == "left" else min(side)]
        return all_[away[0]]

    def shift(window_id, where):
        to = pick_screen(screens(), screen_of(window_id), where)
        win = _ax_window(window_id)
        if win is None:
            raise Trouble("could not access that window")
        area = to[2]
        info = native._window_info(window_id) or {}
        b = info.get("kCGWindowBounds") or {}
        w_cur = min(int(b.get("Width", 900)), area["right"] - area["left"])
        h_cur = min(int(b.get("Height", 700)), area["bottom"] - area["top"])
        x = (area["left"] + area["right"] - w_cur) // 2
        y = (area["top"] + area["bottom"] - h_cur) // 2
        _set_ax_frame(win, x, y, w_cur, h_cur)


class Notes:
    """Short facts, one per line, in a plain file the user can read and edit."""

    def __init__(self, path):
        self.path = Path(path)

    def all(self):
        try:
            return [x[2:].strip() for x in self.path.read_text("utf-8").splitlines() if x.startswith("- ")]
        except OSError:
            return []

    def save(self, notes):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".new")
        new.write_text("".join(f"- {n}\n" for n in notes), "utf-8")
        new.replace(self.path)

    def add(self, note):
        note = re.sub(r"\s+", " ", str(note)).strip()[:400]
        if not note:
            raise Trouble("there was nothing to remember")
        old = self.all()
        if note.casefold() not in [n.casefold() for n in old]:
            self.save(old + [note])

    def drop(self, note):
        """Forget one note, given word for word."""
        old = self.all()
        left = [n for n in old if n.casefold() != str(note).strip().casefold()]
        if len(left) == len(old):
            raise Trouble(f"there is no note {str(note)[:80]!r}")
        self.save(left)


class Timers:
    """Timers and reminders. Kept in a file, so closing TerpPilot does not lose them; they ring while it is open."""

    def __init__(self, path, ring):
        self.path, self.ring, self.lock = Path(path), ring, threading.Lock()
        try:
            self.list = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            self.list = []
        threading.Thread(target=self.watch, daemon=True).start()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.list, ensure_ascii=False), "utf-8")

    def add(self, seconds, what):
        seconds = float(seconds)
        if not 1 <= seconds <= 30 * 86400:
            raise Trouble("that is not a time I can set")
        with self.lock:
            self.list.append(dict(at=time.time() + seconds, what=str(what or "Timer")[:120]))
            self.save()

    def cancel(self, what):
        with self.lock:
            hit = [t for t in self.list if str(what).casefold() in t["what"].casefold()] or (self.list if len(self.list) == 1 else [])
            if len(hit) != 1:
                raise Trouble("I could not tell which timer you mean" if self.list else "no timer is running")
            self.list.remove(hit[0])
            self.save()

    def describe(self):
        return [f"{t['what']} at {time.strftime('%I:%M %p', time.localtime(t['at'])).lstrip('0')}" for t in sorted(self.list, key=lambda t: t["at"])]

    def watch(self):
        while True:
            time.sleep(.25)
            with self.lock:
                due = [t for t in self.list if t["at"] <= time.time()]
                if due:
                    self.list = [t for t in self.list if t not in due]
                    self.save()
            for t in due:
                self.ring(t["what"], time.time() - t["at"])
