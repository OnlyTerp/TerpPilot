"""Unusual kinds of PC: Windows on ARM, one inside another PC, one over Remote Desktop, one that somebody else is using just now.

    python lab/pc_arm_test.py          all against stand-ins. Changes nothing on this PC, opens nothing and never listens
"""
from here import ROOT
import ctypes, os, re, struct, sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import doctor
doctor.SHORT = True
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def told(do):
    """The lines that a part of the doctor writes."""
    doctor.rows.clear(); do(); return list(doctor.rows)


def python():
    real, seen = doctor.sysconfig.get_platform, {}
    try:
        for made in "win-amd64", "win-arm64", "win32":
            doctor.sysconfig.get_platform = lambda made=made: made; seen[made] = told(doctor.python)[0]
    finally: doctor.sysconfig.get_platform = real
    check("the Python for Intel and AMD is right", seen["win-amd64"]["ok"], seen)
    check("the one for ARM is not, and it says which one is", not seen["win-arm64"]["ok"] and "ARM" in seen["win-arm64"]["seen"] and "Intel and AMD" in seen["win-arm64"]["fix"], seen)
    check("a 32-bit one is not either, and nobody is told about ARM", not seen["win32"]["ok"] and "Intel" not in seen["win32"]["fix"], seen)
    text = (Path(doctor.HERE) / "install.ps1").read_text("utf-8-sig")
    check("the installer asks winget for that one by name", re.search(r"winget install -e --id Python\.Python\.3\.11 .*--architecture x64", text))


def report():
    real = doctor.registry, doctor.ctypes.windll.kernel32
    def pc(made, machine):
        def which(process, here, there): there._obj.value = machine; return 1
        doctor.registry = lambda path, *names: list(made) if path.endswith("BIOS") else real[0](path, *names)
        doctor.ctypes.windll.kernel32 = Fake(IsWow64Process2=which, IsProcessorFeaturePresent=real[1].IsProcessorFeaturePresent, GlobalMemoryStatusEx=real[1].GlobalMemoryStatusEx)
        return "\n".join(map(doctor.clean, doctor.this_pc()))
    try:
        snapdragon, cloud, mac, plain = pc(("LENOVO", "21N1"), 0xAA64), pc(("Microsoft Corporation", "Virtual Machine"), 0x8664), pc(("Parallels International GmbH.", "Parallels ARM Virtual Machine"), 0xAA64), pc(("Microsoft Corporation", "Surface Pro 9"), 0x8664)
    finally: doctor.registry, doctor.ctypes.windll.kernel32 = real
    check("the report says that the processor is an ARM", ", ARM," in snapdragon and "A virtual PC:" not in snapdragon, snapdragon)
    check("  and that a PC is a virtual one, and whose", "A virtual PC: Hyper-V, Windows 365 or Azure" in cloud and "A virtual PC: Parallels" in mac and ", ARM," in mac, (cloud, mac))
    # A display adapter can have "Virtual" in its name on a physical PC.
    check("  an ordinary Surface is neither, and its model stays out", ", ARM," not in plain and "A virtual PC:" not in plain and "Surface Pro 9" not in plain, plain)


def microphone():
    import winreg
    real, opened = doctor.ctypes.windll, winreg.OpenKey
    def nowhere(*a, **k): raise FileNotFoundError
    winreg.OpenKey = nowhere
    try:
        def pc(mikes, remote):
            doctor.ctypes.windll = Fake(winmm=Fake(waveInGetNumDevs=lambda: mikes), user32=Fake(GetSystemMetrics=lambda n: int(remote and n == 0x1000)))
            return told(lambda: doctor.microphone(dict(voice=dict(use="local"))))[-1]
        far, near, there = pc(0, True), pc(0, False), pc(1, True)
    finally: doctor.ctypes.windll, winreg.OpenKey = real, opened
    check("no microphone over Remote Desktop: it says where to let it through, not to plug one in", not far["ok"] and "Record from this computer" in far["fix"] and "Plug" not in far["fix"], far)
    check("  at the PC itself: plug one in; and one that came through is fine", "Plug one in" in near["fix"] and there["ok"], (near, there))


