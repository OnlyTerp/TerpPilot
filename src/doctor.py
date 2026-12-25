"""Is everything here that TerpPilot needs? Every line says PASS, or FIX with what to do.

    .venv/Scripts/python src/doctor.py            looks only. Costs nothing, opens nothing, never listens
    .venv/Scripts/python src/doctor.py --ask      also asks the chosen model one small question
    .venv/Scripts/python src/doctor.py --json     the same for a program: {"ok": ..., "checks": [{"name", "ok", "needed", "seen", "fix"}]}
    .venv/Scripts/python src/doctor.py --report   a short text for asking for help: the checks and what kind of PC this is, without names, folders, addresses or keys. It is sent nowhere

Ends with 0 when nothing that is needed is missing, 2 when only a sign-in is, and 1 otherwise. A local model is always asked, because it costs nothing.
"""
import argparse
import ctypes
import ctypes.wintypes
import importlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import sysconfig
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows, AGAIN = [], "Run in the TerpPilot folder: .\\install.cmd -Keep"

TAKEN = ". Was it there before? Then security software may have taken it away, and its history says so"
THEIRS = "Windows' app control or the security software on this PC does not let it start, and TerpPilot does not work around that. Look in Windows Security under Protection history, or in the history of your own scanner, to see what was stopped and why. On a company's PC, ask whoever manages it"


def row(name, ok, seen="", fix="", needed=True):
    rows.append(dict(name=name, ok=bool(ok), needed=needed, seen=str(seen), fix="" if ok else fix))
    if not SHORT:
        print(f"    {'PASS' if ok else 'FIX ' if needed else 'NOTE'}  {name}{': ' + str(seen) if seen else ''}{'' if ok else chr(10) + '          ' + fix}", flush=True)
    return bool(ok)


def python():
    """The one for Intel and AMD, also on a Snapdragon PC, where Windows translates it: some packages are not made for ARM."""
    v, made = sys.version_info, sysconfig.get_platform()
    return row("Python", v >= (3, 11) and made == "win-amd64", sys.version.split()[0] + {"win-arm64": ", made for ARM", "win32": ", 32-bit"}.get(made, ""),
               "TerpPilot needs the Python for Intel and AMD, which runs on this PC too. Delete the folder .venv and run install.cmd. It brings that one" if made == "win-arm64" else "Delete the folder .venv and run install.cmd. It brings a Python that fits")


def packages():
    import stage
    missing, held, ruled = [], False, ""
    for name in "aiohttp anthropic comtypes cv2 faster_whisper mcp numpy openai PIL psutil pycaw pynvml pypdf win32api winrt.windows.media.ocr".split():
        try:
            importlib.import_module(name)
        except Exception as e:                  # a broken one counts as missing
            missing.append(f"{name} ({type(e).__name__})")
            ruled = ruled or stage.refusal(e)
            if not held and sys.version_info >= (3, 11):            # parts cannot be read by an older Python
                import parts
                held = parts.stopped(e)
    own = HERE.parent / ".venv"
    if ruled:
        fix = ruled
    elif missing and own.is_dir() and own != Path(sys.prefix):
        fix = r"This is another Python than TerpPilot's own. Run in the TerpPilot folder: .venv\Scripts\python src\doctor.py"
    elif held:
        fix = THEIRS
    elif not Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32/msvcp140_1.dll").is_file():
        fix = "Install Microsoft's Visual C++ runtime, https://aka.ms/vs/17/release/vc_redist.x64.exe, then try again"
    else:
        fix = AGAIN + ". If they are still missing after that, delete the folder .venv first"
    return row("Python packages", not missing, ", ".join(missing), fix)


def hands():
    import hands as h
    import parts
    import stage
    if not row("Cua Driver, for clicks and typing", h.DRIVER.is_file(), "", AGAIN + TAKEN + ". The maker's own page: https://cua.ai/docs/cua-driver"):
        return
    one = None
    try:
        one = h.Hands("doctor")
        n = len(one.call("list_windows")["data"]["windows"])
        row("Cua Driver answers", n > 0, f"version {one.version}, sees {n} windows", "Sign in to Windows normally (not over SSH), then try again")
    except Exception as e:
        row("Cua Driver answers", False, repr(e)[:160], stage.refusal(e.__cause__ or e) or (THEIRS if parts.stopped(e.__cause__ or e) else "Run: cua-driver doctor"))
    finally:
        if one:
            one.close()


