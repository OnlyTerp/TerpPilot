"""Is everything he named in the game, and does it do what he said?

His sentence is cut into the things he named before anything is built. After the test run a second reader gets only that
sentence, a log of what the running game did, and four pictures. It never hears what was planned. "Yes" counts only with a
line of the log or a picture behind it, and writing on the screen is no proof of anything.
"""
import base64
import io
import json
import re
from dataclasses import dataclass

import gamelooks
import gameplan
import gamesure

YES, NO, OPEN = 'yes', 'no', 'open'


@dataclass
class Want:
    words: str              # letter by letter from his sentence
    name: str               # what to call it when he is told
    state: str = OPEN
    proof: str = ''         # the second or the picture that shows it
    shaky: bool = False     # the reader said yes, and in the same breath that something of it is not there
    certain: bool = False   # established locally, never by the picture reader


# ---- his sentence, cut -------------------------------------------------------------------------

LEAD = re.compile(r"^(?:(?:and|with|where|that|which|who|then|also|plus|but|while|so|as|has|have|having|includes?|including|featuring|there (?:is|are)|i want|i'd like|i would like|a|an|the|some|my|your|its|his|her|their|it|you|i|we|can|to|in|on|at|of|for|by|is|are|be|please|every|each|all|any)\b[\s,]*)+", re.I)
TAIL = re.compile(r'(?:[\s,.;:!?]|\b(?:and|with|where|that|which|then|a|an|the|to|in|on|of|for|by|as|while|so|you|it)\b)+$', re.I)
ASKING = re.compile(r"^\W*(?:(?:hey|hi|hello|yo|oh|um|uh|alright|right|cool|nice|great|perfect|chat|guys|folks|everyone|dude|bro|quick one|let'?s go|next(?: up| one)?|first(?: up)?|then|ok|okay|so|please|well|and)\W+)*(?:(?:can|could|would|will) you\b|make\b|build\b|create\b|design\b|give\b|whip\b|put together\b|let's\b|lets\b|let us\b|i'd (?:like|love)\b|i (?:want|need|would like)\b|do\b|start\b)?(?:\W+(?:please|me|us|to|make|build|create|do|have|play|whip|up|put|together|design|just|quickly|a|an|see)\b)*", re.I)
FRAME = re.compile(r'^\W*(?:an?\W+|the\W+)?', re.I)
DEED = re.compile(r'^(?:(?:collect|avoid|dodg|grab|gather|catch|find|reach|get|watch|pick|tak|buy|unlock|hir)(?:e|s|es|ing)?(?: (?:up|out for))?|dodges)\s+(?:(?:a|an|the|some|his|her|their|my|every|each|all)\s+)?', re.I)
JOIN = re.compile(r'^\W*(?:(?:where|about|with|in which|that|for|set in|of)\b\W*)+', re.I)
SORT = re.compile(r'\b(?:(?:3d|2d|3-d|2-d|three-dimensional|top-?down|side-?scroll\w*|first-?person|third-?person|arcade|puzzle|clicker|platform(?:er|ing)?|racing|race|jumping|hopping|running|collecting|bouncing|scrolling|scroller|logic|memory|maze|dungeon|adventure|exploration|obstacle|shooter|shooting|shoot-?em-?up|action|casual|idle|cookie|breakout|frogger|tetris|snake|farming|sim|simulator|simulation|runner|crawler|course|matching|sliding|block|flight|space|'
                  r'style|lite|like|clone|type|ish|kind|little|small|tiny|simple|quick|cozy|cosy|short|cute|fun|mini|relaxing|quick|sims?|rpg|game|games|level|levels)[\s-]*)+', re.I)
VAGUE = set('one ones way ways time times thing things bit lot lots little small tiny big simple fun cute nice cool short quick new whole over over again nearby around away back along together everything something them add adding include including featuring re youre'.split())


def spans(order, form):
    """What the form lists as asked for, as places in his sentence. What is not in it letter by letter is no word of his."""
    low, out = order.casefold(), []
    for row in gameplan.rows(form.get('asked')):
        words = ' '.join(str(row.get('words') or '').split()).strip(' .,;:!?"').casefold()
        if len(words) < 3:
            continue
        m = re.search(r'(?<!\w)' + r'\W+'.join(map(re.escape, re.findall(r"[\w'’-]+", words))) + r'(?!\w)', low)
        if m and not any(a < m.end() and m.start() < b for a, b, _ in out):
            out.append((*m.span(), ' '.join(str(row.get('name') or '').split())))
    return sorted(out)


