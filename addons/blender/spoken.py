"""One complete request. A partial match must not act on the wrong axis or amount."""
import re

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
NUMBERS = {w: str(i) for i, w in enumerate(ONES)}
NUMBERS.update({w: str(i * 10) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split(), 2)})
NUMBER = re.compile(r'\b(' + '|'.join(NUMBERS) + r')\b')
N = r'-?(?:\d{1,5}(?:\.\d{1,5})?|\.\d{1,5})'
UNIT = r'(?:mm|cm|m|units?|(?:centi|milli)?met(?:er|re)s?)'
DIGIT = '|'.join(ONES[1:10])
TENS = '|'.join(w for w in NUMBERS if w not in ONES)
PAIR = rf"(?:{'|'.join(ONES[10:])}|(?:{TENS})(?:[ -](?:{DIGIT}))?)"
HUNDREDS = re.compile(rf'\b({DIGIT}) (?:hundred(?: (?:and )?({PAIR}|{DIGIT}))?(?= (?:{UNIT}|degrees?)\b)|({PAIR})(?= (?:mm|cm|(?:centi|milli)met(?:er|re)s?)\b))')
MOVE = r'(?:move|slide|nudge|shift|lift|raise|lower)'
WAY = r'(?:up|down|left|right|forward|back)'
THING = r'(?:(?:this|that)(?: one| object| mesh)?|it|(?:the|my) (?:selection|(?:selected|active) (?:object|mesh))|the (?:object|mesh))'
NAME = r'[\w][\w. -]{0,60}'
AXIS = r'(?:on |along |around |about |across )?(?:the )?([xyz])(?:[ -]axis)?'
ENGINE = r'(roblox|godot|unity)'
DIRECTIONS = {'up': ('Z', 1), 'down': ('Z', -1), 'left': ('X', -1), 'right': ('X', 1), 'forward': ('Y', 1), 'back': ('Y', -1)}
SIGNED = {(sign, axis): way for way, (axis, sign) in DIRECTIONS.items()}
SIGNED_AXIS = re.compile(r'\b(?:(?:on|along|in) )?(?:the )?(positive|negative) ([xyz])(?:[ -](?:axis|direction))?\b')
# "Pick a song", "grab a coffee with Lena" and "call this meeting off" name nothing in the scene
NO_NAME = re.compile(r'(?i)(?:an?|some\w*|any\w*|my|your|me|us|another|more)\b.*|.*\b(?:with|for|from|at|under|off|back|later)\b.*')
LEAD = re.compile(r'(?i)^(?:(?:please|can you|could you|in blender|blender|no)[, :]+)+')


def numbers(t, transform=False):
    if transform and re.match(r'(?:rotate|turn|spin|tilt) ', t) and re.search(r'\b[xyz]\b', t):
        t = re.sub(rf'\b({DIGIT}) ({TENS})(?= degrees?\b)', lambda m: str(int(NUMBERS[m[1]]) * 100 + int(NUMBERS[m[2]])), t)
    t = re.sub(r'\b(this|that) one\b', r'\1', t)
    if transform:
        t = HUNDREDS.sub(hundreds, t)
        t = re.sub(r'\bthree quarters(?: of a)?\b', '0.75', t)
    t = NUMBER.sub(lambda m: NUMBERS[m[0]], t)
    t = re.sub(r'\b([2-9])0[ -]([1-9])\b', r'\1\2', t)
    t = re.sub(r'\b(?:minus|negative) ', '-', t)
    t = re.sub(r'\b(\d+) and a half\b', r'\1.5', t)
    t = re.sub(r'\b(?:a )?half(?: a)?\b', '0.5', t)
    t = re.sub(r'\b(?:a )?quarter(?: of a)?\b', '0.25', t)
    if transform:
        t = re.sub(r'\ba (?=met(?:er|re)\b)', '1 ', t)
    t = re.sub(r'\b(\d+ )?point (\d(?: \d){1,4}|\d+)\b', lambda m: (m[1] or '0').strip() + '.' + m[2].replace(' ', ''), t)
    # An immediate correction replaces just the one amount. Never discard a trailing command.
    if m := re.fullmatch(rf'([^\d,]+?)({N})([^\d,]*),? (?:no|actually|i mean),? ({N})', t):
        t = m[1] + m[4] + m[3]
    return t


