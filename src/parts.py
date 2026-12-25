"""Which parts TerpPilot runs on: the brain, the thinker, the voice, the ears and the add-ons.

It is read once, at the start, from data/setup.toml. Without that file everything is as the owner has it: Claude and ChatGPT on his own
plans, no keys. setup.example.toml shows every choice. A key itself never goes in the file, only the name of the variable that holds it.
"""
import os
import re
import threading
import time
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

import silent

HERE = Path(__file__).resolve().parent
FILE = Path(os.environ.get("TERPPILOT_SETUP") or HERE.parent / "data" / "setup.toml")
BRAINS = ("claude", "chatgpt", "api", "local")
MODELS = dict(claude=("claude-sonnet-5-6", "claude-opus-5-6"), chatgpt=("gpt-6.2-sol", "gpt-6.3-astra"), anthropic=("claude-sonnet-5-6", "claude-opus-5-6"))      # who plans, who thinks
MIND = dict(use=str, model=str, effort=str, maker=str, address=str, key=str, context=int, sees=bool, rules=str, extra=dict)
FIELDS = dict(brain=MIND, thinker=MIND, voice=dict(use=str, name=str, engine=str, speed=int, address=str, model=str, speaker=str), ears=dict(use=str, device=str, address=str, model=str), addons=dict(use=list, leave_out=list, extra=list))
SERVER = ("command", "args", "keys")
CHOICES = {("brain", "rules"): ("auto", "short", "full"), ("brain", "use"): BRAINS, ("thinker", "use"): BRAINS, ("brain", "maker"): ("anthropic", "openai"), ("thinker", "maker"): ("anthropic", "openai"),
           ("voice", "use"): ("chatgpt", "local", "none"), ("voice", "engine"): ("auto", "windows", "kokoro", "piper", "server"), ("ears", "use"): ("auto", "elevenlabs", "large", "small", "tiny", "server", "off"), ("ears", "device"): ("auto", "gpu", "cpu")}


def version():
    """Which TerpPilot this is. The file VERSION is the one place that says so, and CHANGELOG.md tells what is new in it."""
    for at in HERE, HERE.parent:            # the public version keeps the program in src/, below it
        if (at / "VERSION").is_file():
            return (at / "VERSION").read_text("utf-8").strip()
    return "unknown"


class Wrong(RuntimeError):
    """The file says something that cannot be. The text is for him."""


def read(path=None, said=None):
    """said: what would be in the file, to find out whether it is right before it is."""
    path = Path(path or FILE)
    try:
        said = tomllib.loads(path.read_text("utf-8-sig")) if said is None else said
    except FileNotFoundError:
        said = {}
    except (OSError, ValueError) as e:
        raise Wrong(f"{path.name} cannot be read: {str(e)[:120]}")
    for table, fields in said.items():
        if table == "servers":
            servers(fields, path)
            continue
        if table not in FIELDS or not isinstance(fields, dict):
            raise Wrong(f"{path.name}: there is no part called [{table}]. There are {', '.join([*FIELDS, 'servers.NAME'])}")
        for name, value in fields.items():
            kind = FIELDS[table].get(name)
            if kind is None:
                raise Wrong(f"{path.name}: [{table}] has no setting called {name}. It has {', '.join(FIELDS[table])}")
            if type(value) is not kind:
                raise Wrong(f"{path.name}: {name} in [{table}] should be {dict(str='text in quotes', int='a number', bool='true or false', list='a list', dict='a table')[kind.__name__]}")
            choices = CHOICES.get((table, name))
            if choices and value not in choices:
                raise Wrong(f"{path.name}: {name} in [{table}] can be {', '.join(choices)}, not {value}")
    out = {t: dict(said.get(t, {})) for t in [*FIELDS, "servers"]}
    out["brain"] = mind(out["brain"], 0, path)
    out["thinker"] = mind(out["thinker"], 1, path) if out["thinker"].get("use") else thinks(out["thinker"], out["brain"], path)
    out["voice"].setdefault("use", "chatgpt")
    out["ears"].setdefault("use", "auto")
    out["ears"].setdefault("device", "auto")
    if not 50 <= out["voice"].get("speed", 100) <= 300:
        raise Wrong(f"{path.name}: speed in [voice] can be 50 to 300 percent, not {out['voice']['speed']}")
    if out["voice"]["use"] == "local" and out["ears"]["use"] == "off":
        raise Wrong(f"{path.name}: the local voice needs this PC's ears, and [ears] is off")
    for table, field in (("ears", "use"), ("voice", "engine")):
        if out[table].get(field) == "server" and not web(out[table].get("address", "")):
            raise Wrong(f"{path.name}: say where the speech server for [{table}] is, as address = \"http://other-pc:8000/v1\"")
    return out