def the_way(s):
    """Out to the internet. Only said on a PC that goes through a proxy, or that is told to go through one."""
    import winreg
    import parts
    if parts.stays(s):
        return
    his, uses = os.environ.get("HTTPS_PROXY"), "claude" in (s["brain"]["use"], s["thinker"]["use"])
    way = his or urllib.request.getproxies_registry().get("https", "") or uses and parts.scripted("api.anthropic.com")
    if way:
        plain, port = re.split(r"[/?#]", re.sub(r"^\w+://", "", way).rpartition("@")[2])[0], ""          # without name and password, also where one of these signs stands in the password and ends the address too early
        try:                                    # ValueError: also a bracket that is never closed
            u = urllib.parse.urlsplit(way if "://" in way else "http://" + way)
            if u.netloc.rpartition("@")[2] != plain:
                raise ValueError(way)
            port = u.port or 80                 # ValueError: no number, or none a port can have
            socket.create_connection((u.hostname, port), 3).close()
            row("The proxy on the way to the internet", True, "it answers")
        except (OSError, ValueError):
            row("The proxy on the way to the internet", False, f"nothing answers at {u.hostname}, port {port}" if port else f"its address is not complete: {plain}", "Signs such as # / ? or [ in its password have to be written as %23 %2F %3F %5B" if not port else "Start the program it belongs to, often a VPN or a filter. Is that gone? " +
                ("Then delete the variable HTTPS_PROXY: search Windows for 'environment variables'" if his else "Then switch it off: Windows Settings, Network and internet, Proxy"), needed=bool(his) and uses)
    elif uses:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
                script = winreg.QueryValueEx(key, "AutoConfigURL")[0]
        except OSError:
            script = ""
        try:
            script and socket.create_connection(("api.anthropic.com", 443), 3).close()
        except OSError:
            row("The proxy on the way to the internet", False, "Windows gets it from a script", "The script names no proxy for Claude, or it did not answer. If Claude cannot connect, ask whoever manages this PC for the proxy's address and set the variable HTTPS_PROXY to it", needed=False)


def room():
    """Can it keep its settings, and does Windows guard his folders? Then a file that he asks for cannot be put there."""
    import pc
    at = Path(os.environ.get("TERPPILOT_DATA") or HERE.parent / "data") / "doctor.tmp"
    try:
        at.parent.is_dir() and at.write_text("", "utf-8")
        at.unlink(missing_ok=True)
    except OSError as e:
        row("It can write into its own folder", False, pc.barred(e, at) or e.strerror, r"Move the whole TerpPilot folder to one that Windows lets it write into, such as TerpPilot in your user folder, and run install.cmd there")
    if pc.guarding():
        row("It may write into your folders", False, "Controlled folder access is on", "Windows may keep it from putting files into Documents, Pictures and the desktop. It tells you when that happens, and everything else works. The list of folders is in Windows Security, Ransomware protection", needed=False)


def rights():
    """As administrator it works, and so does everything that it opens for you, with all rights."""
    if ctypes.windll.shell32.IsUserAnAdmin():
        off = registry(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "EnableLUA")[0] == 0
        row("Runs without administrator rights", False, "", "User Account Control is off on this PC, so every program has all rights, also the ones TerpPilot opens. Search Windows for 'UAC' to switch it on" if off else
            "This window has them. Start TerpPilot with its icon or start.cmd, not 'as administrator': what it opens would have all rights too", needed=False)


def signed_in(use):
    import accounts
    name, app = accounts.NAMES[use], accounts.PROGRAMS[use]
    how = accounts.state(use)
    if use == "claude" and accounts.billed():
        row("Claude runs on your plan", False, "", accounts.HOW, needed=False)
    if how == "unfit":
        return row(app, False, "this PC's processor lacks AVX, which it needs", "Run .\\install.cmd and choose something else to think with, such as an API key. Is this a virtual machine? Then switch AVX on in its settings")
    if row(app, how != "missing", "", AGAIN + ". It offers to install it"):
        row(f"Signed in to {name}", how in ("in", "unknown"), "it does not say, so the first call will tell" if how == "unknown" else "",
            f"Run start.cmd and click Sign in{'. Codex uses an API key now, which costs per use' if how == 'key' else ''}")


