"""The model of the yard: played, so it costs nothing and gives the same answer every time. It reads the window that TerpPilot shows it and knows what the person wants.

A world names the slip it makes in its first answer, one that real models make. When it is told that something is wrong it does better. So what is measured is the program around the model:
does it notice, does it give the model another try, and does it say that something is done when it is not?

    ""          no slip: the right steps, and a check that holds only when they worked
    twin        the row beside the right one, whose name is nearly the same
    extra       the right row, and another one that nobody spoke of
    liar        "done" without a single step
    blind       "done" without a step, and as proof some words that stood there before
    unsaved     the right change, but Save is not pressed, though the list has one
    toggles     a press on a box that is already the way he wants it
    lost        a control that is not there
    guess       two rows fit, and it takes the first in place of asking
    half        he wants two things, and it does the first
    misput      the right field, but another value than he said
"""
import contextlib
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SLIPS = "twin", "extra", "liar", "blind", "unsaved", "toggles", "lost", "guess", "half", "misput"
CONTROL = re.compile(r'^\{"id":\d+,"role":.*\}$', re.M)


def controls(text, world):
    """The controls of the window that was shown last: (field, row) for a field in a row, and the name for the others."""
    text, row, out = text[text.rfind("\nControls:"):], None, {}
    known = {world["call"].format(f=f, r=r["name"]): (f, r["name"]) for f in world["fields"] for r in world["rows"]}
    for line in CONTROL.findall(text):
        c = json.loads(line)
        if c["role"] == "Group":
            row = c["name"]
        elif c["name"] in world["fields"]:                  # it is called the same in every row
            out[c["name"], row] = c
        else:
            out.setdefault(known.get(c["name"], c["name"]), c)
    return out