def web(address):
    """Could a server be there?"""
    try:
        u = urlsplit(address)
        return u.scheme in ("http", "https") and bool((u.hostname or "").encode("idna")) and (u.port is None or u.port > 0) and not u.username and not u.query
    except ValueError:                          # a port or a name that cannot be
        return False


def servers(said, path):
    """Other people's MCP servers, see servers.py."""
    for name, s in said.items() if isinstance(said, dict) else [("", None)]:
        if not isinstance(s, dict) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,23}", name):
            raise Wrong(f"{path.name}: a server is a part of its own, called [servers.NAME], with NAME in small letters")
        if odd := next((k for k in s if k not in SERVER), None):
            raise Wrong(f"{path.name}: [servers.{name}] has no setting called {odd}. It has {', '.join(SERVER)}")
        if not isinstance(s.get("command"), str) or not s["command"].strip():
            raise Wrong(f"{path.name}: [servers.{name}] does not say its command")
        if any(not isinstance(s.get(k, []), list) or not all(isinstance(x, str) for x in s.get(k, [])) for k in ("args", "keys")):
            raise Wrong(f"{path.name}: args and keys in [servers.{name}] should be lists of texts in quotes")
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", k) or re.match(r"(?:sk|gh[pousr]|github_pat|xox[a-z]|glpat|ntn|secret)_?-?(?=.{16})[\w-]*[a-z\d]$", k) for k in s.get("keys", [])):
            raise Wrong(f"{path.name}: keys in [servers.{name}] are names of environment variables, never a key itself")


SHAPE = re.compile(r"(?:sk|pk|rk|gsk|csk|hf|xai|pplx|nvapi|r8|fw|tgp|gh[pousr]|github_pat|glpat)[-_](?=[\w-]*\d)[\w-]{12,}|AIza[\w-]{20,}|AQ\.[\w-]{12,}|A(?:KIA|SIA)[A-Z\d]{16}|eyJ[\w.-]{16,}")       # how the keys of the known services begin


def bare(value):
    """A key as it was meant: many are copied with quotes or the end of the line."""
    return str(value).strip(" \t\r\n\"'\u201c\u201d")


def looked_up(name=""):
    """What Windows itself has in this variable, for him or for the whole PC. Without a name: what his own variables are called."""
    import winreg
    out = []
    for root, at in ((winreg.HKEY_CURRENT_USER, "Environment"), (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, at) as k:
                if name and (found := bare(winreg.QueryValueEx(k, name)[0])):
                    return found
                while not name:
                    out.append(winreg.EnumValue(k, len(out))[0])
        except OSError:                         # no such variable, or the end of the list
            pass
        if not name:
            return out
    return ""


def key(name, fresh=False):
    """The key in this variable, or "". A program that runs is not told what he sets in Windows meanwhile, so it is looked up there: nobody has to start anything again.
    fresh: Windows comes first, because he has just put another one there. It is only for the service: it is never shown, written down or logged."""
    had = os.environ.get(name, "")
    value = (fresh or not had.strip()) and looked_up(name) or had
    value = bare(value)
    if value and value != had:
        os.environ[name] = value
    return value


def has(name):
    """Is there a key in this variable, here or in Windows by now? Only looked at. key() takes it over into this program, and what it starts from then on has it too: Claude Code would go on at that key's cost."""
    return bool(bare(os.environ.get(name, "")) or looked_up(name))


def variables():
    """Windows' own window for his environment variables, where he puts a key in himself. The program behind it, or None."""
    import subprocess
    try:
        return subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "rundll32.exe"), "sysdm.cpl,EditEnvironmentVariables"])
    except OSError:
        return None


