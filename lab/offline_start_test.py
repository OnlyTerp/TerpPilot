"""Opening the bar and losing the planner later, with a stand-in only. No real model, key, sound or window."""
import errno, socket, ssl, sys, threading, time
from unittest.mock import patch
import offline_test as off
from offline_test import brain, check, offline, soak, until
import line


class Response(Exception):
    def __init__(self, status, message):
        self.status_code = status
        self.body = {'error': {'message': message}}
        super().__init__(message)


class Model(off.Home):
    def kill(self):
        if mode == "stalled":
            gate.set()
        super().kill()

    def ask(self, text, on_text=None, picture=None):
        if 'Warm up' not in text:
            orders.append(text)
        if mode == 'stalled':
            gate.wait(5)
            if on_text:
                on_text('{"do":"timer","seconds":60}\n')
        if mode == 'hang':
            gate.wait(3)
        if mode == 'slow':
            time.sleep(2.2)
        if mode == 'half':
            if on_text:
                on_text('{"do":"remember","note":"not finished')
            raise line.Broke('Claude')
        if mode == 'certificate':
            raise ssl.SSLCertVerificationError('certificate verify failed')
        if mode == 'network':
            raise OSError(errno.ENETUNREACH, 'Network is unreachable')
        if mode == '401':
            raise Response(401, 'authentication_error')
        if mode == '429':
            raise Response(429, 'You have hit your usage limit. It resets 3pm.')
        if mode == '500':
            raise Response(500, 'Internal server error')
        return super().ask(text, on_text, picture)


def measure(case, want):
    global mode
    mode = case
    gate.clear()
    orders.clear()
    sv = off.server()
    s = sv.session
    try:
        start = time.monotonic()
        quick = off.quick(s)
        took = time.monotonic() - start + sv.took
        print(f'{case}: ready {sv.took:.3f}s, through timer {took:.3f}s', flush=True)
        check('timer before any model answer', quick[0] == 'done' and s.timers.list and took < baseline + 1, quick)
        start = time.monotonic()
        r = off.ask(s, 'write a poem about trains')
        elapsed = time.monotonic() - start
        check(f'{case}: {elapsed:.3f}s', r[0] == 'error' and want.lower() in r[1].lower() and elapsed < 2, r)
        mode = 'up'
        gate.set()
        if case == 'refused':
            off.net.on()
        start = time.monotonic()
        line.online()
        offered = until(lambda: not s.limited and any('ask' in c['text'].lower() for c in off.cards() if not c['on']), 3)
        check('network back: offered, not replayed', offered and not orders, off.cards())
        if case in ('refused', 'dns', 'network'):
            delay = time.monotonic() - start
            check(f'network signal woke retry in {delay:.3f}s', delay < 1)
        check('a fresh request works', off.ask(s, 'write a new poem')[1] == 'From the spare.' and len(orders) == 1)
    finally:
        gate.set()
        s.close()


def interrupted():
    global mode
    sv = off.server()
    s = sv.session
    try:
        check("connected before the drop", until(lambda: not s.limited and s.thinker and not s.waking.is_alive()))
        mode = "half"
        orders.clear()
        start = time.monotonic()
        result = off.ask(s, "write a poem about the moon")
        took = time.monotonic() - start
        check(f"lost mid-request: {took:.3f}s", result[0] == "error" and "middle" in result[1] and took < 2, result)
        check("quick order while it is gone", off.quick(s)[0] == "done")
        mode = "up"
        line.online()
        check("no replay of the interrupted request", until(lambda: not s.limited, 3) and len(orders) == 1 and "ask" in off.cards()[-1]["text"].lower())
        check("another request works", off.ask(s, "write a fresh poem")[1] == "From the spare.")
    finally:
        s.close()


def stalled():
    global mode
    s = off.server().session
    try:
        check("working before stall", until(lambda: not s.limited and s.thinker and not s.waking.is_alive()))
        gate.clear()
        mode = "stalled"
        before = len(s.timers.list)
        start = time.monotonic()
        result = off.later(s, "write an ode to summer")
        check("spoken progress on a silent model", until(lambda: any(m["t"] == "step" and "hasn't answered" in m.get("text", "") for m in off.seen), 1.9))
        check("quick order interrupts the stall", off.quick(s)[0] == "done" and time.monotonic() - start < 2)
        check("late step never ran", result(2)[0] == "error" and len(s.timers.list) == before + 1)
        mode = "up"
        line.online()
        check("planner comes back after a stall", until(lambda: not s.limited, 3))
    finally:
        mode = "up"
        gate.set()
        s.close()