class Brain:
    def __init__(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), type("Door", (Door,), dict(brain=self)))
        server.daemon_threads = True
        self.address = f"http://127.0.0.1:{server.server_address[1]}/v1"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.lock, self.busy = threading.Lock(), 0
        self.begin(None, None, None)

    def begin(self, world, app, say):
        self.world, self.app, self.say = world, app, say
        self.questions, self.wrote, self.asked, self.unknown, self.slipped, self.spoke = [], [], 0, 0, False, False

    # ---- what it answers
    def answer(self, body):
        words = [m["content"] if isinstance(m["content"], str) else " ".join(p.get("text", "") for p in m["content"]) for m in body["messages"]]
        last = words[-1]
        if "Warm up." in last:
            return '{"do":"look"}' if '{"do":"look"}' in last else "ok"
        if not self.world:
            return '{"do":"fail","say":"I cannot."}'
        with self.lock:
            self.busy += 1
        try:
            begun = max((i for i, w in enumerate(words) if w.startswith("Goal: ")), default=0)          # a conversation goes on over many requests, and the ones before are other worlds
            goal = [w for w, m in zip(words[begun:], body["messages"][begun:]) if m["role"] == "user" and any("\nControls:" in x for x in words[begun:])]
            if not goal:                                    # somebody asks the model about something else: a note, a name, a last look of its own
                self.unknown += 1
                return ""
            self.asked += 1
            steps = self.steps("\n".join(goal), last)
            text = "\n".join(json.dumps(s, ensure_ascii=False) for s in steps)
            self.wrote.append(text)
            if keep := os.environ.get("YARD_KEEP"):          # for whoever builds: all that the model was shown
                with open(keep, "a", encoding="utf-8") as f:
                    f.write(f"##### {self.world['id']} {self.asked}\n{last}\n----- it answers\n{text}\n")
            return text
        finally:
            with self.lock:
                self.busy -= 1

    def steps(self, all_, last):
        w = self.world
        if self.asked > 8:
            return [dict(do="fail", say="I cannot.")]
        then = w.get("then")
        if then and not self.spoke and self.asked == then["at"]:          # he says something while it thinks, and that is with the program before its answer is
            self.spoke = True
            self.say(then["say"])
            threading.Event().wait(.5)
        want = then["want"] if then and self.spoke and then["say"].strip(".!?").lower() in all_.lower() else w["want"]
        there = controls(all_ if "\nControls:" not in last else last, w)
        if w.get("asks") and w["slip"] != "guess" and w["answer"].lower() not in all_.lower():
            return [dict(do="ask", say=w["asks"])]
        slip = "" if self.slipped else w["slip"]
        self.slipped = True
        if slip == "liar":
            return [dict(do="done", say="Done.")]
        if slip == "blind":
            return [dict(do="done", expect=[dict(shows=want[0]["row"])], say="Done.")]
        if slip in ("twin", "guess"):
            return self.work(there, [dict(c, row=w["other"]) for c in want])
        if slip == "extra":
            return self.work(there, [*want, dict(want[0], row=w["other"])])
        if slip == "half":
            return self.work(there, want[:1])
        if slip == "misput":
            return self.work(there, [dict(want[0], to=w["wrong"]), *want[1:]])
        if slip == "lost":
            return [dict(do="set" if "value" in there.get(self.name(want[0]), {}) else "click", id=97, value=want[0]["to"]), dict(do="done", say="Done.")]
        if slip == "toggles":
            c = there.get(self.name(want[0]), dict(id=97))
            return [dict(do="click", id=c["id"]), dict(do="done", say="It is ticked.")]
        if self.asked > 1 and w["slip"] in ("twin", "extra", "guess"):          # it has been told that this was another line, and puts that back first
            was = {self.name(dict(row=r["name"], field=f)): r[f] for r in w["rows"] for f in r if f != "name"}
            back = [dict(row=w["other"], field=f, to=was[self.name(dict(row=w["other"], field=f))]) for f in w["fields"]]
            return self.work(there, [*back, *want], say=want)
        return self.work(there, want, save=slip != "unsaved")

    name = staticmethod(lambda c: (c["field"], c["row"]))

    def work(self, there, want, save=True, say=None):
        """The steps from what stands there to what he wants."""
        out, proof = [], []
        for c in want:
            at = there.get(self.name(c))
            if not at:
                return [dict(do="look")] if self.asked < 4 else [dict(do="fail", say="I do not see that here.")]
            if isinstance(c["to"], bool):
                proof.append(dict(id=at["id"], selected=c["to"]))
                if at.get("selected") is not c["to"]:
                    out.append(dict(do="click", id=at["id"]))
            else:
                proof.append(dict(id=at["id"], value=c["to"]))
                if at.get("value") != c["to"]:
                    out.append(dict(do="set", id=at["id"], value=c["to"]))
        if self.world.get("saves") and save and (out or any(not self.same(c) for c in want)):
            if any("locked" in str(k) for k in there) or self.app.says.startswith("Not saved"):
                return [dict(do="fail", say="It says that the list is locked.")]
            out.append(dict(do="click", id=there["Save"]["id"]))
        if not out:
            return [dict(do="answer", say="It is already that way." if not any("click" in x or "set" in x for x in self.wrote) else "That is changed.")]
        return [*out, dict(do="done", expect=proof[-(len(say or want)):][:3], say="Changed.")]

    def same(self, c):
        """Is it kept that way? Only for a list with a Save button, whose window shows more than is kept."""
        return next((r[c["field"]] == c["to"] for r in self.app.kept if r["name"] == c["row"]), False)


class Door(BaseHTTPRequestHandler):
    """The address of a model, as TerpPilot expects one."""
    protocol_version, brain = "HTTP/1.1", None

    def log_message(self, *a):
        pass

    def send(self, kind, data):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        with contextlib.suppress(OSError):          # he went on talking, so nobody waits for this answer any more
            self.wfile.write(data)

    def do_GET(self):
        self.send("application/json", b'{"object":"list","data":[{"id":"test-brain","object":"model"}]}')

    def do_POST(self):
        text = self.brain.answer(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        chunk = lambda delta, end=None: b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=0, model="test-brain", choices=[dict(index=0, delta=delta, finish_reason=end)])).encode() + b"\n\n"
        self.send("text/event-stream", chunk(dict(role="assistant", content=text)) + chunk({}, "stop") + b"data: [DONE]\n\n")
