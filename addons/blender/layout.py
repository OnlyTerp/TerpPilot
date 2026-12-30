"""Seed common assemblies and groups in metres before visual review."""
import math
import re

from .spoken import numbers

PALETTE = dict(red='be3832', blue='366dc4', green='38834b', yellow='edb733', orange='df732a',
               teal='258f92', purple='7146a8', pink='eb80a8', gold='e1aa35m', bronze='b77039m',
               silver='bdc7d6m', steel='9caec5m', black='262236', white='edf3ff', gray='727888',
               grey='727888', brown='804728', dark='432831', emerald='0a975f', crimson='ae203c',
               copper='c07649m', turquoise='39b3ad', violet='7654be', amber='efa637', ruby='b8203b',
               golden='e1aa35m', brass='d9a43dm', iron='41404am')
COLORS = r'\b(' + '|'.join(PALETTE) + r')\b'


def finish_parts(order, parts):
    # Only change a material when the user actually linked a color to this role.
    text = order.lower()
    for role, labels in [('roof|roofs', ('Roof',)), ('blade', ('Blade', 'Tip')),
                         ('grip|handle|hilt', ('Grip',)), ('guard|crossguard', ('Guard',)),
                         ('pommel', ('Pommel',)), ('lock|latch|clasp', ('Latch',)),
                         ('trim(?:med)?|bands?|straps?|binding', ('Band', 'Strap', 'Binding'))]:
        color = re.search(COLORS + r'(?:[ -](?:metal|leather|stone|wooden|tiled|cross))?[ -](?:' + role + r')\b', text)
        if color:
            for part in parts:
                if part[0].rsplit('.', 1)[-1] in labels:
                    part[2] = PALETTE[color[1]]


def row(kind, color, *coords):
    return ' '.join([kind, color, *(f'{v:.4g}' for v in coords)])


