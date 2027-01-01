"""Sliders, lists and switches in Windows' own Settings: each is set to something else, read back from Windows, and put back. It opens Settings and changes them for a moment, so not on a PC in use.

    python lab/settings_test.py
"""
from here import LAB, ROOT
import os, subprocess, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import win32gui
import desktop, gaming, hands, knobs, native, pilot
PAGES = {"mousetouchpad": [("Slider", "Mouse pointer speed", "7"), ("Slider", "Lines to scroll at a time", "5"), ("ComboBox", "Primary mouse button", "Right"), ("ComboBox", "Roll the mouse wheel to scroll", "One screen at a time")],
         "colors": [("ComboBox", "Choose your mode", "Dark"), ("Button", "Transparency effects", None)], "notifications": [("Button", "Do not disturb", None)], "easeofaccess-display": [("Slider", "Text size", "120%")]}
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:300]}", flush=True)


def shown():
    out = []; win32gui.EnumWindows(lambda h, _: out.append(h) if win32gui.IsWindowVisible(h) and native.kind(h) == "ApplicationFrameWindow" else None, None); return out


H = hands.Hands("settings"); H.call("set_agent_cursor_enabled", enabled=False); D = desktop.Desktop(H); cards = []
L = pilot.TerpPilot(H, None, lambda what, *a, **k: cards.append(what) or False); L.desktop = D
try:
    for page, some in PAGES.items():
        subprocess.Popen(["explorer.exe", "ms-settings:" + page]); w, end = None, time.time() + 15
        while time.time() < end:
            time.sleep(1)
            for h in shown():
                w = D.at(dict(window_id=h, pid=gaming.owner(h), app_name=hands.program(gaming.owner(h)))); w.read()
                if any(r.get("label") == some[0][1] for r in w.rows.values()): break
            else: continue
            break
        check(f"{page}: it is known as Windows' own Settings", w and knobs.windows_settings(w))
        if not w: continue
        find = lambda role, label: next(((i, r) for i, r in w.read().rows.items() if (r["role"], r.get("label")) == (role, label)), (None, {}))
        for role, label, new in some:
            i, r = find(role, label); was = r.get("selected") if new is None else r.get("value"); first = True
            for goal in (new, was):
                L.goal = L.spoken = L.order = f"Turn {'off' if r.get('selected') else 'on'} {label}." if new is None else f"Set {label} to {goal}."; L.steps, L.window = [], w; cards.clear(); why = ""
                try: L.act(dict(do="click", id=i) if new is None else dict(do="set", id=i, value=str(goal)), w)
                except Exception as e: why = f"{type(e).__name__}: {e}"
                time.sleep(.7); i, r = find(role, label); now = r.get("selected") if new is None else str(r.get("value"))
                check(f"{label}: {goal if new is not None else 'the other way' if first else 'and back'}", (now is not None and (now != was) == first if new is None else now.rstrip("%") == str(goal).rstrip("%")) and not cards, (now, why, cards)); first = False
        if page == "mousetouchpad":
            i, r = find("ComboBox", "Primary mouse button"); why = ""
            try: L.act(dict(do="set", id=i, value="Middle"), w)
            except Exception as e: why = str(e)
            check("a choice that is not there: it is told those that are", "Left" in why and "Right" in why and find("ComboBox", "Primary mouse button")[1].get("value") == r.get("value"), why)
finally:
    subprocess.run(["taskkill", "/F", "/IM", "SystemSettings.exe"], capture_output=True); H.close()
print(f"\n{good} good, {bad} bad", flush=True); sys.stdout.flush(); os._exit(bool(bad))