def distance(amount, unit):
    unit = unit or 'units'
    divisor = 1000 if unit.startswith(('milli', 'mm')) else 100 if unit.startswith(('centi', 'cm')) else 1
    return dict(value=float(amount) / divisor, metric=not unit.startswith('unit'))


def hundreds(m):
    # Short form only for small units: "two thirty cm", not "two thirty meters".
    rest = m[2] or m[3] or ''
    return str(int(NUMBERS[m[1]]) * 100 + sum(int(NUMBERS[w]) for w in rest.replace('-', ' ').split()))


def transform(t):
    if m := re.fullmatch(rf"(halve|double|triple) (?:the (?:size|scale) of {THING}|{THING}(?:'s (?:size|scale))?|its (?:size|scale))", t):
        return dict(action='scale', axis='', value={'halve': .5, 'double': 2, 'triple': 3}[m[1]])
    t = re.sub(rf'^({MOVE}|scale|rotate|turn|spin|tilt) {THING} ', r'\1 ', t)
    t = t.replace('scale by a factor of ', 'scale by ')
    # "Up the X axis" names its positive direction; standalone "up" still means world Z.
    if m := re.fullmatch(rf'(?:move|slide|nudge|shift) (?:by )?({N}) ?({UNIT})? (up|down) the ([xyz])[ -]axis', t):
        if not m[1].startswith('-'):
            return dict(action='move', axis=m[4].upper(), **distance(float(m[1]) * (-1 if m[3] == 'down' else 1), m[2]))
        return None
    if m := re.fullmatch(rf'({MOVE}) (?:(?:(?:to the )?({WAY})|{AXIS}) )?(?:by )?({N}) ?({UNIT})?(?: (?:to the )?({WAY}))?(?: {AXIS})?', t):
        verb, first, start, amount, unit, last, end = m.groups()
        way, axis = first or last, (start or end or '').upper()
        implied = 'up' if verb in ('lift', 'raise') else 'down' if verb == 'lower' else ''
        if first and last or start and end or implied and way and way != implied:
            return None
        if way or implied:
            expected, sign = DIRECTIONS[way or implied]
            if amount.startswith('-') or axis and axis != expected:
                return None
            axis, amount = expected, sign * float(amount)
        if axis:
            return dict(action='move', axis=axis, **distance(amount, unit))
    if m := re.fullmatch(rf'(rotate|turn|spin|tilt|scale) (?:{AXIS} )?(?:by )?({N})(?: ?(degrees?|°|turns?|times|x|%|percent))?(?: {AXIS})?', t):
        if m[2] and m[5] or m[1] == 'tilt' and not (m[2] or m[5]):
            return None
        axis, value = (m[2] or m[5] or '').upper(), float(m[3])
        if m[1] == 'scale':
            if m[4] in (None, 'times', 'x', '%', 'percent'):
                return dict(action='scale', axis=axis, value=value / 100 if m[4] in ('%', 'percent') else value)
        elif m[4] in (None, 'degree', 'degrees', '°', 'turn', 'turns'):
            return dict(action='rotate', axis=axis or 'Z', value=value * 360 if m[4] in ('turn', 'turns') else value)
    if m := re.fullmatch(rf'make {THING} ({N}) ?(?:percent|%) (bigger|larger|smaller)', t):
        return dict(action='scale', axis='', value=1 + float(m[1]) / (-100 if m[2] == 'smaller' else 100))
    if re.fullmatch(rf'make {THING} twice as (?:big|large)', t):
        return dict(action='scale', axis='', value=2)
    if m := re.fullmatch(rf'(?:make {THING}|scale to) (0\.5|0\.25|0\.75|double|twice) (?:the |its )?(?:current )?size', t):
        return dict(action='scale', axis='', value=2 if m[1] in ('double', 'twice') else float(m[1]))


