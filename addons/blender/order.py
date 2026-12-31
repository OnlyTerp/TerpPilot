"""Holds a design from the brain against his own words: colors on the part he named, counts, sizes, motion."""
import re

from .spoken import UNIT, numbers

COLORS = dict(red='c83a32', blue='3a6fc8', green='4f9a44', yellow='edc233', orange='e5792c', teal='2a9d96', purple='7d4fc0', pink='ee8fb4',
              gold='e3ab3cm', golden='e3ab3cm', chestnut='85492c', walnut='6b4a35', mahogany='6e2f25', ebony='332b2a', bronze='b0733am', silver='cfd6e0m', steel='b9c4d2m', black='2b2a36', white='f4f1ea', gray='8b919c',
              grey='8b919c', brown='7b4f34', emerald='1fa36a', crimson='ad2038', reddish='9c4f38', copper='c9793fm', turquoise='3fb8b4', violet='8a5fd6',
              amber='f0a22c', ruby='b8203b', brass='d2a23fm', iron='5a5f6dm', cream='f2e6c8', beige='dcc7a0', navy='27406f', maroon='7a2833',
              lavender='b9a5e2', mint='a4dcc0', honey='c98f3e', sandy='dcc08a', scarlet='d3302a', olive='7d8440', cyan='5fd6e8', magenta='d0469f',
              charcoal='3b3e49', ivory='f3ecd8', indigo='4b4aa8', peach='f3b48e', rust='a8522e', slate='66707f', lime='9ccf3c', jade='2f9c74', coral='f0725c', sage='a3b899', ochre='c8922e', mustard='d9a52b', tan='c9a574', pearl='f1ede6', plum='6e3b6b', aqua='6cd0d8', sky='87c3ea')
SHADES = {'deep': -.3, 'dark': -.35, 'rich': -.12, 'pale': .45, 'light': .35, 'bright': .0, 'soft': .3, 'pastel': .42, 'dusty': .2, 'mossy': -.1, 'muted': .1}
HUE = '|'.join(COLORS)
# "red", "deep brown", "honey-brown"
NAME = rf"(?:(?:{'|'.join(SHADES)})[ -])?(?:{HUE})(?:[ -](?:{HUE}))?"
SHADE = re.compile(rf"(?:({'|'.join(SHADES)})[ -])?({HUE})(?:[ -]({HUE}))?")
# What he calls a part, and what the models call it
PARTS = [('leaves', r'leaves|leaf|foliage|fronds?|canop(?:y|ies)|crowns?|needles|branches'), ('bark', r'bark|trunks?|stems?'), ('cover', r'covers?|binding'), ('body', r'body|shell|hull|dome|casing'), ('roof', r'roofs?|rooftops?'),
         ('walls', r'walls?|plaster'), ('door', r'doors?'), ('shutters', r'shutters?'), ('windows', r'windows?'), ('sails', r'sails?'),
         ('blade', r'blades?|(?:axe |spear )?heads?|edges?'), ('grip', r'grips?|handles?|hilts?|wraps?|wrapping'), ('handle', r'shafts?|handles?|hafts?'),
         ('guard', r'(?:cross)?guards?'), ('pommel', r'pommels?'), ('gem', r'gems?|gemstones?|jewels?'), ('rotors', r'rotors?|propellers?'),
         ('wood', r'wood|planks?|boards?|staves|panels?|body|lid|posts?|rails?'), ('trim', r'trim(?:med|mings?)?|bands?|straps?|bindings?|hoops?|corners?|edging|fittings?|hinges?'),
         ('lock', r'locks?|clasps?|latch(?:es)?|padlocks?|buckles?'), ('cloth', r'awnings?|canop(?:y|ies)|cloth|tassels?|fabric'),
         ('liquid', r'liquid|potion|contents|brew|fluid'), ('cork', r'corks?|stoppers?'), ('cap', r'caps?'), ('spots', r'spots|dots'),
         ('runes', r'runes?|signs|glyphs?|symbols|carvings'), ('glow', r'rims?|glow|lights?|ring'), ('flame', r'flames?|fire'), ('light', r'lights?|glow|glass|flame|panes?'),
         ('metal', r'metal|frame|cage|casing'), ('water', r'water'), ('face', r'face|field|front'), ('pattern', r'cross|stripes?|pattern|emblem'), ('rim', r'rims?|borders?|edges?'),
         ('boss', r'boss|studs?'), ('stone', r'stones?|rocks?|crystals?|bricks?|cobblestones?|marble|orb'), ('flowers', r'flowers?|blooms|blossoms'), ('moss', r'moss'), ('top', r'top|surface|deck'),
         ('side', r'sides?|base'), ('gate', r'gates?'), ('extra', r'berries')]