def within(seconds, do):
    """What do() gives, or TimeoutError. Whatever still waits then holds nothing up: this program ends without asking its threads."""
    got = []

    def run():
        try:
            got.append((do(), None))
        except Exception as e:
            got.append((None, e))
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    if not got:
        raise TimeoutError
    if got[0][1]:
        raise got[0][1]
    return got[0][0]


def mind(role, m, ask):
    """One brain. The question is as long as a real one, because that is where local servers go wrong."""
    import brain
    import configure
    import parts
    name = dict(brain="Brain", thinker="Thinker")[role] + f", {parts.called(m['model'])}"
    if m["use"] == "api" and not row(f"Key in {m['key']}", os.environ.get(m["key"]), "", configure.set_it(m["key"]) + ". Never write the key into a file here"):
        return
    if parts.bare(m):
        row(f"{name}: its key goes out encrypted", False, "", parts.BARE + " It stands in data/setup.toml", needed=False)
    if m["use"] == "local":
        have = configure.models(m["address"])
        if not row(f"Model server at {m['address']}", have is not None, "", "Start it. docs/LOCAL.md shows how for Ollama, LM Studio, llama.cpp and vLLM"):
            return
        if not row(f"It has {m['model']}", not have or m["model"] in have or m["model"] + ":latest" in have, "", f"It has: {', '.join(have) or 'nothing'}. Run .\\install.cmd -Brain local, and choose one"):
            return
    if not (ask or m["use"] == "local"):
        return
    made = []
    try:
        lines = "\n".join(f"Row {i}: nothing to see here, this only fills the space that a real request takes." for i in range(700 if m["use"] == "local" else 5))

        def talk():
            for last in False, True:
                try:
                    made.append(brain.make(role, "The word for today is MANGO. Everything after this is filler.\n" + lines, setup={role: m}))
                    first = made[-1].ask("What is the word for today? Answer with that one word.")
                    t = time.perf_counter()
                    made[-1].ask("And once more, the same word.")
                    return first, time.perf_counter() - t
                except brain.Down as e:
                    if last or "repeating itself" not in str(e):        # very small models do that now and then
                        raise
                    made.pop().close()
        if m["use"] == "local" and not SHORT:
            print(f"          Asking {parts.called(m['model'])} one long question. That takes seconds on a fast PC, and is given up after {ARGS.patience:.0f} s", flush=True)
        first, again = within(ARGS.patience, talk)
        row(name, "MANGO" in first["final"].upper(), f"first answer {first['total'] / 1000:.1f} s, next {again:.1f} s" if "MANGO" in first["final"].upper() else first["final"][:80],
            f"It did not see the start of a long request. Give it a context of {m.get('context') or 32768:,} tokens or more in its server")
        if m["use"] == "local" and again > 6:
            row("Fast enough to talk to", False, f"{again:.1f} s for one word", "Use a smaller model, or check that it runs fully on the graphics card (Ollama: ollama ps)", needed=False)
    except TimeoutError:
        while made:
            threading.Thread(target=made.pop().kill, daemon=True).start()          # so that the server stops working on it
        row(name, False, f"no answer within {ARGS.patience:.0f} s", "This PC is too slow for this model. Run .\\install.cmd and take a smaller one, one that fits on the graphics card, or a Claude or ChatGPT plan. docs/LOCAL.md says which model needs what"
            if m["use"] == "local" else "Try again in a moment")
    except Exception as e:
        row(name, False, brain.plainly(e) if not isinstance(e, ValueError) else repr(e)[:160], "Check the lines above and docs/LOCAL.md" if m["use"] == "local" else "Check the sign-in or the key, and the model name")
    finally:
        if made:
            made.pop().close()


SLOW = 2             # seconds for a sentence, from when on the wait is a nuisance
LISTEN = """import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import ears
t = time.perf_counter()
model = ears.load(*sys.argv[2:])
took = [time.perf_counter() - t]
for _ in range(2 * hasattr(model.model, "encode")):         # how long he waits for each sentence. The first one takes longer
    t = time.perf_counter()
    ears.read(model, ears.np.zeros(2 * ears.RATE, ears.np.float32))
    took[1:] = [time.perf_counter() - t]
print(json.dumps([model.model.device, getattr(model, "why", ""), *took]), flush=True)
os._exit(0)"""


