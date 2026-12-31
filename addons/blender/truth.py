"""What he said in numbers, materials and parts, read from his sentence alone. First it is put into the design,
then it is held against what was really built and measured. What does not fit is told to him."""
import re

from .order import COLORS, NUMBER, PARTS, SNOWY, THINGS, WIDE, code, counted, family, linked, plain, said, spread
from .spoken import UNIT, distance

LENGTH = rf'({NUMBER}) ?({UNIT})\b'
SIDES = dict(tall='height', high='height', height='height', wide='width', width='width', across='width', broad='width', diameter='width', square='width',
             long='long', length='long', deep='depth', depth='depth', thick='thick', thickness='thick')
SIDE = '|'.join(SIDES)
PLACE = r'(?:village|town|market|stone|little|small) squares?|squares?|plazas?|villages?|courtyards?|marketplaces?|towns?|hamlets?|scenes?'
PIECE = r'handles?|grips?|hilts?|shafts?|poles?|roofs?|doors?|windows?|awnings?|guards?|crossguards?|pommels?|heads?|tips?|chimneys?|wheels?|legs?|steps?|bands?|runes?|stripes?'
MOVING = r'\b(?:hover\w*|bob\w*|float\w*|drift\w*|levitat\w*|ris(?:es?|ing)|up and down|lifts?|thrusts?|stabs?|lunges?|travels?|moves?|glid\w*|slid\w*|pops?|jumps?|bounc\w*)\b'
LOOSE = r'\b(?:about|around|roughly|approximately|nearly|almost|some|circa|close to|maybe|or so)\b'


def names(text):
    """(start, end, model) of each thing, place or part he names. A clock tower is no tower."""
    found = said(text) + [(m.start(), m.end(), 'place', m[0]) for m in re.finditer(rf'\b(?:{PLACE})\b', text) if not re.match(rf'.*{UNIT} $', text[:m.start()])]
    found += [(m.start(), m.end(), 'blade', m[0]) for m in re.finditer(r'\bblades?\b(?! (?:tip|edge))', text)]
    found += [(m.start(), m.end(), 'piece', m[0]) for m in re.finditer(rf'\b(?:{PIECE})\b', text)]
    return sorted(f for f in found if not any((g[0] <= f[0] and f[1] <= g[1] and g[1] - g[0] > f[1] - f[0]) or g[:2] == f[:2] and g[2] != f[2] and g[2] not in ('place', 'piece') and f[2] in ('place', 'piece') for g in found))


