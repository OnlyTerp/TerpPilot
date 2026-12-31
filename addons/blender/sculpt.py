"""From the local user's wish to props in Blender. The brain chooses from the library there. It never sends code or destinations."""
import json
import re
import time

from .review import connected, plainer, review, solids
from .order import BEYOND, MOVES, NAME, THINGS, UNMODELED, WHEN, central, check, counted, decorated_book, excused, motion_text, moving, named, paint, plain, shaped, subject, said as named_in, lacking, spaced, told, trimmed, whole
from .spoken import LEAD, numbers
from .truth import HAS, claims, made_of, parts, proof, shape, sizes, subject as subject_of

FORMATS = r'fbx|glb|gltf|obj'
OTHERS = r'stl|dae|usd[acz]?|blend|3ds|ply|abc|collada'
THING = '|'.join(words for _, words in THINGS)
BRIEF = '''You set up game props in Blender for a user. A library of finished low-poly models does the modelling: you only choose. Answer with one JSON object and nothing else.
{"items": [{"model": "tree", "kind": "oak", "count": 5, "size": {"height": 5}, "colors": {"bark": "4b2f22"}}], "arrange": "grove"}

An item has: model, kind, count, and only if it matters:
size: metres, one or more of width, depth, height. Name only what the user said. Without it the model has its usual size.
vary: ["height", 3, 5] for a set whose sizes range from 3 to 5 metres.
colors: six hex digits for a part of that model, plus m for metal, g for polished, e for glowing. A color the user gives to one part belongs to that part alone: with "deep brown bark" the leaves stay as they are. A list of colors goes round the set: "roof": ["b8513a", "4a6d8c"]. If he describes a mood (pastel, sandy, muted), color the main parts of every item to match.
options: the switches listed with the model.
action: a list from open (the lid of a chest or crate, a door, a gate), spin, swing (a weapon slashes, a hanging thing sways), thrust (a spear), hover (floats up and down), sway. Only what he asked for. With it, if he said so: degrees, seconds, travel (metres up and down), lift (metres above the ground).
place: "centre" for what stands in the middle of a square. on: the model it stands on or hovers over, another item: {"model": "gem", "on": "pedestal"}.

arrange: single, row, ring, grove (a loose group), or square (a village or town square, plaza, market: houses around a middle, paved, with paths, trees, lamps and small things that are added by themselves).
across: metres from edge to edge, only for a whole place. ground: cobble (paving and grass), grass, sand, snow, stone or none. paving: a color for the paving, or a list of colors for segments. In a village cottages come by themselves: roofs is a list of colors for them and walls one color, if he describes the colors of the place. mood: forest, desert, snow or night, only if he asks for such a place or time; it tints everything. A set of trees or a single prop has ground none unless he asks.

Library (usual width x depth x height in metres):
LIBRARY

A tree without a species is an oak, bare is only for dead ones. If the library has a model for it, use it, also when the name differs (treasure box: chest, saber or scimitar: sword curved, church: house chapel, street lamp: lantern post, crystal: gem shard, flower garden: planter bed).
Never substitute something similar. For ANY object not in the library, design its recognizable silhouette from solids under new. Start by picturing the real object: state its overall width, depth, height and where the identifying features attach in "outline". Then build to those proportions. Example, a tabletop fan:
{"outline":"0.36 wide, 0.20 deep, 0.48 tall; a vertical hoop centered above a flat base with a Y of blades visible from the front","new":[{"name":"tabletop fan","core":7,"parts":[
"base:box 205461 0 0 .02 .26 .20 .04",
"post:rod 2b7080 0 .03 .035 0 .03 .30 .045",
"motor:cylinder 2b7080 0 .03 .30 .11 .11 .14 90 0 0",
"rim:ring 194553 0 0 .30 .36 .36 .045 90 0 0",
"upper:ball e9ce84 0 -.04 .37 .065 .024 .152",
"left:ball e9ce84 -.061 -.04 .265 .065 .024 .152 0 60 0",
"right:ball e9ce84 .061 -.04 .265 .065 .024 .152 0 -60 0",
"hub:cylinder d49749 0 -.054 .30 .065 .065 .032 90 0 0",
"button:box e3ad41 .075 -.04 .044 .03 .035 .012",
"footL:box 183138 -.09 0 .005 .06 .16 .01",
"footR:box 183138 .09 0 .005 .06 .16 .01"]}]}
Each part: unique_id:shape RRGGBB centerX centerY centerZ width depth height then optional turns rx ry rz degrees about its center. Metres. Front -Y, right +X, UP +Z. Shapes: box, ball, cylinder, cup (open top), cone (points UP), stump (narrows above), gem, ring (flat XY; rx=90 stands in XZ), roof, arch (filled).
Use plain bodies unless asked for decoration. For a vessel of small things use an upright cup and one solid per piece inside it; repeated pieces settle automatically.
For angled or sideways parts use endpoints instead: id:rod RRGGBB startX startY startZ endX endY endZ diameter. rod=cylinder, beam=square bar, tip=cone pointing FROM start TO end. Bend with successive short rods. Use distinctive proportions, connected overlapping parts, thickness at least .002 m. Put the main connected silhouette first; core is how many parts it takes before details. Add the requested details in contrasting colors. Aim for 8-24 parts. Use count for identical copies, not stacked parts. For motion put + before a moving shape and give "motion":["open" or "spin", axis, degrees, pivot x, y, z].
If the user does not ask for a new 3D thing, answer {"decline": true}.

Roblox measures in studs: 1 stud is 0.28 metres.

Every thing he names has to be in items or in new. What you cannot do at all goes into "missing": ["a moat"], he is told.

The request: '''