THINGS = [('tree', r'trees?|cact(?:us(?:es)?|i)|pines?|oaks?|redwoods?|sequoias?|cedars?|firs?|spruces?|conifers?|birch(?:es)?|willows?|palms?|cypress(?:es)?|maples?|grove|saplings?'), ('bush', r'bush(?:es)?|shrubs?|hedges?'),
          ('grass', r'grass tufts?|tufts?|wildflowers?'), ('rock', r'rocks?|boulders?'), ('chest', r'chests?|coffers?'), ('crate', r'crates?'), ('barrel', r'barrels?|kegs?|casks?'),
          ('sword', r'(?:long|broad|short|great|bastard|claymore)?swords?|claymores?|sabers?|sabres?|scimitars?|daggers?|katanas?|cutlass(?:es)?|rapiers?'), ('axe', r'(?:battle)?axes?|hatchets?|tomahawks?'),
          ('hammer', r'(?:war)?hammers?|mallets?|maces?'), ('spear', r'spears?|tridents?|lances?|halberds?'), ('shield', r'shields?|bucklers?'), ('potion', r'potions?|elixirs?|flasks?|vials?'),
          ('coin', r'coins?|doubloons?'), ('gem', r'gems?|gemstones?|jewels?|diamonds?|crystals?'), ('key', r'keys?'), ('torch', r'torch(?:es)?'),
          ('lantern', r'lanterns?|lamp ?posts?|street ?lamps?|lamps?'), ('fence', r'fences?|fencing|picket fence'), ('house', r'houses?|cottages?|huts?|cabins?|chapels?|church(?:es)?|townhouses?|towers?|homes?|inns?|taverns?'),
          ('well', r'wells?'), ('fountain', r'fountains?'), ('stall', r'(?:market )?stalls?|(?:market )?awnings?|market stands?'), ('platform', r'platforms?|floating (?:\w+ )?islands?|hover ?pads?'),
          ('bench', r'bench(?:es)?'), ('table', r'tables?'), ('pond', r'ponds?'), ('trough', r'(?:(?:water|feeding|horse) )?troughs?'), ('planter', r'planters?|flower ?beds?|flower ?pots?|flower boxes|gardens?'), ('bridge', r'bridges?'), ('windmill', r'windmills?'),
          ('clocktower', r'clock ?towers?|bell ?towers?'), ('arch', r'arch(?:es|ways?)?|gateways?'), ('orb', r'orbs?|crystal balls?'), ('pedestal', r'pedestals?|plinths?|pillars?|columns?'),
          ('rune', r'rune ?stones?|runestones?|monoliths?|obelisks?'), ('sign', r'sign ?posts?|signs?|(?:notice|bulletin|quest|message|job) ?boards?'), ('cart', r'carts?|wagons?|wheelbarrows?'), ('campfire', r'camp ?fires?|bonfires?'),
          ('mushroom', r'mushrooms?|toadstools?'), ('staff', r'staffs?|staves|wands?'), ('statue', r'statues?'),
          ('gazebo', r'gazebos?|pavilions?|bandstands?'), ('tent', r'tents?'), ('chair', r'chairs?|thrones?'), ('cauldron', r'cauldrons?|kettles?'), ('book', r'books?|spellbooks?|tomes?|grimoires?'), ('boat', r'boats?|rowboats?|canoes?|dinghys?'),
          ('door', r'(?:front |castle |dungeon |cellar |barn )?doors?'), ('scroll', r'(?:treasure )?maps? scrolls?|treasure maps?|scrolls?'), ('cone', r'(?:traffic|road|safety) cones?'), ('block', r'(?:ice|stone) (?:blocks?|cubes?)|blocks? of (?:ice|stone)'), ('drone', r'drones?'), ('bell', r'bells?'), ('anchor', r'anchors?'), ('bow', r'(?:long|cross)?bows?'), ('scythe', r'scythes?'), ('hourglass', r'hourglass(?:es)?'), ('spyglass', r'spyglass(?:es)?|telescopes?'), ('crown', r'crowns?')]
THING_ = 'shields?|swords?|weapons?|potions?|crystals?|gems?|barrels?|coins?|orbs?|axes?|spears?|bows?|books?'
# Things without a model that people ask for around the others. They have to be built, or he hears that they are missing.
UNMODELED = re.compile(r'\b(stages?|hay ?bales?|banners?|flags?|ladders?|scarecrows?|totems?|turrets?|cannons?|catapults?|swing ?sets?|sandbox(?:es)?|snowm[ae]n|skulls?|gargoyles?|obelisks?|'
                    r'lighthouses?|ships?|docks?|pier|fish(?:es)?|cats?|dogs?|horses?|dragons?|robots?|golems?|cars?|trucks?|rockets?|clocks?|mirrors?|candles?|vases?|umbrellas?|kites?|sundials?|runes?|moats?|chimneys?|shrines?|generators?|altars?)\b')
# "in dark teal", not "in Unity"
LINKS = r'(?:in|of|with|are|is|painted|colou?red|made of|:)'
MOVES = [('hover', r'hover(?:s|ing)?|bob(?:s|bing)?|float(?:s|ing)?|levitat\w*'), ('open', r'open(?:s|ing|able|ed)?|sliding lid|lid (?:that |which )?(?:slowly |gently )?(?:rises?|raises?|lifts?|flips?)|lid (?:that |which )?slid(?:es|ing)|pops? up|flips? (?:up|open|back)|hinged?|hinges|lifts? (?:up\w*|open)|raises?|swings? open|springs? open|rotat\w* open'), ('thrust', r'thrust(?:s|ing)?|stab(?:s|bing)?|jab(?:s|bing)?|lunges?|lunging'),
         ('swing', r'swing(?:s|ing)?|swung|swept|flick(?:s|ing)?|slash(?:es|ing)?|chop(?:s|ping)?|cleav\w*|slam(?:s|ming)?|smash(?:es|ing)?|pound(?:s|ing)?|strikes?|arc(?:s|ing)?|sweep(?:s|ing)?'), ('spin', r'spin(?:s|ning)?|spun|rotat\w*(?! open)|twirl\w*|revolv\w*|turns?|turning|twist(?:s|ing)?|flips?(?! (?:up|open|back))|tumbl(?:es|ing)|somersaults?'),
         ('sway', r'sway\w*|wobbl\w*|tilt(?:s|ing)?(?! (?:open|back|up))|rocks? (?:gently|slowly|back|from|side)|rocking')]
# Motions and light that no model has. He hears that they are missing.
WHEN = re.compile(r'\b(?:when|once|whenever) (?:i |it |you |the player )?(?:is |gets? )?(?:triggered|activated|swung|used|click\w*|press\w*|tap\w*|touch\w*|pick\w*|test\w*|thrown)\b')
BEYOND = re.compile(r'\b(extend(?:s|ing)?|retracts?|retracting|flicker(?:s|ing)?|puls(?:es|ing|ating)|blink(?:s|ing)?|toggles?|unfolds?|folds?|shatters?|explodes?|crackl(?:es|ing)|bounc(?:es|ing)|ripples?|drips?|shoots?|fires|figure eight|patrols?)\b')
SNOWY = re.compile(r'\b(?:snow\w*|frost\w*)\b')
NUMBER = r'\d+(?:\.\d+)?'


def code(words):
    """The six digits for "deep brown"."""
    shade, name, second = SHADE.fullmatch(words).groups()
    base, k = COLORS[name], SHADES.get(shade, 0)
    if second:
        base = ''.join(f'{(v + w) // 2:02x}' for v, w in zip(bytes.fromhex(base[:6]), bytes.fromhex(COLORS[second][:6]))) + base[6:]
    to = (255, 250, 235) if k > 0 else (20, 16, 34)
    return ''.join(f'{round(v + (w - v) * abs(k)):02x}' for v, w in zip(bytes.fromhex(base[:6]), to)) + base[6:]


