"""Claude Code, Codex, OMP and Hermes, as TerpPilot's own adapters give them: the chats, what is in them, a message that arrives, an agent that works for a moment and answers.
What lies behind an adapter, each app's own pipes and files, is not here: lab/agents_test.py and the live tests are for that. The class it derives from is the version's own."""
import time

WORKS = 6          # seconds until an agent has answered


def hub(w):
    from agent_connect import core
    from agent_connect.hub import Hub

    class Crew(core.Adapter):
        client_receipts = False
        verbs = ("ls", "read", "status", "send", "ask", "watch", "new")
        checks_dispatch = checks_profile = checks_project = True
        def __init__(s, name): s.name = name
        rows = property(lambda s: w.state["agents"].setdefault(s.name, []))
        def available(s): return True
        def connected(s): return True
        def doctor(s): return dict(ok=True)
        def warm(s): pass
        def bind(s, root): s.root = root
        def runtime_key(s): return "one"
        profile_key = connection = runtime_key
        def launch_key(s, project, model): return "codex", "one"
        def ensure_outbound(s, cancelled): pass
        def implicit_target(s, *a, **k): return True
        def projects(s, *, fresh=False): return [dict(id=x["folder"], title=x["title"], folder=str(w.home / "projects" / x["folder"])) for x in w.person["projects"]]

        def settle(s, r):
            """An agent that has worked long enough has answered."""
            if r["state"] == "working" and r.get("due") and time.time() > r["due"]:
                asked = next(m["text"] for m in reversed(r["said"]) if m["role"] == "user"); r["said"].append(dict(role="agent", text=f"Done with that: {asked[:120]}. I changed two files and the tests pass.", at=time.time())); r.update(state="done", at=time.time(), due=None)
            return r
        def conv(s, r):
            s.settle(r); return dict(app=s.name, id=r["id"], title=r["title"], status={"working": "busy"}.get(r["state"], "idle"), state={"working": core.WORKING, "needs_you": core.NEEDS_YOU, "done": core.DONE}.get(r["state"], core.IDLE), updated=r["at"], steps=len(r["said"]), extra=r["folder"], cwd=r["folder"], _live_turn="t" if r["state"] == "working" else "", _connection="one", _binding=[r["id"], None])
        def list(s, limit=20): return core.ThreadList([s.conv(r) for r in sorted(s.rows, key=lambda r: -r["at"])], limit)
        def one(s, conv):
            r = next((r for r in s.rows if r["id"] == conv["id"]), None)
            if not r: raise core.ConnectError(f"{s.name}: that chat is gone")
            return s.settle(r)
        def read(s, conv, last=20, full=False, *a, **k): return [dict(m, role="user" if m["role"] == "user" else "agent") for m in s.one(conv)["said"]][-last:]
        def marker(s, conv): r = s.one(conv); return len(r["said"]), r["state"]
        def busy(s, conv): return s.one(conv)["state"] == "working"
        def send(s, conv, text, sender=None, note="", wait=True, *, cancelled=None, **more):
            if cancelled and cancelled(): raise core.ConnectError("Stopped, so nothing was sent.")
            r = s.one(conv); r["said"].append(dict(role="user", text=text, at=time.time())); r.update(state="working", at=time.time(), due=time.time() + WORKS); return core.receipt_for(text)
        def new(s, text, title=None, model=None, sender=None, note="", cwd=None, wait=True, *, cancelled=None, **more):
            if cancelled and cancelled(): raise core.ConnectError("Stopped, so nothing was sent.")
            folder = next((str(w.home / "projects" / x["folder"]) for x in w.person["projects"] if str(cwd or "").rstrip("/").endswith(x["folder"])), str(cwd or w.folder()))
            r = dict(id=f"{s.name}-n{len(s.rows) + 1}", title=title or text[:40], state="working", at=time.time(), due=time.time() + WORKS, folder=folder, said=[dict(role="user", text=text, at=time.time())]); s.rows.insert(0, r); return dict(s.conv(r), receipt=core.receipt_for(text))
        def restore(s, conv, **k): return conv
        def cancel(s, conv): s.one(conv).update(state="idle", due=None); return True
        abort = lambda s, conv, **k: s.cancel(conv)
        def discard(s, conv): s.rows[:] = [r for r in s.rows if r["id"] != conv["id"]]
        def show(s, conv): pass
        def local_status(s, *a, **k): return []
        def forget(s, since): pass
    return lambda *a, **k: Hub({n: Crew(n) for n in ("claude", "codex", "omp", "hermes")})
