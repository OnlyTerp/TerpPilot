"""Builds little Godot games that play: from a wish to a folder of ordinary scenes and scripts that has been played through.

A game is tried without a window in a project of its own. A second, short run off screen takes pictures.
What cannot be won or is never seen working is taken out and named. Nothing in his project is replaced without his yes, and
what is there of the game only when it is still as it was left.
"""
from dataclasses import dataclass, field
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

import door
import gamelay
import gamelooks
import gamenew
import gameplan
import gameseen
import gamesure
import gamewish
import letgo
import pc
import privacy
import reflex
import undo

PROJECT = '''config_version=5
[application]
config/name="Rehearsal"
[display]
window/size/viewport_width=960
window/size/viewport_height=540
window/vsync/vsync_mode=0
window/size/no_focus=true
[rendering]
renderer/rendering_method="gl_compatibility"
'''
FORM = 'game.json'              # in the folder of each game: what it was made from, for "make the jumps higher" tomorrow
ACTS = {'swoop': 'swoop', 'chase': 'chase', 'sleep': 'wake'}


SLOW = 'it took too long to play'
INTERRUPTED = (SLOW, 'Godot stopped', 'there is no proof')


class Spoken(dict):
    """A planner step, even a verbatim copy, cannot start a build."""


def target(editor):
    return editor.pid, editor.folder, editor.exe


def playing(owner, editor):
    """The folders of this project whose game runs right now."""
    import psutil
    out = []
    for pid in owner.games(editor):
        try:
            line = psutil.Process(pid).cmdline()
        except psutil.Error:
            continue
        out += [m[1] for part in line if (m := re.fullmatch(r'res://(\w+)/\1\.tscn', part)) and (editor.folder / m[1] / FORM).is_file()]
    return out


def latest(root, only=()):
    """The game that was made last in this project, or the one of these that he plays: (folder, form), or nothing."""
    found = []
    try:
        for path in root.iterdir():
            file = path / FORM
            if path.is_dir() and (not only or path.name in only) and not path.is_symlink() and file.is_file() and file.stat().st_size < 60000:
                found.append((file.stat().st_mtime, path.name, file))
    except OSError:
        return None
    for _, name, file in sorted(found, reverse=True)[:1]:
        try:
            form = json.loads(file.read_text('utf-8'))['form']
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return (name, form) if isinstance(form, dict) else None


def spoken(owner, text, window):
    whole = gamewish.whole(text)
    if not whole and not gamewish.CHANGE.match(gamewish.plain(text) + ' '):
        return
    # The engine is asked before ordinary commands. "Set a timer" and "turn up the volume"
    # still belong to the PC even when the game just came to the front.
    if not whole and getattr(reflex.find(text, None), 'kind', None) in ('pc', 'timer'):
        return
    editor = owner.at(window)
    if not editor or editor.engine != 'godot':
        return
    # With a game in front, "make it faster" is about that one, and only if it was made here
    runs = playing(owner, editor)
    if not whole and not runs and editor.pid != window.at.get('pid'):
        return
    before = None
    if not whole or re.search(r'\b(?:the|my|it|its) (?:game|platformer|maze)\b|\bto it\b', gamewish.plain(text)):
        before = latest(editor.folder, runs)
        if before and not gamewish.change(text, before[1], before[0] in runs):
            before = None
        if not whole and not before:
            return
    step = Spoken(do='engine', act='build', more=True)
    step.where, step.window, step.text, step.before = target(editor), window.at.get('window_id'), reflex.smooth(text), before
    return step


# ---- is it really in there? ------------------------------------------------------------------