def ears(s):
    want = s["ears"]["use"]
    if want == "off" or s["voice"]["use"] == "none":
        return
    if want == "elevenlabs":
        import scribe
        want, bad = "auto", ""                  # that one steps in when there is no answer, so it is looked at as well
        try:
            scribe.Scribe().works()
        except Exception as x:
            bad = str(x)[:160]
        row("ElevenLabs writes down what it hears", not bad, bad, f"Put a working key in the Windows variable {scribe.KEY}, then start TerpPilot again. Until then this PC hears by itself", needed=False)
    # With the live voice, short commands are heard twice, and these ears are only the quicker ones.
    # In a program of its own: on some PCs the graphics card's part does not fail but takes the whole program down with it
    try:
        r = subprocess.run([sys.executable, "-c", LISTEN, str(HERE), want, s["ears"]["device"]], capture_output=True, encoding="utf-8", errors="replace", timeout=300, creationflags=0x08000000)
        if r.returncode and "Traceback" not in r.stderr:
            card = s["ears"]["device"] != "cpu"
            row("Speech recognition on this PC", False, f"it crashed, {r.returncode & 0xFFFFFFFF:#x}", "Run in the TerpPilot folder: .\\install.cmd -Keep -Gpu off. Then the processor does the hearing" if card else
                "Install Microsoft's Visual C++ runtime again, https://aka.ms/vs/17/release/vc_redist.x64.exe, then try again")         # needed with every voice: it would take TerpPilot down as well
            return
        if r.returncode:
            raise RuntimeError(r.stderr.strip().splitlines()[-1])
        where, why, took, *each = json.loads(r.stdout.splitlines()[-1])
        import parts
        if want == "server":
            row("Your speech server", where == "server", f"{parts.told(s)['ears']}, answers in {took:.1f} s" if where == "server" else f"nothing at {s['ears']['address']} writes down what it hears", "Start the server, or choose other ears in the settings"
                + ("" if where == "nowhere" else ". Until then this PC hears by itself"), needed=where == "nowhere" and s["voice"]["use"] == "local")
            return
        row("Speech recognition on this PC", True, f"{'on the graphics card' if where == 'cuda' else 'on the processor'}, loads in {took:.1f} s" + (f", writes a sentence down in {each[0]:.1f} s" if each else ""))
        if each and each[0] > SLOW:
            row("Quick enough to hear you", False, f"each sentence takes {each[0]:.1f} s", "Close programs that keep this PC busy" + ("" if want == "tiny" or where == "cuda" else
                '. If it stays like this: write use = "tiny" under [ears] in data/setup.toml, then run .\\install.cmd -Keep. That model is twice as quick and makes more mistakes'), needed=False)
        if where != "cuda" and s["ears"]["device"] != "cpu" and shutil.which("nvidia-smi") and not parts.at_home(s["brain"]):       # a model at home needs the card more
            import configure
            if list(HERE.parent.glob(".venv/Lib/site-packages/nvidia/cudnn")):          # what it needs is here, so fetching it again changes nothing
                row("Your NVIDIA card does not do the hearing", False, why[:160], "Close what fills the card, and get its newest driver from nvidia.com. Cards before the GTX 10 series cannot do it, and then all is well as it is", needed=False)
            elif configure.nvidia() >= 6:   # the same limit as in install.ps1
                row("It could use your NVIDIA card", False, "", "Run in the TerpPilot folder: .\\install.cmd -Keep -Gpu on", needed=False)
    except Exception as x:
        row("Speech recognition on this PC", False, repr(x)[:160], AGAIN + ". It gets the speech models", needed=s["voice"]["use"] == "local")


def far():
    """Where to let the microphone through when he sits at another PC, for the bar as well; nothing at this one. It can change while the program runs."""
    return "Remote Desktop leaves your microphone on the PC you sit at. Close the connection. In Remote Desktop Connection choose Show Options, Local Resources, Remote audio, Settings, Record from this computer, and connect again" \
        if ctypes.windll.user32.GetSystemMetrics(0x1000) else ""


