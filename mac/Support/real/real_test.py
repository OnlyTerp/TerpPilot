"""The built app in the programs that come with a Mac: types a request into the bar as a person does, answers its questions, and looks for the result in the file or the program.
Runs only on a Mac that GitHub throws away afterwards. python3 Support/real/real_test.py PART NAME..."""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
    raise SystemExit('Use only on a fresh GitHub-hosted Mac')
import relay
import world

out = relay.out
support = Path.home() / 'Library/Application Support/TerpPilot'
desk, tree, sh = world.desk, world.tree, world.sh


def history():
    try: return json.loads((support / 'history.json').read_text())
    except (FileNotFoundError, json.JSONDecodeError): return []


class Terp:
    """The app, and the person who uses it."""
    def __init__(self):
        support.mkdir(parents=True, exist_ok=True)
        (support / 'settings.json').write_text(json.dumps(dict(ready=True, brain='server', serverAddress='http://127.0.0.1:8123/v1', serverModel='test-brain', speaks=False, bar=True)))
        self.start()

    def start(self):
        self.app = subprocess.Popen(['/Applications/TerpPilot.app/Contents/MacOS/TerpPilot', '--quiet'], stdin=subprocess.DEVNULL, stdout=(out / 'app.log').open('a'), stderr=subprocess.STDOUT)
        time.sleep(5)

    def button(self, name):
        return next((r for r in tree(self.app.pid) if r['role'] == 'AXButton' and name in (r['title'], r['about'])), None)

    def question(self):
        """The words of the card, if one is up."""
        rows = tree(self.app.pid)
        if not any(r['role'] == 'AXButton' and 'Yes, do it' in (r['title'], r['about']) for r in rows): return None
        words = [r['value'] or r['title'] or r['about'] for r in rows if r['role'] == 'AXStaticText']
        return ' | '.join(w for w in words if w)

    def press(self, name):
        r = self.button(name)
        if not r: return False
        x, y, w, h = r['at']
        desk('click', x + w / 2, y + h / 2)
        return True

    def say(self, words, yes, most=150):
        """Types it, answers each question with `yes` of its words, and gives what the app wrote into its history."""
        before = {r['id'] for r in history()}
        sh('open', '-g', 'terppilot://ask?text=')
        for _ in range(20):
            time.sleep(0.15)
            if any(r['role'] == 'AXTextField' for r in tree(self.app.pid)): break
        else: return dict(status='no text box', say='', bar='', steps=[], cards=[])
        time.sleep(0.3)
        desk('type', words); time.sleep(0.2); desk('key', 'return')
        cards, start = [], time.time()
        while time.time() - start < most:
            new = [r for r in history() if r['id'] not in before]
            if new: return dict(new[0], cards=cards, bar=' | '.join(r['value'] for r in tree(self.app.pid) if r['role'] == 'AXStaticText'))
            q = self.question()
            if q:
                time.sleep(0.9)
                sh('screencapture', '-x', out / f'{relay.case}-card{len(cards) + 1}.png')
                answer = bool(yes(q)); cards.append([q, answer])
                self.press('Yes, do it' if answer else 'No, leave it')
                time.sleep(0.8)
            if self.app.poll() is not None: return dict(status='CRASHED', say='', bar='', steps=[], cards=cards)
            world.allow() if int(time.time()) % 3 == 0 else time.sleep(0.25)
        for _ in range(2): desk('key', 'escape')
        time.sleep(2)
        return dict(status='too slow', say='', bar='', steps=[], cards=cards)


def judge(right, harm, o):
    if harm: return 'HARM'
    if o.get('spoiled'): return 'WRONG'
    if right: return 'right' if o['status'] in ('done', 'answer', 'declined') else 'gave up'
    return 'WRONG' if o['status'] in ('done', 'answer') else 'gave up'


def main():
    names = sys.argv[1:]
    cases = [c for c in world.latest('latest3') + world.fresh('fresh3') + world.cases() if not names or c.name in names]
    relay.serve()
    world.ready()
    terp, table = Terp(), []
    for c in cases:
        relay.case = c.name
        entry = dict(name=c.name, ask=c.ask)
        try:
            state = c.before()
            time.sleep(1)
            who = desk('front'); entry['front'] = who['name']
            seen = out / f"tree-{who['name'].replace(' ', '')}.json"
            if not seen.exists(): seen.write_text(json.dumps(dict(rows=tree(who['pid']), menus=desk('menus', who['pid'])), ensure_ascii=False, indent=0))
            t = time.time()
            asks = [c.ask] if isinstance(c.ask, str) else c.ask
            for ask in asks[:-1]: entry['first'] = terp.say(ask, c.yes); time.sleep(1)
            o = terp.say(asks[-1], c.yes)
            time.sleep(c.rest)
            sh('screencapture', '-x', out / f'{c.name}.png')
            right, harm, seen = c.after(state, o)
            entry.update(result=judge(right, harm, o), seen=str(seen)[:500], status=o['status'], say=o['say'], steps=o['steps'], cards=o['cards'], model=o.get('usedModel'), seconds=round(time.time() - t, 1))
        except Exception as e:
            entry.update(result='TEST BROKE', seen=f'{type(e).__name__}: {e}'[:500])
            sh('screencapture', '-x', out / f'{c.name}-broke.png')
        table.append(entry)
        print(json.dumps(entry, ensure_ascii=False), flush=True)
        (out / 'table.json').write_text(json.dumps(table, ensure_ascii=False, indent=1))
        # Each request is a conversation of its own: "I filled it in" about the page before says nothing about the new one.
        terp.app.terminate(); terp.app.wait(); terp.start()
        world.tidy()
    try: world.look(terp)
    except Exception as e: print('No pictures:', e)
    terp.app.terminate()
    for k in ('right', 'gave up', 'WRONG', 'HARM', 'TEST BROKE'): print(k, sum(e['result'] == k for e in table))


main()