def linked(order):
    """Colors that belong to one part: {'bark': 'deep brown'}. Both "deep brown bark" and "bark in deep brown"."""
    text = order.lower()
    found = {}
    for part, words in PARTS:
        # "red and white striped awning" stays with the brain: two colors are not one
        for pattern in (rf'\b({NAME})(?:[ -](?:colou?red|metal|metallic|leather|floating|hovering|simple|soft|small|tiny|carved|etched|wooden|stone|steel|iron|tiled?|glowing|faceted|crystal|oval|round|drooping|autumn|magic|painted))*[ -](?:{words})\b',
                        rf'\b(?:{words})\b(?: (?:all|a|an|both))? {LINKS}(?: (?:a|an|the))? ({NAME})\b(?! (?:and|or) (?:{NAME})\b(?! (?:{words})))'):
            if m := re.search(pattern, text):
                before = text[max(0, m.start() - 24):m.start()]
                if not re.search(rf'(?:{NAME}) (?:and|or|to) $', before) or pattern.startswith(rf'\b(?:{words})'):
                    found.setdefault(part, m[1])
                    break
    return found


def family(hexed):
    """red, green ... of a color, coarse enough that two shades of one name agree."""
    r, g, b = (x / 255 for x in bytes.fromhex(hexed[:6]))
    high, low = max(r, g, b), min(r, g, b)
    if high - low < .1 * max(high, .3):
        return 'dark' if high < .3 else 'white' if high > .85 else 'gray'
    hue = ((g - b) / (high - low) % 6 if high == r else (b - r) / (high - low) + 2 if high == g else (r - g) / (high - low) + 4) * 60
    warm = 14 <= hue < 48
    if warm and high < .72:
        return 'brown'
    return next(name for limit, name in ((14, 'red'), (40, 'orange'), (68, 'yellow'), (165, 'green'), (200, 'teal'), (250, 'blue'), (295, 'purple'), (345, 'pink'), (361, 'red')) if hue < limit)


def paint(order, design, catalog):
    """His color goes to the part he named, and does not run over to another one."""
    wanted = linked(order)
    text = order.lower()
    if (hilt := re.search(rf'\b({NAME})[ -]hilt\b|\bhilt (?:in|of) ({NAME})\b', text)):
        for part in ('grip', 'guard', 'pommel'):
            wanted.setdefault(part, hilt[1] or hilt[2])      # the hilt is all three
    for item in design.get('items', []):
        parts = catalog.get(item.get('model'), {}).get('colors', [])
        colors = item.get('colors') if isinstance(item.get('colors'), dict) else {}
        mine = wanted
        if item.get('model') == 'chest' and item.get('kind') == 'stone' and 'stone' in wanted:
            mine = {**wanted, 'wood': wanted['stone']}
        for part, words in mine.items():
            if part in parts:
                right = code(words)
                if part in ('leaves', 'flowers', 'bark'):
                    right = right[:6]         # golden leaves are no metal
                about = next(w for p, w in PARTS if p == part)
                if re.search(rf'{words}[ -](?:\w+[ -])?glow\w*[ -](?:{about})\b|\bglow\w*[ -]{words}[ -](?:{about})\b', text):
                    right = right[:6] + 'e'
                have = colors.get(part)
                if not isinstance(have, str) or not re.fullmatch('[0-9a-f]{6}[mge]?', have) or family(have) != family(right) or right[6:] == 'e' != have[6:]:
                    colors[part] = right
                for other in [p for p in colors if p != part and p in parts and p not in wanted]:
                    value = colors[other] if isinstance(colors[other], str) else colors[other][0]
                    if re.fullmatch('[0-9a-f]{6}[mge]?', str(value)) and family(value) == family(right) and len(set(re.findall(NAME, text))) <= len(wanted):
                        del colors[other]     # only one color was said, and it was for something else
        if colors:
            item['colors'] = colors


def plain(order):
    """His sentence with digits, and Roblox studs in metres."""
    order = re.sub(r'(?i)\b(?:oak|pine|birch|fir|willow|cypress|palm|maple)[ -](?=(?:brown|green|wood\w*|planks?|boards?|timber|colou?r\w*|tones?|stain\w*|finish|panels?|staves|barrels?|chests?|crates?|tables?|bench\w*)\b)', 'wooden ', order)
    order = re.sub(r'(?i)\b(?:one|two|three|four|\d)(?=[ -](?:handed|sided|headed|stor(?:e?y|ied)|tier(?:ed)?|wheel(?:ed)?|legged|person)\b)', 'multi', order)
    order = re.sub(rf'(?i)\b(?:{THING_})[ -](?=(?:generators?|racks?|machines?|dispensers?|emitters?|projectors?|shrines?|altars?)\b)', '', order)
    order = re.sub(r'(?i)\b(turn\w*|spin\w*|rotat\w*|slowly|place|gently|glow\w*) (?:just )?like (?:an? |the )[^,.;]*', r'\1', order)      # "turns like a showcase pedestal"
    text = re.sub(r'(?<=\w)-(?=\w)', ' ', order.lower())
    text = re.sub(r'\bthree quarters of an? ', '0.75 ', text)
    text = re.sub(r'\ba hundred\b', 'one hundred', re.sub(r'\ba (?:couple|pair) of (?=(?:met|cent|feet|foot|inch|yard|stud))', 'two ', text))
    text = re.sub(r'\bmushroom trees?\b', 'mushrooms', numbers(text))
    text = re.sub(r'\b(\d+) hundred(?: and)?(?: (\d+)(?! \d))?\b', lambda m: str(int(m[1]) * 100 + int(m[2] or 0)), text)
    text = re.sub(r'\ban? (?=(?:met(?:er|re)|foot|yard|inch)\b)', '1 ', text)
    text = re.sub(rf'\b({NUMBER}) (met(?:er|re)s?|f(?:oo|ee)t|yards?) and a? ?0\.5\b', r'\g<1>.5 \2', text)
    text = re.sub(rf'\b({NUMBER}) ?(?:feet|foot|ft)(?: (?:and )?({NUMBER}) ?(?:inch(?:es)?|in)\b)?\b', lambda m: f'{float(m[1]) * .3048 + float(m[2] or 0) * .0254:.4g} meters', text)
    text = re.sub(rf'\b({NUMBER}) ?inch(?:es)?\b', lambda m: f'{float(m[1]) * 2.54:.4g} centimeters', text)
    text = re.sub(rf'\b({NUMBER}) ?yards?\b', lambda m: f'{float(m[1]) * .9144:.4g} meters', text)
    return re.sub(rf'\b({NUMBER}) studs?\b', lambda m: f'{float(m[1]) * .28:.4g} meters', text)