def away():
    import native
    from unittest.mock import patch

    # Use fixed SDK offsets, independently of the production ctypes declaration.
    calls_ok = []
    def pc(state=0, flags=1, *, level=1, size=232, sid=2, current=2, process=True, query=True, null=False):
        kept = ctypes.create_string_buffer(struct.pack("<iiiii", level, 0, sid, state, flags), 232)
        sessions, freed = [], []
        def identify(pid, out):
            out._obj.value = current
            return process
        def ask(server, session, what, p, n):
            sessions.append((server, session, what))
            if query and not null:
                p._obj.value, n._obj.value = ctypes.addressof(kept), size
            return query
        def free(p):
            freed.append(p.value)
        api = Fake(WTSQuerySessionInformationW=ask, WTSFreeMemory=free)
        with patch.object(native, "k", Fake(ProcessIdToSessionId=identify)), patch.object(native.c, "WinDLL", return_value=api):
            result = native.locked()
        asked = process and current not in (0, 0xFFFFFFFF)
        calls_ok.append(sessions == ([(None, current, 25)] if asked else [])
                        and freed == ([ctypes.addressof(kept)] if asked and query and not null else []))
        return result

    check("only an active unlocked session permits listening", pc() is False and pc(0, 0) is True)
    check("switching users or disconnecting stays blocked even with unknown flags", pc(4, 1) is True and pc(4, -1) is True)
    for state in range(1, 10):
        check(f"inactive session state {state} blocks listening", pc(state) is True)
    for case in (dict(flags=-1), dict(flags=2), dict(level=0), dict(level=2), dict(state=-1), dict(state=10),
                 dict(size=0), dict(size=8), dict(size=20), dict(size=200), dict(size=231), dict(sid=3),
                 dict(current=0), dict(current=0xFFFFFFFF), dict(process=False), dict(query=False), dict(null=True)):
        check(f"unknown session stays unknown for {case}", pc(**case) is None)
    check("query only this process's session and free each returned buffer once", all(calls_ok))


def black():
    import numpy as np
    import native, sight, system
    real, metrics = (native.locked, native.u, sight.capture, system.g), native.u.GetSystemMetrics
    window = Fake(at=dict(window_id=0), canvas=(0, 0, 40, 40)); sight.capture = lambda window: (np.zeros((40, 40, 3), np.uint8), (0, 0), 1.0, 1.0)
    system.g = Fake(**{n: getattr(real[3], n) for n in "CreateCompatibleDC CreateDIBSection SelectObject GdiFlush DeleteObject DeleteDC".split()}, BitBlt=lambda *a: 0)          # as Windows answers when there is no screen
    def pc(locked, remote):
        native.locked, native.u = lambda: locked, Fake(GetSystemMetrics=lambda n: int(remote) if n == 0x1000 else metrics(n))
        said = []
        for do in lambda: system.picture(box=(0, 0, 40, 40)), lambda: sight.Sight().shot(window):
            try: do(); said.append("a picture")
            except (system.Trouble, OSError) as e: said.append(str(e))
        return said
    try: shut, far, here = pc(True, True), pc(False, True), pc(False, False)
    finally: native.locked, native.u, sight.capture, system.g = real
    check("no picture behind the lock screen: it says that the PC is locked", all("locked" in x for x in shut), shut)
    check("no picture over Remote Desktop: it says to open its window", all("minimized" in x and "Remote Desktop" in x for x in far), far)
    check("  at the PC itself it is the window that does not let itself be captured, as before", here[0].startswith("the picture came out black") and not any("Remote" in x or "locked" in x for x in here), here)


def forget_meant():
    import time
    from pathlib import Path
    from types import SimpleNamespace
    import agents
    from agent_connect.hub import Hub

    class FakeHermes:
        name = "hermes"
        def forget(self, since):
            self.forgot = since
        def close(self):
            pass

    host = SimpleNamespace(data=Path.cwd(), push=lambda **kw: None, log=lambda *a, **kw: None,
                           say=lambda *a, **kw: None, know=lambda *a, **kw: None)
    hermes = FakeHermes()
    a = agents.Agents(host, Hub(dict(hermes=hermes)))
    try:
        now = time.time()
        # about_these([]) sets self.meant = (None, ts); forget() must not crash on None.get("app")
        a.meant = (None, now - 3600)
        msg, ok_ = a.forget(now - 600)
        check("forget with cleared meant=(None, ts) does not crash with Hermes", ok_ and hermes.forgot == now - 600, (msg, ok_))
        # forget(since) must clear recent meant, choices, and pending direct choice menu
        conv = dict(app="codex", id="x1", title="Secret", state="done", status="open", updated=now, extra="")
        a.about_these([conv])
        a.choices = (now, [conv], False)
        step = agents._Direct(a, "hermes", "ask", "check")
        step.offered_at = time.perf_counter_ns()
        a._direct_choice = (time.monotonic() + 60, step, [conv], "chat", None)
        gen = a._direct_generation
        a.forget(now - 60)
        check("forget clears recent meant, choices and pending direct choice",
              a.meant is None and a.choices is None and not a.direct_pending() and a._direct_generation > gen,
              (a.meant, a.choices, a.direct_pending(), a._direct_generation, gen))
    finally:
        a.close()


if __name__ == "__main__":
    for part in python, report, microphone, away, black, forget_meant:
        try: part()
        except Exception as e: check(part.__name__, False, repr(e))
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