VERB = (r"(?:make|create|build|model|sculpt|design|craft|generate|draw|give me|get me|put together|assemble|lay out|set up|produce|forge|whip (?:me )?up|mock up|let(?:'s| us) (?:make|build|create|do|have)|throw together|cook up|spawn|show me|how about|add|construct|place|"
        r"i(?:'d| would)? (?:really |just )?(?:need|want|like|love)|need|want|(?:can|could|may) (?:i|we) (?:get|have)|we need)")
# "For my Unity tavern scene, could you make ..." and "I'm building a game in Godot; please model ..."
BEFORE = re.compile(rf"(?i)^.{{3,160}}?(?:[,;:.!]| and(?= (?:i )?(?:need|want)\b)) *(?=(?:(?:so|and|now|please|kindly|can you|could you|would you|will you)[, ]+)*{VERB}\b)")


FILLER = re.compile(r"(?i)\b(?:u+h+m*|u+m+|e+r+m*|hm+|mm+)\b[,. ]*")
OPENING = re.compile(r"(?i)^(?:(?:hey|hi|hello|ok(?:ay)?|so|well|now|right|alright|yeah|yes|like|look|listen|you know|terp\w*)[, ]+|(?:would|will|can|could) you (?:(?:please|kindly|maybe|just|quickly|possibly|perhaps) )*(?:like to )?|"
                     r"(?:i was wondering if|do you think|any chance|maybe) you (?:can|could) |please )+")
# A new thing, whatever it is called. What belongs to the work in Blender itself is no thing: a camera, a copy, a bevel
MAKING = r"(?:make|create|build|model|sculpt|design|craft|forge|whip (?:me )?up|cook up|put together)"
WORKSHOP = r"(?:materials?|shaders?|textures?|cameras?|lights?|suns?|renders?|previews?|animations?|keyframes?|copy|copies|duplicates?|backups?|versions?|variants?|windows?|views?|viewports?|collections?|layers?|modifiers?|uvs?|maps?|unwraps?|rigs?|armatures?|bones?|selections?|groups?|curves?|empt(?:y|ies)|cubes?|planes?|cones?|cylinders?|" \
           r"(?:uv|ico) spheres?|spheres?|torus|circles?|grids?|holes?|cuts?|loops?|faces?|edges?|vert(?:ex|ices)|bevels?|insets?|files?|folders?|lists?|plans?|names?|changes?|difference|mess|mistakes?|jokes?|songs?|calls?|pictures?|images?|photos?|screenshots?|poems?|reports?|passes?|start|bit|lot|scripts?|add-?ons?)"


CHECK = '''CHECK. A 3D asset was put together for a wish. Compare them.
The wish: ORDER
What was built:
BUILT
Which THING, NUMBER of things or MOTION does the wish name that is not there? Colors, materials, sizes, style, mood, the engine, the export and key presses are checked elsewhere: never name them.
Answer with one line: NONE, or at most three short phrases with commas between them, such as: blue runes, a second bench'''