def unproven(plan, proof):
    """The pieces the test player never saw working: (what to take out, what to call it)."""
    seen = proof.get('seen') or {}
    did = lambda what, who=None: bool(seen.get(what)) if who is None else who in (seen.get(what) or {})
    out = []
    if plan['kind'] in gameplan.WALKS:
        for t in plan['things']:
            name, role = t['name'], t['role']
            fine = {'pickup': did('take', name), 'hazard': did('spin' if plan['shape'] == 'track' else 'hurt', name), 'boss': did('beat', name), 'friend': did('talk', name), 'shop': did('buy', name), 'post': did('post', name),
                    'hide': did('hidden', name), 'zone': did('wind', name), 'chore': did('chore', name), 'stall': did('sell', name), 'patch': did('cover', name),
                    'foe': did('beat', name) if t.get('beaten') != 'none' else did('hurt', name) or did('beat', name)}.get(role, True)
            if role in ('foe', 'boss') and t.get('shoots'):
                fine = fine and did('shoot', name)
            if role == 'pal':
                fine = did('pal', name)
            if role in ('foe', 'hazard') and t['does'] == 'roam':
                fine = fine and did('roam', name)
            if t['does'] == 'lap':
                fine = True                 # a rival drives his laps, touched or not
            if role == 'foe' and t['does'] in ACTS:
                fine = fine and did(ACTS[t['does']], name)
            if t.get('power') and role == 'pickup' and t['power'] != 'key':
                fine = fine and did('power', t['power'])
            if not fine:
                out.append((('thing', name), name))
        if plan['waves'] and not (did('beat', plan['waves']['label']) and sum((seen.get('wave') or {}).values()) >= plan['waves']['waves']):
            out.append((('waves', ''), 'waves of ' + gameplan.many(plan['waves']['label'])))
        for f in plan['floors']:
            if not did({'bounce': 'spring'}.get(f, f)):
                out.append((('floor', f), {v: k for k, v in gameplan.FLOORS.items()}[f] + ' platforms'))
        for m in plan['hero']['moves']:
            if m in ('double', 'glide', 'dash', 'shoot') and not did({'shoot': 'fire'}.get(m, m)):
                out.append((('can', m), {v: k for k, v in gameplan.CAN.items()}[m]))
    elif plan['kind'] == 'shower':
        for k in plan.parts['kinds']:
            fine = did('take', k['name']) if k['role'] == 'good' else did('power', k['power']) if k['role'] == 'power' else did('hurt', k['name']) or did('beat', k['name'])
            if not fine:
                out.append((('thing', k['name']), k['name']))
        if plan.parts.get('boss') and not did('beat', plan.parts['boss']['name']):
            out.append((('thing', plan.parts['boss']['name']), plan.parts['boss']['name']))
    elif plan['kind'] == 'clicker':
        out += [(('upgrade', s['name']), s['name']) for s in plan.parts['shop'] if not did('buy', s['name'])]
        if plan.parts.get('visitor') and not did('visitor'):
            out.append((('visitor', ''), plan.parts['visitor']['name']))
        if plan.parts.get('town') and not did('town'):
            out.append((('town', ''), plan.parts['town']['name']))
        if plan.parts.get('prestige') and not did('prestige'):
            out.append((('prestige', ''), 'the prestige button'))
    for i, r in enumerate(plan['rules']):
        if not did('rule', f'{r["when"]} {r["then"]}'):
            out.append((('rule', i), f'{next(k for k, v in gameplan.THEN.items() if v == r["then"])} when {next(k for k, v in gameplan.WHEN.items() if v == r["when"])}'))
    o = plan['options']
    for option, what, called in (('hint', 'hint', 'the hint'), ('gauge', 'refill', 'the gauge'), ('day', 'night', 'day and night'), ('rise', 'tide', gameplan.table(o.get('rise')).get('name')), ('ghost', 'ghost', 'the ghost of the best time')):
        if o.get(option) and not did(what):
            out.append((('option', {'day': 'day_and_night', 'rise': 'rising'}.get(option, option)), called))
    if plan['kind'] == 'farm' and plan.parts.get('stall') and not did('sell'):
        out.append((('thing', plan.parts['stall']['name']), plan.parts['stall']['name']))
    if plan['kind'] == 'farm' and plan.parts['pest'] and not did('scare'):
        out.append((('thing', plan.parts['pest']['name']), plan.parts['pest']['name']))
    if plan.parts.get('danger') and not did('hurt', plan.parts['danger']['name']):
        out.append((('thing', plan.parts['danger']['name']), plan.parts['danger']['name']))
    if plan['kind'] == 'pinball' and not did('bumper'):
        out.append((('option', 'bumper'), 'the bumpers'))
    if plan['kind'] == 'sort' and plan.parts['style'] == 'recipe' and not did('order'):
        out.append((('option', 'order'), 'the orders'))
    if o.get('story') and not did('skip text'):
        out.append((('option', 'story'), 'the story at the beginning'))
    if (o.get('best') or o.get('keep')) and not did('kept'):
        out.append((('option', 'best_score'), 'keeping the score'))
    return out


def pictures(root, proof):
    """Is there something to see, and does it move? Counts colours and looks for change, no more than that."""
    from PIL import Image, ImageChops
    names = proof.get('photos') or []
    try:
        shots = {}
        for name in names:
            with Image.open(root / f'{name}.png') as image:
                shots[name] = image.convert('RGB').resize((240, 135))
        for name, image in shots.items():
            if len(image.getcolors(40000) or range(99)) < 24:
                return f'the picture of {name} is empty'
        play = [name for name in names if name not in ('title', 'settings', 'levels', 'story', 'pause', 'lost', 'won')]
        first = shots[play[0]]
        if not any(sum(ImageChops.difference(first, shots[name]).convert('L').histogram()[24:]) > 40 for name in play[1:]):
            return 'nothing moves in the pictures'
    except (OSError, KeyError, IndexError):
        return 'there are no pictures of it'
    return ''


def judge(plan, proof):
    """Why this game is not good enough yet, or ''."""
    if not proof:
        return 'it did not run'
    if proof.get('failed'):
        return proof['failed']
    need = {'pause', 'win', 'again', 'screen'} | ({'lost', 'retry'} if plan['lives'] else set())
    seen = proof.get('seen') or {}
    if proof.get('facts', {}).get('easy'):
        need -= {'lost', 'retry'}
    if plan['kind'] in gamelay.CALM and not plan['timer']:
        need -= {'lost', 'retry'}
    if missing := need - seen.keys():
        return 'never seen: ' + ', '.join(sorted(missing))
    if proof.get('levels') != plan['levels'] or sum(seen.get('level', {}).values()) < plan['levels']:
        return 'not every level was finished'
    return ''