COLOR = r'red|green|blue|yellow|orange|white|black|purple|pink|brown|gray|grey|silver|gold'
# More colours by their names, as a screen shows them. Two of them together are the one in between; dark, light and the like change it.
SHADES = {k: tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4)) for k, v in dict(
    red='d92626', green='2e9e3a', blue='2659d9', yellow='f2cc26', orange='f28021', white='ffffff', black='141414', purple='7a33cc', pink='f28cb3', brown='7a4d2e', gray='8c8c8c', grey='8c8c8c',
    silver='c7c9cc', gold='e0ab33', golden='e0ab33', coral='ff7f5e', salmon='fa8072', peach='ffcba4', apricot='fbb87a', rust='b5532a', rusty='b5532a', copper='b87333', bronze='a97142', brass='b5a24a', amber='ffbf26',
    mustard='d6a51f', honey='e3a32e', lemon='fae648', cream='f7ecd0', ivory='f7f2e1', beige='e0d3b3', tan='d2b48c', sand='d9bf91', sandy='d9bf91', khaki='b8a878', olive='7d8033', moss='6b7a3a', mossy='6b7a3a',
    forest='2a5e33', emerald='2bab66', jade='3fa57a', mint='a3e6c4', lime='9fdb33', teal='1f8080', turquoise='3fc9bf', aqua='4fd6d6', cyan='33cce0', sky='87c9f0', navy='1f2e66', indigo='46339e', cobalt='2450ad',
    slate='5a6673', charcoal='383c42', graphite='43474d', stone='9b968c', ash='b3b1ab', steel='7d8a99', lavender='b8a3e0', violet='8a4fd9', lilac='c8a6db', plum='7d3a6b', magenta='d92ea6', maroon='6e1f2a',
    burgundy='751f33', crimson='c21f3a', scarlet='e0301e', rose='e0607e', chocolate='5c3a21', walnut='5e4027', oak='a67c4a', wood='8f6238', wooden='8f6238', terracotta='c96a4a', clay='b07a5e', brick='a3452e').items()}
CHANGED = dict(dark=.6, darker=.6, deep=.7, light=1.35, lighter=1.35, pale=1.5, bright=1.2)
PLAIN = set('warm cool soft rich muted dusty matte plain solid color colour colored coloured kind sort like of a an the in and with weathered old bluish greenish reddish natural'.split())
MIND = re.compile(r"(?i)\b(?:no|not|actually|instead|rather|wait|sorry|scratch|i mean|on second thought|make (?:it|that))\b")


def shade(phrase):
    """The colour these words mean: (red, green, blue) in light, as Blender counts it. Nothing if a word of them is unknown."""
    some, change = [], 1
    for word in re.findall(r'[a-z]+', phrase.casefold()):
        if word in SHADES:
            some.append(SHADES[word])
        elif word in CHANGED:
            change *= CHANGED[word]
        elif word not in PLAIN:
            return None
    if not some:
        return None
    rgb = [min(1, sum(c) / len(some) * change + max(0, change - 1) * .3) for c in zip(*some)]
    return [round(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4, 4) for c in rgb]


def hued(phrase, order):
    """Are these the colour words he used last? "Red, no, blue" is not red."""
    said, want = re.findall(r'[a-z]+', order.casefold()), re.findall(r'[a-z]+', phrase.casefold())
    spots = [i for i in range(len(said)) if said[i] in want and said[i] in SHADES]
    if not want or any(w not in said for w in want) or not spots:
        return False
    later = next((i for i in range(spots[-1] + 1, len(said)) if said[i] in SHADES), None)
    return later is None or not MIND.search(' '.join(said[spots[-1] + 1:later])) and not re.search(r'\bnot(?: \w+){0,2}$', ' '.join(said[max(0, spots[-1] - 3):spots[-1]]))


def copy_request(order):
    """A copy of the selection is neither a new prop nor permission to resize the original."""
    return (order and re.search(r'(?i)\bcopy\b', order) and re.search(r'(?i)\bglb\b', order)
            and re.search(r'(?i)\b(?:tall|height|high)\b', order))


FOR_GAME = re.compile(r'(?i)\b(?:glb|gltf|godot|game|scene|level|engine|project)\b')
WAYS = dict(tall='height', high='height', wide='width', across='longest', deep='depth', long='longest', big='longest', large='longest')


