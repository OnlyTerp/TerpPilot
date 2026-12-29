"""Synthetic requests only. Capture model prompts, then replay the exact answers.

python lab/crewmind_bench.py --fold audit --model capture > prompts.jsonl
python lab/crewmind_bench.py --fold audit --model replay --replay answers.jsonl
python lab/crewmind_bench.py --exam cases.jsonl --model ollama

The answer file is JSONL {prompt,response} keyed by the verbatim prompt, never
by label. --model claude or chatgpt sends the same recorded answers through
the repo's scripted provider transports (lab/elsewhere.py on Linux). No login.
--model local needs a loopback OpenAI-compatible server, model.gguf, port 8080.
"""
import argparse
from collections import Counter
from functools import cache
import io
import json
from pathlib import Path
import sys
import threading
import time
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / 'src'))
import crewmind


def requests(fold):
    counts, unique = Counter(), set()
    chosen = {'both': ('dev', 'test'), 'audit': ('dev', 'blind')}.get(fold, (fold,))
    for line in (LAB / 'crewmind_requests.txt').read_text(encoding='utf-8').splitlines():
        if line.startswith('['):
            group, lang = line[1:-1].split()
        elif line and not line.startswith('#'):
            verdict, text = line.split(' ', 1)
            assert verdict in ('+', '!', '-') and text and text not in unique
            unique.add(text)
            counts[group, lang] += 1
            if group in chosen:
                yield dict(id=f'{group}-{lang}-{counts[group, lang]}', text=text, sub='chain' if verdict == '!' else '',
                           right='split' if verdict == '+' else 'alone')
    assert counts == {(f, lang): 25 for f in ('dev', 'test', 'blind') for lang in 'en es fr de it pt'.split()}


def valid(graph):
    if graph is None:
        return True
    if not 2 <= graph.width <= 6 or graph.join not in ('table', 'count', 'results', 'document'):
        return False
    parts = graph.parts
    if graph.each:
        if (len(parts) != 1 or parts[0].gives != 'index' or not graph.each.fields or graph.each.needs
                or graph.finish and (graph.rest or graph.finish.needs != ['1'])):
            return False
        parts = [*parts, graph.each, *([graph.finish] if graph.finish else graph.rest)]
    ids = set()
    for p in parts:
        if not all((p.id, p.title, p.order, p.where, p.check)) or len(p.title.split()) > 3:
            return False
        if p.id in ids or set(p.needs) - ids or len(set(p.needs)) != len(p.needs):
            return False
        if p.gives not in ('index', 'count', 'row', 'file', 'value', 'table'):
            return False
        ids.add(p.id)
    return any(p.id not in q.needs for p, q in zip(parts, parts[1:]))


def claude(prompt, text):
    # The scripted ClaudeBrain.ask protocol used in lab/diffs_test.py.
    import brain
    b = brain.ClaudeBrain.__new__(brain.ClaudeBrain)
    b.asked, b.err, b.door, b.stops, b.stopped = True, [], threading.Lock(), 0, 0
    events = [dict(type='message_start'), dict(type='content_block_delta', delta=dict(type='text_delta', text=text)),
              dict(type='message_delta', delta=dict(stop_reason='end_turn')), dict(type='message_stop')]
    stream = ''.join(json.dumps(dict(type='stream_event', event=e)) + '\n' for e in events)
    b.p = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(stream.encode()))
    return b.ask(prompt)['text']


@cache
def _fixture():
    # The existing app-server fixture. Isolate unrelated desktop test imports
    # that change sent.veiled or call Windows on module load.
    with patch.dict(sys.modules, {k: ModuleType(k) for k in ('pilot', 'injection_test')}):
        from codex_planner_test import Planner, Wire
        return Planner, Wire


def chatgpt(prompt, text):
    Planner, Wire = _fixture()

    class Recorded(Wire):
        def send(self, **payload):
            if payload.get('method') == 'item/completed':
                payload['params']['item']['text'] = text
            super().send(**payload)

    fixture = Planner()
    try:
        fixture.setUp()
        return fixture.make(Recorded()).ask(prompt)['text']
    finally:
        fixture.doCleanups()


