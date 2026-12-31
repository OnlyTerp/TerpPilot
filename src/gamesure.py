"""What the game itself proves of his words, without asking anybody.

The generator knows which figure it drew, and the test wrote down what happened. When each word of a thing he named is covered
by one of the two, that settles it. One word that is not, and a reader has to look. So this can only say yes, and says it with
the line that proves it. What never happened is found in gameseen.DEEDS.
"""
import re

import gamelooks
import gameplan

# Words that name nothing that could be missing: how he feels about it, how big it is, how much of it
SOFT = set('''sleepy brave little small tiny mini big huge giant cute happy friendly silly funny fuzzy fluffy cheeky sneaky clever curious hungry lonely lost cozy cosy gentle soft old young kind nice pretty simple classic retro grumpy angry
rowdy busy evil nasty mean scary spooky cheerful colorful colourful bright pesky annoying dangerous deadly tricky hidden-object own proper real actual basic nice-looking total shown displayed visible corner onscreen arcade field fields
as while during when whenever must should able ability option feature features system mechanic element button counter'''.split()) - {'button', 'counter', 'hidden-object'}
SAME = {'spacecraft': 'spaceship', 'ship': 'spaceship', 'space ship': 'spaceship', 'rocketship': 'rocket', 'rocket ship': 'rocket', 'puppy': 'dog', 'kitten': 'cat', 'kitty': 'cat', 'rabbit': 'bunny', 'loaf': 'bread', 'automobile': 'car', 'racecar': 'car', 'race car': 'car', 'racing car': 'car', 'go-kart': 'car', 'gokart': 'car', 'kart': 'car', 'chef': 'chef', 'cook': 'chef', 'baker': 'chef',
        'gemstone': 'gem', 'jewel': 'gem', 'crystal': 'gem', 'diamond': 'gem', 'boulder': 'rock', 'stone': 'rock', 'asteroid': 'rock', 'meteor': 'rock', 'blob': 'slime', 'box': 'crate', 'marble': 'ball', 'explorer': 'person', 'player': 'person', 'man': 'person', 'boy': 'kid', 'child': 'kid', 'princess': 'girl', 'treasure chest': 'chest', 'soccer ball': 'ball'}
GETS = r'collect\w*|grab\w*|gather\w*|pick\w*|pick\w* up|catch\w*|caught|find\w*|found|take\w*|get\w*|snatch\w*|fetch\w*|snag\w*|scoop\w*|eat\w*|munch\w*|gobbl\w*'
FLEES = r'avoid\w*|dodg\w*|evad\w*|escap\w*|watch\w* out(?: for)?|steer\w* around|weav\w*|keep\w* away|run\w* from|flee\w*'
GOES = r'walk\w*|sneak\w*|creep\w*|tiptoe\w*|prowl\w*|slink\w*|runs?|running (?:through|across|around|along|over)|explor\w*|wander\w*|moves?|moving (?:through|across|around|along|over)|travel\w*|roam\w*|go|goes|going|cross\w*|adventur\w*|journey\w*|navigat\w*'


def figures(plan, proof):
    """[(name, look and colour, what it is for)] of all that is really drawn."""
    rows = [(plan['hero'], 'the hero')]
    walks = plan['kind'] in gameplan.WALKS
    if walks:
        there = {key.split('|')[1] for key in proof.get('cast') or {}}
        rows += [(t, t['role']) for t in [*plan['things'], *([dict(plan['waves'], name=plan['waves']['label'])] if plan['waves'] else [])] if t['name'] in there]
        if plan['goal']['name'] in there:
            rows.append((plan['goal'], 'goal'))
    else:
        for value in plan.parts.values():
            rows += [(r, 'there') for r in ([value] if isinstance(value, dict) else value if isinstance(value, list) else []) if isinstance(r, dict) and r.get('name') and r.get('look')]
        if 'reach' in (proof.get('seen') or {}) or plan['kind'] in ('cross', 'beams', 'pipes'):
            rows.append((plan['goal'], 'goal'))
    if walks and plan['walls'].get('count') and plan['shape'] in ('open', 'wide'):
        rows.append((dict(name=plan['walls'].get('name') or plan['walls']['look'], look=plan['walls']['look'], tint=plan['walls']['tint']), 'in the way'))
    if plan['hero'].get('with'):
        rows.append((plan['hero']['with'], 'with the hero'))
    shot = plan['hero'].get('shot') or {}
    if 'fire' in (proof.get('seen') or {}) and shot.get('look') and shot['name'] != 'shoot':
        rows.append((shot, 'what the hero shoots'))
    if plan.get('raft'):
        rows.append((dict(plan['raft'], tint=''), 'to ride on'))
    if plan['ground'].get('figure'):
        rows.append((dict(name=plan.floor_name, look=plan['ground']['figure'], tint=''), 'to stand on'))
    if 'pile' in (proof.get('seen') or {}):
        rows.append((plan.parts['pile'], 'the heap'))
    return rows