def check_copy(order, command):
    """Only the user's own dimensions, material and destination, never a planner path."""
    text = numbers(order.lower())
    text = re.sub(rf'\bnot (?:{COLOR}|{N} ?{UNIT})\b', '', text)
    if not FOR_GAME.search(text):
        raise RuntimeError('He did not ask for a file for a game. Do the edit he asked for.')
    if command.get('value'):
        sizes = [distance(m[1], m[2])['value'] for m in re.finditer(rf'(?<![\w.-])({N}) ?-?({UNIT})\b', text)]
        if not any(abs(command['value'] - x) < 1e-9 for x in sizes):
            raise RuntimeError('He gave no such size. Use the size he said, leave it out to keep the size it has, or ask him how big it should be.')
        if command.get('axis', 'height') == 'height' and command['value'] != sizes[-1] and len(set(sizes)) > 1 and MIND.search(text):
            raise RuntimeError('He changed the size. Use the last one he said.')
    if command.get('times') and not re.search(rf'(?<![\w.]){command["times"]:g}(?![\w.])|\b(?:half|double|twice|percent)\b|%', text):
        raise RuntimeError('He gave no such factor. Leave the size out to keep the one it has, or ask him.')
    if command['color'] and not hued(command['color'], text):
        raise RuntimeError('Use the colour he said last, in his own words, or leave it out to keep the one it has.')
    if command['folder'] and not re.search(rf'(?<!\w){re.escape(command["folder"])}(?!\w)', order):
        raise RuntimeError('Use only the new folder he named.')


# When Blender has the selection and the level is open, "park the taxi
# beside the house" names both ends without saying either program's name.
OBJECT = re.compile(r'\b(?:taxi|cab|car|truck|trees?|pines?|oaks?|chair|armchair|sofa|couch|bed|bench|table|crate|barrel|rock|boulder|sword|axe|lamp|lantern|mage|wizard|barbarian|knight|hero|character)\b')
PLACE = re.compile(r'\b(?:next to|beside|near|by|along|alongside|down|lining|line|around|either side of|on both sides of) (?:the |my |that |this )?[a-z]\w*\b')
WALK = re.compile(r'\bwalk(?:s|ing)?\b.*\bw\b|\bw\b.*\bwalk(?:s|ing)?\b')


def transfer(order):
    """Only a hand-off of something already there; 'make a tree' is a different job."""
    t = order.casefold().replace('’', "'")
    # A group around a new landmark is a design. Keep placements along an existing path.
    if re.search(r"^an? |^(?:some|\d+) .+? (?:around|beside|near|along|next to) an? |\b(?:build|create|design|(?:model|need|export|make(?: me)?) (?:an?|some|new|\d+)|unity|unreal|godot.*roblox|roblox.*godot)\b", numbers(t)):
        return ''
    thing = OBJECT.search(t)
    if not (thing or re.search(r'\b(?:this|it|that|these|selected|selection|model)\b', t)):
        return ''
    if re.search(r'\broblox\b', t):
        return 'roblox' if re.search(r'\b(?:export|give|get|save|need|want|take|make|prep|ready|bring|use|put|drop|have|grab|for)\b', t) else ''
    if thing and (WALK.search(t) or PLACE.search(t)):
        return 'godot'
    if re.search(r'\b(?:godot|level|game|scene|project|map)\b', t) and re.search(
            r'\b(?:export|put|place|drop|bring|import|move|park|sit|stand|stick|pop|plop|set|plant|line|add|get|want|need|throw|toss|have|into|in my|goes)\b', t):
        return 'godot'
    return ''