@dataclass
class Made:
    plan: object
    files: dict = field(default_factory=dict)
    proof: dict = field(default_factory=dict)
    left: list = field(default_factory=list)       # what he asked for and does not get, in his words
    wanted: list = field(default_factory=list)     # everything he named, and what became of it
    new: list = field(default_factory=list)        # (wish, key) in the order of the new rules in the scene
    trials: int = 0
    change: bool = False                           # to a game that was there


def without(form, key, name):
    """The form without one piece."""
    kind = key[0]
    if kind == 'thing':
        form['things'] = [t for t in gameplan.rows(form.get('things')) if gameplan.name(t.get('name'), gamelooks.look(t.get('look'), t.get('name'), '')[0]) != key[1]]
    elif kind in ('waves', 'visitor', 'prestige', 'town'):
        form.pop(kind, None)
        form.setdefault('without', []).append(kind)
    elif kind == 'floor':
        floor = gameplan.table(form.get('floor'))
        floor['special'] = [s for s in gameplan.words(floor.get('special')) if gameplan.FLOORS.get(gameplan.near(s, gameplan.FLOORS)) != key[1]]
    elif kind == 'can':
        hero = gameplan.table(form.get('hero'))
        hero['can'] = [c for c in gameplan.words(hero.get('can')) if gameplan.CAN.get(gameplan.near(c, gameplan.CAN)) != key[1]]
    elif kind == 'upgrade':
        form['upgrades'] = [u for u in gameplan.rows(form.get('upgrades')) if gameplan.name(u.get('name'), '', 18) != key[1]]
    elif kind == 'rule':
        form['rules'] = [r for i, r in enumerate(gameplan.rows(form.get('rules'))) if i != key[1]]
    elif kind == 'option':
        extras = gameplan.table(form.get('extras'))
        for option in {key[1], 'keep_progress'} if key[1] == 'best_score' else {key[1]}:
            extras.pop(option, None)
        form.setdefault('without', []).append(key[1])           # his sentence would bring it back
    return form


def his_words(plan, name):
    """How he called this piece, if the form knows it."""
    stems = lambda text: {gamelooks.stem(w)[:5] for w in re.findall(r'[a-z]+', str(text).casefold()) if w not in gameplan.FILLER}
    for a in gameplan.rows(plan.form.get('asked')):
        if stems(name) & stems(a.get('words')):
            return gameplan.line(a.get('words'), 60)
    return ''


