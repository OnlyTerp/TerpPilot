"""A rule no piece can do, written by the brain for one game.

It may only use the short list of words below. Every word of it is looked at before Godot sees it: nothing that opens a file,
a program, the net, another node or a scene has a name in this list. The test then has to see that it does something.
"""
import json
import re

import gameplan

ASK = '''hero() Vector2 where the hero is; speed_of_hero(); facing() 1 or -1; on_ground(); pressed("Q") key pressed just now; held("Q"); clicked(); mouse(); time() seconds; hearts(); score()
some("foe") Array of positions, also "boss" "pickup" "hazard" "friend" "goal"; grounds() Array of Rect2 to stand on; random(low, high)'''
DO = '''done() call it at the moment the rule really does its thing
push(velocity) sets the speed of the hero, 500 is a jump up; carry(position) moves the hero; strike(position, reach) hits an enemy there; grab(position, reach) takes a pickup there
hurt("name"); heal(); points(n, position); say("text"); sparks(position, "red"); shake(); sound("take" "jump" "shoot" "beat" "power" "open" "bump"); dark(0 to 0.8); pace(0.5 to 2); boost("fast" "slow" "high" "big" "small", seconds)'''
DRAW = 'only inside paint(): figure("bee", "gold", position, size); circle(position, radius, "red"); glow(position, radius, "gold"); line(from, to, "brown", width); box(center, size, "red"); text("Hi", position, 20, "white")'
API = set(re.findall(r'(\w+)\(', ASK + DO + DRAW))
HOOKS = {'begin', 'tick', 'paint', 'happened'}
WORDS = set('func var const if elif else for in range return and or not true false break continue pass match float int bool String Array Dictionary Vector2 Rect2 void null'.split())
MATHS = set('sin cos abs absf absi min minf mini max maxf maxi clamp clampf clampi lerp lerpf move_toward fmod fposmod floor floorf ceil ceilf round roundf sign signf sqrt pow int float str len wrapf pingpong PI TAU'.split())
PARTS = set('x y length distance_to normalized direction_to lerp move_toward angle rotated append size has erase clear is_empty position end get_center has_point dot limit_length back front pop_front pop_back remove_at orthogonal get keys values from_angle ZERO UP DOWN LEFT RIGHT ONE INF snapped floor round abs clamp fill insert'.split())
TAKEN = set('game did name owner position rotation scale visible modulate material script process free queue_free get set call emit connect tree self super OS Engine load preload'.split())
TOKEN = re.compile(r'(?P<string>"[^"\\\n]*")|(?P<number>\d+\.?\d*|\.\d+)|(?P<word>[A-Za-z_]\w*)|(?P<sign>:=|->|\+=|-=|\*=|/=|==|!=|<=|>=|[-+*/%<>=()\[\]{},:.])|(?P<space>[ \t]+)|(?P<other>.)')


def vetted(code):
    """The script, or a ValueError that names what is not allowed."""
    if not isinstance(code, str) or len(code) > 5000:
        raise ValueError('it is too long')
    rows, own, called = [], set(), []
    for row in code.replace(':=', '=').replace('\r', '').replace('    ', '\t').split('\n'):
        row = row.split('#')[0].rstrip() if '"' not in row else row.rstrip()
        if row.strip():
            rows.append(row)
    for row in rows:
        for m in re.finditer(r'\b(?:var|const|for)\s+([A-Za-z]\w*)', row):
            own.add(m[1])
        if m := re.match(r'func\s+([A-Za-z]\w*)\s*\(([^)]*)\)', row):
            if m[1] not in HOOKS:
                own.add(m[1])
            own |= {a.split(':')[0].split('=')[0].strip() for a in m[2].split(',') if a.strip()}
        elif not row[0].isspace() and not re.match(r'(?:var|const)\s', row):
            raise ValueError(f'"{row[:40]}" stands outside of a function')
    own = {w.lstrip('_') and w for w in own} - {''}
    if bad := {w for w in own if w in API | TAKEN | WORDS | MATHS}:
        raise ValueError(f'{sorted(bad)[0]} is already the name of something')
    for row in rows:
        before = ''
        for m in TOKEN.finditer(row):
            kind, text = m.lastgroup, m[0]
            if kind == 'space':
                continue
            if kind == 'other':
                raise ValueError(f'{text} is not allowed')
            if kind == 'string' and not re.fullmatch(r'"[\w !?.,:\'+*()/-]*"', text):
                raise ValueError(f'{text} is not a plain text')
            if kind == 'word':
                if before == '.':
                    if text not in PARTS:
                        raise ValueError(f'.{text} is not allowed')
                elif text not in own | API | WORDS | MATHS | HOOKS:
                    raise ValueError(f'{text} is not allowed')
                called.append(text)
            before = text
    if 'done' not in called:
        raise ValueError('it never calls done()')
    if not re.search(r'^func (?:tick|happened|begin)\b', '\n'.join(rows), re.M):
        raise ValueError('it does nothing')
    return 'extends "extra.gd"\n# Written for this game by the assistant and checked word by word.\n\n' + '\n'.join(rows) + '\n'


