"""Decision benchmark; no desktop, accounts or paid model. On Linux use:
python lab/elsewhere.py lab/crewmind_bench.py --fold dev --model claude
python lab/elsewhere.py lab/crewmind_bench.py --fold test --model local
python lab/elsewhere.py lab/crewmind_bench.py --fold test --model chatgpt
Local needs an OpenAI-compatible model on 127.0.0.1:8080. The split score
measures plan(), NOT how well a model can click, browse, or label a column.
"""
import argparse
from collections import Counter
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


def requests():
    groups = {}
    for line in (LAB / 'crewmind_requests.txt').read_text(encoding='utf-8').splitlines():
        if line.startswith('['):
            key = tuple(line[1:-1].split())
            groups[key] = []
        elif line and not line.startswith('#'):
            verdict, text = line.split(' ', 1)
            assert verdict in ('+', '!', '-') and text
            groups[key].append((verdict, text))
    assert set(groups) == {(fold, lang) for fold in ('dev', 'test') for lang in 'en es fr de it pt'.split()}
    assert all(len(rows) == 25 for rows in groups.values())
    assert len({text for rows in groups.values() for _, text in rows}) == 300
    return groups


def valid(graph):
    if graph is None:
        return True
    if not 2 <= graph.width <= 6 or graph.join not in ('table', 'count', 'results', 'document'):
        return False
    ids, places, dependents = set(), set(), Counter()
    for p in graph.parts:
        if not all((p.id, p.title, p.order, p.where, p.words)) or len(p.title.split()) > 3:
            return False
        if p.id in ids or p.where in places or set(p.needs) - ids or len(set(p.needs)) != len(p.needs):
            return False
        if p.check != {'index': 'recount', 'count': 'recount', 'row': 'readback', 'file': 'open', 'value': 'readback'}.get(p.gives):
            return False
        ids.add(p.id)
        places.add(p.where)
        dependents[tuple(p.needs)] += 1
    return max(dependents.values(), default=0) >= graph.width


def claude(brain):
    # Same scripted stream protocol as lab/diffs_test.py's summed(), through
    # the actual ClaudeBrain.ask parser, without ever starting the CLI.
    b = brain.ClaudeBrain.__new__(brain.ClaudeBrain)
    b.asked, b.err, b.door, b.stops, b.stopped = True, [], threading.Lock(), 0, 0
    events = [dict(type='message_start'), dict(type='content_block_delta', delta=dict(type='text_delta', text='price,distance,source')),
              dict(type='message_delta', delta=dict(stop_reason='end_turn')), dict(type='message_stop')]
    stream = ''.join(json.dumps(dict(type='stream_event', event=e)) + '\n' for e in events)
    b.p = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(stream.encode()))
    return b


def chatgpt(prompt):
    # Use the existing app-server fixture verbatim. Its unrelated answer
    # ("Four.") must not change the plan. Don't import desktop test rigs:
    # their module-level startup reads Windows settings and changes sent.veiled.
    with patch.dict(sys.modules, {k: ModuleType(k) for k in ('pilot', 'injection_test')}):
        from codex_planner_test import Planner, Wire
    fixture = Planner()
    try:
        fixture.setUp()
        return fixture.make(Wire()).ask(prompt)
    finally:
        fixture.doCleanups()


class Reader:
    def __init__(self, model):
        import brain
        self.slow = model == 'local'
        self.model = model
        self.calls = 0
        self.provider = brain
        self.client = None

    def ask(self, prompt):
        self.calls += 1
        if self.slow:
            b = self.provider.OpenBrain('model.gguf', 'Extract requested column names. Output only a comma-separated list.',
                                        'http://127.0.0.1:8080/v1', extra={'temperature': 0, 'max_tokens': 160, 'stop': ['\n']}, client=self.client)
            self.client = b.client
            answer = b.ask(prompt)
        elif self.model == 'chatgpt':
            answer = chatgpt(prompt)
            assert answer['text'] == 'Four.'
        else:
            answer = claude(self.provider).ask(prompt)
        assert answer['text'].strip(), answer
        return answer


def run(fold, model):
    reader = Reader(model)
    counts, single = Counter(), []
    for (group, lang), cases in requests().items():
        if group != fold:
            continue
        for verdict, text in cases:
            before = reader.calls
            start = time.perf_counter()
            result = crewmind.plan(text, [{'title': 'split this and send it to everybody', 'window_id': 7}], reader,
                                   {'slots': 2 if reader.slow else 6, 'plan': 6, 'pc': 6})
            ms = (time.perf_counter() - start) * 1000
            assert 0 <= reader.calls - before <= int(result is not None)
            if result is None:
                single.append(ms)
            elif result.columns:
                counts['extracted'] += 1
            counts['total'] += 1
            counts['valid'] += valid(result)
            counts['dependent'] += verdict == '!'
            counts['unsafe'] += verdict == '!' and result is not None
            counts['splits'] += result is not None
            right = (verdict == '+') == (result is not None)
            counts['right'] += right
            if not right or not valid(result):
                print(lang, verdict, text)
    print(model, fold, dict(counts), f'model turns={reader.calls}, worst solo={max(single):.3f} ms')
    return (counts['right'] >= .95 * counts['total'] and counts['total'] == counts['valid'] == 150 and
            not counts['unsafe'] and max(single) < 100 and reader.calls > 0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fold', choices=['dev', 'test'], required=True)
    parser.add_argument('--model', choices=['claude', 'chatgpt', 'local'], required=True)
    args = parser.parse_args()
    sys.exit(0 if run(args.fold, args.model) else 1)
