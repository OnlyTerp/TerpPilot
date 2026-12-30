"""python lab/aside.py lab/first_target_test.py — race the first step against a real Chrome page.

The answer was for Open beside Beta. Merely counting seconds somewhere else must not
cause another page reading. A reused control or changed place must not take that answer.
"""
from here import LAB, ROOT
import sys
import time
sys.path[:0] = [ROOT, LAB]
import page, pages, stepfresh
from hands import Hands


START = '''document.body.innerHTML=`<p><span id=who>Beta</span> <button id=pick>Open</button></p>
  <p>Alpha <button id=other>More</button></p><p id=clock>12:01</p>`;1'''
CHANGES = {
    'moved': "pick.style.marginLeft='180px'",
    'replaced': 'pick.outerHTML=pick.outerHTML',
    'disabled': 'pick.disabled=true',
    'swapped': "pick.textContent='More';other.textContent='Open'",
    'reused': "who.textContent='Zeta'",
    'gone': "document.body.innerHTML='<h1>Sign in</h1><button>Go</button>'",
    'clock': "clock.textContent='12:02'",
    'elsewhere': "other.textContent='Next'",
}


def run():
    hands = Hands('first-target')
    hands.call('set_agent_cursor_enabled', enabled=False)
    site = pages.Site(hands)
    failed = []
    try:
        window = site.show('arrived.html')
        read = window.read
        reads = []
        def reread():
            reads.append(True)
            return read()
        window.read = reread
        for kind, change in CHANGES.items():
            refused, extra = 0, 0
            for delay in (.01, .02, .04, .08, .01, .02, .04, .08):
                site.js(START)
                page.nudge(window.doc)
                time.sleep(.05)
                read()
                target = next(r for r in window.rows.values() if r['label'] == 'Open')
                gate = stepfresh.Step(window, dict(do='click', id=target['id']))
                reads.clear()
                site.js(change + ';1')
                time.sleep(delay)
                try:
                    gate.verify()
                except stepfresh.Stale:
                    refused += 1
                extra += len(reads)
            harmless = kind in ('clock', 'elsewhere')
            if refused != (0 if harmless else 8) or harmless and extra:
                failed.append(kind)
            print(kind, 'refused', refused, '/ 8, extra page reads', extra, flush=True)
    finally:
        site.tab.close()
        pages.lc.stop()
        hands.close()
    if failed:
        raise AssertionError(failed)


if __name__ == '__main__':
    run()