def wish(text):
    """His sentence, if it asks for something new to be made here. None leaves it to others."""
    if not text or len(text) > 500:
        return None
    text = OPENING.sub('', FILLER.sub('', text.strip()))
    text = text.replace('’', "'")
    if not re.match(rf"(?i)(?:{LEAD.pattern[4:]})?{VERB}\b", text):
        text = BEFORE.sub('', text) + ('' if re.search(r'(?i)\b(?:roblox|godot|unity)\b', BEFORE.sub('', text)) else ' for ' + m[1] if (m := re.search(r'(?i)\b(roblox|godot|unity)\b', text)) else '')
    text = OPENING.sub('', text)
    if not re.search(r'(?i)\?|\b(?:how|what|why|which|who|should|help|tell|explain)\b', text):
        text = re.sub(r"(?i)^i(?:'m| am) (?:building|making|creating|designing) (?=an? )", 'make ', text)
    t = LEAD.sub('', ' '.join(text.split()).rstrip('.?!')).casefold()
    t = re.sub(r'^my (?:[\w-]+ ){1,5}?needs (?=an?\b|some\b|\w+ )', 'i need ', t)
    wear = re.fullmatch(r'(?:make|give) (?:this|the|my|that) ([\w.-]{1,48}) (?:look |a )?(?:worn|weathered|battle[ -]worn|aged)(?: look)?', t)
    if wear:
        return dict(wear=wear[1], engine='', export=False)
    target = re.findall(r'\b(roblox|godot|unity)\b', t)
    if len(set(target)) > 1:
        return None
    t, leading = re.subn(r'^export (?=an?\b|some\b|\w+ )(?!this|that|it\b|the\b|them)', 'make ', t)        # "export a group of trees" makes one first
    export = bool(leading)
    if m := re.search(rf'[ ,;]*(?:and |then |please )*\b(?:export|save|deliver)\w*\b(?: (?:it|them|this|all|the|model|mesh|asset|for|to|godot|unity|roblox|studio|as|in|an?))* \.?({FORMATS}|{OTHERS})\b(?: (?:file|format|model|mesh|asset))?s?', t):
        export = {'gltf': 'glb'}.get(m[1], m[1])
        t = t[:m.start()] + t[m.end():]
    elif m := re.search(rf'[ ,]*\b(?:as|in) (?:an? )?\.?({FORMATS})\b(?: (?:file|format))?', t):
        export = {'gltf': 'glb'}.get(m[1], m[1])
        t = t[:m.start()] + t[m.end():]
    elif re.search(r'\bexport\w*\b', t):
        export, t = True, re.sub(r'[ ,]*(?:and |then )*\bexport\w*(?: (?:it|them|this|all))?\b', '', t)
    if re.search(r"https?:|[\\`]|\b(?:never|don't|do not|delete|replace|script|python|upload|publish|send|email|mail|file|download|overwrite|save|instructions?|tutorial|website|logo|video|code|spreadsheet|document|note|reminder)\b", t):
        return None
    if not re.match(rf"(?:{VERB}|an?|some|\d+|low[ -]poly|(?:in|for) (?:roblox|unity|godot))\b", numbers(t)):
        return None
    if not target and not re.search(rf'\b(?:blender|game|mesh|3d|low[ -]poly|asset|props?|scene|village|plaza|square|{THING})\b', t):
        making = VERB if re.search(r'\b(?:with (?:an?|two|three|four|thick|thin)|shaped|in the shape of|made of|lying flat|standing upright|on its side)\b', t) else MAKING
        new = re.match(rf"{making} (?:me |us )?(?:an?|some|another|\d+) (?!(?:bit|little|lot|touch) (?:\w+er|more|less|to)\b)([\w' -]+?)(?= (?:with|that|which|for|in|on|at|and|whose|out of|made)\b|[,.;]|$)", numbers(t))
        if not new or re.search(rf'\b{WORKSHOP}$', new[1]):
            return None
    if re.match(r"(?:i(?:'d| would)? (?:really |just )?)?\w+ (?:this|that|it|my|selected|the|these|those|to (?!have|get|see))\b", t) and not re.match(r'\w+ (?:this|the) scene\b', t):
        return None
    return dict(engine=target[0] if target else '', wear='', export=export)


def library(catalog):
    lines = []
    for name, m in catalog.items():
        kinds = ', '.join(f"{k} {' x '.join(f'{v:g}' for v in size)}" for k, size in m['kinds'].items())
        lines.append(f"{name}: {kinds}. Colors: {', '.join(m['colors'])}." + (f" Options: {', '.join(m['options'])}." if m['options'] else ''))
    return '\n'.join(lines) + ('\nOptions are true or false, but: shield design is plain, cross, stripe or quarters; cart load is hay, apples or pumpkins; chest front is plain, gems, star, moon or cross; '
                               'sword blade is the length of the blade alone in metres (then give no size).')


ITEM = 'model kind count size vary exact colors options action degrees travel seconds lift place on'.split()
NEW = 'name parts motion count vary size action degrees travel seconds lift'.split()
SHINE = re.compile('[0-9a-f]{6}[mge]?')


