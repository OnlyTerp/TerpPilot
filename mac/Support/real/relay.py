"""The model's address on a hosted Mac. Questions go out through one branch and answers come back through another, so no key is ever on this machine."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib, json, os, subprocess, threading, time
from pathlib import Path

ASK, ANSWER = 'omp/next-macreal-ask', 'omp/next-macreal-answer'
run = os.environ['GITHUB_RUN_ID'] + '-' + os.environ.get('GITHUB_RUN_ATTEMPT', '1') + '-' + os.environ.get('REAL_PART', '0')
out = Path(os.environ['RUNNER_TEMP']) / 'real'
wire = Path(os.environ['RUNNER_TEMP']) / 'wire'
lock = threading.Lock()
calls, answers = [], {}
case = 'none'


def git(*a, check=True):
    return subprocess.run(['git', '-C', wire, *a], check=check, capture_output=True, text=True, timeout=60).stdout


def ready():
    wire.mkdir()
    git('init', '-q')
    git('config', 'user.name', 'real Mac'); git('config', 'user.email', 'real-mac@users.noreply.github.com')
    git('remote', 'add', 'origin', f"https://x-access-token:{os.environ['WIRE_TOKEN']}@github.com/{os.environ['GITHUB_REPOSITORY']}.git")
    git('checkout', '-q', '--orphan', 'ask')


def ask(name, body):
    """Each run has a branch of its own: nobody pushes over anybody."""
    with lock:
        (wire / name).write_bytes(body)
        git('add', name); git('commit', '-qm', name)
        for _ in range(4):
            try: return git('push', '-q', 'origin', f'HEAD:refs/heads/{ASK}-{run}')
            except subprocess.CalledProcessError as e: time.sleep(1.5); last = e
        raise last


def answer(name, most=170):
    end = time.time() + most
    while time.time() < end:
        with lock:
            git('fetch', '-q', 'origin', f'+refs/heads/{ANSWER}-{run}:refs/remotes/origin/answer', check=False)
            r = subprocess.run(['git', '-C', wire, 'show', f'refs/remotes/origin/answer:{name}'], capture_output=True, timeout=60)
        if r.returncode == 0: return r.stdout
        time.sleep(1)


class Door(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def give(self, data, kind='application/json', code=200):
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self): self.give(json.dumps({'object': 'list', 'data': [{'id': 'test-brain', 'object': 'model'}]}).encode())

    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        msg = json.loads(body)
        if not msg.get('stream'):          # only wakes the model up. Nobody reads it
            return self.give(json.dumps({'choices': [{'message': {'role': 'assistant', 'content': 'ready'}, 'finish_reason': 'stop'}]}).encode())
        name = f'{len(calls):03d}-{hashlib.sha256(body).hexdigest()[:16]}.json'
        t = time.time(); entry = dict(case=case, name=name, ask=msg); calls.append(entry)
        try:
            ask(name, body); got = answer(name)
        except Exception as e:
            print('RELAY', type(e).__name__, flush=True); got = None
        entry['seconds'] = round(time.time() - t, 1); entry['answer'] = (got or b'').decode()
        (out / 'calls.json').write_text(json.dumps(calls, ensure_ascii=False, indent=1))
        try:
            if got: self.give(got, 'text/event-stream')
            else: self.give(b'{"error":{"message":"no answer"}}', code=503)
        except (BrokenPipeError, ConnectionResetError): pass


def serve():
    ready()
    s = ThreadingHTTPServer(('127.0.0.1', 8123), Door)
    threading.Thread(target=s.serve_forever, daemon=True).start()