def settle(plan, order, trial, check=lambda: None, compile_=gameplan.compile, most=7):
    """Tries the game, and eases it or takes a piece out until it can be played to the end."""
    made = Made(plan)
    ease, seed, out_before = 1.0, 0, set()
    turn = -1
    while turn < most:
        turn += 1
        check()
        files = gamelay.files(plan, ease)
        proof = trial(files, plan)
        made.trials += 1
        why = judge(plan, proof)
        if why in INTERRUPTED:                 # A stalled player says nothing about the game. Do not keep changing it and starting over.
            check()
            proof = trial(files, plan)
            made.trials += 1
            why = judge(plan, proof)
            if why in INTERRUPTED:
                raise pc.Trouble('Godot could not finish the test in two tries, so I left your project unchanged.')
        loose = unproven(plan, proof) if not why else []
        # A little extra that he did not ask for ("shake when hurt") and that never came up is no reason to play it all again
        his = {gamelooks.stem(w)[:5] for w in re.findall(r'[a-z]+', ' '.join([order, *(str(a.get('words')) for a in gameplan.rows(plan.form.get('asked')))]).casefold())}
        loose = [x for x in loose if x[0][0] != 'rule' or gamelooks.stem(x[1].casefold().split()[0])[:5] in his]
        if turn or not any(key[0] == 'thing' and any(t['name'] == key[1] and (t['does'] in ACTS or t['does'] == 'roam' or t.get('shoots')) for t in plan['things']) for key, _ in loose):
            # Something to keep away from that the player kept away from. It stands there, so it stays: what was not seen of it is told
            there = {k.split('|')[1] for k in proof.get('cast') or {}}
            loose = [x for x in loose if not (x[0][0] == 'thing' and any(t['name'] == x[0][1] and t['role'] in ('hazard', 'foe') and t['name'] in there for t in plan['things']))]
        back = [name for key, name in loose if (key, name) in out_before]
        if back:                                # taken out, and his sentence brought it back: the game works, and he hears that this does not
            made.left += [his for name in back if (his := his_words(plan, name) or gameseen.in_words(name, order))]
        if not why and (not loose or back):
            plan['ease'] = ease
            made.plan, made.files, made.proof = plan, files, proof
            return made
        form = plan.form
        boss = next((t for t in plan['things'] if t['role'] == 'boss' and t['name'] == str(proof.get('why') or '')), None)
        if why and boss and not form.get('mild') and turn < most - 2:
            form['mild'] = True                 # a boss that can be beaten is better than none
        elif why and turn == most - 2:            # one more: the bare frame of this kind, which is known to work
            for t in list(gameplan.rows(form.get('things'))):
                made.left.append(his_words(plan, str(t.get('name'))) or gameseen.in_words(str(t.get('name')), order))
            form = {k: form[k] for k in ('title', 'kind', 'theme', 'hero', 'goal') if k in form}
            ease = .8
        elif why == 'could not win in time' and turn < 2 and plan['kind'] not in (*gameplan.WALKS, 'shower') and plan['levels'] > 2:
            form.setdefault('set', {})['levels'] = 2      # nobody could finish that many of these
            made.left.append(his_words(plan, 'levels') or f"{plan['levels']} levels")
        elif why and turn == 0:
            ease, seed = .84, 1                 # the same pieces, nearer together and in other places
        elif loose:
            if turn < 2 and seed < 2 and len(loose) < 3 and loose[0][0][0] in ('thing', 'floor') and turn == 0:
                seed = 2                        # perhaps it only stood where the player did not come by
            else:
                out_before |= set(loose)
                for key, name in reversed(loose):
                    form = without(form, key, name)
                    if key[0] == 'rule' and gameplan.told(plan, his_words(plan, name)):
                        continue            # the thing he asked for is there, only the little extra is not
                    if words := his_words(plan, name) or gameseen.in_words(name, order):
                        made.left.append(words)
        else:
            culprit = str(proof.get('why') or '')
            pieces = [t for t in plan['things'] if t['role'] in ('hazard', 'foe', 'boss')]
            out = next((t for t in pieces if t['name'] == culprit), None) or next((t for t in pieces if t['role'] == 'hazard'), None) or (pieces[0] if pieces else None)
            if plan['floors']:
                form = without(form, ('floor', plan['floors'][-1]), '')
            elif out:
                form = without(form, ('thing', out['name']), '')
                made.left.append(his_words(plan, out['name']) or gameseen.in_words(out['name'], order))
            ease = max(.72, ease - .06)
        if not why and turn >= most - 1:
            turn = most - 1
        kept = plan.misses
        plan = compile_(form, order, seed)
        plan.misses = list(dict.fromkeys([*kept, *plan.misses]))
    raise pc.Trouble('even the plain game could not be played through: ' + why)


def wanting(order, plan, ask):
    """What of his words is not in the plan. The brain compares the words with what the plan certainly holds."""
    try:
        found = gameplan.judged(ask(gameplan.judge_prompt(order, plan, ['it is about to be built'])))
    except ValueError:
        found = None
    missing = [w for w in dict.fromkeys(plan.new if found is None else found) if not gameplan.sure(w, plan)]
    if missing and found is not None:
        # A second look at these alone: names, places and other words for the same thing are often taken for missing ones
        try:
            there = gameplan.granted(ask(gameplan.second_prompt(order, plan, missing)))
        except ValueError:
            there = []
        missing = [w for w in missing if not any(gameplan.alike(w, t) for t in there)]        # what it does not mention stays missing
    return missing


def invent(made, order, ask, trial, wishes, check=lambda: None, most=18):
    """New rules for what no piece does. Each is tried with the finished game; what does not work is left out."""
    rules, end = [], time.monotonic() + most         # he waits for a game, not for the last of its extras
    # A look is no rule: "make it sunny" must not become a sun that shoots
    looks = [w for w in wishes if re.search(r'(?i)\b(?:looks?|sunny|sunshine|bright|colou?r\w*|style\w*|theme|background|scenery|vibes?|mood|cozy|cosy|cute|feel\w*|graphics|animation|pixel\w*|\w+-shaped|shaped|\w+-themed|themed|boardwalk|dunes|village|graveyard|factory|museum|mansion|office|' + '|'.join(gameplan.THEMES) + r')\b', w)]
    made.left += looks
    wishes = [w for w in wishes if w not in looks]
    for wish in wishes[:2]:
        wrong, good = '', None
        for _ in range(2):
            if time.monotonic() > end:
                break
            check()
            try:
                name, key, _, script = gamenew.read(ask(gamenew.prompt(wish, made.plan, wrong)), made.plan['view'] == '2d')
            except ValueError as exc:
                wrong = str(exc)
                continue
            plan = made.plan
            extras = [*rules, dict(name=name, script=script)]
            options = dict(plan['options'], keys=[*plan['options'].get('keys', []), *([f'{key} {name}'] if key else [])], tries=[*plan['options'].get('tries', []), *([key] if key else [])])
            old = plan['options']
            plan['extras'], plan['options'] = extras, options
            files = gamelay.files(plan, made.plan.get('ease', 1.0))
            proof = trial(files, plan)
            made.trials += 1
            wrong = judge(plan, proof) or ('' if (proof.get('seen') or {}).get('extra') else 'done() was never reached while the game was played')
            if not wrong:
                effects = [e for e in proof.get('facts', {}).get('effects', []) if e]
                verdict = gameplan.read(ask(gamenew.judge(wish, script, effects or 'nothing that can be measured; it only drew something')))
                wrong = '' if verdict.get('works') is True else gameplan.line(verdict.get('why'), 160) or 'it does not do what was asked'
            if not wrong:
                rules, good = extras, (wish, key)
                made.files, made.proof = files, proof
                break
            plan['options'] = old
            plan['extras'] = rules
        if good:
            made.new.append(good)
        else:
            made.left.append(wish)
    made.left += wishes[2:]