def wants(order, form):
    """Everything he named, from the first word to the last. What the form passed over becomes a want of its own."""
    order = ' '.join(order.split())
    taken = spans(order, form)
    begin = ASKING.match(order).end()
    begin += FRAME.match(order[begin:]).end()
    sort = SORT.match(order[begin:])
    if sort and (JOIN.match(order[begin + sort.end():]) or begin + sort.end() >= len(order.rstrip(' .!?'))):
        begin += sort.end()                     # "a little platformer where ...": the sort of game is no thing in it
    taken = [(max(a, begin), b, n) for a, b, n in taken if b > begin]
    out = []
    # The stretches between: the parts of a sentence that no entry of the form covers
    edges, at = [], begin
    for a, b, _ in taken:
        if a > at:
            edges.append((at, a))
        at = max(at, b)
    edges.append((at, len(order)))
    for a, b in edges:
        for m in re.finditer(r'(?:[^,.;:!?]|(?<=\d)[.,](?=\d))+', order[a:b]):
            for part in re.finditer(r'.+?(?=\s(?:and|with|where|while|plus)\s|$)', m[0]):
                cut = TAIL.sub('', part[0])
                lead = LEAD.match(cut.lstrip())
                cut = cut.lstrip()[lead.end():] if lead else cut.lstrip()
                left = [w for w in re.findall(r"[a-z0-9'’-]+", cut.casefold()) if w not in gameplan.FILLER and w.replace("'", '').replace('’', '') not in VAGUE and not SORT.fullmatch(w)]
                if left and cut:
                    start = order.find(cut, a + m.start())
                    near = next((i for i, t in enumerate(taken) if start >= 0 and (0 <= t[0] - (start + len(cut)) <= 1 or 0 <= start - t[1] <= 1) and len(left) < 3), None)
                    if near is not None:            # "floating" before "lily pads" belongs to them
                        t = taken[near]
                        taken[near] = min(t[0], start), max(t[1], start + len(cut)), t[2]
                    elif start >= 0:
                        out.append((start, start + len(cut), ''))
    done = []
    for a, b, called in sorted([*taken, *out]):
        words = TAIL.sub('', order[a:b])
        words = JOIN.sub('', words) if a == begin else words.strip()
        if words and not SORT.fullmatch(FRAME.sub('', words)):
            done.append(Want(words, short(words, called)))
    return done


def changes(order):
    """The same for a change to a game that is there: each thing he wants done is one."""
    text = re.sub(r"^\W*(?:(?:hey|ok|okay|so|please|now|well|and|also|(?:can|could|would|will) you|i want you to|let's|lets)\b\W*)+", '', ' '.join(order.split()), flags=re.I).rstrip(' .!?')
    parts = re.split(r'\s*(?:,|\band\b|\bthen\b)+\s*(?:(?:also|then)\s+)?(?=(?:make|add|give|change|turn|remove|take|put|set|let|have|get rid|drop|replace|swap|call|name|use)\b)', text, flags=re.I)
    return [Want(p, p[:1].casefold() + p[1:]) for p in parts if p]


def short(words, called=''):
    """One to four of his words that name it."""
    if called and len(called.split()) < 5 and called.casefold() in words.casefold():
        at = words.casefold().find(called.casefold())
        return words[at:at + len(called)]
    text = LEAD.sub('', words)
    text = DEED.sub('', text) or text
    return text if len(text.split()) < 7 else TAIL.sub('', ' '.join(text.split()[:9]))


# ---- what the running game did ---------------------------------------------------------------

POWER = dict(heal='one heart more', shield='a shield that takes the next hit', fast='the hero was faster for some seconds', high='the hero jumped higher for some seconds', jump='from then on the hero could jump twice', big='the hero was bigger for some seconds', small='the hero was smaller for some seconds',
             time='eight seconds more on the clock', star='nothing could hurt the hero for six seconds', triple='three shots at once for some seconds', wide='the paddle was wider for some seconds', key='a key')
TAKE = dict(shower='the hero caught {w}, and it was counted', cards='a pair was found, two times {w}: both cards stayed open', snake='the snake ate {w} and got one longer', cross='the hero got to {w} or picked it up on the way, for points', drop='a full row disappeared', echo='the player repeated the row of lights rightly', stack='a slab landed on the tower, which got one higher',
            quiz='a question was answered rightly', farm='{w} was harvested or sold, for gold', sort='{w} was put where it belongs', fishing='{w} was pulled out of the water', kick='the hero shot a goal, and it stood on the scoreboard', beat='a note was hit in time', flap='the hero flew through a gap or took {w} in it', four='a round was won', paddle='the ball was kept up or a point was won', crates='the hero took {w}')
