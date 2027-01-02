"""control.py prepare MACHINE | ready | task | usage: set TerpPilot up as a person does in its settings; wait until it takes
tasks; give it the sentence, pass on what it asks, and wait for its end; print what its model's calls used.

A sentence goes the way that TerpPilot has for other programs, through its own src/terppilot.py: a request to
127.0.0.1 with the key in data/agents.key. That way has no yes in it. What TerpPilot asks stands on its bar, so it
is read there (bar.ps1), Tide's user is asked in the same words, and the button they chose is pressed. Anything but a
clear yes is a no.

task ends with 75 when the sentence, or an answer, could not be handed over, by which Tide knows that this says nothing
of TerpPilot. When TerpPilot has quit, or is lost in the middle of a task, that is TerpPilot's own failure: 1."""

import datetime as dt
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOT_DELIVERED = 75
ASKS = "waiting for the user's own yes: "  # how TerpPilot tells a program that it stopped for an answer
WAITING = "waiting for the user"
START_S, CARD_S, LOST_S, SAVE_S = 240, 60, 10, 35
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Undelivered(Exception):
    """The sentence, or an answer, did not get there. That says nothing of TerpPilot."""


class Quit(Exception):
    """TerpPilot itself is gone."""


def home():
    return Path(os.environ["TERPPILOT_HOME"])


def data():
    return Path(os.environ.get("TERPPILOT_DATA") or home() / "data")


def logs():
    return Path(os.environ["TERPPILOT_LOGS"])


def door():
    """TerpPilot's own client: it finds the port and the key, and sends them to nobody else's program."""
    if (src := str(home() / "src")) not in sys.path:
        sys.path.insert(0, src)
    import terppilot

    return terppilot


# ---- its settings --------------------------------------------------------------------------------


def prepare(machine):
    """What a person chooses in the settings, before the first start. ``machine`` is what install.sh left."""
    account, model = os.environ["TIDE_ACCOUNT"], os.environ["TIDE_MODEL"]
    brain = {
        "codex": {"use": "chatgpt"},
        "openrouter": {
            "use": "api",
            "maker": "openai",
            "address": "https://openrouter.ai/api/v1",
            "key": "OPENROUTER_API_KEY",  # the variable's name; the key itself is in no file
        },
    }[account] | {"model": model, "sees": True}
    lines = ["[brain]", *(f"{name} = {json.dumps(value)}" for name, value in brain.items())]
    folder = data()
    folder.mkdir(parents=True, exist_ok=True)
    text = "\n".join([*lines, "", "[voice]", 'use = "none"', ""])
    (folder / "setup.toml").write_text(text, "utf-8")
    settings = folder / "settings.json"
    kept = json.loads(settings.read_text("utf-8-sig")) if settings.exists() else {}
    # news: whether it looks for a newer version of itself. agents: the switch, with which the key belongs.
    settings.write_text(json.dumps(kept | {"language": "en", "news": False, "agents": True}), "utf-8")
    (folder / "agents.key").write_text(secrets.token_urlsafe(32), "utf-8")
    made = json.loads(Path(machine).read_text("utf-8"))
    version = (home() / "VERSION").read_text("utf-8").strip()
    about = {
        "product": "terppilot",
        "platform": "windows",
        "version": version,
        "commit": made["commit"] if made["version"] == version else "unknown",
        "account": account,
        "model": model,
        "pictures": brain["sees"],
    }
    logs().mkdir(parents=True, exist_ok=True)
    (logs() / "about.json").write_text(json.dumps(about) + "\n", "utf-8")
    (logs() / "usage-before.json").write_text(json.dumps(spent()), "utf-8")
    return 0


# ---- its questions -------------------------------------------------------------------------------


