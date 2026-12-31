"""Is this a wish for a whole little game, or a change to the one that was just made? And the plain ones without any brain."""
import copy
import re

import enginewords
import gamelooks
import gameplan
import reflex

CALLS = r"hey|hi|hello|yo|oh|um|uh|alright|all right|right|cool|nice|great|perfect|chat|guys|folks|everyone|everybody|dude|bro|man|buddy|quick one|(?:lets )?go|here we go|next(?: up| one)?|first(?: up)?|then|for the stream|new (?:one|idea|game)|ok|okay|so"
START = re.compile(rf"^(?:(?:{CALLS}|please|just|now|actually|no|wait|instead|yeah|well|and|also|(?:can|could|would|will) you(?: please)?|lets|id (?:like|love)(?: you)?(?: to)?|i want(?: you)?(?: to)?|in godot(?: 4)?|in (?:this|my|the) (?:game|project)) )*"
                   r'(?:make|build|create|give(?: me)?|set up|put together|throw together|whip up|do|add|put in|put|drop in|design|start|have|i need|i want|id like|id love|turn this into|let me|a|an|(?:can|could) (?:we|i) (?:have|get)) ')
# What belongs to other parts, or is no wish of his own
OTHER = re.compile(r'^(?:please )?(?:do not|dont|don t|never|stop|cancel|undo|explain|how|what|why|open|show|run|play|find)\b|'
                   r'\b(?:upload|download|publish|email|e mail|website|web ?page|tutorial|export|import|script|node|exe|overwrite|replace the|git|commit|paste|says|said|told me)\b')
KIND = '|'.join(sorted({re.escape(k).replace(r'\-', ' ').replace(r'\ ', ' ').casefold() for k in [*gameplan.KINDS, *gameplan.ALSO] if k not in ('snake', 'pong', 'whack', 'quiz', 'maze', 'memory', 'racing', 'arcade', 'puzzle', '3D world', '3d', 'fishing', 'farming', 'rhythm', 'stacking', 'downhill', 'keep it up', 'runner', 'idle', 'shooter', 'cover the field', 'pipes', 'sorting', 'recipe order', 'dungeon', 'pinball', 'soccer', 'football', 'hockey')}, key=len, reverse=True))
GAME = re.compile(rf'\b(?:(?:mini ?|little |small )?games?|{KIND}|platform (?:level|stage)|(?:obstacle|jump) course|parkour|side ?scroll\w*|(?:brick|paddle|snake|maze|puzzle|quiz|racing|fishing|clicker) (?:game|level)|(?:penalty|soccer|football|hockey) (?:match|shoot ?out)|(?:arcade |space |top down )?shooter|3d (?:maze|world|platformer|racer))\b')
PART = re.compile(r'\b(?:(?:main|start|title|pause|settings|options|level select(?:ion)?|game over) (?:menu|screen)|(?:enemy|guard|monster|slime|bat|robot|ghost)s? (?:that|who|which) (?:\w+ )?(?:patrols?|walks?|chases?|paces?|flies|hops?|shoots?|moves?|guards?)|patrolling \w+|boss (?:that|fight|battle)|(?:collectible|spinning) \w+ (?:with|that)|dialogue box|(?:moving|crumbling|floating) platforms?|double jump|health bar)\b')
CHANGE = re.compile(r'^(?:(?:ok|okay|no|now|and|also|but|please|then|actually|wait|instead|(?:can|could|would) you(?: please)?|i want(?: you)?(?: to)?|lets|id like(?: to)?) )*(?:(?:make|add|give|change|turn|remove|take|put|set|let|have|get rid|drop|replace|swap|call|name|use|more|fewer|less|slow|speed|start|end|i need|i want|it (?:should|needs)|the \w+ (?:should|needs?|are|is)|he|she|the|(?:' + '|'.join(['two', 'three', 'four', 'five', 'six', r'\d+']) + r') (?:more )?(?:lives|hearts|levels))\b)')
EDITOR = re.compile(r'\b(?:this|that|selected|node|sprite|scene|camera|script|inspector|material|collision|property|instance|folder|file|input map)\b')
NUMBER = r'\d+|' + '|'.join([*enginewords.SMALL, *enginewords.TENS])


def plain(text):
    return ' '.join(reflex.plain(text).replace("'", '').replace('-', ' ').split())


