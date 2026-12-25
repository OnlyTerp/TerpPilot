"""When a model's service stumbles: a dropped answer, too many questions, a model that is still loading, a word it does not take. What a second try solves is solved,
and nothing is asked again once a word of the answer has come in, because its first steps may have run.  python lab/retries_test.py"""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import brain
import line
import small

good = []


def check(name, ok, seen=""):
    good.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:1800]}", flush=True)


class Service(BaseHTTPRequestHandler):
    """Answers with what stands in `next`, one after the other, then well. (status, why, headers), a list of words that ends without an end, "cut", "gone", "mute" or "error"."""
    protocol_version = "HTTP/1.1"
    next, got = [], []

    def log_message(self, *_):
        pass

    def chunk(self, data):
        self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n"); self.wfile.flush()

    def put(self, d):
        self.chunk((f"event: {d['type']}\n" if "type" in d else "").encode() + b"data: " + json.dumps(d).encode() + b"\n\n")

    def word(self, w, end=None):
        self.put(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(content=w) if w else {}, finish_reason=end)]) if self.path.endswith("completions")
                 else dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text=w)))

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.got.append(body)
        how = self.next.pop(0) if self.next else ["Hel", "lo."]
        how = how(body) if callable(how) else how
        open_ai = self.path.endswith("completions")
        self.close_connection = True
        if how == "gone":
            return
        if isinstance(how, tuple):
            status, why, *more = how
            out = json.dumps(dict(type="error", error=dict(type="error", message=why))).encode()
            self.send_response(status); [self.send_header(*h) for h in dict(*more).items()]; self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
            return
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
        if how == "mute":
            return time.sleep(3)
        if how == "error":
            return self.put(dict(error=dict(message="Provider returned error", code=502)) if open_ai else dict(type="error", error=dict(type="overloaded_error", message="Overloaded"))), self.chunk(b"")
        words, cut = (how[1:], how[0]) if how and how[0] in ("cut", "ends") else (how, "")       # cut: the line breaks; ends: it ends as if that were all
        if not open_ai:
            self.put(dict(type="message_start", message=dict(id="m", type="message", role="assistant", model="m", content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1))))
            words and self.put(dict(type="content_block_start", index=0, content_block=dict(type="text", text="")))
        for w in words:
            self.word(w)
        if cut == "cut":
            return
        if not cut:
            if open_ai:
                self.word("", "stop"); self.chunk(b"data: [DONE]\n\n")
            else:
                words and self.put(dict(type="content_block_stop", index=0))
                self.put(dict(type="message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=dict(output_tokens=2))); self.put(dict(type="message_stop"))
        self.wfile.write(b"0\r\n\r\n")


import anthropic
import openai
S = Service
server = ThreadingHTTPServer(("127.0.0.1", 0), S); threading.Thread(target=server.serve_forever, daemon=True).start()
at = f"http://127.0.0.1:{server.server_port}"
where = "The service", "127.0.0.1", server.server_port
home = lambda **k: brain.OpenBrain("qwen", "Rules.", at + "/v1", **k)
paid = lambda **k: brain.OpenBrain("llama", "Rules.", at + "/v1", client=openai.OpenAI(base_url=at + "/v1", api_key="x", max_retries=0), key="X", **k)
claude = lambda **k: brain.AnthropicBrain("claude-haiku-4-5", "Rules.", client=anthropic.Anthropic(api_key="x" * 9, base_url=at, max_retries=0), **k)


def tried(make, *plan, question="Hi", picture=None, b=None):
    """What came of one question: the answer or what was raised, what was heard, how often it was asked, how long it took."""
    b = b or make(); S.next[:] = plan; n = len(S.got); heard = []; start = time.time()
    try:
        r = b.ask(question, heard.append, picture)
    except Exception as e:
        r = e
    S.next.clear()
    return r, "".join(heard), len(S.got) - n, time.time() - start, b


ok = lambda x, asked: isinstance(x[0], dict) and x[0]["text"] == x[1] == "Hello." and x[2] == asked
for name, make in (("OpenAI's protocol", paid), ("Claude with a key", claude)):
    for what, first in (("the line broke before the first word", "gone"), ("it broke after the head", ["cut"]), ("the service is overloaded", (529, "Overloaded")), ("an error comes where the answer should", "error")):
        x = tried(make, first); check(f"{name}: {what}, so it is asked again", ok(x, 2), x)
        roles = [m["role"] for m in x[4].talk if m["role"] != "system"]; check("and the question stands in the conversation once", roles == ["user", "assistant"], roles)
    x = tried(make, *[(429, "slow down")] * 3); check(f"{name}: too much at once three times over passes", ok(x, 4), x)
    x = tried(make, (429, "slow down", {"retry-after": "1"})); check("it waits as long as it is told", ok(x, 2) and x[3] >= 1, x)
    x = tried(make, (429, "slow down", {"retry-after": "900"})); check("but not a quarter of an hour", isinstance(x[0], brain.Down) and "too much" in str(x[0]) and x[2] == 1 and x[3] < 2, x)
    x = tried(make, (401, "no")); check("a wrong key is not tried again", isinstance(x[0], brain.Down) and x[2] == 1, x)
    x = tried(make, []); check(f"{name}: an empty answer is asked for once more", ok(x, 2), x)
    x = tried(make, [], []); check("and if that is empty too, it is said, and nothing of it stays", isinstance(x[0], brain.Down) and "gave no answer" in str(x[0]) and x[2] == 2 and not [m for m in x[4].talk if m["role"] != "system"], (x, x[4].talk))
    # From the first word on, a step of it may have run
    for what, half in (("breaks", ["cut", "click 3\n", "set 4 Hel"]), ("just ends", ["ends", "click 3\n", "set 4 Hel"])):
        b = make(); b.ask("First"); b = line.guard(b, where)
        x = tried(None, half, b=b); check(f"{name}: an answer that {what} in the middle is never asked for again here, nor taken for a whole one", isinstance(x[0], line.Away) and x[1] == "click 3\nset 4 Hel" and x[2] == 1 and len([m for m in b.talk if m["role"] != "system"]) == 2 and not b.gone(), x)
    b = make(); S.next[:] = [(429, "slow down", {"retry-after": "30"})]; out = []; start = time.time()
    t = threading.Thread(target=lambda: out.append(tried(None, *S.next, b=b))); t.start(); time.sleep(.6); b.drop(); t.join(3)
    check(f"{name}: an answer nobody wants any more ends the wait", not t.is_alive() and out and out[0][2] == 1 and not b.gone(), out)
    b = make(); out = []; t = threading.Thread(target=lambda: out.append(tried(None, (429, "slow down", {"retry-after": "30"}), b=b))); t.start(); time.sleep(.6); b.kill(); t.join(3)
    check("and so does the end of the conversation", not t.is_alive() and out and isinstance(out[0][0], Exception) and out[0][2] == 1, out)

# "Write it fifty times" is not a model that got stuck
lines, stuck = ["I will not talk in class.\\n"] * 50, '{"do":"set","id":3,"value":"'
for q, sure in (('Goal: "write I will not talk in class fifty times"\nWindow: "Notes"', True), ('Goal: "write what we said"\nWindow: "I will not talk in class"', False)):
    x = tried(home, [stuck, *lines, '"}\n'], question=q); check("he asked for one sentence fifty times: he gets it" if sure else "nobody asked for it: that is still a model that is stuck", (isinstance(x[0], dict) and x[0]["text"].count("I will") == 50) if sure else "repeating itself" in str(x[0]), x)
x = tried(home, [stuck, *lines * 40], question='Goal: "write I will not talk in class fifty times"'); check("and not for ever, asked for or not", "repeating itself" in str(x[0]) and len(x[1]) < 13000, (str(x[0]), len(x[1])))

# He talks on while the question is still on its way: whoever gave it up was told that it stays, and leaves the window out of the next one
for what, how in (("is too busy", (429, "slow down")), ("broke", (500, "broken"))):
    b = home(); out = []; S.next[:] = [lambda body, how=how: (time.sleep(.8), how)[1]]
    t = threading.Thread(target=lambda: out.append(tried(None, *S.next, question="The window", b=b))); t.start(); time.sleep(.4); stays = b.drop(); t.join(4)
    check(f"given up while it is on its way, and then the service {what}: the question is still known, as was said", stays and [m["content"] for m in b.talk[1:2]] == ["The window"] and out[0][2] == 1, (out, b.talk))


class Paused:
    """Claude in the middle of a search on the web: one message is over, and the next one goes on from it."""
    def __init__(self, *plan): self.plan, self.asked, self.messages = list(plan), [], self
    def stream(self, **k):
        self.asked.append(len(k["messages"])); how = self.plan.pop(0)
        if isinstance(how, Exception): raise how
        end, *self.text_stream = how; self.now = type("M", (), dict(stop_reason=end, usage=None, content=[type("B", (), dict(type="text", text="".join(self.text_stream)))()]))(); return self
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def close(self): pass
    def get_final_message(self): return self.now


import httpx
busy = lambda: anthropic.InternalServerError("Overloaded", response=httpx.Response(529, request=httpx.Request("POST", at)), body=None)
c = Paused(("pause_turn", "I look. "), busy(), ("end_turn", "It is 3.")); b = brain.AnthropicBrain("m", "Rules.", client=c); heard = []
try: r = b.ask("Hi", heard.append)["text"]
except Exception as e: r = e
check("a search that goes on in a second message: a hiccup before that one is asked again, and nothing is said twice", r == "I look. It is 3." == "".join(heard) and c.asked == [1, 2, 2] and len(b.talk) == 3, (r, heard, c.asked))

x = tried(paid, (429, "You exceeded your current quota: insufficient_quota")); check("an account without money is not asked again and again, and it is said", "no credit" in str(x[0]) and x[2] == 1, x)
x = tried(paid, (402, "Insufficient credits")); check("nor is one that says so with another number", "no credit" in str(x[0]) and x[2] == 1, x)
x = tried(home, *[(503, "Loading model")] * 7); check("a model that is still loading is waited for", ok(x, 8), x)
x = tried(home, (500, "llama runner process has terminated: error loading model")); check("one that cannot be loaded is only tried once more", x[3] < 3, x)
small.FORM.clear(); b = home(); b.plans, b.form = True, dict(type="json_schema", json_schema=dict(name="steps", schema={}))
x = tried(None, (503, "Loading model"), ['[{"do":"look"}]'], b=b); check("and that is not taken for a word against the form", x[2] == 2 and small.FORM.get((b.where, b.name)) is not False and "response_format" in S.got[-1], (x, small.FORM))
small.FORM.clear(); b = home(); b.form = dict(type="json_schema", json_schema=dict(name="steps", schema={}))
x = tried(None, (400, "the request exceeds the available context size"), b=b); check("too much at once is said as what it is, and the form is not blamed for it", x[2] == 1 and "longer context" in str(x[0]) and b.form, x)
for what, why, picture, off in (("the picture", "image input is not supported - hint: if this is unexpected, you may need to provide the mmproj", "AAAA", lambda b: not b.sees), ("the counting", "stream_options: Extra inputs are not permitted", None, lambda b: not b.counts), ("the thinking", "unknown field reasoning_effort", None, lambda b: "reasoning_effort" not in b.more)):
    small.FORM.clear(); b = home(); b.plans, b.form = True, dict(type="json_schema", json_schema=dict(name="steps", schema={})); b.at_once(); b.rules = small.RULES
    x = tried(None, (500 if picture else 400, why), ['[{"do":"look"}]'], picture=picture, b=b); check(f"a service that names {what} as what it does not take: the form is not blamed for that", x[2] == 2 and off(b) and b.form and small.FORM.get((b.where, b.name)) is not False, (x, small.FORM))
blind = lambda body: (404, "No endpoints found that support image input") if "image_url" in json.dumps(body) else ["Hel", "lo."]
x = tried(paid, blind, blind, picture="AAAA"); check("a model that turns out to have no eyes is asked without the picture, and told so", ok(x, 2) and "cannot see pictures" in S.got[-1]["messages"][-1]["content"], x)
x = tried(None, blind, picture="AAAA", b=x[4]); check("and the next one goes without from the start", ok(x, 1), x)
x = tried(paid, (400, "image exceeds 5 MB maximum"), picture="AAAA"); check("one picture that is too large does not make it blind", x[4].sees, x)
odd = lambda body: (422, "stream_options: Extra inputs are not permitted") if "stream_options" in body else ["Hel", "lo."]
x = tried(lambda: paid(effort="low"), odd, odd); check("a service that does not count along is asked without that, and keeps the rest", ok(x, 2) and S.got[-1].get("reasoning_effort") == "low", (x, S.got[-1]))
plain = lambda body: (400, "This model does not support the effort parameter.") if "output_config" in body else ["Hel", "lo."]
x = tried(claude, plain, plain); check("a Claude that knows no effort is asked without", ok(x, 2), x)
x = tried(None, plain, b=x[4]); check("and only once with it", ok(x, 1), x)

for name, make in (("OpenAI's protocol", lambda: brain.OpenBrain("m", "Rules.", at + "/v1", client=openai.OpenAI(base_url=at + "/v1", api_key="x", max_retries=0, timeout=.5))),
                   ("Claude with a key", lambda: brain.AnthropicBrain("m", "Rules.", client=anthropic.Anthropic(api_key="x" * 9, base_url=at, max_retries=0, timeout=.5)))):
    x = tried(make, "mute"); check(f"{name}: one that goes silent is asked once more", ok(x, 2), x)

# How large a model is cannot be known while llama.cpp loads it, and that is no answer for the rest of the day
import io
import urllib.error
state = dict(up=False)


def get(url, send=None):
    if send:
        raise urllib.error.HTTPError(url, 404 if state["up"] else 503, "Loading model", {}, io.BytesIO())
    return dict(data=[dict(id="default", meta=dict(n_params=8e9) if state["up"] else None)])


real, small.get = small.get, get; first = small.size("http://127.0.0.1:1/v1", "default"); state["up"] = True
check("a small model that was still loading is known as small afterwards", first is None and small.size("http://127.0.0.1:1/v1", "default") == 8, small.KNOWN); small.get = real


class Ended:
    """Claude Code in the moment after it was ended: its pipe is closed, and Windows does not say yet that it is over."""
    stdin = property(lambda self: self)
    def write(self, data): raise OSError(22, "Invalid argument")
    def poll(self): return None


b = object.__new__(brain.ClaudeBrain); b.p, b.asked, b.door, b.err, b.stops, b.stopped = Ended(), True, threading.Lock(), [], 0, 0
try:
    b.ask("Hi"); why = None
except Exception as e:
    why = e
check("a Claude Code that has just ended gets a new one in its place", why and brain.lost(b, why), why)



class Program:
    """Claude Code or Codex, as far as one answer needs them: what they say stands in `says`, and is said once something was asked."""
    def __init__(self, *says):
        self.says, self.asked, self.over, self.stdin, self.stdout, self.stderr = list(says), threading.Event(), False, self, self, []
    def write(self, data): self.asked.set()
    def flush(self): pass
    def close(self): pass
    def readline(self):
        self.asked.wait(5)
        return json.dumps(self.says.pop(0)).encode() + b"\n" if self.says else b""
    def kill(self): self.over = True
    def poll(self): return 1 if self.over else None


def through(b):
    heard = []
    try:
        return b.ask("Hi", heard.append)["text"], "".join(heard)
    except Exception as e:
        return e, "".join(heard)


event = lambda kind, **more: dict(type="stream_event", event=dict(type=kind, **more))
text = lambda x: event("content_block_delta", delta=dict(type="text_delta", text=x))
over = event("message_delta", delta=dict(stop_reason="end_turn")), event("message_stop"), dict(type="result", result="click 3\nclick 4\n")


def claude_code(*says):
    b = object.__new__(brain.ClaudeBrain); b.p, b.asked, b.door, b.err, b.stops, b.stopped = Program(*says), True, threading.Lock(), [], 0, 0
    return line.guard(b, where)


b = claude_code(event("message_start"), text("click 3\n"), event("message_start"), text("click 3\n"), text("click 4\n"), *over); r = through(b)
check("Claude Code asks anew by itself in the middle of an answer: its first step does not come twice, and a new planner goes on", isinstance(r[0], line.Away) and r[1] == "click 3\n" and b.gone(), r)
b = claude_code(event("message_start"), event("message_start"), text("click 3\n"), text("click 4\n"), *over); r = through(b); check("anew before the first word is no harm", r[1] == "click 3\nclick 4\n" and r[0] == r[1] and not b.gone(), r)
b = claude_code(event("message_start"), text("I look. "), event("message_delta", delta=dict(stop_reason="tool_use")), event("message_stop"), event("message_start"), text("It is 3."), *over); r = through(b); check("nor is a second message behind a search", r[1] == "I look. It is 3." and not b.gone(), r)
b = claude_code(event("message_start"), text("click 3\n"), text("set 4 Hel"), dict(type="result", result="click 3\nset 4 Hello\n")); r = through(b)
check("Claude Code asks anew without writing along: half a step is not taken for a whole one", isinstance(r[0], line.Away) and b.gone(), r)
b = claude_code(dict(type="result", result="click 3\n")); r = through(b); check("an answer that comes only as a whole is one", r[0] == "click 3\n" and not b.gone(), r)

said = lambda method, **more: dict(method=method, params=dict(threadId="t", turnId="u", **more))
delta = lambda id, x: said("item/agentMessage/delta", itemId=id, delta=x)
whole = lambda id, x, phase="final_answer": said("item/completed", item=dict(type="agentMessage", id=id, text=x, phase=phase))
again = said("error", willRetry=True, error=dict(message="Reconnecting... 1/5"))


def codex(*says):
    b = object.__new__(brain.CodexBrain); b.p, b.effort = Program(dict(id=1, result=dict(turn=dict(id="u"))), *says), "low"; b.up(); b.sides = [brain.Side("t")]
    return line.guard(b, where)


for what, *says in (("says so", delta("a", "click 3\n"), again), ("says nothing about it", delta("a", "click 3\n"))):
    b = codex(*says, delta("b", "click 3\n"), delta("b", "click 4\n"), whole("b", "click 3\nclick 4\n")); r = through(b)
    check(f"Codex asks anew in the middle of an answer and {what}: the first step does not come twice", isinstance(r[0], line.Away) and r[1] == "click 3\n" and b.gone(), r)
b = codex(again, delta("b", "click 3\n"), whole("b", "click 3\n")); r = through(b); check("anew before the first word is no harm there either", r == ("click 3\n",) * 2, r)
b = codex(delta("a", "One moment. "), whole("a", "One moment. ", "commentary"), delta("b", "click 3\n"), whole("b", "click 3\n")); r = through(b); check("nor is a word ahead of the answer", r[1] == "One moment. click 3\n" and not isinstance(r[0], Exception), r)

# The whole way through the planner: what had run before the line broke runs once, and the request is finished
import types
import pilot
hands = types.SimpleNamespace(call=lambda *a, **k: dict(ok=True, data={}, image=None))
window = types.SimpleNamespace(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="")
b = line.guard(home(), where); ran = []; l = pilot.TerpPilot(hands, b, lambda *a: False)
l.act = lambda step, *a, **k: (ran.append(step["keys"]), l.steps.append(dict(step, ms=0)))
l.mend = lambda e: b if isinstance(e, line.Away) else None
S.next[:] = [["cut", '{"do":"key","keys":"f7"}\n', '{"do":"key","ke'], ['{"do":"done","say":"It is done."}\n']]
r = l.run("do something odd", window)
check("the line breaks behind a step: that step runs once, the model hears that it ran, and the request goes on", ran == ["f7"] and [s["keys"] for s in r["steps"]] == ran and '"f7"' in b.talk[1]["content"] and r["status"] != "error", (ran, r, [m["content"][-300:] for m in b.talk[1:]]))

print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) < len(good))