def grove(text, colors):
    count = re.search(r'\b(\d+) (?:[a-z-]+ ){0,4}(?:trees|pines|oaks|firs|spruces)\b', text)
    amount = int(count[1]) if count else 4 if re.search(r'\b(?:set|collection|grove|pack|trees|forest|cluster|pines|oaks)\b', text) else 1
    if not 1 <= amount <= 18:
        return ''
    evergreen = bool(re.search(r'\b(?:pine|fir|spruce|evergreen|conifer)s?\b', text))
    broad = bool(re.search(r'\b(?:oak|maple|deciduous|birch|round|broadleaf)s?\b', text))
    species = re.search(r'\b(willow|palm|birch|cypress)(?:es|s)?\b', text)
    if species:
        colors = [c for c in colors if c not in ('edf3ff', '804728', '432831')]
    if not colors:
        colors = ['c84328', 'e98a27', 'dbab32'] if re.search(r'\b(?:autumn|fall)\b', text) else ['206d57', '6b9b38', '428749']
    columns = amount if 'row' in text else min(amount, math.ceil(math.sqrt(amount * 1.5)))
    parts = []
    for i in range(amount):
        pine = evergreen if evergreen != broad else i % 2 == 0
        x = (i % columns - (columns - 1)/2) * 3.15
        y = (i // columns) * 3.2 + .35 * (i % 2)
        height = (5 if pine else 4) * (1 - .09 * ((i * 3) % 4))
        width = (2 if pine else 2.9) * (1 - .08 * (i % 3))
        kind = species[1] if species else 'pine' if pine else 'oak'
        if kind == 'cypress':
            width *= .5
        parts.append(row(kind, colors[i % len(colors)], x, y, 0, width, width, height))
    return '\n'.join(parts)


def square(text, colors):
    count = re.search(r'\b(\d+) (?:[a-z-]+ ){0,3}(?:houses|cottages|buildings)\b', text)
    homes = int(count[1]) if count else 3
    if not 1 <= homes <= 6:
        return ''
    roofs = colors or ['a9382b', '256177', 'b36924', '61733b']
    parts = ['box 9ca193 0 0 0 14 12 .18', 'box ccb398 0 0 .17 12 .18 .03', 'box ccb398 0 0 .17 .18 11 .03']
    sites = ((-4.6, 3.6), (4.6, 3.6), (-4.6, -2.5), (4.6, -2.5), (-4.6, .55), (4.6, .55))
    for i, (x, y) in enumerate(sites[:homes]):
        parts.append(row('house', roofs[i % len(roofs)], x, y, .18, 3.3, 2.75, 4.2 - .42 * (i % 2)))
    if re.search(r'\b(?:stall|awning|marketplace)\w*\b', text):
        parts += ['box 8b5827 0 4 .18 3 1 .92', 'roof c34132 0 4 2.4 3.6 2 .86']
        for x in (-1.35, 1.35):
            parts.append(row('box', '7b4b24', x, 4, 1, .15, .15, 1.42))
    if 'well' in text:
        parts += ['cylinder 91705b 0 0 .18 2.25 2.25 .95', 'cylinder 257c99 0 0 1.12 1.88 1.88 .04',
                  'ring c8ae8d 0 0 1.09 2.45 2.45 .24', 'roof 9e3930 0 0 2.6 3 2 .88']
        for x in (-1, 1):
            parts.append(row('box', '744226', x, 0, 1.08, .18, .18, 1.55))
    else:
        parts += ['cylinder 7e7883 0 0 .18 3.2 3.2 .48', 'cylinder 39acc6 0 0 .64 2.94 2.94 .1',
                  'ring d0c3ab 0 0 .62 3.4 3.4 .28', 'stump c0ada1 0 0 .7 .6 .6 1',
                  'cylinder d0c3ab 0 0 1.64 1.58 1.58 .25', 'cylinder 39acc6 0 0 1.86 1.38 1.38 .08',
                  'ball 56c6e5 0 0 1.92 .26 .26 .58']
    for x in (-2, 2):
        parts += [row('cylinder', '3d3435', x, 1.8, .18, .14, .14, 2.2), row('ball', 'ffcf62', x, 1.8, 2.34, .52, .52, .56)]
    count = re.search(r'\b(\d+) (?:\w+ )?benches\b', text)
    for x, y in ((-1.5, -3.7), (1.5, -3.7), (-1.5, -5), (1.5, -5))[:int(count[1]) if count else 2]:
        parts += [row('box', '93572b', x, y, .6, 1.65, .5, .13), row('box', '754126', x, y-.22, .67, 1.65, .1, .53)]
        for leg in (-.62, .62):
            parts.append(row('box', '4e3330', x+leg, y, .18, .15, .37, .45))
    if homes < 4:
        parts.append('oak 438847 4.5 -2.7 .18 2.9 2.9 3.8')
    return '\n'.join(parts)


def layout(order):
    text = numbers(order.lower())
    colors = [PALETTE[c] for c in re.findall(COLORS, text)]
    if re.search(r'\b(?:(?:village|town|market) square|plaza|square with)\b', text):
        return square(text, colors)
    if re.search(r'\b(?:trees?|pines?|firs?|oaks?|spruces?|grove|forest)\b', text) and not re.search(r'\b(?:sword|chest|house|cottage|building|hut)\b', text):
        return grove(text, colors)
    if re.search(r'\bchest\b', text) and not re.search(r'\b(?:sword|armor|armour|plate|piece)\b', text):
        wood = next((c for c in colors if not c.endswith('m')), '944924')
        kind = 'vault' if re.search(r'\b(?:round\w*|domed?|barrel|arch\w*|curved)\b', text) else 'chest'
        body = row(kind, wood, 0, 0, 0, 1.15, .7, .78)
        opening = re.search(r'\b(?:open\w*|hinge\w*|animated)\b', text)
        if re.search(r'\b(?:gem|ruby|jewel|crystal|emerald)\w*\b', text):
            body += '\n' + row('+gem' if opening else 'gem', '1aa37b' if 'emerald' in text else 'b51638',
                               0, -.37, .42, .13, .074, .12)
        angle = re.search(r'\b(\d+) degrees?\b', text)
        return body + (f'\n@ open X -{angle[1] if angle else 105} 0 0 0' if opening else '')
    if re.search(r'\b(?:sword|longsword|broadsword|saber|sabre|scimitar|dagger)\b', text) and not re.search(r'\b(?:shield|scabbard|rack|stone|pedestal)\b', text):
        color = re.search(COLORS + r' (?:long|broad)?sword', text)
        kind = 'saber' if re.search(r'\b(?:curved|saber|sabre|scimitar)\b', text) else 'sword'
        blade = row(kind, PALETTE[color[1]] if color else 'c0cedem', 0, 0, 0, .32, .073, 1.2)
        if re.search(r'\b(?:gem|ruby|jewel|crystal|emerald)\w*\b', text):
            blade += '\n' + row('gem', '1aa37b' if 'emerald' in text else 'b51638', 0, -.036, .25, .072, .055, .088)
        if re.search(r'\b(?:swing|slash|sway)\w*\b', text):
            return blade + '\n@ swing Y 65 0 0 .155'
        if re.search(r'\b(?:spin|turn|rotat)\w*\b', text):
            return blade + '\n@ turn Z 360 0 0 .155'
        if 'hover' in text:
            return blade + '\n@ hover Z .2 0 0 .155'
        return blade
    return ''