def craft(form, order, ask, trial, *, wishes=(), wanted=(), change=False, check=lambda: None, compile_=gameplan.compile, was=None, full='', first=lambda made: None):
    """From a filled form to files that were played through. .wanted says what became of everything he named.
    first(made) gets the finished files before anybody reads the pictures: what is in them does not change any more."""
    wanted = list(wanted) or (gameseen.changes(order) if change else gameseen.wants(order, form))            # cut before anything is built
    plain = form.get('plain') is True
    full = full or order
    made = settle(compile_(form, full), full, trial, check, compile_)
    if was:
        made.plan.misses = [m for m in made.plan.misses if m not in was.misses]        # he heard of these when the game was made
    made.change = change
    gone = [*made.left, *made.plan.misses]
    if wishes:
        if made.plan['kind'] in (*gameplan.WALKS, 'shower'):
            invent(made, order, ask, trial, list(wishes), check)
        else:
            made.left += wishes
    check()
    first(made)
    if plain:                               # every word of it was understood here, and each piece was seen in the test
        # A change that left the game as it was is none
        moved = not was or made.plan != was
        for w in wanted:
            w.state = gameseen.NO if not moved or any(gameseen.same(w.words, g) for g in gone) else gameseen.YES
            w.certain = True
        made.wanted = wanted
    else:
        built = [wish for wish, _ in made.new]
        made.wanted = gameseen.look(order, wanted, made.plan, made.proof, ask, made.proof.get('sheet'), gone, [w for w in wishes if w not in built], change,
                                     [f for f in was.facts[1:] if f not in made.plan.facts] if was else ())
    left = list(dict.fromkeys(w for w in [*made.left, *made.plan.misses] if w and (change or not gamesure.proven(w, made.plan, made.proof))))
    made.left = [w for w in left if not any(w != other and w in other for other in left)]
    return made


def message(made):
    """Only the actual playthrough can establish what worked."""
    plan = made.plan
    events = made.proof.get('seen', {})
    if not events.get('win'):
        return 'I could not verify a win.' + (f' Not in it: {gameseen.listed(made.left)}.' if made.left else '')
    done = 'I won, lost and tried again.' if events.get('lost') and events.get('retry') else 'I won.'
    wanted, new = made.wanted, ''
    if made.new:
        # done() reports the actual scene node. A different rule's event, or the writer's description, proves nothing.
        nodes = re.findall(r'(?m)^\[node name="([^"]+)" parent="Extras" ', made.files[plan['folder'] + '.tscn'])
        seen = made.proof['seen'].get('extra', {})
        for i, (wish, key) in enumerate(made.new):
            if any(w.certain and w.state == gameseen.NO and gameseen.same(wish, w.words) for w in wanted):
                continue
            if not seen.get(nodes[i]):
                wanted = [w for w in wanted if w.words != wish] + [gameseen.Want(wish, wish)]
                continue
            script = made.files[f'extra{i + 1}.gd']
            control = f' It checks the {key} key.' if key and re.search(rf'''\bpressed\(\s*["']{key}["']\s*\)''', script) else ''
            new += f' I saw a new rule run in the test.{control}'
    # The game knows best what it draws. What has the figure of something else is said, whoever thought it looked right
    near = [] if made.change else gamesure.unlike([w.words for w in made.wanted], plan, made.proof)
    # Seeing the ducks does not mean the missing rescue was done.
    more = [w for w in made.left if not any(x.certain and x.state == gameseen.NO and gameseen.same(w, x.words) for x in wanted)]
    missed = made.proof.get('no_pictures', False)
    told = gameseen.told(plan['title'], wanted, more, made.change, near, gameseen.played(plan, events))
    return f'{told} {done}{new}' + (' I couldn’t check the pictures.' if missed else '')


# ---- in Godot --------------------------------------------------------------------------------

def write(folder, files):
    folder.mkdir()
    for name, text in files.items():
        with (folder / name).open('x', encoding='utf-8', newline='\n') as out:
            out.write(text)


