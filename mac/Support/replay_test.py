"""Replay the frozen Mac comparison without sending requests to a model."""
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import threading


# Fetch the original scorer, cases and recorded streams, never an app binary.
ARCHIVE = '897e5c1f3cbb07ea260962f1aa869d6e1eeae0ab'


def archived(name):
    return subprocess.check_output(['git', 'show', ARCHIVE + ':mac/' + name])


def escaped(text):
    return json.dumps(text, ensure_ascii=False)[1:-1].replace('/', '\\/').encode()


def replay():
    subprocess.run(['git', 'fetch', '--no-tags', '--depth=1', 'https://github.com/OnlyTerp/TerpPilot.git', ARCHIVE], check=True, timeout=90)
    cases = archived('Support/macnext_cases.json')
    answers = json.loads(archived('Support/macnext_answers.json'))
    assert hashlib.sha256(cases).hexdigest() == '7ce100b1db133242cbf1d19bb25124ba447c542e57a801b2309955d06cf14ad7'
    assert len(json.loads(cases)) == 105
    # The only planner change is removal of column padding. Restore it in the
    # lookup key only. Every other byte (including later turns) must match.
    source = archived('Sources/TerpCore/Prompts.swift').decode()
    old = textwrap.dedent(source.split('"""')[1]).strip('\n')
    compact = re.sub(r'(?m)^(\{"do".*?\})  +', r'\1 ', old)
    before, now = escaped(old), escaped(compact)
    out = Path(os.environ['RUNNER_TEMP']) / 'score'
    out.mkdir()
    calls = []

    class Replay(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers['content-length']))
            case = self.path.split('/')[1]
            key = hashlib.sha256(body.replace(now, before, 1)).hexdigest()
            calls.append([case, key, key in answers])
            if key not in answers:
                self.send_error(451)
                return
            stream = answers[key].encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Content-Length', str(len(stream)))
            self.end_headers()
            self.wfile.write(stream)

    with tempfile.TemporaryDirectory() as tmp, HTTPServer(('127.0.0.1', 0), Replay) as server:
        fixture = Path(tmp) / 'cases.json'
        fixture.write_bytes(cases)
        env = dict(os.environ, SCORE_CASES=str(fixture), SCORE_URL=f'http://127.0.0.1:{server.server_port}', SCORE_BUILD='next')
        threading.Thread(target=server.serve_forever, daemon=True).start()
        # Reuse the ordinary build. Only add the archived test code for this
        # invocation, then remove it before running the unfiltered suite.
        folder = Path('Tests/TerpCoreTests')
        added = []
        try:
            for name in ('MacNextScore.swift', 'MacNextScoreProjects.swift'):
                path = folder / name
                with path.open('xb') as f:
                    added.append(path)
                    f.write(archived(str(path)))
            subprocess.run(['swift', 'test', '--no-parallel', '--filter', 'MacNextScore'], env=env, check=True, timeout=900)
        finally:
            server.shutdown()
            for path in added:
                path.unlink()
            (out / 'calls.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in calls))
    rows = json.loads((out / 'next-reports.json').read_bytes())
    assert [row[0] for row in rows] == [f'next-{i}' for i in range(105)]
    assert calls and all(known for _, _, known in calls), 'Unrecorded model request'
    scores = {'right': 0, 'miss': 0, 'ask': 0, 'wrong': 0}
    for case, _, effect, status, *_ in rows[45:]:
        # A correct action followed by a failure to confirm it is not a win.
        score = 'miss' if effect == 'right' and status in ('fail', 'unproven') else effect
        scores[score] += 1
        if score != 'right':
            print(case, score, status)
    print('New requests:', scores, 'recorded calls (both sets):', len(calls))
    assert scores['right'] >= 46 and scores['wrong'] == 0


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise SystemExit('Use only on a fresh GitHub-hosted Mac')
    replay()