# A figure that stands for a whole family: a corgi drawn as a dog is a corgi
FAMILY = set('person kid girl guard dog cat bird fish flower tree crate chest gem coin cup rock car house book ball candy fire leaf zombie robot'.split())
# Words for what many things may stand for, or for a place
LOOSE = set('floe rooftop roof hill city stand tower mountain snow water wind gust wall escape pollen fruit topping crumb sprinkle seed nut treat fare donation block present gift beetle scroll pit machine blast pile heap light flashlight laser bottom top ship driver rider pattern village drop oxygen fuel nitro window tree-trunk auto-clicker clicker'.split())
UNSEEN = re.compile(r'\b(?:boosts?|powers?|power-?ups?|pads?|upgrades?|doors?|exits?|gates?|finish|goals?|counters?|shields?|points?|checkpoints?|platforms?|hints?|keys?|keycards?|cards?|speed|jump|sound|platform)\b')


def unlike(names, plan, proof):
    """[(his word, the figure it got)] where the figure is of another thing: a sled that looks like a skateboard."""
    out = {}
    said = ' '.join(names).casefold()
    words = {gamelooks.stem(w) for w in re.findall(r'[a-z]+', said)}
    # The cover is drawn even when that thing never appears during play.
    # It counts for a picture mismatch, never as proof of a game mechanic.
    rows = figures(plan, proof)
    if cover := plan['options'].get('cover'):
        rows.append((cover, 'title'))
    for row, _ in rows:
        name, look = str(row['name']).casefold(), row['look']
        # When the form keeps only a proper name, compare the drawing
        # with the figure he named, not with its nickname.
        if name and (called := re.search(rf'\b([a-z]+) (?:named|called) ["“\']?{re.escape(name)}\b', said)):
            name = called[1]
        nouns_ = [gamelooks.singular(w) for w in re.findall(r'[a-z]+', name)]
        if not nouns_ or gamelooks.stem(nouns_[-1]) not in words or UNSEEN.search(name) or nouns_[-1] in gamelooks.VAGUE | LOOSE:
            continue
        if SHOWN_AS.get(look) in nouns_:
            continue
        own = {gamelooks.singular(w) for w in re.findall(r'[a-z]+', look)} | {look}
        if own & {*nouns_, ''.join(nouns_), ''.join(nouns_[-2:])} or SAME.get(nouns_[-1]) == look or SAME.get(name) == look or look in FAMILY and gamelooks.known(nouns_[-1]) == look or look in ('person', 'kid', 'girl') and not gamelooks.known(name):
            continue
        out.setdefault(name, SHOWN_AS.get(look, look))
    return list(out.items())


SHOWN_AS = {'finishflag': 'flag', 'icecream': 'ice cream', 'icecube': 'ice cube', 'paperplane': 'paper plane', 'hoop': 'ring', 'person': 'person'}


def nouns(plan, proof):
    """{word: the line that shows it} for every figure that is drawn as just the thing that the word says."""
    out = {}
    for row, use in figures(plan, proof):
        look, tint = row['look'], row.get('tint') or ''
        out.setdefault(look, (row['name'], use, look, tint))
        words = re.findall(r'[a-z]+', str(row['name']).casefold())
        if words:
            noun = gamelooks.stem(words[-1])
            if noun == look or look in FAMILY and gamelooks.known(noun) == look:
                out.setdefault(noun, (row['name'], use, look, tint))
                # Keep a shop item like "new fish" distinct from a fish hero.
                if len(words) > 1 and all(w in SOFT or w == 'new' for w in words[:-1]):
                    out.setdefault(' '.join(words), (row['name'], use, look, tint))
        for word, figure in [*SAME.items(), ('ship', 'rocket'), ('ship', 'boat'), ('spaceship', 'rocket'), ('rocket', 'spaceship')]:
            if figure == look and re.search(rf'\b{re.escape(word)}s?\b', str(row['name']).casefold()):
                out.setdefault(word, (row['name'], use, look, tint))
    return out