def claims(order):
    """Each length in his sentence: what it is about, which side, one value or two."""
    text, out, used = plain(order), [], []
    nouns = names(text)

    def add(m, values, sides, start, end):
        before, after = text[:start], text[end:]
        clause = re.split(r'[,;.]| that | which | then ', before)[-1]
        about = bool(re.search(LOOSE + r'[^,.;]{0,16}$', before) or re.match(r' or so\b', after))
        words = text[start:end]
        base = dict(values=values, about=about, words=words, under=bool(re.search(r'\b(?:under|below|at most|less than|no more than|up to|within)(?: about)? $', before)))
        if re.match(r'(?: (?:of|between)[a-z ]*)? ?(?:apart|spacing|gaps?|distance)\b', after) or re.match(r' between (?!\d)', after) or re.search(r'\b(?:spaced|spacing|gaps? of|distance of|every)\b[a-z ]{0,20}$', clause):
            return out.append(dict(base, role='apart'))
        room = re.match(r'(?: wide| square| round| long)?(?: [a-z]+)? (area|radius|circle|clearing|space|patch|plot|field|zone|footprint)\b', after)
        whole = re.search(r'\b(?:footprint|(?:in )?total|overall|altogether|whole (?:thing|scene|set|group)|everything)\b[a-z ]{0,30}$', clause)
        if room or whole or re.search(r'\b(?:within|spread over|scattered (?:over|across)) (?:an? )?(?:about |around |roughly )?$', clause):
            return out.append(dict(base, role='area', values=[v * (2 if room and room[1] == 'radius' else 1) for v in values], inside=bool(whole or re.search(r'\b(?:within|inside|in) (?:an? )?[a-z ]{0,12}$', clause))))
        if re.search(r'\b(?:hovers?|floats?|hovering|floating) at (?:about |around |roughly )?(?:a height of )?$', clause) or sides[0] is None and (re.match(r' (?:above|off|over)\b', after) or re.search(r'\b(?:above|off) the (?:ground|floor)[a-z ]{0,14}$', clause)):
            return out.append(dict(base, role='lift'))
        if sides[0] is None and re.search(MOVING, clause) and (re.search(r'\b(?:up and down|bob\w*|up|by)\b', clause) or not re.search(r'\b(?:hover(?:ing)?|floating) (?:[a-z]+ ){0,4}(?:prop|platform|drone|orb|lantern|disc|crystal|shard|cart)\b[a-z ]*$', clause)):
            return out.append(dict(base, role='travel'))
        base['sides'] = sides
        ahead = re.match(r'(?: (?!with\b|and\b|for\b|that\b|which\b|in\b|on\b|made\b|each\b)[a-z-]+){0,5}', after)[0]
        own = [n for n in nouns if n[0] >= end and n[1] <= end + len(ahead)] if re.search(r'(?:^|\b(?:an?|the|of|make|build|create|model|craft|design|me|one|single|\d+|with|and|or|this|need|want|some|few) )(?:about |around |roughly |approximately |nearly |almost |single |huge |giant |tiny |small |big |large |tall )?$', before) else []
        behind = [n for n in nouns if n[1] <= start]
        near = own[-1] if own and own[-1][2] not in ('piece', 'blade') else own[0] if own else behind[-1] if behind else None
        if near and not own and re.search(r'[,;.]', text[near[1]:start]):       # after a comma it is about the whole again
            base['whole'] = [n[2:4] for n in behind if n[2] not in ('piece', 'blade')]
            base['loose'] = True
        base.update(role='size', about_what=near[2] if near else '', noun=near[3] if near else '')
        out.append(base)

    def side(word):
        return SIDES.get(word) if word else None
    number, tail = rf'({NUMBER})(?: ?(?:{UNIT}))?', rf'(?: or so)?(?:(?: in)? ({SIDE})\b)?'
    for m in re.finditer(rf'\b{number}(?: ({SIDE}))? (?:by|x) {number}(?: ({SIDE}))?(?: (?:by|x) {number})? ?({UNIT})\b{tail}', text):
        unit = m[6]
        sizes = [distance(v, unit)['value'] for v in (m[1], m[3], m[5]) if v]
        given = [side(m[2]) or 'width', side(m[4]) or 'depth', 'height'][:len(sizes)]
        for v, s in zip(sizes, given):
            add(m, [v], [s], m.start(), m.end())
            if out[-1]['role'] == 'area' and s != given[0]:      # one area, not two
                out.pop()
                out[-1]['values'] = [max(sizes)]
            elif out[-1]['role'] == 'size' and s != given[0]:
                out[-1].update({k: q for k, q in out[-len(sizes[:given.index(s) + 1])].items() if k in ('about_what', 'noun', 'whole', 'loose')}, second=True)
        used.append(m.span())
    for m in re.finditer(rf'\b(?:(?:from|between|ranging) )*{number} (to|and|or) {LENGTH}{tail}', text):
        if m[2] == 'and' and 'between' not in m[0] and not re.search(r'\b(?:heights?|sizes?|widths?|lengths?|var\w+)\b[^,.;]{0,24}$', text[:m.start()]) or any(a < m.end() and m.start() < b for a, b in used):
            continue
        first = re.search(rf'{NUMBER} ?({UNIT}) (?:to|and|or) ', m[0])
        low, high = sorted((distance(m[1], first[1] if first else m[4])['value'], distance(m[3], m[4])['value']))
        used.append(m.span())
        add(m, [low, high], [side(m[5]) or (SIDES.get(re.findall(r'\b(?:heights?|widths?|lengths?)\b', text[:m.start()])[-1].rstrip('s')) if re.search(r'\b(?:heights?|widths?|lengths?)\b[^,.;]{0,30}$', text[:m.start()]) else None)], m.start(), m.end())
    for m in re.finditer(rf'\b((?:{NUMBER},? )+)and {LENGTH}{tail}', text):      # "8, 10 and 12 meters tall"
        values = sorted(distance(v, m[3])['value'] for v in [*re.findall(NUMBER, m[1]), m[2]])
        if not any(a < m.end() and m.start() < b for a, b in used) and ',' in m[1]:
            used.append(m.span())
            add(m, [values[0], values[-1]], [side(m[4])], m.start(), m.end())
    for m in re.finditer(rf'\b{LENGTH}{tail}', text):
        if any(a < m.end() and m.start() < b for a, b in used):
            continue
        ahead = re.search(rf'\b(height|width|length|depth|diameter|thickness|tall|high|wide|long|deep)(?: of| is)?(?: {LOOSE})? ?$', text[:m.start()])
        if re.search(r'\b(?:vary\w*|varied|differ\w*)[^,.;]{0,24}\bby (?:about |around |roughly |up to )?$', text[:m.start()]):
            out.append(dict(role='spread', values=[distance(m[1], m[2])['value']], about=True, words=m[0], sides=[side(m[3]) or 'height']))
            continue
        add(m, [distance(m[1], m[2])['value']], [side(m[3]) or (SIDES[ahead[1]] if ahead else None)], m.start(), m.end())
    return out