def thinks(own, brain, path):
    """Without a [thinker] of its own, the same source as the brain does the hard thinking too, with its stronger model where one is known."""
    source = brain.get("maker") if brain["use"] == "api" else brain["use"]
    same = {k: v for k, v in brain.items() if (k != "model" or source not in MODELS) and (k, v) != ("effort", "none")}       # planning without thinking first is one thing, a hard question another
    return mind({**same, **own}, 1, path)


def mind(m, at, path):
    """One brain, with everything filled in."""
    use = m.setdefault("use", "claude")
    if use == "api":
        m.setdefault("maker", "openai" if m.get("address") else "anthropic")
        m.setdefault("key", dict(anthropic="ANTHROPIC_API_KEY", openai="OPENAI_API_KEY")[m["maker"]])
    if use == "local":
        m.setdefault("address", "http://127.0.0.1:11434/v1")            # Ollama; LM Studio has 1234
        m.setdefault("context", 32768)
        m.setdefault("sees", False)
        m["extra"] = {"temperature": .3, **m.get("extra", {})}          # steps, not stories
    if use in ("api", "local") and m.get("address") and not web(re.sub(r"(?<=://)[^/?#@]*@", "", m["address"])):       # a name and password for a server behind a gate may stand in it. Without http:// in front, the name of the PC is lost, and "None:80 cannot be reached" helps nobody
        raise Wrong(f"{path.name}: {m['address']} is no address of a model. It looks like address = \"http://127.0.0.1:1234/v1\"")
    known = MODELS.get(m.get("maker") if use == "api" else use)
    if known:
        m.setdefault("model", known[at])
    if not m.get("model"):
        raise Wrong(f"{path.name}: say which model to use, as model = \"...\"")
    if use == "api" and (m["key"].startswith(("sk-", "sk_")) or SHAPE.match(m["key"])):
        raise Wrong(f"{path.name}: that is a key itself. Put it in an environment variable, and only the variable's name here")
    m.setdefault("sees", True)
    m.setdefault("effort", "low" if use != "local" else "")
    return m


NOW = None


def now():
    """The choices in force. They hold until he chooses others on the settings page, see choices.py, or changes the file and starts again."""
    global NOW
    if NOW is None:
        NOW = read()
    return NOW


def shown():
    """For the windows. They have to open when the file is wrong as well, to say so. Nothing is started from this."""
    try:
        return now()
    except Wrong:
        return read(said={})


def called(model):
    """"claude-sonnet-5-6" the way people say it."""
    m = re.fullmatch(r"claude-([a-z]+)-(\d+)(?:-(\d+))?", model)
    if m:
        return f"Claude {m[1].title()} {m[2]}" + (f".{m[3]}" if m[3] else "")
    m = re.fullmatch(r"gpt-([\d.]+)(?:-([a-z]+))?", model)
    return f"GPT {m[1]}" + (f" {m[2].title()}" if m[2] else "") if m else model


def cloud(m):
    """Ollama lists models that run on its own servers beside the ones on this PC, at the same address. Only the name tells them apart."""
    return m["use"] == "local" and bool(re.search(r"(?i)[:-]cloud$", m.get("model", "")))


def at_home(m):
    """Does this model run on this PC itself, not just on one nearby?"""
    return (urlsplit(m.get("address", "")).hostname or "") in ("127.0.0.1", "localhost", "::1")


def stays(setup=None):
    """Is every part on this PC? Then nothing it does may reach out."""
    s = setup or now()
    return not any(goes(s[role]) for role in ("brain", "thinker")) and s["voice"]["use"] != "chatgpt" and not any(served(s).values())


def served(s):
    """The speech servers that are not on this PC itself, and ElevenLabs: where what he says goes, and where what it answers goes to be spoken. Empty if that stays here."""
    far = lambda table, on: urlsplit(table["address"]).hostname if on and not at_home(table) else ""
    ears = s.get("ears", {})
    return dict(ears="ElevenLabs" if ears.get("use") == "elevenlabs" else far(ears, ears.get("use") == "server"), voice=far(s["voice"], s["voice"]["use"] == "local" and s["voice"].get("engine") == "server"))


