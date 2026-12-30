"""Repeatable assemblies sized by the artist. Coordinates are fractions of the envelope."""

ASSEMBLIES = ('oak', 'pine', 'house', 'chest', 'sword')


def expand(row, motion):
    name, kind, color, moving, x, y, z, w, d, h, *angles = row
    if kind not in ASSEMBLIES:
        yield row
        return
    if any(angles):
        raise ValueError('Use assemblies upright, rotate only individual solids.')

    def part(label, shape, tint, u, v, bottom, width, depth, height, hinged=False):
        return [name[:24] + '.' + label, shape, tint, moving or hinged,
                x + u*w, y + v*d, z + bottom*h, width*w, depth*d, height*h, 0, 0, 0]

    wood, dark, gold = '774425', '412639', 'e6a738m'
    if kind in ('oak', 'pine'):
        yield part('Bark', 'stump', wood, 0, 0, 0, .18, .18, .65)
        tint = ''.join(f'{min(255, round(v * 1.2) + 6):02x}' for v in bytes.fromhex(color[:6]))
        if kind == 'oak':
            yield part('Crown', 'ball', color, -.13, 0, .32, .74, 1, .52)
            yield part('Branch', 'ball', color, .22, .05, .4, .56, .62, .41)
            yield part('Leaves', 'ball', tint, .03, -.05, .58, .67, .75, .42)
        else:
            for i, diameter in enumerate((1, .8, .61)):
                yield part('Bough', 'cone', color if i < 2 else tint, 0, 0, .19 + i*.2, diameter, diameter, .41)
    elif kind == 'house':
        yield part('Stucco', 'box', 'f0ce95', 0, 0, 0, .9, .9, .63)
        yield part('Roof', 'roof', color, 0, 0, .62, 1, 1, .38)
        yield part('Chimney', 'box', '924632', .26, .18, .63, .12, .14, .33)
        yield part('Door', 'box', wood, 0, -.45, 0, .23, .04, .42)
        for side in (-1, 1):
            for wall in (-1, 1):
                yield part('Window', 'box', dark, .285*side, .45*wall, .23, .19, .03, .24)
                yield part('Pane', 'box', 'ffbb54', .285*side, .466*wall, .25, .15, .015, .20)
    elif kind == 'sword':
        yield part('Pommel', 'ball', gold, 0, 0, 0, .22, 1, .06)
        yield part('Grip', 'cylinder', dark, 0, 0, .045, .16, .75, .19)
        yield part('Guard', 'box', gold, 0, 0, .22, 1, .93, .044)
        yield part('Blade', 'box', color, 0, 0, .254, .25, .45, .64)
        yield part('Tip', 'cone', color, 0, 0, .89, .25, .45, .11)
        yield part('Fuller', 'box', '576470m', 0, 0, .29, .048, .47, .53)
    else:
        opening = bool(motion and motion[0] == 'open')
        if opening:
            motion[1:] = ['X', -105, x, y + .48*d, z + .65*h]
            moving = False
        yield part('Floor', 'box', wood, 0, 0, 0, 1, .97, .12)
        for sign in (-1, 1):
            yield part('End', 'box', color, sign*.45, 0, .11, .10, .81, .54)
            yield part('Side', 'box', color, 0, sign*.44, .11, 1, .09, .54)
            for side in (-1, 1):
                yield part('Strap', 'box', dark, side*.32, sign*.485, .025, .08, .03, .625)
        yield part('Loot', 'box', gold, 0, 0, .1, .8, .8, .33)
        yield part('Lid', 'box', color, 0, 0, .65, 1, .97, .18, opening)
        yield part('Crown', 'box', color, 0, 0, .81, 1, .77, .18, opening)
        for side in (-1, 1):
            yield part('Band', 'box', dark, side*.32, 0, .65, .08, 1, .19, opening)
            yield part('Binding', 'box', dark, side*.32, 0, .83, .08, .8, .17, opening)
        yield part('Latch', 'box', gold, 0, -.495, .43, .17, .062, .33, opening)
        yield part('Lock', 'box', dark, 0, -.53, .52, .042, .02, .12, opening)