def subject(claim, design):
    """The items a size is about. None: about nothing that is there."""
    items, new = design.get('items', []), design.get('new', [])
    what = claim.get('about_what')
    if whole := claim.get('whole'):           # the first thing he named that is there: "a sword with a crystal in it, one meter long"
        flat = design.get('arrange') == 'square' and claim['sides'][0] in ('width', 'long', 'depth' if claim.get('second') else None, None) and any(m == 'place' for m, _ in whole)
        there = {i.get('model') for i in items}
        what, claim = 'place' if flat else next((m for m, _ in whole if m in there), what), dict(claim, noun=next((w for m, w in whole if m in there), claim.get('noun')))
    if what == 'piece' and claim.get('noun', '').startswith(('handle', 'shaft', 'pole')) and len(items) == 1 and items[0].get('model') in ('axe', 'hammer', 'torch', 'staff', 'scythe'):
        return items                          # as long as the whole of it
    if what == 'place' and design.get('arrange') == 'square':
        return 'place'
    if what == 'blade':
        if any(i.get('model') == 'sword' for i in items):
            return 'blade'
        return items if len(items) == 1 and items[0].get('model') in ('axe', 'hammer', 'scythe', 'spear') else None      # "an axe with a blade one meter long"
    if what == 'piece':
        return None
    found = [i for i in items if i.get('model') == what]
    if len(found) > 1 and claim.get('noun'):  # an oak and a birch
        kind = [i for i in found if str(i.get('kind')) in claim['noun'] or claim['noun'].rstrip('s') in str(i.get('kind'))]
        found = kind or found
    if not found:
        found = [n for n in new if claim.get('noun') and claim['noun'].rstrip('s') in str(n.get('name', '')).lower()]
    if not found and design.get('arrange') == 'square' and claim['sides'][0] in ('width', 'long', None) and claim['values'][-1] >= 8:
        return 'place'
    everything = items + new
    if not found and len(everything) == 1:
        found = everything
    if not found and claim.get('loose') and len(items) == 1:
        found = items
    return found or None


def which(side, thing, catalog):
    """width, depth or height for "long", "thick" or no word at all, by the usual shape of the thing."""
    if side in ('width', 'depth', 'height'):
        return side
    kinds = catalog.get(thing.get('model'), {}).get('kinds', {})
    usual = kinds.get(thing.get('kind')) or next(iter(kinds.values()), [1, 1, 1])
    if side is None and usual[2] >= .75 * max(usual):
        return 'height'
    pick = min(usual) if side == 'thick' else max(usual)
    return ('width', 'depth', 'height')[max(i for i, v in enumerate(usual) if v == pick) if side == 'thick' else usual.index(pick)]