def whole(order, design, catalog):
    """One color for the one thing he wants, "a chest in mossy green": it goes to its main part."""
    items = design.get('items', [])
    text = order.lower()
    loose = [m[0] for m in re.finditer(rf'\b{NAME}\b', text) if m[0] not in linked(order).values()]
    if len(items) == 1 and not design.get('new') and (pair := re.search(rf'\b({NAME})s? and ({NAME})s?\b(?! (?:wood\w*|stone|leather|striped?)\b)', text)):
        codes = [code(c) for c in pair.groups()]
        parts, have = catalog.get(items[0].get('model'), {}).get('colors', []), dict(items[0].get('colors') or {})
        there = {family(c) for v in ([have.get('leaves', [])] if items[0].get('kind') == 'cactus' else have.values()) for c in (v if isinstance(v, list) else [v])}
        lost = [c for c in codes if family(c) not in there]
        several = items[0].get('count', 1) > 1 and isinstance(have.get(parts[0] if parts else ''), str)
        odd = several and items[0].get('model') == 'tree' and family(have.get('bark') or '7b4f34') in ('teal', 'green', 'blue', 'purple', 'pink')
        if (lost or odd) and parts and not set(parts[:2]) & set(linked(order)):
            if items[0].get('count', 1) > 1:   # "four oaks in olive and sage": one after the other
                have[parts[0]] = [c[:6] for c in codes]
                if odd:
                    del have['bark']
            else:
                have.update(zip(parts, codes))
            items[0]['colors'] = have
        return
    others = '|'.join(words for part, words in PARTS if part not in catalog.get(items[0].get('model') if items else '', {}).get('colors', []))
    nouns = rf"(?:{others})|tops?|tips?|caps?|peaks?|{UNMODELED.pattern}"     # "blue floating runes" under a cart is no blue cart
    loose = [c for c in loose if not re.search(rf'\b{c} (?:[a-z-]+ )?(?:{nouns})\b', text)]
    loose = [c for c in loose if c not in ('oak', 'rust', 'slate', 'gold', 'iron', 'steel', 'amber', 'jade', 'honey', 'sky')]
    if len(items) != 1 or design.get('new') or len(set(loose)) != 1:
        return
    main = catalog.get(items[0].get('model'), {}).get('colors', [None])[0]
    have = items[0].get('colors') or {}
    right = code(loose[0])
    noun = dict(THINGS).get(items[0].get('model'))
    if main and noun and main not in linked(order) and re.search(rf'\b{loose[0]} (?:[a-z-]+ ){{0,2}}(?:{noun}|tones?|colou?rs?|finish|paint|palette|hues?)\b', text):
        now = have.get(main)                  # "a bronze treasure chest" is bronze itself, not only its bands
        if not isinstance(now, str) or family(now) != family(right) or right[6:] and not now[6:]:
            items[0]['colors'] = {**have, main: right}
    elif main and main not in linked(order) and not any(family(c) == family(right) for v in have.values() for c in (v if isinstance(v, list) else [v])):
        items[0]['colors'] = {**have, main: right}


def counted(text, words):
    """How many of them he asked for: a number, None for "some", 1 for "a"."""
    text = re.sub(rf'\b{NUMBER}(?: ?(?:{UNIT}))?(?: (?:to|by|x) {NUMBER})? ?(?:{UNIT})\b(?: (?:tall|high|wide|long|deep|thick|across)\b)?', '', text)      # "six 5 meter tall oaks"
    text = re.sub(' +', ' ', text)
    if m := re.search(rf'\b(\d+) (?:(?!and\b|with\b|or\b|by\b|an?\b|the\b|of\b|in\b|on\b|at\b|for\b|around\b|near\b|beside\b|above\b|under\b|meters?\b|metres?\b|cm\b|m\b)[a-z-]+,? ){{0,5}}?(?:{words})\b', text):
        return int(m[1])
    return None


MOODS = dict(forest=r'forest|woodland|woods|jungle', desert=r'desert|dunes?|oasis|sahara', snow=r'snow\w*|winter\w*|frozen|icy|arctic', night=r'night\w*|midnight|moonlit|after dark|dusk|twilight|nightfall')
# A kind he named by its own word
ONLY = dict(dagger=r'daggers?|knife|knives|dirks?|stilettos?|kris', twin=r'twin|double|dual|2 bladed|both (?:ends|blades)', rapier=r'rapiers?|foils?|epees?|fencing|musketeer\w*|duel\w*', katana=r'katanas?|samurai|ninja\w*|japanese')
ALONE = ('pond', 'well', 'fountain', 'stall', 'gazebo', 'windmill', 'clocktower', 'trough', 'campfire', 'statue', 'bridge', 'arch', 'sign', 'cart', 'tent', 'bench', 'boat', 'cauldron')
# Models that another model has in it: the stones around a fire, the door of a house
WITHIN = dict(campfire=('rock',), pond=('rock',), house=('door',), windmill=('door',), clocktower=('door',))
KINDS = dict(platform=dict(grass=r'(?:floating |hovering |mossy |grassy )*(?:rock|rocky|earth|island|grass|grassy|moss|mossy)', stone=r'(?:stone|marble) platforms?'), door=dict(arched=r'arched|rounded|round(?: top)?'), chest=dict(flat=r'flat (?:lid|top|topped|lidded)', wood=r'(?:domed?|rounded|round|curved|arched) (?:lid|top)'), pond=dict(frozen=r'frozen|icy|ice'), sign=dict(notice=r'(?:notice|bulletin|quest|message|job) ?boards?'), orb=dict(stand=r'stand|holder|claw|pedestal', floating=r'rings?|orbit\w*|shards|armillary', plain=r'sphere|ball|orbs?'), drone=dict(quad=r'rotors?|propellers?|quad\w*', dome=r'dome|round|saucer|dis[ck]'), sword=dict(rapier=r'rapiers?|foils?|epees?', dagger=r'daggers?', twin=r'twin blade[ds]?|double blade[ds]?|dual blade[ds]?|both blades|2 bladed|double ended'), barrel=dict(lid=r'lid'),
             bench=dict(stone=r'(?:stone|marble|granite) (?:[a-z]+ )?bench(?:es)?'), scroll=dict(rolled=r'rolled|closed|tied|sealed'), block=dict(ice=r'ice', stone=r'stone'), lantern=dict(paper=r'paper', post=r'post|street'), axe=dict(double=r'(?:double|twin|dual|multi) (?:bladed?|headed|sided|edged)'), tree=dict(cactus=r'cact\w+', redwood=r'redwoods?|sequoias?', pine=r'pines?|firs?|spruces?|cedars?|conifers?', birch=r'birch\w*', willow=r'willows?', palm=r'palms?', cypress=r'cypress\w*|poplars?', oak=r'oaks?|maples?'))