# These are games only as what he wants made, not in "add a runner" or "a sprite for the racer"
SHORT = re.compile(r'(?:make|build|create|design|whip up|do|want|need|like|love|have|give(?: me)?|quick one|throw together|put together)(?: me)?(?: an?| another)?(?: (?!for\b|to\b|the\b|of\b|with\b|sprite\b)\w+){0,5}? (?:sims?|simulators?|puzzles?|runners?|racers?|arcade|rpg|roguelikes?)(?= (?:where|with|about|through|on|in|set|of|like|for)\b|$)')


def whole(text):
    """He asks for a game of its own."""
    words = plain(text)
    begin = START.match(words + ' ')
    # "The moving platform", "my pause menu": those are there already, in his own project
    if not begin or len(words) >= 600 or re.match(r'(?:the|my(?! own)|this|that|his|her|their|its|these|those|every|each|all)\b', words[begin.end():]):
        return False
    return bool(not OTHER.search(words) and (GAME.search(words) or PART.search(words) or SHORT.search(words)))


def change(text, form, playing=False):
    """He asks for something else in the game that was made last. playing: it runs in front of him, so it is what he talks about."""
    words = plain(text)
    if OTHER.search(words) or EDITOR.search(words) or not CHANGE.match(words + ' '):
        return False
    if playing:
        return True
    names = [form.get('title', ''), gameplan.table(form.get('hero')).get('name', ''), *(x.get('name', '') for x in gameplan.rows(form.get('things')) + gameplan.rows(form.get('upgrades')))]
    known = {gamelooks.stem(w) for n in names for w in re.findall(r'[a-z]{3,}', str(n).casefold())}
    common = (r'\b(?:jump\w*|faster|slower|speed|harder|easier|levels?|lives|life|hearts?|timer?|seconds|boss|enem(?:y|ies)|score|music|sounds?|hero|player|coins?|title|background|night|snow\w*|dark\w*|bigger|smaller|shoots?|weapon|'
              r'game|menu|checkpoints?|platforms?|powers?|shield|double|end|ending|story|theme|call it|call the|name it|' + '|'.join(gameplan.THEMES) + r')\b')
    return bool(re.search(common, words) or known & {gamelooks.stem(w) for w in words.split()})


# ---- without a brain -------------------------------------------------------------------------
SIMPLE = [(r'3d platformer(?: game)?', '3D platformer'), (r'3d maze(?: game)?', '3D maze'), (r'(?:2d )?platform(?:er|ing)?(?: game| level)?|jump(?:ing)? game|side ?scroll(?:er|ing game)', 'platformer'), (r'top down game', 'top-down'), (r'brick breaker(?: game)?|breakout(?: game)?', 'brick breaker'), (r'snake game|snake', 'snake'), (r'(?:cookie )?clicker(?: game)?', 'clicker'),
          (r'(?:top down )?maze(?: game)?', 'top-down maze'), (r'memory (?:card )?game', 'memory cards'), (r'match (?:three|3)(?: game)?', 'match three'), (r'racing game', 'racing'), (r'(?:endless |auto )?runner(?: game)?', 'auto runner'),
          (r'tower defen[cs]e(?: game)?', 'tower defence'), (r'pong(?: game)?', 'pong'), (r'tic tac toe(?: game)?', 'tic tac toe'), (r'connect four(?: game)?', 'connect four'), (r'space shooter(?: game)?', 'falling things'), (r'sokoban(?: game)?', 'push puzzle')]
REST = set('a an the with and that has have me little small simple tiny quick basic short new it in to collect for of some i can where you please'.split())