def tidy(thing, allowed, model=None):
    """Drops what a model made up around the design. What is left is checked in Blender."""
    said = thing.pop('action', None)
    if isinstance(said, dict):                # {"hover": true, "travel": .1}
        for key in ('degrees', 'travel', 'seconds', 'lift'):
            if type(said.get(key)) in (int, float):
                thing.setdefault(key, said[key])
        said = [k for k, v in said.items() if v] + [v for v in said.values() if isinstance(v, str)]
    if said := re.findall(r'open|spin|swing|thrust|hover|sway', json.dumps(said or '')):
        thing['action'] = list(dict.fromkeys(said))
    for key in [k for k, v in thing.items() if k not in allowed or v is None or v in ('', [], {}) or k in ('degrees', 'travel', 'seconds', 'lift') and not v]:
        del thing[key]
    if thing.get('size') and not isinstance(thing['size'], dict):
        del thing['size']
    if model:
        colors, said = {}, thing.pop('colors', None)
        for part, value in (said if isinstance(said, dict) else {}).items():
            codes = [str(v).lower().lstrip('#') for v in (value if isinstance(value, list) else [value])]
            codes = [c for c in codes if SHINE.fullmatch(c)]
            if part in model['colors'] and codes:
                colors[part] = codes if len(codes) > 1 else codes[0]
        said = thing.pop('options', None) or {}
        said = {k: True for k in said if isinstance(k, str)} if isinstance(said, list) else said if isinstance(said, dict) else {}
        options = {k: v for k, v in said.items() if k in model['options'] and (type(v) is bool) == (k not in ('design', 'load', 'blade', 'front', 'rotors'))}
        thing.update({k: v for k, v in (('colors', colors), ('options', options)) if v})


CAN = ('Nothing added: your AI said it cannot build that one. I can make trees, chests, crates, swords, axes, shields, potions, lanterns, drones, scrolls, carts, cottages or a whole village square, '
       'and simple things from plain solids. Say it with one of those, or describe its shape.')


class Declined(RuntimeError):
    """The planner could not even approximate the request."""


def attachments(order, design):
    """Bind only named, separate static props. Keep the existing library-only layout rules."""
    if not design.get('new') or design.get('arrange', 'single') != 'single':
        return
    things = design.get('items', []) + design['new']
    if len(things) < 2 or any(t.get('count', 1) != 1 or t.get('action') or t.get('on') for t in things):
        return
    text = plain(order)
    mentions = []
    for i, thing in enumerate(things):
        if 'model' in thing:
            mentions.extend((a, b, i) for a, b, model, _ in named_in(text) if model == thing['model'])
        else:
            name = thing['name'].lower().replace('-', ' ')
            mentions.extend((m.start(), m.end(), i) for m in re.finditer(rf'\b{re.escape(name)}\b', text))
    mentions.sort()
    links = []
    for (_, end, child), (start, _, host) in zip(mentions, mentions[1:]):
        match = re.fullmatch(r'\s+(?:wrapped |tied |resting |sitting |standing )?(on|around|in|inside) (?:top of )?(?:[\w-]+ ){0,4}', text[end:start])
        if match and child != host and not any(child in (a, b) or host == a for a, _, b in links):
            links.append([child, 'in' if match[1] == 'inside' else match[1], host])
    if links:
        design['links'] = links