def decorated_book(text):
    """The binding itself, not a gem, sword or wizard elsewhere in the scene."""
    book = r'(?:books?|notebooks?|journals?|diar(?:y|ies)|tomes?|covers?|bindings?)'
    style = r'(?:spell|magic(?:al)?|enchanted|wizard(?:s|\'s)?|ornate|bejewelled|bejeweled|jeweled|jewelled|gem studded)'
    trim = r'(?:gems?|jewels?|gemstones?|gold(?:en)? corners?|metal corners?)'
    return re.search(rf'\b(?:spellbooks?|grimoires?|{style} (?:[\w-]+ )?{book}|{book} of spells|{book} (?:with|set with|adorned with) (?:[\w-]+ ){{0,3}}{trim})\b', text)


def named(order, design):
    """A mood only where he asks for it, and the kind that he names."""
    text = plain(order)
    if design.get('mood') and not re.search(rf"\b(?:{MOODS.get(design['mood'], '(?!)')})\b", text):
        del design['mood']
    asked = [mood for mood, words in MOODS.items() if re.search(rf'\b(?:{words})\b', text)]
    if design.get('arrange') == 'square' and asked in (['night'], ['snow']):
        design['mood'] = asked[0]             # a place at dusk is dark, also when the brain forgot it
    for item in design.get('items', []):
        if item.get('model') == 'book' and item.get('kind') != 'open':
            item['kind'] = 'spellbook' if decorated_book(text) else 'closed'
        if item.get('kind') in ('throne', 'sundial') and not re.search(rf"\b{item['kind']}s?\b", text):
            item.pop('kind')
        if item.get('model') == 'chest' and item.get('kind') == 'stone' and not re.search(r'\b(?:stone|rock|marble|granite|moss\w*|slate)\b', text):
            item['kind'] = 'wood'
        if item.get('model') == 'lantern' and item.get('kind') == 'post' and design.get('arrange') != 'square' and not re.search(r'\b(?:posts?|poles?|street|lamps?|lampposts?)\b', text):
            item['kind'] = 'hand'
            item.pop('size', None)
        if item.get('model') == 'tree' and re.search(r'\b(?:snow\w*|frost\w*)\b', text) and item.get('kind') == 'pine':
            item.setdefault('options', {})['snow'] = True      # snow on green, not white trees
            leaves = (item.get('colors') or {}).get('leaves')
            if isinstance(leaves, str) and (family(leaves) in ('white', 'gray') or min(bytes.fromhex(leaves[:6])) > 170) and not linked(order).get('leaves'):
                item['colors'] = {k: v for k, v in item['colors'].items() if k != 'leaves'}
                if not item['colors']:
                    del item['colors']
        if item.get('model') == 'bench' and item.get('kind') == 'stone' and not re.search(r'\b(?:stone|marble|granite|concrete) (?:[a-z]+ )?bench', text):
            item['kind'] = 'back'                 # small stones by the pond make no stone bench
        if item.get('model') == 'axe':
            if item.get('kind') == 'double' and not re.search(r'\b(?:double|twin|dual|both|multi|2|battle ?axe|labrys)\b', text):
                item['kind'] = 'single'
                item.pop('size', None)
            if not re.search(r'\b(?:gem\w*|jewel\w*|crystal\w*|magic\w*|enchant\w*|ornate)\b', text):
                item['options'] = {**(item.get('options') or {}), 'jewel': False}
        if item.get('model') == 'house' and re.search(r'\b(?:clay|adobe|mud ?brick|sandstone)\b', text):
            item['colors'] = {**(item.get('colors') or {}), 'beams': 'b98a5e'}      # no dark timber in a clay wall
        if item.get('model') == 'sword' and item.get('kind') in ONLY and not re.search(rf"\b(?:{ONLY[item['kind']]})\b", text):
            item['kind'] = 'broad' if re.search(r'\b(?:short|great|broad|bastard) ?swords?\b', text) else 'long'      # a dagger only if he says so
            item.pop('size', None)
        if item.get('model') == 'sword' and not item.get('kind') and re.search(r'\b(?:short|great|broad|bastard) ?swords?\b', text):
            item['kind'] = 'broad'
        if item.get('count', 1) != 1 and item.get('model') in ALONE and re.search(rf"\ban? (?:(?!row|set|pair|group|ring|line)[a-z]+ ){{0,3}}?(?:{dict(THINGS)[item['model']]})\b(?<!s)", text) and counted(text, dict(THINGS)[item['model']]) is None:
            item['count'] = 1
        fits = [k for k, words in KINDS.get(item.get('model'), {}).items() if re.search(rf'\b(?:{words})\b', text)]
        if item.get('model') == 'tree' and (len(fits) > 1 or sum(i.get('model') == 'tree' for i in design['items']) > 1):
            fits = []                         # a mixed wood stays as the brain has it
        for kind in fits[:1]:
            if item.get('kind') != kind:
                item['kind'] = kind
                if item.get('model') != 'tree':
                    item.pop('size', None)     # it was meant for another kind. A size he said comes back later
            if kind == 'dagger' and re.search(r'\b(?:curved|crescent|sickle\w*|hooked)\b', text):
                item.setdefault('options', {})['hooked'] = True


BUILD = dict(chunky=r'chunky|stubby|squat|stocky|stout|hefty|bulky|fat', slender=r'slender|slim|skinny|narrow|thin|spindly|lanky|willowy')