def simple(text):
    """The form for a wish in which every word is understood here, or None."""
    words = plain(text)
    start = START.match(words + ' ')
    if not start:
        return None
    left = words[start.end() - (1 if start.end() > len(words) else 0):].strip()
    kind = next((k for pattern, k in SIMPLE if re.search(rf'\b(?:{pattern})\b', left)), None)
    if not kind:
        return None
    form = dict(kind=kind, things=[], set={})
    for pattern, k in SIMPLE:
        if k == kind:
            left = re.sub(rf'\b(?:{pattern})\b', ' ', left, count=1)
    count = lambda m, default: enginewords.number(m) if m else default
    for key, unit in (('levels', 'levels?|stages?'), ('lives', 'lives|hearts?')):
        if m := re.search(rf'\b({NUMBER}) (?:{unit})\b', left):
            form['set'][key] = count(m[1], 1)
            left = left.replace(m[0], ' ', 1)
    if m := re.search(rf'\b(?:a )?(?:timer?(?: of)?|time limit(?: of)?)(?: ({NUMBER}) seconds)?\b', left):
        form['set']['timer'] = count(m[1], 60)
        left = left.replace(m[0], ' ', 1)
    for m in list(re.finditer(rf'\b(?:({NUMBER}) )?(coins?|gems?|stars?|keys?|apples?|diamonds?)\b', left)):
        what = gamelooks.stem(m[2])
        form['things'].append({'is': 'pickup', 'name': what, 'look': what, 'count': count(m[1], 8 if m[2].endswith('s') else 1)})
        left = left.replace(m[0], ' ', 1)
    if m := re.search(rf'\b(?:({NUMBER}|some|an|a) )?(enem(?:y|ies)|slimes?|bats?|ghosts?|robots?)(?: (?:that |which |who )?(?:patrols?|walks? back and forth))?\b', left):
        what = gamelooks.stem(m[2])
        form['things'].append({'is': 'enemy', 'name': what, 'look': what if what != 'enemy' else 'slime', 'count': count(m[1], 3) if m[1] not in (None, 'some', 'a', 'an') else 1 if m[1] in ('a', 'an') else 3})
        left = left.replace(m[0], ' ', 1)
    if re.search(r'\bspikes\b', left):
        form['things'].append({'is': 'hazard', 'name': 'spikes', 'look': 'spikes', 'count': 2})
        left = re.sub(r'\bspikes\b', ' ', left)
    if re.search(r'\b(?:a )?(?:main |start |title )?menu\b', left):
        left = re.sub(r'\b(?:a )?(?:main |start |title )?menu\b', ' ', left)
    if set(left.split()) - REST:
        return None
    if form['things'] and kind not in ('platformer', 'top-down', 'top-down maze', '3D platformer', '3D maze', 'auto runner', 'racing', 'falling things', 'snake'):
        return None
    things = {x['is'] for x in form['things']}
    if kind in ('platformer', 'top-down', '3D platformer', 'auto runner', 'top-down maze', '3D maze') and 'pickup' not in things:
        form['things'].append({'is': 'pickup', 'name': 'coin', 'look': 'coin', 'count': 6})
    if kind in ('platformer', 'top-down', '3D platformer') and 'enemy' not in things:
        form['things'].append({'is': 'enemy', 'name': 'slime', 'look': 'slime', 'count': 2, 'does': 'patrol'})
    form['title'] = {'platformer': 'Coin Hills', 'top-down': 'Coin Meadow', 'auto runner': 'Run Run Run'}.get(kind, kind.title())
    form['hero'] = {'name': 'fox' if kind == 'platformer' else 'explorer', 'look': 'fox' if kind == 'platformer' else 'person'}
    return form


def adjust(form, text):
    """Plain changes done here, one after the other: the new form, or None when a brain has to read it."""
    import gameseen
    new = form
    for part in gameseen.changes(text) or [None]:
        new = part and adjust_one(new, part.words)
        if not new:
            return None
    new['asked'] = [dict(words=text, by='set')]
    return new