def microphone(s):
    """Only asks Windows whether there is one and whether programs may use it. It is never opened here."""
    if s["voice"]["use"] == "none":
        return
    import winreg
    place, off = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone", []
    for root, sub in (winreg.HKEY_LOCAL_MACHINE, ""), (winreg.HKEY_CURRENT_USER, ""), (winreg.HKEY_CURRENT_USER, r"\NonPackaged"):
        try:
            with winreg.OpenKey(root, place + sub) as key:
                off += [1] if winreg.QueryValueEx(key, "Value")[0] == "Deny" else []
        except OSError:
            pass
    if row("Programs may use the microphone", not off, "", "Windows Settings, Privacy and security, Microphone: switch on 'Microphone access' and 'Let desktop apps access your microphone'"):
        row("Microphone", ctypes.windll.winmm.waveInGetNumDevs() > 0, "", far() or "Windows sees none. Plug one in, or a headset, and start the call again", needed=False)


def voice():
    try:
        import speech
        why = []
        one = speech.choose(why.append)
        here = not isinstance(one, speech.Server)
        row("Voice on this PC" if here else "A voice to talk with", len(one.wav("Ready.")) > 2000, one.title if here or not why else one.spare.title, "Windows Settings, Time and language, Speech: add an English voice")
        if why and not here:
            row("The voice of your speech server", False, why[0], "Start the server, or choose another voice in the settings. Until then Windows' own voice talks", needed=False)
        elif why:
            row("The better voice", False, "; ".join(why)[:300], r".venv\Scripts\python src\configure.py --speaker kokoro", needed=False)
    except Exception as e:
        row("Voice on this PC", False, repr(e)[:160], "Windows Settings, Time and language, Speech: add an English voice")


# ---- the report -------------------------------------------------------------------
def clean(text):
    """Without what is nobody's business: who somebody is, folders, addresses, keys. Rather too much taken out than too little."""
    text = " ".join(str(text).split())
    for name, value in os.environ.items():
        if re.search(r"(?i)key|token|secret|passw", name) and len(value) > 7:
            text = text.replace(value, "<key>")
    text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<e-mail>", text)
    who = {os.environ.get("USERNAME"), Path.home().name, os.environ.get("COMPUTERNAME"), os.environ.get("USERDOMAIN"), platform.node()} - {None, ""}
    for name in sorted(who, key=len, reverse=True):             # before the folders: an apostrophe in a name would cut one in two
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "\ue000", text, flags=re.I)
    text = re.sub(r"(?i)\bbearer\s+\S+|(?<![a-z\d])(?:(?:[gprw]?sk|pk|xai|gh[pousr]|github_pat|glpat|ntn|hf|xox[a-z]|AIza)[-_]?|AQ\.)[\w-]{12,}|(?<![a-z\d])(?=[a-z]*\d)(?=\d*[a-z])[a-z\d]{24,}(?![a-z\d])", "<key>", text)
    text = re.sub(r"(?i)\b(https?://)(?!(?:127\.0\.0\.1|localhost|\[::1\]|aka\.ms|cua\.ai|openrouter\.ai|api\.openai\.com|api\.anthropic\.com|huggingface\.co)(?![\w.@-]))[^\s/'\"]+", r"\1<address>", text)
    text = re.sub(r"(?i)(?<![a-z])(?:file:/+)?(?:[a-z]:|\\{2,4}[^\\/\s]+)[\\/]+(?:[^\\/:*?\"<>|']+[\\/]+)*", "<folder>/", text)
    text = re.sub(r"(?<![\d.])(?<!driver )(?!127\.)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])", "<address>", text)
    text = re.sub(r"(?i)(?<=\bhost )(?!localhost)[\w.-]+|(?<=\bspeech server )(?!localhost\b|127\.)[\w.-]+|(?<=\bnothing answers at )(?!(?:localhost|127[\d.]+|::1),)[^\s,]+(?=, port \d)|\b[\w-]+\.(?:local|lan|home|internal|corp)\b|(?<![\w:])(?!::1\b)(?:[\da-f]{0,4}:){3,7}[\da-f]{1,4}(?![\w:])", "<address>", text)
    return text.replace("\ue000", "<name>")