def goes(m):
    """Who gets to see what this model is asked. Nothing if it runs on this PC."""
    if cloud(m):
        return "Ollama's cloud"
    if m["use"] == "local":
        return "" if at_home(m) else f"another PC of yours, {urlsplit(m['address']).hostname}"
    if m["use"] == "claude" or m.get("maker") == "anthropic":
        return "Anthropic"
    host = urlsplit(m.get("address", "")).hostname or "api.openai.com"
    return {"api.openai.com": "OpenAI", "openrouter.ai": "OpenRouter (openrouter.ai), and through it to whoever runs the model",
            "api.aimlapi.com": "AI/ML API (aimlapi.com), and through it to whoever runs the model",
            "api.martllm.com": "MartLLM (martllm.com), and through it to an independent seller who may be able to read it"}.get(host, host)


def leaves(setup=None):
    """What goes out of this PC with these parts, in plain words."""
    s = setup or now()
    to, live = list(dict.fromkeys(x for x in (goes(s["brain"]), goes(s["thinker"])) if x)), s["voice"]["use"] == "chatgpt"
    if "Anthropic" not in to and "workers" in addons(["workers"], s):
        to.append("Anthropic, for your background agents")
    sky = " If you ask for the weather, the town goes to Open-Meteo.com." if addons(["weather"], s) else ""
    if any(x.startswith("MartLLM ") for x in to):          # a sentence of its own: in the list it would hide who comes behind it. Not offered anywhere, but whoever types the address in has to know
        sky += ' By its own account MartLLM can pass what it gets on to sellers that it has not verified, unless "Verified providers only" is on for your key there.'
    sky += " Once a day it asks GitHub for the newest version of TerpPilot, unless you turned that off, and nothing about you goes along." if addons(["renew"], s) and not stays(s) else ""           # see renew.py: with every part here it only looks when he asks
    other = s["addons"].get("extra", [])
    theirs = f" What somebody else's add-on sends is up to its author: {', '.join(other)}." if other else ""
    ran = list(s.get("servers") or {}) if "servers" in addons(["servers"], s) else []
    theirs += f" A server you connected gets what you have it look up or do, and what it sends on is up to its maker: {', '.join(ran)}." if ran else ""
    other, far = other or ran, served(s)
    if not to and not live and not any(far.values()):
        return ("TerpPilot sends nothing you say, and nothing in your windows, out of this PC." if other else "Nothing you say, and nothing in your windows, leaves this PC.") + " Websites you open and messages you send still do." + sky + theirs
    asked = "What you ask, the text or a picture of the window it is about, passages of your own documents when you ask about those, which windows are open, and what Terp remembers about you go to " + " and to ".join(to) + "." if to else "Planning and thinking stay on this PC."
    mine = "What you dictate" if s["voice"]["use"] == "none" else "Your voice"
    hears = f" In a call your voice goes to ElevenLabs{', as well' if live else ''}, with up to a hundred short names from the window in front." if s.get("ears", {}).get("use") == "elevenlabs" else \
        f" {mine} goes to your speech server, {far['ears']}{', as well' if live else ''}." if far["ears"] else " Your voice stays on this PC." if s["voice"]["use"] == "local" else ""
    says = f" What it says aloud goes to {'that server' if far['voice'] == far['ears'] else 'your speech server, ' + far['voice']}, to be spoken." if far["voice"] else ""
    return asked + (" During a call your voice goes to OpenAI, live from your microphone, with the title of the window in front, what Terp remembers about you and what it answers." if live else "") + hears + says + sky + theirs


def told(setup=None, whose="your"):
    """The parts in plain words: for the settings page, and for the voice when he asks what it runs on."""
    s = setup or now()

    def one(m):
        where = dict(claude=f"on {whose} Claude plan", chatgpt=f"on {whose} ChatGPT plan", api=f"with {whose} own key").get(m["use"]) or (
            "in Ollama's cloud" if cloud(m) else f"on {whose} own PC" if at_home(m) else f"on {whose} own network")
        return f"{called(m['model'])}, {where}"
    server = lambda m: f"{whose} speech server, {'on this PC' if at_home(m) else 'on another PC'}" + (f": {m['model']}" if m.get("model") else "")
    return dict(brain=one(s["brain"]), thinker=one(s["thinker"]),
                voice=dict(chatgpt=f"ChatGPT live voice, on {whose} plan", local=server(s["voice"]) if s["voice"].get("engine") == "server" else f"speech on {whose} own PC", none="off, typing only")[s["voice"]["use"]],
                ears=server(s["ears"]) if s["ears"]["use"] == "server" else dict(auto="the best this PC can run", elevenlabs=f"ElevenLabs Scribe v3 Live, with {whose} own key", large="the large model", small="the small model", tiny="the smallest model", off="off")[s["ears"]["use"]])


