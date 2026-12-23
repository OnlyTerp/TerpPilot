"""Is everything here that TerpPilot needs? Every line says PASS, or FIX with what to do.

    .venv/bin/python src/doctor.py               (macOS) / .venv/Scripts/python src/doctor.py (Windows)
    ... src/doctor.py --ask                      also asks the chosen model one small question
    ... src/doctor.py --json                     {"ok": ..., "checks": [{"name", "ok", "needed", "seen", "fix"}]}

Ends with 0 when nothing that is needed is missing. A local model is always asked, because it costs nothing.
"""
import argparse
import importlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
rows = []
QUIET = dict(capture_output=True, text=True, encoding="utf-8", errors="replace", **(dict(creationflags=0x08000000) if WIN else {}))


def row(name, ok, seen="", fix="", needed=True):
    rows.append(dict(name=name, ok=bool(ok), needed=needed, seen=str(seen), fix="" if ok else fix))
    if not SHORT:
        print(f"    {'PASS' if ok else 'FIX ' if needed else 'NOTE'}  {name}{': ' + str(seen) if seen else ''}{'' if ok else chr(10) + '          ' + fix}", flush=True)
    return bool(ok)


def packages():
    want = (
        "aiohttp anthropic comtypes cv2 faster_whisper mcp numpy openai PIL psutil pycaw pynvml win32api winrt.windows.media.ocr"
        if WIN
        else "aiohttp anthropic cv2 faster_whisper mcp numpy openai PIL psutil AppKit Quartz ApplicationServices Vision"
    )
    missing = []
    for name in want.split():
        try:
            importlib.import_module(name)
        except Exception as e:                  # a broken one counts as missing
            missing.append(f"{name} ({type(e).__name__})")
    fix = "Run install.cmd again, or: python -m pip install -r requirements.txt" if WIN else "Run ./install.sh, or: .venv/bin/python -m pip install -r requirements.txt"
    return row("Python packages", not missing, ", ".join(missing), fix)


def hands():
    import hands as h
    driver = h.find_driver()
    install_fix = (
        "In PowerShell: irm https://cua.ai/driver/install.ps1 | iex"
        if WIN
        else 'In Terminal: /bin/bash -c "$(curl -fsSL https://cua.ai/driver/install.sh)"'
    )
    if not row("Cua Driver, for clicks and typing", driver.is_file(), str(driver) if driver.is_file() else "", install_fix):
        return
    if MAC:
        try:
            p = subprocess.run([str(driver), "permissions", "status", "--json"], capture_output=True, text=True, timeout=10)
            if p.returncode == 0 and p.stdout.strip().startswith("{"):
                perms = json.loads(p.stdout)
                row(
                    "macOS Accessibility permission",
                    bool(perms.get("accessibility")),
                    "granted" if perms.get("accessibility") else "missing",
                    "Run: cua-driver permissions grant",
                )
                row(
                    "macOS Screen Recording permission",
                    bool(perms.get("screen_recording")),
                    "granted" if perms.get("screen_recording") else "missing",
                    "Run: cua-driver permissions grant",
                    needed=False,
                )
        except Exception:
            pass
    one = None
    try:
        one = h.Hands("doctor", driver=driver)
        res = one.call("list_windows")
        n = len(res["data"].get("windows", []))
        fix = (
            "Sign in to Windows normally (not over SSH), then try again"
            if WIN
            else "Start daemon with: open -n -g -a CuaDriver --args serve  (and grant permissions via cua-driver permissions grant)"
        )
        row("Cua Driver answers", n > 0, f"sees {n} windows", fix)
    except Exception as e:
        row("Cua Driver answers", False, repr(e)[:160], "Run: cua-driver doctor")
    finally:
        if one:
            one.close()


def signed_in(use):
    import accounts
    name, app = accounts.NAMES[use], accounts.PROGRAMS[use]
    how = accounts.state(use)
    if row(app, how != "missing", "", "Run install again. It offers to install it"):
        start_cmd = "start.cmd" if WIN else "./start.sh"
        row(f"Signed in to {name}", how in ("in", "unknown"), "it does not say, so the first call will tell" if how == "unknown" else "",
            f"Run {start_cmd} and click Sign in{'. Codex uses an API key now, which costs per use' if how == 'key' else ''}")


