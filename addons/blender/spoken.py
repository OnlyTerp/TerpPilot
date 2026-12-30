"""One complete request. A partial match must not act on the wrong axis or amount."""
import re

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
NUMBERS = {w: str(i) for i, w in enumerate(ONES)}
NUMBERS.update({w: str(i * 10) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split(), 2)})
NUMBER = re.compile(r'\b(' + '|'.join(NUMBERS) + r')\b')
N = r'-?(?:\d{1,5}(?:\.\d{1,5})?|\.\d{1,5})'
UNIT = r'(?:mm|cm|m|units?|(?:centi|milli)?met(?:er|re)s?)'
THING = r'(?:(?:this|that)(?: one| object| mesh)?|it|the (?:selection|selected (?:object|mesh)|object|mesh))'
NAME = r'[\w][\w. -]{0,60}'
AXIS = r'(?:on |along |around |about |across )?(?:the )?([xyz])(?: axis)?'
ENGINE = r'(roblox|godot|unity)'
DIRECTIONS = {'up': ('Z', 1), 'down': ('Z', -1), 'left': ('X', -1), 'right': ('X', 1), 'forward': ('Y', 1), 'back': ('Y', -1)}
# "Pick a song", "grab a coffee with Lena" and "call this meeting off" name nothing in the scene
NO_NAME = re.compile(r'(?i)(?:an?|some\w*|any\w*|my|your|me|us|another|more)\b.*|.*\b(?:with|for|from|at|under|off|back|later)\b.*')
LEAD = re.compile(r'(?i)^(?:(?:please|can you|could you|in blender|blender|no)[, :]+)+')


def numbers(t):
    t = re.sub(r'\b(this|that) one\b', r'\1', t)
    t = NUMBER.sub(lambda m: NUMBERS[m[0]], t)
    t = re.sub(r'\b([2-9])0[ -]([1-9])\b', r'\1\2', t)
    t = re.sub(r'\b(?:minus|negative) ', '-', t)
    t = re.sub(r'\b(?:a )?half(?: a)?\b', '0.5', t)
    t = re.sub(r'\b(?:a )?quarter(?: of a)?\b', '0.25', t)
    t = re.sub(r'\b(\d+ )?point (\d+)\b', lambda m: (m[1] or '0').strip() + '.' + m[2], t)
    # An immediate correction replaces just the one amount. Never discard a trailing command.
    if m := re.fullmatch(rf'([^\d,]+?)({N})([^\d,]*),? (?:no|actually|i mean),? ({N})', t):
        t = m[1] + m[4] + m[3]
    return t


def distance(amount, unit):
    unit = unit or 'units'
    divisor = 1000 if unit.startswith(('milli', 'mm')) else 100 if unit.startswith(('centi', 'cm')) else 1
    return dict(value=float(amount) / divisor, metric=not unit.startswith('unit'))


def transform(t):
    t = re.sub(rf'^(move|slide|nudge|scale|rotate|turn|spin) {THING} ', r'\1 ', t)
    if m := re.fullmatch(rf'(?:move|slide|nudge) (?:(up|down|left|right|forward|back)|{AXIS}) (?:by )?({N}) ?({UNIT})?', t):
        axis, sign = DIRECTIONS[m[1]] if m[1] else (m[2].upper(), 1)
        return dict(action='move', axis=axis, **distance(sign * float(m[3]), m[4]))
    if m := re.fullmatch(rf'(?:move|slide|nudge) (?:by )?({N}) ?({UNIT})? (?:{AXIS}|(up|down|left|right|forward|back))', t):
        axis, sign = DIRECTIONS[m[4]] if m[4] else (m[3].upper(), 1)
        return dict(action='move', axis=axis, **distance(sign * float(m[1]), m[2]))
    if m := re.fullmatch(rf'(rotate|turn|spin|scale) (?:{AXIS} )?(?:by )?({N})(?: ?(degrees?|°|turns?|times|x|%|percent))?(?: {AXIS})?', t):
        if m[2] and m[5]:
            return None
        axis, value = (m[2] or m[5] or '').upper(), float(m[3])
        if m[1] == 'scale':
            if m[4] in (None, 'times', 'x', '%', 'percent'):
                return dict(action='scale', axis=axis, value=value / 100 if m[4] in ('%', 'percent') else value)
        elif m[4] in (None, 'degree', 'degrees', '°', 'turn', 'turns'):
            return dict(action='rotate', axis=axis or 'Z', value=value * 360 if m[4] in ('turn', 'turns') else value)
    if m := re.fullmatch(rf'make {THING} ({N}) ?(?:percent|%) (bigger|larger|smaller)', t):
        return dict(action='scale', axis='', value=1 + float(m[1]) / (-100 if m[2] == 'smaller' else 100))
    if re.fullmatch(rf'(?:double {THING}|make {THING} twice as (?:big|large))', t):
        return dict(action='scale', axis='', value=2)
    if m := re.fullmatch(rf'make {THING} (0.5|0.25|double|twice) (?:the |its )?size', t):
        return dict(action='scale', axis='', value=2 if m[1] in ('double', 'twice') else float(m[1]))