class Reader:
    def __init__(self, model, replay, small=False):
        self.model, self.slow = model, small or model in ('ollama', 'local')
        self.client = None
        self.answers = {}
        if replay:
            for line in replay.read_text(encoding='utf-8').splitlines():
                pair = json.loads(line)
                self.answers[pair['prompt']] = pair['response']

    def ask(self, prompt):
        assert not self.prompt, 'extra preflight turn'
        self.prompt = prompt
        if self.model == 'capture':
            self.response = ''
        elif self.model == 'ollama':
            from urllib.request import Request, urlopen
            payload = dict(model='qwen2.5-coder:7b', messages=[dict(role='user', content=prompt)], stream=False,
                           options=dict(temperature=0, num_predict=1500, num_ctx=4096), format='json')
            with urlopen(Request('http://127.0.0.1:11434/api/chat', data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json'}), timeout=150) as response:
                self.response = json.load(response)['message']['content']
        elif self.model == 'local':
            import brain
            b = brain.OpenBrain('model.gguf', 'Output JSON only.', 'http://127.0.0.1:8080/v1',
                                extra={'temperature': 0, 'max_tokens': 1500}, client=self.client)
            self.client = b.client
            self.response = b.ask(prompt)['text']
        else:
            text = self.answers[prompt]
            transport = {'claude': claude, 'chatgpt': chatgpt}.get(self.model)
            self.response = transport(prompt, text) if transport else text
            assert self.response == text
        return {'text': self.response}


def run(rows, reader):
    counts = Counter()
    worst = 0
    for entry in rows:
        reader.prompt = reader.response = ''
        start = time.perf_counter()
        gate = crewmind.candidate(entry['text'])
        worst = max(worst, time.perf_counter() - start)
        graph = crewmind.plan(entry['text'], [{'title': 'split this and send it to everybody'}], reader,
                             {'slots': 2 if reader.slow else 6})
        elapsed = time.perf_counter() - start
        assert gate or not reader.prompt
        counts['total'] += 1
        counts['calls'] += bool(reader.prompt)
        if reader.model != 'capture':
            assert entry['right'] in ('alone', 'split')
            counts['valid'] += valid(graph)
            counts['right'] += (entry['right'] == 'split') == bool(graph)
            counts['miss'] += entry['right'] == 'split' and not graph
            counts['wrong_split'] += entry['right'] == 'alone' and bool(graph)
            counts['chain_split'] += entry.get('sub') == 'chain' and bool(graph)
            counts['unknown_size_scout'] += bool(graph and graph.each and not graph.parts[0].last)
        print(json.dumps(dict(id=entry['id'], calls=int(bool(reader.prompt)), seconds=round(elapsed, 6), split=bool(graph),
                              prompt=reader.prompt, response=reader.response), ensure_ascii=False), flush=True)
    print(reader.model, dict(counts), f'worst gate: {1000*worst:.3f} ms', file=sys.stderr)
    return counts['total'] and (reader.model == 'capture' or counts['total'] == counts['valid'] and not counts['chain_split'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--fold', choices=['dev', 'test', 'blind', 'both', 'audit'],
                           help='both = original dev + test; audit = dev + fresh blind partition')
    selection.add_argument('--exam', type=Path, help='JSONL: id, text, right (alone or split), optional sub')
    parser.add_argument('--model', choices=['claude', 'chatgpt', 'local', 'ollama', 'capture', 'replay'], required=True)
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--small', action='store_true', help='Capture/replay the local-model prompt and slot limits.')
    args = parser.parse_args()
    if bool(args.replay) != (args.model in ('claude', 'chatgpt', 'replay')):
        parser.error('Use --replay with the replay, claude and chatgpt models only.')
    cases = map(json.loads, args.exam.read_text(encoding='utf-8').splitlines()) if args.exam else requests(args.fold)
    sys.exit(0 if run(cases, Reader(args.model, args.replay, args.small)) else 1)