def about(setup=None, short=False):
    """For questions about TerpPilot itself. Without it, the planner said it could not confirm that TerpPilot works with local models."""
    t = told(setup, "their")
    if short:
        return (f"\n\nabout: you are TerpPilot (Terp), a free, open source Windows assistant by OnlyTerp. Brain: a Claude or ChatGPT plan, an API key or a local model. "
                f"This copy: {t['brain']}; voice {t['voice']}. More: licence, all it can do.")
    return ("\n\nAbout yourself, only for when somebody asks: TerpPilot, called Terp, is a free voice assistant for Windows by OnlyTerp, open source under Apache 2.0, at github.com/OnlyTerp/TerpPilot. "
            "Its brain can be a Claude plan, a ChatGPT plan, any model with an API key, or a local model through Ollama, LM Studio, llama.cpp or vLLM. Its voice can be ChatGPT's, one on the PC itself, or a speech server of their own, which can hear as well. With all of it on the PC, nothing leaves the PC. "
            "It works in apps and browsers in the background, draws on the screen, messages other AI agents and runs its own, and other agents can use it through MCP. It asks before it sends, posts, buys or deletes. "
            f"This copy runs on: planning {t['brain']}; hard thinking {t['thinker']}; voice {t['voice']}; speech recognition {t['ears']}.")


VOICE = "ChatGPT", "chatgpt.com", 443


def where(m):
    """Where this brain is asked: (what to call it, host, port)."""
    if m["use"] == "chatgpt":
        return VOICE
    if m["use"] == "claude" or m.get("maker") == "anthropic":
        return "Claude", "api.anthropic.com", 443
    u = urlsplit(m.get("address") or "https://api.openai.com")
    port = u.port or (443 if u.scheme == "https" else 80)
    return f"{u.hostname}:{port}" if m["use"] == "local" else u.hostname, u.hostname, port


def reaches(setup=None):
    """Everything outside this program that has to be there."""
    s = setup or now()
    out = [where(s["brain"]), where(s["thinker"])]
    if s["voice"]["use"] == "chatgpt" and not silent.on:
        out.append(VOICE)
    return list(dict.fromkeys(out))


SCRIPTED, SCRIPTING = {}, threading.Lock()       # (script, host): (until when that counts, the proxy)


def scripted(host):
    """The proxy that a company's script names for this host, or "". Windows can be given the address of such a script in place of a proxy's own, and then nothing else in its settings
    says that there is one. Windows itself runs the script. Asked anew after a minute: at home it says something else than in the office."""
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings")
        try:
            script = str(winreg.QueryValueEx(key, "AutoConfigURL")[0] or "")
        finally:
            key.Close()
    except OSError:
        return ""
    if not script:
        return ""

    def look():
        try:
            way = next((f"http://{x}" for x in ways(run_script(script, host)) if knock(x)), "")
        except (OSError, ValueError, AttributeError):
            way = ""
        SCRIPTED[script, host] = time.monotonic() + (60 if way else 15), way
    with SCRIPTING:
        if SCRIPTED.get((script, host), (0, ""))[0] < time.monotonic():
            t = threading.Thread(target=look, daemon=True)
            t.start()
            t.join(3)                           # a script that cannot be fetched holds nothing up. What it says later counts from then on
        return SCRIPTED.get((script, host), (0, ""))[1]


def ways(said):
    """The proxies in what Windows gives back, as host:port: "one.example:8080;two.example", or with the kind in front. No SOCKS: neither Claude Code nor Codex is sure to know that."""
    found = [re.fullmatch(r"(?:(?:https?=)?(?:http://)?)([\w.-]+|\[[\da-fA-F:]+\])(?::(\d{1,5}))?/?", x) for x in re.split(r"[;\s]+", said or "")]
    return [f"{m[1]}:{m[2] or 80}" for m in found if m]


def knock(at):
    import socket
    u = urlsplit("//" + at)
    try:
        socket.create_connection((u.hostname, u.port), 1).close()
        return True
    except (OSError, ValueError):
        return False