def registry(path, *names):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            return [winreg.QueryValueEx(key, n)[0] for n in names]
    except OSError:
        return [""] * len(names)


def its_parts(s):
    """Every part that is switched on: can it be loaded, and has it what the program asks of it? None is started here."""
    import importlib
    try:
        import choices
        import door
        import host
        import parts
        names, bad = parts.addons(host.ADDONS, s), []
    except Exception as e:
        return row("Its parts", False, repr(e)[:160], AGAIN)
    for name in names:
        try:
            wrong = "; ".join(map(" ".join, within(30, lambda: door.misfits(getattr(importlib.import_module(name), host.ADDONS[name])))))
        except TimeoutError:
            wrong = "it does not finish loading"
        except Exception as e:
            wrong = repr(e)
        if wrong:
            bad.append(name)
            row(f'The part "{choices.title(name)}" ({name}.py)', False, wrong[:200], AGAIN + ". Until then it is left out, and everything else works. You can switch it off in the settings, under Add-ons", needed=False)
    return bad or row("Its parts", True, f"all {len(names)} can be loaded")


def screens():
    """How many, how big and how much enlarged: what looks wrong on one PC only often comes from that."""
    out, u, w = [], ctypes.windll.user32, ctypes.wintypes
    u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))        # or Windows tells it the sizes of a screen that is not enlarged

    def one(handle, _, rect, __):
        x, y, r = w.UINT(), w.UINT(), rect.contents
        ctypes.windll.shcore.GetDpiForMonitor(w.HMONITOR(handle), 0, ctypes.byref(x), ctypes.byref(y))
        out.append(f"{r.right - r.left} x {r.bottom - r.top} at {round(x.value / .96)} percent")
        return 1
    u.EnumDisplayMonitors(None, None, ctypes.WINFUNCTYPE(ctypes.c_int, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)(one), 0)
    return ", ".join(out) + (", over Remote Desktop" if u.GetSystemMetrics(0x1000) else "") + (", mouse for the left hand" if u.GetSystemMetrics(23) else "")


def real_pc():
    """What the names of the parts do not say: an ARM processor under a translated Python, and a PC that is only a window on another one."""
    here, there = ctypes.c_ushort(), ctypes.c_ushort()
    ctypes.windll.kernel32.IsWow64Process2(ctypes.c_void_p(-1), ctypes.byref(here), ctypes.byref(there))         # -1: this process. What Windows itself runs on, whatever it tells translated programs
    made = " ".join(map(str, registry(r"HARDWARE\DESCRIPTION\System\BIOS", "SystemManufacturer", "SystemProductName")))
    guest = re.search(r"(?i)vmware|virtualbox|parallels|qemu|kvm|\bxen\b|virtual machine", made)
    return (", ARM" if there.value == 0xAA64 else ""), ([f"A virtual PC: {'Hyper-V, Windows 365 or Azure' if guest[0].casefold() == 'virtual machine' else guest[0]}"] if guest else [])