SAID = dict(flee='{w} ran away from the hero when he came near', bump='{w} and the hero bumped into each other, and both lost a moment', ride='the hero landed on a floating {w} and was carried along by it', unlocked='with {w} the last key was there, and the lock opened', door='the hero went through the door that had been locked until then', start='the level began', beat='the hero beat {w}', hurt='{w} hurt the hero: one heart less', shielded='the shield took the hit of {w}', fire='the hero shot', talk='{w} began to talk', talked='the talk was over', buy='{w} was bought and paid for', post='the hero reached {w}: after a fall he goes on from there', cover='the hero went over {w}, and it was cleared away', row='a whole row was cleared',
            gate='the hero drove through {w}, a checkpoint, in the right order, and it was counted', lap='a lap was done, the next one began', spin='{w} made the hero spin and lose speed', jump='the hero jumped', double='the hero jumped a second time in the air', glide='the hero glided slowly down', dash='the hero dashed ahead', wind='the air of {w} carried the hero up', shoot='{w} shot at the hero', swoop='{w} came down from high above, dived at the hero and went up again', away='the hero got away from {w}, who had run after him', chase='{w} saw the hero and ran after him',
            wake='{w} woke up', asleep='{w} fell asleep', roam='{w} turned into a new direction of its own, at random', bounced='{w} ran against a wall and bounced off', struck='{w} was hit and lost some of its health', angry='{w} got angry at half health: faster, with more shots', boss='the boss {w} came', wave='a new wave of enemies came', chore='the job at {w} was done with the key E, and it was counted', sell='the goods were sold at {w} for gold',
            cast='the line was thrown into the water', bite='a fish bit', hook='the fish was hooked', reel='the fish was reeled in', hidden='the hero was in {w}, and no enemy saw him there', shutter='the hero went through a door that opens and shuts by itself', lift='the hero rode on a platform that goes up and down', swing='the hero jumped onto a swing that hangs from two ropes and rode on it to and fro over the gap', slide='the hero rode on a platform that goes from side to side', crumble='a platform crumbled under the hero', ice='the hero slid on ice', spring='a bouncy platform threw the hero high up',
            combo='quick hits in a row counted double and more', faster='everything got faster', night='it became night', refill='the gauge "{w}" was filled up again', clicked='the button "{b}" on the screen was clicked with the mouse', hint='the hint showed the way or the next step', heal='a heart came back', lose='all hearts or the time were gone', lost='the game showed that it was lost', retry='"Try again" began the level anew', win='the game was won', again='"Play again" began from the first level', level='a level was finished', kept='after closing and opening the game the saved ones (the list of the best scores on the title screen, best times, open levels) were still there',
            screen='the page {w} of the title screen was opened and closed again', chosen='on the page of levels, {w} was clicked, and that level began', pause='the game was paused and went on', tide='{w} had come an eighth of its way further', ghost='a see-through copy of the hero ran the best way so far again, beside the hero ({w} seconds)', best='a new best time was saved with its way: {w} seconds', pal='{w} had come along beside the hero for a good while', fetched='{w} fetched a thing and gave it to the hero', fought='{w} hit an enemy',
            town='one more {w} house (or the like) stood there', visitor='{w} came by, bought and paid', prestige='prestige: the shop began again and everything counts double', click='it was clicked, and that earned something', unlock='{w} was unlocked in the shop', grow='{w} on the screen grew by another step (it is drawn bigger than before), and a badge lit up', undo='Z took back the last move', push='the hero pushed one, and it moved', move='one step or slide was made', place='{w} got to its place', solved='the puzzle was solved', turn='a piece was turned',
            flip='a card was turned over', wrong='a mistake was made', shuffle='the board was shuffled: the same pieces in new places', opened='everything needed for it was collected or done now, and that opened {w}: it was shut and grey before, now it has its colour and glows', hatched='a little {w}, a pet, hatched from it and stayed on the screen from then on', newplace='a new place was unlocked, and the whole background changed: now it is {w}', bonus='{w} came floating by over the screen', caught='{w} was clicked in time and gave a big bonus', reach='the hero got to {w}, it was open, and that was the end of the level', offroad='the hero left the road, and beside it he was slower', jet='the jetpack was used: the hero rose into the air with a flame as long as the key was held', pulled='the magnet pulled {w} through the air to the hero', beam='the beam of light of {w} pointed ahead in the dark and showed what is there', leap='the hero jumped over {w} and landed on the other side without touching it', found='{w} was hidden and could not be seen; now the hero came near and it showed itself', hopped='the hero hopped: he goes up and comes down again with each step', cheer='{w}, who sits beside the board, jumped up and cheered "Hooray!"', pile='the heap of {w} on the screen got higher', join='two equal tiles joined into the double', swap='two neighbours changed places', match='three or more alike in a row burst', chain='a combo chain: falling pieces burst as well, chain number {w}, and the points counted {w} times', bomb='four alike cleared a whole row', perfect='exactly right', order='an order of the recipe card was finished, a new one came', bounce='the ball bounced off the paddle', flip_='a flipper moved', launch='the ball was shot up',
            dribble='the hero ran with the ball at his feet', kick='the hero shot the ball', steal='{w} took the ball away from the hero', saved='{w} stopped a shot',
            bumper='the ball hit {w}: it lit up and gave points', plant='{w} was planted', water='a bed was watered', ripe='{w} had grown ripe', pick='{w} was picked', scare='the hero scared {w} away', eaten='{w} ate one of the crop', build='{w} was built', stronger='a tower was made stronger', hop='the hero hopped one lane', flap='the hero flapped', land='a shape landed', put='a piece was put down', extra='the rule written for this game ({w}) did its thing', hit='something fell on {w}, which costs a heart')
DULL = {'rule', 'stars', 'told', 'tick', 'room'}
VIEWS = {'trail': 'seen from the side', 'field': 'seen from above', 'other': 'the whole game on one screen'}
SHOW_FIRST = ('hatched', 'bonus', 'newplace', 'jet', 'beam', 'ghost', 'tide', 'town', 'fought', 'fetched', 'pal', 'extra', 'boss', 'angry', 'wave', 'swoop', 'chore', 'sell', 'wind', 'visitor', 'prestige', 'bite')


def quoted(who):
    return f'"{who}"' if who else 'something'


def drawn(look, tint):
    look = {'person': 'a person', 'hoop': 'a ring', 'hole': 'a dark puddle or hole'}.get(look, look)
    return f'drawn as {look}{f" ({tint})" if tint else ""}'