def sizes(order, design, catalog):
    """His sizes go into the design, whatever the brain made of them. Sizes that he never named go out."""
    text, things = plain(order), design.get('items', []) + design.get('new', [])
    wanted, ranged = {}, {}
    for claim in claims(order):
        values, role = claim['values'], claim['role']
        if role == 'apart':
            design['apart'] = values[0]
        elif role == 'area':
            if design.get('arrange') == 'square':
                design['across'] = values[-1]
            elif design.get('arrange') in ('grove', 'ring', 'row') and not claim['inside'] and .5 <= values[-1] <= 150:
                design['spread'] = values[-1]
        elif role == 'spread':
            for item in things:
                if item.get('count', 1) > 1 and id(item) not in ranged:
                    side = which(claim['sides'][0], item, catalog)
                    base = wanted.get(id(item), {}).pop(side, None) or (catalog.get(item.get('model'), {}).get('kinds', {}).get(item.get('kind')) or next(iter(catalog.get(item.get('model'), {}).get('kinds', {}).values()), [1, 1, 1]))[('width', 'depth', 'height').index(side)]
                    ranged[id(item)] = [side, max(.2 * base, base - values[0] / 2), base + values[0] / 2]
        elif role in ('lift', 'travel'):
            for item in things:
                if set(item.get('action') or []) & ({'hover', 'thrust'} if role == 'travel' else {'hover'}):
                    item[role] = values[-1]
        else:
            about = subject(claim, design)
            if about == 'place':
                design['across'] = max(values[-1], design.get('across', 0) if claim.get('second') else 0) * (.96 if claim['under'] else 1)
            elif about == 'blade':
                for item in things:
                    if item.get('model') == 'sword':
                        item.setdefault('options', {})['blade'] = values[-1]
                        wanted[id(item)] = {}
            elif about:
                for item in about:
                    side = which(claim['sides'][0], item, catalog)
                    if len(values) == 2 and item.get('count', 1) > 1:
                        ranged[id(item)] = [side, *values]
                    else:
                        wanted.setdefault(id(item), {})[side] = values[0] if len(values) == 1 else sum(values) / 2
    scale = dict(tiny=.35, mini=.35, small=.55, little=.55, big=1.5, large=1.5, huge=2.2, giant=2.2, massive=2.2)
    for item in design.get('items', []) if len(things) > 1 and design.get('arrange') != 'square' else ():
        noun = dict(THINGS).get(item.get('model'), '(?!)')     # "a fire with little rocks": little beside the others
        kinds = catalog.get(item.get('model'), {}).get('kinds', {})
        usual = kinds.get(item.get('kind')) or next(iter(kinds.values()), None)
        if usual and not wanted.get(id(item)) and not ranged.get(id(item)) and (
                m := re.search(rf"\b({'|'.join(scale)}) (?:(?!and\b|with\b)[a-z]+ ){{0,2}}?(?:{noun})\b", text)):
            k, size = scale[m[1]], item.pop('size', None)
            item.pop('vary', None)
            asked = size.get('height') if isinstance(size, dict) else None
            fits = type(asked) in (int, float) and (.15 * usual[2] <= asked <= .75 * usual[2] if k < 1 else 1.2 * usual[2] <= asked <= 4 * usual[2])
            item['size'] = dict(height=asked if fits else round(usual[2] * k, 3))      # the brain's own, if it says the same
    free = re.search(r'\b(?:tiny|small|little|mini\w*|big|large|huge|giant|massive|tall|short|low|wide|oversized|towering)\b', text)
    for item in design.get('items', []) + design.get('new', []):
        if ranged.get(id(item)):
            item['vary'], item['exact'] = ranged[id(item)], True
            item.pop('size', None)
        elif wanted.get(id(item)) is not None:
            item.pop('vary', None)
            kinds = catalog.get(item.get('model'), {}).get('kinds', {})
            usual = kinds.get(item.get('kind')) or next(iter(kinds.values()), None)
            grown = [v / usual[('width', 'depth', 'height').index(s)] for s, v in wanted[id(item)].items()] if usual else [1]
            if len(grown) > 1 and max(grown) > (2.2 if item['model'] == 'tree' else 5) * min(grown):
                wanted[id(item)] = {}         # nobody wants a tree pressed flat. That it is not so, he is told
            item.pop('size', None)
            if wanted[id(item)]:
                item['size'], item['exact'] = wanted[id(item)], True
        elif item.get('model'):               # nothing is stretched that he did not measure
            size = item.get('size')
            if isinstance(size, dict) and (len(size) > 1 or not free):
                item.pop('size')
            if item.get('vary') and not re.search(r'\b(?:var\w+|differ\w*|mixed|mix|assorted|random\w*|size)\b', text):
                item.pop('vary')
    for item in design.get('new', []):
        item.pop('exact', None)