def shaped(order, design):
    """A chunky axe, slender trees: the word stands before the thing it is about."""
    text = plain(order)
    for item in design.get('items', []):      # "rune etched", "mossy stone": no color, but something on it
        if re.search(r'\b(?:runes?|runic)\b', text) and (item.get('model') == 'sword' and item.get('kind', 'long') in ('long', 'broad', 'dagger') or item.get('model') == 'hammer' and item.get('kind', 'war') == 'war'):
            item['options'] = {**(item.get('options') or {}), 'runes': True}
        if item.get('model') == 'chest' and (m := re.search(r'\b(star|moon|cross) (?:pattern|emblem|motif|symbol|crest|shape|design)', text)):
            item['options'] = {**(item.get('options') or {}), 'front': m[1]}
        if item.get('model') == 'chest' and re.search(r'\b(?:mossy (?:stone|rock|old|ancient|wooden)|moss covered|overgrown|with moss)\b', text):
            item['options'] = {**(item.get('options') or {}), 'moss': True}
    if design.get('arrange') == 'square' and not design.get('walls') and re.search(r'\b(?:clay|adobe|mud ?brick|sandstone)\b', text):
        design['walls'] = 'd2a070'
    for start, _, model, _ in said(text):
        before = re.split(r'[,.;]? (?:and|with|on|in|of|for) ', text[max(0, start - 60):start])[-1]
        for item in design.get('items', []):
            if item.get('model') == model and 'build' not in item:
                found = [b for b, words in BUILD.items() if re.search(rf'\b(?:{words})\b', before)]
                if model == 'tree' and re.search(r'\b(?:twist\w*|gnarl\w*|crooked|curv\w*|bent|lean(?:ing)?)\b', before):
                    item.setdefault('options', {})['twisted'] = True
                if len(found) == 1 and len(item.get('size') or {}) < 2:
                    item['build'] = found[0]


def said(text):
    """(start, end, model, word) for each thing he names, in order."""
    return sorted((m.start(), m.end(), model, m[0]) for model, words in THINGS for m in re.finditer(rf'\b(?:{words})\b', text))


def excused(text, models):
    """A toadstool lamp is one thing: with a model for one of the two words the other one is only how it looks."""
    names = said(text)
    # "toadstool lamp", "crate style treasure chest", "axe shaped sword"
    pairs = [(a[2], b[2]) for a, b in zip(names, names[1:]) if re.fullmatch(r' (?:(?:style|styled|like|shaped|type|inspired|themed|esque)(?: [a-z]+){0,2} )?|(?: prop)?(?: that is)? (?:shaped like|in the shape of) an? (?:[a-z]+ ){0,3}', text[a[1]:b[0]])]
    return {b for a, b in pairs if a in models} | {a for a, b in pairs if b in models}


def trimmed(order, design):
    """Takes out what he never spoke of, and gems that belong on the chest. A square may have more in it."""
    items, text = design.get('items', []), plain(order)
    chest = next((i for i in items if i.get('model') == 'chest'), None)
    if chest and re.search(r'\b(?:gem\w*|jewel\w*|crystals?)\b', text) and re.search(r'\b(?:gem\w*|jewel\w*|crystals?)\b[^,.;]{0,24}\b(?:front|lid|sides?|corners?|studded|inlaid|set)\b|\b(?:decorated|adorned) with\b|\b(?:studded|inlaid|set|encrusted|decorated|adorned|(?:be)?jewel(?:l)?ed|bejewelled)\b', text):
        n = counted(text, r'(?:gems?|gemstones?|jewels?)')
        chest['options'] = {**(chest.get('options') or {}), 'front': f'gems{n}' if n in (1, 2, 4, 5) else 'gems1' if re.search(r'\ban? (?:(?!set|row)[a-z]+ ){0,3}(?:gem|jewel|gemstone|crystal)\b', text) else 'gems'}
        if re.search(r'\bglow\w* (?:[a-z]+ ){0,2}(?:gem|jewel|crystal)', text) and not re.search(r'\b(?:interior|inside|within|coins?)\b', text):
            chest['options'].pop('glow', None)         # the gem glows, not the chest
    there, nouns = {i.get('model') for i in items}, dict(THINGS)
    inside = {part for model in there for part in WITHIN.get(model, ()) if part in nouns and not counted(text, nouns[part])
              and not re.search(rf'\b(?:big|large|huge|giant|massive|separate|loose|extra)\b(?: [a-z]+)?? (?:{nouns[part]})\b', text)}
    items[:] = [i for i in items if i.get('model') not in inside]
    if design.get('arrange') == 'square' or len(items) < 2:
        return
    named = {model for *_, model, _ in said(text)}
    if any(i.get('model') in named for i in items):
        items[:] = [i for i in items if i.get('model') in named]
    chest = next((i for i in items if i.get('model') == 'chest'), None)
    if chest and re.search(r'\bcoins?\b', text):
        items[:] = [i for i in items if i.get('model') != 'coin']      # the gold is in it
    if chest and re.search(r'\b(?:gem\w*|jewel\w*|crystals?)\b', text) and any(i.get('model') == 'gem' for i in items):
        items[:] = [i for i in items if i.get('model') != 'gem']


def subject(order, design, catalog, again):
    """What he wants has to be in it: not a staff for a crystal, and not the nearest model for something that is none."""
    text = plain(order)
    models = {i.get('model') for i in design.get('items', [])}
    if models & {'sword', 'axe', 'spear', 'hammer', 'bow', 'scythe', 'staff'} and re.search(r'\b(?:weapon|blade)\b', text) and not design.get('new'):
        return                                # a "dual blade weapon" has no other name
    names = ' '.join(str(n.get('name', '')).lower() for n in design.get('new', []))
    every = [(end, model, word) for _, end, model, word in said(text)]
    if not every and not design.get('new') and design.get('arrange') != 'square' and not again:
        raise ValueError(f"No model is called what he asked for. If {', '.join(map(str, models))} really is that thing, give the same answer again. Otherwise build it under new.")
    phrase = re.search(r"\b(?:make|create|build|model|sculpt|design|craft|generate|need|needs|want|like|love|produce|have|get|give me|forge)\b (?:me |us )?(.*?)(?:,| with\b| that\b| which\b| in\b| for\b| on\b| whose\b| having\b| and\b| made\b| lying\b| standing\b| resting\b|;|$)", text)
    if phrase and (heads := [(end, model, word) for end, model, word in every if phrase.start(1) < end <= phrase.end(1)]):
        end, model, word = max(heads)
        # A compound name can describe a different object, not a stock model plus an accessory.
        if re.search(r'\bon (?:an? |the )?(?:[\w-]+ ){0,3}[\w-]+', text[end:]) and any(
                word in n['name'].lower().split() and any(w in n['name'].lower().split() for w in re.findall(r'\b[\w-]{4,}\b', text[end:]))
                for n in design.get('new', [])):
            return                            # a single joined assembly already includes its support
        compound = text[end:phrase.end(1)].strip()
        if compound and any((word + ' ' + compound) in n['name'].lower() for n in design.get('new', [])):
            return
        if any(' ' in (name := n['name'].lower()) and name.endswith(' ' + word) and phrase[1].endswith(name)
               and name[:-len(word)].strip() not in catalog.get(model, {}).get('kinds', {}) for n in design.get('new', [])):
            return
        if model in catalog and model not in models | excused(text, models) and (not again or word.rstrip('s') not in names) and not (model == 'house' and 'clocktower' in models):
            raise ValueError(f"He asked for {word}: that is the model {model} in items, with the kinds {', '.join(catalog[model]['kinds'])}. Do not build it under new.")


