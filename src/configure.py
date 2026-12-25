"""Chooses what TerpPilot runs on, and writes data/setup.toml. install.cmd starts it; it also works by itself.

    python src/configure.py                                   asks
    python src/configure.py --brain local --voice local       finds the model server on this PC by itself
    python src/configure.py --brain local --address http://my-server:8080/v1 --model NAME
    python src/configure.py --brain api --address https://openrouter.ai/api/v1 --key OPENROUTER_API_KEY --model NAME
    python src/configure.py --servers                         which model servers answer, and what they have
    python src/configure.py --speaker kokoro                  a more natural voice on this PC, or piper. Says what it downloads, and asks first
    python src/configure.py --ears gpu --languages            the speech models, and the one that understands more than English (cpu without an NVIDIA card)

When it asks, what this PC has already comes first: a sign-in, a model server, a key. --yes without --brain never looks: that is always Claude, and the live voice, so
that the same command gives the same setup on every PC.

--key takes the NAME of an environment variable, never the key. What you do not name stays as it was. An older setup.toml is kept as setup.before.toml.
"""
import argparse
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import parts

SERVERS = (("Ollama", 11434), ("LM Studio", 1234), ("llama.cpp", 8080), ("vLLM", 8000))
ROOM = 32768                    # tokens. The rules alone are about 12,000
BEST = ((23, "qwen3.8:27b-q4_K_M", 18, "the best one measured so far"),          # from so many GB on the card: which one, how many GB to download, what it is like. docs/LOCAL.md says the same
        (12, "gemma4:12b-it-qat", 7.2, "it gets most things right, and you wait for it"))
OWN = "terppilot-"              # what the copies that this program makes in Ollama are called
SERVICES = dict(OPENROUTER="https://openrouter.ai/api/v1", GROQ="https://api.groq.com/openai/v1", MISTRAL="https://api.mistral.ai/v1",
                DEEPSEEK="https://api.deepseek.com/v1", GEMINI="https://generativelanguage.googleapis.com/v1beta/openai", AIMLAPI="https://api.aimlapi.com/v1")      # by the name of the key
WEIGHT = {"distil-large-v3": "1.5 GB", "small.en": "480 MB", "base.en": "145 MB", "tiny.en": "75 MB",
          "large-v3-turbo": "1.6 GB", "small": "480 MB", "tiny": "75 MB"}
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))           # a company's proxy cannot reach this PC itself


def get(url, send=None, wait=2):
    ask = urllib.request.Request(url, json.dumps(send).encode() if send is not None else None, {"Content-Type": "application/json"})
    with (DIRECT.open if parts.at_home(dict(address=url)) else urllib.request.urlopen)(ask, timeout=wait) as r:
        return json.loads(r.read() or b"{}")


def base(address):
    """What people type, as the address of an OpenAI-style service."""
    address = address if "://" in address else "http://" + address
    return address.rstrip("/") if urlsplit(address).path.strip("/") else address.rstrip("/") + "/v1"


def models(address):
    """The chat models a server has, or None if nothing answers."""
    try:
        got = get(address + "/models")
        return [m["id"] for m in got.get("data") or [] if not re.search(r"(?i)embed|rerank|whisper", m["id"])]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):       # the last one: something else lives at that port, or it is no address
        return None


def servers():
    out = []
    for name, port in SERVERS:
        address = f"http://127.0.0.1:{port}/v1"
        have = models(address)
        if have is not None:
            out.append((name, address, have))
    return out


def ollama(address):
    """Is this Ollama? Then its own address, without /v1."""
    root = address.removesuffix("/v1")
    try:
        return root if "version" in get(root + "/api/version") else None
    except (OSError, ValueError):
        return None


def roomy(root, model):
    """Ollama gives a model 4,000 tokens on most cards, and silently cuts off the rest. So the model gets a second name with enough room.
    It shares the files of the first one, and takes no more space."""
    if model.startswith(OWN):
        return model
    name = OWN + re.sub(r"[^a-z0-9._-]+", "-", model.lower().removesuffix(":latest")).strip("-")
    get(root + "/api/create", dict(model=name, **{"from": model}, parameters=dict(num_ctx=ROOM), stream=False), wait=120)
    return name


def can(root, model):
    """What Ollama says about it: vision, thinking, ..."""
    try:
        return get(root + "/api/show", dict(model=model)).get("capabilities") or []
    except (OSError, ValueError):
        return []