def hard_question():
    """A separate account can be out of service while the planner is healthy."""
    blocked = threading.Event()
    def make(model, *args):
        if model is off.parts.NOW["thinker"] and not blocked.is_set():
            raise Response(401, 'authentication_error')
        return Model()
    with patch.object(brain, 'made', make):
        s = off.server().session
        try:
            check("healthy planner despite missing thinker", until(lambda: not s.limited and s.waking))
            start = time.monotonic()
            result = off.ask(s, 'write a poem about a hard one')
            check("thinker gives the actual reason", result[0] == 'error' and 'sign in' in result[1].lower() and time.monotonic() - start < 2, result)
            blocked.set()
            line.online()
            check("thinker returns without another request", until(lambda: s.thinker, 2))
            check("hard question needs a fresh request", 'Thought at home.' in off.ask(s, 'write a poem about a hard one')[1])
        finally:
            s.close()


def wire():
    """Exercise SDK exceptions, not just the stand-in plan's messages."""
    import httpx, openai
    address = "https://api.example.invalid/v1"
    def reply(request):
        if status == 200:
            import json
            data = json.dumps(dict(choices=[dict(index=0, delta=dict(content='{"do":"loo'), finish_reason=None)]))
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=f"data: {data}\n\n", request=request)
        if status == 0:
            raise httpx.ConnectError("certificate verify failed", request=request) from ssl.SSLCertVerificationError("certificate verify failed")
        return httpx.Response(status, json={"error": {"message": message}}, request=request)
    for status, message, want in [(200, "", "middle"), (401, "authentication_error", "key"), (429, "You've reached your usage limit. It resets 3pm.", "3pm"),
                                  (429, "rate limit", "too much"), (500, "internal server error", "problem"), (0, "", "trust")]:
        transport = httpx.MockTransport(reply)
        client = openai.OpenAI(api_key="none", base_url=address, max_retries=0, http_client=httpx.Client(transport=transport))
        model = brain.OpenBrain("test-brain", "test", address, client=client, own=False)
        model.interactive = lambda first, warm: False
        try:
            model.warm("Warm up. Reply only with ok")
        except Exception as error:
            text = offline.problem(error)[0]
            check(f"SDK {status} {want}", want in text.lower(), text)
        else:
            check(f"SDK {status} unexpectedly answered", False)


orders, gate, mode = [], threading.Event(), 'up'
lookup = socket.getaddrinfo

def resolve(host, *args, **kwargs):
    if mode == 'dns' and host == off.CLAUDE[1]:
        raise socket.gaierror(socket.EAI_NONAME, 'Name or service not known')
    return lookup(host, *args, **kwargs)


if __name__ == '__main__':
    try:
        with patch.object(brain, 'made', lambda *a: Model()), patch.object(socket, 'getaddrinfo', resolve), patch.object(offline, 'LOOK', 20):
            sv = off.server()
            s = sv.session
            start = time.monotonic()
            quick = off.quick(s)
            baseline = time.monotonic() - start + sv.took
            print(f'healthy: ready {sv.took:.3f}s, through timer {baseline:.3f}s', flush=True)
            check('healthy', quick[0] == 'done' and until(lambda: not s.limited, 3))
            s.close()
            for case, want in [('hang', 'not answered'), ('slow', 'not answered'), ('refused', 'cannot reach'), ('half', 'middle'), ('certificate', 'trust'), ('401', 'sign in'), ('429', '3pm'), ('500', 'problem'), ('dns', 'address'), ('network', 'network')]:
                if len(sys.argv) > 1 and case not in sys.argv[1:]:
                    continue
                if case == 'refused':
                    off.net.off()
                measure(case, want)
            if len(sys.argv) == 1 or "interrupted" in sys.argv:
                interrupted()
            if len(sys.argv) == 1 or "stalled" in sys.argv:
                stalled()
            if len(sys.argv) == 1 or "thinker" in sys.argv:
                hard_question()
            if len(sys.argv) == 1 or "wire" in sys.argv:
                wire()
            check('background threads', not soak.died, soak.died)
    finally:
        soak.clear_up()
    sys.exit(bool(soak.failed))
