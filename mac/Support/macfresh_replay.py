"""Disposable hosted-runner transport. No credentials and no upstream on CI."""
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import os
import subprocess
import sys
import threading

out = Path(os.environ['RUNNER_TEMP']) / 'score'
out.mkdir(exist_ok=True)
(out / 'calls.jsonl').touch()
answers = Path(__file__).with_name('macfresh_answers.json')
known = json.loads(answers.read_text()) if answers.exists() else {}


class Replay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers['content-length']))
        msg = json.loads(body)
        assert msg['model'] == 'test-brain' and msg['stream']
        case = self.path.split('/')[1]
        key = hashlib.sha256(body).hexdigest()
        with (out / 'calls.jsonl').open('a') as calls:
            calls.write(json.dumps([case, key, key in known]) + '\n')
        if key not in known:
            (out / (key + '.json')).write_bytes(body)
            self.send_error(451)
            return
        data = known[key].encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


with HTTPServer(('127.0.0.1', 0), Replay) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = dict(os.environ, SCORE_URL=f'http://127.0.0.1:{server.server_port}', SCORE_BUILD=sys.argv[1])
    built = list(Path('.build').glob('*/debug/*PackageTests.xctest'))
    command = ['swift', 'test'] + (['--skip-build'] if built else []) + ['--no-parallel', '--filter', sys.argv[2]]
    result = subprocess.run(command, env=env, timeout=950)
    if result.returncode:
        sys.exit(result.returncode)
    rows = json.loads((out / (sys.argv[1] + '-reports.json')).read_bytes())
    cases = json.loads(Path(env['SCORE_CASES']).read_bytes())
    assert [r[0] for r in rows] == [sys.argv[1] + '-' + str(i) for i in range(len(cases))]
    calls = [json.loads(line) for line in (out / 'calls.jsonl').read_text().splitlines()]
    missing = sum(not hit for _, _, hit in calls)
    if missing:
        print('Recording in progress, no score yet:', missing, 'missing of',len(calls))
    else:
        print('Complete replay:', sys.argv[1], {k: sum(r[2] == k for r in rows) for k in ['right','miss','ask','wrong']}, 'false done:',sum(r[4]=='true' for r in rows), 'calls:',len(calls))