def sizes(root):
    """How big Ollama's models are, in GB."""
    try:
        return {m["name"]: m["size"] / 1e9 for m in get(root + "/api/tags")["models"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def loaded(address, model):
    """LM Studio lists every model he has, and loads one with the first question, with the room that is set for it there: often far too little. How many tokens this one has now,
    0 if it is not loaded, None if this is not LM Studio, or an older one that does not say."""
    try:
        for m in get(address.removesuffix("/v1") + "/api/v1/models")["models"]:
            its = {i["id"]: int(i["config"]["context_length"]) for i in m["loaded_instances"]}
            if model in its or model == m["key"]:
                return its.get(model) or max(its.values(), default=0)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
        pass
    return None


def cards():
    """Memory of each NVIDIA card in GB."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=0x08000000)
        return [round(int(mb) / 1024) for mb in r.stdout.split() if mb.isdigit()]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def card():
    """Memory of the biggest NVIDIA card in GB, or 0. others() knows the cards of other makers."""
    return max(cards(), default=0)


def others():
    """AMD's and Intel's graphics as Windows lists them: (name, GB, or None where it does not say). It keeps a card that was taken out, too."""
    import winreg
    out = []
    for i in range(12):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{i:04}") as key:
                name = str(winreg.QueryValueEx(key, "DriverDesc")[0])
                try:
                    size = winreg.QueryValueEx(key, "HardwareInformation.qwMemorySize")[0]
                    gb = round((int.from_bytes(size, "little") if isinstance(size, bytes) else int(size)) / 2 ** 30)
                except (OSError, TypeError, ValueError):
                    gb = None
        except OSError:
            continue
        if re.search(r"(?i)\b(amd|radeon|intel|arc)\b", name) and (name, gb) not in out:
            out.append((name, gb))
    return sorted(out, key=lambda c: -(c[1] or 0))


def quick(address, model):
    """Should this model plan without thinking first? Only where that was measured to be better: Qwen 3.x of about 27B did all 22 test tasks that way,
    in half the time. Gemma 12B changed the wrong thing in 7 of 22. And only if this server really does it."""
    if not re.search(r"(?i)qwen[-_ .]?3[\W_]?\d?.*?(?<!\d)(?:2[7-9]|3[0-2])b(?!-a\d)", model):
        return False
    try:
        got = get(address + "/chat/completions", dict(model=model, messages=[dict(role="user", content="Reply with the one word: ready")], max_tokens=30, reasoning_effort="none"), wait=180)
        said = got["choices"][0]["message"]
        return "ready" in (said.get("content") or "").lower() and "<think" not in said["content"] and not (said.get("reasoning_content") or said.get("reasoning"))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return False


def choose(question, choices, yes, at=0):
    """One of [(value, what to show)]."""
    if yes or len(choices) == 1:
        return choices[at][0]
    print(f"\n    {question}")
    for i, (_, text) in enumerate(choices, 1):
        print(f"      {i}  {text}")
    while True:
        said = input(f"    Number [{at + 1}]: ").strip() or str(at + 1)
        if said.isdigit() and 0 < int(said) <= len(choices):
            return choices[int(said) - 1][0]
        print(f"    A number from 1 to {len(choices)}, please. Enter alone takes the one in brackets")


def look(brain=True, wait=6):
    """What is on this PC already, everything asked at once, and what has not answered in time is left. Only the names of keys, never what is in them.
    Nothing in here may stop the setup: what could not be found out is not in the answer, and the question is asked without it."""
    found, answers = {}, {}

    def plan(who):
        import accounts                         # not at the top: it needs Windows, and starts Claude Code or Codex
        found[who] = "unknown" if accounts.program(who) else "missing"
        if found[who] == "unknown":
            how = accounts.state(who)
            alone = dict(brain=dict(use="claude"), thinker=dict(use="claude"), voice=dict(use="none"), addons={})
            found[who] = "key" if who == "claude" and how in ("in", "unknown") and accounts.billed(alone) else how

    def server(name, port):                     # not one after the other: Windows takes two seconds to say that nobody is there
        answers[port] = (name, models(f"http://127.0.0.1:{port}/v1"))

    def quietly(do, *about):
        try:
            do(*about)
        except Exception:
            pass
    jobs = [(plan, "chatgpt")] + ([(plan, "claude"), (lambda: found.update(card=card()),), *((server, name, port) for name, port in SERVERS)] if brain else [])
    threads, until = [threading.Thread(target=quietly, args=job, daemon=True) for job in jobs], time.monotonic() + wait
    [t.start() for t in threads]
    [t.join(max(0, until - time.monotonic())) for t in threads]
    keys = [k for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", *(f"{s}_API_KEY" for s in SERVICES)) if os.environ.get(k)]
    return dict(found, keys=keys, servers=[(name, have) for name, have in (answers.get(port, ("", None)) for _, port in SERVERS) if have is not None])


SIGNED = {"in": "Signed in on this PC", "out": "{} is here, and you sign in once", "unknown": "{} is here, but did not say whether you are signed in", "missing": "{} is not here yet: setup offers to install it, and you sign in once"}


def ordered(ranked, now):
    """The likeliest first, so that Enter is right for most people. What he has already comes before all others. ranked: [(how far down, value, what to show)]."""
    return [(value, text + (". This is what you have now" if value == now else "")) for _, value, text in sorted(ranked, key=lambda r: (r[1] != now, r[0]))]


def thinking(found, now=""):
    """The choices for the brain, from what look() found. What works at once comes first, then what needs a sign-in, then what costs per use, then what has to be installed."""
    claude, codex, keys, gb = found.get("claude"), found.get("chatgpt"), found.get("keys", []), found.get("card", 0)
    here = {name: len([m for m in have if not m.startswith(OWN) and not parts.cloud(dict(use="local", model=m))]) for name, have in found.get("servers", [])}
    full = [f"{name} is running with {n} model{'s' * (n != 1)}" for name, n in here.items() if n]
    runs = ", ".join(full) or (f"{next(iter(here))} is running, but has no model on this PC yet" if here else "No model server is running yet")
    fits = f"Your {gb} GB card is enough for a good one" if gb >= 23 else f"With your {gb} GB card it works, but slowly" if gb else "Needs a good graphics card, and no NVIDIA card was found"
    how = {"in": 0, "unknown": 2, "out": 3, "key": 4, "missing": 6}
    return ordered([
        (how.get(claude, 6), "claude", "Your Claude plan. Best tested, fastest" + (". But Windows has a key in ANTHROPIC_API_KEY, and Claude Code bills that one, not your plan" if claude == "key" else f". {SIGNED[claude].format('Claude Code')}" if claude in SIGNED else "")),
        (how.get(codex, 6) + .5, "chatgpt", "Your ChatGPT plan" + (". Codex uses an API key now, so you sign in once" if codex == "key" else f". {SIGNED[codex].format('Codex')}" if codex in SIGNED else "")),
        (1 if full and gb >= 12 else 7, "local", f"A model on your own PC or network. {runs}. {fits}"),            # 12 GB: below that nobody has measured one that is good enough, see docs/LOCAL.md
        (5 if keys else 8, "api", (f"An API key, and every request costs. {' and '.join(keys[:2])}{f' and {len(keys) - 2} more' if len(keys) > 2 else ''} {'is' if len(keys) == 1 else 'are'} set on this PC" if keys else
                                   "An API key, and every request costs: Anthropic, OpenAI, OpenRouter and others. None of the usual ones is set on this PC"))], now)


def talking(found, brain, now=""):
    """The choices for the voice. The live one runs on a ChatGPT plan, so without Codex on this PC it comes first only for somebody who has just chosen that plan."""
    codex = found.get("chatgpt")
    needs = f". {SIGNED[codex].format('Codex')}" if codex in SIGNED and (codex == "in" or brain != "chatgpt") else ". Codex uses an API key now, so you sign in once" if codex == "key" and brain != "chatgpt" else ""
    alone = brain == "local" or brain != "chatgpt" and codex in ("missing", "key")
    return ordered([(1, "chatgpt", "Live voice, on your ChatGPT plan. Sounds best" + needs), (0 if alone else 2, "local", "On this PC only: Whisper hears you, Windows' own voice answers. Nothing to sign in to"), (3, "none", "Typing only")], now)


def stop(text):
    print(f"\n    {text}")
    raise SystemExit(1)


def agreed(question, at="n"):
    return (input(f"    {question} y or n [{at}]: ").strip().lower() or at) in ("y", "yes")


def program(name):
    """Where Ollama or LM Studio is on this PC, or nothing. The PATH of this window does not know yet what was installed a minute ago."""
    exe, usual = {"Ollama": ("ollama", Path(os.environ.get("LOCALAPPDATA") or "none", "Programs/Ollama/ollama.exe")), "LM Studio": ("lms", Path.home() / ".lmstudio/bin/lms.exe")}[name]
    return shutil.which(exe) or (str(usual) if usual.is_file() else "")


def started(exe, wait=30):
    """Starts Ollama the way its own command line does: any command brings up its app when nothing answers. Nothing of ours may hang on to what it writes, because the app keeps that open."""
    try:
        subprocess.run([exe, "list"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=wait, creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        pass
    end, address = time.monotonic() + wait, f"http://127.0.0.1:{dict(SERVERS)['Ollama']}/v1"
    while not (there := models(address) is not None) and time.monotonic() < end:
        time.sleep(.5)
    return there


def pull(root, model):
    """Has Ollama download a model, which goes on by itself where it broke off. What went wrong, or nothing."""
    ask = urllib.request.Request(root + "/api/pull", json.dumps(dict(model=model)).encode(), {"Content-Type": "application/json"})
    here, shown, live = {}, "", sys.stdout.isatty()
    try:
        with DIRECT.open(ask, timeout=900) as r:                # it says nothing for minutes while it checks many gigabytes
            for line in r:
                got = json.loads(line) if line.strip() else {}
                if got.get("error"):
                    return str(got["error"])[:300]
                if got.get("status") == "success":
                    print("\n    It is here")
                    return ""
                if got.get("total"):
                    here[got.get("digest")] = got.get("completed", 0), got["total"]
                done, whole = (sum(x) / 1e9 for x in zip(*here.values())) if here else (0, 0)
                now = "checking what came" if "verifying" in got.get("status", "") else f"{done:.1f} of {whole:.1f} GB" if live else f"{done / whole * 10 // 1 * 10:.0f} percent" if whole else ""
                if now and now != shown:
                    print(f"\r    {model}: {now:<20}" if live else f"    {model}: {now}", end="" if live else "\n", flush=True)
                    shown = now
        return "It broke off"
    except urllib.error.HTTPError as e:
        try:
            return str(json.loads(e.read())["error"])[:300]
        except (OSError, ValueError, KeyError, TypeError):
            return str(e)
    except (OSError, ValueError, AttributeError, http.client.HTTPException) as e:
        return str(e)[:300] or type(e).__name__
    except KeyboardInterrupt:
        print("\n    What came so far stays. The next time it goes on from there")
        raise


def fitting():
    """Which of BEST is for this PC, or None, and what is known about its card."""
    own = cards()
    name, gb = ("", max(own)) if own else next(iter(others()), ("", 0))
    if own:
        text = f"Your NVIDIA card has {gb} GB."
    elif gb:
        text = f"Windows lists this card: {name}, {gb} GB. Ollama can use many of AMD's and Intel's cards, but how quick TerpPilot is on yours, nobody has measured. While it answers, ollama ps should say 100% GPU."
    elif name:
        text = f"Windows lists this card: {name}, " + ("but not how much memory it has." if gb is None else "with next to no memory of its own.")
    else:
        text = "No graphics card was found."
    best = next((b for b in BEST if gb and gb >= b[0]), None)
    if not best:
        text += f" docs/LOCAL.md recommends a model from {BEST[-1][0]} GB on, and none for less." + (" A Claude or ChatGPT plan needs no card: run install.cmd again for that." if gb is not None else "")
    return best, text


def step(seen, a):
    """No server on this PC has a model yet. What is the one thing to do? If this program can do it, it asks, does it and returns nothing. With --yes it never does: nobody reads how much that is."""
    empty = {name: address for name, address, _ in seen}
    best, about = fitting()
    if "Ollama" in empty:
        if a.model:
            return f"Ollama runs, but it has no model yet. Get yours in a second window: ollama pull {a.model}"
        if not best:
            return f"Ollama runs, but it has no model yet. {about} To get one: ollama pull MODEL, in a second window."
        _, model, size, like = best
        if a.yes:
            return f"Ollama runs, but it has no model yet. {about} docs/LOCAL.md recommends {model}, {size} GB: {like}. To get it: ollama pull {model}"
        print(f"\n    Ollama runs, but it has no model yet. {about}\n    docs/LOCAL.md recommends {model}: {like}. Ollama would download {size} GB from ollama.com")
        if agreed("Download it now?"):
            wrong = pull(empty["Ollama"].removesuffix("/v1"), model)
            return wrong and f"That did not work. Ollama says: {wrong}\n    What came so far stays. Press Enter and say y, and it goes on from there."
        return "Nothing was downloaded. To get another one: ollama pull MODEL, in a second window. docs/LOCAL.md says what fits."
    if "LM Studio" in empty:
        return f"LM Studio runs, but no model is loaded. Get one in its window, if you have none, then load it in a second PowerShell window: lms load MODEL --context-length {ROOM} --gpu max"
    if empty:
        name, address = next(iter(empty.items()))
        return f"{name} answers at {address}, but it has no model. Start it again with one: docs/LOCAL.md shows how."
    if exe := program("Ollama"):
        if a.yes:
            return "Ollama is installed, but it is not running. Start it from the Start menu."
        print("\n    Ollama is installed, but it is not running")
        if not agreed("Start it now?", "y"):
            return "Start Ollama from the Start menu, or another model server: docs/LOCAL.md shows how."
        print("    Starting it. That can take half a minute", flush=True)
        return "" if started(exe) else "Ollama does not answer yet. Open it from the Start menu, and wait until its icon stands beside the clock."
    if program("LM Studio"):
        return f"LM Studio is installed, but its server is off. In a second PowerShell window: lms load MODEL --context-length {ROOM} --gpu max, and then lms server start --port 1234"
    return ("No program for models runs on this PC. The easiest one is Ollama. Open a second PowerShell window and run: winget install Ollama.Ollama. Or get it from https://ollama.com/download\n    " + about +
            (f" Then: ollama pull {a.model}" if a.model else f" For that, docs/LOCAL.md recommends {best[1]}, {best[2]} GB to download" + (f": ollama pull {best[1]}" if a.yes else ". I ask about it once Ollama is here.") if best else ""))


def reach(said):
    """What he typed, as an address, and the models there: None if nothing answers. People know the name of their other PC, not the port, so without one the usual ones are tried."""
    address = base(said)
    have = models(address)
    if have is None and re.fullmatch(r"[\w.-]+", said):
        for _, port in SERVERS:
            if (more := models(at := base(f"{said}:{port}"))) is not None:
                return at, more
    return address, have


def found_at(a):
    """The address of a server, and its models. While there is none, he hears what is missing, and gets time to do it."""
    while True:
        if a.address:
            address, have = reach(a.address)
            if have:
                return address, have
            home = parts.at_home(dict(address=address))
            if have is not None:
                text = step([("Ollama", address, [])], a) if home and ollama(address) else f"{address} answers, but it has no model yet. Get or load one there: docs/LOCAL.md shows how."
            else:
                text = f"No model answers at {address}. " + ("Start your model server with a model in it: docs/LOCAL.md shows how for each one." if home else
                       "On that PC, start the server so that your network can reach it: OLLAMA_HOST=0.0.0.0 for Ollama, --host 0.0.0.0 for llama.cpp. Its firewall has to let this PC in, too.")
        else:
            seen = servers()
            if full := [s for s in seen if s[2]]:
                address = choose("Which one?", [(s[1], f"{s[0]}, {len(s[2])} model{'s' * (len(s[2]) != 1)}") for s in full], a.yes)
                return address, next(s[2] for s in full if s[1] == address)
            text = step(seen, a)
        if not text:
            continue
        if a.yes:
            stop(text)
        print(f"\n    {text}")
        a.address = input("    Then press Enter, and I look again. Is the model on another PC? Type the address of that one. Ctrl+C stops: ").strip() or a.address


def local(a):
    """Which model, where. Returns the [brain] table."""
    address, have = found_at(a)
    shown = [m for m in have if not m.startswith(OWN)] or have
    if a.model and a.model not in have and a.model + ":latest" not in have:
        stop(f"{address} has no model called {a.model}. It has: {', '.join(shown) or 'none'}")
    if not a.model and a.yes and len(shown) > 1:
        stop(f"There are several models, so say which one with -Model: {', '.join(shown)}")
    look, root = [], ollama(address)
    big, mine = sizes(root) if root else {}, cards() if parts.at_home(dict(address=address)) else []
    room = sum(mine)                                            # Ollama spreads a model over all of them when one is too small
    space = f"{room} GB card" if len(mine) < 2 else f"{len(mine)} cards with {room} GB together"
    away = lambda m: parts.cloud(dict(use="local", model=m))
    heavy = lambda m: room and big.get(m, big.get(m + ":latest", 0)) + 2 > room             # 2 GB for what it has to keep in mind
    model = a.model or choose("Which model?", [(m, m + (". Runs in Ollama's cloud, not on this PC" if away(m) else f", {big[m]:.0f} GB" if m in big else "") + (f". Too big for your {space}, so slow" if heavy(m) else "")) for m in shown], a.yes)
    if away(model) and not a.model and (a.yes or len(shown) == 1):          # nobody chose it from a list that says so
        text = f"The only model there is {model}, and it runs in Ollama's cloud, not on this PC: what you ask and the text of your windows go there."
        if a.yes:
            stop(f"{text} If that is what you want, say so with -Model {model}")
        print(f"\n    {text}")
        if not agreed("Use it?"):
            stop("Then get one that runs here: ollama pull MODEL. docs/LOCAL.md says which one fits your card. After that, run install.cmd again.")
    if heavy(model):
        print(f"    {model} does not fit into your {space}, so part of it runs on the processor and every answer takes long. docs/LOCAL.md says what fits")
    if root:
        look = can(root, model)
        try:
            first, model = model, roomy(root, model)
            if model != first:
                print(f"    Ollama now also has {model}: the same files, with room for {ROOM:,} tokens")
        except (OSError, ValueError) as e:
            print(f"    Ollama could not make room by itself ({str(e)[:80]}). Set its context length to {ROOM} in its settings.")
    elif (has := loaded(address, model)) is not None and has < ROOM:
        print(f"\n    LM Studio {f'gives {model} only {has:,} tokens' if has else f'has not loaded {model} yet, and by itself it may give it too little room'}. TerpPilot needs {ROOM:,}. {'In a second PowerShell window' if parts.at_home(dict(address=address)) else 'On that PC, in PowerShell'}:" +
              (f"\n      lms unload {model}" if has else "") + f"\n      lms load {model} --context-length {ROOM} --gpu max\n    So that it stays that way: My Models in LM Studio, the gear beside the model, Context Length {ROOM}")
        if not a.yes:
            input("    Press Enter when it is loaded, or to go on as it is: ")
    out = dict(use="local", address=address, model=model, context=ROOM, sees="vision" in look)
    if quick(address, model):
        out["effort"] = "none"
        print("    It plans without thinking first: with this model that is quicker and was more accurate too. Hard questions still get thought about")
    return out


def api(a):
    key = a.key or (input("\n    Name of the environment variable that holds your key, never the key itself [ANTHROPIC_API_KEY]: ").strip() if not a.yes else "") or "ANTHROPIC_API_KEY"
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{2,60}", key) or key.startswith("sk"):
        stop("That has to be the NAME of an environment variable, such as OPENROUTER_API_KEY. Never put the key itself here.")
    maker = a.maker or ("openai" if a.address or "ANTHROPIC" not in key.upper() else "anthropic")
    out = dict(use="api", maker=maker, key=key)
    address = a.address or next((at for name, at in SERVICES.items() if maker == "openai" and name in key.upper()), "")
    if not address and maker == "openai" and "OPENAI" not in key.upper() and not a.yes:
        address = input("    Address of the service [https://api.openai.com/v1]: ").strip()
    if address:
        out["address"] = base(address)
    if not os.environ.get(key):
        print(f"    {key} is not set on this PC yet. {set_it(key)}")
    if a.model:
        out["model"] = a.model
    elif maker == "openai":
        stop("Say which model as well, with -Model.") if a.yes else out.update(model=input("    Model name: ").strip())
    return out


def set_it(key):
    return f"Press the Windows key, type environment variables, open 'Edit environment variables for your account', and add one called {key} with your key as its value. Then start TerpPilot again"


def before():
    """What the file says now, word for word. Nothing if there is none, or if it is broken."""
    try:
        parts.read()
        return tomllib.loads(parts.FILE.read_text("utf-8-sig"))
    except (parts.Wrong, OSError, ValueError):
        return {}


def toml(v):
    return "{ " + ", ".join(f"{json.dumps(k)} = {toml(x)}" for k, x in v.items()) + " }" if isinstance(v, dict) else json.dumps(v, ensure_ascii=False)


def write(tables):
    text = "# Written by install.cmd. setup.example.toml shows everything that can stand here.\n" + "".join(
        f"\n[{name}]\n" + "".join(f"{k} = {toml(v)}\n" for k, v in table.items()) for name, table in tables.items() if table)
    parts.FILE.parent.mkdir(parents=True, exist_ok=True)
    new = parts.FILE.with_name("setup.new.toml")
    new.write_text(text, "utf-8")
    try:
        parts.read(new)                         # the program itself has to accept it
    except parts.Wrong as e:
        new.unlink()
        stop(str(e).replace("setup.new.toml", "setup.toml"))
    if parts.FILE.is_file():
        shutil.copyfile(parts.FILE, parts.FILE.with_name("setup.before.toml"))
    os.replace(new, parts.FILE)


def ears(device, said, languages=False):
    """Downloads the speech models that the setup needs, and says in the setup which one it is. said: he chose the card or the processor himself. languages: also the one for more than English."""
    had = before()
    own = dict(had.get("ears", {}))
    if device == "gpu" and own.get("use") == "small":       # only small because no card was known
        own["use"] = "auto"
    if said:
        own["device"] = "cpu" if device == "cpu" else "auto"
    if own != had.get("ears", {}):
        write({**had, "ears": own})
    want = parts.read()["ears"]["use"]
    names = dict(large=["distil-large-v3"], small=["small.en"], tiny=["tiny.en"], off=[]).get(want) or (["distil-large-v3", "base.en"] if device == "gpu" else ["base.en"])
    if want == "off":
        names = []
    elif languages:
        names.append(dict(small="small", tiny="tiny").get(want) or ("large-v3-turbo" if device == "gpu" else "small"))
    os.environ.update(HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1")
    try:
        from faster_whisper import download_model
        for n in names:
            print(f"    {n}, {WEIGHT[n]}", end=" ", flush=True)
            download_model(n)
            print("is here")
    except Exception as e:                      # a library, the network or the disk: he can do the same about all of them
        stop(f"That did not work: {str(e).strip().splitlines()[0][:200] if str(e).strip() else type(e).__name__}\n    Check the internet connection and run install.cmd -Keep. It goes on where it stopped.")


SPEAKERS = dict(        # package, its licence, its size, where the voice comes from, the voice's licence, its files and how many MB
    kokoro=("kokoro-onnx", "MIT, and it brings espeak-ng and phonemizer, both GPL-3", "about 30 MB with what it needs, and a newer numpy if yours is older than 2.0.2", "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/", "Apache 2.0",
            {"kokoro-v1.0.int8.onnx": 114, "voices-v1.0.bin": 28}),
    piper=("piper-tts", "GPL-3", "35 MB", "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/high/", "public domain",
           {"en_US-ljspeech-high.onnx": 114, "en_US-ljspeech-high.onnx.json": 0}))


def speaker(which, yes):
    """Puts a better voice for "local" on this PC. Nothing is fetched before he has read what it is and said yes."""
    package, terms, size, place, voice_terms, files = SPEAKERS[which]
    room = parts.HERE.parent / "data" / "voices"
    print(f"\n    {which.title()} talks on this PC. No sound and no text leaves it.\n    Package: {package} from pypi.org ({terms}; {size})\n    Voice:   {', '.join(files)} from {place} ({voice_terms}; {sum(files.values())} MB)\n    Goes to: {room}")
    if not yes and input("    Download and install it? y or n [n]: ").strip().lower() not in ("y", "yes"):
        stop("Nothing was downloaded.")
    own = parts.HERE.parent / ".venv/Scripts/python.exe"        # TerpPilot's own Python, whichever one runs this
    if subprocess.run([str(own) if own.is_file() else sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", package]).returncode:
        stop(f"{package} could not be installed. The lines above say why.")
    room.mkdir(parents=True, exist_ok=True)
    for f in files:
        if not (room / f).is_file():
            print(f"    {f}", end=" ", flush=True)
            part = room / (f + ".part")         # half a file never looks like a whole one
            try:
                with urllib.request.urlopen(place + f, timeout=60) as r, open(part, "wb") as out:
                    shutil.copyfileobj(r, out, 1 << 20)
                    if out.tell() != int(r.headers.get("Content-Length") or out.tell()):
                        raise OSError("it broke off")
            except OSError as e:
                part.unlink(missing_ok=True)
                stop(f"could not be downloaded: {str(e)[:120]}. Run this again.")
            os.replace(part, room / f)
            print("is here")
    print("    Start TerpPilot again, and it talks with it" + ("" if parts.read()["voice"]["use"] == "local" else ' once [voice] in data/setup.toml says use = "local"'))


def uses():
    s = parts.read()
    out = {s[r]["use"] for r in ("brain", "thinker")} & {"claude", "chatgpt"}
    out |= {"home"} if any(s[r]["use"] == "local" and parts.at_home(s[r]) for r in ("brain", "thinker")) else set()             # a model shares this PC's card
    return out | ({"chatgpt"} if s["voice"]["use"] == "chatgpt" else set()) | ({"ears"} if s["voice"]["use"] != "none" and s["ears"]["use"] != "off" else set())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in "brain voice model address key maker ears".split():
        p.add_argument("--" + n, default="", choices=dict(brain=["", *parts.BRAINS], voice=["", "chatgpt", "local", "none"], ears=["", "gpu", "cpu"]).get(n))
    p.add_argument("--speaker", default="", choices=["", *SPEAKERS])
    for n in ("yes", "uses", "servers", "device", "languages"):
        p.add_argument("--" + n, action="store_true")
    a = p.parse_args()
    if a.uses:
        return print(*sorted(uses()))
    if a.ears:
        return ears(a.ears, a.device, a.languages)
    if a.speaker:
        return speaker(a.speaker, a.yes)
    if a.servers:
        return print("\n".join(f"{n}  {at}  {', '.join(have) or 'no models yet'}" for n, at, have in servers()) or "No model server answers on this PC.")
    had = before()
    was = had.get("brain") or {}
    source, spoke = was.get("use", "claude"), had.get("voice", {}).get("use", "chatgpt")
    more = a.model or a.address or a.key or a.maker         # something else about the brain
    if parts.FILE.is_file() and not (a.brain or a.voice or more) and (had or a.yes):
        told = parts.told(parts.read())                     # with a mistake in it, this stops and says which
        if choose("It is set up already.", [(True, f"Leave it as it is: {told['brain']}; voice: {told['voice']}"), (False, "Choose again")], a.yes):
            return print("    data/setup.toml stays as it is")
    asked = not a.brain and not (had and (a.voice or more))
    talk = not a.voice and (asked or bool(a.brain) or not had)              # is the voice a question as well?
    if (asked or talk) and not a.yes:
        print("\n    Looking at what is on this PC already. That takes a few seconds", flush=True)
        found = look(asked)
    brain = a.brain or (source if not asked else "claude" if a.yes else choose("Who should do the thinking?", thinking(found, source if had else ""), False))
    if more and not a.brain and had:                        # the same service, with something else about it
        a.address, a.key, a.maker = a.address or was.get("address", ""), a.key or was.get("key", ""), a.maker or was.get("maker", "")
    stays = had and (brain != "local" or source == "local")                 # a model of his own is new: then the voice at home is the likelier one
    voice = a.voice or (spoke if not talk else ("local" if brain == "local" else spoke) if a.yes else choose("How do you want to talk to it?", talking(found, brain, spoke if stays else ""), False))
    same = had and not a.brain and not more and not asked                  # only the voice is new
    table = dict(was) if same else local(a) if brain == "local" else api(a) if brain == "api" else dict(use=brain, **(dict(model=a.model) if a.model else {}))
    hears = had.get("ears") or (dict(use="small") if voice == "local" else {})
    if voice == "local" and hears.get("use") == "off":
        hears = dict(hears, use="small")
    write(dict(had, brain=table, thinker=had.get("thinker", {}) if brain == source else {}, voice=dict(dict(had.get("voice", {})) if voice == spoke else {}, use=voice), ears=hears))
    if had.get("thinker") and brain != source:
        print("    The separate [thinker] is gone from the settings, because the brain changed. The old settings are in data/setup.before.toml")
    told = parts.told(parts.read())
    print(f"\n    Brain: {told['brain']}\n    Voice: {told['voice']}\n    Kept in data/setup.toml")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except parts.Wrong as e:
        stop(str(e))
    except (KeyboardInterrupt, EOFError):
        stop("Stopped. Nothing was changed.")