def selection_copy(order, words):
    """A model hand-off is one export, never a sequence of edits to his selection."""
    m = re.fullmatch(r'(?i)export (?:the )?(?:selection|selected model|this|it) for (godot|roblox)(?: studio)?[.!]?', words.strip())
    if not m:
        return
    target = m[1].lower()
    t = numbers(order.casefold().replace('’', "'"))
    # A protected landmark is neither the subject nor a ban on
    # moving the model. Do not strip protection of the model itself.
    t = re.sub(r"\b(?:don'?t|do not|never|without) (?:move|touch|change|moving|touching|changing) (?:the |my )?(?:lamp|lights?|original|source)\b", "", t)
    named = re.search(r'\b(?:select|pick) (?:the )?([\w. -]{1,60}?) in blender\b', t)
    explicit = (set(re.findall(r'\b(?:roblox|godot)\b', t)) == {target}
                and (named or re.search(r'\b(?:export|selected|selection|model|mesh|kit)\b', t))
                and re.search(r'\b(?:export|put|place|drop|bring|import|move|send|take|add|get|into|in my|in the)\b', t))
    if (not explicit and transfer(order) != target
            or re.search(r'\b(?:how do|how can|should i|what if|would i|why|whether|explain|tell me about|unity|unreal)\b|^can i (?!get|have)', t)):
        raise RuntimeError('Say which game you want this selection exported for.')
    if re.search(r"\b(?:don'?t|do not|never|without|not) (?:export|import|add|move|send|use|put|place|park|drop|give|bring|walk|include)|\b(?:except|excluding|instead of (?!\d)|fbx|obj|overwrite|replace|delete|publish|upload|script|python|console|feet|foot|inches|yards)\b", t):
        raise RuntimeError('Select only the model to export and name one destination.')
    t = re.sub(rf'\b(?:not|instead of|rather than)\s+{N}\s*[- ]?(?:{UNIT}|studs?)\b', '', t)
    sizes = list(re.finditer(rf'(?<![\w.-])({N})\s*[- ]?({UNIT}|studs?)\b(?:[- ]+(tall|high|wide|across|deep|long))?', t))
    value, axis = 0, 'height'
    if sizes:
        if len({x[1] for x in sizes}) > 1 and not (MIND.search(t) or re.search(r'\b(?:chang\w*|switch\w*|correction|from|revising|should be)\b', t)):
            raise RuntimeError('Give one final size for the selection.')
        last = sizes[-1]
        if last[2].startswith('unit') or re.search(r'\b(?:currently|already|right now|measures)\b', t):
            raise RuntimeError('Give the target size, not the current one.')
        value = float(last[1]) * .28 if last[2].startswith('stud') else distance(last[1], last[2])['value']
        prefix = re.search(r'\b(length|width|height|depth)(?: of| to| at| is|:)?\s*$', t[:last.start()])
        axis = WAYS.get(last[3], ('longest' if prefix[1] == 'length' else prefix[1]) if prefix else 'height')
        if not .001 <= value <= 10000:
            raise RuntimeError('Give a positive size in metres or studs.')
    clips = re.findall(r'(?i)\b(?:walk(?:ing)?|run(?:ning)?|idle)[_-][\w-]+', order)
    if not clips:
        clips = re.findall(r'(?i)\b(?:clip|animation)(?: name| named| called)?\s+["\']?(?!on\b|when\b|while\b|to\b)([\w-]+)', order)
    if not clips and WALK.search(t):
        clips = ['Walk']
    # A landmark is not the subject. Pass only a name from his own words,
    # never an object name invented by a planner or a preparatory select.
    subject = PLACE.sub(' ', re.sub(r'\b(?:leave|keep) (?:the |my )?lamp\b', '', t))
    if not named:
        named = re.search(r'\b(?:model|object|mesh) (?:called|named) ([\w. -]{1,60}?)(?=\s+(?:in|into|for|to|from|and)\b|[,!?]|$)', subject.strip())
    expected = named[1].strip() if named and not re.search(r'\bselected\b', named[1]) else ''
    if not named and (thing := OBJECT.search(subject)):
        suffix = re.match(r'\.\d+\b', subject[thing.end():])
        expected = thing[0] + (suffix[0] if suffix else '')
    kit = bool(re.search(r'\bkit\b', t) or re.search(r'\b(?:trees|pines|oaks)\b', t) and re.search(r'\b\d+\b', t))
    return dict(action='gamecopy', target=target, axis=axis, value=value, expected=expected, exact_name=bool(named),
                kit=kit, atlas=bool(re.search(r'\b(?:atlas|texture sheet|material sheet)\b', t)),
                clip=clips[-1] if clips else '', forward='+Y' if re.search(r'\+y\b', t) else '-Y')


