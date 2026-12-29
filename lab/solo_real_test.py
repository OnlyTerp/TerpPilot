"""A window that takes only a real keyboard and mouse (lab/arena/apps/solo.ps1): ten notes are written and submitted while he types in his own window and pauses now and then.

    python lab/solo_real_test.py            about three minutes
    python lab/solo_real_test.py times=3    fewer

Only on a guest with a signed-in desktop: windows open, and it takes the front. Needs Cua Driver. What was submitted is told by the program's own log.
"""
import ctypes as c
import json
import os
import random
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w

import front_real_test as real
import leases_real_test as rest
from front_real_test import OUT, u
from leases_real_test import bad, check


def types(seed):
    """Seven keys a second for about six seconds, and then he thinks for three to four, until he is told to stop."""
    import front
    r, sent = random.Random(seed), []
    u.SendInput.argtypes = [w.UINT, c.c_void_p, c.c_int]

    def key(code, up):
        e = front.Input(1, front.Payload(key=front.Key(code, u.MapVirtualKeyW(code, 0), 2 * up, 0, real.TYPIST)))
        u.SendInput(1, c.byref(e), c.sizeof(e))
    while not (OUT / "stop").exists():
        end = time.time() + 6
        while time.time() < end:
            code = r.choice(b"ABCDEFGHIJKLM ")
            sent.append(code)
            key(code, False)
            time.sleep(r.uniform(.03, .06))
            key(code, True)
            time.sleep(r.uniform(.05, .14))
        time.sleep(r.uniform(3, 4))
    (OUT / "typed.json").write_text(json.dumps(sent))


def main(times):
    import front
    import leases
    front.LAB = False
    log = OUT / "solo.jsonl"
    programs, at = rest.windows(["his"])
    run = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", str(real.HERE.parent / "arena" / "apps" / "solo.ps1"), "--log", str(log)], stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True)
    it = json.loads(run.stdout.readline())
    h, x, said, p = rest.pilot()
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    u.SetCursorPos(701, 533)
    time.sleep(1)
    he = subprocess.Popen([sys.executable, __file__, "type", "5"])
    time.sleep(2)
    wants, asked, went, mouse, took = [], [], [], [], []

    def works():
        from page import client
        client()
        with leases.HERE.join("blue"):
            window = p.Window(h, it["pid"], it["hwnd"])
            for n in range(times):
                text, begun = f"key {7000 + n} handed to pavel", time.time()
                wants.append(text)
                said.clear()
                x.told, x.pressed, x.halted, x.steps = [], None, False, []
                row = lambda label: next(i for i, r in window.read().rows.items() if r.get("label") == label and r["role"] in ("Edit", "Button"))
                try:
                    x.act(dict(do="set", id=row("Note"), value=text), window)
                    x.act(dict(do="click", id=row("Submit")), window)
                    went.append("done")
                except Exception as e:
                    went.append(f"{type(e).__name__}: {e}"[:300])
                asked.append([s[1] for s in said if s[0] == "asked"])
                took.append(round(time.time() - begun, 1))
                spot = w.POINT()
                u.GetCursorPos(c.byref(spot))
                mouse.append((spot.x, spot.y))
    mate = threading.Thread(target=works, daemon=True)
    mate.start()
    mate.join(times * 70)
    (OUT / "stop").write_text("")
    he.wait(30)
    time.sleep(.5)
    stuck = [k for k in range(1, 255) if u.GetAsyncKeyState(k) & 0x8000]
    rest.close(programs, at)
    done = [r["value"] for r in map(json.loads, log.read_text("utf-8").splitlines()) if r["kind"] == "effect"]
    sent = json.loads((OUT / "typed.json").read_text())
    rows = json.loads((OUT / "his.json").read_text())
    seen, ups = [a for m, a, _ in rows if m == 0x100], [a for m, a, _ in rows if m == 0x101]
    moments = sorted(round(m[0]) for m in leases.HERE.moments)
    print(f"      steps: {went}\n      took s: {took}\n      moments in front: {len(moments)}, ms {moments}, he broke {sum(bool(m[1]) for m in leases.HERE.moments)}; {len(seen)} of {len(sent)} keys arrived; said {said[-3:]}")
    check(f"{times} notes are submitted, each once and with exactly its text", done == wants, done)
    check("he was asked once for each, and saw the text", all(len(a) == 1 and t in a[0] for a, t in zip(asked, wants)) and len(asked) == times, asked)
    check("every key of his arrived in his window, in order", seen == sent, f"{len(seen)} of {len(sent)}")
    check("each with its up, and none is down at the end", sorted(ups) == sorted(seen) and not stuck, (len(ups), stuck))
    check("his mouse is where he left it, to the pixel", set(mouse) == {(701, 533)}, mouse)
    run.kill()
    h.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["type"]:
        types(int(sys.argv[2]))
        sys.exit()
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.iterdir():
        f.unlink()
    main(int(next((a[6:] for a in sys.argv if a.startswith("times=")), 10)))
    print(f"{len(bad)} failed" if bad else "all good")
    os._exit(bool(bad))