# What a word for a material looks like
MATERIALS = dict(wooden='a5713f', timber='a5713f', stone='9a9ca6', marble='e6e4e0', granite='7d808a', clay='c98f63', bamboo='c9b26b', leather='6a4630',
                 **{k: COLORS[k] for k in ('iron', 'steel', 'bronze', 'copper', 'brass', 'silver', 'gold', 'golden')})
# What stays as it is, whatever the thing around it is made of
SOFT = {'leaves', 'flower', 'flowers', 'extra', 'spots', 'moss', 'water', 'liquid', 'flame', 'glass', 'light', 'glow', 'windows', 'cloth', 'stripe', 'paper', 'pages', 'ink', 'sand', 'gem', 'runes', 'seal'}
# These have a part of that material already, "a wooden tree", "a stone pond"
OWN_MADE = dict(tree=('wooden', 'timber'), campfire=('wooden', 'timber', 'stone'), pond=('stone',), torch=('wooden', 'timber'))
BUILT = dict(potion=('band',), door=('wood',), clocktower=('walls', 'stone'), chest=('wood',), house=('walls',), sword=('blade',), axe=('blade',), hammer=('blade',), spear=('blade',))
EDGED = r'(?:banded|bound|clad|trimmed|tipped|studded|barred|reinforced|framed|hooped|plated|rimmed)'


def material(order, design, catalog):
    """[(item, parts, color, words)]: "stone benches", "a wooden well", "an iron-banded chest", "a leather grip"."""
    text, found = plain(order), []
    named, kinds = linked(order), '|'.join(MATERIALS)
    for item in design.get('items', []):
        parts, noun = catalog.get(item.get('model'), {}).get('colors', []), dict(THINGS).get(item.get('model'))
        if not parts or not noun:
            continue
        if m := re.search(rf'\b({kinds}) (?!and\b|with\b)((?:[a-z]+ ){{0,3}}?)({noun})\b', text):
            if re.search(r'\b(?:and|with|for|of|in|on|a|an|the|to)\b', m[2]) or re.search(rf'\b(?:{noun})\b', m[2]):
                pass
            elif re.search(rf'\b{EDGED}\b', m[2]):
                if 'trim' in parts and 'trim' not in named:
                    found.append((item, ('trim',), MATERIALS[m[1]], m[0]))
            else:
                solid = [p for p in parts if p not in SOFT]
                wide = WIDE.get(item['model']) or BUILT.get(item['model'], solid[:1])
                main = tuple(p for p in wide if p in parts and p not in named and not (p == 'rim' and m[1] in ('wooden', 'timber', 'leather')))
                if m[1] in OWN_MADE.get(item['model'], ()) or item.get('kind') and str(item['kind']) in m[1]:
                    main = ()
                tinted = any(re.search(rf'\b{c}\b', m[2]) for c in COLORS) or re.search(rf"\b(?:painted|colou?red)(?: in| a)? (?:[a-z]+ )?(?:{'|'.join(COLORS)})\b", text)
                if main and not tinted and not (main[0] == 'wood' and m[1] in ('wooden', 'timber')) and not (item.get('kind') == 'stone' and m[1] == 'stone'):
                    found.append((item, main, MATERIALS[m[1]], m[0]))
        for part, words in PARTS:
            if part in parts and part not in named and (part not in SOFT or part == 'cloth') and (m := re.search(rf'\b(wooden|stone|marble|leather|clay|bamboo) (?:{words})\b', text)) and not re.search(rf'\b(?:{noun})\b', m[0]) and not (part == 'wood' and m[1] == 'wooden'):
                found.append((item, (part,), MATERIALS[m[1]], m[0]))
    return found


def made_of(order, design, catalog):
    for item, parts, right, _ in material(order, design, catalog):
        spread(item, parts, right)


# Parts that people name, and which models have them
HAS = dict(door='door handle frame hinge', chest='lid lock padlock handle foot feet hinge', crate='lid', barrel='lid', house='roof chimney window door shutter step', well='roof bucket crank rope handle', cart='wheel handle', drone='propeller rotor leg camera eye antenna',
           windmill='sail door window roof', clocktower='roof door window clock', stall='awning roof', gazebo='roof step rail', sword='handle', axe='handle', hammer='handle spike', spear='handle tassel', scythe='handle', torch='handle', staff='handle',
           lantern='handle roof', chair='leg', table='leg', bench='leg', cauldron='leg handle', anchor='chain rope', boat='oar', crown='spike', trough='foot feet leg', bell='handle', spyglass='lens', key='handle', shield='handle spike', bow='string handle rope',
           statue='carved', pedestal='carved step', rune='carved etched engraved', fountain='step', bridge='rail rope', sign='pole', tent='rope pole', fence='door', cactus='flower', campfire='log rock stone boulder flame fire', scroll='seal ribbon handle', cone='stripe')