def game_copy(raw):
    """export a [colour] copy [of Name] [1.8 m tall | 0.9 m wide | 0.5 times its size] as glb [in Folder]"""
    m = re.fullmatch(rf'(?i)export (?:an? |the )?(?P<color>[a-z][a-z -]{{1,40}}? )?copy(?: of (?:the )?(?P<name>{NAME}?))?'
                     rf'(?:,? (?:at )?(?:(?P<n>{N}) ?(?P<u>{UNIT}) (?P<way>tall|high|wide|across|deep|long|big|large)|(?P<times>{N}) times (?:its |the )?size|(?:its |the )?(?:own|same) size))?'
                     r' as glb(?: for godot)?(?: in (?P<folder>[\w-]{1,48}))?', numbers(raw) if NUMBER.search(raw.casefold()) else raw)
    if not m or (m['u'] or '').lower().startswith('unit'):
        return None
    color = (m['color'] or '').strip().lower()
    if color and not shade(color):
        return None
    out = dict(action='gamecopy', color=color, value=distance(m['n'], m['u'].lower())['value'] if m['n'] else 0, folder=m['folder'] or '')
    more = dict(axis=WAYS[(m['way'] or 'tall').lower()], times=float(m['times'] or 0), name=(m['name'] or '').strip(), rgb=shade(color) if color else [])
    if re.fullmatch(COLOR, color) and out['value'] and more['axis'] == 'height' and not (more['times'] or more['name']):
        return out                              # as every version of the Blender half takes it
    return {**out, **more}