def player(line, root, check, seconds):
    """A private process tree, never the editor or the game he plays. None means the deadline expired."""
    check()
    end = time.monotonic() + seconds
    job = child = None
    try:
        if os.name == 'nt':
            import psutil
            import workers
            try:
                job = workers.bundle()
            except workers.win32job.error as exc:
                raise OSError('Cannot contain the test player') from exc
            # Suspend before the first instruction: even a launcher must not leave a child outside our job.
            launch = dict(creationflags=subprocess.CREATE_NO_WINDOW | 0x4)
        else:
            launch = dict(start_new_session=True)
        with (root / 'console.txt').open('wb') as log:
            child = subprocess.Popen(line, cwd=root, shell=False, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **launch)
        if job is not None:
            try:
                workers.win32job.AssignProcessToJobObject(job, int(child._handle))
                psutil.Process(child.pid).resume()
            except (workers.win32job.error, psutil.Error) as exc:
                raise OSError('Cannot start the test player') from exc
        while child.poll() is None:
            check()
            if time.monotonic() >= end:
                return None
            time.sleep(.05)
        return child.returncode
    finally:
        if job is not None:
            workers.end(job)
            job.Close()
            if child and child.poll() is None:  # including a failure to assign the suspended child
                child.kill()
        elif child:
            import signal
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if child:
            child.wait(timeout=2)


def play(exe, root, name, files, ways, check, *, photos=False):
    """Runs the test player on the files in a project of their own. The proof, or a dict that says what failed."""
    import playtest
    write(root / name, files)
    (root / 'project.godot').write_text(PROJECT, 'utf-8')
    (root / 'play.gd').write_bytes((gamelay.PLAY / 'play.gd').read_bytes())
    if ways:
        (root / 'ways.json').write_text(json.dumps(ways), 'utf-8')
    display = ['--disable-vsync', '--position', '-20000,-20000'] if photos else ['--headless']
    line = [exe, '--path', str(root), '--audio-driver', 'Dummy', '--fixed-fps', '60', *display, '--script', 'res://play.gd', '--', f'res://{name}/{name}.tscn', '260']
    try:
        code = player(line, root, check, 10 if photos else 40)
    except (OSError, subprocess.TimeoutExpired):
        return dict(failed='Godot stopped')
    check()
    if code is None:
        return dict(failed=SLOW)
    if code:
        return dict(failed='Godot stopped')
    # A graphics driver can repeat a warning for every frame. Never load an unbounded log.
    with (root / 'console.txt').open('rb') as log:
        text = log.read(1_000_001)
    if len(text) > 1_000_000:
        return dict(failed='there is no proof')
    proof = proof_of(root, playtest.godot_fault(text.decode('utf-8', 'replace').splitlines()))
    if photos and not proof.get('failed'):
        proof['failed'] = pictures(root, proof)
        if not proof['failed']:
            proof['sheet'] = gameseen.sheet(root, gameseen.chosen(proof))
    return proof


def proof_of(root, fault):
    if fault:
        return dict(failed='a script error: ' + fault[0][:160])
    try:
        return json.loads((root / 'proof.json').read_text('utf-8'))
    except (OSError, ValueError):
        return dict(failed='there is no proof')


def illustrate(made, trial):
    """Photograph only the final version. Never replace the full playthrough with a partial run."""
    for _ in range(2):
        try:
            preview = trial(made.files, made.plan, photos=True)
        except OSError:
            continue
        if preview.get('sheet'):
            for key in ('photos', 'taken', 'sheet'):
                made.proof[key] = preview.get(key)
            return
    made.proof['no_pictures'] = True


def own_uid(file, files):
    """The number that Godot lays beside each script of the game. Everything else that ends like it is his."""
    if file.suffix != '.uid' or file.stem not in files or not file.stem.endswith(('.gd', '.gdshader')) or file.is_symlink() or not file.is_file() or file.stat().st_size > 64:
        return False
    return bool(re.fullmatch(rb'uid://[a-z0-9]+\r?\n?', file.read_bytes()))


def same(path, files):
    """Is this folder still just what was put there?"""
    try:
        if path.is_symlink() or path.resolve() != path or {f.name for f in path.iterdir() if not own_uid(f, files)} != files.keys():
            return False
        return all(not (path / name).is_symlink() and (path / name).read_bytes() == text.encode() for name, text in files.items())
    except OSError:
        return False


def deliver(root, name, files, current, replace=None):
    """Puts the folder there in one move. replace: the files of the version it takes the place of; the old one goes to the returned folder."""
    with tempfile.TemporaryDirectory(prefix='.game-', dir=root) as temp:
        work = Path(temp) / name
        write(work, files)
        current()
        old = None

        def moved(a, b):
            # Godot or a virus scanner may be reading in there for a moment
            for wait in (.1, .3, .8, 2, 0):
                try:
                    return a.rename(b)
                except PermissionError:
                    if not wait:
                        raise
                    time.sleep(wait)
        if replace is not None:
            if not same(root / name, replace):
                raise pc.Trouble(f'{name} was changed since; I left it alone')
            old = Path(tempfile.mkdtemp(prefix='terppilot-game-')) / name
            shutil.copytree(root / name, old)
            moved(root / name, Path(temp) / 'old')
        elif os.path.lexists(root / name):
            raise pc.Trouble(f'{name} is already there; I left it alone')
        try:
            moved(work, root / name)
        except OSError:
            if replace is not None:
                moved(Path(temp) / 'old', root / name)
            raise
        return old