def bar(what, card=""):
    """bar.ps1: its exit code and what it printed."""
    powershell = Path(os.environ["SystemRoot"], "System32/WindowsPowerShell/v1.0/powershell.exe")
    done = subprocess.run(
        [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", HERE / "bar.ps1", what],
        env=os.environ | {"TERPPILOT_CARD": card},
        capture_output=True,
        creationflags=HIDE,
        check=False,
    )
    return done.returncode, done.stdout.decode("utf-8", "replace").strip()


def tides_user(question, ago):
    """What Tide's user says: True for a yes. A command that fails is no yes: then nobody answers any more."""
    if not (shell := shutil.which("sh")):
        raise Undelivered("there is no sh to ask Tide's user with")
    # In variables, as Git's sh would take quotes and stars in an argument for its own.
    asked = {"ASKED": question, "AGO": f"{ago:.2f}", "MSYS2_ENV_CONV_EXCL": "ASKED;TIDE_INSTRUCTION"}
    done = subprocess.run(
        [shell, "-c", 'exec sh "$TIDE_USER" asks "$ASKED" "$AGO"'],
        env=os.environ | asked,
        stdout=subprocess.PIPE,
        creationflags=HIDE,
        check=False,
    )
    return done.returncode == 0 and done.stdout.strip() == b"yes"


class Answers:
    """Passes the questions of one request on to ``user``, each once, and presses what they say. ``me`` is what TerpPilot
    calls the program that asks for something, which it finds out by itself and puts in front of the question."""

    def __init__(self, user, me=Path(sys.argv[0]).name):
        self.user, self.me = user, me
        self.asked, self.number, self.since = [], 0, 0.0

    def __call__(self, number, wants):
        """Called again and again while TerpPilot waits: ``number`` counts its questions, ``wants`` is this one in short."""
        now = time.monotonic()
        if number != self.number:
            self.number, self.since, self.yes = number, now, None
        elif now - self.since > CARD_S:
            raise Undelivered(f"the answer to its question did not get through: {wants}")
        code, said = bar("card")
        card = json.loads(said) if code == 0 and said else {}
        line = card.get("line", "")
        # One of TerpPilot's own questions can come first. It is not this program's, and nobody answers it here.
        if not line.startswith(f"{self.me}: "):
            return
        if self.yes is None:
            question = "\n".join(filter(None, (line.removeprefix(f"{self.me}: "), card.get("sub"), card.get("item"))))
            self.yes = self.user(question[:4000], time.monotonic() - self.since)
            self.asked.append({"question": question, "answer": "yes" if self.yes else "no"})
            self.since = time.monotonic()
        # A yes that comes sooner than the question can be read is asked for once more; it is the same question.
        bar("yes" if self.yes else "no", said)


# ---- a request -----------------------------------------------------------------------------------


def quit_already():
    client = door()
    try:
        return not client.listens(client.port())
    except OSError:
        return False


def request(verb, answers, until, **more):
    """A request from its beginning to its end: TerpPilot's last answer. ``until``: when to stop it, by time.monotonic()."""
    client, call = door(), secrets.token_hex(6)
    ask = lambda what, **with_: client.ask(what, "Tide", **with_)
    owner = {"client": more["client"]} if more.get("client") else {}
    stop = lambda: ask("stop", call=call, **owner)
    while (r := ask(verb, heard=0, wait=1, call=call, **more))["status"] == "busy":
        if time.monotonic() > until:  # it said each time that it did not take it
            raise Undelivered(r["say"])
        time.sleep(0.5)
    if r["status"] == "off":
        if quit_already():
            raise Quit("TerpPilot has quit")
        stop()  # it may have come through all the same, and nobody would hear what came of it
        raise Undelivered(r["say"])
    heard = number = 0
    job, wants, lost = r.get("job"), "", None
    while True:
        for text in r.pop("news", []):
            heard += 1
            if text.startswith(ASKS):
                number, wants = number + 1, text.removeprefix(ASKS)
        if r["status"] == "off":  # in the middle of it
            lost = lost or time.monotonic()
            if quit_already() or time.monotonic() - lost > LOST_S:
                raise Quit(f"TerpPilot was lost in the middle of the task: {r['say']}")
            time.sleep(0.5)
        elif r["status"] not in client.GOING:
            return r
        else:
            lost = None
            if time.monotonic() > until:
                stop()
                return {"status": "stopped", "say": "Its time was up."}
            if r["status"] == WAITING:
                try:
                    answers(number, wants)
                except BaseException:
                    stop()  # which TerpPilot takes for a no
                    raise
        r = ask("check", job=job, heard=heard, wait=1, **owner)


def ready():
    """The first request of a program waits until the user lets it in. That is asked here, before the clock runs."""
    end, r = time.monotonic() + START_S, {"say": ""}
    answers = Answers(tides_user)
    while time.monotonic() < end:
        try:
            r = request("look", answers, end)
        except (Quit, Undelivered) as error:  # it is only starting
            r = {"status": "off", "say": str(error)}
        # fail: it is let in, and there is no window to look at yet. A locked PC lets nobody in.
        if r["status"] == "done" or r["status"] == "fail" and "locked" not in r["say"]:
            print("ready")
            return 0
        if r["status"] == "declined":
            break
        time.sleep(0.5)
    print("TerpPilot takes no tasks:", r["say"])
    return 1


def task():
    sentence = os.environ["TIDE_INSTRUCTION"]
    left_s = float(os.environ.get("TIDE_DURATION_S") or 600)
    began, answers = time.monotonic(), Answers(tides_user)
    note = {"at": dt.datetime.now(dt.UTC).isoformat(timespec="milliseconds"), "goal": sentence}
    try:
        r = request("task", answers, began + left_s, goal=sentence)
        code = 0
    except Undelivered as error:
        r, code = {"status": "not delivered", "say": str(error)}, NOT_DELIVERED
    except Quit as error:
        r, code = {"status": "quit", "say": str(error)}, 1
    note |= {"status": r["status"], "say": r.get("say", ""), "steps": r.get("ran")}
    note |= {"seconds": round(time.monotonic() - began, 3), "asked": answers.asked}
    with open(logs() / "tasks.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(note, ensure_ascii=False) + "\n")
    print(json.dumps(note, ensure_ascii=False) if code == 0 else note["say"])
    return code


# ---- its model's calls ---------------------------------------------------------------------------


def spent():
    """What TerpPilot counted (src/meter.py): {day: {service: [questions, read, of those from a cache, written]}}."""
    try:
        days = json.loads((data() / "usage.json").read_text("utf-8"))
        return {day: count["by"] for day, count in days.items()}
    except FileNotFoundError:
        return {}


def since(before, now):
    """{service: counts} of what came on top of ``before``."""
    used = {}
    for day, by in now.items():
        for service, counts in by.items():
            old = before.get(day, {}).get(service, [0] * 4)
            more = [n - o for n, o in zip(counts, old, strict=True)]
            used[service] = [a + b for a, b in zip(used.get(service, [0] * 4), more, strict=True)]
    return {service: counts for service, counts in used.items() if any(counts)}


def usage():
    """A line of JSON for each service. It counts all the questions to one together, so a line stands for all of them;
    ``questions`` says how many. What the service did not say is left out: it is not 0."""
    kept, tasks = data() / "usage.json", logs() / "tasks.jsonl"
    end = time.monotonic() + SAVE_S  # TerpPilot writes it down every half minute
    while tasks.exists() and time.monotonic() < end:
        if kept.exists() and kept.stat().st_mtime >= tasks.stat().st_mtime:
            break
        time.sleep(0.5)
    before = json.loads((logs() / "usage-before.json").read_text("utf-8"))
    for service, (questions, read, cached, written) in since(before, spent()).items():
        row = {"model": os.environ["TIDE_MODEL"], "service": service, "questions": questions}
        row |= {"input_tokens": read} if read else {}
        row |= {"output_tokens": written} if written else {}
        row |= {"cached_input_tokens": cached} if cached or service in ("Claude", "ChatGPT") else {}
        print(json.dumps(row))
    for name in ("usage.json", "agents.jsonl"):
        if (data() / name).exists():
            shutil.copy(data() / name, logs() / name)
    return 0


if __name__ == "__main__":
    sys.exit({"prepare": prepare, "ready": ready, "task": task, "usage": usage}[sys.argv[1]](*sys.argv[2:]))