def many_of(options):
    """How he would say when it gets faster: "ten points", "20 seconds"."""
    by = options.get('hurry_by') or dict(many=options.get('hurry') or -1, said='seconds')
    words = [w for w, n in gameplan.NUMBERS.items() if n == by['many']] + [str(by['many'])]
    return rf'(?:{"|".join(words)}) {by["said"]}'


def part_falls(plan, who):
    return plan['kind'] == 'shower' and plan.parts.get('way') == 'down' or any(t['does'] == 'fall' for t in plan['things'] if t['name'] in who)


def rules(plan, proof):
    """[(words, does the game show it, the line that says so)]"""
    seen, course, o, p = proof.get('seen') or {}, proof.get('course') or {}, plan['options'], plan.parts
    part, walks, moves = plan['kind'], plan['kind'] in gameplan.WALKS, plan['hero']['moves']
    did = lambda *what: any(w in seen for w in what)
    said = lambda key: course.get(key) or [0, 0, 0, 0]
    shown = ' '.join(f'{a} {b}' for a, b in (proof.get('shown') or {}).values()).casefold()
    sounds = proof.get('sounds') or {}
    weather = o.get('weather', '')
    levels, lives = plan['levels'], plan['lives']
    show = r'(?:counter|display|bar|total|number|count|meter|indicator|tracker)?'
    kinds = {'skyscraper': 'roof(?:top)?s?', 'island': 'islands?', 'cloud': 'clouds?', 'leaf': r'lil(?:y|ies)(?: ?pads?)?|lily|pads?|leaf|leaves', 'plank': 'planks?', 'pancake': 'pancakes?', 'moon': 'moon', 'hedge': 'hedges?', 'stone': 'stones?|stony|brick', 'wall': 'stones?|stony|brick', 'wood': 'wooden|wood'}
    ground = '|'.join(kinds[k] for k in (plan['ground']['look'], plan['ground'].get('figure')) if k in kinds) or '(?!)'
    out = [
        (r'win(?:ning)? (?:message|screen|text)|victory (?:message|screen)|you win(?: message| screen)?|(?:when|if|once) (?:you|i|he|she|it) wins?', did('win'), 'the page "You win!" came up when it was won'),
        (r'(?:game over|lose|losing) (?:screen|message)|game over', did('lost'), 'the page for a lost game came up'),
        (r'(?:main|start|title|settings?|options) (?:menu|screen|page)', did('screen'), 'its pages were opened and closed again'),
        (r'(?:gets?|getting|goes|going|speeds?|speeding)(?: up)?(?: faster| quicker)?(?: and faster)?(?: over time| as (?:you|it|i) goe?s?(?: on)?)?|faster', did('faster'), 'everything got faster on the way'),
        (r'(?:(?:the |its )?speed (?:increases?|rises?|goes up)|(?:gets?|getting|goes|going|speeds?|speeding)(?: up)?(?: faster| quicker)?|faster) (?:every|each|per|after) (?:' + many_of(o) + r')(?: scored| reached| collected)?', did('faster'), 'everything got faster just then'),
        (r'(?:in |on |through |during |by )?(?:an? |the )?(?:rain(?:y|ing|s|storm)?|pouring)(?: weather)?', weather in ('rain', 'storm'), 'it rains from grey clouds'),
        (r'(?:in |on |through |during |by )?(?:an? |the )?(?:thunder ?storms?|storm(?:s|y)?|lightning|thunder)(?: weather)?', weather == 'storm', 'dark clouds, rain and lightning'),
        (r'(?:in |on |through |during |by )?(?:an? |the )?(?:snow(?:ing|fall|storm)?|blizzards?)(?: weather)?', weather == 'snow', 'snow falls'),
        (r'(?:in |through |thick |covered in )?(?:the )?(?:fog|mist)(?:gy|y)?(?:[- ]covered)?', bool(o.get('fog')), 'thick fog lies around the hero'),
        (r'(?:over |across |along |by |on |in )?(?:an? |the )?(?:rivers?|lakes?|ponds?|water|sea|ocean|stream)', plan['theme'] in ('sea', 'lake') and (plan['view'] != '2d' or part in ('trail', 'fishing')), 'water lies all around'),
        (r'(?:make it |to )?(?:look |looks |looking )?(?:sunny|sunshine|bright)(?: day| weather)?|(?:during |in )?(?:the )?sunshine', weather in ('', None) and plan['theme'] in ('meadow', 'farm', 'garden', 'forest', 'desert', 'sea', 'lake', 'candy') and not o.get('dark'), 'the sun shines from a clear sky'),
        (r'(?:race )?(?:tracks?|circuit)|rac(?:e|ing)', plan['shape'] == 'track', 'the track was driven round, gate after gate'),
        (r'(?:tall |big |giant |pine |oak )*trees?|woods', plan['theme'] in ('forest', 'snow', 'meadow') and part == 'trail' or plan['walls']['look'] == 'tree', 'trees stand there'),
        (r'pause (?:menu|button|screen)|pause', did('pause'), 'the game was paused and went on'),
        (r'level select\w*(?: screen| menu)?|(?:choose|pick|select) (?:a |the |any )?levels?', did('chosen'), 'a level was chosen on the page of levels'),
        (rf'(?:the )?levels? {show[:-1]}', levels > 1, f'"Level 1/{levels}" stands at the top'),
        (r'(?:on |in |at |for |through )?(?:every|each|all|all the|several|multiple|many|different|more) levels?', levels > 1 and sum(seen.get('level', {}).values()) >= levels, f'all {levels} levels were played to the end'),
        (r'(?:lives|life|hearts?|health)(?: (?:counter|display|total|count|indicator))?', lives and did('hurt', 'shielded', 'lose'), f'{lives} hearts stand at the top, and a hit took one'),
        (r'health ?bar', bool(o.get('bar')) and did('hurt'), 'the bar for the health went down with a hit'),
        (r'(?:lap |race |speed ?run |level )?(?:timer|clock|time|stop ?watch|time limit|countdown)(?: shown| counter)?|(?:lap|best) times?', 'clock' in course or bool(o.get('watch')) and said('watch')[2] > 0, 'the clock at the top ran'),
        (rf'(?:the )?(?:high|best) ?scores?(?: (?:that|which) (?:saves?|is saved|gets saved|stays?))?(?: list| table| board)?|leader ?board|score ?board', did('kept'), 'the best score was still there after closing and opening it'),
        (rf'(?:a |the |your )?(?:score|points?) {show}|(?:the )?scor(?:es?|ing)(?: points?)?|(?:for|gives?|earn\w*|with|get\w*) (?:extra |bonus )?points?|points?', said('score')[2] > 0, f'the score went up to {said("score")[2]:g}'),
        (r'move counter|(?:counts?|count(?:ing|er)(?: of)?|number of) (?:how many )?(?:my |the |your )?moves?(?: it took)?|moves', 'moves' in shown, 'the moves were counted at the top'),
        (r'(?:turn|flip) counter|(?:counts?|counting) (?:the )?turns|turns', 'turns' in shown, 'the turns were counted at the top'),
        (r'lap counter|laps?', did('lap') or 'lap ' in shown, 'the laps were counted at the top'),
        (r'wave counter|waves? of|waves?', did('wave'), 'the waves came and were counted'),
        (r'undo(?: button| key| move)?', did('undo'), 'Undo took the last move back'),
        (r'hints?(?: button| key)?', did('hint'), 'the hint showed the next step'),
        (r'(?:reset|restart)(?: button| key)?', part in ('crates', 'pipes', 'links') or did('retry', 'again'), 'the level can be started again, and was'),
        (r'shuffl\w*(?: button)?', did('shuffle'), 'the board was shuffled'),
        (r'check ?points?|save points?', did('post', 'gate'), 'the hero went through a checkpoint, and it counted'),
        (r'(?:a |the )?(?:locked|closed) (?:door|gate|exit|room)s?(?: (?:that|which) (?:needs?|opens? with|requires?) (?:a |the )?(?:right )?keys?)?|(?:open\w*|unlock\w*) (?:the |a |its )?(?:locked )?(?:doors?|gates?|exits?)(?: with (?:the |a )?keys?)?|keys? (?:that|to) (?:opens?|unlocks?) (?:the |a )?(?:doors?|gates?|exits?)', did('door') or did('unlocked') and did('reach'), 'the locked door opened with the key, and the hero went through'),
        (r'(?:floating |drifting |moving )?logs?(?: to ride(?: on)?| that (?:float|drift|move)s?)?', part == 'cross' and did('ride'), 'the hero was carried along by a floating log'),
        (r'(?:cross\w* |across )?(?:a |the )?(?:busy |wide |dangerous )?(?:roads?|streets?|highway|traffic|lanes?)', part == 'cross', 'the hero hopped over the lanes'),
        (r'river', part == 'cross' and did('ride'), 'the river with its logs was crossed'),
        (r'paddles?(?: game)?', part == 'paddle', 'the paddle kept the ball up'),
        (r'(?:colou?rful |rainbow |rows of )?bricks?(?: breaks?| wall)?', part == 'paddle' and p.get('style') == 'bricks' and did('beat', 'take', 'bounce'), 'the bricks stood in coloured rows and were broken'),
        (r'(?:(?:bounc|spinn|roll)\w+ )?balls?', part in ('paddle', 'pinball') and did('bounce', 'launch', 'bumper') and p.get('ball_look', 'ball') == 'ball', 'the ball flew over the screen'),
        (r'glow\w*(?= ball)', bool(p.get('ball_glows')), 'light goes with the ball'), (r'hoard\w*|(?:grow\w* )?(?:heaps?|piles?|hoards?)(?: that (?:grows?|gets? (?:higher|bigger))(?: over time)?)?', did('pile'), 'the heap got higher and higher'),
        (r'(?:soccer|football|(?:ice )?hockey)(?: (?:pitch|field|rink|match|stadium))?|(?:past|against|with|by)?(?: ?(?:the|a) )?(?:goalies?|goalkeepers?|keepers?|goals?|nets?)', part == 'kick', 'it is played on a pitch with two goals, and one stands before the net'),
        (r'dribbl\w*(?: (?:the |a )?(?:ball|puck))?(?: (?:past|around))?', did('dribble'), 'the hero ran with the ball at his feet'), (r'(?:shoot\w*|kick\w*|scor\w+)(?: (?:the |a )?(?:goals?|ball|puck|penalt(?:y|ies)))?', part == 'kick' and did('kick'), 'the hero shot and scored'),
        (r'(?:soccer )?balls?|pucks?', part == 'kick', 'the ball is drawn and was shot'), (r'score ?board', part == 'kick', 'the scoreboard on the pitch counted the goals of both sides'), (r'match (?:clock|timer|time)', bool(plan['timer']) and 'clock' in course, 'the clock of the match ran down at the top'),
        (r'ghosts?(?: (?:racer|car|kart|driver|rider|lap|run))?|rival(?= ghost)', did('ghost'), 'a see-through copy drove the best lap again beside the hero'),
        (r'(?:sliding|moving|shifting) (?:walls?|doors?|gates?)', did('shutter'), 'pieces of the walls slid open and shut'),
        (r'combos?(?: (?:meter|counter|multiplier|system|bonus(?:es)?|points?|score))?', did('combo'), 'quick hits in a row counted double and more, and the combo stood at the top'),
        (r'flippers?', part == 'pinball' and did('flip'), 'the flippers hit the ball'), (r'bumpers?(?: that (?:light up|score points|bounce))?', did('bumper'), 'the ball hit the bumpers, they lit up and gave points'),
        (r'launcher|plunger', did('launch'), 'the ball was launched'), (r'drain(?: at the bottom)?', part == 'pinball' and did('hurt', 'lose'), 'a ball was lost between the flippers'),
        (r'(?:card )?flip(?:s|ping)?(?: animation| over)?(?: (?:for|on) each (?:card )?(?:reveal|card|turn))?|cards?|pairs?|match\w*|face-?down', part == 'cards' and did('flip'), 'the cards turned over one after the other'),
        (r'(?:\d by \d |grid of )?(?:numbered |number )?tiles?|sort(?:ed|ing)?', part == 'tiles' and did('move', 'solved'), 'the numbered tiles were moved into order'),
        (r'(?:fuel|air|oxygen|energy|battery|warmth|power) ?(?:gauge|meter|bar|tank|level)', bool(o.get('gauge')) and said('gauge')[1] < .99 and re.search(r'fuel|air|oxygen|energy|battery|warmth|power', o['gauge']['name'].casefold()) is not None, 'the gauge at the top ran down by itself'),
        (r'(?:mini ?map|radar|map)(?: (?:screen|display))?(?: in (?:the|a) corner)?', bool(o.get('map')), 'the small map is in the corner'),
        (r'double jumps?', did('double'), 'the hero jumped a second time in the air'), (r'dash\w*', did('dash'), 'the hero dashed'), (r'glid\w+', did('glide'), 'the hero glided'), (r'(?:with |uses? |using )?jet ?packs?', did('jet'), 'the jetpack lifted the hero'),
        (r'jump\w*|leap\w*|hop\w*|bound\w*|bounc(?:es?|ing)(?= (?:on|across|over|from|between|along|around|through))', did('jump', 'hop', 'hopped', 'double'), 'the hero jumped'),
        (rf'(?:floating )?(?:platforms?|{ground})', part == 'trail' or plan['shape'] == 'islands', 'the platforms float in the air'),
        (rf'(?:{ground} )?(?:corridors?|hallways?|halls?|passages?|tunnels?|walls?)|mazes?|labyrinth', plan['shape'] in ('maze', 'rooms'), 'the hero found his way between the walls'),
        (r'rooms?', plan['shape'] == 'rooms' and len(seen.get('room') or ()) > 1, 'the hero went through the rooms'),
        (r'(?:moving |working )?(?:elevators?|lifts?)', did('lift'), 'the hero rode up and down on it'),
        (r'(?:that |which )?(?:clicks?|works?|taps?|earns?|makes? (?:money|more))?(?: (?:for (?:you|me)|by (?:itself|themselves)|automatically|on (?:its|their) own))', said('a second')[2] > 0, f'{said("a second")[2]:g} a second come in without a click'),
        (r'(?:moving|sliding|swaying) platforms?', did('slide', 'lift'), 'the hero rode on a moving platform'), (r'(?:crumbling|falling|breaking) platforms?', did('crumble'), 'a platform crumbled under the hero'),
        (r'(?:bouncy|bouncing) (?:platforms?|mushrooms?|pads?)|trampolines?', did('spring'), 'it threw the hero high up'),
        (r'climb\w*', plan['shape'] == 'up' and did('jump'), 'the hero climbed to the top'),
        (r'fl(?:y|ies|ying|oats?|oating)(?= |$)', 'fly' in moves or part == 'flap' or part == 'shower' and p.get('way') == 'left' or p.get('free') is True, 'the hero flew'),
        (GOES, walks or part == 'cross', 'the hero went about with the keys'),
        (r'driv\w*', 'drive' in moves, 'the hero drove'),
        (r'(?:shoot\w*|fir\w+|blast\w*|zap\w*)(?: (?:laser|lasers|shots?|bullets?|beams?|bolts?))?|lasers?', did('fire'), f'the hero shot {sum(seen.get("fire", {}).values())} times'),
        (r'push\w*', did('push'), 'the hero pushed one, and it moved'), (r'(?:on|in)?to (?:the |their |its )?(?:target|goal|right|correct|matching) (?:spots?|places?|squares?|tiles?)|target spots?', part == 'crates' and did('place'), 'they got to their places'),
        (r'plant\w*(?: seeds?)?|seeds?', did('plant'), 'seeds were planted'), (r'water(?:s|ing)?(?: (?:them|crops?|plants?))?', did('water'), 'the beds were watered'), (r'harvest\w*|pick\w* (?:the )?crops?', did('pick'), 'it was harvested'), (r'(?:daily |random |surprise |lucky |hourly )?bonus(?:es)?(?: (?:chest|gift|box|star|coin|egg|crate|present))?', did('caught', 'bonus'), 'it came floating by, and a click on it gave a lot'), (r'(?:that )?(?:grow\w*|ripen\w*)(?: over time)?', did('ripe'), 'the plants grew ripe'), (r'sell\w*', did('sell'), 'the goods were sold'),
        (r'(?:coin|gold|money|cash) (?:counter|total|display)', any(w in shown for w in ('gold', 'coin', 'money', 'cash', 'purse')) or part == 'clicker' and any(w in str(p.get('money')).casefold() for w in ('gold', 'coin', 'money', 'cash')), 'it was counted at the top'),
        (r'(?:i |you |he |she |to )?(?:tap|click)(?:s|ping|ing)?(?: (?:on|to))?', part == 'clicker' and did('click'), 'each click earned something'),
        (r'(?:buy\w*|purchas\w*)', did('buy'), 'it was bought and paid for'), (r'upgrades?(?: shop| store)?|shop|store', did('buy') and part in ('clicker', *gameplan.WALKS), 'things in the shop were bought'),
        (r'(?:upbeat |calm |background |cheerful |happy )?(?:music|soundtrack|tune)', o.get('music') != 'none' and proof.get('music') not in (None, 'none'), 'music played all the time'),
        (r'sounds?(?: effects?)?', len(sounds) > 1, 'sounds were played'),
        (r'(?:sound effects?|sounds?) (?:when|each time|every time|whenever) (?:a |the |you |each |any )?(?:brick breaks?|brick is hit|(?:you )?jumps?|(?:you )?(?:collect|grab|pick up|catch) (?:a |an |one)?\w*)', any(sounds.get(k) for k in ('beat', 'take', 'jump')), 'a sound came with it'),
        (r'(?:lose|losing|falls?|falling) (?:a |one )?(?:life|lives|heart)', did('hurt'), 'it took a heart'),
        (r'(?:3d|2d|side-?scroll\w*|top-?down)', True, 'that is how it is seen'),
    ]
    if plan.kind_name:
        for name in {plan.kind_name, *(k for k, v in gameplan.ALSO.items() if v == plan.kind_name)}:
            if name not in ('puzzle', 'arcade', 'shooter', '3d', 'maze') or name == plan.kind_name:
                out.append((rf'(?:{re.escape(name.casefold())})s?(?:[- ]?(?:style|like))?', True, f'it is a {plan.kind_name}'))
    theme = {'space': 'space|galaxy|outer space|starry', 'snow': r'snow|snowy|icy|winter|christmas(?:[- ]themed)?', 'haunted': 'haunted|spooky|graveyard|cemetery|halloween', 'sea': 'sea|ocean|underwater', 'city': 'city', 'neon': 'neon|city|cyberpunk', 'castle': 'castle|dungeon', 'school': r'school(?:room)?(?: (?:hall(?:way)?|gym|class(?:room)?|corridor))?|gym|gymnasium|classroom|hallway'}.get(plan['theme'], plan['theme'])
    out.append((rf'(?:through|in|across|over|around|on|at|into|along)? ?(?:an? |the |his |her )?(?:{theme})(?: (?:exploration|adventure|background|setting|world|level))?', True, f'the background is the {plan["theme"]}'))
    if m := re.match(r'(\d+) cards', next((f for f in plan.facts if re.match(r'\d+ cards', f)), '')):
        number = [w for w, n in gameplan.NUMBERS.items() if n == int(m[1])]
        out.append((rf'(?:{"|".join([m[1], *number])})(?= )', True, f'{m[1]} cards lie there'))
    return [(rf'\b(?:{pattern})(?!\w)', show_, line) for pattern, show_, line in out if show_]


