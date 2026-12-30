"""Commands which don't need a window, both with no foreground and after it closes."""
import json
import os
import sys

import said_test as rig


def main():
    # Use the actual shortcut dispatcher, only substituting the hands and services.
    pilot = rig.pilot.TerpPilot
    shortcut, find = pilot.reflex, rig.reflex.find
    s = rig.world()
    pilot.reflex, rig.reflex.find = shortcut, find
    rig.pc.volume = lambda: (40, False)
    rig.app.window_owner = rig.pilot.owner = lambda hwnd: 0
    rig.native.titles = lambda: []
    rig.OPEN = lambda desk: []
    desk, p = s.desktop, s.terppilot
    p.services['pc'] = p.services['timer'] = lambda step, page: rig.STEP.append(step)
    launches = []
    def launch(name):
        launches.append(name)
        return rig.PAGES['social']()
    desk.go = lambda url, *a, **k: launch('go')
    p.prepare_open = lambda desk, name, *a, **k: lambda: launch('open')
    cases = {
        'Turn it up': ('pc', 'louder'), 'Turn it down a bit': ('pc', 'quieter'),
        'Set the volume to 25 percent': ('pc', 'volume'), 'Mute': ('pc', 'mute'),
        'Pause': ('pc', 'pause'), 'Next song': ('pc', 'next'),
        'Set brightness to 40 percent': ('sys', 'brightness'),
        'Set a timer for ten minutes': ('timer', None), 'Pause the timer.': ('habit', 'timers'),
        'Open Discord': 'open', 'Open YouTube': 'go', 'Google best pizza in Miami.': 'go',
        'Open sound settings': ('sys', 'settings'), 'Open your settings': ('meter', 'show'),
        'Take a screenshot': ('sys', 'shot'), 'Search my files for receipts': ('sys', 'filenames'),
        'Take a screenshot of my right monitor': ('sys', 'shot'),
        'Take a screenshot on my second screen': ('sys', 'shot'),
        'Turn on Bluetooth': ('chore', 'bluetooth'), 'Read the clipboard': ('sys', 'clipboard'),
        'Turn the mic off': ('call', 'mute mic'),
        'How are the agents doing?': ('work', 'status'), 'Catch me up on Codex.': ('agent', 'catchup'),
        'Make a note called Garden Plan.': ('list', 'add'), 'Remember that my dog is called Biscuit.': ('remember', None),
        'Who wrote Frankenstein?': 'answer',
    }
    plans = {
        'Find the document about the lease.': (dict(do='sys', act='find', words='lease'), ('sys', 'find')),
        'Open Notepad': (dict(do='open', app='Notepad', say='Opened.'), 'open'),
        'Ask Codex what broke the build.': (dict(do='agent', act='ask', app='Codex', text='What broke the build?'), ('agent', 'ask')),
    }
    cases.update({goal: expected for goal, (_, expected) in plans.items()})
    for closed in (False, True):
        for goal, expected in cases.items():
            rig.before(s, *rig.MOMENT.get(rig.key(goal), ('social', None)))
            rig.Desktop.page = None
            desk.front = 8 if closed else None
            desk.describe = lambda *a: 'Confidential draft' if closed else ''
            for log in (launches, rig.STEP, rig.HEARD, rig.soak.seen):
                log.clear()
            if goal in plans:
                rig.Brain.says = json.dumps(plans[goal][0]) + '\n' + rig.FINE
            s.written(goal, origin=(7, 7) if closed else None)
            got = launches + [(x['do'], x.get('act')) for x in rig.STEP]
            if rig.HEARD and goal not in plans:
                got.append('answer' if any(m.get('t') == 'result' and m.get('text') == 'Fine.' for m in rig.soak.seen) else 'planner')
            rig.check(('closed: ' if closed else 'bare: ') + goal,
                      got == [expected] and 'Confidential draft' not in str(rig.HEARD), (got, expected))
    # With two programs left open, use only targets named by the speaker.
    rig.OPEN = lambda desk: [(8, 8, 'Discord.exe', 'Discord'), (9, 9, 'CalculatorApp.exe', 'Calculator')]
    for goal, expected in [('Put Discord on the left half', 'snap'),
                           ('Put Discord and Calculator side by side', 'arrange'),
                           ('Put this on the left half', None),
                           ('Take a screenshot of this window', None)]:
        rig.before(s)
        rig.Desktop.page = None
        rig.STEP.clear()
        s.written(goal, origin=(7, 7))
        got = [step['act'] for step in rig.STEP]
        rig.check(goal, got == ([expected] if expected else []), got)


if __name__ == '__main__':
    main()
    print('failed:', rig.failed, flush=True)
    os._exit(bool(rig.failed))