def understood(text, order, catalog, again=False, labels=None):
    """The design in an answer, mended where his words are plain. ValueError says what the brain has to change."""
    try:
        # ".4" is no number in JSON, and what comes after the object does not count
        design = json.JSONDecoder().raw_decode(re.sub(r'(?<=[:\[, -])\.(?=\d)', '0.', text[text.index('{'):]))[0]
    except ValueError:
        raise ValueError('Answer with one JSON object only.') from None
    if design.get('decline'):
        if again:
            raise Declined(CAN)
        raise ValueError('He does want a new 3D thing. If the library has no model for it, build it from solids under new.')
    if isinstance(design.get('items'), list):  # solids he put among the models
        own = [i for i in design['items'] if isinstance(i, dict) and not i.get('model') and i.get('parts')]
        if own:
            design['items'] = [i for i in design['items'] if i not in own]
            design['new'] = [*(design.get('new') or []), *own]
    design.pop('decline', None)
    things = design.get('items', []), design.get('new', [])
    if not all(isinstance(q, list) and all(isinstance(i, dict) for i in q) for q in things) or not any(things):
        raise ValueError('Put at least one thing into items or new. The answer was empty.')
    for key in set(design) - set('items new arrange across ground paving seed fill mood roofs walls missing decline'.split()):
        del design[key]
    if isinstance(design.get('paving'), str):
        design['paving'] = design['paving'].lower().lstrip('#')
    if not all(SHINE.fullmatch(str(c)) for c in (design['paving'] if isinstance(design.get('paving'), list) else [design.get('paving') or '000000'])):
        del design['paving']
    if isinstance(design.get('walls'), list):
        design['walls'] = (design['walls'] or [''])[0]
    for key in ('roofs', 'walls'):
        codes = [str(c).lower().lstrip('#') for c in (design.get(key) if isinstance(design.get(key), list) else [design.get(key)])]
        design[key] = (codes if key == 'roofs' else codes[0]) if all(SHINE.fullmatch(c) for c in codes) else None
    for key in ('across', 'ground', 'paving', 'arrange', 'mood', 'roofs', 'walls'):
        if not design.get(key):
            design.pop(key, None)
    own = {str(n.get('name')) for n in things[1]}
    things[0][:] = [i for i in things[0] if i.get('model') in catalog or i.get('model') not in own]     # what he builds under new, named a second time
    for item in things[0]:
        if item.get('model') not in catalog and (known := {m for *_, m, _ in named_in(str(item.get('model')).replace('_', ' ').lower())} & set(catalog)):
            item['model'] = min(known)        # "flame shortsword" is the sword
        if item.get('model') not in catalog:
            raise ValueError(f'There is no model {item.get("model")!r}, so it cannot be in items. Build it from solids under new, with a name and parts. If there are several, give that entry a count.')
        tidy(item, ITEM, catalog.get(item.get('model')))
        if item.get('kind') not in catalog[item['model']]['kinds']:
            item.pop('kind', None)
    skipped = []
    for new in things[1]:
        new['name'] = new['name'].replace('_', ' ').strip()
        if len(things[1]) == 1 and re.search(rf"\bpair of (?:[\w-]+ )*{re.escape(new['name'])}(?:es|s)\b", order, re.I):
            new.setdefault('count', 2)
        turned = re.search(r'"motion": ?(\[[^\]]*\])', ' '.join(map(str, new.get('parts') or [])))
        new['parts'] = solids(new, labels if labels is not None else {}, skipped)
        base = new.get('base')
        tidy(new, NEW)
        if labels and re.search(r'\b(?:glass|clear|transparent)\b', order, re.I):
            names = labels[new['name']][0]
            clear = [j for j, (name, row) in enumerate(zip(names, new['parts']))
                     if row[0] == 'cup' or re.search(r'glass|pane(?!l)|window|lens|transparent', name, re.I)]
            if not clear:
                clear = [j for j, name in enumerate(names) if name.lower() in ('body', 'wall', 'walls', 'shell')]
            if clear:
                new['clear'] = clear
        # A planner may put the overall dimensions here. They are not a model name.
        if again and isinstance(base, str) and base:
            if catalog.get(base, {}).get('base') and len(new['parts']) <= 6:
                new['base'] = base
            else:
                skipped.append('base ' + base[:40])
        if turned:
            new.setdefault('motion', json.loads(turned[1]))
        said = new.pop('motion', None)        # kind, axis, degrees and pivot. Without marked parts the whole of it moves
        if isinstance(said, list) and len(said) == 6 and said[0] in ('open', 'spin') and any(p[2] for p in new['parts']):
            try:
                numbers_ = [float(v) for v in said[2:]]
            except (TypeError, ValueError):
                continue
            if str(said[1]).upper() in ('X', 'Y', 'Z') and 0 < abs(numbers_[0]) <= 360:
                new['motion'] = [said[0], str(said[1]).upper(), *numbers_]
    if skipped:
        design['missing'] = (design['missing'] if isinstance(design.get('missing'), list) else []) + skipped
    for item in things[0]:                    # his words decide what is dead and what is a crescent
        if item.get('kind') == 'bare' and not re.search(r'(?i)\b(?:bare|dead|leafless|withered|burnt|burned|charred|spooky|haunted|winter)\b', order):
            item['kind'] = 'oak'
    named(order, design)
    trimmed(order, design)
    have = '|'.join(words for model, words in THINGS if model in {i.get('model') for i in things[0]})
    own = ' '.join(HAS.get(i.get('model'), '') for i in things[0]).split()      # the bucket of the well, the wheels of the cart
    if own and things[1]:
        design['new'] = things[1][:] = [n for n in things[1] if (re.findall('[a-z]+', str(n.get('name', '')).lower()) or [''])[-1].rstrip('s') not in own]
        if not design['new']:
            del design['new']
    if have and things[1]:                    # the same thing a second time, or something he never spoke of
        design['new'] = [n for n in things[1] if not re.search(rf'\b(?:{have})\b', str(n.get('name', '')).lower())
                         and any(w.rstrip('s') in order.lower() for w in re.findall(r'[a-z]{3,}', str(n.get('name', '')).lower())[-1:])]
        if not design['new']:
            del design['new']
    there = {i.get('model') for i in things[0]}
    for item in things[0]:
        beside = re.search(r'\b(?:next to|beside|besides|near|around|behind|in front of|left of|right of|close to)\b', plain(order))
        upon = re.search(r'\b(?:on(?! the (?:left|right|side))|onto|upon|atop|above|over|in(?:side|to)? (?:it|the|a|an)|floating|hover\w*)\b', plain(order))
        if item.get('on') not in (None, 'all', *there) or item.get('on') and beside and not upon:
            del item['on']
    subject(order, design, catalog, again)
    check(order, design, catalog, again, labels)
    if design.get('arrange') == 'square' and re.search(r'\b(?:village|town|hamlet|settlement) (?:\w+ ){0,2}(?:square|plaza|cent(?:er|re)|market\w*|scene)\b|\ban? (?:[\w-]+ ){0,3}(?:village|hamlet|town|settlement)\b', order, re.I):
        design['homes'] = True
    paint(order, design, catalog)
    whole(order, design, catalog)
    made_of(order, design, catalog)
    if n := counted(plain(order), r'(?:rotors?|propellers?)'):
        for item in things[0]:
            if item.get('model') == 'drone' and 3 <= n <= 8:
                item['options'] = {**(item.get('options') or {}), 'rotors': n}
    shaped(order, design)
    for item in things[0]:                    # a ball alone has one color, the one in rings has two
        if item.get('model') == 'orb' and item.get('kind') == 'plain' and 'metal' in (item.get('colors') or {}) and len(re.findall(rf'\b{NAME}\b', plain(order))) > 1:
            item['kind'] = 'floating'
    central(order, design)
    moving(order, design, catalog)
    sizes(order, design, catalog)
    spaced(design, catalog)
    # A wrap belongs on the body, not laid out as a second prop. Only the unmodified default body can be reused.
    if len(design.get('items', [])) == len(design.get('new', [])) == 1 and re.search(r'\b(?:wrapped|tied|fastened|wound) around (?:it|the|its)\b', order, re.I):
        item, detail = design['items'][0], design['new'][0]
        base = item['model']
        if (catalog[base].get('base') and set(item) <= {'model', 'kind', 'count'} and item.get('kind') in (None, next(iter(catalog[base]['kinds'])), 'spellbook')
                and item.get('count', 1) == detail.get('count', 1) == 1 and not detail.get('base') and len(detail['parts']) <= 12):
            detail['base'] = base
            design.pop('items')
    for detail in design.get('new', []):
        if detail.get('base') == 'book' and decorated_book(plain(order)):
            detail['base_kind'] = 'spellbook'
    attachments(order, design)
    return design