def run_script(script, host):
    """What Windows says after it ran that script for this host: a list of proxies, or nothing for the straight way. His sign-in to Windows is not given to whoever has the script."""
    import ctypes
    from ctypes import wintypes as w

    class Ask(ctypes.Structure):
        _fields_ = [("flags", w.DWORD), ("detect", w.DWORD), ("script", w.LPCWSTR), ("none", ctypes.c_void_p), ("zero", w.DWORD), ("sign_in", w.BOOL)]

    class Said(ctypes.Structure):
        _fields_ = [("kind", w.DWORD), ("proxy", ctypes.c_void_p), ("around", ctypes.c_void_p)]
    http, free = ctypes.WinDLL("winhttp"), ctypes.WinDLL("kernel32").GlobalFree
    http.WinHttpOpen.restype, http.WinHttpOpen.argtypes = ctypes.c_void_p, (w.LPCWSTR, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD)
    http.WinHttpSetTimeouts.argtypes = (ctypes.c_void_p, *[ctypes.c_int] * 4)
    http.WinHttpGetProxyForUrl.argtypes = (ctypes.c_void_p, w.LPCWSTR, ctypes.POINTER(Ask), ctypes.POINTER(Said))
    http.WinHttpCloseHandle.argtypes = free.argtypes = (ctypes.c_void_p,)
    free.restype = ctypes.c_void_p
    session, said = http.WinHttpOpen("TerpPilot", 1, None, None, 0), Said()         # 1: the script itself is fetched the straight way
    if not session:
        return ""
    try:
        http.WinHttpSetTimeouts(session, 5000, 5000, 5000, 5000)
        if not http.WinHttpGetProxyForUrl(session, f"https://{host}/", ctypes.byref(Ask(flags=2, script=script)), ctypes.byref(said)):         # 2: the script is at this address
            return ""
        return ctypes.wstring_at(said.proxy) if said.kind == 3 and said.proxy else ""          # 3: through a proxy
    finally:
        for text in (said.proxy, said.around):
            text and free(text)
        http.WinHttpCloseHandle(session)


def door(host, port):
    """Where to knock to see whether it is there: at the address itself, or at the proxy that everything has to go through on a company's PC."""
    import urllib.request
    home, his = at_home(dict(address=f"//{host}")), os.environ.get("HTTPS_PROXY") or os.environ.get("ALL_PROXY")
    if not home and not his and (way := scripted(host)):
        u = urlsplit(way)
        return u.hostname, u.port or 80
    way = "" if home else urllib.request.getproxies().get("https" if port == 443 else "http", "")
    if not way or urllib.request.proxy_bypass(host):
        return host, port
    u = urlsplit(way if "://" in way else "http://" + way)
    return u.hostname, u.port or 80


def way_out(host="api.anthropic.com"):
    """The proxy that stands in Windows' settings, or in the script they name, as the variables Claude Code and Codex go by: they do not look there, and behind a company's proxy or a VPN program they would reach
    nobody. Nothing where he set the variables himself, or when that proxy does not answer: a VPN that was closed leaves its address behind."""
    import socket, urllib.request
    if os.environ.get("HTTPS_PROXY") or os.environ.get("ALL_PROXY"):
        return {}
    direct = os.environ.get("NO_PROXY") or "localhost,127.0.0.1,::1"
    if way := scripted(host):
        return dict(HTTPS_PROXY=way, HTTP_PROXY=way, NO_PROXY=direct)
    way = urllib.request.getproxies_registry().get("https", "")
    u = urlsplit(way)
    if u.scheme not in ("http", "https") or not u.hostname or urllib.request.proxy_bypass_registry(host):
        return {}
    try:
        socket.create_connection((u.hostname, u.port or 80), 1).close()
    except (OSError, ValueError):
        return {}
    return dict(HTTPS_PROXY=way, HTTP_PROXY=way, NO_PROXY=direct)


def addons(names, setup=None):
    """Which of these add-ons are wanted."""
    s = setup or now()
    only, out = s["addons"].get("use"), s["addons"].get("leave_out", [])
    if "claude" not in (s["brain"]["use"], s["thinker"]["use"]) and not only:
        out = out + ["workers"]                 # its agents are Claude's own
    if not s.get("servers"):
        out = out + ["servers"]                 # none is connected
    return [n for n in names if (not only or n in only or n == "privacy") and n not in out]