def moves(c, role, does=''):
    wide, high, steps, turns = (c.get(k, 0) for k in ('wide', 'high', 'steps', 'turns'))
    if does == 'roll' and steps > 2:
        return f'rolls to and fro over the ground and turns over and over, {max(wide, high)} wide (the hero is 40)'
    if role == 'pal':
        return 'goes wherever the hero goes'
    if steps < 3:
        return 'stays in its place'
    if c.get('after', 0) > .5 * steps:
        return 'comes after the hero'
    if high > 250 and wide < high:
        return 'comes down from above again and again'
    way = 'goes to and fro from side to side' if high < 14 else 'goes up and down' if wide < 14 else 'moves about in all directions' if wide > 30 and high > 40 else 'goes to and fro, up and down a little'
    return f'{way}, {max(wide, high)} wide (the hero is 40), and turned {turns} times'


def log(plan, proof):
    """(numbered lines, lines that are only writing, the pictures to show). Everything from the running game."""
    seen, course = proof.get('seen') or {}, proof.get('course') or {}
    walks = plan['kind'] in gameplan.WALKS
    hero = plan['hero']
    here = [('3D, seen from behind the hero' if plan['view'] == '3d' else '3D, through the eyes of the hero' if plan['view'] == 'first' else VIEWS.get(plan['kind'], VIEWS['other'])) + f'; the background is a {dict(neon="dark city with tall buildings and neon lights").get(plan["theme"], plan["theme"])}; {gameplan.some(plan["levels"], "level")}']
    here.append(f'the hero {quoted(hero["name"])}, {drawn(hero["look"], hero["tint"])}' + (f', {dict(holds="holds", wears="wears", rides="rides on", inside="sits inside")[hero["with"]["how"]]} {quoted(hero["with"]["name"])}, {drawn(hero["with"]["look"], hero["with"]["tint"])}' if hero.get('with') else ''))
    if walks:
        for key, c in (proof.get('cast') or {}).items():
            role, name, look, tint = key.split('|')
            if role == 'gate':
                here.append(f'{c["many"]} checkpoints on the track (rings), to drive through in their order; the last is the finish line')
                continue
            use = dict(pickup='to pick up', foe='an enemy: touching it costs a heart' if any(t['name'] == name and t['does'] != 'lap' for t in plan['things']) or plan['waves'] else 'a rival', hazard='a danger: touching it costs a heart' if plan['shape'] != 'track' else 'on the track', boss='a big enemy at the end of the last level with a bar for its health, and the way out opens only when it is beaten', friend='somebody to talk to with E', shop='a shop, E buys', post='stands beside the way', hide='to hide in', zone='rising air', patch='lies all over the ground',
                       chore=f'something to do beside it with E: "{next((t["verb"] for t in plan["things"] if t["name"] == name and t.get("verb")), "use")}"', stall='E sells there', goal='it stands at the end of the level as the thing to get to; it opens when all is done, and reaching it ends the level', pal='a companion').get(role, role)
            here.append(f'{c["many"]} x {quoted(name)}, {drawn(look, tint)}: {use}; {moves(c, role, next((t["does"] for t in plan["things"] if t["name"] == name), ""))}')
    else:
        here += gameplan.onscreen(plan)
        here += [f'{quoted(p["name"])} is {drawn(p["look"], p.get("tint", ""))}' for p in figures(plan.parts)]
    here += [f for f in plan.facts[2:] if f not in plan.loose and f not in here and not re.match(r'(?:keys: |it begins with typed|when |nice sounds|title screen|the ending: |the \S+(?: \S+)* (?:holds|wears|rides on|is inside) )', f)]
    for f, what in gameplan.late(plan).items():
        if f in here and not (what in seen if isinstance(what, str) else what(course)):
            here[here.index(f)] = f + ' (this did not happen yet when the test run ended)'
    here.append(gameplan.keys(plan))
    rules = {f'{r["when"]} {r["then"]}': r for r in plan['rules']}
    first = {}
    for t, what, who in proof.get('diary') or []:
        first.setdefault((what, who), []).append(t)
    came = []
    for (what, who), times in first.items():
        many = (seen.get(what) or {}).get(who, len(times))
        if what == 'rule' and (r := rules.get(who)):
            when = next(k for k, v in gameplan.WHEN.items() if v == r['when'])
            then = dict(say='a text was shown', sound=f'a sound was played, made like {r.get("sound")}, called {quoted(r.get("name"))}', cost=f'{r["amount"]:g} points were taken away', points=f'{r["amount"]:g} points were given', hurry='the game got faster').get(r['then'], next(k for k, v in gameplan.THEN.items() if v == r['then']))
            text = f'right after "{when}"' + (f' {r["seconds"]} seconds' if r['when'] == 'every' else '') + f': {then}'
        elif what in DULL:
            continue
        elif what == 'lose' and who == 'time':
            text = 'the time ran out: the clock was at 0, and the level was lost'
        elif what == 'faster':
            text = f'{who} were reached, and from then on everything is faster than before' if who else f'another {plan["options"].get("hurry", 20)} seconds of play were over, and from then on everything is faster than before'
        elif what == 'power':
            text = 'a power was picked up: ' + POWER.get(who, who)
        elif what == 'take':
            text = TAKE.get(plan['kind'], 'the hero picked up {w}').format(w=quoted(who))
        else:
            text = SAID.get(what, what.replace('_', ' ') + ' {w}').format(w=quoted(who), b=who)
            if what == 'slide' and plan.get('raft'):
                text = f'the hero rode on {quoted(plan["raft"]["name"])}, drawn as {plan["raft"]["look"]}, that moves from side to side in the air'
            if what == 'shoot' and who:
                text += ' (so it shoots)'
        came.append((times[0], text + (f' ({many} times in all{", also at " + ", ".join(f"{t:g} s" for t in times[1:3]) if len(times) > 1 else ""})' if many > 1 else '')))
    if (last := proof.get('ending')) and 'win' in seen:
        came.append((next((t for t, what, _ in proof.get('diary') or [] if what == 'win'), 0), f'when it was won: a giant picture {drawn(last.get("look"), last.get("tint"))} came up at the end'))
    came.sort(key=lambda c: c[0])
    numbers = []
    said = lambda key: course.get(key) or [0, 0, 0, 0]
    if said('score')[2]:
        numbers.append(f'the score at the top began at 0 and went up to {said("score")[2]:g}' + (', and it also went down' if any(r['then'] == 'cost' for r in plan['rules']) else ''))
    if plan['options'].get('watch') and said('watch')[2]:
        numbers.append(f'the clock at the top ("Time") counted up from 0 since the first key or click, and stopped by itself in the moment when the game was won; the longest time it showed was {said("watch")[2]:.1f} seconds')
    if 'clock' in course:
        numbers.append(f'the clock at the top counted down from {said("clock")[2]:.0f} seconds')
    if said('tempo')[2] > 1.05 * max(.1, said('tempo')[0]):
        numbers.append(f'the game ran {said("tempo")[2] / said("tempo")[0]:.2f} times as fast at the end as at the beginning')
    if said('dark')[2] > .1:
        numbers.append(f'how dark it was: {said("dark")[0]:.1f} at first, up to {said("dark")[2]:.1f} (1 is black)')
    if plan['options'].get('gauge'):
        numbers.append(f'the gauge {quoted(plan["options"]["gauge"]["name"])} at the top ran down from full to {100 * said("gauge")[1]:.0f} percent by itself')
    if plan['options'].get('fog'):
        numbers.append(f'how thick the fog was: {said("fog")[0]:.1f} at first, {said("fog")[1]:.1f} at the thinnest')
    if walks and said('speed')[2] > 5:
        numbers.append(f'the hero was at most {said("speed")[2]:.0f} fast (usual: 215 to 250)' + (f' and got up to {said("height")[2]:.0f} above the ground in a jump (usual: 75)' if said('height')[2] > 20 else ''))
    if said('size')[2] > 1.1 * max(1, said('size')[0]):
        numbers.append(f'the hero grew to {said("size")[2] / said("size")[0]:.1f} times his size')
    if rise := plan['options'].get('rise'):
        a, b = said('rise')[1], said('rise')[2]
        numbers.append(f'{quoted(rise["name"])}, {rise["tint"]}: ' + (f'it moved by {b - a:.0f} in the run (the hero is 40)' if rise['way'] != 'full' else f'it filled the place up to {100 * b:.0f} percent'))
    if plan.get('rooms'):
        numbers.append(f'the hero walked through {len(seen.get("room") or ())} different rooms of the {plan["rooms"]}')
    if 'homes' in course and plan.parts.get('town'):
        numbers.append(f'{quoted(plan.parts["town"]["name"])}: {said("homes")[0]:.0f} of them stood there at first, {said("homes")[2]:.0f} at the end')
    if said('a second')[2]:
        numbers.append(f'what comes in by itself: 0 a second at first, {said("a second")[2]:g} a second at the end')
    numbers += [f'the counter at the top went from "{a}" to "{b}"' for a, b in (proof.get('shown') or {}).values() if a != b]
    noise = proof.get('sounds') or {}
    if noise:
        numbers.append('sounds that were played: ' + ', '.join(f'{k} {gameplan.some(v, "time")}' for k, v in sorted(noise.items(), key=lambda x: -x[1])[:9]) + ('; music all the time: ' + dict(piano='a soft piano', calm='calm and quiet').get(proof.get('music'), str(proof.get('music'))) if proof.get('music') not in (None, 'none') else '; no music'))
    for effect in [e for e in (proof.get('facts') or {}).get('effects', []) if e][:3]:
        numbers.append('within a second after the rule written for this game did its thing: ' + ', '.join(f'{k} went from {a} to {b}' for k, (a, b) in effect.items() if k != 'notice'))
    lines = ['WHAT STANDS THERE', *here, 'WHAT HAPPENED', *[f'{t:g} s: {text}' for t, text in came], 'NUMBERS', *numbers]
    talk = [f'on the screen at {t:g} s: {gameplan.line(text, 80)}' for t, text in (proof.get('texts') or [])[:14]]
    if plan['options'].get('story'):
        talk.append(f'at the beginning: {gameplan.line(plan["options"]["story"], 160)}')
    talk += [f'{t["name"]} says: {gameplan.line(t.get("says"), 100)}' for t in plan['things'] if t['role'] == 'friend']
    talk += [f'when it is won: {gameplan.line(plan["options"]["ending"]["text"], 80)}'] if plan['options'].get('ending') else []
    return lines, talk, chosen(proof)