NAMED = (r'wings?|wheels?|roofs?|awnings?|chimneys?|windows?|doors?|handles?|lids?|padlocks?|locks?|legs?|antennas?|propellers?|cameras?|sails?|ropes?|buckets?|cranks?|flags?|chains?|spikes?|horns?|eyes?|feathers?|tassels?|sheaths?|scabbards?|'
         r'skulls?|vines?|ivy|cracked|cracks?|jagged|serrated|etched|engraved|engravings?|carvings?|carved|feet|ladders?|balcon(?:y|ies)|porch|shutters?|oars?|lens|dents?|dented|cobwebs?|barnacles?|bullet holes?|stairs?|bows? ?strings?|sloped|sloping|hilly|terraced')


def parts(order, design, catalog):
    """The parts and marks he names that nothing in the design has."""
    text, out = plain(order), []
    models = [i.get('model') for i in design.get('items', [])]
    own = ' '.join(HAS.get(m, '') for m in models) + (' roof window door chimney step pole' if design.get('arrange') == 'square' else '')
    own += ' ' + ' '.join(str(n.get('name', '')).lower() + (' lid door' if n.get('motion') else '') for n in design.get('new', []))
    signs = any((i.get('options') or {}).get('runes') or (i.get('options') or {}).get('front') in ('star', 'moon', 'cross') for i in design.get('items', [])) or 'rune' in models
    if design.get('new'):
        return []                             # built free: only a look can tell
    for m in re.finditer(rf'\b(?:{NAMED})\b', text):
        word = m[0]
        stem = {'cracked': 'crack', 'cracks': 'crack', 'engravings': 'engraved', 'engraving': 'engraved', 'carvings': 'carved', 'carving': 'carved'}.get(word, word.rstrip('s'))
        if stem in own.split() or word in own.split() or stem in ('etched', 'engraved', 'carved') and (signs or re.match(r' (?:from|out of|of)\b', text[m.end():])):
            continue
        if any(a <= m.start() < b for a, b, *_ in said(text)) or re.match(r'[ -](?:shaped|like|style|themed|free)\b', text[m.end():]) or re.search(r'\b(?:no|without(?: an?| any)?|not) $', text[:m.start()]):
            continue
        out.append(word)
    return list(dict.fromkeys(out))


# How many there are of what he may count
OWN = dict(drone=('rotors?|propellers?', 4), cart=('wheels?', 2), table=('legs?', 4), chair=('legs?', 4), windmill=('sails?|blades?', 4), fountain=('tiers?', 3))
# Shapes that a model has or has not. Every other one is told
SHAPES = dict(platform='round circular disc disk', table='round circular', shield='round circular oval', lantern='hexagonal', drone='round', well='round circular', fountain='round circular', orb='round spherical sphere', scroll='rectangular',
              chest='rectangular square', crate='square rectangular cubic', block='square cubic', gazebo='hexagonal octagonal round', pond='round oval', coin='round circular', key='round', clocktower='square')


def shape(order, design):
    """A hexagonal slab that is none, a disc that is a square."""
    text, out = plain(order), []
    items = design.get('items', [])
    if len(items) != 1 or design.get('new') or items[0].get('model') in ('tree', 'bush', 'rock', 'house'):
        return []
    has = SHAPES.get(items[0].get('model'), '').split()
    for m in re.finditer(r'\b(hexagonal|octagonal|triangular|oval|spherical|cubic|cylindrical|conical|heart shaped|star shaped|(?:flat )?dis[ck]\b|round(?= (?:prop|body|base|platform|table|shield))|(?<!village )(?<!town )(?<!market )square(?= (?:prop|body|base|platform|slab|table))|(?<=meters )square\b)', text):
        if not set(m[0].replace('disk', 'disc').split()) & set(has):
            out.append(m[0] if m[0] != 'square' else 'square shape')
    return list(dict.fromkeys(out))


ADJECTIVE = dict(width='wide', depth='deep', height='high')