def prompt(words, plan, wrong=''):
    flat = plan['view'] == '2d'
    return f'''A small Godot 4 game is finished except for one rule. Write only this rule: {json.dumps(words, ensure_ascii=False)}
The game: ''' + '; '.join(plan.facts[:9]) + f'''
It is 960 x 540, y goes down. The hero is about 40 high, runs at 250 a second, falls with 1240.
Write GDScript with some of these functions and your own top-level variables: func begin(): when a level starts; func tick(delta): sixty times a second; func paint(): draws; func happened(what, who): what is "take" "beat" "hurt" "jump" "fire" "level" "wave".
You may use ONLY these, there is nothing else:
{ASK}
{DO}
{DRAW if flat else 'nothing can be drawn, the game is in 3D: use sparks, say and sounds'}
Also if, for x in ..., match, arrays, Vector2, sin, cos, min, max, clampf, lerp, move_toward, absf. No while, no extends, no classes, no nodes, no signals, no lambdas, no other names. Indent with tabs. A Vector2 is no number: compare its .x, .y or .length(), or a.distance_to(b), never a Vector2 with a number. Positions stay in the world of the game, so draw at hero() and not at the screen.
If it needs a key take Q, or E when Q is not natural. Show the player what happens{': draw it, and' if flat else ' and'} give it a sound. Keep it under 60 lines.
''' + (f'Your last try was refused: {wrong}. Do it differently.\n' if wrong else '') + '''Answer with JSON only: {"name":"grappling hook","key":"Q","how":"Q pulls you up to a ledge above","code":"var ..."}'''


def read(answer, flat=True):
    """(name, key, how, script)"""
    text = str(answer)
    try:
        form = json.JSONDecoder(strict=False).raw_decode(text[text.find('{'):])[0]
    except ValueError:
        raise ValueError('the answer cannot be read') from None
    if not isinstance(form, dict):
        raise ValueError('the answer cannot be read')
    if not flat and re.search(r'\bfunc\s+paint\b', str(form.get('code'))):
        raise ValueError('nothing can be drawn in 3D, leave paint() out')
    key = str(form.get('key') or '').upper().strip()
    called = gameplan.name(form.get('name'), 'new rule', 60)
    if len(called) > 24:
        called = re.sub(r'(?i)(?: (?:in|on|at|of|to|for|with|and|or|the|an?|that|when|every))+$', '', called[:24].rsplit(' ', 1)[0])
    return re.sub(r'(?i)^(?:an?|the) ', '', called), key if re.fullmatch(r'[A-Z]', key) else '', gameplan.line(form.get('how'), 110).rsplit('. ', 1)[0].rstrip(' .,:;'), vetted(form.get('code'))


def judge(words, code, effects):
    return f'''A player asked for this in a small game: {json.dumps(words, ensure_ascii=False)}
This script was written for it:
{code}
What changed within a second each time it acted, as measured while it was played: {json.dumps(effects)}
Is that what the player asked for, working, and not only a picture or a text that says so? Answer JSON only: {{"works":true,"why":"..."}}'''