def mind(role, m, ask):
    """One brain. The question is as long as a real one, because that is where local servers go wrong."""
    import brain
    import parts
    name = dict(brain="Brain", thinker="Thinker")[role] + f", {parts.called(m['model'])}"
    if m["use"] == "api" and not row(f"Key in {m['key']}", os.environ.get(m["key"]), "", f"Set the environment variable {m['key']}, then open a new window. Never write the key into a file here"):
        return
    if m["use"] == "local":
        import configure
        have = configure.models(m["address"])
        if not row(f"Model server at {m['address']}", have is not None, "", "Start it. docs/LOCAL.md shows how for Ollama, LM Studio, llama.cpp and vLLM"):
            return
        if not row(f"It has {m['model']}", not have or m["model"] in have or m["model"] + ":latest" in have, "", f"It has: {', '.join(have) or 'nothing'}. Choose one with: python src/configure.py"):
            return
    if not (ask or m["use"] == "local"):
        return
    b = None
    try:
        lines = "\n".join(f"Row {i}: nothing to see here, this only fills the space that a real request takes." for i in range(700 if m["use"] == "local" else 5))
        b = brain.make(role, "The word for today is MANGO. Everything after this is filler.\n" + lines, setup={role: m})
        first = b.ask("What is the word for today? Answer with that one word.")
        t = time.perf_counter()
        b.ask("And once more, the same word.")
        again = time.perf_counter() - t
        row(name, "MANGO" in first["final"].upper(), f"first answer {first['total'] / 1000:.1f} s, next {again:.1f} s" if "MANGO" in first["final"].upper() else first["final"][:80],
            f"It did not see the start of a long request. Give it a context of {m.get('context') or 32768:,} tokens or more in its server")
        if m["use"] == "local" and again > 6:
            row("Fast enough to talk to", False, f"{again:.1f} s for one word", "Use a smaller model, or check that it runs fully on the graphics card (Ollama: ollama ps)", needed=False)
    except Exception as e:
        row(name, False, brain.plainly(e) if not isinstance(e, ValueError) else repr(e)[:160], "Check the lines above and docs/LOCAL.md" if m["use"] == "local" else "Check the sign-in or the key, and the model name")
    finally:
        if b:
            b.close()


def ears(s):
    import ears as e
    want = s["ears"]["use"]
    if want == "off" or s["voice"]["use"] == "none":
        return
    try:
        t = time.perf_counter()
        model = e.load(want, s["ears"]["device"])
        where = model.model.device
        row("Speech recognition on this PC", True, f"{'on the graphics card' if where == 'cuda' else 'on the processor'}, loads in {time.perf_counter() - t:.1f} s")
        if WIN and where != "cuda" and s["ears"]["device"] != "cpu" and shutil.which("nvidia-smi"):
            row("It could use your NVIDIA card", False, "", "install.cmd -Keep -Gpu on", needed=False)
    except Exception as x:
        row("Speech recognition on this PC", False, repr(x)[:160], "python src/configure.py --ears cpu", needed=s["voice"]["use"] == "local")


def voice():
    label = "Windows' own voice" if WIN else "macOS's own voice"
    fix = (
        "Windows Settings, Time and language, Speech: add an English voice"
        if WIN
        else "Check /usr/bin/say and System Settings -> Accessibility -> Spoken Content"
    )
    try:
        import speech
        one = speech.Engine(s_name())
        desc = getattr(one, "description", "") or (one.voice.Voice.GetDescription() if WIN else "")
        row(label, len(one.wav("Ready.")) > 2000, desc, fix)
    except Exception as e:
        row(label, False, repr(e)[:160], fix)


def s_name():
    import parts
    return parts.now()["voice"].get("name", "")


def main():
    v = sys.version_info
    if WIN:
        row("Windows", sys.getwindowsversion().build >= 19041, f"build {sys.getwindowsversion().build}", "TerpPilot needs Windows 10 (2004) or newer. It was built on Windows 11")
    elif MAC:
        ver = platform.mac_ver()[0]
        major = int(ver.split(".")[0]) if ver and ver.split(".")[0].isdigit() else 0
        row("macOS", major >= 14, ver or sys.platform, "TerpPilot needs macOS 14 (Sonoma) or newer")
    else:
        row("Operating system", False, sys.platform, "TerpPilot supports Windows 10/11 and macOS 14+")
    row("Python", v >= (3, 11) and sys.maxsize > 2 ** 32, sys.version.split()[0], "Install 64-bit Python 3.11 or newer, recreate .venv, and reinstall")
    if packages():
        import parts
        try:
            s = parts.now()
            told = parts.told(s)
            row("Settings", True, f"{told['brain']}; voice: {told['voice']}")
        except parts.Wrong as e:
            row("Settings", False, e, "Correct data/setup.toml, or run: python src/configure.py")
            s = None
        hands()
        import stage
        row(
            "Window",
            stage.ELECTRON.is_file(),
            "" if stage.ELECTRON.is_file() else ("it will open in Edge, without drawing on the screen" if WIN else "Electron is missing"),
            "cd src/shell && npm install" + (" && npx install-electron" if WIN else ""),
            needed=not WIN,
        )
        if s:
            minds = {json.dumps(m, sort_keys=True, default=str): (r, m) for r, m in (("thinker", s["thinker"]), ("brain", s["brain"]))}
            for use in sorted({m["use"] for _, m in minds.values()} & {"claude", "chatgpt"} | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set())):
                signed_in(use)
            for r, m in minds.values():
                mind(r, m, ARGS.ask)
            ears(s)
            if s["voice"]["use"] == "local":
                voice()
    ok = all(r["ok"] for r in rows if r["needed"])
    if ARGS.json:
        sys.stdout = OUT
        print(json.dumps(dict(ok=ok, checks=rows), indent=1, ensure_ascii=False))
    sys.stdout.flush()
    os._exit(0 if ok else 1)                    # some libraries keep a thread running


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ask", action="store_true")
    p.add_argument("--json", action="store_true")
    ARGS = p.parse_args()
    SHORT, OUT = ARGS.json, sys.stdout
    sys.stdout.reconfigure(encoding="utf-8")
    if SHORT:
        sys.stdout = sys.stderr                 # nothing but the answer on the way out
    main()