def figures(parts):
    """The named figures of a game on one screen."""
    out = []
    for value in parts.values():
        for row in [value] if isinstance(value, dict) else value if isinstance(value, list) else []:
            if isinstance(row, dict) and row.get('name') and row.get('look'):
                out.append(row)
    return out


def chosen(proof, most=4):
    """Four pictures that show the most: the beginning, what only some games have, and something later."""
    taken = proof.get('taken') or {n: i for i, n in enumerate(proof.get('photos') or [])}
    play = [n for n in taken if n not in ('title', 'settings', 'pause', 'lost', 'won', 'story', 'credits', 'problem', 'level2', 'start', 'levels', 'scores')]
    special = [n for n in SHOW_FIRST if n in taken][:2]
    special += ['won'] if proof.get('ending') and 'won' in taken else ['scores'] if 'scores' in taken else []
    rest = [n for n in play if n not in special]
    pick = [n for n in ['start'] if n in taken] + special
    while rest and len(pick) < most:
        pick.append(rest.pop(-1 if len(pick) % 2 else len(rest) // 2))
    return sorted(pick, key=lambda n: taken[n])


def sheet(root, names):
    """The four of them as one picture, base64 PNG, with a letter each."""
    from PIL import Image, ImageDraw
    try:
        whole = Image.new('RGB', (1200, 27 * 2 + 675), '#10131f')
        pen = ImageDraw.Draw(whole)
        for i, name in enumerate(names[:4]):
            with Image.open(root / f'{name}.png') as shot:
                at = 600 * (i % 2), 364 * (i // 2)
                whole.paste(shot.convert('RGB').resize((596, 335), Image.LANCZOS), (at[0] + 2, at[1] + 25))
                pen.text((at[0] + 8, at[1] + 6), f'PICTURE {"ABCD"[i]}', fill='white')
        out = io.BytesIO()
        whole.save(out, 'PNG')
        return base64.b64encode(out.getvalue()).decode('ascii')
    except OSError:
        return None


# ---- the second reader -----------------------------------------------------------------------

AGAIN = """
Somebody looked already and did not find these. He may have overlooked them, or they are really missing. Look again with fresh eyes, fairly in both directions: a thing that stands there under another name or drawn a little differently is there; a thing that nobody can see and no line mentions is not."""


def prompt(order, wanted, plan, proof, pictures=True, change=False, second='', before=()):
    lines, talk, names = log(plan, proof)
    taken = proof.get('taken') or {}
    n, text = 0, []
    for row in lines:
        if row.isupper():
            text.append(row)
        else:
            n += 1
            text.append(f'{n}. {row}')
    shots = '; '.join(f'{"ABCD"[i]} at {taken[x]:g} s' if x in taken else 'ABCD'[i] for i, x in enumerate(names))
    return f'''{"A person had a small game already and asked for this change to it" if change else "A person asked for a small game"}: {json.dumps(order, ensure_ascii=False)}
Somebody {"changed the" if change else "built a"} game and a test program played it with keys and mouse. You see the log of that play{" and four pictures of it" if pictures else ""}, not what was promised. Find out for each thing the person named whether it is really in the game and does what the person said.
How to read the log: it is complete, so what it does not mention did not happen. Names in "quotes" were given by the builder and prove nothing: a "tide" that stays in its place is no tide, a "checkpoint" that is only picked up is no checkpoint, a "ghost" that is an enemy is not the ghost of a best time, a "boss" that is an ordinary enemy like the others is no boss (a boss has a bar for its health and takes several hits). A thing with a purpose of its own (a teleporter, a magnet, a ladder, a trampoline, a shield, cracks that open) has to do in the log what such a thing is for: a teleporter that is only picked up or pushed about is no teleporter. Look at what it is drawn as and what it did.
{chr(10).join(text)}
ONLY WRITTEN ON THE SCREEN (never a proof: writing does nothing)
{chr(10).join(f"T{i}. {row}" for i, row in enumerate(talk, 1)) or "nothing"}
{"The pictures: " + shots if pictures else ""}
{"WHAT WAS DIFFERENT BEFORE THE CHANGE (it is not like that any more):" + chr(10) + chr(10).join("- " + b for b in before) if before else ""}

What the person {"wanted done" if change else "named"}:
{chr(10).join(f"{i}. {w.words}" for i, w in enumerate(wanted, 1))}
For each of these:
- the thing itself: is it there as that kind of thing and in the role the person gives it? What stands in the log stands in the game; a picture shows only a part of it. A figure drawn as something close is fine when a player would still take it for that. A person of any age or job may be drawn as a plain person, but an animal or a thing has to be that animal or thing or a close one. The hero is there when line 2 has him.
- what the hero does (hops, runs, climbs, dodges, avoids, collects) is what a player can do with the keys. Something is to be dodged or avoided when it is there and touching it costs a heart or slows the hero; that the test program was hit by it now and then proves just that. "Collects" needs a line where he picks it up.
- if the words say that something happens, moves, changes, can be done or is kept (rises, chases, bounces at random, gets faster, grows, unlocks, collects, heals): the log must have a line where just that happens. Something else that happens is no. For more and less, the log must show it before and after.
- a number (three lives, five levels) must be right.
- words of mood or taste (cozy, sleepy, little, gentle, silly) and why or for whom it is wanted need no proof of their own: judge the thing they describe. Colours, light and weather: look at the pictures.
- "yes" needs the number of the line that shows it, or the letter of a picture if it is only a look. Otherwise "no". There is nothing between the two: look at the lines and at all pictures until you know.{second}
Answer with JSON only, one entry for each of the {len(wanted)}, in their order: {{"seen":[{{"n":1,"words":"the person's words, copied","line":12,"picture":"","shows":"what that line or picture shows, in a few words","does":true,"verdict":"yes","missing":""}}]}} ("missing": only with "no", those of the person's words, copied, that are not true; "does": do the person's words say that it does something?)''', n


def verdicts(answer, wanted, many, pictures, lines=(), compared=False):
    """Puts what the reader found on the wants. A yes without a line that exists, or a deed that only a picture shows, stays open."""
    rows = {}
    bare = lambda text: ' '.join(re.findall(r'\w+', str(text).casefold()))
    for r in gameplan.rows(gameplan.read(answer).get('seen')) or loose_rows(answer):
        # His words count more than the number: a reader who miscounts must not judge one thing with the proof of another
        n = next((i for i, w in enumerate(wanted, 1) if bare(w.words) == bare(r.get('words')) and i not in rows), None) if r.get('words') else re.search(r'\d+', str(r.get('n')))
        if n:
            rows.setdefault(n if isinstance(n, int) else int(n[0]), r)
    for i, w in enumerate(wanted, 1):
        r = rows.get(i) or {}
        said = str(r.get('verdict')).strip().casefold()
        line = re.fullmatch(r'\W*(?:line )?(\d+)\b.*', str(r.get('line') if r.get('line') is not None else ''))
        line = int(line[1]) if line and 0 < int(line[1]) <= many else 0
        shot = re.fullmatch(r'\W*(?:picture )?([A-D])\b.*', str(r.get('picture') or ''))
        shot = shot[1] if shot and pictures else ''
        w.state, w.proof = OPEN, ''
        w.shaky = bool(re.search(r"(?i)\b(?:no|not|nothing|never|missing|lacks?|without|absent|nowhere|rather\s+than|instead\s+of|in\s+place\s+of)\b|n't\b", str(r.get('shows') or '')))
        if said == 'no':
            w.state, w.proof = NO, gameplan.line(r.get('shows'), 120)
            # "A hedgehog rolls down a mountain road", and only the road is not there: that is what he hears
            gone = gameplan.line(r.get('missing'), 80).strip(' .,"')
            if len(gone) > 3 and re.search(rf'(?<!\w){re.escape(gone.casefold())}(?!\w)', w.words.casefold()):
                w.name = short(gone)
        elif said == 'yes' and (line or compared and r.get('shows') or shot and (r.get('does') is not True or plain(w.words))):
            when = re.match(r'([\d.]+) s:', lines[line - 1]) if line and len(lines) >= line else None
            w.state, w.proof = YES, (f'{when[1]} s' if when else f'line {line}' if line else f'picture {shot}' if shot else 'compared with before') + ': ' + gameplan.line(r.get('shows'), 120)
    return wanted


# What has to have happened when he names such a thing. The log knows it for sure, so no reader can wave it through
DEEDS = {r'(?:heaps?|piles?|hoards?|mountains?) (?:of|that)|(?:golden|growing|treasure) (?:heap|pile)|hoard\w*': ('pile',), r'hatch\w*': ('hatched', 'extra'), r'teleport\w*|warp\w*': ('extra',), r'magnets?|magnetic': ('pulled', 'extra'), r'trampolines?|bounc(?:y|ing) (?:pads?|platforms?|mushrooms?)|springs? ?boards?': ('spring',), r'checkpoints?|save points?': ('post', 'gate'), r'double.?jump\w*': ('double',), r'level.?select\w*|(?:choose|pick|select) (?:a |the |any )?levels?': ('chosen',),
         r'shuffl\w*': ('shuffle',), r'hidden|secret': ('found', 'hidden', 'extra'), r'(?:jump|hop|leap)(?:s|ing)? over': ('leap', 'jump', 'hop'),
         r'hints?': ('hint',), r'undo': ('undo',), r'high.?scores?|best scores?|leaderboard|score ?board': ('kept',), r'ghosts? .*\b(?:best|time|lap|record)\b|\bbest .*\bghost': ('ghost',), r'tides?|(?:water|lava|flood) ris\w+|rising (?:\w+ )?(?:water|lava|flood|tide)\w*': ('tide',), r'random\w*': ('roam', 'extra'),
         r'follows? (?:me|you|him|her|them|the)|companions?|sidekick': ('pal', 'chase', 'extra'), r'boss(?:es)?': ('angry', 'boss'), r'combos?': ('combo', 'chain'), r'grappl\w+|hookshot': ('extra',), r'rope.?swings?|swings? (?:on|from|across)|swinging': ('swing', 'slide', 'extra'), r'jet.?packs?': ('jet', 'extra'), r'flash.?lights?|torch|head.?lights?': ('beam', 'extra'), r'dash\w*': ('dash', 'extra'), r'glid(?:e[sd]?|ing)': ('glide', 'wind', 'extra')}


def impossible(words, proof):
    """He named something that has to do its work, and nothing of the kind ever happened."""
    seen = proof.get('seen') or {}
    return any(re.search(rf'\b(?:{pattern})\b', words.casefold()) and not any(d in seen for d in deeds) for pattern, deeds in DEEDS.items())


def plain(words):
    """Only the name of a thing, with no word for what it does. A picture is enough for that."""
    text = LEAD.sub('', words).split()
    return len(text) < 3 and not any(re.search(r'(?:ing|ed)$', w) for w in text)


def loose_rows(answer):
    """The entries of a list that was cut off or stands without its box."""
    return [json.loads(m[0]) for m in re.finditer(r'\{[^{}]*"n"[^{}]*\}', str(answer)) if valid(m[0])]


def valid(text):
    try:
        return isinstance(json.loads(text), dict)
    except ValueError:
        return False


def look(order, wanted, plan, proof, ask, picture=None, missing=(), doubted=(), change=False, before=()):
    """Asks the second reader once, and holds its answer against what is known for sure.
    missing: pieces that were taken out or cannot be built. doubted: what a look at the plan alone did not find."""
    left = []
    for w in wanted:
        # What was drawn and what happened is known here. Nobody is asked about that, and nobody can doubt it
        if line := '' if change else gamesure.proven(w.words, plan, proof):
            w.state, w.proof, w.certain = YES, line, True
        elif any(same(w.words, m) for m in missing):
            w.state, w.proof, w.certain = NO, 'taken out', True
        elif impossible(w.words, proof):
            w.state, w.proof = NO, 'it never happened in the test'
        else:
            left.append(w)
    lines = [row for row in log(plan, proof)[0] if not row.isupper()]
    for second in ('', AGAIN):
        some = [w for w in left if w.state != YES or w.shaky or second and any(same(w.words, d) for d in doubted)]
        if some:
            text, many = prompt(order, some, plan, proof, bool(picture), change, second, before)
            try:
                verdicts(ask(text, picture), some, many, bool(picture), lines, change and bool(before))
            except (ValueError, RuntimeError, OSError):
                pass                        # nobody answers, or nothing that can be read: these stay open
    for w in left:
        if w.state == YES and w.shaky:
            w.state = OPEN
        if w.state != YES and not change:
            # A reader may miss a deed involving something we saw. The
            # unproved part is a question, not proof that the thing is absent.
            if gone := gamesure.rest(w.words, plan, proof):
                words = LEAD.sub('', w.words)
                w.state, w.name = OPEN, words if words.casefold().startswith(gone + ' ') else gone
            elif gamesure.proven(w.name, plan, proof):
                w.state, w.name = OPEN, LEAD.sub('', w.words)
    return wanted


def same(a, b):
    stems = lambda text: {gamelooks.stem(w)[:6] for w in re.findall(r'[a-z0-9]+', str(text).casefold()) if w not in gameplan.FILLER and w not in VAGUE}
    a, b = stems(a), stems(b)
    return bool(a and b) and (a <= b or b <= a or len(a & b) >= 2 and len(a & b) >= .6 * min(len(a), len(b)))


def in_words(name, order):
    """This piece by its name, if he said that word at all."""
    stems = {gamelooks.stem(w)[:5] for w in re.findall(r'[a-z]+', order.casefold()) if w not in gameplan.FILLER}
    return name if any(gamelooks.stem(w)[:5] in stems for w in re.findall(r'[a-z]+', name.casefold()) if w not in gameplan.FILLER) else ''


def listed(names):
    names = list(dict.fromkeys(names))
    return ', '.join(names)


def played(plan, seen):
    """A rule needs both the right role in the scene and the event for that same object."""
    rules = []
    for thing in plan['things']:
        name, role = thing['name'], thing['role']
        if role == 'pickup' and seen.get('take', {}).get(name):
            action = 'collect'
        elif role in ('hazard', 'foe', 'boss') and seen.get('hurt', {}).get(name):
            action = 'avoid'
        elif role in ('foe', 'boss') and seen.get('beat', {}).get(name):
            action = 'beat'
        else:
            continue
        what = name if name in ('hail', 'water', 'lava', 'rain', 'snow', 'fish', 'sheep', 'fruit', 'honey', 'bread', 'gold') else gameplan.many(name)
        rules.append(f'{action} {what}')
    for item in plan.parts.get('shop', ()):
        if seen.get('buy', {}).get(item['name']):
            rules.append('buy ' + gameplan.many(item['name']))
    if not rules:
        for event, action in (('lap', 'finish laps'), ('solved', 'solve the puzzle'), ('fire', 'shoot'), ('jump', 'jump'), ('click', 'click')):
            if seen.get(event):
                rules.append(action)
                break
    rules.append(gameplan.some(plan['levels'], 'level'))
    return rules


def told(title, wanted, extra=(), change=False, substitutes=(), rules=()):
    """The reader can narrow a doubt, never certify a rule or declare it missing."""
    out = [w.name for w in wanted if w.certain and w.state == NO]
    out.extend(extra)
    unsure = [w.name for w in wanted if not w.certain and w.words not in out and w.name not in out]
    text = f'You can play {title}' + (f': {listed(rules)}.' if rules else '.')
    for name, look in substitutes:
        text += f' I had no picture for {name}, so you see {gameplan.many(look)} there.'
    if out:
        text += (' Not done: ' if change else ' Not in it: ') + listed(out) + '.'
    if unsure:
        text += f' I could not verify: {listed(unsure)}.'
    return text