def parse(text):
    if not text or len(text) > 180:
        return None
    raw = LEAD.sub('', ' '.join(text.split()).rstrip('.?!')).replace('’', "'")
    t = raw.casefold()
    if re.match(r'(?i)export\b.*\bcopy\b.*\bglb\b', raw):
        return game_copy(raw)
    if re.fullmatch(r"(?:list|show|tell me|what are|which are) (?:the |all |me )*objects(?: in (?:this|the) scene)?|what(?:'s| is) in (?:this|the) scene", t):
        return dict(action='list')
    if re.fullmatch(r'(?:select|pick|grab) (?:(?:this|that)(?: one| mesh| object)?|(?:(?:the |whatever is |what is |what\'s )?(?:thing |one |object |mesh )?under (?:my |the )?(?:mouse|cursor|pointer)))', t):
        return dict(action='point')
    if m := re.fullmatch(rf'(?i)(?:(select|pick|grab) (?:the )?|rename {THING} (?:to |as )?|call {THING} )({NAME})', raw):
        name = re.sub(r'(?i) instead$', '', m[2]) if m[1] else m[2]
        if NO_NAME.fullmatch(name):
            return None
        if m[1] and re.search(r'(?i)\b(?:face|faces|edge|edges|vertex|vertices|this|that|selected)\b', name):
            return None
        if not re.search(r'(?i)\b(?:all|and|or|then|except|not|instead|delete|send|publish|run|please)\b', name) and len(name.encode()) <= 63:
            return dict(action='select' if m[1] else 'rename', name=name)
        return None
    if re.fullmatch(r"(?:what(?:'s| is) wrong with (?:this|that|the) (?:mesh|object|model)|check (?:this|the) (?:mesh|normals|scale)|(?:how many|are there too many) (?:tris|triangles))(?: for (?:roblox|godot|unity))?", t):
        return dict(action='inspect')
    t = re.sub(r'(?:,? (?:for me|please|pls|thanks|real quick))+$', '', t)
    if m := re.fullmatch(r'(?:add|create|insert|drop in) (?:a |an )?(cube|plane|cone|cylinder|uv sphere|ico sphere|torus)(?: primitive| mesh)?(?: at the 3d cursor| (?:in|into|to) (?:this|the|the current) scene)?', t):
        return dict(action='add', shape=m[1])
    if m := re.fullmatch(r'(?:(?:switch to|show|go to) (?:the )?)?(front|back|top|bottom|left|right) view', t):
        return dict(action='view', side=m[1])
    if re.fullmatch(r'undo (?:all of (?:it|that)|all (?:the )?(?:blender )?(?:voice )?(?:edits|changes)|everything|that)(?: in one go)?', t):
        return dict(action='undo')
    if m := re.fullmatch(rf'export(?: {THING})?(?: (?:as )?(?:an? )?(fbx|glb))?(?: for {ENGINE})?', t):
        if m[1] or m[2]:
            return dict(action='export', format=m[1] or ('glb' if m[2] == 'godot' else 'fbx'), engine=m[2] or '')
    if re.fullmatch(r'(?:render (?:a |the )?(?:preview|image|still)|preview render|render this)', t):
        return dict(action='render')
    if re.fullmatch(rf'(?:(?:point|aim) (?:the )?camera at|frame (?:the )?camera on) {THING}', t):
        return dict(action='camera')
    if re.fullmatch(rf'(?:uv |smart uv )?unwrap(?: {THING})?', t):
        return dict(action='uv')
    if re.fullmatch(rf'(?:apply|fix) (?:the )?scale(?: for {ENGINE})?', t):
        return dict(action='apply')
    if re.fullmatch(rf'fix (?:the )?(?:origin|pivot) and (?:the )?scale(?: for (?:the engine|{ENGINE}))?', t):
        return dict(action='prepare')
    if m := re.fullmatch(r'(?:put|set|move) (?:the )?(?:origin|pivot) (?:to|at) (?:the )?(bottom|base|center|centre|geometry)', t):
        return dict(action='origin', bottom=m[1] in ('bottom', 'base'))
    if re.fullmatch(rf'(?:make {THING} low[ -]?poly|cut (?:the )?(?:tri|triangle|poly) count in half|decimate {THING})', t):
        return dict(action='low')
    if m := re.fullmatch(rf'mirror(?: {THING})?(?: {AXIS})?', t):
        return dict(action='mirror', axis=(m[1] or 'x').upper())
    if m := re.fullmatch(rf'(?:paint|make|color|colour|give) {THING} (?:a )?(?:(matte|metallic|metal|glossy) )?({COLOR})(?: (metal|metallic))?(?: material)?', t):
        if not (m[1] and m[3]):
            return dict(action='material', color=m[2], finish=m[1] or m[3] or '')
    if (m := re.fullmatch(rf'(?:paint|make|color|colour|give) {THING} (?:a )?((?:matte|metallic|metal|glossy) )?([a-z]+(?:[ -][a-z]+){{0,3}})', t)) and (rgb := shade(m[2])) and set(re.findall('[a-z]+', m[2])) & set(SHADES):
        return dict(action='material', color=m[2], finish=(m[1] or '').strip(), rgb=rgb)
    if re.match(rf'{MOVE} ', t):
        t = SIGNED_AXIS.sub(lambda m: SIGNED[1 if m[1] == 'positive' else -1, m[2].upper()], t)
    t = numbers(t, transform=re.match(rf'(?:{MOVE}|scale|rotate|turn|spin|tilt|make) ', t))
    if m := re.fullmatch(rf'extrude (?:(?:the )?(top) face(?: up)?|(?:this|that|the selected) face|{THING})(?: by)? ({N}) ?({UNIT})?', t):
        return dict(action='extrude', top=bool(m[1]), **distance(m[2], m[3])) if float(m[2]) else None
    if m := re.fullmatch(rf'bevel(?: ({THING}|(?:this|that|the selected) edge|(?:these|those|the selected) edges))?(?: (?:by )?({N}) ?({UNIT})?)?(?: (?:with )?(\d+) segments?)?', t):
        width = distance(m[2] or '.02', m[3])
        if 0 < width['value'] <= 100 and 1 <= int(m[4] or 2) <= 12:
            return dict(action='bevel', edges=(m[1] or '').endswith(('edge', 'edges')), segments=int(m[4] or 2), **width)
    if cmd := transform(t):
        if 0 < abs(cmd['value']) <= 10000 and (cmd['action'] != 'scale' or .001 <= cmd['value'] <= 100):
            return cmd