def check(order, design, catalog, again=False, labels=None):
    """Says what is missing, so that the brain can mend it."""
    text = plain(order)
    for words, n in ((r'(?:a )?(?:matching )?(?:pair|couple|duo) of(?: twin)?', '2'), (r'(?:a )?(?:trio|triplet) of', '3'), (r'(?:a )?quartet of', '4'), (r'a dozen', '12')):
        text = re.sub(rf'\b{words}\b', n, text)
    have = {}
    for item in design.get('items', []):
        have[item.get('model')] = have.get(item.get('model'), 0) + (item.get('count') or 1)
    fresh = ' '.join(str(n.get('name', '')).lower() for n in design.get('new', []))
    fresh += ' ' + str(design.get('missing') or '').lower()
    for thing in design.get('new', []):
        for label in (labels or {}).get(thing['name'], ([],))[0]:
            fresh += ' ' + re.sub(r'[_-]?(?:[LR]|\d+)$', '', label).lower()
    for word in UNMODELED.findall(text):
        if word.startswith('rune') and have.keys() & {'sword', 'hammer'}:
            continue
        if word.rstrip('s') not in fresh and word.rstrip('s') not in have and not again and not any(word in (i.get('kind') or '') for i in design.get('items', [])) and not re.search(rf'\b{word}[ -](?:shaped|like|style|themed|tower|brown|blue|green)', text):
            raise ValueError(f'There is no model for {word}. If he wants one in it, build it from solids under new and keep the rest. If he does not, give the same answer again.')
    owned, free = dict(THINGS), excused(text, set(have))
    for model, words in THINGS:
        found = re.search(rf'\b(?:{words})\b', text)
        if not found or model not in catalog or model in free and model not in have:
            continue
        told = counted(text, words)
        if model in ('gem', 'key', 'rock', 'tree', 'planter', 'sign', 'orb', 'table', 'pedestal', 'grass', 'barrel', 'arch', 'house', 'crown', 'bow', 'bell', 'book') and told is None:
            continue                          # "press a key", "a gem in the hilt", "palm motif": words with other uses
        if model == 'stall' and 'awning' in found[0] and 'cart' in have or model == 'door' and have:
            continue                          # "a cottage with a red door"
        if model in ('gem', 'coin') and have and model not in have:
            continue                          # they sit on something else
        if model not in have and not re.search(rf'\b(?:{owned[model]})\b', fresh):
            if model == 'house' and re.search(r'\b(?:clock|bell) ?tower', text) and 'clocktower' in have:
                continue
            raise ValueError(f'He asked for {found[0]}: put the model {model} into items.')
        if told and model in have and have[model] != told and not (model == 'gem' or told > 40):
            raise ValueError(f'He asked for {told} {found[0]}, the design has {have[model]}.')


def central(order, design):
    """"Willows around a pond": what the others stand around is in the middle."""
    items = design.get('items', [])
    if len(items) < 2 or design.get('arrange') == 'square':
        return
    text = plain(order)
    for start, _, model, _ in said(text):
        if re.search(r'\b(?:around|round|surrounding|encircling|circling) (?:an? |the )?(?:[a-z]+ ){0,3}$', text[:start]):
            for item in items:
                if item.get('model') == model and item.get('count', 1) == 1:
                    item['place'], design['arrange'] = 'centre', 'ring'


def spaced(design, catalog):
    """A tree of its usual width would grow into the next one, if he named how far they stand from each other."""
    for item in design.get('items', []) if design.get('apart') else ():
        kinds = catalog.get(item.get('model'), {}).get('kinds', {})
        wide = (kinds.get(item.get('kind')) or next(iter(kinds.values()), [0]))[0]
        if .5 * wide < .9 * design['apart'] < wide and not item.get('size') and not item.get('vary'):
            item['size'] = dict(width=round(.9 * design['apart'], 2))


def lacking(answer, design, catalog, order):
    """What the second look found missing, without what is there after all. Colors are held against the order in paint and whole."""
    if re.match(r'\W*NONE\b', answer):
        return []
    facts, order, out = told(design, catalog).lower(), plain(order), []
    have = {i.get('model') for i in design.get('items', [])} | ({'lantern', 'house', 'tree'} if design.get('arrange') == 'square' else set())
    for phrase in re.sub(r'(?i)^\W*missing\W*', '', answer.strip().split('\n')[0]).split(',')[:4]:
        phrase = re.sub(r'^(?:and|no|a lack of|missing) ', '', phrase.strip(' .*-()').lower())
        words = re.findall('[a-z]{3,}', re.sub(rf'\b(?:{HUE}|the|and|with|two|set|its|for|that)\b', '', phrase))
        if design.get('arrange') == 'square' and re.search(r'\b(?:paths?|plaza|paving|cobble\w*|roads?|lanes?|streets?)\b', phrase):
            continue
        if not words or len(phrase) > 48 or len(words) > 5 or re.search(r'\b(?:style\w*|poly|export\w*|material|unity|godot|roblox|format|colou?rs?|built|tones?|spacing|apart|slow\w*|gentl\w*|short|smooth\w*|throw\w*|trigger\w*)\b', phrase):
            continue
        if not any(w[:5] in order for w in words) or 'shape' not in phrase and any(w[:5] in facts for w in words):
            continue
        if (things := {model for *_, model, _ in said(phrase)}) and things <= have and not re.search(r'\b(?:more|second|third|another|\d)\b', phrase):
            continue
        if re.search(r'\b(?:motion|animation|movement|rotat\w*|spin\w*|swing\w*|slam\w*|lifts?|flips?|twists?)\b', phrase) and any(i.get('action') for i in design.get('items', []) + design.get('new', [])):
            continue                          # it moves, and moving has seen to how
        out.append(phrase)
    return out