def compact_prompt(catalog):
    bases = [f"{name} {next(iter(info['kinds'].values()))}" for name, info in catalog.items() if info.get('base')]
    if not bases:
        return ''
    return ('\nFor new props use only 1-6 connected named solids now. Prefer a matching library body plus the identifying details. '
            'Put "base" (one listed model name, never dimensions) inside new beside "name" and "parts", NOT in items. Omit base if none fits. '
            'Bodies centered on the ground at (0,0,0), width depth height in metres: ' + ', '.join(bases))


def build(addon, window, order, spec):
    """(what to tell him, the mark that takes it back)"""
    def send(action, **args):
        if addon.halt.is_set():
            raise RuntimeError('Stopped the Blender build.')
        reply = addon.exchange(window.at, dict(action=action, **args))
        if reply.get('error'):
            raise RuntimeError(reply['error'])
        return reply
    if spec['export'] and not re.fullmatch(FORMATS, str(spec['export'])) and spec['export'] is not True:
        raise RuntimeError(f"I cannot export {spec['export'].upper()}. Say it again with FBX, GLB or OBJ.")
    begun = send('begin', wear=spec['wear'])
    ticket = begun['ticket']
    if 'catalog' not in begun:
        raise RuntimeError('Blender still has the old TerpPilot add-on. ' + addon.setup())
    if spec['wear']:
        drafted = send('draft', ticket=ticket, design=dict(wear=spec['wear'], level=2), engine='')
        if drafted.get('problem'):
            raise RuntimeError(drafted['problem'])
        shown = send('picture', ticket=ticket)['say']
        done = send('install', ticket=ticket, export=spec['export'])
        return done['say'] + ' ' + shown, done.get('mark')
    catalog = begun['catalog']
    brain = addon.host.brain('deep')
    first = BRIEF.replace('LIBRARY', library(catalog)) + order
    question, plan, why, shown, absent, asked_again = first, '', '', '', [], False
    deadline = time.monotonic() + 48
    left = 3
    while left:
        left -= 1
        try:
            plan = brain.ask(question)['text']
            labels, caveat = {}, ''
            design = understood(plan, order, catalog, bool(why), labels)
            thin = None
            if (not why and left and not design.get('items') and len(design.get('new', [])) == 1 and len(design['new'][0]['parts']) == 1
                    and not design['new'][0].get('base') and re.search(r'\bwith\b', order, re.I) and (hint := compact_prompt(catalog))):
                # An optional refinement cannot cost him the only usable shape.
                left -= 1
                try:
                    refined = brain.ask(first + '\nThis single solid lacks the requested details:\n' + plan[:6000] + hint)['text']
                    ids = {}
                    better = understood(refined, order, catalog, True, ids)
                    if not better.get('items') and len(better.get('new', [])) == 1 and (better['new'][0].get('base') or len(better['new'][0]['parts']) > 1):
                        thin = design, labels
                        design, labels = better, ids
                except (ValueError, TypeError, AttributeError, KeyError, TimeoutError, ConnectionError, Declined):
                    caveat = 'this is only the plain shape'
            lost = design.pop('missing', None) or []
            absent = []
            if not design.get('new'):         # only the picture shows what the named solids actually make
                answer = brain.ask(CHECK.replace('ORDER', order).replace('BUILT', told(design, catalog)))['text'].strip()
                absent = lacking(answer, design, catalog, order)
            if absent and not asked_again:    # one more try with that in mind. What is still missing then, he is told
                asked_again, left, why = True, max(left, 1), ''
                question = (first + '\n\nYour last answer was:\n' + plan[:6000] + '\nThis is missing from it: ' + ', '.join(absent) +
                            '.\nKeep the models that are there. Add what the library or new can do and answer with the whole JSON object. If it cannot be done, give the same answer again.')
                continue
            drafted = send('draft', ticket=ticket, design=design, engine=spec['engine'])
            spoken_for = any(c['role'] == 'size' and subject_of(c, design) == 'place' for c in claims(order))      # he said how large the place is
            while str(drafted.get('problem')).startswith('No free place') and (design.get('across') or 24) < 60:
                design['across'] = round((design.get('across') or 22) * 1.25)
                drafted = send('draft', ticket=ticket, design=design, engine=spec['engine'])
            if drafted.get('problem') and design.get('new'):
                simple = plainer(design, labels)
                if simple != design:
                    trial = send('draft', ticket=ticket, design=simple, engine=spec['engine'])
                    if not trial.get('problem'):
                        design, drafted = simple, trial
                        caveat = 'this is a plainer model, not the full design'
                if 'touch nothing' in str(drafted.get('problem')):
                    compact = connected(design)
                    trial = send('draft', ticket=ticket, design=compact, engine=spec['engine'])
                    if not trial.get('problem'):
                        design, drafted = compact, trial
                        caveat = 'this is a plainer model; I moved loose parts into contact'
            if drafted.get('problem') and thin:
                design, labels = thin
                lost = design.pop('missing', None) or []
                caveat = 'this is only the plain shape'
                drafted = send('draft', ticket=ticket, design=design, engine=spec['engine'])
            if drafted.get('problem') and not left and design.get('items') and design.get('new'):
                lost = [*(lost if isinstance(lost, list) else [lost]), *(str(n['name']) for n in design.pop('new'))]
                design.pop('links', None)
                drafted = send('draft', ticket=ticket, design=design, engine=spec['engine'])     # what the library has, without what does not hold
            if drafted.get('problem'):
                raise ValueError(drafted['problem'])
            if 'made' not in drafted:
                raise RuntimeError('Blender still has the old TerpPilot add-on. ' + addon.setup())
            wrong = proof(order, design, catalog, drafted['made'], drafted['wide'], drafted['near'], drafted.get('faces', 0))
            for _ in range(3):                # houses that had to shrink: the place grows, if he did not say how large it is
                if not wrong or design.get('arrange') != 'square' or spoken_for:
                    break
                tried = dict(design, across=min(200, drafted['wide'] * 1.3))
                again = send('draft', ticket=ticket, design=tried, engine=spec['engine'])
                if again.get('problem'):
                    drafted = send('draft', ticket=ticket, design=design, engine=spec['engine'])
                    break
                better = proof(order, tried, catalog, again['made'], again['wide'], again['near'], again.get('faces', 0))
                if len(better) >= len(wrong):
                    drafted = send('draft', ticket=ticket, design=design, engine=spec['engine'])
                    break
                design, drafted, wrong = tried, again, better
        except (ValueError, TypeError, AttributeError, KeyError) as exc:
            why = str(exc) if isinstance(exc, ValueError) else 'The answer had another form than asked for.'
            question = first + '\n\nYour last answer was:\n' + plan[:6000] + '\nThat does not work: ' + why + '\nAnswer with the whole corrected JSON object.'
            question += compact_prompt(catalog)
            continue
        names = ' and '.join(str(n['name']) for n in design.get('new', []))
        restore = False
        if names:
            eyes = addon.host.approve(f'Let your AI look at the new {names}?'[:200], 'It sees only four views of the new model and up to two comparisons if it needs fixing. Nothing else from your scene.')
            if not eyes:
                shown = send('picture', ticket=ticket)['say']
                raise RuntimeError(f'Nothing added: the {names} is new and nobody looked at it. ' + shown)

            def compare(trial):
                return send('draft', ticket=ticket, design=trial, engine=spec['engine'], compare=True)

            design, drafted, fault, restore = review(brain, order, design, labels, drafted, compare, deadline, catalog)
            bases = [n['base'] for n in design['new'] if n.get('base')]
            caveat = '; '.join(filter(None, [caveat, 'built on the library ' + ', '.join(bases) if bases else '', fault]))
            wrong = proof(order, design, catalog, drafted['made'], drafted['wide'], drafted['near'], drafted.get('faces', 0))
        shown = send('picture', ticket=ticket, **({'best': True} if restore else {}))['say']
        done = send('install', ticket=ticket, export=spec['export'])
        missing = ' and '.join(dict.fromkeys(BEYOND.findall(order.lower())))
        gone = [w for w in (lost if isinstance(lost, list) else [lost]) if isinstance(w, str) and 2 < len(w) < 60 and len(w.split()) < 8 and not re.search(r'(?i)\b(?:export\w*|import\w*|unity|godot|roblox|engine|library|low-poly|style|material|metal|finish|colou?rs?)\b|\bgems\b(?=.*gems\d?$)', w + ' ' + ' '.join(str((i.get('options') or {}).get('front', '')) for i in design.get('items', [])))]
        if design.get('arrange') == 'square':    # paths and paving belong to it
            gone = [w for w in gone if not re.search(r'(?i)\b(?:paths?|plaza|paving|cobble\w*|roads?|lanes?)\b', w) and not (re.search(r'(?i)\b(?:stream|river|creek|brook|water)\b', w) and any(i.get('model') == 'bridge' for i in design.get('items', [])))]
        have = {i.get('model') for i in design.get('items', [])}
        gone += [w for w in UNMODELED.findall(plain(order)) if w.rstrip('s') not in json.dumps(design).lower() and not (w.startswith('chimney') and 'house' in have) and w not in ' '.join(gone) and not have & excused(plain(order), have)]
        if re.search(r'\b(?:slid(?:es|ing)|lifts? off)\b[^.]*\b(?:lid|cover)|\blid\b[^.]*\bslid(?:es|ing)\b', order.lower()) and have & {'chest', 'crate'} and 'slid' not in ' '.join(gone):
            gone.append('a sliding lid (it opens on its hinge)')
        gone += [w for w in absent if not any(set(re.findall('[a-z]{4,}', w.lower())) & set(re.findall('[a-z]{4,}', g.lower())) for g in [*gone, missing])]
        still = not any(t.get('action') for t in design.get('items', []) + design.get('new', []))
        if still and (asked := WHEN.search(order.lower())) and not missing:
            missing = asked[0]
        if still and not missing and design.get('arrange') != 'square' and (asked := next((m for _, words in MOVES for m in [re.search(rf'\b(?:{words})\b', plain(motion_text(order)))] if m), None)):
            missing = asked[0]
        gone += [w for w in parts(order, design, catalog) + shape(order, design) if w.rstrip('s') not in ' '.join(gone + [missing]).lower()]
        if names:
            detail = '; '.join(filter(None, [caveat, *wrong, f'I left out "{missing}"' if missing else '', 'missing ' + ', '.join(dict.fromkeys(gone)) if gone else '']))
            # The mesh and any export were checked. A visual judgment is not proof of a match.
            words = f'Added my best try at the {names}' + (': ' + detail if detail else '') + '.'
            if spec['export']:
                words += ' ' + done['say']
            return addon.host.result('unsure', words + ' ' + shown), done.get('mark')
        words = ' '.join(filter(None, [done['say'], f'Not as you said: {"; ".join(wrong)}.' if wrong else '', f'I left out "{missing}": that is up to your engine.' if missing else '', f'Not in it: {", ".join(dict.fromkeys(gone))}.' if gone else '', shown]))
        if wrong or missing or gone:
            words = addon.host.result('unsure', 'Library ' + ', '.join(sorted(have)) + ': ' + words)
        return words, done.get('mark')
    # what the brain was told to do about it is not for him
    told_him = ' '.join(s for s in re.split(r'(?<=[.!]) ', why) if not re.match(r'(?:Build|Do not|Put|Answer|If|Let|Set|Use|Otherwise|There is no model|A color|The answer)\b', s))
    detail = (told_him or 'your AI found no way to build that').rstrip('.')
    raise RuntimeError(f'Nothing added: {detail}.' + (' ' + shown if shown else ''))