def swapped(host, path, files, old, again=lambda: None):
    """Undo for a change: the version before comes back, if this one is still as it was left."""
    def back():
        if not same(path, files):
            raise undo.Left(f'{path.name} was changed since, so it stays as it is')
        gone = path.with_name(f'.{path.name}-gone')
        path.rename(gone)
        if not same(gone, files):           # he saved something in there at this very moment
            gone.rename(path)
            raise undo.Left(f'{path.name} was changed since, so it stays as it is')
        shutil.copytree(old, path)
        shutil.rmtree(gone, ignore_errors=True)
        try:
            again()                         # the one he plays is the changed one: the one before comes up in its place
        except pc.Trouble:
            pass
    host.terppilot.past.add('files', f'{path.name} as it was before the change', back)


def build(owner, editor, step, window):
    host = owner.host
    if (not isinstance(step, Spoken) or host.terppilot.guest or host.by_phone or not host.order
            or reflex.smooth(host.goal) != step.text or not (host.order == host.goal or host.order.startswith(host.goal + ' user: '))):
        raise pc.Trouble('Ask directly with the Godot editor in front.')
    host.private()
    if task := getattr(host.terppilot, 'live_task', None):
        task.game_build = True
    root = editor.folder
    project = root / 'project.godot'
    if target(editor) != step.where or root.resolve() != root or not project.is_file() or project.is_symlink():
        raise pc.Trouble('Open a local project in Godot 4 first.')

    def check():
        if owner.halt or door.left():
            raise pc.Trouble('Stopped the build.')
        host.terppilot.check()

    def current():
        # The card named the project. While it is built he may look at something else: only the project has to stay open
        check()
        if not owner.still(editor) or privacy.names.shut(step.window) or root.resolve() != root or not project.is_file():
            raise pc.Trouble('Godot was closed or shows another project now, so I stopped. Open the project again and tell me once more.')

    silent = []

    def ask(text, picture=None):
        # Only his sentence, the form, and what the new game did in its test. No project contents, no earlier conversation.
        # A model that does not answer must not cost him a game that is built already: then there is no answer, and each part goes on without
        for again in (True, False):
            session = object()
            try:
                answer = host.brain('fast', whose=session).ask(text, before=check, **(dict(picture=picture) if picture else {}))['final']
                silent.clear()
                return answer
            except (pc.Trouble, letgo.Halt):
                raise
            except Exception:
                check()
                silent.append(text)
            finally:
                host.forget(session, finished=True)
        return ''

    current()
    order, before = host.goal, step.before
    form = gamewish.adjust(before[1], order) if before else gamewish.simple(order)
    wishes = []
    if form is not None:
        form['plain'] = True
    else:
        if privacy.secret(order):
            raise pc.Trouble('The request may contain private material. Nothing built.')
        host.say('I’ll plan it.')
        form = gameplan.read(ask(gameplan.change_prompt(before[1], order))) if before else gameplan.formed(order, ask)
        if before and not form:
            raise pc.Trouble('I did not understand that change, so the game stays as it is.')
        if not form:
            raise pc.Trouble('I got no answer from the model, so I built nothing. Try again in a moment.' if silent else 'I could not make out that game, and a different one is no use to you, so I built nothing. Tell me again who you play, what you do there and where it is.')
        order = gameplan.meant(form, order)
        full = gameplan.whole_order(before[1], order) if before else order
        wishes = wanting(order, gameplan.compile(form, full), ask)
        current()
    wanted = gameseen.changes(order) if before else gameseen.wants(order, form)
    full = gameplan.whole_order(form if form.get('plain') else before[1], order) if before else order
    form['said'] = full
    was = gameplan.compile(before[1], before[1].get('said') or '') if before else None
    plan = gameplan.compile(form, full)
    path = root / before[0] if before else None
    known = {}
    if before:
        plan['title'], plan['folder'] = gameplan.name(form.get('title'), before[0]), before[0]
        try:
            known = json.loads((path / FORM).read_text('utf-8'))['sums']
        except (OSError, ValueError, KeyError, TypeError):
            known = {}
        old = {n: (path / n).read_text('utf-8') for n in [*known, FORM] if (path / n).is_file() and not (path / n).is_symlink()}
        if not known or not same(path, old) or any(digest(old.get(n, '')) != s for n, s in known.items()):
            before = path = None                    # he worked on it himself: his version stays, the new one goes beside it
            plan['folder'] = gameplan.folder(plan['title'])
    if not before:
        plain, index = plan['folder'], 1
        while os.path.lexists(root / plan['folder']):
            index += 1
            plan['folder'] = f'{plain}{index}'
    name = plan['folder']
    show = editor.ready()
    # Short enough to be read: what he named, what kind of game it becomes, and what happens on his PC
    text = ('You want: ' if before else 'You named: ') * bool(wanted) + ('; '.join(w.words for w in wanted) + '. ' if wanted else '') + re.sub(r' \([^()]*\)', '', plan.facts[0]) + '. '
    if plan.misses:
        text += 'Not possible: ' + '; '.join(plan.misses) + '. '
    if wishes:
        text += ('I have no ready piece for: ' + '; '.join(wishes) + '. ' + ('I will try to write that as new code from a short list of allowed words, and tell you if it does not work. ' if plan['kind'] in (*gameplan.WALKS, 'shower') else 'It will be left out. '))
    text += (f'Changes the folder {name}; "undo that" brings the old one back. ' if before else f'New folder: {name}. ') + 'It is played in a copy of its own first. No other file and no project setting changes. Then I open its scene in this editor and start it.'
    if host.approve(f'{"Change" if before else "Build and test"} a game in {root}', text) is not True:
        raise pc.Declined('I left the project alone.')
    current()
    host.say('I’ll build it and play it through.')

    def trial(files, _plan, *, photos=False):
        current()
        behind(owner.games(editor))
        with tempfile.TemporaryDirectory(prefix='game-') as tmp:
            return play(editor.exe, Path(tmp), name, files, _plan['ways'], check, photos=photos)

    def fixed(form_, order_, seed=0):
        plan_ = gameplan.compile(form_, order_, seed)
        plan_['folder'] = name
        return plan_

    running = []

    def hand_over(made):
        """Lays the files into his project and starts them. True when the game runs."""
        illustrate(made, trial)
        files = dict(made.files)
        kept_form = {k: v for k, v in made.plan.form.items() if k not in ('asked', 'plain')}
        files[FORM] = json.dumps(dict(form=kept_form, sums={n: digest(t) for n, t in files.items()}), ensure_ascii=False, indent=1)
        current()
        kept = deliver(root, name, files, current, old if before else None)
        if not same(root / name, files):
            raise pc.Trouble('the saved game changed at once')
        if before:
            swapped(host, root / name, files, kept, lambda: name in playing(owner, editor) and started(owner, editor, f'res://{name}/{name}.tscn', editor.ready(), current))
        else:
            undo.made(host, root / name, f'the game {name}')
        try:
            current()
            return started(owner, editor, f'res://{name}/{name}.tscn', show, current)
        except pc.Trouble:
            check()
            return False

    made = craft(form, order, ask, trial, wishes=wishes, wanted=wanted, change=bool(before), check=check, compile_=fixed, was=was, full=full, first=lambda made: running.append(hand_over(made)))
    said = message(made) + f' It is in the folder {name} of your project' + (', and “undo that” brings the version before back.' if before else '.')
    return said + (' It is running now.' if running[0] else f' It did not start by itself. To play it, open {name}.tscn there and press F6.')