def this_pc():
    """What kind of PC it is. Python's own means only, because the packages may be what is missing."""
    import parts
    git = subprocess.run(["git", "-C", str(HERE.parent), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, creationflags=0x08000000).stdout.strip() if (HERE.parent / ".git").exists() and shutil.which("git") else ""
    v, (small, kind, name, old) = sys.getwindowsversion(), (registry(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", n)[0] for n in ("UBR", "EditionID", "DisplayVersion", "ReleaseId"))        # one by one: version 2004 has no DisplayVersion yet
    has = ctypes.windll.kernel32.IsProcessorFeaturePresent
    arm, guest = real_pc()
    chip = registry(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")[0].strip()
    ram = (ctypes.c_ulonglong * 8)(64)                      # MEMORYSTATUSEX: its own size, then all the memory there is
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ram)
    cards = [f"{n}, driver {d}" for i in range(12) for n, d in [registry(rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{i:04}", "DriverDesc", "DriverVersion")] if n]
    if shutil.which("nvidia-smi"):
        try:
            mb = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=0x08000000).stdout.split()
            gb = ", ".join(f"{int(x) / 1024:.0f} GB" for x in mb if x.isdigit())       # with a broken driver it writes a sentence instead
            cards += [f"NVIDIA memory {gb}" if gb else "nvidia-smi does not answer"]
        except (OSError, subprocess.TimeoutExpired):
            cards += ["nvidia-smi does not answer"]
    return [f"TerpPilot {parts.version()}{f', git {git}' if git else ''}", f"Windows {11 if v.build >= 22000 else 10} {name or old} {kind}, build {v.build}.{small}",
            f"Processor: {chip}{arm}, {os.cpu_count()} threads, AVX2 {'yes' if has(40) else 'no'}, AVX-512 {'yes' if has(41) else 'no'}",
            f"Memory: {ram[1] / 2 ** 30:.0f} GB", *guest, *(f"Graphics: {c}" for c in dict.fromkeys(cards)), f"Screens: {screens()}", f"Python {sys.version.split()[0]}"]


def copied(text):
    """Puts it on the clipboard. Only where somebody sits in front of it: a program that reads this has it already."""
    if not OUT.isatty():
        return False
    try:
        return not subprocess.run("clip", input=text, encoding="utf-16", creationflags=0x08000000, timeout=10).returncode
    except (OSError, subprocess.TimeoutExpired):
        return False


def report(ok):
    wrong = sum(r["needed"] and not r["ok"] for r in rows)
    text = "\n".join([clean(x) for x in this_pc()] + ["All that it needs is here" if ok else f"Not right yet: {wrong}"] +
                     [f"{'PASS' if r['ok'] else 'FIX ' if r['needed'] else 'NOTE'}  {clean(r['name'])}{': ' + clean(r['seen'])[:200] if r['seen'] else ''}" for r in rows]) + "\n"
    print(text)
    print(f"{'It is on your clipboard. Look it over, then paste it here' if copied(text) else 'Look it over, then copy the lines above and paste them here'}. Nothing was sent.\n"
          f"https://github.com/OnlyTerp/TerpPilot/issues/new?template={'worked' if ok else 'problem'}.yml")


def main():
    if ARGS.report:
        print("Looking at everything once. That can take a minute.", flush=True)
    row("Windows", sys.platform == "win32" and sys.getwindowsversion().build >= 19041, f"build {sys.getwindowsversion().build}" if sys.platform == "win32" else sys.platform, "TerpPilot needs Windows 10 (2004) or newer. It was built on Windows 11")
    python()
    if packages():
        import parts
        try:
            s = parts.now()
            told = parts.told(s)
            row("Settings", True, f"{told['brain']}; voice: {told['voice']}")
        except parts.Wrong as e:
            row("Settings", False, e, "Correct data/setup.toml, or run .\\install.cmd and choose again")
            s = None
        hands()
        rights()
        import stage
        row("Window", stage.ELECTRON.is_file(), "" if stage.ELECTRON.is_file() else "it will open in Edge, without drawing on the screen", AGAIN + TAKEN, needed=False)
        room()
        if s:
            the_way(s)
            minds = {json.dumps(m, sort_keys=True, default=str): (r, m) for r, m in (("thinker", s["thinker"]), ("brain", s["brain"]))}
            for use in sorted({m["use"] for _, m in minds.values()} & {"claude", "chatgpt"} | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set())):
                signed_in(use)
            for r, m in minds.values():
                mind(r, m, ARGS.ask)
            its_parts(s)
            microphone(s)
            ears(s)
            if s["voice"]["use"] == "local":
                voice()
    ok = all(r["ok"] for r in rows if r["needed"])
    if SHORT:
        sys.stdout = OUT
    if ARGS.report:
        report(ok)
    if ARGS.json:
        print(json.dumps(dict(ok=ok, checks=rows), indent=1, ensure_ascii=False))
    sys.stdout.flush()
    only = all(r["ok"] or r["name"].startswith("Signed in to ") for r in rows if r["needed"])
    os._exit(0 if ok else 2 if only else 1)                    # some libraries keep a thread running


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ask", action="store_true")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--json", action="store_true")
    how.add_argument("--report", action="store_true")
    p.add_argument("--patience", type=float, default=180, metavar="SECONDS", help="how long a model may take for its first two answers")
    ARGS = p.parse_args()
    SHORT, OUT = ARGS.json or ARGS.report, sys.stdout
    sys.stdout.reconfigure(encoding="utf-8")
    if SHORT:
        sys.stdout = sys.stderr                 # nothing but the answer on the way out
    main()
