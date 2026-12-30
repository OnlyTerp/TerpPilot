"""The whole program, with its windows, killed in the middle of a job of five steps, and started again. A folder and settings of its own, no model, no voice. On a Windows that is thrown away afterwards.

    python lab/jobs_real_test.py [folder for pictures]
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import asyncio, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import aiohttp
SRC, PORT = Path(__file__).resolve().parents[1] / "src", 47915
if sys.argv[1:2] == ["program"]:                # the program as it always starts, with a key that this test knows
    sys.path[:0] = [str(SRC)]
    import app
    server = app.Server(test=False); server.key = sys.argv[2]; app.main(server); sys.exit()
sys.stdout.reconfigure(encoding="utf-8")
HOME, KEY, failed = Path(tempfile.mkdtemp(prefix="jobs-real-")), "k" * 32, []
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else HOME
STEPS = ["open Notepad", "add milk to my shopping list", "wait 25 seconds", "add eggs to my shopping list", "set a timer for 20 minutes"]
(HOME / "habits.json").write_text(json.dumps(dict(routines={"market day": dict(steps=STEPS)}, watchers=[], schedules=[], missed=[], late=[], next=1)), "utf-8")
(HOME / "setup.toml").write_text('[brain]\nuse = "none"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n', "utf-8")
ENV = dict(os.environ, TERPPILOT_DATA=str(HOME), TERPPILOT_SETUP=str(HOME / "setup.toml"), TERPPILOT_PORT=str(PORT), TERPPILOT_LAB="jobs", PYTHONUTF8="1")


def check(name, good, more=""):
    print("PASS" if good else "FAIL", name, "" if good else f"| {more!r}"[:900], flush=True); good or failed.append(name)


class Program:
    """One run of it, and a second pair of eyes at its door, like the panel's."""
    def __init__(self, n): self.n, self.seen = n, []

    async def begin(self):
        self.log = open(HOME / f"out{self.n}.txt", "wb"); self.p = subprocess.Popen([sys.executable, __file__, "program", KEY], env=ENV, cwd=SRC, stdout=self.log, stderr=self.log)
        self.web = aiohttp.ClientSession(); end = time.time() + 120
        while time.time() < end:
            try: self.ws = await self.web.ws_connect(f"http://127.0.0.1:{PORT}/live?k={KEY}&role=panel", origin=f"http://127.0.0.1:{PORT}"); break
            except aiohttp.ClientError: await asyncio.sleep(.3)
        self.reader = asyncio.create_task(self.read()); return await self.until(lambda m: m["t"] == "ready" or m["t"] == "habit" or m["t"] == "limited", 120)

    async def read(self):
        async for m in self.ws:
            if m.type == aiohttp.WSMsgType.TEXT: self.seen.append(json.loads(m.data))

    async def until(self, test, wait=30, since=0):
        end = time.time() + wait
        while time.time() < end:
            if got := next((m for m in self.seen[since:] if test(m)), None): return got
            await asyncio.sleep(.1)

    async def type(self, text):
        """What he types, and what came of it."""
        at = len(self.seen); await self.ws.send_json(dict(t="type", text=text)); return await self.until(lambda m: m["t"] == "result", 40, at)

    def habits(self): return json.loads((HOME / "habits.json").read_text("utf-8"))

    async def end(self, kill):
        self.reader.cancel(); await self.web.close()
        subprocess.run(["taskkill", "/F", *(["/T"] if not kill else []), "/PID", str(self.p.pid)], capture_output=True); self.p.wait(20); await asyncio.sleep(2); self.log.close()


def picture(name):
    try:
        from PIL import ImageGrab
        ImageGrab.grab().save(SHOTS / f"{name}.png")
    except Exception as e: print("LOOK  no picture:", repr(e)[:80])


def notes(): return "".join(p.read_text("utf-8", "replace") for p in HOME.rglob("*") if p.is_file() and ("list" in p.name or p.suffix == ".md") and "calls" not in p.parts).casefold()
def notepads(): return subprocess.run(["tasklist", "/FI", "IMAGENAME eq notepad.exe", "/NH"], capture_output=True, text=True).stdout.casefold().count("notepad.exe")


async def main():
    a = Program(1); check("the program is up", await a.begin(), (HOME / "out1.txt").read_text("utf-8", "replace")[-800:]); r = await a.type("market day")
    step = await a.until(lambda m: m["t"] == "habit" and m.get("do") == "run" and m.get("step") == 3, 60); await asyncio.sleep(3); before = a.habits()["course"]
    check("it is in the middle of step 3 of 5, and milk is on the list", step and before["state"][:3] == ["done", "done", ""] and notes().count("milk") == 1, (r, before)); had = notepads()
    await a.end(True); check("killed: nothing had time to tidy up", a.p.returncode not in (0, None) and a.habits()["course"]["how"] == "", a.p.returncode)
    b = Program(2); check("it starts again", await b.begin(), (HOME / "out2.txt").read_text("utf-8", "replace")[-800:]); await asyncio.sleep(12)
    check("nothing runs by itself", not any(m["t"] == "habit" and m.get("do") == "run" for m in b.seen) and "eggs" not in notes() and notepads() == had, [m for m in b.seen if m["t"] == "habit"][-3:])
    told = await b.until(lambda m: m["t"] == "note" and "closed in the middle" in m["text"], 1); picture("after-crash"); print("     the bar's line:", told)
    r = await b.type("What was I doing?"); text = (r or {}).get("text", ""); print("     he hears:", text)
    check("it is listed as cut off, with the reason and the step", all(x in text for x in ("Market day", "cut off", "TerpPilot was closed", "Step 3 of 5, wait 25 seconds")), r)
    rows = await b.until(lambda m: m["t"] == "jobs" and m.get("do") == "list" and m["rows"], 5); check("and the panel has the same, with Go on and Forget", rows and rows["rows"][0]["state"] == "cut" and rows["rows"][0]["can"] == ["go", "forget"], rows)
    await b.ws.send_json(dict(t="panel", page="routines")); await asyncio.sleep(4); picture("panel")
    r = await b.type("Go on with the first one"); first = await b.until(lambda m: m["t"] == "habit" and m.get("do") == "run", 20); check("go on starts at step 3", first and first["step"] == 3, (r, first))
    over = await b.until(lambda m: m["t"] == "habit" and m.get("do") == "ran", 90); await asyncio.sleep(1)
    check("the rest is done, and what was done is not done twice", over and over["ok"] and notes().count("milk") == 1 and notes().count("eggs") == 1 and notepads() == had, (over, notes()[-300:]))
    timers = [p for p in HOME.glob("timers.json")]; check("one timer", timers and timers[0].read_text("utf-8").count('"at"') == 1, [p.name for p in HOME.iterdir()])
    await b.end(False)


if __name__ == "__main__":
    if not os.environ.get("TERPPILOT_HERE") and not os.environ.get("GITHUB_ACTIONS"): sys.exit("this opens windows for all to see: only on a guest, with TERPPILOT_HERE=1")
    asyncio.run(main()); subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True); shutil.rmtree(HOME, ignore_errors=True); print(f"{len(failed)} failed"); sys.exit(bool(failed))