def short(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.') if v < 10 else f'{v:.3g}'


def near(got, want, about=False):
    return abs(got - want) <= max(.002, (.08 if about else .03) * want)


def painted(right, colors, share):
    """True if that color, a bit lighter or darker, covers at least that share of the faces."""
    r, hue = bytes.fromhex(right[:6]), family(right)
    return sum(part for c, part in colors.items() if hue not in ('dark', 'gray', 'white', 'brown') and family(c) == hue or sum((a - b) ** 2 for a, b in zip(r, bytes.fromhex(c[:6]))) ** .5 < 75) > share


WHO = r'(?:knights?|warriors?|hero(?:es)?|kings?|soldiers?|guards?|m[ae]n|wom[ae]n|person|people|figures?|stone|marble|gods?|goddess(?:es)?|founders?|leaders?|lords?|wizards?|mages?)'


def proof(order, design, catalog, made, wide, gap, faces=0):
    """What is not as he said, in his words, from the measurements of what was built.
    made: for each thing item, model, size, blade, travel, lift, degrees, colors. wide: the ground or the whole group. gap: the smallest distance."""
    if not made:
        return []
    out, text = [], plain(order)
    things = design.get('items', []) + design.get('new', [])
    index = {id(t): k for k, t in enumerate(things)}

    def of(thing):
        return [m for m in made if m['item'] == index[id(thing)]]
    for claim in claims(order):
        values, role, about = claim['values'], claim['role'], claim['about']
        if role == 'apart':
            if gap and len(things) and not near(gap, values[0], True):
                out.append(f'they stand {short(gap)} m apart, not {short(values[0])}' + (', closer they would be in each other' if gap > values[0] else ''))
        elif role == 'area':
            if wide and (wide > values[-1] * 1.05 or not claim['inside'] and wide < values[-1] * .9):
                out.append(f'all of it is {short(wide)} m wide, not {short(values[-1])}')
        elif role == 'spread':
            sets = [m for m in made if m['item'] is not None]
            tall = [m['size'][2] for m in sets]
            if not tall or max(tall) - min(tall) < .5 * values[0]:
                out.append(f'the sizes do not differ by {short(values[0])} m')
        elif role in ('lift', 'travel'):
            got = [m[role] for m in made if m.get(role) and m['item'] is not None]
            if not got:
                out.append(f'nothing moves {claim["words"]}')
            elif not near(got[0], values[-1], True):
                out.append(f'it {"floats" if role == "lift" else "moves"} {short(got[0])} m{" above the ground" if role == "lift" else ""}, not {short(values[-1])}')
        else:
            subjects = subject(claim, design)
            if subjects == 'place':
                if not claim.get('second') and not near(wide, values[-1], True) or claim['under'] and wide > values[-1]:
                    out.append(f'the place is {short(wide)} m wide, not {short(values[-1])}')
            elif subjects == 'blade':
                got = [m['blade'] for m in made if m.get('blade')]
                if not got or not near(got[0], values[-1], about):
                    out.append(f'the blade is {short(got[0])} m long, not {short(values[-1])}' if got else f'I could not measure a blade of {claim["words"]}')
            elif not subjects:
                what = claim.get('noun') or 'size'
                out.append(f'I did not measure the {what} ({claim["words"]})')
            else:
                for thing in subjects:
                    side = which(claim['sides'][0], thing, catalog)
                    got = [m['size'][('width', 'depth', 'height').index(side)] for m in of(thing)]
                    name = str(thing.get('kind') if thing.get('model') == 'tree' and thing.get('kind') else thing.get('model') or thing.get('name'))
                    if not got:
                        continue
                    if len(values) == 2 and len(got) > 1:
                        fits = near(min(got), values[0], about) and near(max(got), values[1], about)
                        if not fits:
                            out.append(f'the {name} is {short(min(got))} to {short(max(got))} m {ADJECTIVE[side]}, not {short(values[0])} to {short(values[1])}')
                    elif len(values) == 2:
                        if not values[0] * .97 <= got[0] <= values[1] * 1.03:
                            out.append(f'the {name} is {short(got[0])} m {ADJECTIVE[side]}, not {short(values[0])} to {short(values[1])}')
                    elif wrong := next((g for g in got if not near(g, values[0], about)), None):
                        out.append(f'the {name} is {short(wrong)} m {ADJECTIVE[side]}, not {short(values[0])}')
    if faces and (m := re.search(r'\b(\d[\d,. ]*)(k| thousand)? ?(?:faces|triangles|tris|polygons|polys|vertices|verts)\b', text)):
        most = float(re.sub(r'\D', '', m[1])) * (1000 if m[2] else 1)
        if faces > most:
            out.append(f'it has {faces:,} triangles, not {most:,.0f}. "Make this low poly" halves them')
    if any(i.get('model') == 'statue' for i in design.get('items', [])) and (m := re.search(r'\bstatue of (?:an? |the |some )?((?:(?!on|with|in|and|at|for)[a-z]+ ){0,2}?(?!on\b|with\b)[a-z]+)\b(?= on\b| with\b| in\b| and\b| for\b|,|\.|\?|$)', text)) and not re.search(rf'\b{WHO}\b', m[1]):
        out.append(f'the statue is a knight, not a {m[1]}')
    if m := re.search(rf'\b({NUMBER}) ?degrees?\b', text):
        turned = [d for t in made if t['item'] is not None for d in t.get('degrees') or ()]
        if turned and all(abs(d - float(m[1])) > 2 for d in turned):
            out.append(f'it turns {max(turned):.0f} degrees, not {float(m[1]):g}')
        elif not turned:
            out.append(f'nothing turns {float(m[1]):g} degrees')
    for model, words in THINGS:               # counted on what stands there, with what was added by itself
        told = counted(text, words)
        got = sum(t['model'] == model for t in made)
        if told and got and got != told and model not in ('gem', 'coin', 'key', 'crown'):
            word = re.search(rf'\b(?:{words})\b', text)[0]
            out.append(f'there {"are" if got > 1 else "is"} {got} {word}, not {told}')
    for thing in design.get('items', []):
        words, there = OWN.get(thing.get('model'), ('(?!)', 0))
        if thing.get('model') == 'drone':
            there = 0 if thing.get('kind') == 'dome' else (thing.get('options') or {}).get('rotors', 4)
        if (told := counted(text, words)) and told != there:
            out.append(f'there are {there} {re.search(words, text)[0]}, not {told}')
    if n := next((counted(text, r'(?:gems?|gemstones?|jewels?)') for i in design.get('items', []) if i.get('model') == 'chest' and str((i.get('options') or {}).get('front', '')).startswith('gems')), None):
        got = int(str(next(i for i in design['items'] if i.get('model') == 'chest')['options']['front'])[4:] or 3)
        if got != n:
            out.append(f'there are {got} gems on it, not {n}')
    if not design.get('mood'):                # a night or a snow scene tints everything
        checks = [(item, .1 if ps[0] in ('wood', 'stone', 'walls', 'blade') else 0, right, words) for item, ps, right, words in material(order, design, catalog)]
        checks += [(item, 0, code(words), f'{words} {p}') for p, words in linked(order).items() for item in design.get('items', []) if p in catalog.get(item.get('model'), {}).get('colors', []) and p not in ('glow', 'gem')]
        if len(design.get('items', [])) == 1 and not design.get('new'):
            from .order import HUE, NAME
            both = [c for m in re.finditer(rf'\b({NAME}) and ({NAME})\b(?! (?:{HUE}|wood\w*|leather|trim))', text) for c in m.groups()]      # "violet and gold": both are meant
            loose = [c for c in dict.fromkeys(m[0] for m in re.finditer(rf'\b{NAME}\b', re.sub(r'\b(?:tops?|tips?)\b', '', text))) if c not in linked(order).values() and not any(c in w for *_, w in checks) and (c in both or c not in ('oak', 'rust', 'slate', 'gold', 'iron', 'steel', 'amber', 'jade', 'honey', 'silver', 'copper', 'brass', 'sky'))]
            checks += [(design['items'][0], .02, code(c), c) for c in loose if not re.search(rf'\b(?:{HUE}) {c}\b', text)]
        for item, share, right, words in checks:
            same = [i for i, _, _, w in checks if w == words]          # gold trim on the chest, not on the pedestal too
            if of(item) and not any(painted(right, m['colors'], share) for i in same for m in of(i)) and not (SNOWY.search(text) and right[:2] > 'd0'):
                out.append(f'no {words} on the {item["model"]}')
    return list(dict.fromkeys(out))