def told(design, catalog):
    """The design in plain words, to hold it against the wish once more."""
    lines = []
    for item in design.get('items', []) + design.get('new', []):
        kinds = catalog.get(item.get('model'), {}).get('kinds', {})
        name = item.get('model') or item.get('name')
        parts = [f"{item.get('count', 1)} x {name}" + (f" ({item.get('kind') or next(iter(kinds))})" if kinds else ' (built from simple solids)')]
        for side, metres in (item.get('size') or {}).items():
            parts.append(f'{side} {metres:g} m')
        if item.get('vary'):
            parts.append(f"{item['vary'][0]} from {item['vary'][1]:g} to {item['vary'][2]:g} m")
        for part, value in (item.get('colors') or {}).items():
            codes = value if isinstance(value, list) else [value]
            parts.append(f"{part} " + ' and '.join(dict.fromkeys(family(c) + {'m': ' metal', 'e': ' glowing'}.get(c[6:], '') for c in codes)))
        for key, value in (item.get('options') or {}).items():
            parts.append(f'{key}: {value}' if value not in (True, False) else key if value else f'no {key}')
        if item.get('build'):
            parts.append(item['build'])
        parts.append('with ' + ' '.join(catalog.get(item.get('model'), {}).get('colors', [])))
        parts.append({'willow': 'drooping branches', 'shard': 'crystal'}.get(item.get('kind'), {'chest': 'hinged lid, bands, lock, studs, rivets, gold coins inside', 'tree': 'rounded canopy, canopies, crown, trunk, branches, foliage', 'crate': 'lid', 'lantern': 'glass', 'drone': 'rotors', 'sword': 'crossguard, hilt, arc', 'house': 'chimney, windows, cozy', 'campfire': 'logs, ring of little rocks and stones, flame'}.get(item.get('model'), '')))
        if item.get('on'):
            parts.append('on top of ' + ('everything else' if item['on'] == 'all' else item['on']))
        if item.get('action'):
            parts.append('moves: ' + ' and '.join({'hover': 'hover, bob, float up and down', 'swing': 'swing in an arc, slash, flick', 'open': 'open, tilt, hinge', 'spin': 'spin, rotate, turn', 'sway': 'sway, tilt, rock'}.get(a, str(a)) for a in item['action']) + (f" by {item['degrees']:g} degrees" if item.get('degrees') else ''))
        lines.append(', '.join(filter(None, parts)))
    where = {'square': 'a paved village square: a round cobblestone plaza, courtyard or marketplace with houses, trees, lamps, bushes, flowers and paths around it, on a ground with grass', 'row': 'standing in a row', 'ring': 'standing in a ring', 'grove': 'standing in a loose group'}.get(design.get('arrange'))
    if where:
        lines.append(where + (f", {design['across']:g} m across" if design.get('across') else ''))
    return '\n'.join(lines)


def motion_text(order):
    """Floating contents describe a surface detail, not an animation of the vessel."""
    return re.sub(r'\b(?:floating|floats?) (?:on|in|inside|at) (?:the |its )?(?:surface|top|liquid|water|drink)\b', '', order.lower())


def moving(order, design, catalog):
    """The motion he asked for, on the thing that can do it."""
    text = re.sub(r'\b(?:open (?:book|air|top)|turn(?:s|ed)? (?:into|out)|floating (?:\w+ )?islands?|return\w*)\b', ' ', motion_text(order))
    text = re.sub(r'\bswings? open\b|\bsprings? open\b', 'opens', text)
    if re.search(r'\b(?:arc|attack|slash|strike|chop)\b', text) and any(catalog.get(i.get('model'), {}).get('held') for i in design.get('items', [])):
        text = re.sub(r'\b(?:rotat|turn|spin)\w*\b', 'swings', text)          # a blade that "rotates in an arc" strikes
    if re.search(r'\b(?:side to side|pendulum|back and forth)\b', text) and 'spin' not in text:
        text = re.sub(r'\b(?:rotat|turn|mov)\w*\b', 'swings', text)
    asked = [act for act, words in MOVES if re.search(rf'\b(?:{words})\b', text)]
    things = design.get('items', []) + design.get('new', [])
    for act in asked:
        if any(act in (t.get('action') or []) for t in things):
            continue
        fits = [t for t in things if act != 'open' or catalog.get(t.get('model'), {}).get('opens') or t.get('motion')]
        if act in ('swing', 'thrust'):        # weapons do that, or one single thing that hangs or swings
            fits = [t for t in things if catalog.get(t.get('model'), {}).get('held')] or (fits if act == 'swing' and len(things) == 1 and 'open' not in asked else [])
        elif act in ('hover', 'spin', 'sway') and design.get('arrange') == 'square':
            fits = [t for t in fits if t.get('model') not in ('house', 'fence')]
        if fits:
            fits[0].setdefault('action', []).append(act)
    flying = [i for i in design.get('items', []) if 'hover' in (i.get('action') or []) and 'on' not in i]
    if len(flying) == 1 and len(things) > 1 and design.get('arrange') != 'square' and re.search(r'\b(?:above|over) (?:it|them|the|a|its)\b', text):
        flying[0]['on'] = 'all'               # over the middle of everything else
    if re.search(r'end over end|somersault|cartwheel|tumbl', text):
        for thing in things:
            if 'spin' in (thing.get('action') or []):
                thing['axis'] = 'Y'
    if m := re.search(rf'\b({NUMBER}) ?degrees?\b', numbers(text)):
        for thing in things:
            if set(thing.get('action') or []) & {'open', 'swing'} and 1 <= float(m[1]) <= 360:
                thing['degrees'] = float(m[1])
    for thing in things:                      # nothing moves that he did not ask to move
        if 'hover' not in asked and not re.search(r'\b(?:above|off the ground|raised|lifted)\b', text):
            thing.pop('lift', None)
        if thing.get('action'):
            thing['action'] = [a for a in dict.fromkeys(thing['action']) if a in asked]
            if not thing['action']:
                del thing['action']