def started(owner, editor, path, helped, current):
    """Runs the new scene from his editor and brings it to the front. True when the window of the game is there and stays.

    A busy editor answers late, asks something, or did not see the new files yet. So each step may fail once, and at last the
    game is started beside the editor, with the same Godot and the same project."""
    was = set(owner.games(editor))
    new = lambda: set(owner.games(editor)) - was

    def tried(do):
        current()
        try:
            return do()
        except pc.Trouble:
            current()                       # stopped, or the project is gone: that ends it. Anything else does not

    def pressed():
        owner.open_local(editor, path, -1)
        if was:
            owner.keyed(editor, 'f8')
            owner.waited(lambda: not owner.games(editor), 4)
        owner.keyed(editor, 'f6')

    owner.end_apart(editor)
    if helped:
        tried(lambda: editor.ask('scan', 25, lambda: owner.halt))
        tried(lambda: editor.ask('open', still=lambda: owner.halt, path=path, fresh=True))
        for wait in (15, 25):
            tried(lambda: editor.ask('run', 12, lambda: owner.halt, scene=path, current=False, checked=False))
            if owner.waited(new, wait):
                break
    else:
        tried(pressed)
        owner.waited(new, 8)
    current()
    if not new():
        owner.apart(editor, path)
    return bool(owner.waited(new, 20)) and shown(owner, editor, new())


def shown(owner, editor, pids):
    """The game in front of everything, or the editor when the game plays inside of it."""
    import playtest
    alive = lambda: [p for p in owner.games(editor) if p in pids]
    owner.waited(lambda: playtest.windows_of(pids) or not alive(), 15)
    own = playtest.windows_of(pids)
    for window in (own or playtest.windows_of([editor.pid]))[:1]:
        owner.host.addons['system'].front(window)
    owner.waited(lambda: not alive(), 1.5)          # what falls over does so at once
    return bool(alive())


def behind(pids):
    """The game he plays meanwhile gives way to the test of the new one. On a PC without a graphics card it would take all there is."""
    import psutil
    for pid in pids:
        try:
            psutil.Process(pid).nice(getattr(psutil, 'BELOW_NORMAL_PRIORITY_CLASS', 10))
        except (psutil.Error, OSError):
            pass


def digest(text):
    import hashlib
    return hashlib.sha256(text.encode()).hexdigest()[:16]