COLOR = r'red|green|blue|yellow|orange|white|black|purple|pink|brown|gray|grey|silver|gold'


def copy_request(order):
    """A copy of the selection is neither a new prop nor permission to resize the original."""
    return (order and re.search(r'(?i)\bcopy\b', order) and re.search(r'(?i)\bglb\b', order)
            and re.search(r'(?i)\b(?:tall|height|high)\b', order))


def check_copy(order, command):
    """Only the user's own dimensions, material and destination, never a planner path."""
    text = numbers(order.lower())
    text = re.sub(rf'\bnot (?:{COLOR}|{N} ?{UNIT})\b', '', text)
    heights = [distance(m[1], m[2])['value'] for m in re.finditer(rf'(?<![\w.-])({N}) ?({UNIT})\b', text)]
    colors = re.findall(rf'\b(?:{COLOR})\b', text)
    folder = command['folder']
    if (not re.search(r'\bglb\b', text) or not re.search(r'\b(?:export|save)\b', text)
            or not heights or command['value'] != heights[-1] or not colors or command['color'] != colors[-1]
            or folder and not re.search(rf'(?<!\w){re.escape(folder)}(?!\w)', order)):
        raise RuntimeError('Give the color, height, GLB export and any folder name in your own request.')


def parse(text):
    if not text or len(text) > 180:
        return None
    raw = LEAD.sub('', ' '.join(text.split()).rstrip('.?!')).replace('’', "'")
    t = raw.casefold()
    if m := re.fullmatch(rf'(?i)export (?:an? )?({COLOR}) copy ({N}) ?({UNIT}) tall as glb(?: for godot)?(?: in ([\w-]{{1,48}}))?', raw):
        if not m[3].lower().startswith('unit'):
            return dict(action='gamecopy', color=m[1].lower(), value=distance(m[2], m[3].lower())['value'], folder=m[4] or '')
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
    if m := re.fullmatch(r'(?:add|create) (?:a |an )?(cube|plane|cone|cylinder|uv sphere|ico sphere|torus)(?: at the 3d cursor)?', t):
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
    t = numbers(t)
    if m := re.fullmatch(rf'extrude (?:(?:the )?(top) face(?: up)?|(?:this|that|the selected) face|{THING})(?: by)? ({N}) ?({UNIT})?', t):
        return dict(action='extrude', top=bool(m[1]), **distance(m[2], m[3])) if float(m[2]) else None
    if m := re.fullmatch(rf'bevel(?: ({THING}|(?:this|that|the selected) edge|(?:these|those|the selected) edges))?(?: (?:by )?({N}) ?({UNIT})?)?(?: (?:with )?(\d+) segments?)?', t):
        width = distance(m[2] or '.02', m[3])
        if 0 < width['value'] <= 100 and 1 <= int(m[4] or 2) <= 12:
            return dict(action='bevel', edges=(m[1] or '').endswith(('edge', 'edges')), segments=int(m[4] or 2), **width)
    if cmd := transform(t):
        if 0 < abs(cmd['value']) <= 10000 and (cmd['action'] != 'scale' or .001 <= cmd['value'] <= 100):
            return cmd