def adjust_one(form, text):
    words = plain(text)
    words = re.sub(r'^(?:(?:ok|okay|no|now|and|also|but|please|then|actually|wait|can you|could you|would you|i want you to|i want|id like|lets) )+', '', words)
    words = re.sub(r'(?: (?:please|now|too|instead|a (?:bit|little)|much|way|in (?:the|my) game))+$', '', words)
    new = copy.deepcopy(form)
    s = new.setdefault('set', {}) if isinstance(new.get('set', {}), dict) else {}
    new['set'] = s
    things = new['things'] = gameplan.rows(new.get('things'))
    by = lambda key, part: s.__setitem__(key, round(gameplan.number(s.get(key), .5, 2, 1.0) * part, 2)) or new
    more = '(?:a (?:bit|little) |much |way |even |slightly )?'
    hero = gameplan.name(gameplan.table(new.get('hero')).get('name'), 'hero').casefold()
    who = rf'(?:the )?(?:{re.escape(hero)}|hero|player|character|him|her|me)(?: (?:run|walk|move|go))?'
    if re.fullmatch(rf'(?:make |let )?(?:(?:the|my|his|her) )?jumps? {more}(?:higher|bigger|stronger)|(?:make |let )?{who} jump {more}higher|(?:more|higher) jumps?|(?:make |let )?(?:the )?jumps? go higher', words):
        return by('jump', 1.35)
    if re.fullmatch(rf'(?:make )?(?:(?:the|my|his|her) )?jumps? {more}(?:lower|smaller|weaker)|(?:make |let )?{who} jump {more}lower', words):
        return by('jump', .78)
    if m := re.fullmatch(rf'(?:make |let )?{who} {more}(faster|slower)|(?:make )?(?:it|the game|everything) {more}(faster|slower)', words):
        return by('hero_speed', 1.25 if 'faster' in m[0] else .8)
    if m := re.fullmatch(rf'(?:make )?(?:the |all )?(?:enem(?:y|ies)|monsters?|bad guys) (?:move |walk |go )?{more}(faster|slower)', words):
        return by('enemy_speed', 1.35 if m[1] == 'faster' else .7)
    if m := re.fullmatch(rf'(?:(?:make )?(?:the |all (?:the )?)?(?P<a>\w+(?: \w+)??) (?:are |is |move |go )?(?:too )?(?P<b>faster|slower|fast|slow)|(?P<c>slow|speed) (?:the |all (?:the )?)?(?P<d>\w+(?: \w+)?) (?:down|up)|(?P<c2>slow|speed) (?:down|up) (?:the )?(?P<d2>\w+(?: \w+)?))', words):
        # One sort of them: "the bats are too fast", "slow the hedgehogs down"
        who, how = m['a'] or m['d'] or m['d2'], m['b'] or m['c'] or m['c2']
        part = .7 if how in ('slower', 'slow') and m['b'] != 'slow' or m['b'] == 'fast' else 1.35
        what = {gamelooks.stem(w) for w in who.split()}
        if what & {'enemy', 'monster', 'guy'}:
            return by('enemy_speed', part)
        for t in things:
            if what <= {gamelooks.stem(w) for w in str(t.get('name', '')).casefold().split()} and str(t.get('is')) in ('enemy', 'hazard', 'boss'):
                t['speed'] = round(gameplan.number(t.get('speed'), .4, 2.2, 1.0) * part, 2)
                return new
        return None
    if m := re.fullmatch(rf'(?:make |give |i want |set )?(?:it |me |us |that )?(?:have |to )?({NUMBER}|more|one more|another|fewer) (levels?|stages?|lives|life|hearts?)(?: instead)?', words):
        key, now = ('levels', gameplan.number(s.get('levels'), 1, 10, 1)) if m[2][0] in 'ls' and not m[2].startswith('li') else ('lives', gameplan.number(s.get('lives'), 1, 9, 3))
        s[key] = {'more': now + 2, 'one more': now + 1, 'another': now + 1, 'fewer': max(1, now - 1)}.get(m[1]) or enginewords.number(m[1])
        return new
    if m := re.fullmatch(rf'(?:(?:add|make|give (?:me|it)|put in|i want|there should be) )?(?:a |an |the )?(?:(second|third|fourth|fifth|({NUMBER}) more|new|next|extra|another|one more) levels?|level)', words):
        now = gameplan.number(s.get('levels'), 1, 10, 1)
        s['levels'] = {'second': max(2, now + (now > 1)), 'third': 3, 'fourth': 4, 'fifth': 5}.get(m[1]) or now + (enginewords.number(m[2]) if m[2] else 1)
        return new
    if m := re.fullmatch(r'(?:make|turn|change|swap|replace|switch) (?:the |my |all (?:the )?)?(\w+(?: \w+)??)(?: (?:into|to be|to|with|for|be))?(?: (?:an?|the|some))? (\w+(?: \w+)?)', words):
        # "Make the fox a cat": whoever it is, he keeps everything but his figure and his name
        old, called = {gamelooks.stem(w) for w in m[1].split()}, m[2]
        figure = gamelooks.known(called)
        rows = [r for r in [gameplan.table(new.get('hero')), *things] if old and old <= {gamelooks.stem(w) for w in str(r.get('name', '')).casefold().split()}]
        if not rows and m[1] in ('hero', 'player', 'character', 'main character'):
            rows = [gameplan.table(new.get('hero'))]
        linked = re.search(rf'\b(?:an?|into|to|with|for|be)(?: (?:an?|the|some))? {re.escape(called)}$', words)
        if figure and linked and len(rows) == 1 and figure != gamelooks.look(rows[0].get('look'), rows[0].get('name'))[0] and figure == gamelooks.known(called.split()[-1]) and called.split()[0] not in ('more', 'less', 'bigger', 'smaller', 'faster', 'slower', 'big', 'small'):
            was = str(rows[0].get('name', ''))
            rows[0].update(name=gamelooks.singular(called) if ' ' not in called else called, look=figure)
            # In his first sentence it is called by its new name from now on, or that sentence would bring the old one back
            new['said'] = re.sub(rf'(?i)\b{re.escape(gamelooks.singular(was.casefold().split()[-1]) if was else "hero")}s?\b', called, str(new.get('said') or ''))
            new['swapped'] = True
            rows[0].pop('color', None)
            if tint := gamelooks.color(called.split()[0], ''):
                rows[0]['color'] = tint
            return new
    if m := re.fullmatch(r'(?:make )?(?:it|the game|this) (?:is )?(?:too )?(?:a (?:bit|little|lot) |much |way )?(harder|easier|hard|easy|more difficult|less difficult|difficult)', words):
        harder = m[1] in ('harder', 'more difficult') or 'too easy' in words
        foes = [t for t in things if t.get('is') == 'enemy']
        if not foes:
            return None
        for t in foes:
            t['count'] = max(1, gameplan.number(t.get('count'), 1, 99, 2) + (1 if harder else -1))
        return by('enemy_speed', 1.25 if harder else .75)
    if re.fullmatch(r'(?:remove|get rid of|take (?:out|away)|drop|no) (?:the )?(?:timer?|clock|time limit)', words):
        s['timer'] = 0
        return new
    if m := re.fullmatch(rf'(?:add|give me|put in|set|make) (?:a |the )?(?:timer?|time limit|clock)(?: (?:of|to|with))?(?: ({NUMBER}) seconds)?', words):
        s['timer'] = enginewords.number(m[1]) if m[1] else 90
        return new
    if m := re.fullmatch(r'(?:add|put(?: in)?|i need|give (?:me|it)|i want|end with|let it end with) (?:a |an )?(?:(?:big|huge|giant|final|last|evil|scary) )*(?:(\w+) )?boss(?: fight| battle)?(?: at the (?:very )?end(?: of (?:it|the (?:game|last level)))?| in the last level| to the (?:game|end))?', words):
        if any(gameplan.near(t.get('is'), gameplan.ROLES) == 'boss' for t in things):
            return None
        look = gamelooks.known(m[1] or '') or 'devil'
        things.append({'is': 'boss', 'name': m[1] if m[1] and gamelooks.known(m[1]) else 'boss', 'look': look, 'health': 0})
        return new
    if m := re.fullmatch(rf'(?:make it|let it be|put it|set it|change (?:it|the (?:place|theme|background)) to|it should be)(?: (?:in|at|to|on))?(?: (?:the|a|an))? ?({"|".join(gameplan.THEMES)}|snowy|underwater|spooky|winter|jungle|beach|dark)(?: ?time)?(?: (?:theme|place|world|level))?', words):
        new['theme'] = dict(snowy='snow', winter='snow', underwater='sea', spooky='haunted', jungle='forest', beach='sea', dark='night').get(m[1], m[1])
        return new
    if m := re.fullmatch(rf'(?:add |put in |give me |i want |make it |make )?(?:the )?({NUMBER}|more|some more|a few more|fewer|less|a couple more)(?: of the)? ((?:\w+ )?\w+)', words):
        what = {gamelooks.stem(w) for w in m[2].split()} - {'more'}
        if what <= {'enemy', 'monster', 'guy', 'bad', 'baddy', 'obstacle', 'danger', 'trap'}:       # whatever hurts, if nothing is called just that
            foes = [t for t in things if t.get('is') == 'enemy'] or [t for t in things if t.get('is') == 'hazard']
            what = {gamelooks.stem(w) for w in str(foes[0].get('name', '')).casefold().split()} if foes else what
        for t in things:
            if what and what <= {gamelooks.stem(w) for w in str(t.get('name', '')).casefold().split()} | {{'enemy': 'enemy', 'pickup': 'pickup'}.get(str(t.get('is')), '')}:
                now = gameplan.number(t.get('count'), 1, 99, 6 if t.get('is') == 'pickup' else 2)
                t['count'] = {'fewer': max(1, now // 2), 'less': max(1, now // 2)}.get(m[1]) or (enginewords.number(m[1]) + (now if ' more ' in words else 0) if re.fullmatch(NUMBER, m[1]) else now + max(2, now // 2))
                return new
        return None
    if m := re.fullmatch(r'(?:remove|get rid of|take (?:out|away)|drop) (?:all )?(?:the )?(\w+(?: \w+)?)', words):
        what = {gamelooks.stem(w) for w in m[1].split()}
        rest = [t for t in things if not what & ({gamelooks.stem(w) for w in str(t.get('name', '')).casefold().split()} | {str(t.get('is'))})]
        if len(rest) < len(things):
            new['things'] = rest
            return new
        return None
    if m := re.match(r'^(?:call|name) (?:it|the game) (.{2,28})$', words):
        said = re.search(r'(?i)\b(?:call|name) (?:it|the game) (.+?)[.!]*$', text.strip())
        new['title'] = gameplan.name(said[1] if said else m[1])
        return new
    return None