def proven(words, plan, proof):
    """The line that proves it, or '' when a word is left that neither the drawing nor the test covers."""
    lines, left = looked(words, plan, proof)
    return '' if left else lines


def rest(words, plan, proof):
    """What of his words is not covered, from the first such word to the last: "flies over a graveyard" when the pumpkin itself is there."""
    lines, left = looked(words, plan, proof)
    return re.sub(r'^(?:(?:through|across|around|over|in|on|at|along|into|by|with|of|to|from|and|a|an|the)\s+)+(?=\w)', '', left) if lines else ''


def looked(words, plan, proof):
    text = ' '.join(re.sub(r"[^\w' -]", ' ', words.casefold()).split())
    if gameplan.sure(words, plan):
        return 'counted', ''
    lines, seen = [], proof.get('seen') or {}
    there = nouns(plan, proof)
    named = []
    covered = [False] * len(text)

    def cover(m, line):
        covered[m.start():m.end()] = [True] * (m.end() - m.start())
        if line and line not in lines:
            lines.append(line)
    # The things themselves, by the figure that is really drawn
    for word, (name, use, look, tint) in sorted(there.items(), key=lambda x: -len(x[0])):
        for m in re.finditer(rf'\b(?:{re.escape(word)}|{re.escape(gameplan.many(word))}){"|knives" if word == "knife" else ""}\b', text):
            if not covered[m.start()]:
                cover(m, f'{name} is drawn as {look}' + (f' ({tint})' if tint else ''))
                named.append((name, use))
                if tint:
                    for c in re.finditer(rf'\b{tint}(?= )', text[:m.start()]):
                        cover(c, '')
    who = [n for n, use in named if use != 'the hero']
    hit = lambda *what: any(w in seen and any(n in seen[w] for n in who) for w in what)
    glows = any(t.get('glows') for t in plan['things'] if t['name'] in who)
    for pattern, shows, line in ((GETS, hit('take', 'chore'), 'the hero picked it up'), (FLEES, hit('hurt', 'beat', 'chase', 'spin', 'leap') or any(t['name'] in who and t['role'] in ('hazard', 'foe', 'boss') for t in plan['things']) or 'in the way' in [use for _, use in named] or 'cat' in who and hit('chase'), 'touching it hurts, and the hero has to keep away'),
                                 (r'(?:that |which |who )?(?:chas\w*|hunt\w*|follow\w*)(?: (?:the player|the hero|me|you|him|her|it|around|you around|me around))*', hit('chase'), 'it saw the hero and ran after him'),
                                 (r'chas\w*|hunt\w*|herd\w*|catch\w*|rounds? up', hit('flee') and hit('take'), 'it ran away, and the hero caught it'),
                                 (r'(?:that )?patrol\w*', any(t['does'] == 'patrol' for t in plan['things'] if t['name'] in who) and hit('hurt', 'beat'), 'it walks up and down'),
                                 (r'reach\w*|get\w* to|find\w*', hit('reach'), 'the hero got there, and the level was done'), (r'(?:that )?(?:shoot|fir)\w*(?: (?:at )?(?:you|me|the player|back))?', hit('shoot'), 'it shot at the hero'),
                                 (r'beat\w*|defeat\w*|fight\w*|blast\w*|shoot\w*|destroy\w*|stomp\w*(?: on)?|kill\w*|smash\w*', hit('beat'), 'it was beaten'), (r'glow\w*|shin(?:y|ing)', glows, 'a halo of light is around it'),
                                 (r'moving|swaying|drifting|sliding|swinging', bool(plan.get('raft')) and plan['raft']['name'] in who and any(w in seen for w in ('slide', 'swing')) or any(c.get('steps', 0) > 2 and max(c.get('wide', 0), c.get('high', 0)) > 40 for key, c in (proof.get('cast') or {}).items() if key.split('|')[1] in who), 'it moves to and fro'),
                                 (r'(?:at|near|to|in) the (?:very )?(?:end|top|finish)(?: of (?:the |each |every )?(?:level|tower|game|climb))?|(?:final|last)', 'goal' in [use for _, use in named], 'it stands at the end of the level'),
                                 (r'falling|fall(?:s|ing)? (?:down|from (?:the )?(?:sky|above|top))|dropping', part_falls(plan, who), 'it falls from above again and again'),
                                 (r'push\w*', plan['kind'] == 'crates' and 'push' in seen and plan.parts.get('block', {}).get('name') in who, 'the block moved when pushed'),
                                 (r'unlock\w*', hit('unlock'), 'it was unlocked in the shop'),
                                 (r'buy\w*|hir\w*|upgrades?', hit('buy'), 'it was bought and paid for'), (r'talk\w*(?: to| with)?', hit('talk'), 'the hero talked to it'),
                                 (r'bakes?|baking|makes?|making|earn\w*|feed\w*|tap\w*|click\w*(?: on)?', plan['kind'] == 'clicker' and 'click' in seen, 'each click earned it')):
        if shows:
            for m in re.finditer(rf'\b(?:{pattern})\b', text):
                if not all(covered[m.start():m.end()]):
                    cover(m, line)
    for pattern, _, line in sorted(rules(plan, proof), key=lambda r: -len(r[0])):
        for m in re.finditer(pattern, text):
            if m[0].strip() and not all(covered[m.start():m.end()]):
                cover(m, line)
    left = [m for m in re.finditer(r"[\w'-]+", text) if not all(covered[m.start():m.end()])]
    left = [m for m in left if (w := m[0]) not in SOFT and w not in gameplan.FILLER and w not in ('for', 'near', 'top', 'something', 'someone', 'where', 'plus', 'along', 'every', 'each', 'way', "'s")]
    return '; '.join(lines), text[left[0].start():left[-1].end()] if left else '' if lines else text
