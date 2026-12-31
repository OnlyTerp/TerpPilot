"""Hand-written game props for blender_pilot.py. Sizes in metres, front towards -Y, ground at z=0.

Every prop is made of closed shells in a few rigid pieces. A piece has its origin where an engine
turns it: the hinge of a lid, the grip of a sword, the foot of a tree.
"""
from array import array
import math
import random
from types import SimpleNamespace

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

TAU = math.tau
UP = Vector((0, 0, 1))


def mix(a, b, t):
    return ''.join(f'{round(x + (y - x) * t):02x}' for x, y in zip(bytes.fromhex(a[:6]), bytes.fromhex(b[:6]))) + a[6:]


def lit(code, t=.2):
    return mix(code, 'fff2c2', t)


def dim(code, t=.2):
    return mix(code, '1c1a3c', t)


def toned(plain, green, share):
    """A mood for the whole asset: greens go one way, everything else a little the other. What glows stays."""
    def turn(code):
        r_, g, b = bytes.fromhex(code[:6])
        if code[6:] == 'e':
            return code
        return mix(code, green, .55) if g > r_ + 8 and g > b + 8 else mix(code, plain, share)
    return turn


MOODS = dict(forest=toned('5a4a2c', '2f6b35', .14), desert=toned('e8b878', 'b3a24e', .24), snow=toned('d5e4f5', 'dfeaf2', .24), night=toned('1f2a5c', '16304f', .46))


class Palette:
    """All colors of an asset in one small texture, so that an engine draws it with one material."""
    CELLS, PIXELS = 32, 8

    def __init__(self, mood=''):
        self.codes, self.mood = [], MOODS.get(mood)
        self.material = bpy.data.materials.new('Palette')

    def index(self, code):
        if self.mood:
            code = self.mood(code)
        if code not in self.codes:
            if len(self.codes) == self.CELLS ** 2:
                raise ValueError('Too many colors in one asset.')
            self.codes.append(code)
        return self.codes.index(code)

    def corner(self, index):
        return index % self.CELLS / self.CELLS, index // self.CELLS / self.CELLS

    def image(self, name, pick, data=False):
        side = self.CELLS * self.PIXELS
        alpha = not data and any(c.endswith('t') for c in self.codes)
        img = bpy.data.images.new(name, side, side, alpha=alpha, is_data=data)
        pixels = array('f', [0, 0, 0, 1]) * (side * side)
        for i, code in enumerate(self.codes):
            rgb = array('f', (*pick(code), .16 if alpha and code.endswith('t') else 1)) * self.PIXELS
            for y in range(self.PIXELS):
                at = 4 * ((i // self.CELLS * self.PIXELS + y) * side + i % self.CELLS * self.PIXELS)
                pixels[at:at + len(rgb)] = rgb
        img.pixels.foreach_set(pixels)
        # FBX embeds just one packed image per filename, even for generated maps.
        img.filepath_raw = f'//{img.name}.png'
        img.pack()
        return img

    def finish(self, name='Palette'):
        """m after a color is metal, e glows, g is polished."""
        mat = self.material
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED').inputs

        def texture(label, pick, data=False):
            node = nodes.new('ShaderNodeTexImage')
            node.image, node.interpolation = self.image(name + label, pick, data), 'Closest'
            return node.outputs['Color']

        def color(code):
            return [x / 255 for x in bytes.fromhex(code[:6])]
        links.new(texture('', color), shader['Base Color'])
        paint = nodes[-1]
        kinds = {c[6:] for c in self.codes}
        shader['Roughness'].default_value = .8
        if 't' in kinds:
            links.new(paint.outputs['Alpha'], shader['Alpha'])
        if kinds & {'m', 'g', 't'}:
            split = nodes.new('ShaderNodeSeparateColor')
            rough = {'m': .36, 'g': .16, 't': .1}
            links.new(texture(' surface', lambda c: (1, rough.get(c[6:], .8), .55 * (c[6:] == 'm')), True), split.inputs[0])
            links.new(split.outputs['Green'], shader['Roughness'])
            links.new(split.outputs['Blue'], shader['Metallic'])
        if 'e' in kinds:
            links.new(texture(' glow', lambda c: color(c) if c[6:] == 'e' else (0, 0, 0)), shader['Emission Color'])
            shader['Emission Strength'].default_value = 1.1
        nodes.active = paint                  # the Solid view shows the active one


class Piece:
    def __init__(self, name, palette, rng, pivot=(0, 0, 0), parent=None):
        self.name, self.palette, self.rng = name, palette, rng
        self.pivot, self.parent = Vector(pivot), parent
        self.motion = None
        self.bm = bmesh.new()
        self.ink = self.bm.faces.layers.int.new('ink')

    def shell(self, points, faces, color, at=(0, 0, 0), turn=None, bevel=0, edge=None):
        """One closed body. color is a code, one code per face, or a function of the face."""
        move = Matrix.Translation(at)
        if turn:
            move = move @ Euler([math.radians(a) for a in turn]).to_matrix().to_4x4()
        bm = self.bm
        verts = [bm.verts.new(move @ Vector(p)) for p in points]
        made = [bm.faces.new([verts[i] for i in f]) for f in faces]
        return self.close(made, color, bevel, edge)

    def close(self, made, color, bevel=0, edge=None):
        bm, ink = self.bm, self.ink
        bmesh.ops.recalc_face_normals(bm, faces=made)
        for f in made:
            f.normal_update()
        origin = made[0].verts[0].co.copy()
        if sum((f.calc_center_median() - origin).dot(f.normal) * f.calc_area() for f in made) < 0:
            bmesh.ops.reverse_faces(bm, faces=made)
            for f in made:
                f.normal_update()
        for i, f in enumerate(made):
            f[ink] = self.palette.index(color if isinstance(color, str) else color(f) if callable(color) else color[i])
        if bevel:
            sharp = {e for f in made for e in f.edges if e.calc_face_angle(0) > .45}
            new = bmesh.ops.bevel(bm, geom=list(sharp), offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)['faces']
            if edge:
                for f in new:
                    f[ink] = self.palette.index(edge)
            made = new
        self.last = made[0]                   # one face of the newest body
        return self

    def box(self, w, d, h, at, color, turn=None, bevel=None, edge=None, taper=(1, 1)):
        """at is the middle of the bottom. taper is the size of the top face."""
        points = [(x * w / 2 * (taper[0] if z else 1), y * d / 2 * (taper[1] if z else 1), z * h)
                  for z in (0, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        return self.shell(points, faces, color, at, turn, .09 * min(w, d, h) if bevel is None else bevel, edge)

    def loft(self, rings, color, at=(0, 0, 0), turn=None, bevel=0, edge=None):
        """Rings of the same number of points, joined one after the other. A ring of one point is a tip.
        With a list of colors: one for each band, the last one for all that follow. The caps take the ones next to them."""
        points, faces, bands, starts = [], [], [], []
        for ring in rings:
            starts.append(len(points))
            points += ring
        n = max(map(len, rings))
        for k in range(len(rings) - 1):
            a, b, small, big = starts[k], starts[k + 1], len(rings[k]), len(rings[k + 1])
            for i in range(n):
                j = (i + 1) % n
                faces.append((a, b + j, b + i) if small == 1 else (a + i, a + j, b) if big == 1 else (a + i, a + j, b + j, b + i))
                bands.append((k, i))
        for k in (0, len(rings) - 1):
            if len(rings[k]) > 1:
                faces.append(tuple(range(starts[k], starts[k] + n)))
                bands.append((min(k, len(rings) - 2), -1))
        if isinstance(color, (list, tuple)):
            color = [color[min(k, len(color) - 1)] for k, _ in bands]
        elif callable(color) and color.__code__.co_argcount >= 2:
            color = [color(k, i) for k, i in bands]
        return self.shell(points, faces, color, at, turn, bevel, edge)

    def lathe(self, profile, color, at=(0, 0, 0), seg=12, turn=None, bevel=0, edge=None, phase=.5):
        """profile: (radius, height) from below. A radius of 0 is a point."""
        rings = [[(0, 0, z)] if not r else
                 [(r * math.cos(TAU * (i + phase) / seg), r * math.sin(TAU * (i + phase) / seg), z) for i in range(seg)]
                 for r, z in profile]
        return self.loft(rings, color, at, turn, bevel, edge)

    def tube(self, path, radii, color, seg=6, squash=1, bevel=0):
        """A closed tube along a path. A radius of 0 at an end is a point."""
        path = [Vector(p) for p in path]
        radii = radii if isinstance(radii, (list, tuple)) else [radii] * len(path)
        rings, side = [], None
        for i, p in enumerate(path):
            along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = along.orthogonal() if side is None else side - along * side.dot(along)
            side.normalize()
            other = along.cross(side)
            rings.append([p] if not radii[i] else
                         [p + radii[i] * (math.cos(TAU * j / seg) * side + squash * math.sin(TAU * j / seg) * other) for j in range(seg)])
        return self.loft(rings, color, bevel=bevel)

    def plate(self, outline, thick, at, color, turn=None, bevel=None, edge=None):
        """A flat outline (x, z) with thickness along y."""
        n = len(outline)
        points = [(x, y * thick / 2, z) for y in (-1, 1) for x, z in outline]
        faces = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return self.shell(points, faces, color, at, turn, .15 * thick if bevel is None else bevel, edge)

    def wedge(self, outline, inner, thick, color, rim, at=(0, 0, 0), turn=None):
        """A ground blade: flat in the middle, thin along the outline."""
        n = len(outline)
        points = [(x, y, z) for y, line in ((-thick / 2, inner), (0, outline), (thick / 2, inner)) for x, z in line]
        faces = [tuple(range(n)), tuple(range(2 * n, 3 * n))]
        faces += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in (0, 1) for i in range(n)]
        return self.shell(points, faces, [color, color] + [rim] * (2 * n), at, turn)

    def ring(self, radius, thick, at, color, turn=None, seg=16, sides=6, tall=None):
        tall = tall or thick
        points, faces = [], []
        for i in range(seg):
            a = TAU * i / seg
            for j in range(sides):
                b = TAU * (j + .5) / sides
                r = radius + thick * math.cos(b)
                points.append((r * math.cos(a), r * math.sin(a), tall * math.sin(b)))
        for i in range(seg):
            for j in range(sides):
                k, m = (i + 1) % seg, (j + 1) % sides
                faces.append((i * sides + j, k * sides + j, k * sides + m, i * sides + m))
        return self.shell(points, faces, color, at, turn)

    def blob(self, size, at, color, detail=2, rough=.1, flat=.45):
        """A lump with facets. flat: how much of the lower half is pressed in. at is its middle."""
        bm = self.bm
        verts = bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)['verts']
        spin = Euler([self.rng.uniform(0, TAU) for _ in range(3)]).to_matrix()
        for v in verts:
            p = spin @ v.co * (1 + self.rng.uniform(-rough, rough))
            if p.z < 0:
                p.z *= 1 - flat
            v.co = Vector((p.x * size[0] / 2, p.y * size[1] / 2, p.z * size[2] / 2)) + Vector(at)
        return self.close(list({f for v in verts for f in v.link_faces}), color)

    def hull(self, points, color, at=(0, 0, 0), bevel=0, edge=None):
        bm = self.bm
        verts = [bm.verts.new(Vector(p) + Vector(at)) for p in points]
        out = bmesh.ops.convex_hull(bm, input=verts)
        inside = [v for v in out['geom_interior'] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.delete(bm, geom=inside, context='VERTS')
        left = [v for v in verts if v.is_valid]
        bmesh.ops.dissolve_limit(bm, angle_limit=.12, verts=left, edges=list({e for v in left for e in v.link_edges}))
        left = [v for v in left if v.is_valid]
        self.close(list({f for v in left for f in v.link_faces}), color, bevel, edge)
        # a flat corner of the hull can leave a sliver
        bmesh.ops.dissolve_degenerate(bm, dist=.004 * max(abs(c) for q in points for c in q), edges=list({e for f in body(self.last) for e in f.edges}))
        return self

    def mesh(self):
        """Colors in the first UV map, an unwrap without overlaps for light or paint in the second."""
        bm = self.bm
        bmesh.ops.translate(bm, verts=list(bm.verts), vec=-self.pivot)
        bm.normal_update()
        tint, flat = bm.loops.layers.uv.new('Palette'), bm.loops.layers.uv.new('Unwrap')
        cell = 1 / Palette.CELLS
        for f in bm.faces:
            points = project(f, f.normal)
            span = max(max(p.x for p in points) - min(p.x for p in points), max(p.y for p in points) - min(p.y for p in points))
            low = Vector((min(p.x for p in points), min(p.y for p in points)))
            corner = Vector(self.palette.corner(f[self.ink]))
            for loop, p in zip(f.loops, points):
                loop[tint].uv = corner + Vector((.25 * cell, .25 * cell)) + (p - low) * (.5 * cell / span)
        unwrap(bm, flat)
        bm.faces.layers.int.remove(self.ink)
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.uv_layers.active_index = 0
        mesh.materials.append(self.palette.material)
        return mesh


def project(face, normal):
    u = normal.cross(UP)
    u = u.normalized() if u.length > .01 else Vector((1, 0, 0))
    v = normal.cross(u)
    return [Vector((loop.vert.co.dot(u), -loop.vert.co.dot(v))) for loop in face.loops]


def unwrap(bm, layer):
    """Neighbours that face about the same way become one island. Islands stand on shelves, all in one scale."""
    islands, done = [], set()
    for first in bm.faces:
        if first in done:
            continue
        done.add(first)
        island = [first]
        for f in island:
            for e in f.edges:
                for g in e.link_faces:
                    if g not in done and g.normal.dot(first.normal) > .8:
                        done.add(g)
                        island.append(g)
        flat = [project(f, first.normal) for f in island]
        low = Vector([min(p[i] for points in flat for p in points) for i in (0, 1)])
        high = Vector([max(p[i] for points in flat for p in points) for i in (0, 1)])
        islands.append((high - low, low, island, flat))
    islands.sort(key=lambda s: -s[0].y)
    area = sum(s[0].x * s[0].y for s in islands)
    gap = .012 * math.sqrt(area)
    width = max(math.sqrt(sum((s[0].x + gap) * (s[0].y + gap) for s in islands)) * 1.06, max(s[0].x for s in islands) + 2 * gap)
    x = y = gap
    shelf, spots = 0, []
    for size, *_ in islands:
        if x + size.x + gap > width:
            x, y, shelf = gap, y + shelf + gap, 0
        spots.append((x, y))
        x += size.x + gap
        shelf = max(shelf, size.y)
    scale = 1 / max(width, y + shelf + gap)
    for (_, low, island, flat), spot in zip(islands, spots):
        for f, points in zip(island, flat):
            for loop, p in zip(f.loops, points):
                loop[layer].uv = (p - low + Vector(spot)) * scale


class Prop:
    """What a model function fills. The first piece carries the others."""
    def __init__(self, seed, palette):
        self.rng, self.palette, self.pieces = random.Random(seed), palette, []
        self.free = ()                        # pieces that are meant to float
        self.edge = None                      # where a blade of a named length begins

    def piece(self, name, pivot=(0, 0, 0)):
        self.pieces.append(Piece(name, self.palette, self.rng, pivot, self.pieces[0] if self.pieces else None))
        return self.pieces[-1]

    def tone(self, code, spread=.12):
        """One of three shades, so that planks and stones are not all the same."""
        return self.rng.choice((code, lit(code, spread), dim(code, spread)))


def leafy(code, low, high):
    """Light from above: bright on top, deep and cool below."""
    shades = [dim(code, .5), dim(code, .27), code, lit(code, .14), lit(code, .32)]

    def pick(face):
        t = .5 * (face.normal.z + 1) * .62 + .38 * (face.calc_center_median().z - low) / (high - low)
        return shades[max(0, min(4, int(t * 5.2 - .2)))]
    return pick


def bent(rng, height, lean, steps=5):
    """A trunk line with a soft S."""
    a = rng.uniform(0, TAU)
    x, y = math.cos(a) * lean, math.sin(a) * lean
    return [Vector((x * math.sin(t * 2.2) , y * math.sin(t * 2.2), height * t)) for t in (i / (steps - 1) for i in range(steps))]


# Trees

def roots(p, r, bark, count=5):
    for i in range(count):
        a = TAU * (i + p.rng.uniform(-.2, .2)) / count
        c, s, far = math.cos(a), math.sin(a), r * p.rng.uniform(2, 2.6)
        p.pieces[0].tube([(c * r * .3, s * r * .3, r * 2.1), (c * r * .95, s * r * .95, r * .75), (c * far, s * far, -.02 * r)],
                         [r * .62, r * .52, r * .2], dim(bark, .1), 6)


def oak(p, s):
    t, rng, bark = p.piece('Oak'), p.rng, s.colors['bark']
    r = .062 * s.h * s.thick
    trunk = bent(rng, .56 * s.h, (.17 if s.twisted else .05) * s.w)
    t.tube(trunk, [r * 1.45, r * 1.02, r * .9, r * .84, r * .7], [dim(bark, .14), bark, lit(bark, .08), bark], 8)
    roots(p, r, bark)
    fork = trunk[2]
    lumps = [((0, 0, .7), .62, .46)]
    count = 6
    turn = rng.uniform(0, TAU)
    for i in range(count):
        a = turn + TAU * (i + rng.uniform(-.16, .16)) / count
        lumps.append(((math.cos(a) * .285, math.sin(a) * .285, rng.uniform(.5, .62)), rng.uniform(.39, .47), rng.uniform(.28, .35)))
    for i in range(3):
        a = turn + .5 + TAU * (i + rng.uniform(-.16, .16)) / 3
        lumps.append(((math.cos(a) * .15, math.sin(a) * .15, rng.uniform(.8, .86)), rng.uniform(.38, .44), rng.uniform(.25, .3)))
    for (x, y, z), w, h in lumps:
        spot = Vector((x * s.w, y * s.w, z * s.h))
        if math.hypot(x, y) > .25:
            t.tube([fork, fork.lerp(spot, .5) + Vector((0, 0, -.03 * s.h)), spot], [r * .6, r * .42, r * .25], bark, 5)
        t.blob((w * s.w, w * s.w, h * s.h * 1.05), spot, leafy(s.colors['leaves'], .36 * s.h, s.h), 2, .075)


def birch(p, s):
    t, rng, bark = p.piece('Birch'), p.rng, s.colors['bark']
    r = .03 * s.h * s.thick
    line = bent(rng, .86 * s.h, (.3 if s.twisted else .06) * s.w, 15)
    t.tube(line, [r * (1.3 - .95 * i / 14) for i in range(15)],
           lambda k, i: dim(bark, .35) if k < 1 else bark if (i + k // 3) % 3 else dim(bark, .08), 8)
    for _ in range(17):                       # dark scars across the bark, each its own size and place
        f, a = rng.uniform(.05, .62), rng.uniform(0, TAU)
        k = min(13, int(f * 14))
        spot, wide = line[k].lerp(line[k + 1], f * 14 - k), r * (1.3 - .95 * f)
        t.box(wide * rng.uniform(.5, 1.25), wide * .3, s.h * rng.uniform(.006, .017), spot + Vector((math.cos(a), math.sin(a), 0)) * wide * .84, '3b3534',
              (0, rng.uniform(-7, 7), math.degrees(a) + 90), 0)
    turn = rng.uniform(0, TAU)
    leaves = leafy(s.colors['leaves'], .32 * s.h, s.h)
    for i in range(9):
        z = (.5, .54, .58, .63, .68, .73, .79, .86, .92)[i]
        a, out = turn + i * 2.4, (.24, .25, .26, .24, .22, .18, .14, .08, 0)[i]
        spot = Vector((math.cos(a) * out * s.w, math.sin(a) * out * s.w, z * s.h)) + (Vector((line[min(14, int(z * 14 / .86))].x, line[min(14, int(z * 14 / .86))].y, 0)) if s.twisted else Vector())
        start = line[min(14, int(z * 14 / .86) - 2)]
        if i < 4:
            t.tube([start, start.lerp(spot, .55) + Vector((0, 0, .015 * s.h)), spot], [r * .42, r * .3, r * .16], dim(bark, .06), 5)
        w = (.5, .56, .6, .61, .6, .57, .52, .46, .4)[i] * rng.uniform(.94, 1.05)
        t.blob((w * s.w, w * s.w, (.155 + .04 * (i % 2)) * s.h), spot, leaves, 2, .1, .25)


def pine(p, s):
    t, rng, bark, leaf = p.piece('Pine'), p.rng, s.colors['bark'], s.colors['leaves']
    r = .042 * s.h * s.thick
    t.tube([(0, 0, 0), (0, 0, .07 * s.h), (0, 0, .3 * s.h), (0, 0, .8 * s.h)], [r * 1.5, r * 1.1, r * .9, r * .4], [dim(bark, .15), bark, bark], 8)
    roots(p, r, bark, 4)
    tiers, seg = 5, 9
    for k in range(tiers):
        f = k / (tiers - 1)
        low, high = (.17 + .58 * f) * s.h, (.17 + .58 * f + .33 - .09 * f) * s.h
        wide = s.w / 2 * (1 - .68 * f ** .9)
        shift, phase = Vector((rng.uniform(-.02, .02) * s.w, rng.uniform(-.02, .02) * s.w, 0)), rng.random()
        skirt, waist = [], []
        for i in range(2 * seg):
            a = TAU * (i / 2 + phase) / seg
            tip = i % 2 == 0
            out = wide * (rng.uniform(.95, 1.05) if tip else .74)
            skirt.append(Vector((math.cos(a) * out, math.sin(a) * out, low + (rng.uniform(-.02, .008) if tip else .032) * s.h)) + shift)
            waist.append(Vector((math.cos(a) * wide * (.68 if tip else .54), math.sin(a) * wide * (.68 if tip else .54), low + .27 * (high - low))) + shift)
        shade = mix(dim(leaf, .22), lit(leaf, .12), f)
        snow = s.snow
        t.loft([[Vector((0, 0, low + .09 * s.h)) + shift], skirt, waist, [Vector((0, 0, high)) + shift]],
               lambda b, i, c=shade: dim(c, .45) if b == 0 else ('f2f7fd' if b == 2 or i % 7 == 3 else c) if snow else
               (c if i % 4 < 2 else dim(c, .13)) if b == 1 else (lit(c, .1) if i % 4 < 2 else lit(c, .2)))


def redwood(p, s):
    """A bare trunk for the lower half, a narrow crown of short tiers above."""
    t, rng, bark, leaf = p.piece('Redwood'), p.rng, s.colors['bark'], s.colors['leaves']
    r = .034 * s.h * s.thick
    t.tube([(0, 0, 0), (0, 0, .05 * s.h), (0, 0, .2 * s.h), (0, 0, .55 * s.h), (0, 0, .9 * s.h)], [r * 1.7, r * 1.2, r, r * .8, r * .3],
           lambda k, i: bark if i % 3 else dim(bark, .16), 10)
    roots(p, r, bark, 5)
    for i in range(4):                        # a few short dead branches under the crown
        a, z = i * 2.4 + rng.uniform(0, 1), (.36 + .035 * i) * s.h
        t.tube([(0, 0, z), (math.cos(a) * r * 3, math.sin(a) * r * 3, z + .012 * s.h)], [r * .24, r * .1], dim(bark, .1), 5)
    tiers, seg = 7, 8
    for k in range(tiers):
        f = k / (tiers - 1)
        low, high = (.5 + .37 * f) * s.h, (.5 + .37 * f + .17 - .04 * f) * s.h
        wide = s.w / 2 * (1 - .66 * f ** 1.1) * (.86 if k == 0 else 1)
        phase, skirt, waist = rng.random(), [], []
        for i in range(2 * seg):
            a = TAU * (i / 2 + phase) / seg
            tip = i % 2 == 0
            out = wide * (rng.uniform(.92, 1.05) if tip else .7)
            skirt.append(Vector((math.cos(a) * out, math.sin(a) * out, low + (rng.uniform(-.016, .006) if tip else .022) * s.h)))
            waist.append(Vector((math.cos(a) * wide * (.66 if tip else .5), math.sin(a) * wide * (.66 if tip else .5), low + .3 * (high - low))))
        shade = mix(dim(leaf, .2), lit(leaf, .12), f)
        t.loft([[Vector((0, 0, low + .06 * s.h))], skirt, waist, [Vector((0, 0, high))]],
               lambda b, i, c=shade: dim(c, .4) if b == 0 else ('f2f7fd' if s.snow and (b == 2 or i % 7 == 3) else (c if i % 4 < 2 else dim(c, .13)) if b == 1 else (lit(c, .1) if i % 4 < 2 else lit(c, .2))))


def cypress(p, s):
    t, rng, leaf = p.piece('Cypress'), p.rng, s.colors['leaves']
    r = .02 * s.h * s.thick
    t.tube([(0, 0, 0), (0, 0, .05 * s.h), (0, 0, .3 * s.h)], [r * 1.6, r, r], s.colors['bark'], 7)
    roots(p, r, s.colors['bark'], 4)
    seg, phase = 9, rng.random()
    profile = ((.0, .1), (.32, .085), (.5, .19), (.5, .34), (.44, .5), (.34, .66), (.22, .81), (.1, .93), (0, 1))
    rings = []
    for k, (w, z) in enumerate(profile):
        ring = []
        for i in range(seg if w else 1):
            a = TAU * (i + phase + k * .5) / seg
            out = w * s.w * rng.uniform(.88, 1.08) * (1.05 if (i + k) % 2 else .92)
            ring.append((math.cos(a) * out, math.sin(a) * out, (z + (rng.uniform(-.018, .018) if w else 0)) * s.h))
        rings.append(ring)
    rise = leafy(leaf, 0, s.h)
    t.loft(rings, lambda f: dim(rise(f), .16) if rng.random() < .3 else rise(f))


def blade(t, path, wide, colors, thick=.12, notch=0, across=None):
    """A leaf with a raised middle along a path, closed. notch cuts the edge like a palm frond."""
    path = [Vector(q) for q in path]
    n, rings = len(path) - 1, []
    for i, q in enumerate(path):
        along = (path[min(i + 1, n)] - path[max(i - 1, 0)]).normalized()
        side = across or along.cross(UP)
        side = side.normalized() if side.length > .01 else Vector((1, 0, 0))
        up = side.cross(along)
        w = wide[i] * (1 - notch * (i % 2))
        rings.append([q] if not wide[i] else [q - side * w - up * w * .35, q + up * w * thick, q + side * w - up * w * .35, q - up * w * thick * 1.4])
    t.loft(rings, lambda k, i: colors[0] if i == 0 else colors[1] if i == 1 else colors[2])


def palm(p, s):
    t, rng, bark, leaf = p.piece('Palm'), p.rng, s.colors['bark'], s.colors['leaves']
    a, r = rng.uniform(-.6, .6), .034 * s.h * s.thick
    lean, top = Vector((math.cos(a), math.sin(a), 0)) * .17 * s.h, .8 * s.h
    line, radii, tones = [], [], []
    joints = 11
    for i in range(joints):
        f = i / joints
        for g, wide in ((f, .9), (f + .93 / joints, 1.16)):
            line.append(lean * g ** 1.9 + Vector((0, 0, top * g)))
            radii.append(r * wide * (1.5 - .75 * g if g > .08 else 1.75))
            tones.append(bark if i % 2 else dim(bark, .12))
    t.tube(line, radii, tones, 8)
    crown = line[-1]
    t.blob((r * 3.2, r * 3.2, r * 3), crown, dim(leaf, .3), 1, .05)
    for i in range(3):
        b = a + TAU * i / 3 + .5
        t.blob((r * 1.9, r * 1.9, r * 2.1), crown + Vector((math.cos(b) * r * 1.5, math.sin(b) * r * 1.5, -r * 1.1)), dim(mix(bark, '5b3316', .7), .1), 1, .03, 0)
    count = 11
    for i in range(count):
        b = a + TAU * (i + rng.uniform(-.2, .2)) / count
        high = i % 2
        reach, rise, drop = s.w / 2 * rng.uniform(.9, 1.04) * (.86 if high else 1), (.17 if high else .075) * s.h, (.03 if high else .2) * s.h
        out = Vector((math.cos(b), math.sin(b), 0))
        steps = 9
        path = [crown + out * reach * f + Vector((0, 0, rise * math.sin(f * 2.2) * 1.15 - drop * f ** 2.4)) for f in (j / (steps - 1) for j in range(steps))]
        wide = [.03, .075, .115, .13, .13, .12, .095, .06, 0]
        shade = lit(leaf, .12) if high else leaf
        blade(t, path, [w * s.w * .62 for w in wide], (shade, lit(shade, .16), dim(leaf, .35)), .3, .42)


def willow(p, s):
    t, rng, bark, leaf = p.piece('Willow'), p.rng, s.colors['bark'], s.colors['leaves']
    r = .06 * s.h * s.thick
    trunk = bent(rng, .6 * s.h, .1 * s.w)
    t.tube(trunk, [r * 1.5, r * 1.05, r * .95, r * .85, r * .6], [dim(bark, .14), bark, lit(bark, .08), bark], 8)
    roots(p, r, bark)
    top = Vector((trunk[-1].x, trunk[-1].y, 0))
    shade = leafy(leaf, .5 * s.h, s.h)
    turn = rng.uniform(0, TAU)
    t.blob((.5 * s.w, .5 * s.w, .3 * s.h), top + Vector((0, 0, .84 * s.h)), shade, 2, .08, .3)
    count = 8
    for i in range(count):                    # each branch ends in a cushion, and a tuft of thin strands hangs from it
        a = turn + TAU * (i + rng.uniform(-.15, .15)) / count
        far, high = (.3 if i % 2 else .235) * s.w, (.7 if i % 2 else .79) * s.h
        out = Vector((math.cos(a), math.sin(a), 0))
        spot = top + out * far + Vector((0, 0, high))
        t.tube([trunk[2 + i % 2], trunk[3].lerp(spot, .5) + Vector((0, 0, .02 * s.h)), spot], [r * .5, r * .34, r * .2], bark, 5)
        size = rng.uniform(.27, .33) * s.w
        t.blob((size, size, .17 * s.h), spot, shade, 2, .1, .3)
        long = rng.uniform(.34, .56) * s.h if i % 3 else rng.uniform(.2, .3) * s.h
        for k in range(8):
            b = a + (k - 3.5) * .42
            way = Vector((math.cos(b), math.sin(b), 0))
            start = spot + way * size * .3
            drop = min(long * rng.uniform(.55, 1.1) * (1 - .05 * abs(k - 3.5)), start.z - .06 * s.h)
            sway = way * size * rng.uniform(.18, .32)
            path = [start, start + sway * .8 + Vector((0, 0, -.07 * drop))] + [start + sway * (1 + .25 * f) + Vector((0, 0, -drop * f)) for f in (.35, .7, 1)]
            w, c = .0135 * s.w, rng.choice((leaf, lit(leaf, .1), dim(leaf, .12)))
            blade(t, path, [w * .8, w, w * 1.15, w * .9, 0], (dim(c, .22), dim(c, .3), c), .6, 0, Vector((-way.y, way.x, 0)))


def cactus(p, s):
    """A ribbed column with bent arms, spines and a flower."""
    t, rng, code = p.piece('Cactus'), p.rng, s.colors['leaves']
    h, r, seg = s.h, .3 * s.w / 2 * s.thick * 1.35, 14

    def column(path, wide):
        points = [Vector(q) for q in path]
        rings, n = [], len(points)
        for i, q in enumerate(points):
            along = (points[min(i + 1, n - 1)] - points[max(i - 1, 0)]).normalized()
            side = Vector((0, 1, 0))
            other = along.cross(side).normalized()
            k = wide * (1 if i < n - 2 else .82 if i == n - 2 else .4) * (.86 if i == 0 else 1)
            rings.append([q + k * (1 if j % 2 else .8) * (math.cos(TAU * j / seg) * side + math.sin(TAU * j / seg) * other) for j in range(seg)])
        t.loft(rings, lambda k, j: lit(code, .3) if j < 0 else lit(code, .16) if j % 2 else dim(code, .14))
        for i in range(1, n - 1):             # spines on the ribs
            for j in range(1, seg, 4):
                a, b = points[i], rings[i][j]
                t.tube([b, b + (b - a) * .3], [wide * .05, 0], 'f2e8cf', 4)
    column([(0, 0, 0), (0, 0, .12 * h), (0, 0, .35 * h), (0, 0, .6 * h), (0, 0, .82 * h), (0, 0, .94 * h), (0, 0, .99 * h)], r)
    turn = rng.uniform(-.5, .5)
    for i, x in enumerate((-1, 1)):
        low, top, far = (.34 + .13 * i + rng.uniform(-.03, .03)) * h, (.7 + .12 * i + rng.uniform(-.04, .04)) * h, s.w * .39
        c, q = math.cos(turn) * x, math.sin(turn) * x
        path = [(c * r * .4, q * r * .4, low), (c * far * .75, q * far * .75, low + .01 * h), (c * far, q * far, low + .08 * h), (c * far, q * far, (low + top) / 2 + .03 * h), (c * far, q * far, top - .03 * h), (c * far, q * far, top)]
        column(path, r * .66)
    for i in range(6):
        a = TAU * i / 6
        out = Vector((math.cos(a), math.sin(a), 0))
        blade(t, [Vector((0, 0, .975 * h)) + out * r * f + Vector((0, 0, r * .5 * math.sin(f * 2.4))) for f in (.05, .4, .75)], [r * .12, r * .26, r * .1], (s.colors['flower'], lit(s.colors['flower'], .2), dim(s.colors['flower'], .1)), .3)
    t.blob((r * .5,) * 3, (0, 0, 1.0 * h), 'f7c843', 1, 0, 0)


def bare(p, s):
    t, rng, bark = p.piece('Bare tree'), p.rng, s.colors['bark']
    r = .055 * s.h * s.thick
    trunk = bent(rng, .5 * s.h, .06 * s.w)
    t.tube(trunk, [r * 1.5, r * 1.05, r * .9, r * .8, r * .62], [dim(bark, .14), bark, bark, lit(bark, .06)], 7)
    roots(p, r, bark)

    def grow(start, way, long, thick, level):
        middle = start + way * long * .5 + Vector([rng.uniform(-.1, .1) * long for _ in range(3)])
        end = start + way * long + Vector((0, 0, .12 * long))
        t.tube([start, middle, end], [thick, thick * .72, thick * .45 if level else 0], lit(bark, .05 * (2 - level)), 5)
        for _ in range(3 if level == 2 else 2 if level else 0):
            grow(middle.lerp(end, rng.uniform(.1, .95)), (way + Vector([rng.uniform(-.8, .8) for _ in range(3)]) + Vector((0, 0, .25))).normalized(),
                 long * .62, thick * .5, level - 1)
    turn = rng.uniform(0, TAU)
    for i in range(4):
        a = turn + TAU * i / 4
        grow(trunk[2 + i % 3], Vector((math.cos(a) * .8, math.sin(a) * .8, .75)).normalized(), .36 * s.h, r * .55, 2)


# Undergrowth and stone

def bush(p, s):
    t, rng = p.piece('Bush'), p.rng
    leaf = leafy(s.colors['leaves'], 0, s.h)
    turn = rng.uniform(0, TAU)
    lumps = [((0, 0, .5), .66, .92)]
    for i in range(5):
        a = turn + TAU * (i + rng.uniform(-.15, .15)) / 5
        lumps.append(((math.cos(a) * .29, math.sin(a) * .29, rng.uniform(.26, .36)), rng.uniform(.4, .5), rng.uniform(.52, .7)))
    for i in range(4):
        a = turn + .6 + TAU * (i + rng.uniform(-.2, .2)) / 4
        lumps.append(((math.cos(a) * .2, math.sin(a) * .2, rng.uniform(.6, .72)), rng.uniform(.3, .38), rng.uniform(.42, .5)))
    spots = []
    for (x, y, z), w, h in lumps:
        at = Vector((x * s.w, y * s.d, z * s.h))
        t.blob((w * s.w, w * s.d, h * s.h), at, leaf, 2, .1, .3)
        spots.append((at, w * s.w / 2, h * s.h / 2))
    if s.berries:
        size = .07 * s.w
        for i in range(26):
            at, w, h = spots[i % len(spots)]
            a, b = rng.uniform(0, TAU), rng.uniform(.25, 1.2)
            spot = at + Vector((math.cos(a) * math.cos(b) * w, math.sin(a) * math.cos(b) * w, math.sin(b) * h)) * .98
            if spot.z > .12 * s.h:
                t.blob((size, size, size), spot, s.colors['extra'], 1, .02, 0)


def tuft(t, rng, at, wide, high, code, count):
    turn = rng.uniform(0, TAU)
    for i in range(count):
        a = turn + i * 2.4
        out = Vector((math.cos(a), math.sin(a), 0))
        near, tall, lean = wide * .32 * math.sqrt(i / count), high * rng.uniform(.62, 1) * (1 - .3 * i / count), wide * rng.uniform(.12, .3)
        foot = Vector(at) + out * near
        path = [foot + out * lean * f ** 2 + Vector((0, 0, tall * f * (1 - .13 * f))) for f in (0, .38, .72, 1)]
        w = high * .055
        c = rng.choice((code, lit(code, .14), dim(code, .1)))
        blade(t, path, [w * .8, w, w * .72, 0], (c, lit(c, .16), dim(c, .28)), .3, 0, Vector((-out.y, out.x, 0)))


def grass(p, s):
    tuft(p.piece('Grass'), p.rng, (0, 0, 0), s.w, s.h, s.colors['leaves'], 15)


def flowers(p, s):
    t, rng, leaf = p.piece('Flowers'), p.rng, s.colors['leaves']
    tuft(t, rng, (0, 0, 0), s.w, s.h * .55, leaf, 12)
    turn = rng.uniform(0, TAU)
    for i in range(6):
        a = turn + i * 2.4
        far = .4 * s.w * math.sqrt((i + .3) / 6)
        top = Vector((math.cos(a) * far, math.sin(a) * far, s.h * rng.uniform(.66, .93)))
        t.tube([(top.x * .5, top.y * .5, 0), (top.x * .8, top.y * .8, top.z * .55), top], s.h * .017, dim(leaf, .1), 5)
        c, size = s.palette[i % len(s.palette)], s.h * .125
        for k in range(5):
            b = TAU * k / 5 + a
            out = Vector((math.cos(b), math.sin(b), 0))
            path = [top + out * size * f + Vector((0, 0, size * .5 * math.sin(f * 2))) for f in (.1, .55, 1)]
            blade(t, path, [size * .2, size * .42, size * .24], (c, lit(c, .18), dim(c, .15)), .3)
        t.lathe([(size * .3, 0), (size * .34, size * .2), (0, size * .36)], 'f7c843', top + Vector((0, 0, size * .1)), 6)


def stone(t, rng, size, at, code, moss=None, points=26, bevel=.03):
    cloud = []
    for i in range(points):
        z = 1 - 2 * (i + .5) / points
        a, r = i * 2.399 + rng.uniform(-.3, .3), math.sqrt(1 - z * z)
        k = rng.uniform(.82, 1.04)
        x, y, z = (max(-.75, min(.75, v * k)) / .75 for v in (r * math.cos(a), r * math.sin(a), z))
        cloud.append((x * size[0] / 2, y * size[1] / 2, max(z, -.62) * size[2] / 1.62 + size[2] * .62 / 1.62))
    shades = [dim(code, .34), dim(code, .16), code, lit(code, .16)]

    def pick(f):
        if moss and f.normal.z > .72:
            return moss if f.normal.z > .9 else dim(moss, .16)
        return shades[max(0, min(3, int((f.normal.z + .55) * 2.4 + rng.uniform(-.25, .25))))]
    t.hull(cloud, pick, at, bevel * min(size))


def rock(p, s):
    t, rng = p.piece('Rock'), p.rng
    moss = s.colors['moss'] if s.moss else None
    c = s.colors['stone']
    if s.kind == 'cluster':
        stone(t, rng, (.62 * s.w, .68 * s.d, s.h), (-.12 * s.w, .06 * s.d, 0), c, moss)
        stone(t, rng, (.44 * s.w, .5 * s.d, .58 * s.h), (.27 * s.w, -.06 * s.d, 0), dim(c, .06), moss)
        stone(t, rng, (.3 * s.w, .32 * s.d, .32 * s.h), (-.2 * s.w, -.32 * s.d, 0), lit(c, .05), None, 20)
        stone(t, rng, (.17 * s.w, .19 * s.d, .17 * s.h), (.12 * s.w, -.38 * s.d, 0), c, None, 18)
    elif s.kind == 'pillar':
        z = 0
        for i, (w, h) in enumerate(((1, .42), (.8, .38), (.6, .3))):
            stone(t, rng, (w * s.w, w * s.d, h * s.h), (rng.uniform(-.05, .05) * s.w, 0, z), c, moss if i == 2 else None)
            z += (h - .06) * s.h
    else:
        stone(t, rng, (s.w, s.d, s.h), (0, 0, 0), c, moss, 30)


# Boxes

def planks(p, t, w, h, thick, at, code, count, axis='x', turn=None, gap=.03, bevel=None):
    """Boards side by side in an upright w by h field, seen from -Y. at is the middle of its lower edge."""
    move = Matrix.Translation(at) @ (Euler([math.radians(a) for a in turn]).to_matrix().to_4x4() if turn else Matrix())
    for i in range(count):
        size = (w, thick, h / count * (1 - gap)) if axis == 'x' else (w / count * (1 - gap), thick, h)
        spot = (0, 0, h * i / count) if axis == 'x' else (w * ((i + .5) / count - .5), 0, 0)
        c = p.tone(code)
        t.box(*size, move @ Vector(spot), c, turn, bevel, lit(c, .2))


def studs(t, spots, size, code, turn=None):
    for at in spots:
        t.lathe([(size, 0), (size * .8, size * .45), (0, size * .7)], lit(code, .2), at, 6, turn)


def chest(p, s):
    rng, wood, trim, metal = p.rng, s.colors['wood'], s.colors['trim'], s.colors['lock']
    w, d = s.w, s.d
    domed = s.kind != 'flat'
    rise = {'wood': .3, 'barrel': .46, 'flat': .2, 'stone': .16}[s.kind] * s.h
    seam = s.h - rise - .02 * s.h
    b = p.piece('Chest')
    foot, wall = .07 * s.h, .075 * d
    dark = dim(wood, .5)
    rock = s.kind == 'stone'
    b.box(w * .99, d * .99, foot, (0, 0, 0), dim(trim, .1), edge=lit(trim, .22))
    b.box(w * .93, d * .9, foot * .8, (0, 0, foot * .8), dark, bevel=0)
    high = seam - foot
    rows = 2 if rock else 3
    for side in (-1, 1):
        planks(p, b, w * .95, high, wall, (0, side * (d * .475 - wall / 2), foot), wood, rows)
        planks(p, b, d * .86, high * .995, wall, (side * (w * .475 - wall / 2), 0, foot), wood, rows, turn=(0, 0, 90))
    # corners, bands and rivets
    post = .085 * w
    for x in (-1, 1):
        for y in (-1, 1):
            b.box(post, post, high + .01 * s.h, (x * (w - post) / 2, y * (d - post) / 2, foot * .95), trim, edge=lit(trim, .24))
        for y in (-1, 1):
            b.box(.075 * w, .035 * d, high, (x * .235 * w, y * .487 * d, foot), trim, edge=lit(trim, .24))
            studs(b, [(x * .235 * w, y * (.5 * d), foot + high * f) for f in (.2, .74)], .017 * w, trim, (-90 * y, 0, 0))
        b.ring(.062 * w, .014 * w, (x * (w / 2 + .012 * w), 0, foot + high * .56), metal, (0, 90, 0), 10, 5)
        b.box(.075 * w, .1 * d, .05 * s.h, (x * w * .497, 0, foot + high * .56 + .045 * w), trim, edge=lit(trim, .24))
    # loot
    if s.glow:                                # light that shines out under the lid
        for x, y, wide, long in ((0, -1, .97 * w, .02 * d), (0, 1, .97 * w, .02 * d), (-1, 0, .02 * d, .92 * d), (1, 0, .02 * d, .92 * d)):
            b.box(wide, long, .035 * s.h, (x * w * .478, y * d * .478, seam - .02 * s.h), s.colors['glow'], bevel=0)
    if s.loot:
        gold = s.colors['glow'] if s.glow else 'f2b632m'
        level = foot + high * .72
        b.blob((w * .82, d * .8, high * .62), (0, 0, level), lambda f: rng.choice((gold, lit(gold, .3), dim(gold, .16))), 2, .06, .2)
        for i in range(11):
            x, y = rng.uniform(-.3, .3) * w, rng.uniform(-.26, .26) * d
            z = level + high * .31 * math.sqrt(max(0, 1 - (2 * x / (w * .82)) ** 2 - (2 * y / (d * .8)) ** 2))
            c, size = rng.choice((gold, lit(gold, .25))), .045 * w
            b.lathe([(size, 0), (size, size * .28)], c, (x, y, z - size * .1), 8, (rng.uniform(-28, 28), rng.uniform(-28, 28), 0))
        for i, c in enumerate(s.gems):
            a = 1.3 + TAU * i / len(s.gems)
            gem(b, .1 * w, (math.cos(a) * .2 * w, math.sin(a) * .17 * d, level + high * .24), c)
    if s.moss:
        for x, y, wide in ((-.3, -.5, .3), (.42, -.49, .2), (.1, .49, .36), (-.48, .1, .16), (.48, .2, .16)):
            b.blob((wide * w, .14 * d, .16 * s.h), (x * w, y * d, .05 * s.h), leafy(s.colors['moss'], 0, .2 * s.h), 1, .1)
    # lid, turned about the upper back edge
    lid = p.piece('Lid', (0, d * .475, seam))
    lid.motion = ('open', 'X', -s.degrees)
    n = 9 if domed else 5
    brim = .052 * s.h

    def arc(f, grow=0, r=rise):
        """f from 0 at the front to 1 at the back."""
        if domed:
            a = math.pi * (1 - f)
            flat = .72 if s.kind == 'wood' else .95
            c, q = math.cos(a), math.sin(a)
            return (math.copysign(abs(c) ** flat, c) * -(d * .485 + grow) * -1, seam + brim * .6 + (r - brim * .6 + grow) * q ** flat)
        k, part = divmod(min(f * 5, 4.9999), 1)
        y, z = (a + (b - a) * part for a, b in ((line[int(k)], line[int(k) + 1]) for line in ((-1, -.99, -.62, .62, .99, 1), (0, .55, 1, 1, .55, 0))))
        return d * (.485 + grow / d) * y, seam + brim * .6 + (r - brim * .6 + grow) * z

    def staves(wide, low, high):
        for i in range(n):
            (y0, z0), (y1, z1) = arc((i + .004) / n, high), arc((i + .996) / n, high)
            (u0, v0), (u1, v1) = arc((i + .004) / n, low), arc((i + .996) / n, low)
            yield [(k * wide / 2, y, z) for k in (-1, 1) for y, z in ((y0, z0), (y1, z1), (u1, v1), (u0, v0))]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    for slab in staves(w * .95, -wall * .8, 0):
        c = p.tone(wood)
        lid.shell(slab, faces, c, bevel=.0045 * w, edge=lit(c, .2))
    for x in (-.455, -.235, .235, .455):
        wide = (.0425 if abs(x) > .4 else .0375) * w
        lid.loft([[(x * w + k * wide, *arc(i / n, high)) for k, high in ((-1, .008 * w), (-.8, .02 * w), (.8, .02 * w), (1, .008 * w), (1, -.004 * w), (-1, -.004 * w))] for i in range(n + 1)],
                 lambda k, i: lit(trim, .24) if i in (0, 2) else trim)
        for f in (.16, .38, .62, .84):      # rivets
            lid.blob((.034 * w,) * 3, (x * w, *arc(f, .017 * w)), lit(trim, .25), 1, 0, 0)
    for x in (-1, 1):                       # the closed ends
        line = [arc(i / n, -.004 * w) for i in range(n + 1)]
        lid.plate([(line[0][0], seam + .1 * brim), *line, (line[-1][0], seam + .1 * brim)], .05 * w, (x * w * .455, 0, 0), dim(wood, .08), (0, 0, 90), 0)
    for y in (-1, 1):
        lid.box(w * .985, .045 * d, brim, (0, y * d * .482, seam), trim, edge=lit(trim, .24))
    for x in (-1, 1):
        lid.box(.035 * w, d * .95, brim, (x * w * .476, 0, seam), trim, edge=lit(trim, .24))
    if s.moss:
        for f, x, wide in ((.72, -.3, .34), (.42, .32, .26), (.9, .15, .3)):
            y, z = arc(f)
            lid.blob((wide * w, .3 * d, .09 * s.h), (x * w, y, z), leafy(s.colors['moss'], s.h * .8, s.h), 1, .1)
    if s.front.startswith('gems'):
        n = int(s.front[4:] or 3)
        for i, x in enumerate(-.36 + .72 * i / (n - 1) for i in range(n)) if n > 1 else [(0, 0)]:
            code = s.colors['gem'] or s.gems[i % len(s.gems)]
            code = code if code[6:] == 'e' else code[:6] + 'g'
            b.lathe([(.05 * w, 0), (.05 * w, .012 * w)], metal, (x * w, -d * (.478 if abs(x) < .06 else .47), foot + high * .25), 8, (90, 0, 0))
            b.lathe([(.04 * w, .008 * w), (.028 * w, .03 * w), (0, .036 * w)], code, (x * w, -d * (.478 if abs(x) < .06 else .47), foot + high * .25), 8, (90, 0, 0))
    elif s.front in ('star', 'moon', 'cross'):
        shape = [(math.sin(TAU * i / 10) * (1 if i % 2 == 0 else .45), math.cos(TAU * i / 10) * (1 if i % 2 == 0 else .45)) for i in range(10)]
        if s.front == 'moon':
            shape = [(math.cos(a), math.sin(a)) for a in (.9 + 4.5 * i / 9 for i in range(10))] + [(.3 + .72 * math.cos(a), .72 * math.sin(a)) for a in (4.9 - 3.5 * i / 7 for i in range(8))]
        if s.front == 'cross':
            shape = [(.3, 1), (.3, .3), (1, .3), (1, -.3), (.3, -.3), (.3, -1), (-.3, -1), (-.3, -.3), (-1, -.3), (-1, .3), (-.3, .3), (-.3, 1)]
        for x in (-1, 1):
            b.plate([(x * .36 * w + u * .06 * w, foot + high * .5 + v * .06 * w) for u, v in shape], .03 * d, (0, -.478 * d, 0), metal, bevel=0)
    # lock
    b.box(.17 * w, .05 * d, .2 * s.h, (0, -.5 * d, seam - .22 * s.h), metal, edge=lit(metal, .35))
    b.lathe([(.02 * w, 0), (.02 * w, .012 * d)], '231c22', (0, -.523 * d, seam - .1 * s.h), 8, (90, 0, 0))
    b.box(.016 * w, .012 * d, .06 * s.h, (0, -.529 * d, seam - .165 * s.h), '231c22', bevel=0)
    lid.box(.1 * w, .055 * d, .12 * s.h, (0, -.515 * d, seam - .035 * s.h), lit(metal, .12), edge=lit(metal, .4))


def gem(t, size, at, code, turn=None):
    """A cut stone, point down."""
    n = 8
    rings = [[(0, 0, -.62 * size)]]
    for r, z, shift in ((.5, .0, 0), (.5, .06, 0), (.3, .24, .5)):
        rings.append([(r * size * math.cos(TAU * (i + shift) / n), r * size * math.sin(TAU * (i + shift) / n), z * size) for i in range(n)])
    shades = (dim(code, .2), code, lit(code, .24), dim(code, .06))
    t.loft(rings, lambda k, i: lit(code, .45) if i < 0 else shades[(i + k) % 4], at, turn)


def crate(p, s):
    t, wood = p.piece('Crate'), s.colors['wood']
    w, d, h = s.w, s.d, s.h
    beam, deep = .13 * min(w, d, h), .05 * min(w, d, h)
    if s.kind == 'lid':                       # hollow
        t.box(w - 2.4 * deep, d - 2.4 * deep, .1 * h, (0, 0, 1.2 * deep), dim(wood, .45), bevel=0)
        for x, y, wide, long in ((0, -1, w - 2.4 * deep, deep), (0, 1, w - 2.4 * deep, deep), (-1, 0, deep, d - 4.4 * deep), (1, 0, deep, d - 4.4 * deep)):
            t.box(wide, long, h - 2.4 * deep, (x * (w / 2 - 2 * deep), y * (d / 2 - 2 * deep), 1.2 * deep), dim(wood, .3), bevel=0)
    else:
        t.box(w - 2.4 * deep, d - 2.4 * deep, h - 2.4 * deep, (0, 0, 1.2 * deep), dim(wood, .45), bevel=0)
    frame = lit(wood, .1)
    count = 4
    for turn, across, out in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        spin = Matrix.Rotation(math.radians(turn), 4, 'Z')
        planks(p, t, across - 2 * beam * .8, h - 2 * beam * .8, deep, spin @ Vector((0, -out / 2 + deep * 1.35, beam * .8)), dim(wood, .1), count, 'z', (0, 0, turn))
        for z in (0, h - beam):
            c = p.tone(frame, .07)
            t.box(across - 2 * beam * .98, deep * 1.7, beam, spin @ Vector((0, -out / 2 + deep * .85, z)), c, (0, 0, turn), edge=lit(c, .24))
        if s.kind == 'braced':
            long = math.hypot(across - 2 * beam, h - 2 * beam)
            lean = math.degrees(math.atan2(h - 2 * beam, across - 2 * beam))
            c = p.tone(frame, .07)
            mid = Vector((0, -out / 2 + deep * 1.15, h / 2))
            down = Matrix.Rotation(math.radians(-lean), 3, 'Y') @ Vector((0, 0, beam * .45))
            t.box(long * .97, deep * .9, beam * .9, spin @ (mid - down), c, (0, -lean, turn), edge=lit(c, .24))
    for x in (-1, 1):
        for y in (-1, 1):
            c = p.tone(frame, .07)
            t.box(beam, beam, h, (x * (w - beam) / 2, y * (d - beam) / 2, 0), c, edge=lit(c, .24))
            size = .14 * beam
            for z in (beam * .5, h - beam * .5):
                studs(t, [(x * (w - beam) / 2, y * d / 2, z)], size, s.colors['trim'], (90 if y < 0 else -90, 0, 0))
                studs(t, [(x * w / 2, y * (d - beam) / 2, z)], size, s.colors['trim'], (0, 90 * x, 0))
    if s.kind == 'lid':                       # a box to open: walls inside, and the top turns about its back edge
        lid = p.piece('Lid', (0, d / 2, h))
        lid.motion = ('open', 'X', -s.degrees)
        lid.box(w * .96, d * .96, deep * .5, (0, 0, h + deep * .25), dim(wood, .2), bevel=0)
        for i in range(count):
            c = p.tone(wood)
            lid.box(w * 1.03, d * 1.03 / count * .98, deep, (0, d * 1.03 * ((i + .5) / count - .5), h), c, edge=lit(c, .2))
        for x in (-.32, .32):
            lid.box(beam, d * .98, deep, (x * w, 0, h + deep * .9), lit(wood, .12), edge=lit(wood, .3))
            lid.box(.05 * w, .03 * d, .13 * h, (x * w, -d * .52, h - .09 * h), s.colors['trim'], edge=lit(s.colors['trim'], .3))
            t.box(.06 * w, .03 * d, .12 * h, (x * w, d * .505, h - .12 * h), s.colors['trim'], edge=lit(s.colors['trim'], .3))
        return
    for i in range(count):
        c = p.tone(wood)
        t.box(w - 2 * beam, (d - 2 * beam) / count * .97, deep, (0, (d - 2 * beam) * ((i + .5) / count - .5), h - 1.6 * deep), c, edge=lit(c, .2))
    for y in (-1, 1):
        thin = beam - deep * 1.72             # what the side rails leave of it
        t.box(w - 2 * beam, thin, deep * 1.7, (0, y * (d / 2 - beam + thin / 2), h - deep * 1.7), frame, edge=lit(frame, .24))
        t.box(thin, d - 2 * beam, deep * 1.7, (y * (w / 2 - beam + thin / 2), 0, h - deep * 1.7), frame, edge=lit(frame, .24))


def barrel(p, s):
    t, wood, iron = p.piece('Barrel'), s.colors['wood'], s.colors['trim']
    r, h, seg = s.w / 2, s.h, 14

    def girth(z):
        return r * (.8 + .2 * math.sin(math.pi * z))
    tones = [p.tone(wood, .13) for _ in range(seg)]
    levels = (0, .1, .28, .5, .72, .9, 1)
    lip, deep = .1 * r, .05 * h
    rings = [(girth(z), z * h) for z in levels]
    t.lathe([(girth(0) - lip, deep), (girth(0) - lip, 0), *rings, (girth(1) - lip, h), (girth(1) - lip, h - (.6 * h if s.kind == 'lid' else deep))],
            lambda k, i: dim(wood, .35) if i < 0 else lit(tones[i], .16) if k == len(levels) + 1 else tones[i] if 0 < k <= len(levels) else dim(tones[i], .25), seg=seg)
    inner = girth(1) - lip * .9
    if s.kind == 'lid':                       # an open barrel under a lid that turns about its back edge
        lid = p.piece('Lid', (0, girth(1) * .96, h))
        lid.motion = ('open', 'X', -s.degrees)
        lid.lathe([(girth(1) * .98, h * 1.0), (girth(1) * 1.03, h * 1.012), (girth(1) * 1.03, h * 1.045), (girth(1) * .97, h * 1.057)], [iron, iron, lit(iron, .25)], seg=seg)
        for i in range(5):
            x, half = girth(1) * .94 * 2 * ((i + .5) / 5 - .5), girth(1) * .94 / 5 * .96
            long = 2 * math.sqrt(max(.0, (girth(1) * .92) ** 2 - (abs(x) + half * .4) ** 2))
            c = p.tone(lit(wood, .06))
            lid.box(2 * half, long, .03 * h, (x, 0, h * 1.045), c, edge=lit(c, .2))
        lid.ring(.09 * r, .02 * r, (0, -girth(1) * .5, h * 1.09), iron, (90, 0, 0), 10, 5)
    for i in range(0 if s.kind == 'lid' else 5):      # the head, board by board
        x = inner * 2 * ((i + .5) / 5 - .5)
        half = inner / 5 * .97
        reach = [math.sqrt(max(0, inner ** 2 - (x + k * half) ** 2)) for k in (-1, 1)]
        c = p.tone(lit(wood, .06))
        t.shell([(x + k * half, y * max(q, .05 * inner), z) for z in (h - deep * 1.2, h - deep * .55) for k, q in zip((-1, 1), reach) for y in (-1, 1)],
                [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)], c, bevel=.012 * r, edge=lit(c, .2))
    for z, tall in ((.075, .07), (.29, .055), (.71, .055), (.925, .07)):
        a, b, out = (z - tall / 2), (z + tall / 2), .035 * r
        t.lathe([(girth(a) * .96, a * h), (girth(a) + out, a * h), (girth(b) + out, b * h), (girth(b) * .96, b * h)],
                [dim(iron, .2), iron, lit(iron, .25)], seg=seg)
        spot = TAU * .25 / seg - math.pi / 2
        studs(t, [((girth(z) + out) * .985 * math.cos(spot), (girth(z) + out) * .985 * math.sin(spot), z * h)], .03 * r, iron, (90, 0, 0))
    if s.kind == 'tap':
        t.tube([(0, -r * .8, .2 * h), (0, -r * 1.22, .2 * h), (0, -r * 1.28, .15 * h)], [.075 * r, .07 * r, .055 * r], lit(wood, .2), 7)
        t.lathe([(.03 * r, 0), (.03 * r, .13 * r)], iron, (0, -r * 1.12, .2 * h + .05 * r), 6)
        t.box(.26 * r, .06 * r, .06 * r, (0, -r * 1.12, .2 * h + .16 * r), iron, edge=lit(iron, .3))


# Things to hold. The origin is where the hand is, so that a swing turns about the grip.

STEEL = 'b9c4d2m'


def wrapped(t, r, low, high, code, turns=7, x=0, y=0):
    """A grip with a leather wrap."""
    step = (high - low) / turns
    profile = [(r * .9, low)]
    for i in range(turns):
        profile += [(r * 1.06, low + step * (i + .25)), (r * 1.06, low + step * (i + .7)), (r * .92, low + step * (i + 1))]
    t.lathe(profile, lambda k, i: dim(code, .28) if k % 3 != 1 else code, (x, y, 0), 8)


def edge_line(steps, side, curve, wide):
    """One side of a blade: side -1 is the back of a curved one."""
    return [(curve(f) + side * wide(f), f) for f in steps]


def long_blade(t, base, tip, half, thick, code, bend=0, belly=0, single=False, groove=True, leaf=0):
    """Cross-sections from the guard to the point. bend leans the blade, belly widens it before the point."""
    rings, steps = [], 13
    long = tip - base
    for i in range(steps):
        f = i / (steps - 1)
        narrow = 1 - .16 * f + leaf * (math.sin(math.pi * min(1, f * 1.25)) - .5) if not single else 1 + belly * math.sin(min(1, f * 1.12) ** 1.6 * math.pi) - .12 * f
        point = 1 if f < .86 else math.sqrt(max(0, 1 - ((f - .86) / .14) ** 2)) if single else (1 - f) / .14
        w, y = half * narrow * point, thick / 2 * (1 - .35 * f)
        x, z = bend * long * f * f, base + long * f * (1 - .12 * abs(bend) * f)
        if i == steps - 1:
            rings.append([(x - (half * .55 if single and bend else 0), 0, z)])
            continue
        lean = math.atan2(2 * bend * f, 1)

        def spot(u, v):
            return x + u * w * math.cos(lean), v * y, z - u * w * math.sin(lean)
        fill = .45 if groove and .02 < f < .62 else .92
        if single:                            # the back is flat, the front is ground
            if point < 1:
                x -= half * .55 * (1 - point) * (1 if bend else 0)
            rings.append([spot(1, 0), spot(.42, 1), spot(-.35, fill), spot(-.8, 1), spot(-1, .55),
                          spot(-1, -.55), spot(-.8, -1), spot(-.35, -fill), spot(.42, -1)])
        else:
            rings.append([spot(1, 0), spot(.45, 1), spot(.16, fill), spot(-.16, fill), spot(-.45, 1),
                          spot(-1, 0), spot(-.45, -1), spot(-.16, -fill), spot(.16, -fill), spot(.45, -1)])
    bright, dark = lit(code, .5), dim(code, .3)
    if single:
        shade = [bright, code, code, dim(code, .16), dark, dim(code, .16), code, code, bright]
    else:
        shade = [bright, code, dark, code, bright, lit(code, .3), dim(code, .1), dark, dim(code, .1), lit(code, .3)]
    t.loft(rings, lambda k, i: shade[i])


def pommel(t, r, z, code, jewel=None):
    t.lathe([(r * .45, z - r * .95), (r * .98, z - r * .5), (r * .98, z + r * .35), (r * .5, z + r * .85)], [dim(code, .2), code, lit(code, .25)], seg=8)
    if jewel:
        for y in (-1, 1):
            t.lathe([(r * .5, 0), (r * .36, r * .3), (0, r * .42)], jewel, (0, y * r * .82, z - r * .08), 6, (-90 * y, 0, 0))


def sword(p, s):
    """long, broad, curved, katana, dagger. The whole length is the height."""
    h, kind = s.h, s.kind
    if kind in ('twin', 'rapier'):
        return dict(twin=twin, rapier=rapier)[kind](p, s)
    small = kind == 'dagger'
    grip = {'long': .215, 'broad': .2, 'curved': .17, 'katana': .27, 'dagger': .5}[kind] * h
    if s.blade:                               # he gave the length of the blade alone
        h = s.blade * h / (h - grip)
        p.edge = grip = h - s.blade
    half = s.w / 2 * {'long': .35, 'broad': .5, 'curved': .38, 'katana': .5, 'dagger': .68}[kind]
    t = p.piece('Sword' if not small else 'Dagger', (0, 0, grip * .5))
    r = grip * (.09 if not small else .095)
    metal, code, leather = s.colors['guard'], s.colors['blade'], s.colors['grip']
    thick = max(half * .42, h * .012)
    pommel(t, r * 1.9, r * 1.8, s.colors['pommel'], s.colors['gem'] if s.jewel else None)
    wrapped(t, r, r * 3, grip - r * .8, leather, 6 if small else 8)
    long_blade(t, grip - r, h, half, thick, code, *{'long': (0,), 'broad': (0,), 'curved': (.3, .34, True), 'katana': (.09, 0, True, False),
                                                'dagger': (.42, .1, True) if s.hooked else (0, 0, False, True, .3)}[kind])
    w = s.w / 2
    if kind == 'katana':
        t.lathe([(w * .78, 0), (w, thick * .3), (w, thick * .7), (w * .78, thick)], [dim(metal, .1), metal, lit(metal, .3)], (0, 0, grip - r * .9), 10)
        return
    tall = h * (.034 if not small else .04)
    if kind == 'curved':                      # one arm down over the hand, one up
        arms = [[(0, 0, grip), (w * .55, 0, grip - tall * .1), (w * .95, 0, grip + tall * .8), (w * 1.02, 0, grip + tall * 1.7)],
                [(0, 0, grip), (-w * .55, 0, grip), (-w * .9, 0, grip - tall * 1.1), (-w * .82, 0, grip - tall * 2.3)]]
    else:
        lift = {'long': .5, 'broad': -.7, 'dagger': .35}[kind] * tall
        arms = [[(0, 0, grip), (x * w * .5, 0, grip + lift * .2), (x * w * .88, 0, grip + lift), (x * w, 0, grip + lift * 1.6)] for x in (1, -1)]
    for arm in arms:
        t.tube(arm, [tall * .52, tall * .44, tall * .4, tall * .34], [metal, lit(metal, .16), metal], 6, 1.2)
        t.blob((tall * 1.3, tall * 1.3, tall * 1.3), arm[-1], lit(metal, .2), 1, 0, 0)
    t.plate([(-half * 1.25, -tall * .9), (half * 1.25, -tall * .9), (half * 1.5, tall * .1), (half * .7, tall * 1.1), (0, tall * 1.9), (-half * .7, tall * 1.1), (-half * 1.5, tall * .1)],
            thick * 2.2, (0, 0, grip), metal, edge=lit(metal, .35))
    if s.runes and kind in ('long', 'broad', 'dagger'):
        n, room = 3 if small else 5, (h - grip) * (.5 if small else .6)
        for k in range(n):
            signs(t, 0, grip + tall * 2.4 + room * k / n, room / n * .66, half * .5, thick * 1.12, half * .17, s.colors['runes'], k)
    if s.jewel:
        for y in (-1, 1):
            t.lathe([(tall * .5, 0), (tall * .36, tall * .22), (0, tall * .3)], s.colors['gem'], (0, y * thick * 1.08, grip + tall * .1), 6, (-90 * y, 0, 0))


def rapier(p, s):
    """A needle of a blade, a cup and swept rings around the hand."""
    h, w, metal = s.h, s.w / 2, s.colors['guard']
    grip = .19 * h
    if s.blade:
        h, grip = s.blade * 1.235, s.blade * .235
        p.edge = grip
    t = p.piece('Rapier', (0, 0, grip * .5))
    r = .0125 * h
    pommel(t, r * 1.7, r * 1.6, s.colors['pommel'], s.colors['gem'] if s.jewel else None)
    wrapped(t, r, r * 2.6, grip, s.colors['grip'], 9)
    long_blade(t, grip, h, .016 * h, .011 * h, s.colors['blade'])
    t.lathe([(r * .8, grip - .005 * h), (w * .5, grip + .004 * h), (w * .62, grip + .028 * h), (w * .56, grip + .03 * h), (w * .4, grip + .014 * h), (r * .8, grip + .008 * h)], [metal, lit(metal, .15), lit(metal, .35), dim(metal, .15), dim(metal, .1)], seg=12)
    for x in (-1, 1):
        t.tube([(0, 0, grip), (x * w * .6, 0, grip - .004 * h), (x * w, 0, grip + (.012 if x > 0 else -.012) * h)], [.007 * h, .006 * h, .0045 * h], metal, 6)
        t.blob((.017 * h,) * 3, (x * w, 0, grip + (.013 if x > 0 else -.013) * h), lit(metal, .25), 1, 0, 0)
    t.tube([(w * .52, 0, grip + .012 * h), (w * .74, 0, grip * .62), (w * .55, 0, grip * .25), (r * 1.2, 0, r * 1.8)], .0045 * h, lit(metal, .1), 6)
    t.tube([(-w * .4, 0, grip + .012 * h), (-w * .5, 0, grip * .8), (-w * .2, 0, grip * .66), (0, 0, grip * .7)], .004 * h, metal, 6)


def twin(p, s):
    """A grip in the middle and a blade at each end."""
    h, w = s.h, s.w / 2
    if s.blade:
        h = s.blade / .4
        p.edge = .6 * h
    t, half, r, mid = p.piece('Sword', (0, 0, h / 2)), w * .42, .012 * h, h / 2
    long_blade(t, .1 * h, .5 * h, half, half * .42, s.colors['blade'])
    for v in t.bm.verts:                      # the lower one is the upper one turned over
        v.co = Vector((-v.co.x, v.co.y, .5 * h - v.co.z))
    long_blade(t, .6 * h, h, half, half * .42, s.colors['blade'])
    wrapped(t, r, .4 * h, .6 * h, s.colors['grip'], 9)
    metal = s.colors['guard']
    for y in (-1, 1):
        z = mid + y * .1 * h
        for x in (-1, 1):
            t.tube([(0, 0, z), (x * w * .5, 0, z + y * .004 * h), (x * w * .9, 0, z + y * .02 * h)], [.012 * h, .01 * h, .007 * h], [metal, lit(metal, .2)], 6)
            t.blob((.026 * h,) * 3, (x * w * .92, 0, z + y * .021 * h), lit(metal, .2), 1, 0, 0)
        t.plate([(-half * 1.4, z - .014 * h), (half * 1.4, z - .014 * h), (half * 1.4, z + .014 * h), (-half * 1.4, z + .014 * h)], half * 1.1, (0, 0, 0), metal, edge=lit(metal, .3))
        if s.jewel:
            for q in (-1, 1):
                t.lathe([(.01 * h, 0), (.007 * h, .005 * h), (0, .007 * h)], s.colors['gem'], (0, q * half * .54, z), 6, (-90 * q, 0, 0))


def shaft(p, t, r, low, high, code, metal):
    t.tube([(0, 0, low + (high - low) * f) for f in (0, .12, .45, .8, 1)], [r * 1.12, r, r * .92, r, r * .96], [dim(code, .16), code, lit(code, .08), code], 8)
    t.lathe([(r * 1.1, low - r * .5), (r * 1.45, low), (r * 1.4, low + r * 1.6), (r * 1.1, low + r * 1.9)], [dim(metal, .15), metal, lit(metal, .2)], seg=8)


def axe(p, s):
    h, w = s.h, s.w
    t = p.piece('Axe', (0, 0, .28 * h))
    metal, wood, trim = s.colors['blade'], s.colors['handle'], s.colors['trim']
    r = .023 * h
    shaft(p, t, r, r * .5, h * .97, wood, trim)
    wrapped(t, r * 1.18, .2 * h, .38 * h, s.colors['grip'], 6)
    z, tall = .8 * h, .34 * h
    sides = (1, -1) if s.kind == 'double' else (1,)
    reach = w / 2 - r if s.kind == 'double' else w * .72
    thick = r * 2.1
    for x in sides:
        n = 7
        out, inner = [], []
        for i in range(n):                    # the edge, an arc
            f = i / (n - 1) * 2 - 1
            out.append((x * (r + reach * (1 - .3 * f * f)), z + f * tall * .5 - (.04 * tall if s.kind != 'double' else 0)))
            inner.append((x * (r + reach * (.74 - .3 * f * f)), z + f * tall * .4 - (.04 * tall if s.kind != 'double' else 0)))
        neck = [(x * (r + reach * .34), z + .16 * tall), (x * r * .2, z + .17 * tall), (x * r * .2, z - .17 * tall), (x * (r + reach * .34), z - .16 * tall)]
        close = [(x * (r + reach * .34), z + .12 * tall), (x * r * .5, z + .13 * tall), (x * r * .5, z - .13 * tall), (x * (r + reach * .34), z - .12 * tall)]
        t.wedge(out + neck, inner + close, thick, metal, lit(metal, .45))
        t.wedge([(x * (r + reach * a), z + b * tall) for a, b in ((.36, 0), (.5, .09), (.62, 0), (.5, -.09))],
                [(x * (r + reach * a), z + b * tall) for a, b in ((.44, 0), (.5, .035), (.56, 0), (.5, -.035))], thick * 1.35, s.colors['gem'] if s.jewel else trim, lit(trim, .2))
    t.box(r * 3.1, r * 3.3, tall * .42, (0, 0, z - tall * .21), trim, edge=lit(trim, .3))
    if s.kind != 'double':                    # a hammer or a spike behind
        t.loft([[(-r * 1.2, y * r, z + v * r * 1.7) for y, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                [(-r * 3.4, y * r * .7, z + v * r) for y, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(-w * .32, 0, z - r * .6)]], [metal, lit(metal, .3)])
    t.lathe([(r * 1.35, h * .955), (r * 1.3, h * .975), (0, h)], [trim, lit(trim, .3)], seg=8)


def spear(p, s):
    h, w = s.h, s.w
    t = p.piece('Spear', (0, 0, .45 * h))
    metal, wood, trim = s.colors['blade'], s.colors['handle'], s.colors['trim']
    r = w * .13
    head = .2 * h
    shaft(p, t, r, r * .5, h - head * .9, wood, trim)
    wrapped(t, r * 1.2, .38 * h, .53 * h, s.colors['grip'], 8)
    t.lathe([(r * 1.1, h - head * 1.2), (r * 1.7, h - head * 1.12), (r * 1.6, h - head * .95), (r * .9, h - head * .82)], [trim, lit(trim, .2), trim], seg=8)
    if s.kind == 'halberd':                   # an axe blade on one side, a hook on the other
        z = h - head * 1.02
        out = [(.62, .3), (.86, .16), (.95, 0), (.86, -.16), (.62, -.3)]
        t.wedge([(a * w, z + b * head * 1.5) for a, b in out + [(.3, -.12), (.02, -.14), (.02, .14), (.3, .12)]],
                [(a * w, z + b * head * 1.5) for a, b in [(.52, .22), (.68, .12), (.74, 0), (.68, -.12), (.52, -.22), (.3, -.09), (.05, -.1), (.05, .1), (.3, .09)]], r * 1.4, metal, lit(metal, .45))
        t.wedge([(a * w, z + b * head) for a, b in ((-.02, .16), (-.3, .12), (-.56, -.12), (-.3, -.04), (-.02, -.14))], [(a * w, z + b * head) for a, b in ((-.05, .1), (-.28, .08), (-.42, -.03), (-.28, 0), (-.05, -.08))], r * 1.4, metal, lit(metal, .4))
        w *= .45
    line = [(.0, 1), (.2, .8), (.4, .56), (.5, .36), (.42, .2), (.2, .07)]
    thin = [(.0, .82), (.08, .7), (.17, .52), (.22, .36), (.18, .23), (.1, .13)]
    if s.kind == 'trident':
        t.tube([(-w * .5, 0, h - head * .55), (0, 0, h - head * .72), (w * .5, 0, h - head * .55)], r * .9, trim, 6)
        for x, top in ((-.5, .9), (0, 1), (.5, .9)):
            t.wedge([(x * w + a * w * .42, h - head * .8 + b * head * .8 * top) for a, b in line + [(-a, b) for a, b in line[:0:-1]]],
                    [(x * w + a * w * .42, h - head * .8 + b * head * .8 * top) for a, b in thin + [(-a, b) for a, b in thin[:0:-1]]], r * 1.2, metal, lit(metal, .45))
        return
    t.wedge([(a * w, h - head + b * head) for a, b in line + [(-a, b) for a, b in line[:0:-1]]],
            [(a * w, h - head + b * head) for a, b in thin + [(-a, b) for a, b in thin[:0:-1]]], r * 1.5, metal, lit(metal, .45))
    if s.tassel:
        for i in range(8):
            a = TAU * i / 8
            t.tube([(math.cos(a) * r * 1.2, math.sin(a) * r * 1.2, h - head * 1.15), (math.cos(a) * r * 2.4, math.sin(a) * r * 2.4, h - head * 1.42),
                    (math.cos(a) * r * 1.9, math.sin(a) * r * 1.9, h - head * p.rng.uniform(1.8, 2))], [r * .5, r * .55, 0], p.tone(s.colors['cloth']), 5)


def hammer(p, s):
    h, w = s.h, s.w
    t = p.piece('Hammer', (0, 0, .26 * h))
    metal, wood, trim = s.colors['blade'], s.colors['handle'], s.colors['trim']
    r = .027 * h
    shaft(p, t, r, r * .5, h * .9, wood, trim)
    wrapped(t, r * 1.18, .16 * h, .36 * h, s.colors['grip'], 7)
    tall, deep, z = .27 * h, min(s.d, .3 * h), .82 * h
    if s.kind == 'mace':                      # a ball with flanges
        r2 = w / 2
        t.blob((r2 * 1.35,) * 3, (0, 0, z), dim(metal, .12), 2, 0, 0)
        for i in range(8):
            t.plate([(r * .5, z - r2 * .8), (r2 * .8, z - r2 * .5), (r2, z), (r2 * .8, z + r2 * .5), (r * .5, z + r2 * .8)], .16 * r2, (0, 0, 0), metal, (0, 0, 45 * i), edge=lit(metal, .4))
        t.lathe([(r * 1.7, z - r2 * .95), (r * 2, z - r2 * .8), (r * 1.3, z - r2 * .6)], [trim, lit(trim, .3)], seg=8)
        t.lathe([(r * 1.6, z + r2 * .6), (r * 1.2, z + r2 * .85), (0, h)], [trim, lit(trim, .3)], seg=8)
        return
    if s.kind == 'mallet':
        t.lathe([(tall * .44, -w * .5), (tall * .54, -w * .3), (tall * .54, w * .3), (tall * .44, w * .5)], [wood, lit(wood, .1), wood], (0, 0, z), 10, (0, 90, 0), .02 * h, lit(wood, .25))
        for x in (-1, 1):
            t.lathe([(tall * .57, -w * .045), (tall * .57, w * .045)], trim, (x * w * .3, 0, z), 10, (0, 90, 0), .006 * h, lit(trim, .3))
        return
    t.box(w * .56, deep * .78, tall * .72, (0, 0, z - tall * .36), dim(metal, .16), bevel=.02 * h, edge=metal)
    for x in (-1, 1):
        t.loft([[(x * w * f, y * deep * k / 2, z + v * tall * k / 2) for y, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                for f, k in ((.2, .74), (.27, 1), (.45, 1), (.5, .86))], [metal, metal, lit(metal, .12)], bevel=.01 * h, edge=lit(metal, .4))
        t.box(w * .05, deep * 1.05, tall * 1.05, (x * w * .31, 0, z - tall * .525), trim, bevel=.006 * h, edge=lit(trim, .35))
    t.box(r * 3.6, deep * .92, tall * .86, (0, 0, z - tall * .43), trim, edge=lit(trim, .35))
    if s.runes:
        for i, x in enumerate((-.385, .385)):
            signs(t, x * w, z - tall * .28, tall * .56, w * .05, deep * 1.015, w * .02, s.colors['runes'], i)
    if s.jewel:
        for y in (-1, 1):
            t.lathe([(tall * .2, 0), (tall * .15, tall * .07), (0, tall * .1)], s.colors['gem'], (0, y * deep * .46, z), 6, (-90 * y, 0, 0))
    t.lathe([(r * 1.5, z + tall * .42), (r * 1.1, z + tall * .56), (0, h)], [trim, lit(trim, .3)], seg=8)


def shield(p, s):
    w, h, d = s.w, s.h, s.d
    face, second, rim, boss = s.colors['face'], s.colors['pattern'], s.colors['rim'], s.colors['boss']
    t = p.piece('Shield', (0, 0, h / 2))
    if s.kind == 'round':
        boards, thick, r = 7, .22 * d, w / 2 * .95
        for i in range(boards):
            a, b = r * (2 * i / boards - 1), r * (2 * (i + .965) / boards - 1)
            n = 4
            top = [(a + (b - a) * k / n, math.sqrt(max(0, r * r - (a + (b - a) * k / n) ** 2))) for k in range(n + 1)]
            top = [(x, max(z, .06 * r)) for x, z in top]
            for part in range(2):             # two colors, quarter by quarter
                sign = 1 if part else -1
                c = face if (i < boards // 2) == bool(part) else second
                if i == boards // 2:
                    c = face if part else second
                if not s.design:
                    c = face
                t.plate([(x, h / 2 + sign * .003 * w) for x in (a, b)] + [(x, h / 2 + sign * z) for x, z in reversed(top)], thick, (0, 0, 0), p.tone(c, .08), bevel=.05 * thick)
        t.ring(w / 2 * .96, .032 * w, (0, 0, h / 2), rim, (90, 0, 0), 24, 6, .32 * d)
        for i in range(12):
            a = TAU * (i + .5) / 12
            studs(t, [(math.cos(a) * w * .478, -.3 * d, h / 2 + math.sin(a) * w * .478)], .014 * w, lit(rim, .3), (90, 0, 0))
        t.lathe([(.17 * w, 0), (.17 * w, .1 * d), (.125 * w, .14 * d), (.11 * w, .42 * d), (.06 * w, .62 * d), (0, .68 * d)],
                [boss, lit(boss, .2), boss, lit(boss, .12), lit(boss, .35)], (0, -.1 * d, h / 2), 12, (90, 0, 0))
        studs(t, [(math.cos(a) * .147 * w, -.2 * d, h / 2 + math.sin(a) * .147 * w) for a in (TAU * i / 6 for i in range(6))], .012 * w, lit(boss, .3), (90, 0, 0))
    else:
        rows, cols = 9, 8
        tower = s.kind == 'tower'

        def half(f):
            """Half the width at height f."""
            if tower:
                return w / 2 * (.94 + .06 * math.sin(f * math.pi))
            return w / 2 * (1 if f > .52 else math.sin(max(f, 0) / .52 * math.pi / 2) ** .8)

        def at(u, f, lift=0):
            x = u * half(f)
            crown = .035 * h * (1 - abs(u)) * max(0, (f - .8) / .2) if not tower else .05 * h * (1 - u * u) * max(0, (f - .8) / .2)
            return x, -.62 * d * (1 - (2 * x / w) ** 2) + .1 * d - lift, f * h * .965 + crown
        thick = .2 * d
        # a grid, front and back, closed around the edge
        def level(r):
            return .015 + .985 * (r - 1) / (rows - 1) if tower and r else r / rows
        front = [[at(2 * c / cols - 1, level(r)) for c in range(cols + 1)] for r in range(1, rows + 1)]
        foot = at(0, 0)
        points, faces, codes = [], [], []
        for shift in (0, thick):
            for line in front:
                points += [(x, y + shift, z) for x, y, z in line]
            points.append((foot[0], foot[1] + shift, foot[2]))
        n = cols + 1
        size = rows * n + 1

        def paint(r, c):
            u, f = (c + .5) / cols * 2 - 1, (r + .5) / rows
            if s.design == 'cross':
                return second if abs(u) < .25 or 5 <= r <= 6 else face
            if s.design == 'stripe':
                return second if abs(u) < .25 else face
            if s.design == 'quarters':
                return second if (u < 0) == (f > .52) else face
            return face
        for side in (0, 1):
            for r in range(rows - 1):
                for c in range(cols):
                    a = side * size + r * n + c
                    faces.append((a, a + 1, a + n + 1, a + n))
                    codes.append(dim(rim, .5) if side else paint(r + 1, c))
            for c in range(cols):
                faces.append((side * size + size - 1, side * size + c, side * size + c + 1))
                codes.append(dim(rim, .5) if side else paint(0, c))
        around = [size - 1] + [r * n + cols for r in range(rows)] + [(rows - 1) * n + c for c in range(cols - 1, -1, -1)] + [r * n for r in range(rows - 2, -1, -1)]
        for i, a in enumerate(around):
            b = around[(i + 1) % len(around)]
            faces.append((a, b, b + size, a + size))
            codes.append(rim)
        t.shell(points, faces, codes)
        line = [at(0, 0)] + [at(1, level(r)) for r in range(1, rows + 1)] + [at(2 * c / cols - 1, 1) for c in range(cols - 1, -1, -1)] + [at(-1, level(r)) for r in range(rows - 1, 0, -1)]
        thin = .024 * w
        for i, a in enumerate(line):          # the rim, one bar after the other with a knob on each corner
            b = line[(i + 1) % len(line)]
            a, b = Vector(a) + Vector((0, thick / 2, 0)), Vector(b) + Vector((0, thick / 2, 0))
            along = (b - a).normalized() * thin * .35
            t.tube([a - along, b + along], [thin, thin], lit(rim, .12) if i % 2 else rim, 6, 1.5)
        middle = at(0, .6)
        t.lathe([(.12 * w, 0), (.115 * w, .12 * d), (.07 * w, .3 * d), (0, .36 * d)], [boss, lit(boss, .2), lit(boss, .35)], (0, middle[1] + .02 * d, middle[2]), 8, (90, 0, 0))
        for u, f in ((-.78, .92), (.78, .92), (-.8, .56), (.8, .56), (0, .16)):
            x, y, z = at(u, f)
            studs(t, [(x, y + .01 * d, z)], .02 * w, boss, (90, 0, 0))
    near = 0 if s.kind == 'round' else -.32 * d
    for x in (-1, 1):                         # the handle and what holds it
        t.box(.05 * w, .4 * d - near, .06 * h, (x * .17 * w, (.4 * d + near) / 2, h * .475), dim(rim, .2))
    t.box(.4 * w, .1 * d, .07 * h, (0, .36 * d, h * .47), '5a3b28')


# Small things to pick up

def potion(p, s):
    t, liquid, glass = p.piece('Potion'), s.colors['liquid'], s.colors['glass']
    r, h = s.w / 2, s.h
    shapes = dict(round=[(.0, .0), (.55, .0), (.82, .1), (1, .27), (1, .4), (.8, .55), (.42, .66), (.3, .7), (.3, .83)],
                  tall=[(0, 0), (.86, 0), (1, .05), (1, .55), (.86, .63), (.45, .7), (.36, .74), (.36, .85)],
                  cone=[(0, 0), (.92, 0), (1, .05), (.97, .12), (.4, .6), (.3, .66), (.3, .83)])[s.kind]
    seg = 10
    fill = {'round': .47, 'tall': .5, 'cone': .42}[s.kind]
    line = []
    for (a, za), (b, zb) in zip(shapes, shapes[1:]):    # one more ring where the liquid ends
        line.append((a, za))
        if za < fill < zb:
            line.append((a + (b - a) * (fill - za) / (zb - za), fill))
    line.append(shapes[-1])
    levels = [z for _, z in line]

    def tint(k, i):
        z = levels[max(k, 0)]
        shine = i == 6
        if z >= fill:
            return 'ffffffg' if shine and z < .6 else lit(glass, .1) if i % 3 else glass
        deep = mix(dim(liquid, .3), lit(liquid, .16), min(1, z / fill))
        return mix(liquid, 'ffffff', .4) if shine and .08 < z else deep
    t.lathe([(a * r, z * h) for a, z in line], tint, seg=seg)
    top = shapes[-1]
    neck = top[0] * r
    t.lathe([(neck * 1.05, 0), (neck * 1.42, .012 * h), (neck * 1.42, .035 * h), (neck * 1.05, .047 * h)], lit(glass, .3), (0, 0, (top[1] - .03) * h), seg)
    cork = s.colors['cork']
    t.lathe([(neck * .82, 0), (neck * 1.02, .1 * h), (neck * .98, .16 * h - .0), (neck * .8, .17 * h)], [dim(cork, .1), cork, lit(cork, .2)], (0, 0, (top[1]) * h), 8)
    ring = s.colors['band']
    t.ring(neck * 1.06, .016 * h, (0, 0, (top[1] - .075) * h), ring, seg=10, sides=5)
    if s.label:
        z = {'round': .335, 'tall': .3, 'cone': .22}[s.kind] * h
        far = {'round': 1, 'tall': 1, 'cone': .9}[s.kind] * r * .985
        t.box(.62 * r, .1 * r, .17 * h, (0, -far, z - .085 * h), 'f0e2bf', edge='fff6dd', turn=(0, 0, 0) if s.kind != 'cone' else (-17, 0, 0))
        t.lathe([(.14 * r, 0), (.14 * r, .03 * r)], dim(liquid, .2), (0, -far - .035 * r + (.06 * r if s.kind == 'cone' else 0), z), 6, (90 - 17 * (s.kind == 'cone'), 0, 0))
    else:                                     # a tag on the cord
        t.box(.34 * r, .05 * r, .14 * h, (neck * .9, -neck * 1.25, (top[1] - .22) * h), 'f0e2bf', (0, 14, 24), edge='fff6dd')


def coin(p, s):
    r, thick, code = s.h / 2, s.d, s.colors['metal']
    t = p.piece('Coin', (0, 0, r))
    seg = 20
    t.lathe([(r * .8, -thick * .3), (r * .84, -thick * .5), (r * .95, -thick * .5), (r, -thick * .3), (r, thick * .3), (r * .95, thick * .5), (r * .84, thick * .5), (r * .8, thick * .3)],
            lambda k, i: dim(code, .06) if i < 0 else (lit(code, .35), lit(code, .3), lit(code, .2), dim(code, .14), lit(code, .2), lit(code, .3), lit(code, .35))[k], (0, 0, r), seg, (90, 0, 0))
    sign = lit(code, .32)
    for y in (-1, 1):
        spot = (0, y * thick * .36, r)
        if s.kind == 'star':
            points = [(math.sin(TAU * i / 10) * r * (.56 if i % 2 == 0 else .25), math.cos(TAU * i / 10) * r * (.56 if i % 2 == 0 else .25)) for i in range(10)]
            t.plate(points, thick * .34, spot, sign, bevel=0)
        elif s.kind == 'crown':
            t.plate([(x * r, z * r) for x, z in ((-.46, -.32), (.46, -.32), (.5, .34), (.24, .02), (0, .46), (-.24, .02), (-.5, .34))], thick * .34, spot, sign, bevel=0)
        else:
            t.plate([(x * r, z * r) for x, z in ((0, .54), (.36, 0), (0, -.54), (-.36, 0))], thick * .34, spot, sign, bevel=0)


def jewel(p, s):
    code, h = s.colors['stone'], s.h
    t = p.piece('Gem', (0, 0, h / 2))
    r = s.w / 2
    shades = [code, lit(code, .3), dim(code, .16), lit(code, .14), dim(code, .06), lit(code, .42)]
    if s.kind == 'shard':
        rings = [[(0, 0, 0)]]
        for w, z in ((.62, .24), (1, .62)):
            rings.append([(w * r * math.cos(TAU * i / 6), w * r * .86 * math.sin(TAU * i / 6), z * h) for i in range(6)])
        rings.append([(.05 * r, 0, h)])
        t.loft(rings, lambda k, i: shades[(i * 2 + k) % 6])
        for x, y, size, lean in ((.95, -.2, .5, 16), (-.8, .35, .42, -18)):
            t.loft([[(0, 0, 0)], *[[(w * r * size * math.cos(TAU * i / 5), w * r * size * math.sin(TAU * i / 5), z * h * size) for i in range(5)] for w, z in ((.62, .24), (1, .62))], [(0, 0, h * size)]],
                   lambda k, i: shades[(i * 2 + k + 1) % 6], (x * r * .55, y * r * .6, .2 * h), (0, lean, 0))
    elif s.kind == 'emerald':                 # a long cut with stepped corners
        def octagon(k, y):
            a, b, c = r * k, h / 2 * k, .3 * r
            return [(x, y, h / 2 + z) for x, z in ((a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c))]
        d = s.d / 2
        t.loft([octagon(k, y * d) for k, y in ((.5, -1), (.78, -.72), (1, -.12), (1, .12), (.78, .72), (.5, 1))],
               lambda k, i: lit(code, .55) if i < 0 else shades[(i + k * 2) % 6])
    else:
        n = 8
        rings = [[(0, 0, 0)]]
        for w, z, shift in ((.56, .32, .5), (1, .62, 0), (1, .67, 0), (.82, .85, .5), (.52, 1, 0)):
            rings.append([(w * r * math.cos(TAU * (i + shift) / n), w * r * math.sin(TAU * (i + shift) / n), z * h) for i in range(n)])
        t.loft(rings, lambda k, i: lit(code, .55) if i < 0 else shades[(i + 2 * k) % 6])


def key(p, s):
    code, h, thick = s.colors['metal'], s.h, s.d
    t = p.piece('Key', (0, 0, h / 2))
    r = s.w * .2
    z = h - s.w * .46
    if s.kind == 'round':
        t.ring(s.w * .36, .1 * s.w, (0, 0, h - s.w * .46), code, (90, 0, 0), 14, 6, thick * .55)
        t.box(.1 * s.w, thick * .5, .64 * s.w, (0, 0, z - .32 * s.w), code)
    else:                                     # three loops like a clover
        for x, y in ((0, .22), (-.3, -.1), (.3, -.1)):
            t.ring(r * .92, .085 * s.w, (x * s.w, 0, z + y * s.w), lit(code, .1), (90, 0, 0), 12, 6, thick * .55)
    t.lathe([(thick * .55, z - .5 * s.w), (thick * .95, z - .47 * s.w), (thick * .95, z - .38 * s.w), (thick * .55, z - .32 * s.w)], [code, lit(code, .3), code], seg=8)
    if s.jewel:
        for y in (-1, 1):
            t.lathe([(.1 * s.w, 0), (.07 * s.w, .05 * s.w), (0, .07 * s.w)], s.colors['gem'], (0, y * thick * .32, z), 6, (-90 * y, 0, 0))
        t.lathe([(.2 * s.w, -thick * .36), (.2 * s.w, thick * .36)], code, (0, 0, z), 8, (90, 0, 0))
    t.tube([(0, 0, .02 * h), (0, 0, .3 * h), (0, 0, z - .1 * s.w)], [thick * .52, thick * .48, thick * .52], [code, lit(code, .1)], 8)
    t.lathe([(thick * .4, 0), (thick * .72, .015 * h), (thick * .72, .04 * h), (thick * .4, .055 * h)], [code, lit(code, .3), code], seg=8)
    for low, long, tall in ((.07, .5, .055), (.16, .36, .05)) if s.kind != 'round' else ((.06, .42, .05), (.13, .52, .045), (.2, .34, .045)):
        t.box(long * s.w, thick * .62, tall * h, (long * s.w / 2, 0, low * h), code, edge=lit(code, .35))
    t.box(.12 * s.w, thick * .6, .1 * h, (.4 * s.w, 0, .07 * h), code, edge=lit(code, .35))


# Light

def flame(t, base, w, h, colors, seed):
    """Tongues of fire, one in the other, glowing."""
    outer, middle, core = colors
    for code, k, y in ((outer, 1, 0), (middle, .7, -.16), (core, .42, -.27)):
        n = 7
        rings = [[(0, y * w, 0)]]
        for r, z, dx in ((.36, .1, 0), (.5, .28, .03), (.42, .5, .09), (.24, .74, .02)):
            rings.append([(w * k * (r * math.cos(TAU * (i + z * 2) / n) + dx) + 0, w * (y + k * r * math.sin(TAU * (i + z * 2) / n)), h * k * z) for i in range(n)])
        rings.append([(w * k * -.07, y * w, h * k)])
        t.loft(rings, lambda b, i, c=code: c if (b + i) % 2 else mix(c, 'ffffff', .12), base)
    for x, y, z, k in ((.4, .1, .3, .3), (-.36, .05, .42, .26)):
        t.loft([[(0, 0, 0)], [(w * k * .4 * math.cos(TAU * i / 5), w * k * .4 * math.sin(TAU * i / 5), h * k * .35) for i in range(5)], [(x * w * .2, 0, h * k)]],
               middle, Vector(base) + Vector((x * w, y * w, z * h * .6)))


def torch(p, s):
    h, w = s.h, s.w
    t = p.piece('Torch', (0, 0, .25 * h))
    wood, iron = s.colors['wood'], s.colors['metal']
    r = .036 * h
    top = .66 * h
    fire = (s.colors['flame'], mix(s.colors['flame'], 'ffd23ee', .6)[:6] + 'e', mix(s.colors['flame'], 'fff3b0e', .85)[:6] + 'e')
    t.tube([(0, 0, 0), (0, 0, .05 * h), (0, 0, .4 * h), (0, 0, top)], [r * .8, r, r * 1.1, r * 1.35], [dim(wood, .2), wood, lit(wood, .08)], 8)
    wrapped(t, r * 1.18, .16 * h, .36 * h, s.colors['grip'], 6)
    t.lathe([(r * 1.3, top - .14 * h), (r * 1.7, top - .13 * h), (w * .36, top - .02 * h), (w * .36, top + .02 * h), (w * .28, top + .02 * h), (w * .24, top - .03 * h)],
            [dim(iron, .15), iron, lit(iron, .25), lit(iron, .2), '3a2620'], seg=8)
    for i in range(4):
        a = TAU * (i + .5) / 4
        c, q = math.cos(a), math.sin(a)
        t.tube([(c * w * .34, q * w * .34, top - .02 * h), (c * w * .48, q * w * .48, top + .05 * h), (c * w * .43, q * w * .43, top + .12 * h), (c * w * .5, q * w * .5, top + .16 * h)],
               [.016 * h, .016 * h, .014 * h, 0], iron, 5)
    t.lathe([(w * .3, 0), (w * .27, .03 * h), (0, .045 * h)], 'c8431fe', (0, 0, top - .005 * h), 8)
    flame(p.piece('Flame', (0, 0, top)), (0, 0, top + .01 * h), w * .78, .34 * h, fire, 0)
    if s.kind == 'wall':
        t.box(.2 * w * 2, .05 * w, .26 * h, (0, .75 * w, .3 * h), iron, edge=lit(iron, .3))
        for z in (.34, .5):
            t.tube([(0, .75 * w, z * h), (0, .4 * w, z * h - .015 * h), (0, 0, z * h)], .016 * h, iron, 6)
            t.ring(r * 1.45, .012 * h, (0, 0, z * h), iron, seg=10, sides=5)


def lamp(t, x, w, h, iron, light, sides=6, base=0, roof=None):
    """The glass, the bars and the roof of a lantern standing at base."""
    roof = roof or iron
    r = w / 2
    at = (0, 0, base) if not x else (*x, base)

    def lay(profile, color, seg=sides, phase=.5):
        t.lathe([(a * r, z * h) for a, z in profile], color, at, seg, phase=phase)
    lay([(.72, 0), (.98, .02), (.98, .07), (.8, .1)], [dim(iron, .15), iron, lit(iron, .25)])
    lay([(.7, .09), (.76, .3), (.72, .58)], lambda k, i: lit(light, .25) if k == 1 or i < 0 else light)
    lay([(.8, .57), (1, .6), (1, .635), (.46, .79), (.3, .8)], [dim(iron, .2), lit(roof, .25), roof, lit(roof, .2)])
    lay([(.3, .79), (.34, .83), (.2, .88), (.1, .89)], [roof, lit(roof, .2), roof])
    for i in range(sides):
        a = TAU * (i + .5) / sides
        t.tube([Vector(at) + Vector((math.cos(a) * r * k, math.sin(a) * r * k, z * h)) for k, z in ((.82, .08), (.86, .3), (.84, .59))], [.055 * r, .055 * r, .055 * r], iron, 5)


def lantern(p, s):
    iron, light = s.colors['metal'], s.colors['light']
    h, w = s.h, s.w
    if s.kind == 'post':
        t = p.piece('Lamp post')
        t.lathe([(w * .5, 0), (w * .5, .03 * h), (w * .36, .05 * h), (w * .34, .1 * h), (w * .2, .13 * h)], [iron, lit(iron, .25), iron, dim(iron, .1)], seg=8)
        r = .028 * w + .012 * h
        t.tube([(0, 0, .1 * h), (0, 0, .4 * h), (0, 0, .76 * h)], [r * 1.25, r, r * .9], [iron, lit(iron, .06)], 8)
        for z in (.17, .44, .73):
            t.lathe([(r * 1.1, (z - .012) * h), (r * 1.75, z * h), (r * 1.1, (z + .012) * h)], [iron, lit(iron, .25)], seg=8)
        lamp(t, None, w * .82, .27 * h, iron, light, base=.755 * h)
        return
    if s.kind == 'paper':                     # a ribbed ball of paper with a wooden cap and a tassel
        t, r, top, low = p.piece('Paper lantern', (0, 0, h)), w / 2, .9 * h, .28 * h
        n = 8
        rings = []
        for i in range(n + 1):
            a = math.pi * (.1 + .8 * i / n)
            z = low + (top - low) * (1 - math.cos(math.pi * i / n)) / 2
            rings.append((r * math.sin(a) ** .8 * (1 if i % 2 else .93), z))
        t.lathe(rings, lambda k, i: lit(light, .22) if 2 <= k <= 5 else light, seg=12)
        for z, up in ((low, -1), (top, 1)):
            t.lathe([(r * .36, z - .035 * h), (r * .42, z - .02 * h), (r * .42, z + .02 * h), (r * .36, z + .035 * h)], [s.colors['roof'], lit(s.colors['roof'], .2)], seg=12)
        t.tube([(0, 0, top), (0, 0, h)], .012 * h, iron, 5)
        t.tube([(0, 0, low), (0, 0, low - .1 * h)], .012 * h, iron, 5)
        t.lathe([(.05 * r, 0), (.13 * r, .02 * h), (.17 * r, .15 * h), (.07 * r, .19 * h)], dim(light[:6], .1), (0, 0, 0), 8)
        return
    if s.kind == 'hanging':
        t = p.piece('Lantern', (0, 0, h))
    else:
        t = p.piece('Lantern')
    tall = h * .8
    lamp(t, None, w, tall, iron, light, base=0, roof=s.colors['roof'])
    for x in (-1, 1):
        t.lathe([(.05 * w, -.03 * w), (.05 * w, .03 * w)], iron, (x * w * .47, 0, tall * .62), 6, (0, 90, 0))
    curve = [(math.cos(a) * w * .47, 0, tall * .62 + math.sin(a) * (h - tall * .62 - .035 * w)) for a in (math.pi * i / 10 for i in range(11))]
    t.tube(curve, .028 * w, iron, 6)
    t.tube([curve[4], (0, 0, curve[5][2]), curve[6]], .05 * w, s.colors['roof'], 6)
    if s.kind == 'hanging':
        t.ring(.09 * w, .025 * w, (0, 0, h + .06 * w), iron, (90, 0, 0), 10, 5)

# Buildings and what stands around them

def posts(t, spots, wide, high, code, base=0, deep=None):
    for x, y in spots:
        t.box(wide, deep or wide, high, (x, y, base), code, edge=lit(code, .2))


def rails(p, s, t, start, end):
    """One stretch of fence between two x."""
    kind, h, long, wood = s.kind, s.h, end - start, s.colors['wood']
    mid = (start + end) / 2
    if kind == 'picket':
        for z in (.26, .66):
            t.box(long, .035, .09 * h, (mid, .028, z * h), dim(wood, .1), edge=lit(wood, .15))
        n = max(2, round(long / .17))
        for i in range(n):
            x, w = start + long * (i + .5) / n, .098 * min(1, long / n / .17)
            top = h * p.rng.uniform(.93, .97)
            c = p.tone(wood, .05)
            t.plate([(x - w / 2, .05 * h), (x + w / 2, .05 * h), (x + w / 2, top - w * .55), (x, top), (x - w / 2, top - w * .55)], .03, (0, 0, 0), c, edge=lit(c, .2))
    elif kind == 'rail':
        for z in (.36, .72):
            c = p.tone(wood)
            t.tube([(start, 0, (z + p.rng.uniform(-.02, .02)) * h), (mid, p.rng.uniform(-.015, .015), z * h + .01), (end, 0, (z + p.rng.uniform(-.02, .02)) * h)], [.045, .055, .042], c, 7)
        c = p.tone(wood)
        lean = math.degrees(math.atan2(.36 * h, long * .9))
        size = math.hypot(long * .9, .36 * h)
        t.box(size, .035, .06, (mid, -.045, .54 * h - .03), c, (0, -lean, 0))
    elif kind == 'iron':
        for z in (.12, .8):
            t.box(long, .04, .04, (mid, 0, z * h), wood, edge=lit(wood, .3))
        n = max(2, round(long / .15))
        for i in range(n):
            x = start + long * (i + .5) / n
            t.lathe([(.012, .05 * h), (.012, .9 * h), (.028, .925 * h), (0, h)], wood, (x, 0, 0), 6)
    else:                                     # a wall of stones
        rows = 4
        for k in range(rows):
            n = max(2, round(long / .42))
            cuts = [0] + [(i + (.5 if k % 2 else 0) + p.rng.uniform(-.14, .14)) / n for i in range(1 - k % 2, n)] + [1]
            for a, b in zip(cuts, cuts[1:]):
                c = p.tone(wood, .12)
                if b - a > .01:
                    t.box(long * (b - a) * .97, .26 * p.rng.uniform(.9, 1.06), h * .23, (start + long * (a + b) / 2, 0, h * .222 * k), c, bevel=.03, edge=lit(c, .16))
        n = max(1, round(long / .6))
        for i in range(n):
            c = p.tone(lit(wood, .1), .08)
            t.box(long / n * .985, .34, h * .13, (start + long * (i + .5) / n, 0, h * .87), c, bevel=.025, edge=lit(c, .2))


def fence(p, s):
    """The width is its length. With a gate the opening is in the middle and turns about its left post."""
    t, w, h, wood = p.piece('Fence'), s.w, s.h, s.colors['wood']
    gap = min(1.1, w * .5) if s.gate else 0
    stretches = [(-w / 2, -gap / 2), (gap / 2, w / 2)] if s.gate else [(-w / 2, w / 2)]
    thick = {'picket': .1, 'rail': .13, 'iron': .1, 'wall': .4}[s.kind]
    for a, b in stretches:
        n = max(1, round((b - a) / (1.6 if s.kind != 'wall' else 9)))
        xs = [a + (b - a) * i / n for i in range(n + 1)]
        for x in xs:
            x = min(max(x, -w / 2 + thick / 2), w / 2 - thick / 2)
            if s.kind == 'rail':
                t.tube([(x, 0, -.02), (x, 0, h * .5), (x + p.rng.uniform(-.01, .01), 0, h)], [.075, .07, .066], [wood, lit(wood, .06)], 8)
            elif s.kind != 'wall' or s.gate:
                t.box(thick, thick, h * (1.04 if s.kind != 'wall' else 1.15), (x, .02 if s.kind == 'picket' else 0, 0), wood, edge=lit(wood, .22))
                if s.kind == 'iron':
                    t.blob((.13, .13, .13), (x, 0, h * 1.08), lit(wood, .15), 1, 0, 0)
                else:
                    t.loft([[(x + i * thick * k, (.02 if s.kind == 'picket' else 0) + j * thick * k, z * h) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                            for k, z in ((.62, 1.035 if s.kind == 'picket' else 1.14), (.62, 1.06 if s.kind == 'picket' else 1.18))]
                           + [[(x, .02 if s.kind == 'picket' else 0, h * (1.13 if s.kind == 'picket' else 1.27))]], lit(wood, .12))
        for a1, b1 in zip(xs, xs[1:]):
            inset = thick * .4 if s.kind != 'wall' or s.gate else 0
            rails(p, s, t, a1 + inset, b1 - inset)
    if not s.gate:
        return
    left = -gap / 2 + thick / 2 + .015
    g = p.piece('Gate', (left, 0, 0))
    g.motion = ('open', 'Z', min(s.degrees, 95))
    long, plank = gap - thick - .03, s.colors['gate']
    n = 5
    for i in range(n):
        c = p.tone(plank, .08)
        x = left + long * (i + .5) / n
        top = h * (.86 + .1 * math.sin(math.pi * (i + .5) / n))
        g.box(long / n * .95, .04, top - .06 * h, (x, 0, .06 * h), c, edge=lit(c, .22))
    for z in (.2, .68):
        g.box(long * .98, .035, .09 * h, (left + long / 2, -.034, z * h), dim(plank, .12), edge=lit(plank, .15))
        g.box(.24 * long, .02, .05 * h, (left + .12 * long, -.058, (z + .02) * h), s.colors['trim'], edge=lit(s.colors['trim'], .3))
    lean = math.degrees(math.atan2(.4 * h, long * .8))
    g.box(math.hypot(.4 * h, long * .8), .03, .08 * h, (left + long / 2, -.034, .445 * h), dim(plank, .12), (0, -lean, 0), edge=lit(plank, .15))
    for z in (.2, .68):                       # what it hangs on
        t.box(.09, .05, .04 * h, (left - .035, -.03, (z + .025) * h), s.colors['trim'])
    g.ring(.05, .012, (left + long * .88, -.03, .56 * h), s.colors['trim'], (90, 0, 0), 10, 5)


def tiles(p, t, w, run, rise, x0, y0, z0, turn, code, rows=6, per=None):
    """One slope of a roof: rows of overlapping shingles. It climbs from y0 by run, and by rise from z0."""
    long, lean = math.hypot(run, rise), math.degrees(math.atan2(rise, run))
    u = min(1, long / rows / .42)             # how thick, on a small roof
    spin = Matrix.Translation((x0, y0, z0)) @ Euler((0, 0, math.radians(turn))).to_matrix().to_4x4() @ Euler((math.radians(lean), 0, 0)).to_matrix().to_4x4()
    step = long / rows
    per = per or max(3, round(w / .5))
    t.shell([spin @ Vector(q) for q in ((-w / 2, 0, -.1 * u), (w / 2, 0, -.1 * u), (w / 2, long, -.1 * u), (-w / 2, long, -.1 * u), (-w / 2, 0, -.02 * u), (w / 2, 0, -.02 * u), (w / 2, long, -.02 * u), (-w / 2, long, -.02 * u))],
            [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], dim(code, .3))
    for k in range(rows):
        shade = mix(dim(code, .12), lit(code, .1), k / max(1, rows - 1))
        cuts = [0] + [(i + (.5 if k % 2 else 0)) / per for i in range(1 - k % 2, per)] + [1]
        for a, b in zip(cuts, cuts[1:]):
            xa, xb = w * (a - .5) + .008 * u, w * (b - .5) - .008 * u
            c, low = p.tone(shade, .07), step * k - (.06 + p.rng.uniform(0, .05)) * u
            high, up = step * (k + 1) + .02 * u, .085 * u
            t.shell([spin @ Vector(q) for q in ((xa, low, -.01 * u), (xb, low, -.01 * u), (xb, high, -.03 * u), (xa, high, -.03 * u), (xa, low, up), (xb, low, up), (xb, high, .02 * u), (xa, high, .02 * u))],
                    [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], [c, c, dim(c, .18), c, c, c])


def gable(p, t, w, d, z, rise, over, code, beam, rows=6):
    """A pitched roof with the ridge along x."""
    drop = over * rise / (d / 2)
    for turn, y in ((0, -d / 2 - over), (180, d / 2 + over)):
        tiles(p, t, w + 2 * over, d / 2 + over, rise + drop, 0, y, z - drop, turn, code, rows)
    n = max(4, round((w + 2 * over) / .55))
    for i in range(n):                        # ridge tiles
        c, long = p.tone(lit(code, .08), .08), (w + 2 * over) / n
        t.lathe([(.13, 0), (.14, long * .98)], c, (-w / 2 - over + long * i, 0, z + rise + .02), 6, (0, 90, 0), phase=0)
    for x in (-1, 1):                         # boards along the slope
        for y in (-1, 1):
            a, b = Vector((x * (w / 2 + over - .03), y * (d / 2 + over + .02), z - drop - .1)), Vector((x * (w / 2 + over - .03), y * .01, z + rise - .02))
            line = (b - a).normalized()
            up = Vector((0, -line.z * -y, abs(line.y))) * .08
            t.loft([[q + Vector((k * .05, 0, 0)) + v * up for k, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q in (a, b)], beam)


def window(t, at, w, h, turn, frame, glass, shutter=None, box=None):
    """A window on a wall whose outside looks towards -y before the turn."""
    spin = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, 'Z')
    r = (0, 0, turn)

    def add(wide, deep, high, x, y, z, code):
        t.box(wide, deep, high, spin @ Vector((x, y, z)), code, r, 0)
    t.box(w, .06, h, spin @ Vector((0, 0, 0)), glass, r, 0)
    for x in (-1, 1):
        add(.07, .13, h + .1, x * (w / 2 + .02), -.01, -.05, frame)
    add(w + .2, .15, .08, 0, -.015, h, frame)
    add(w + .26, .22, .07, 0, -.05, -.09, frame)
    add(.035, .09, h, 0, -.005, 0, frame)
    add(w, .09, .035, 0, -.005, h * .5, frame)
    if shutter:
        for x in (-1, 1):
            add(w * .46, .06, h + .02, x * (w * .74 + .06), -.03, 0, shutter)
            for z in (.2, .72):
                add(w * .4, .03, .06, x * (w * .74 + .06), -.07, h * z, dim(shutter, .2))
    if box:
        add(w + .1, .2, .17, 0, -.16, -.24, frame)
        for i in range(5):
            x = (i - 2) * w * .24
            t.blob((.2, .2, .18), spin @ Vector((x, -.17, -.04)), '5c9a45', 1, .08)
            t.blob((.09, .09, .09), spin @ Vector((x + .02, -.23, .05)), box, 1, .02, 0)


def door(p, t, at, w, h, code, trim, metal, stone, turn=0):
    """A round-headed door of planks as a piece of its own, hinged on its left."""
    spin = Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, 'Z')
    n = 9
    arch = [(math.cos(math.pi * i / n), math.sin(math.pi * i / n)) for i in range(n + 1)]
    r = w / 2
    rise = r * .55
    base = h - rise
    for x in (-1, 1):                         # the frame
        for k in range(3):
            c = p.tone(stone)
            t.box(.16, .2, base / 3 * .97, spin @ Vector((x * (r + .08), -.02, base * k / 3)), c, (0, 0, turn), edge=lit(c, .18))
    for i in range(n):
        c = p.tone(stone)
        a, b = arch[i], arch[i + 1]
        q = [(a[0] * r * 1.0, base + a[1] * rise), (b[0] * r * 1.0, base + b[1] * rise), (b[0] * (r + .16), base + b[1] * (rise + .16)), (a[0] * (r + .16), base + a[1] * (rise + .16))]
        t.shell([spin @ Vector((x, y, z)) for y in (-.12, .08) for x, z in q], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c)
    t.plate([(-r, 0), (r, 0)] + [(x * r, base + z * rise) for x, z in arch], .03, spin @ Vector((0, .035, 0)), '2b2230', (0, 0, turn), 0)
    g = p.piece('Door', spin @ Vector((-r * .97, -.03, 0)))
    planks_n = 4
    for i in range(planks_n):
        xa, xb = r * .97 * (2 * i / planks_n - 1) + .004, r * .97 * (2 * (i + 1) / planks_n - 1) - .004
        top = [(xa + (xb - xa) * k / 2) for k in range(3)]
        line = [(xa, .02), (xb, .02)] + [(x, base + rise * .96 * math.sqrt(max(0, 1 - (x / r) ** 2))) for x in reversed(top)]
        c = p.tone(code, .09)
        g.plate(line, .06, spin @ Vector((0, -.03, 0)), c, (0, 0, turn), .008, lit(c, .2))
    for z in (.2, .72):
        g.box(w * .72, .03, .07, spin @ Vector((-w * .12, -.072, base * z)), metal, (0, 0, turn), edge=lit(metal, .3))
    g.ring(.055, .014, spin @ Vector((r * .68, -.09, base * .52)), metal, (90, 0, turn), 10, 5)
    return g


def timber(p, t, w, d, z, h, code, wall):
    """Plaster with a frame of beams around it."""
    t.box(w, d, h, (0, 0, z), wall, bevel=0)
    b = .13
    for x in (-1, 1):
        for y in (-1, 1):
            t.box(b * 1.25, b * 1.25, h, (x * (w - b * .8) / 2, y * (d - b * .8) / 2, z), code, edge=lit(code, .2))
    for low in (0, h - b):
        for y in (-1, 1):
            t.box(w - b * 1.6, b * .9, b, (0, y * (d - b * .3) / 2, z + low), code, edge=lit(code, .2))
        for x in (-1, 1):
            t.box(b * .9, d - b * 1.6, b, (x * (w - b * .3) / 2, 0, z + low), code, edge=lit(code, .2))
    for turn, across, out in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        spin = Matrix.Rotation(math.radians(turn), 4, 'Z')
        if turn:                              # slanted braces in the corners, free of doors
            for x in (-1, 1):
                a, high = across * .2, h - 2 * b
                lean = math.degrees(math.atan2(high, a))
                t.box(math.hypot(high, a) * .95, b * .6, b * .8, spin @ Vector((x * (across / 2 - a / 2 - b), -out / 2 - .005, z + h / 2 - b * .4)), code, (0, -lean * x * -1, turn), edge=lit(code, .2))


def footing(p, t, w, d, h, code, high=2):
    """Rows of stones around the foot."""
    t.box(w - .1, d - .1, h * .98, (0, 0, 0), dim(code, .35), bevel=0)
    for turn, across, out in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        spin = Matrix.Rotation(math.radians(turn), 4, 'Z')
        for k in range(high):
            n = max(3, round(across / .5))
            cuts = [0] + [(i + (.5 if k % 2 else 0) + p.rng.uniform(-.12, .12)) / n for i in range(1 - k % 2, n)] + [1]
            for a, b in zip(cuts, cuts[1:]):
                c = p.tone(code)
                t.box(across * (b - a) * .965, .16, h / high * .95, spin @ Vector((across * ((a + b) / 2 - .5), -out / 2 + .07 - p.rng.uniform(0, .035), h * k / high)), c, (0, 0, turn), 0)


def house(p, s):
    """cottage, townhouse (two floors), chapel (with a bell tower), tower (round)."""
    c = s.colors
    wall, roof, beam, stone_c, wood, glass, metal = (c[k] for k in ('walls', 'roof', 'beams', 'stone', 'door', 'windows', 'trim'))
    k = min(s.w / 4.6, s.d / 4, s.h / 4.4) if s.kind == 'cottage' else 1
    t = p.piece('House')
    if s.kind == 'tower':
        r, h = s.w / 2 * .84, s.h
        rows, body = 8, .66 * h
        for i in range(rows):
            n = 12
            for j in range(n):
                shade = p.tone(wall)
                a = TAU * (j + .5 * (i % 2)) / n
                far = r * (1.04 if i < 2 else 1 - .02 * i / rows)
                t.box(TAU * far / n * .97, .3, body / rows * .965, (math.cos(a) * far * .93, math.sin(a) * far * .93, body * i / rows), shade, (0, 0, math.degrees(a) + 90), .025, lit(shade, .16))
        t.lathe([(r * .86, .02), (r * .86, body)], dim(wall, .4), seg=14)
        t.lathe([(r * .95, body - .05), (r * 1.12, body + .12), (r * 1.12, body + .3), (r * .9, body + .32)], [beam, lit(beam, .1), beam], seg=14)
        top = h - body - .3
        for i in range(5):
            f, g = i / 5, (i + 1) / 5
            wide = r * 1.26
            shade = mix(dim(roof, .16), lit(roof, .12), f)
            ring = [[(wide * (1 - q) ** 1.12 * e * math.cos(TAU * (j + .5 * i) / 14), wide * (1 - q) ** 1.12 * e * math.sin(TAU * (j + .5 * i) / 14), body + .25 + top * q + dz) for j in range(14)]
                    for q, e, dz in ((f, .8, .02), (f, 1.06, -.05), (f, 1.08, .06))]
            t.loft(ring + [[(0, 0, body + .3 + top * (g if i == 4 else min(1, g + .1)))]] if i == 4 else ring + [[(wide * (1 - g) ** 1.12 * math.cos(TAU * (j + .5 * i) / 14), wide * (1 - g) ** 1.12 * math.sin(TAU * (j + .5 * i) / 14), body + .3 + top * g) for j in range(14)]],
                   lambda b, j, shade=shade: shade if (j + b) % 3 else lit(shade, .1))
        for a, z in ((-90, .72), (30, .5), (150, .3), (30, .8), (-90, .47)):
            q = math.radians(a)
            window(t, (math.cos(q) * r * 1.02, math.sin(q) * r * 1.02, body * z), .34, .62, a + 90, beam, glass)
        door(p, t, (0, -r * 1.05, 0), .9, 1.75, wood, beam, metal, dim(wall, .2)).motion = ('open', 'Z', -min(s.degrees, 100))
        t.lathe([(.05, 0), (.03, .5)], metal, (0, 0, h - .1), 6)
        t.plate([(0, .5), (.55, .37), (0, .22)], .03, (.02, 0, h - .1), roof)
        return
    chapel, tall = s.kind == 'chapel', s.kind == 'townhouse'
    w, d = s.w - .7 * k, s.d - .7 * k
    foot = .42 * k
    rise = (.31 if not tall else .25) * s.h if not chapel else .3 * s.h
    low = s.h - rise - foot - .12 - (.24 * s.h if chapel else 0)
    footing(p, t, w + .12, d + .12, foot, stone_c)
    if chapel:
        t.box(w, d, low, (0, 0, foot), wall, bevel=.03)
        for x in (-1, 1):
            for y in (-1, 1):
                t.box(.24, .24, low, (x * w / 2, y * d / 2, foot), stone_c, edge=lit(stone_c, .2))
    elif tall:
        half = low * .48
        timber(p, t, w, d, foot, half, beam, wall)
        timber(p, t, w + .3, d + .3, foot + half, low - half, beam, wall)
        w, d = w + .3, d + .3
    else:
        timber(p, t, w, d, foot, low, beam, wall)
    eaves = foot + low
    # gable ends and the roof
    if chapel:
        for y in (-1, 1):
            t.plate([(-w / 2, eaves - .01), (w / 2, eaves - .01), (0, eaves + rise * .97)], .14, (0, y * (d / 2 - .07), 0), wall, bevel=0)
        t.bm.verts.ensure_lookup_table()
        before = set(t.bm.verts)
        gable(p, t, d, w, eaves, rise, .3 * k, roof, beam)
        bmesh.ops.rotate(t.bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'Z'), verts=[v for v in t.bm.verts if v not in before])
    else:
        for x in (-1, 1):
            t.plate([(-d / 2, eaves - .01), (d / 2, eaves - .01), (0, eaves + rise * .97)], .14, (x * (w / 2 - .07), 0, 0), wall, (0, 0, 90), 0)
            t.box(.12, .13, rise * .8, (x * (w / 2 - .005), 0, eaves), beam, edge=lit(beam, .2))
        gable(p, t, w, d, eaves, rise, .38 * k, roof, beam, 6 if not tall else 5)
    # openings
    size, glassy = (.95 * k, 1.8 * k), glass
    door_x = 0 if chapel else -w * .16
    front = -(s.d - .7 * k) / 2 - .02
    door(p, t, (door_x, front, foot * .55), size[0] * (1.15 if chapel else 1), min(size[1], low * .82 if not tall else size[1]), wood, beam, metal, stone_c).motion = ('open', 'Z', -min(s.degrees, 100))
    t.box(size[0] + .5, .55, foot * .5, (door_x, front - .2, 0), stone_c, edge=lit(stone_c, .2))
    shut, box = c['shutters'], c['flowers']
    ww, wh = .62 * k, .78 * k
    if chapel:
        for y in (-.25, .2):
            for x, turn in ((-1, -90), (1, 90)):
                window(t, (x * w / 2, y * d, foot + low * .3), .42, low * .45, turn, stone_c, glassy)
        t.lathe([(.44, 0), (.44, .1), (.34, .1)], stone_c, (0, -d / 2 + .02, eaves + rise * .16), 10, (90, 0, 0))
        t.lathe([(.33, 0), (.33, .12)], lambda k, i: glass if i % 2 or i < 0 else '7fb4d8e', (0, -d / 2, eaves + rise * .16), 10, (90, 0, 0))
        side = .3 * w
        base, up = eaves + rise * .55, .24 * s.h + rise * .45
        spot = -d / 2 + side / 2 + .1
        t.box(side, side, up * .62, (0, spot, base), wall, bevel=.02)
        t.box(side * 1.16, side * 1.16, .1, (0, spot, base + up * .62), beam, edge=lit(beam, .2))
        for x, y, turn in ((0, -1, 0), (1, 0, 90), (0, 1, 180), (-1, 0, 270)):
            window(t, (x * side / 2, spot + y * side / 2, base + up * .2), side * .34, up * .3, turn, beam, '3a2f3f')
        t.loft([[(i * side * q, spot + j * side * q, base + up * z) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, z in ((.66, .66), (.34, .95))] + [[(0, spot, base + up * 1.5)]],
               lambda b, i: roof if i % 2 else lit(roof, .1))
        t.box(.05, .05, .5, (0, spot, base + up * 1.46), metal)
        t.box(.3, .05, .05, (0, spot, base + up * 1.46 + .3), metal)
    else:
        window(t, (w * .24 if not tall else (s.w - .7) * .24, front + .02, foot + .72 * k), ww, wh, 0, beam, glassy, shut, box)
        for x, turn in ((-1, -90), (1, 90)):
            window(t, (x * (s.w - .7 * k) / 2, -d * .02, foot + .72 * k), ww, wh, turn, beam, glassy, shut)
        window(t, (0, -front - .02, foot + .72 * k), ww, wh, 180, beam, glassy, shut)
        if tall:
            z = foot + low * .48 + .5
            for x in (-.26, .26):
                window(t, (x * w, -d / 2, z), ww, wh, 0, beam, glassy, shut, box if x < 0 else None)
                window(t, (x * w, d / 2, z), ww, wh, 180, beam, glassy, shut)
            for x, turn in ((-1, -90), (1, 90)):
                window(t, (x * w / 2, 0, z), ww, wh, turn, beam, glassy, shut)
        # chimney
        cx, cy, side = w * .27, d * .2, .52 * k
        base = eaves + rise * (1 - abs(cy) / (d / 2)) - .35
        for i in range(5):
            shade = p.tone(stone_c)
            t.box(side * p.rng.uniform(.95, 1.03), side * p.rng.uniform(.95, 1.03), .27 * k, (cx, cy, base + .265 * k * i), shade, bevel=.025, edge=lit(shade, .16))
        t.box(side * 1.25, side * 1.25, .11 * k, (cx, cy, base + 1.32 * k), stone_c, edge=lit(stone_c, .2))
        t.lathe([(.13 * k, 0), (.1 * k, .26 * k)], 'b5623f', (cx, cy, base + 1.42 * k), 8)


def masonry(p, t, r, thick, z, h, rows, count, code):
    """A round wall, stone by stone."""
    for k in range(rows):
        for i in range(count):
            a0, a1 = TAU * (i + .5 * (k % 2) + .015) / count, TAU * (i + 1 + .5 * (k % 2) - .015) / count
            out = r * p.rng.uniform(.985, 1.025)
            c = p.tone(code)
            points = [(q * math.cos(a), q * math.sin(a), z + h * (k + (.97 if up else 0)) / rows) for up in (0, 1) for q, a in ((r - thick, a0), (out, a0), (out, a1), (r - thick, a1))]
            t.shell(points, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c, bevel=.02 * r, edge=lit(c, .16))


def well(p, s):
    t, c = p.piece('Well'), s.colors
    r, h, wood = s.w / 2 * .72, s.h, c['wood']
    wall = .33 * h
    masonry(p, t, r, .26 * r, 0, wall, 3, 11, c['stone'])
    t.lathe([(r * .8, .02), (r * .8, wall * .72)], [c['water']], seg=16)
    for i in range(11):                       # the rim
        a0, a1 = TAU * (i + .01) / 11, TAU * (i + .99) / 11
        shade = p.tone(lit(c['stone'], .12), .08)
        t.shell([(q * math.cos(a), q * math.sin(a), wall + z) for z in (0, .09 * r) for q, a in ((r * .7, a0), (r * 1.1, a0), (r * 1.1, a1), (r * .7, a1))],
                [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], shade, bevel=.02 * r, edge=lit(shade, .16))
    beam, eaves = .1 * s.w, .76 * h
    for x in (-1, 1):
        t.box(beam, beam, eaves - wall * .5, (x * r * .9, 0, wall * .5), wood, edge=lit(wood, .2))
        for y in (-1, 1):
            t.tube([(x * r * .9, 0, eaves - .24 * h), (x * r * .9, y * r * .6, eaves - .02 * h)], beam * .3, dim(wood, .1), 6)
    t.box(r * 2.3, beam * .7, beam * .7, (0, 0, eaves - beam * .4), wood, edge=lit(wood, .2))
    d = s.d * .8
    for x in (-1, 1):
        t.plate([(-d * .42, eaves), (d * .42, eaves), (0, h * .97)], .05, (x * r * .9, 0, 0), dim(wood, .1), (0, 0, 90))
    drop = .05 * h
    for turn, y in ((0, -d / 2), (180, d / 2)):
        tiles(p, t, s.w * .98, d / 2, h - eaves + drop - .05, 0, y, eaves - drop, turn, c['roof'], 4, 5)
    t.lathe([(.07, -s.w * .5), (.07, s.w * .5)], lit(c['roof'], .1), (0, 0, h - .03), 6, (0, 90, 0), phase=0)
    # the roller, its handle, rope and bucket
    z = wall + .24 * h
    crank = p.piece('Crank', (0, 0, z))
    crank.motion = ('spin', 'X', 360)
    crank.lathe([(.05 * s.w, -r * .84), (.05 * s.w, r * .84)], lit(wood, .1), (0, 0, z), 8, (0, 90, 0))
    crank.lathe([(.075 * s.w, -r * .3), (.075 * s.w, r * .3)], 'd9c08c', (0, 0, z), 8, (0, 90, 0))
    crank.tube([(r * .84, 0, z), (r * 1.18, 0, z), (r * 1.18, 0, z - .2 * r * 1.4), (r * 1.42, 0, z - .2 * r * 1.4)], .024 * s.w, c['trim'], 6)
    t.tube([(0, -.07 * s.w, z), (0, -.07 * s.w, wall + .2 * r)], .012 * s.w, 'd9c08c', 5)
    low = wall + .02 * h
    t.lathe([(.1 * s.w, low - .1 * s.w), (.125 * s.w, low + .08 * s.w), (.1 * s.w, low + .08 * s.w), (.09 * s.w, low + .02 * s.w)], [wood, lit(wood, .2), dim(wood, .3)], (0, -.07 * s.w, 0), 9)
    t.ring(.118 * s.w, .008 * s.w, (0, -.07 * s.w, low + .03 * s.w), c['trim'], seg=9, sides=5)
    t.tube([(math.cos(a) * .115 * s.w, -.07 * s.w, low + .07 * s.w + math.sin(a) * .1 * s.w) for a in (math.pi * i / 6 for i in range(7))], .009 * s.w, c['trim'], 5)


def fountain(p, s):
    t, c = p.piece('Fountain'), s.colors
    r, h, rock_c, water = s.w / 2, s.h, c['stone'], c['water']
    seg = 16
    basin = .24 * h
    t.lathe([(r, 0), (r, .05 * h), (r * .95, .07 * h), (r * .93, basin * .82), (r * .99, basin * .88), (r * .99, basin * 1.06), (r * .85, basin * 1.06), (r * .83, basin * .5)],
            lambda k, i: [dim(rock_c, .12), rock_c, rock_c if i % 2 else dim(rock_c, .07), lit(rock_c, .1), lit(rock_c, .16) if i % 2 else lit(rock_c, .22), lit(rock_c, .26), dim(rock_c, .2)][k] if i >= 0 else dim(rock_c, .3), seg=seg)
    t.lathe([(r * .835, basin * .4), (r * .835, basin * .8), (r * .6, basin * .82), (r * .3, basin * .79), (0, basin * .81)], lambda k, i: water if (i + k) % 3 else lit(water, .25), seg=seg)
    t.lathe([(r * .24, basin * .3), (r * .24, basin * 1.02), (r * .17, basin * 1.15), (r * .1, basin * 1.5), (r * .1, .5 * h), (r * .16, .54 * h)], [rock_c, lit(rock_c, .15), rock_c, dim(rock_c, .08), lit(rock_c, .1)], seg=8)

    def bowl(z, wide, tall):
        t.lathe([(wide * .3, z - tall), (wide * .8, z - tall * .55), (wide, z - tall * .1), (wide, z), (wide * .88, z), (wide * .84, z - tall * .25)],
                [dim(rock_c, .15), rock_c, lit(rock_c, .15), lit(rock_c, .26), rock_c], seg=12)
        t.lathe([(wide * .85, z - tall * .4), (wide * .85, z - tall * .06), (0, z + tall * .02)], lambda k, i: lit(water, .12) if i % 2 else water, seg=12)
    bowl(.62 * h, r * .46, .1 * h)
    t.lathe([(r * .07, .56 * h), (r * .07, .8 * h), (r * .1, .82 * h)], rock_c, seg=8)
    bowl(.88 * h, r * .24, .07 * h)
    foam, clear = 'e9f7fdg', lit(water, .3)
    flow = p.piece('Water', (0, 0, .8 * h))
    flow.motion = ('spin', 'Z', 360)
    flow.loft([[(0, 0, .86 * h)], *[[(q * r * math.cos(TAU * i / 6), q * r * math.sin(TAU * i / 6), z * h) for i in range(6)] for q, z in ((.05, .88), (.045, .95), (.075, .98))], [(0, 0, h)]], lambda k, i: foam if i % 2 else clear)
    for count, near, z0, far, z1, wide in ((6, .22, .87, .37, .61, .02), (8, .44, .615, .66, .2, .026)):
        for i in range(count):
            a = TAU * (i + .5) / count
            path = [(math.cos(a) * r * (near + (far - near) * f), math.sin(a) * r * (near + (far - near) * f), (z0 + .03 * math.sin(f * math.pi) + (z1 - z0) * f ** 2) * h) for f in (0, .25, .5, .75, 1)]
            flow.tube(path, [wide * r, wide * r * 1.1, wide * r * 1.1, wide * r, wide * r * .8], clear if i % 2 else foam, 5)
            if count == 8:
                flow.lathe([(.075 * r, 0), (.05 * r, .015 * h), (0, .022 * h)], foam, (path[-1][0], path[-1][1], basin * .8), 7)


def goods(p, t, at, w, d, codes, round_=True):
    """A shallow box of something to sell."""
    x, y, z = at
    wood = 'a9793f'
    t.box(w, d, .06, (x, y, z), dim(wood, .3), bevel=0)
    for sx, sy, lw, ld in ((0, -1, w, .03), (0, 1, w, .03), (-1, 0, .03, d - .06), (1, 0, .03, d - .06)):
        t.box(lw, ld, .14, (x + sx * (w / 2 - .015), y + sy * (d / 2 - .015), z), wood, edge=lit(wood, .2))
    nx, ny = max(2, round(w / .15)), max(2, round(d / .15))
    for i in range(nx):
        for j in range(ny):
            spot = (x + (w - .1) * ((i + .5) / nx - .5), y + (d - .1) * ((j + .5) / ny - .5), z + .09 + p.rng.uniform(0, .03))
            t.blob((.135, .135, .13), spot, p.tone(codes, .1), 1, .03, 0)


def stall(p, s):
    t, c = p.piece('Market stall'), s.colors
    w, d, h, wood = s.w * .92, s.d * .8, s.h, c['wood']
    post = .1
    front = .8 * h
    for x in (-1, 1):
        for y, top in ((-1, front), (1, h * .93)):
            t.box(post, post, top, (x * (w - post) / 2, y * (d - post) / 2, 0), wood, edge=lit(wood, .2))
    table = .4 * h
    for y in (-1, 1):
        t.box(w, .07, .09, (0, y * (d / 2 - post), table - .09), dim(wood, .1), edge=lit(wood, .2))
    for i in range(5):
        shade = p.tone(lit(wood, .08))
        t.box(w * 1.04, d * .86 / 5 * .97, .055, (0, d * .86 * ((i + .5) / 5 - .5), table), shade, edge=lit(shade, .2))
    planks(p, t, w - post * 2, table * .72, .04, (0, -d / 2 + .1, table * .2), wood, 7, 'z')
    t.box(w - post * 1.2, d * .93, .05, (0, 0, .14 * h), dim(wood, .1))
    # striped cloth, front lower than back, with a scalloped edge
    n, over = 9, .3
    y0, y1, z0, z1 = -d / 2 - over, d / 2 + .1, front - .02, h * .97
    wide = s.w
    for i in range(n):
        code = c['cloth'] if i % 2 == 0 else c['stripe']
        xa, xb = wide * (i / n - .5) + .001, wide * ((i + 1) / n - .5) - .001
        line = [(y0, z0), ((y0 + y1) / 2, (z0 + z1) / 2 - .05), (y1, z1)]
        t.loft([[(xa, y, z), (xb, y, z), (xb, y, z + .035), (xa, y, z + .035)] for y, z in line], lambda k, i, q=code: dim(q, .25) if i == 0 else q)
        for y, z, tall in ((y0, z0, .26), (y1, z1, .2)):
            mid = (xa + xb) / 2
            t.plate([(xa, z + .034), (xb, z + .034), (xb, z - tall * .6), (mid + (xb - mid) * .6, z - tall * .92), (mid, z - tall), (mid + (xa - mid) * .6, z - tall * .92), (xa, z - tall * .6)], .025, (0, y, 0), dim(code, .06), bevel=0)
    fruits = ('d9412e', 'f0a12c', '86b53c')
    for i, code in enumerate(fruits):
        goods(p, t, (w * (.3 * i - .3), -d * .12, table + .055), w * .27, d * .5, code)
    t.lathe([(.12, 0), (.15, .3), (.12, .32)], lit(wood, .15), (w * .36, -d / 2 - .22, 0), 9)
    for i in range(5):
        a = TAU * i / 5
        t.blob((.14, .14, .13), (w * .36 + math.cos(a) * .07, -d / 2 - .22 + math.sin(a) * .07, .33), p.tone('c9763a', .1), 1, .03, 0)
    t.box(.34, .3, .32, (-w * .36, -d / 2 - .2, 0), wood, (0, 0, 12), edge=lit(wood, .2))
    for x in (-.2, .1):                       # a lamp and a sign
        if x < 0:
            t.tube([(x * w, y0 + .28, z0 + .06), (x * w, y0 + .28, z0 - .16)], .008, '4d5261m', 5)
            lamp(t, (x * w, y0 + .28), .16, .26, '4d5261m', 'ffc14de', 6, z0 - .38)


def platform(p, s):
    """grass (a floating island), stone, wood, hover (a disc with a glowing rim)."""
    t, c = p.piece('Platform', (0, 0, s.h)), s.colors
    w, d, h, rng = s.w, s.d, s.h, p.rng
    top, side, glow = c['top'], c['side'], c['glow']
    if s.kind == 'hover':
        n = 20
        r = w / 2
        t.lathe([(r * .3, .12 * h), (r * .72, .24 * h), (r * .95, .5 * h), (r * .97, .62 * h)], [dim(side, .3), dim(side, .15), side], seg=n)
        t.lathe([(r * .94, .6 * h), (r, .64 * h), (r, .8 * h), (r * .94, .84 * h)], glow, seg=n)
        t.lathe([(r * .965, .82 * h), (r * .965, .93 * h), (r * .9, h), (r * .7, h), (r * .68, .955 * h), (r * .62, .955 * h), (r * .6, h), (0, h)],
                lambda k, i: [side, lit(side, .3), top, dim(top, .2), glow, dim(top, .2), lit(top, .12) if i % 5 == 0 else top][k] if i >= 0 else top, seg=n)
        for i in range(4):                    # four vents below
            a = TAU * (i + .5) / 4
            t.lathe([(r * .1, .02 * h), (r * .13, .3 * h)], lit(side, .1), (math.cos(a) * r * .5, math.sin(a) * r * .5, 0), 8)
            t.lathe([(r * .075, 0), (r * .075, .06 * h)], glow, (math.cos(a) * r * .5, math.sin(a) * r * .5, 0), 8)
        for i in range(5):
            a = TAU * i / 5
            t.box(r * .16, r * .07, .1 * h, (math.cos(a) * r * .8, math.sin(a) * r * .8, h * .965), lit(side, .25), (0, 0, math.degrees(a)), edge=lit(side, .5))
        return
    if s.kind == 'wood':
        n = max(3, round(w / .28))
        for i in range(n):
            shade = p.tone(top)
            t.box(w / n * .965, d * rng.uniform(.97, 1), .32 * h, (w * ((i + .5) / n - .5), 0, .68 * h), shade, edge=lit(shade, .22))
            studs(t, [(w * ((i + .5) / n - .5), y * d * .36, h) for y in (-1, 1)], .022, '5a5f6dm')
        for y in (-1, 1):
            t.box(w * .96, .1 * d, .5 * h, (0, y * d * .36, .2 * h), side, edge=lit(side, .2))
            for x in (-1, 1):
                t.box(.14, .14, h * .7, (x * w * .42, y * d * .36, 0), dim(side, .1), edge=lit(side, .2))
        return
    if s.kind == 'stone':
        nx, ny = max(2, round(w / .75)), max(2, round(d / .75))
        t.box(w * .93, d * .93, .7 * h, (0, 0, 0), dim(side, .15), bevel=.06 * h, edge=side)
        for i in range(nx):
            for j in range(ny):
                shade = p.tone(top, .08)
                t.box(w / nx * .97, d / ny * .97, .34 * h * rng.uniform(.96, 1), (w * ((i + .5) / nx - .5), d * ((j + .5) / ny - .5), .66 * h), shade, bevel=.05 * h, edge=lit(shade, .2))
        for x in (-1, 1):
            for y in (-1, 1):
                t.box(.16 * min(w, d), .16 * min(w, d), .62 * h, (x * w * .43, y * d * .43, 0), side, edge=lit(side, .2))
        return
    # an island: grass on top, hanging over the earth, stone below
    n = 14
    shape = [rng.uniform(.9, 1.05) for _ in range(n)]

    def ring(k, z, wild=0):
        out = []
        for i in range(n):
            a = TAU * i / n
            c1, s1 = math.cos(a), math.sin(a)
            box = 1 / max(abs(c1), abs(s1)) ** .55
            out.append((c1 * w / 2 * .82 * box * shape[i] * k, s1 * d / 2 * .82 * box * shape[i] * k, z * h + rng.uniform(-wild, wild) * h))
        return out
    t.loft([[(rng.uniform(-.1, .1) * w, rng.uniform(-.1, .1) * d, 0)], ring(.3, .2, .05), ring(.62, .42, .05), ring(.86, .66, .03), ring(.94, .84)],
           lambda k, i: rng.choice((c['rock'], dim(c['rock'], .14))) if k < 2 else rng.choice((side, dim(side, .1), lit(side, .08))) if i >= 0 else side)
    skirt = ring(1.02, .8)
    t.loft([ring(.9, .78), [(x, y, z - (.09 * h if i % 2 else -.02 * h)) for i, (x, y, z) in enumerate(skirt)], ring(1.03, .93), ring(.95, 1)],
           lambda k, i: top if i < 0 else [dim(top, .3), dim(top, .16) if i % 2 else dim(top, .08), lit(top, .14)][k])
    for i in range(5):
        a, far = rng.uniform(0, TAU), rng.uniform(.3, .75)
        spot = (math.cos(a) * w * .38 * far, math.sin(a) * d * .38 * far, h * .995)
        if i < 3:
            tuft(t, rng, spot, .2, .2, lit(top, .06), 6)
        else:
            stone(t, rng, (.22, .2, .14), spot, c['rock'], None, 14)


def bench(p, s):
    if s.kind == 'stone':                     # a slab on two hewn feet
        t, c, w, d, h = p.piece('Bench'), s.colors['wood'], s.w, s.d, s.h
        for x in (-1, 1):
            t.box(.16 * w, .72 * d, .74 * h, (x * .33 * w, 0, 0), dim(c, .1), bevel=.02 * h, edge=lit(c, .15))
            t.box(.22 * w, .82 * d, .12 * h, (x * .33 * w, 0, 0), dim(c, .16), bevel=.02 * h, edge=lit(c, .1))
        t.box(w, d, .3 * h, (0, 0, .7 * h), c, bevel=.06 * h, edge=lit(c, .25))
        return
    t, w, d, h, wood, iron = p.piece('Bench'), s.w, s.d, s.h, s.colors['wood'], s.colors['trim']
    seat = .46 * h if s.kind == 'back' else .88 * h
    for i in range(3):
        c = p.tone(wood)
        t.box(w, d * .29, .05, (0, d * (.3 * i - .3), seat), c, edge=lit(c, .22))
    for x in (-1, 1):
        for y in (-1, 1):
            t.box(.07, .08, seat + .01, (x * w * .4, y * d * .36, 0), iron, edge=lit(iron, .25))
        t.box(.07, d * .9, .06, (x * w * .4, 0, seat - .055), iron, edge=lit(iron, .25))
        if s.kind == 'back':
            t.box(.07, .06, h - seat, (x * w * .4, d * .46, seat - .02), iron, (-8, 0, 0), edge=lit(iron, .25))
    if s.kind == 'back':
        for z in (.63, .82):
            c = p.tone(wood)
            t.box(w, .045, .13 * h, (0, d * .43 + (z * h - seat) * .14, z * h), c, (-8, 0, 0), edge=lit(c, .22))


def table(p, s):
    t, wood = p.piece('Table'), s.colors['wood']
    w, d, h = s.w, s.d, s.h
    if s.kind == 'round':
        t.lathe([(w * .46, .92 * h), (w / 2, .94 * h), (w / 2, h), (w * .47, h)], [dim(wood, .1), lit(wood, .2), wood], seg=14)
        t.lathe([(w * .24, 0), (w * .22, .06 * h), (w * .07, .14 * h), (w * .06, .5 * h), (w * .1, .93 * h)], [dim(wood, .1), wood], seg=8)
        return
    for i in range(4):
        c = p.tone(wood)
        t.box(w, d / 4 * .97, .08 * h, (0, d * ((i + .5) / 4 - .5), .92 * h), c, edge=lit(c, .22))
    for x in (-1, 1):
        for y in (-1, 1):
            t.box(.09, .09, .925 * h, (x * w * .42, y * d * .38, 0), dim(wood, .12), edge=lit(wood, .1))
        t.box(.07, d * .8, .1 * h, (x * w * .42, 0, .82 * h), dim(wood, .12))


def planter(p, s):
    """box, pot or bed (a ring of stones) with flowers."""
    t, rng, c = p.piece('Planter'), p.rng, s.colors
    w, d, h = s.w, s.d, s.h
    if s.kind == 'box':
        rim = .5 * h
        for y in (-1, 1):
            planks(p, t, w, rim, .05, (0, y * (d / 2 - .025), 0), c['pot'], 3)
        for x in (-1, 1):
            planks(p, t, d - .1, rim * .99, .05, (x * (w / 2 - .025), 0, 0), c['pot'], 3, turn=(0, 0, 90))
            for y in (-1, 1):
                t.box(.09, .09, rim * 1.08, (x * (w / 2 - .03), y * (d / 2 - .03), 0), dim(c['pot'], .15), edge=lit(c['pot'], .15))
        t.box(w - .06, d - .06, rim * .8, (0, 0, .03), '4a3226', bevel=0)
    else:
        rim = (.42 if s.kind == 'pot' else .3) * h
        if s.kind == 'pot':
            r = w / 2
            t.lathe([(r * .58, 0), (r * .82, rim * .78), (r * .95, rim * .8), (r * .95, rim), (r * .8, rim), (r * .78, rim * .8)], [c['pot'], lit(c['pot'], .1), c['pot'], lit(c['pot'], .25), dim(c['pot'], .2)], seg=12)
        else:
            masonry(p, t, w / 2, .16 * w, 0, rim, 1, 10, c['pot'])
        t.lathe([(w * .37, rim * .6), (w * .4, rim * .82), (0, rim * .95)], '4a3226', seg=10)
    count = max(5, int(w * d / .035)) if s.kind == 'box' else 9 if s.kind == 'pot' else 19
    count = min(count, 26)
    for i in range(count):
        if s.kind == 'box':
            x, y = (w - .2) * ((i + .5) / count - .5), (d - .2) * rng.uniform(-.42, .42)
        else:
            a, far = i * 2.4, w * .33 * math.sqrt((i + .2) / count)
            x, y = far * math.cos(a), far * math.sin(a)
        low, top, size = rim * .7, h * rng.uniform(.74, .93), .19 * h
        t.blob((size * 1.5, size * 1.5, size * 1.7), (x, y, rim + size * .35), leafy(c['leaves'], rim * .6, h), 1, .1)
        t.tube([(x, y, low), (x * 1.03, y * 1.03, top)], .018 * h, dim(c['leaves'], .1), 5)
        q = s.palette[i % len(s.palette)] if not s.one_color else c['flowers']
        t.lathe([(size * .2, 0), (size * .55, size * .3), (size * .48, size * .5), (0, size * .42)], [dim(q, .1), lit(q, .15), lit(q, .3)], (x * 1.03, y * 1.03, top - size * .1), 6)
        t.blob((size * .34, size * .34, size * .3), (x * 1.03, y * 1.03, top + size * .36), 'f7c843', 1, 0, 0)


def trough(p, s):
    """A long wooden box on two cross feet, full of water."""
    t, c, w, d, h = p.piece('Trough'), s.colors, s.w, s.d, s.h
    low = .22 * h
    for x in (-1, 1):
        t.box(.1 * w, d, low * 1.15, (x * .34 * w, 0, 0), dim(c['wood'], .15), edge=lit(c['wood'], .1))
    t.box(w * .97, d * .84, .1 * h, (0, 0, low), dim(c['wood'], .2), bevel=0)
    for y in (-1, 1):
        planks(p, t, w, h - low, .05, (0, y * (d * .45 - .025), low), c['wood'], 2)
    for x in (-1, 1):
        planks(p, t, d * .86, (h - low) * .985, .05, (x * (w / 2 - .06), 0, low), c['wood'], 2, turn=(0, 0, 90))
        for y in (-1, 1):
            t.box(.05 * w, .03, (h - low) * 1.02, (x * .34 * w, y * d * .455, low), c['trim'], edge=lit(c['trim'], .25))
    t.box(w * .93, d * .82, .5 * h, (0, 0, low + .05 * h), c['water'], bevel=0)


def pond(p, s):
    """Still water in a ring of field stones, with lilies or, frozen, a few cracks."""
    t, rng, c, w, d, h = p.piece('Pond'), p.rng, s.colors, s.w, s.d, s.h
    wild = [rng.uniform(.93, 1.04) for _ in range(20)]

    def edge(i, k):
        a = TAU * i / 20
        return Vector((math.cos(a) * w * .42 * k * wild[i % 20], math.sin(a) * d * .42 * k * wild[i % 20], 0))
    level = .42 * h
    t.loft([[edge(i, k) + UP * z for i in range(20)] for k, z in ((1.05, 0), (1.05, level), (.8, level * 1.02))], [dim(c['water'], .25), c['water'], lit(c['water'], .12)])
    for i in range(20):
        size = rng.uniform(.85, 1.2)
        t.blob((.15 * w * size, .15 * w * size, h * rng.uniform(.8, 1)), edge(i, 1.06) + UP * h * .42, p.tone(c['stone']), 1, .1, .2)
    if s.frozen:
        for x, y, turn, long in ((-.1, .05, 30, .36), (.03, .03, 100, .26), (.12, -.08, 160, .24)):
            t.box(long * w, .012 * w, .02 * h + level, (x * w, y * d, .03 * h), 'f4fbff', (0, 0, turn), 0)
        return
    for i in range(5):
        a, far = 1 + i * 2.4, .1 + .045 * i
        spot = Vector((math.cos(a) * far * w, math.sin(a) * far * d, level * .95))
        t.lathe([(.05 * w, 0), (.055 * w, .08 * h)], p.tone(c['leaves']), spot, 8)
        if i % 2 == 0:
            t.lathe([(.012 * w, .05 * h), (.03 * w, .22 * h), (0, .16 * h)], c['flowers'], spot, 6)


def scroll(p, s):
    """open: a sheet with a map between two rolls, upright. rolled: tied with a ribbon. Both with a wax seal."""
    c, w, d, h = s.colors, s.w, s.d, s.h
    t, page = p.piece('Scroll', (0, 0, h / 2)), c['paper']
    if s.kind == 'rolled':
        r = h / 2
        t.lathe([(r * .82, -w * .44), (r * .9, -w * .43), (r * .9, w * .43), (r * .82, w * .44)], [dim(page, .2), page, dim(page, .2)], (0, 0, r), 12, (0, 90, 0))
        for x in (-1, 1):
            t.lathe([(r * .3, 0), (r * .3, .05 * w), (r * .5, .055 * w), (r * .4, .09 * w), (0, .1 * w)], c['wood'], (x * w * .42, 0, r), 8, (0, 90 * x, 0))
        t.lathe([(r * .96, -w * .07), (r * .96, w * .07)], c['seal'], (0, 0, r), 12, (0, 90, 0))
        t.lathe([(r * .55, 0), (r * .5, r * .2), (r * .3, r * .24), (0, r * .2)], lit(c['seal'], .1), (0, -r * .92, r), 9, (90, 0, 0))
        return
    r = min(d / 2, .07 * h)
    rows = 6                                  # the sheet, a little curved
    t.loft([[(x * w * .43, y * .009 * h + d * .16 * math.sin(math.pi * i / rows), r * 1.4 + (h - r * 2.8) * i / rows) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for i in range(rows + 1)],
           lambda k, i: page if (k + i) % 2 else lit(page, .08))
    for z in (r, h - r):
        t.lathe([(r * .78, -w * .44), (r * .78, w * .44)], dim(page, .1), (0, 0, z), 10, (0, 90, 0))
        for x in (-1, 1):
            t.lathe([(r * .45, 0), (r * .45, .02 * w), (r * .85, .03 * w), (r * .7, .055 * w), (0, .06 * w)], c['wood'], (x * w * .43, 0, z), 8, (0, 90 * x, 0))

    def spot(x, z):
        return Vector((x * w, d * .16 * math.sin(math.pi * z) - .009 * h, r * 1.4 + (h - r * 2.8) * z))
    ink = c['ink']
    for x, z, turn in ((-.3, .2, 60), (-.22, .33, 30), (-.1, .42, 70), (.03, .46, 80), (.14, .55, 35)):
        t.box(.07 * w, .012 * h, .02 * h, spot(x, z), ink, (0, turn - 90, 0), 0)
    for turn in (45, -45):
        t.box(.16 * w, .014 * h, .028 * h, spot(.25, .69), c['seal'], (0, turn, 0), 0)
    for x in (-.31, -.19):                    # two mountains
        for lean in (-1, 1):
            t.box(.018 * w, .012 * h, .1 * h, spot(x + lean * .05, .7), ink, (0, -lean * 28, 0), 0)
    t.lathe([(.075 * w, -.004 * h), (.075 * w, .014 * h), (.05 * w, .022 * h), (0, .018 * h)], c['seal'], spot(.28, .16), 9, (90, 0, 0))


def cone(p, s):
    """A traffic cone with two white bands."""
    t, c, w, h = p.piece('Cone'), s.colors, s.w, s.h
    t.box(w, s.d, .07 * h, (0, 0, 0), dim(c['body'], .1), edge=lit(c['body'], .2))
    at = [(.4, .05), (.31, .3), (.25, .46), (.2, .6), (.145, .75), (.07, .97), (.045, 1)]
    t.lathe([(r * w, z * h) for r, z in at], [c['body'], c['stripe'], c['body'], c['stripe'], c['body'], lit(c['body'], .2)], seg=14)


def block(p, s):
    """A block of ice with cracks in it, or a hewn stone."""
    t, rng, code, w, d, h = p.piece('Block'), p.rng, s.colors['stone'], s.w, s.d, s.h
    t.box(w, d, h, (0, 0, 0), code, bevel=.07 * min(w, d, h), edge=lit(code, .45 if s.kind == 'ice' else .2))
    for side in range(4):                     # strokes on each side
        turn = 90 * side
        spin, long, out = Matrix.Rotation(math.radians(turn), 3, 'Z'), (w, d)[side % 2], (d, w)[side % 2] / 2
        for i in range(3):
            x, z = rng.uniform(-.28, .28) * long, h * (.24 + .22 * i)
            t.box(rng.uniform(.14, .3) * long, .012 * min(w, d), .022 * h, spin @ Vector((x, -out, z)), lit(code, .6) if s.kind == 'ice' else dim(code, .22),
                  (0, rng.choice((-1, 1)) * rng.uniform(25, 60) if s.kind == 'ice' else rng.uniform(-8, 8), turn), 0)


def standing_door(p, s):
    """A leaf of planks with iron straps and a handle, in its frame. It turns at the hinge."""
    c, w, d, h = s.colors, s.w, s.d, s.h
    t, post = p.piece('Frame'), .1 * w
    round_ = s.kind == 'arched'
    top = h - post if not round_ else h - w / 2
    for x in (-1, 1):
        t.box(post, d, top + (0 if round_ else post * .5), (x * (w - post) / 2 * (1 if round_ else .98), 0, 0), c['frame'], edge=lit(c['frame'], .2))
    inner = w - 2 * post
    if round_:
        out = [(math.cos(a) * w / 2, top + math.sin(a) * w / 2) for a in (math.pi * i / 12 for i in range(13))]
        t.plate([*out, *[(x * (1 - 2 * post / w), top + (z - top) * (1 - 2 * post / w)) for x, z in reversed(out)]], d, (0, 0, 0), c['frame'], edge=lit(c['frame'], .2))
    else:
        t.box(w, d * 1.08, post, (0, 0, top), c['frame'], edge=lit(c['frame'], .2))
    leaf = p.piece('Door', (-inner / 2, -d * .1, 0))
    leaf.motion = ('open', 'Z', -min(s.degrees, 170))
    count, thick = 5, d * .42
    for i in range(count):
        a, b = -inner / 2 + inner * i / count, -inner / 2 + inner * (i + 1) / count
        far = inner / 2 - .004 * w
        lift = lambda x: top + math.sqrt(max(0, far ** 2 - min(abs(x), far) ** 2)) if round_ else top - .006 * h
        leaf.plate([(a + .004 * w, .012 * h), (b - .004 * w, .012 * h), (b - .004 * w, lift(b)), ((a + b) / 2, lift((a + b) / 2)), (a + .004 * w, lift(a))] if round_ else
                   [(a + .004 * w, .012 * h), (b - .004 * w, .012 * h), (b - .004 * w, lift(b)), (a + .004 * w, lift(a))], thick, (0, -d * .1, 0), p.tone(c['wood']), bevel=.004 * w, edge=lit(c['wood'], .2))
    for z in (.2 * h, .72 * top):             # straps on both sides hold the planks together
        leaf.box(inner * .94, thick * 1.25, .045 * h, (-.02 * inner, -d * .1, z), c['trim'], bevel=.004 * w, edge=lit(c['trim'], .3))
    for y in (-1, 1):
        leaf.lathe([(.035 * w, 0), (.035 * w, .012 * w), (.016 * w, .02 * w), (.016 * w, .05 * w), (.042 * w, .065 * w), (.03 * w, .1 * w), (0, .105 * w)], c['handle'],
                   (inner * .38, -d * .1 + y * thick * .5, .46 * h), 9, (-90 * y, 0, 0))


def bridge(p, s):
    t, c, w, d, h = p.piece('Bridge'), s.colors, s.w, s.d, s.h
    code, n = c['stone'] if s.kind == 'stone' else c['wood'], 12
    deck, rise = .62 * h, .36 * h

    def line(f):
        """The curve of the way, f from 0 to 1."""
        return w * (f - .5), deck * .18 + rise * math.sin(math.pi * f)
    if s.kind == 'stone':
        for i in range(n):                    # the arch, wedge by wedge, with a round opening below
            (x0, z0), (x1, z1) = line(i / n), line((i + 1) / n)

            def under(x):
                r = w * .27
                return math.sqrt(max(0, 1 - (x / r) ** 2)) * (deck * .18 + rise) * .74 if abs(x) < r else 0
            shade = p.tone(code)
            points = [(x, y, z) for y in (-d / 2 + .06, d / 2 - .06) for x, z in ((x0 + .008, under(x0)), (x1 - .008, under(x1)), (x1 - .008, z1), (x0 + .008, z0))]
            t.shell(points, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], shade, bevel=0)
            for y in (-1, 1):
                shade = p.tone(lit(code, .08))
                t.loft([[(x, y * (d / 2) + k * .13, z + v) for k, v in ((-1, -.08), (1, -.08), (1, .3 * h), (-1, .3 * h))] for x, z in ((x0 + .008, z0), (x1 - .008, z1))], shade, bevel=.02, edge=lit(shade, .16))
                cap = lit(code, .2)
                if i % 2 == 0:
                    (x2, z2) = line((i + 2) / n)
                    t.loft([[(x, y * (d / 2) + k * .18, z + .3 * h + v) for k, v in ((-1, 0), (1, 0), (1, .1), (-1, .1))] for x, z in ((x0, z0), (x1, z1), (x2, z2))], cap)
            t.loft([[(x, y, z + v) for y, v in ((-d / 2 + .1, -.02), (d / 2 - .1, -.02), (d / 2 - .1, .035), (-d / 2 + .1, .035))] for x, z in ((x0 + .01, z0), (x1 - .01, z1))], p.tone(dim(code, .12)))
        for x in (-1, 1):
            for y in (-1, 1):
                t.box(.42, .42, .62 * h, (x * w * .49, y * d / 2, 0), code, edge=lit(code, .2))
                t.box(.5, .5, .08, (x * w * .49, y * d / 2, .62 * h), lit(code, .15), edge=lit(code, .35))
        return
    for y in (-1, 1):
        t.loft([[(x, y * d * .38 + k * .07, z + v) for k, v in ((-1, -.2), (1, -.2), (1, -.02), (-1, -.02))] for x, z in (line(i / n) for i in range(n + 1))], dim(code, .15))
        t.loft([[(x, y * d * .46 + k * .05, z + .36 * h + v) for k, v in ((-1, 0), (1, 0), (1, .09), (-1, .09))] for x, z in (line(i / n) for i in range(n + 1))], lit(code, .1))
        for i in range(5):
            x, z = line(i / 4 * .96 + .02)
            t.box(.12, .12, .4 * h + .1, (x, y * d * .46, z - .08), code, edge=lit(code, .2))
            t.blob((.17, .17, .15), (x, y * d * .46, z + .4 * h + .06), lit(code, .15), 1, 0, 0)
    boards = max(8, round(w / .28))
    for i in range(boards):
        (x0, z0), (x1, z1) = line((i + .04) / boards), line((i + .96) / boards)
        shade = p.tone(code)
        t.loft([[(x, y * d * .48, z + v) for y, v in ((-1, -.03), (1, -.03), (1, .05), (-1, .05))] for x, z in ((x0, z0), (x1, z1))], shade, bevel=.01, edge=lit(shade, .2))


def gazebo(p, s):
    """Eight sides, open, with a railing and a pointed roof."""
    t, c, r, h, n = p.piece('Gazebo'), s.colors, s.w / 2 * .9, s.h, 8
    wood, roof = c['wood'], c['roof']
    t.lathe([(r * 1.05, 0), (r * 1.05, .05 * h), (r, .055 * h)], [dim(c['stone'], .1), c['stone']], seg=n)
    for k in range(5):                        # the floor in rings of boards
        a, b = r * .96 * k / 5, r * .96 * (k + 1) / 5
        for i in range(n):
            u, v = TAU * (i + .5) / n, TAU * (i + 1.5) / n
            t.shell([(q * math.cos(w), q * math.sin(w), z) for z in (.04 * h, .068 * h) for q, w in ((max(a, .02) + .01, u), (b - .01, u), (b - .01, v), (max(a, .02) + .01, v))],
                    [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], p.tone(lit(wood, .1), .07))
    top = .62 * h
    ring = [(math.cos(TAU * (i + .5) / n) * r * .9, math.sin(TAU * (i + .5) / n) * r * .9) for i in range(n)]
    for i, (x, y) in enumerate(ring):
        turn = math.degrees(TAU * (i + .5) / n)
        t.box(.12, .12, top - .05 * h, (x, y, .05 * h), wood, (0, 0, turn), edge=lit(wood, .22))
        u, v = ring[(i + 1) % n]
        mid, long, way = Vector(((x + u) / 2, (y + v) / 2, 0)), math.hypot(x - u, y - v), math.degrees(math.atan2(v - y, u - x))
        t.box(long + .06, .1, .05 * h, mid + Vector((0, 0, top - .05 * h)), lit(wood, .08), (0, 0, way), edge=lit(wood, .28))
        for z in (.1, .27) if i != 5 else ():  # the way in stays open
            t.box(long, .05, .03 * h, mid + Vector((0, 0, z * h)), lit(wood, .12), (0, 0, way), 0)
        for k in range(5) if i != 5 else ():
            q = Vector((x, y, 0)).lerp(Vector((u, v, 0)), (k + .5) / 5)
            t.box(.035, .035, .2 * h, (q.x, q.y, .09 * h), lit(wood, .2), (0, 0, way), 0)
        for (a, b), (d, e) in (((x, y), (u, v)), ((u, v), (x, y))):
            q = Vector((a, b, 0)).lerp(Vector((d, e, 0)), .2)
            t.tube([(a, b, top - .15 * h), (q.x, q.y, top - .03 * h)], .03, dim(wood, .08), 5)
    for k, (z0, q0, z1, q1) in enumerate(((.6, 1.12, .74, .74), (.73, .8, .86, .4), (.85, .46, .97, .03))):
        rings = [[(q * r * math.cos(TAU * (i + .5) / n), q * r * math.sin(TAU * (i + .5) / n), z * h) for i in range(n)] for q, z in ((q0 * .9, z0 + .01), (q0, z0), (q0, z0 + .018), (q1, z1))]
        shade = lit(roof, .07 * k)
        t.loft(rings, lambda b, i, q=shade: dim(q, .3) if b < 0 or i < 0 else q if i % 2 else lit(q, .1))
    t.lathe([(.05 * r, .95 * h), (.03 * r, .975 * h), (.05 * r, .985 * h), (0, h)], c['trim'], seg=8)


def tent(p, s):
    t, c, w, d, h = p.piece('Tent'), s.colors, s.w, s.d, s.h
    cloth, stripe, wood = c['cloth'], c['stripe'], c['wood']
    n = 6
    for x in (-1, 1):                         # two walls in strips, thick enough to be closed
        for i in range(n):
            y0, y1 = d * (i / n - .5) + .002, d * ((i + 1) / n - .5) - .002
            line = [(x * w / 2, 0), (x * w * .3, h * .42), (x * w * .012, h * .94)]
            t.loft([[(a, y0, z), (a, y1, z), (a - x * .05, y1, z - .02 if z else z), (a - x * .05, y0, z - .02 if z else z)] for a, z in line], cloth if i % 2 else stripe)
        flap = [(x * w * .46, -d / 2 - .01, 0), (x * w * .28, -d / 2 - .02, h * .42), (x * w * .02, -d / 2 - .01, h * .9)]
        t.loft([[(a, b, z), (a, b + .03, z), (a * .72 if z < h * .8 else a * .5, b - (.12 if z < h * .8 else 0) * w + .03, z), (a * .72 if z < h * .8 else a * .5, b - (.12 if z < h * .8 else 0) * w, z)] for a, b, z in flap], lit(cloth, .1))
    t.shell([(-w * .47, d * .48, 0), (w * .47, d * .48, 0), (0, d * .48, h * .92), (-w * .47, d * .5, 0), (w * .47, d * .5, 0), (0, d * .5, h * .92)],
            [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], dim(cloth, .1))
    t.tube([(0, -d * .56, h * .94), (0, d * .56, h * .94)], .03, wood, 6)
    for y in (-1, 1):
        t.tube([(0, y * d * .515, 0), (0, y * d * .515, h)], .035, wood, 6)
        for x in (-1, 1):
            t.tube([(x * .02, y * d * .52, h * .93), (x * w * .5, y * d * .74, .06)], .009, 'e9dcc0', 4)
            t.lathe([(.028, 0), (.034, .12), (0, .15)], dim(wood, .1), (x * w * .5, y * d * .74, 0), 6)
    t.box(w * .5, d * .75, .1, (-w * .12, d * .05, 0), c['trim'], bevel=.03, edge=lit(c['trim'], .25))
    t.box(w * .3, .3, .16, (-w * .12, d * .3, .06), 'f2ead8', bevel=.04)


def windmill(p, s):
    t, c, w, h = p.piece('Windmill'), s.colors, s.w, s.h
    r, hub = .235 * w, .66 * h
    n = 10
    footing_h = .14 * h
    masonry(p, t, r * 1.1, .3 * r, 0, footing_h, 3, 12, c['stone'])
    t.lathe([(r * 1.02, footing_h * .3), (r * .98, footing_h), (r * .84, .4 * h), (r * .7, .74 * h)], lambda k, i: c['walls'] if i % 2 or i < 0 else dim(c['walls'], .07), seg=n)
    for z, k in ((.4 * h, .84), (.74 * h, .7)):
        t.lathe([(r * (k + .02), z - .02 * h), (r * (k + .07), z - .015 * h), (r * (k + .07), z + .015 * h), (r * (k + .02), z + .02 * h)], c['beams'], seg=n)
    t.lathe([(r * .86, .745 * h), (r * .9, .77 * h), (r * .62, .87 * h), (r * .22, .95 * h), (0, .985 * h)], lambda k, i: [dim(c['roof'], .2), c['roof'], lit(c['roof'], .1), lit(c['roof'], .18)][k] if i % 2 else [dim(c['roof'], .2), lit(c['roof'], .07), c['roof'], lit(c['roof'], .1)][k], seg=n)
    t.lathe([(.03 * r + .03, 0), (.03, .06 * h)], c['beams'], (0, 0, .96 * h), 6)
    door(p, t, (0, -r * 1.12, 0), .9, 1.75, c['door'], c['beams'], c['trim'], c['stone']).motion = ('open', 'Z', -100)
    for a, z in ((-90, .47), (0, .3), (90, .47), (180, .3)):
        q, far = math.radians(a), r * (.98 - .28 * (z - .14) / .6) * .98
        window(t, (math.cos(q) * far, math.sin(q) * far, z * h), .4, .55, a + 90, c['beams'], c['windows'])
    front = -r * .72
    t.lathe([(.16, 0), (.13, .5)], c['beams'], (0, front, hub), 8, (90, 0, 0))
    g = p.piece('Sails', (0, front - .5, hub))
    g.motion = ('spin', 'Y', 360)
    g.lathe([(.24, 0), (.24, .2), (.1, .34)], lit(c['beams'], .1), (0, front - .38, hub), 8, (90, 0, 0))
    long = w * .5
    for k in range(4):
        spin = Matrix.Translation((0, front - .5, hub)) @ Matrix.Rotation(math.pi / 2 * k + .35, 4, 'Y')
        lean = (0, math.degrees(math.pi / 2 * k + .35), 0)
        g.box(.13, .1, long, spin @ Vector((0, 0, 0)), c['beams'], lean, edge=lit(c['beams'], .2))
        wide, low = .17 * w, .26 * long
        g.box(wide, .04, long * .72, spin @ Vector((wide / 2 + .04, .01, low)), c['sails'], lean, 0)
        for i in range(6):
            g.box(wide + .1, .07, .05, spin @ Vector((wide / 2 + .02, -.01, low + long * .7 * i / 5)), dim(c['beams'], .05), lean, 0)
        g.box(.05, .08, long * .74, spin @ Vector((wide + .05, -.01, low - .01)), c['beams'], lean, 0)


def clocktower(p, s):
    t, c, w, h = p.piece('Clock tower'), s.colors, s.w, s.h
    a, body = w * .74, .62 * h
    footing(p, t, a + .3, a + .3, .1 * h, c['stone'], 2)
    t.box(a, a, body, (0, 0, .02), c['walls'], bevel=0)
    for x in (-1, 1):
        for y in (-1, 1):
            for i in range(9):
                shade = p.tone(c['stone'])
                t.box(.3 if i % 2 else .4, .3 if i % 2 else .4, body / 9 * .96, (x * (a / 2 - .08), y * (a / 2 - .08), .02 + body * i / 9), shade, bevel=0)
    t.box(a * 1.2, a * 1.2, .03 * h, (0, 0, body), c['stone'], edge=lit(c['stone'], .2))
    head = .2 * h
    t.box(a * 1.08, a * 1.08, head, (0, 0, body + .03 * h), c['walls'], bevel=.04)
    t.box(a * 1.24, a * 1.24, .025 * h, (0, 0, body + head + .03 * h), c['beams'], edge=lit(c['beams'], .2))
    r, z = min(a * .4, head * .42), body + .03 * h + head / 2
    for k in range(4):
        spin = Matrix.Rotation(math.pi / 2 * k, 4, 'Z')
        turn, out = 90 * k, -a * .54
        t.shell([spin @ Vector((r * 1.18 * math.cos(TAU * i / 16), out + y, z + r * 1.18 * math.sin(TAU * i / 16))) for y in (.02, -.09) for i in range(16)],
                [tuple(range(16)), tuple(range(16, 32))] + [(i, (i + 1) % 16, 16 + (i + 1) % 16, 16 + i) for i in range(16)], c['trim'], bevel=.02, edge=lit(c['trim'], .3))
        t.shell([spin @ Vector((r * math.cos(TAU * i / 16), out + y, z + r * math.sin(TAU * i / 16))) for y in (0, -.11) for i in range(16)],
                [tuple(range(16)), tuple(range(16, 32))] + [(i, (i + 1) % 16, 16 + (i + 1) % 16, 16 + i) for i in range(16)], 'fbf4dc')
        for i in range(12):
            b = TAU * i / 12
            t.box(r * .06, .03, r * (.2 if i % 3 == 0 else .12), spin @ Vector((math.sin(b) * r * .75, out - .11, z + math.cos(b) * r * .75)), '2f2a3a', (0, math.degrees(b), turn), 0)
        for b, long, wide in ((-60, .5, .09), (60, .72, .06)):
            t.box(r * wide, .025, r * long, spin @ Vector((0, out - .125 - wide * .2, z)), '2f2a3a', (0, b, turn), 0)
        t.lathe([(r * .1, 0), (r * .1, .05)], c['trim'], spin @ Vector((0, out - .1, z)), 8, (90, 0, turn))
        if k:
            for q in (.28, .62):
                window(t, spin @ Vector((0, -a / 2, body * q)), .42, .8, turn, c['stone'], c['windows'])
    door(p, t, (0, -a / 2 - .06, .02), 1, 2, c['door'], c['beams'], c['trim'], c['stone']).motion = ('open', 'Z', -100)
    window(t, (0, -a / 2, body * .62), .42, .8, 0, c['stone'], c['windows'])
    top = body + head + .055 * h
    t.loft([[(x * a * k, y * a * k, top + (h - top) * q) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for k, q in ((.68, 0), (.4, .34), (.2, .7))] + [[(0, 0, h)]],
           lambda k, i: [dim(c['roof'], .1), c['roof'], lit(c['roof'], .12)][k] if i % 2 else [c['roof'], lit(c['roof'], .08), lit(c['roof'], .2)][k])


def arch(p, s):
    t, code, w, d, h = p.piece('Archway'), s.colors['stone'], s.w, s.d, s.h
    leg = .2 * w
    r = w / 2 - leg
    spring = h * .93 - (r + leg * .95)
    for x in (-1, 1):
        t.box(leg * 1.3, d * 1.18, .08 * h, (x * (w - leg) / 2, 0, 0), dim(code, .1), edge=lit(code, .16))
        rows = max(3, round((spring - .08 * h) / .42))
        for i in range(rows):
            shade, z = p.tone(code), .08 * h + (spring - .08 * h) * i / rows
            tall = (spring - .08 * h) / rows * .965
            if i % 2:
                t.box(leg, d, tall, (x * (w - leg) / 2, 0, z), shade, bevel=.03, edge=lit(shade, .16))
            else:
                for y in (-1, 1):
                    shade = p.tone(code)
                    t.box(leg, d * .485, tall, (x * (w - leg) / 2, y * d / 4, z), shade, bevel=.03, edge=lit(shade, .16))
        t.box(leg * 1.2, d * 1.1, .05 * h, (x * (w - leg) / 2, 0, spring - .01), lit(code, .1), edge=lit(code, .3))
    n, z0 = 9, spring + .04 * h
    for i in range(n):
        a0, a1 = math.pi * (i + .006) / n, math.pi * (i + .994) / n
        shade, big = p.tone(code), leg * (1.18 if i == n // 2 else .92)
        points = [(q * math.cos(a), y, z0 + q * math.sin(a)) for y in (-d / 2 * (1.12 if i == n // 2 else 1), d / 2 * (1.12 if i == n // 2 else 1)) for q, a in ((r, a0), (r + big, a0), (r + big, a1), (r, a1))]
        t.shell(points, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], lit(shade, .12) if i == n // 2 else shade, bevel=.03, edge=lit(shade, .2))
    if s.moss:
        for i in range(12):
            a = math.pi * p.rng.uniform(.1, .9)
            t.blob((.4, d * .5, .22), ((r + leg * .9) * math.cos(a), p.rng.uniform(-.25, .25) * d, z0 + (r + leg * .9) * math.sin(a)), leafy(s.colors['moss'], 0, h), 1, .1)


def orb(p, s):
    """A ball of light or crystal in a claw of metal, or alone."""
    t, code, h = p.piece('Orb', (0, 0, s.h * (.64 if s.kind == 'stand' else .5))), s.colors['stone'], s.h
    if s.kind == 'plain':                     # the ball alone, with a brighter heart that shows in some of the facets
        t.blob((s.w, s.w, h), (0, 0, h / 2), lambda f: (code, lit(code, .16), dim(code, .1), lit(code, .3))[int(abs(f.normal.x * 5 + f.normal.z * 7)) % 4], 2, 0, 0)
        return
    if s.kind == 'floating':
        r, z = s.w * .33, h / 2
        shades = [code, lit(code, .22), dim(code, .12), lit(code, .4)]
        t.blob((r * 2, r * 2, r * 2), (0, 0, z), lambda f: shades[int(abs(f.normal.x * 5 + f.normal.z * 7)) % 4], 2, .0, 0)
        for turn in ((20, 0, 0), (-65, 25, 0)):
            t.ring(s.w * .335, .022 * s.w, (0, 0, z), s.colors['metal'], turn, 24, 6)
        q = p.piece('Shards', (0, 0, z))
        p.free = ('Shards',)
        q.motion = ('spin', 'Z', 360)
        for i in range(5):
            a = TAU * i / 5
            at = (math.cos(a) * s.w * .45, math.sin(a) * s.w * .45, z + math.sin(i * 2.2) * .1 * h)
            q.loft([[(0, 0, -.13 * h)], [(.035 * s.w * math.cos(TAU * j / 5), .035 * s.w * math.sin(TAU * j / 5), 0) for j in range(5)], [(0, 0, .15 * h)]], lit(code, .3) if i % 2 else code, at, (0, 14, 0))
        return
    r, z, metal = .33 * h, .64 * h, s.colors['metal']
    shades = [code, lit(code, .22), dim(code, .12), lit(code, .4)]
    t.blob((r * 2, r * 2, r * 2), (0, 0, z), lambda f: shades[int(abs(f.normal.x * 5 + f.normal.z * 7)) % 4], 2, 0, 0)
    t.lathe([(r * .9, 0), (r * .92, .05 * h), (r * .7, .09 * h), (r * .42, .16 * h), (r * .5, .3 * h), (r * .74, .37 * h)], [metal, lit(metal, .25), metal, dim(metal, .1), metal], seg=10)
    for i in range(4):
        a = TAU * (i + .5) / 4
        cs, sn = math.cos(a), math.sin(a)
        t.tube([(cs * r * .6, sn * r * .6, .32 * h), (cs * r * 1.1, sn * r * 1.1, .5 * h), (cs * r * 1.04, sn * r * 1.04, .72 * h), (cs * r * .7, sn * r * .7, .87 * h)], [.05 * r * 2, .05 * r * 2, .08 * r, 0], metal, 6)


def pedestal(p, s, t=None, h=None):
    t, code, h, w = t or p.piece('Pedestal'), s.colors['stone'], h or s.h, s.w
    seg = 8
    t.lathe([(w * .5, 0), (w * .5, .12 * h), (w * .42, .18 * h), (w * .36, .24 * h), (w * .34, .74 * h), (w * .44, .84 * h), (w * .48, .88 * h), (w * .48, h), (w * .44, h)],
            lambda k, i: code if i < 0 else [dim(code, .06), lit(code, .2), code, code if i % 2 else dim(code, .08), dim(code, .1), lit(code, .1), code, lit(code, .25)][k], seg=seg)
    if s.kind == 'sundial':
        dial = s.colors['trim']
        t.lathe([(w * .4, h * .99), (w * .42, h * 1.02), (w * .38, h * 1.04)], [dial, lit(dial, .3)], seg=16)
        t.plate([(-w * .22, h * 1.03), (w * .2, h * 1.03), (w * .2, h * 1.3)], .03 * w, (0, 0, 0), lit(dial, .15), (0, 0, 90))
        for i in range(12):
            a = TAU * i / 12
            t.box(w * .07, w * .02, h * .012, (math.cos(a) * w * .32, math.sin(a) * w * .32, h * 1.036), dim(dial, .45), (0, 0, math.degrees(a)), 0)


MARKS = (((0, 0, 0, 1), (0, 1, .55, .72), (.55, .72, 0, .45)), ((-.4, 0, 0, 1), (.4, 0, 0, 1), (-.22, .42, .22, .42)),
         ((0, 0, 0, 1), (-.45, .45, .0, .95), (.45, .45, 0, .95)), ((-.35, 0, .35, 1), (.35, 0, -.35, 1)))


def signs(t, x, z, size, wide, deep, thick, code, which, y=0):
    """One glowing sign of straight strokes, sunk into what is there. deep: how far it goes through, thick: of the stroke."""
    for q, (x0, z0, x1, z1) in enumerate(MARKS[which % len(MARKS)]):
        a, b = Vector((x + x0 * wide, 0, z + z0 * size)), Vector((x + x1 * wide, 0, z + z1 * size))
        lean = math.degrees(math.atan2((b - a).x, (b - a).z))
        t.box(thick, deep * (1 + .08 * q), (b - a).length + .7 * thick, Vector((a.x, y, a.z)), code, (0, lean, 0), 0)


def rune(p, s):
    """A standing stone with glowing signs. The signs are on both faces."""
    t, rng, code, glow = p.piece('Rune stone', (0, 0, 0)), p.rng, s.colors['stone'], s.colors['runes']
    w, d, h = s.w, s.d, s.h
    outline = [(-.42, .02), (.4, 0), (.5, .3), (.47, .66), (.32, .9), (.04, 1), (-.27, .93), (-.46, .7), (-.5, .33)]
    outline = [(x * w * rng.uniform(.96, 1.03), z * h) for x, z in outline]
    t.loft([[(x * k, y * d / 2, (z - h / 2) * k + h / 2) for x, z in outline] for k, y in ((.84, -1), (1, -.62), (1, .62), (.84, 1))],
           lambda k, i: code if i < 0 else (lit(code, .14) if k == 0 else dim(code, .1 + .1 * (i % 2)) if k == 1 else dim(code, .06)))
    size = .2 * h
    for y in (-1, 1):
        for k in range(3):
            signs(t, 0, .14 * h + k * .255 * h, size, w * .42, .08 * d, .055 * w, glow, k + (y > 0), y * d * .5)
    if s.moss:
        for i in range(6):
            t.blob((.24 * w, d * .5, .07 * h), (rng.uniform(-.4, .4) * w, rng.uniform(-.2, .2) * d, .02 * h), leafy(s.colors['moss'], 0, .1 * h), 1, .1)


def sign(p, s):
    t, wood = p.piece('Sign'), s.colors['wood']
    w, h = s.w, s.h
    if s.kind == 'notice':                    # two posts, a small roof, papers pinned to the boards
        for x in (-1, 1):
            t.box(.1, .1, h * .93, (x * w * .44, 0, 0), dim(wood, .12), edge=lit(wood, .15))
        for i in range(4):
            c = p.tone(wood)
            t.box(w * .86, .05, h * .115, (0, 0, h * (.36 + .12 * i)), c, edge=lit(c, .2))
        for z in (.34, .84):
            t.box(w * .92, .08, h * .035, (0, 0, h * z), dim(wood, .15), edge=lit(wood, .1))
        for y in (-1, 1):
            t.box(w * 1.12, .25, .035, (0, y * .095, h * .915), 'b8513a' if y < 0 else dim('b8513a', .12), (-28 * y, 0, 0), edge=lit('b8513a', .2))
        for x, z, a, b, turn, c in ((-.29, .6, .19, .2, 4, 'f7efd8'), (-.03, .56, .2, .25, -3, 'fbf6e6'), (.25, .64, .2, .15, 6, 'f3dfae'), (.24, .43, .22, .16, -5, 'f7efd8'), (-.27, .42, .17, .13, -7, 'e9c9a0')):
            t.box(a * w, .012, b * h * .9, (x * w, -.03, z * h - .02 * h), c, (0, turn, 0), 0)
            t.lathe([(.016, 0), (0, .016)], 'c83a32', (x * w, -.036, (z + b * .78) * h - .02 * h), 6, (90, 0, 0))
            for k in range(3):
                t.box(a * w * .66, .006, .012 * h, (x * w, -.038, (z + b * (.2 + .17 * k)) * h - .02 * h), '8d7f6c', (0, turn, 0), 0)
        return
    t.tube([(0, 0, 0), (0, 0, h * .5), (.01, 0, h)], [.055, .05, .046], dim(wood, .1), 8)
    for k, (z, side) in enumerate(((.8, 1), (.58, -1)) if s.kind == 'arrows' else ((.72, 0),)):
        c, tall = p.tone(lit(wood, .1)), .16 * h
        if side:
            line = [(-.32, 0), (.38, 0), (.56, .5), (.38, 1), (-.32, 1), (-.24, .5)]
            t.plate([(side * x * w * .9, z * h + q * tall) for x, q in line], .05, (0, -.06, 0), c, (0, 0, -6 * side), edge=lit(c, .22))
        else:
            for i in range(2):
                c = p.tone(lit(wood, .1))
                t.box(w, .05, tall * .85, (0, -.06, z * h + tall * .88 * i), c, edge=lit(c, .22))
            for x in (-1, 1):
                t.box(.07 * w, .04, tall * 1.9, (x * w * .36, -.09, z * h - .02 * h), dim(wood, .15))


def cart(p, s):
    t, c, w, d, h = p.piece('Cart'), s.colors, s.w, s.d, s.h
    wood, floor = c['wood'], .42 * h
    long = w * .66
    x0 = w * .14
    for i in range(4):
        shade = p.tone(wood)
        t.box(long, d * .78 / 4 * .97, .06, (x0, d * .78 * ((i + .5) / 4 - .5), floor), shade, edge=lit(shade, .2))
    for y in (-1, 1):
        planks(p, t, long, .3 * h, .045, (x0, y * d * .39, floor + .03), wood, 2)
        for x in (-1, 0, 1):
            t.box(.07, .09, .38 * h, (x0 + x * long * .46, y * d * .39, floor - .02), dim(wood, .12), edge=lit(wood, .15))
        t.tube([(x0 + long * .3, y * d * .3, floor - .02), (x0 - long * .45, y * d * .3, floor - .01), (-w * .5, y * d * .3, floor * 1.02)], [.045, .045, .035], dim(wood, .08), 7)
    for x in (-1, 1):
        planks(p, t, d * .78, .28 * h, .045, (x0 + x * long * .47, 0, floor + .03), wood, 2, turn=(0, 0, 90))
    r = .3 * h
    t.lathe([(.04, -d * .47), (.04, d * .47)], c['trim'], (x0, 0, r), 8, (90, 0, 0))
    t.box(.16, d * .6, floor - r + .02, (x0, 0, r - .01), dim(wood, .15))
    for y in (-1, 1):
        t.ring(r * .86, .055, (x0, y * d * .45, r), lit(wood, .06), (90, 0, 0), 14, 4, .05)
        t.ring(r * .95, .02, (x0, y * d * .45, r), c['trim'], (90, 0, 0), 14, 4, .055)
        t.lathe([(.09, -.08), (.09, .08)], c['trim'], (x0, y * d * .45, r), 8, (90, 0, 0))
        for i in range(4):
            t.box(.05, .045, r * 1.75, Vector((x0, y * d * .45, r)) - Matrix.Rotation(math.pi * i / 4, 3, 'Y') @ Vector((0, 0, r * .875)), wood, (0, 45 * i, 0), 0)
    t.box(.06, .06, floor, (-w * .3, 0, 0), dim(wood, .1))
    t.box(.08, d * .66, .06, (-w * .3, 0, floor - .07), dim(wood, .1))
    if s.load == 'hay':
        for i in range(7):
            t.blob((long * .5, d * .5, .3 * h), (x0 + long * p.rng.uniform(-.24, .24), d * p.rng.uniform(-.13, .13), floor + .27 * h + .05 * h * (i % 3)), leafy('e3b94f', floor, h), 2, .1)
    elif s.load:
        goods(p, t, (x0, 0, floor + .1 * h), long * .86, d * .66, {'apples': 'd9412e', 'pumpkins': 'e88427'}.get(s.load, 'd9412e'))


def campfire(p, s):
    t, c, w = p.piece('Campfire'), s.colors, s.w
    for i in range(9):
        a = TAU * i / 9
        stone(t, p.rng, (.24 * w, .2 * w, .2 * w), (math.cos(a) * .4 * w, math.sin(a) * .4 * w, 0), p.tone(c['stone']), None, 16)
    t.lathe([(.32 * w, 0), (.3 * w, .03 * w), (0, .05 * w)], '3a2f30', seg=10)
    for i in range(5):
        a = TAU * i / 5 + .3
        cs, sn = math.cos(a), math.sin(a)
        t.tube([(cs * .32 * w, sn * .32 * w, .06 * w), (cs * .03 * w, sn * .03 * w, .3 * w)], [.055 * w, .045 * w], [p.tone(c['wood'])], 7)
    f = s.colors['flame']
    flame(p.piece('Flame', (0, 0, .08 * w)), (0, 0, .07 * w), .52 * w, s.h * .92, (f, mix(f, 'ffd23ee', .6)[:6] + 'e', mix(f, 'fff3b0e', .85)[:6] + 'e'), 0)


def mushroom(p, s):
    t, c, rng = p.piece('Mushroom'), s.colors, p.rng
    spots = [(0, 0, 1)] if s.kind == 'single' else [(-.12, .05, 1), (.3, -.08, .62), (-.34, -.2, .46)]
    k = 1 if s.kind == 'single' else .72
    for x, y, f in spots:
        w, h = s.w * k * f, s.h * f
        at, n = Vector((x * s.w, y * s.d, 0)), 12
        t.lathe([(w * .2, 0), (w * .16, .12 * h), (w * .12, .4 * h), (w * .15, .62 * h)], [dim(c['stem'], .12), c['stem'], lit(c['stem'], .1)], at, 8)
        t.lathe([(w * .12, .6 * h), (w * .44, .53 * h), (w * .5, .57 * h), (w * .47, .7 * h), (w * .33, .88 * h), (w * .14, .98 * h), (0, h)],
                [dim(c['stem'], .1), c['cap'], c['cap'], lit(c['cap'], .08), lit(c['cap'], .16), lit(c['cap'], .22)], at, n)
        for i in range(8):
            a, lift = i * 2.4, (.2, .5, .72, .9)[i % 4]
            far = w * (.49, .405, .3, .13)[i % 4]
            z = h * (.64, .8, .9, .975)[i % 4]
            size = w * rng.uniform(.09, .15)
            t.blob((size, size, size * .7), at + Vector((math.cos(a) * far, math.sin(a) * far, z)), c['spots'], 1, 0, 0)
            assert lift


def staff(p, s):
    t, c, h, w = p.piece('Staff', (0, 0, .45 * s.h)), s.colors, s.h, s.w
    r = .017 * h
    t.tube([(0, 0, 0), (.004 * h, 0, .3 * h), (-.004 * h, 0, .6 * h), (0, 0, .8 * h)], [r * .8, r, r, r * 1.2], [dim(c['handle'], .15), c['handle'], lit(c['handle'], .08)], 8)
    wrapped(t, r * 1.25, .4 * h, .54 * h, c['grip'], 6)
    t.lathe([(r * 1.2, .76 * h), (r * 2, .78 * h), (r * 1.7, .81 * h), (r * 1.1, .83 * h)], [c['trim'], lit(c['trim'], .25), c['trim']], seg=8)
    for i in range(3):
        a = TAU * (i + .25) / 3
        cs, sn = math.cos(a), math.sin(a)
        t.tube([(cs * r, sn * r, .79 * h), (cs * w * .42, sn * w * .42, .85 * h), (cs * w * .42, sn * w * .42, .92 * h), (cs * w * .2, sn * w * .2, .985 * h)], [r * .7, r * .7, r * .55, 0], c['trim'], 6)
    k = w * .3
    shades = [c['stone'], lit(c['stone'], .3), dim(c['stone'], .12)]
    t.loft([[(0, 0, .81 * h)], *[[(q * k * math.cos(TAU * i / 6), q * k * math.sin(TAU * i / 6), z * h) for i in range(6)] for q, z in ((.9, .86), (1, .905))], [(0, 0, h)]], lambda b, i: shades[(b + i) % 3])


def statue(p, s):
    """A hero in stone on a block."""
    t, c, h, w = p.piece('Statue'), s.colors, s.h, s.w
    code = c['stone']
    foot = .3 * h
    t.box(w, w, foot * .22, (0, 0, 0), dim(code, .1), edge=lit(code, .15))
    t.box(w * .78, w * .78, foot * .64, (0, 0, foot * .2), code, edge=lit(code, .2))
    t.box(w * .9, w * .9, foot * .18, (0, 0, foot * .82), lit(code, .08), edge=lit(code, .3))
    t.box(w * .5, .05, foot * .3, (0, -w * .4, foot * .36), c['trim'], edge=lit(c['trim'], .3))
    b, u = mix(code, c['trim'][:6], .12), (h - foot) / 7.4
    z = foot
    for x in (-1, 1):
        t.loft([[(x * u * .5 + i * a * u, -.1 * u + j * d0 * u, z + q * u) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for a, d0, q in ((.36, .5, 0), (.34, .42, .4), (.32, .34, 1.2), (.4, .42, 2.9))], b, bevel=.05 * u)
    t.loft([[(i * a * u, j * d0 * u, z + q * u) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for a, d0, q in ((1.05, .62, 2.3), (.82, .55, 3.2), (1.2, .7, 4.7), (.6, .42, 5.2))], [dim(b, .08), b, lit(b, .06)], bevel=.08 * u)
    t.blob((1.2 * u, 1.25 * u, 1.45 * u), (0, -.05 * u, z + 5.72 * u), b, 2, 0, .1)
    t.lathe([(.68 * u, 0), (.7 * u, .3 * u), (.5 * u, .75 * u), (0, .95 * u)], dim(b, .14), (0, 0, z + 5.88 * u), 8)
    for x in (-1, 1):
        t.blob((.95 * u, .95 * u, .8 * u), (x * 1.15 * u, 0, z + 4.55 * u), dim(b, .1), 1, 0, .2)
        t.tube([(x * 1.15 * u, 0, z + 4.4 * u), (x * 1.35 * u, -.2 * u, z + 3.4 * u), (x * .32 * u, -1.05 * u, z + 3.15 * u)], [.34 * u, .3 * u, .24 * u], b, 6)
    t.loft([[(i * a * u, .5 * u + q2 * u + j * .1 * u, z + q * u) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for a, q2, q in ((1.35, .7, .15), (1.15, .35, 2.4), (.95, .1, 4.9))], dim(b, .16))
    t.box(.36 * u, .14 * u, 3 * u, (0, -1.15 * u, z + .1 * u), lit(b, .12), bevel=.04 * u)
    t.box(1.3 * u, .22 * u, .24 * u, (0, -1.15 * u, z + 3 * u), c['trim'])
    t.tube([(0, -1.15 * u, z + 3.1 * u), (0, -1.15 * u, z + 3.95 * u)], .12 * u, dim(b, .2), 6)


def chair(p, s):
    t, c, w, d, h = p.piece('Throne' if s.kind == 'throne' else 'Chair'), s.colors, s.w, s.d, s.h
    wood, cloth, trim = c['wood'], c['cloth'], c['trim']
    seat = (.3 if s.kind == 'throne' else .47) * h
    if s.kind == 'chair':
        for x in (-1, 1):
            t.box(.1 * w, .1 * d, seat, (x * w * .42, -d * .42, 0), wood, edge=lit(wood, .2))
            t.box(.1 * w, .1 * d, h, (x * w * .42, d * .42, 0), wood, edge=lit(wood, .2))
        t.box(w, d, .06 * h, (0, 0, seat), lit(wood, .08), edge=lit(wood, .3))
        for z in (.66, .85):
            t.box(w * .8, .06 * d, .1 * h, (0, d * .42, z * h), p.tone(wood), edge=lit(wood, .2))
        for y in (-1, 1):
            t.box(w * .8, .06 * d, .05 * h, (0, y * d * .42, .2 * h), dim(wood, .1))
        return
    t.box(w * 1.1, d * 1.15, .07 * h, (0, 0, 0), dim(wood, .2), edge=trim)
    t.box(w * .8, d * .8, seat - .06 * h, (0, .01 * d, .06 * h), wood, edge=lit(wood, .2))
    t.box(w * .68, d * .74, .06 * h, (0, -.06 * d, seat - .01 * h), cloth, bevel=.02 * h, edge=lit(cloth, .2))
    back = [(-.42, 0), (.42, 0), (.45, .5), (.36, .82), (.16, .88), (0, 1), (-.16, .88), (-.36, .82), (-.45, .5)]
    t.plate([(x * w, seat * .5 + z * (h - seat * .5 - .05 * h)) for x, z in back], .16 * d, (0, d * .38, 0), wood, edge=trim)
    t.plate([(x * w * .7, seat + .06 * h + z * (h - seat) * .72) for x, z in back], .06 * d, (0, d * .29, 0), cloth, edge=lit(cloth, .2))
    for x in (-1, 1):
        t.box(.16 * w, d * .78, .05 * h, (x * w * .42, -.04 * d, seat + .17 * h), wood, edge=trim)
        t.box(.14 * w, .14 * d, seat + .18 * h, (x * w * .42, -d * .36, 0), wood, edge=trim)
        t.blob((.17 * w, .17 * w, .17 * w), (x * w * .42, -d * .4, seat + .25 * h), trim, 1, 0, 0)
        t.lathe([(.05 * w, 0), (.075 * w, .02 * h), (.03 * w, .05 * h), (0, .1 * h)], trim, (x * w * .4, d * .38, seat * .5 + .8 * (h - seat * .5 - .05 * h)), 6)
    t.lathe([(.07 * w, 0), (.05 * w, .03 * d), (0, .05 * d)], c['gem'], (0, d * .3, h * .85), 8, (90, 0, 0))


def cauldron(p, s):
    t, c, r, h = p.piece('Cauldron'), s.colors, s.w / 2, s.h
    iron, brew = c['metal'], c['liquid']
    for i in range(3):
        a = TAU * (i + .25) / 3
        t.tube([(math.cos(a) * r * .55, math.sin(a) * r * .55, .24 * h), (math.cos(a) * r * .72, math.sin(a) * r * .72, 0)], [.13 * r, .09 * r], dim(iron, .1), 6)
    t.lathe([(.35 * r, .13 * h), (.8 * r, .24 * h), (.98 * r, .46 * h), (.92 * r, .7 * h), (.76 * r, .82 * h), (.9 * r, .9 * h), (.9 * r, .97 * h), (.7 * r, .97 * h), (.66 * r, .8 * h)],
            lambda k, i: dim(iron, .3) if i < 0 else [dim(iron, .15), iron, lit(iron, .08), iron, dim(iron, .1), lit(iron, .18), lit(iron, .28), dim(iron, .2)][k], seg=14)
    t.lathe([(.7 * r, .78 * h), (.71 * r, .88 * h), (0, .9 * h)], lambda k, i: brew if i % 3 else lit(brew, .25), seg=14)
    for x, y, k in ((.3, -.2, .2), (-.25, .1, .26), (.05, .35, .15), (-.1, -.38, .13)):
        t.blob((k * r, k * r, k * r), (x * r, y * r, .9 * h), lit(brew, .35), 1, 0, 0)
    for x in (-1, 1):
        t.ring(.17 * r, .035 * r, (x * .98 * r, 0, .62 * h), lit(iron, .15), (90, 0, 0), 10, 5)


def book(p, s):
    c, w, d, h = s.colors, s.w, s.d, s.h
    cover, trim, page = c['cover'], c['trim'], c['pages']
    t = p.piece('Book')
    if s.kind == 'open':
        for x in (-1, 1):
            t.box(w * .5, d, .16 * h, (x * w * .25, 0, 0), cover, (0, 0, 0), edge=lit(cover, .25))
            t.loft([[(x * w * u, y * d * .46, .14 * h + z * h * .86) for y, z in ((-1, 0), (1, 0), (1, k), (-1, k))] for u, k in ((.005, .55), (.08, .95), (.2, 1), (.35, .8), (.47, .5))], lambda k, i: page if i == 2 else dim(page, .12))
            for i in range(5):
                t.box(w * .3, d * .025, .03 * h, (x * w * .25, d * (.3 - .14 * i), h * .955), c['ink'], (0, x * 6, 0), 0)
        t.box(.05 * w, d * 1.02, .2 * h, (0, 0, 0), trim, edge=lit(trim, .3))
        return
    t.box(w, d, .14 * h, (0, 0, 0), cover, edge=lit(cover, .25))
    t.box(w * .93, d * .92, .76 * h, (.01 * w, 0, .12 * h), page, bevel=0)
    for i in range(3):
        t.box(w * .935, d * .925, .02 * h, (.01 * w, 0, (.3 + .18 * i) * h), dim(page, .18), bevel=0)
    t.box(.09 * w, d, h * .96, (-w * .47, 0, .02 * h), dim(cover, .1), edge=lit(cover, .2))
    lid = p.piece('Cover', (-w * .47, 0, .87 * h))
    lid.motion = ('open', 'Y', -min(s.degrees, 170))
    lid.box(w, d, .14 * h, (0, 0, .86 * h), cover, edge=lit(cover, .25))
    if s.kind != 'spellbook':
        return
    for x in (-1, 1):
        for y in (-1, 1):
            lid.box(.16 * w, .13 * d, .06 * h, (x * w * .425, y * d * .438, .96 * h), trim, edge=lit(trim, .35))
    lid.lathe([(.17 * w, 0), (.15 * w, .04 * h), (.1 * w, .07 * h)], trim, (0, 0, .97 * h), 8)
    lid.lathe([(.1 * w, 0), (.07 * w, .08 * h), (0, .13 * h)], c['gem'], (0, 0, 1.02 * h), 8)
    t.box(.05 * w, .14 * d, .74 * h, (w * .5, 0, .13 * h), trim, edge=lit(trim, .35))


def boat(p, s):
    t, c, w, d, h = p.piece('Boat'), s.colors, s.w, s.d, s.h
    wood = c['wood']
    steps = 11

    def rib(f, k, grow=0):
        """A point of the hull: f from stern to bow, k from the keel to the rim."""
        beam = d / 2 * (1 - abs((f - .4) / .612) ** 2.4) * (.5 + .5 * k ** .6)
        return w * (f - .5) * (.84 + .16 * k), max(beam + grow, .012 * d), h * ((.02 + .5 * abs(2 * f - 1) ** 2.4 * .5) * (1 - k) + k * (.68 + .32 * abs(2 * f - 1) ** 2.2))
    for k in range(3):
        for y in (-1, 1):
            shade = [dim(wood, .16), wood, c['trim']][k]
            ring = []
            for i in range(steps):
                f = i / (steps - 1)
                (x0, y0, z0), (x1, y1, z1) = rib(f, k / 3), rib(f, (k + 1) / 3 + .01)
                ring.append([(x0, y * y0, z0), (x1, y * y1, z1), (x1, y * max(y1 - .035 * d, .004 * d), z1), (x0, y * max(y0 - .035 * d, .004 * d), z0)])
            t.loft(ring, lambda b, i, q=shade: q if b % 2 else dim(q, .05))
    line = [rib(i / (steps - 1), 0) for i in range(steps)]
    t.loft([[(x, -y, z - .01 * h), (x, y, z - .01 * h), (x, y, z + .05 * h), (x, -y, z + .05 * h)] for x, y, z in line], dim(wood, .22))
    t.tube([(x, 0, z - .01 * h) for x, _, z in line] + [(w * .5, 0, h * 1.02)], .03 * d, dim(wood, .3), 6)
    for f in (.25, .52, .76):
        x, y, z = rib(f, .7)
        t.box(.1 * w, 2 * y, .06 * h, (x, 0, z), p.tone(lit(wood, .15)), edge=lit(wood, .35))
    x, y, z = rib(0, .5)
    t.box(.04 * w, 2 * y * 1.05, .85 * h, (x, 0, .06 * h), wood, edge=lit(wood, .2))
    for y in (-1, 1):
        a, b = Vector((-.02 * w, y * d * .44, .74 * h)), Vector((.2 * w, y * d * .98, .3 * h))
        t.tube([a.lerp(b, -.7), a, b], .018 * d, lit(wood, .3), 6)
        t.tube([b, b.lerp(a, -.12), b.lerp(a, -.42)], [.02 * d, .065 * d, .055 * d], lit(wood, .3), 6, .3)


def drone(p, s):
    """quad: a body with four arms and rotors. dome: a round hovering gadget with an eye."""
    t, c, w, h = p.piece('Drone', (0, 0, s.h / 2)), s.colors, s.w, s.h
    shell, dark, glow = c['body'], c['trim'], c['light']
    if s.kind == 'dome':
        r = w / 2
        t.lathe([(r * .35, .08 * h), (r * .8, .2 * h), (r * .97, .34 * h), (r * .97, .42 * h)], [dim(dark, .15), dark, lit(dark, .15)], seg=16)
        t.lathe([(r, .4 * h), (r, .5 * h)], glow, seg=16)
        t.lathe([(r * .96, .48 * h), (r * .88, .66 * h), (r * .64, .84 * h), (r * .32, .95 * h), (0, .98 * h)], lambda k, i: [shell, lit(shell, .1), lit(shell, .2), lit(shell, .3)][k] if (i + k) % 4 else lit(shell, .06), seg=16)
        t.lathe([(r * .3, 0), (r * .24, .1 * r), (r * .1, .13 * r)], [dark, lit(dark, .2)], (0, -r * .83, .66 * h), 10, (68, 0, 0))
        t.lathe([(r * .19, .08 * r), (r * .13, .16 * r), (0, .19 * r)], glow, (0, -r * .83, .66 * h), 10, (68, 0, 0))
        for i in range(3):
            a = TAU * (i + .25) / 3
            t.lathe([(r * .1, 0), (r * .16, .16 * h)], dark, (math.cos(a) * r * .5, math.sin(a) * r * .5, .02 * h), 8)
            t.lathe([(r * .08, -.01 * h), (r * .08, .04 * h)], glow, (math.cos(a) * r * .5, math.sin(a) * r * .5, .02 * h), 8)
        t.tube([(r * .3, r * .3, .86 * h), (r * .36, r * .36, 1.18 * h)], .025 * r, dark, 5)
        t.blob((.12 * r,) * 3, (r * .36, r * .36, 1.2 * h), glow, 1, 0, 0)
        return
    b = .2 * w
    t.loft([[(x * b * k * .8, y * b * k, z * h) for x, y in ((-1, -.6), (-.6, -1), (.6, -1), (1, -.6), (1, .6), (.6, 1), (-.6, 1), (-1, .6))] for k, z in ((.6, .22), (1, .36), (1, .58), (.62, .78))], [dim(shell, .12), shell, lit(shell, .15)])
    t.lathe([(.4 * b, 0), (.4 * b, .2 * b), (.3 * b, .28 * b)], dark, (0, -b * .9, .46 * h), 10, (90, 0, 0))
    t.lathe([(.28 * b, .22 * b), (0, .36 * b)], glow, (0, -b * .9, .46 * h), 10, (90, 0, 0))
    for i in range(int(s.rotors)):
        a = TAU * (i + .5) / s.rotors - (0 if s.rotors % 2 == 0 else math.pi / 2 + math.pi / s.rotors)
        cs, sn = math.cos(a), math.sin(a)
        far = .38 * w * 1.0
        t.tube([(cs * b * .5, sn * b * .5, .52 * h), (cs * far * .97, sn * far * .97, .62 * h)], [.05 * w, .032 * w], lit(shell, .06), 6)
        t.lathe([(.05 * w, .5 * h), (.055 * w, .56 * h), (.055 * w, .78 * h), (.03 * w, .84 * h)], dark, (cs * far, sn * far, 0), 8)
        t.lathe([(.03 * w, .46 * h), (.045 * w, .52 * h)], glow, (cs * far, sn * far, 0), 8)
        t.ring(.155 * w, .012 * w, (cs * far, sn * far, .8 * h), c['rotors'], seg=16, sides=5)
        for k in range(3):
            q = TAU * k / 3 + i
            t.box(.15 * w, .03 * w, .03 * h, (cs * far + math.cos(q) * .075 * w, sn * far + math.sin(q) * .075 * w, .8 * h), lit(c['rotors'], .35), (10, 0, math.degrees(q)), 0)
        t.tube([(cs * b * .6, sn * b * .6, .3 * h), (cs * b * 1.1, sn * b * 1.1, .03 * h)], .014 * w, dark, 5)


def bell(p, s):
    t, c, r, h = p.piece('Bell', (0, 0, s.h * .94)), s.colors, s.w / 2, s.h
    code = c['metal']
    t.lathe([(r * .82, .06 * h), (r, 0), (r * 1, .05 * h), (r * .74, .22 * h), (r * .6, .5 * h), (r * .5, .68 * h), (r * .28, .79 * h), (r * .1, .82 * h)],
            [dim(code, .35), lit(code, .3), code, lit(code, .12), code, lit(code, .2), lit(code, .3)], seg=14)
    t.ring(r * .69, .022 * h, (0, 0, .3 * h), lit(code, .3), seg=14, sides=5)
    t.ring(.09 * h, .025 * h, (0, 0, .89 * h), dim(code, .1), (90, 0, 0), 10, 6)
    t.tube([(0, 0, .3 * h), (0, 0, .03 * h)], .02 * h, dim(code, .4), 6)
    t.blob((.24 * r,) * 3, (0, 0, .01 * h), dim(code, .3), 1, 0, 0)


def anchor(p, s):
    t, c, w, d, h = p.piece('Anchor', (0, 0, s.h * .93)), s.colors, s.w, s.d, s.h
    code = c['metal']
    t.tube([(0, 0, .06 * h), (0, 0, .5 * h), (0, 0, .86 * h)], [.3 * d + .012 * h, .3 * d, .26 * d], [code, lit(code, .1)], 8)
    t.ring(.06 * h, .015 * h, (0, 0, .93 * h), lit(code, .15), (90, 0, 0), 12, 6)
    t.tube([(-w * .34, 0, .75 * h), (w * .34, 0, .75 * h)], .22 * d, c['wood'], 8)
    for x in (-1, 1):
        t.blob((.5 * d,) * 3, (x * w * .35, 0, .75 * h), lit(c['wood'], .15), 1, 0, 0)
        path = [(0, 0, .07 * h), (x * w * .22, 0, .09 * h), (x * w * .37, 0, .19 * h), (x * w * .45, 0, .34 * h)]
        t.tube(path, [.36 * d, .32 * d, .27 * d, .1 * d], [code, lit(code, .08), lit(code, .16)], 8)
        t.wedge([(x * w * (.45 + a), h * (.36 + b)) for a, b in ((.03, .09), (.05, -.06), (-.02, -.1), (-.12, -.05))], [(x * w * (.44 + a * .5), h * (.345 + b * .5)) for a, b in ((.03, .09), (.05, -.06), (-.02, -.1), (-.12, -.05))], .6 * d, code, lit(code, .3))
    t.lathe([(.34 * d, 0), (0, .06 * h)], lit(code, .1), (0, 0, .06 * h), 8, (180, 0, 0))


def crossbow(p, s):
    """It lies as it is held, pointing to -y."""
    t, c, w, d, h = p.piece('Crossbow', (0, s.d * .2, s.h * .3)), s.colors, s.w, s.d, s.h
    wood, trim = c['wood'], c['trim']
    top = .72 * h
    side = [(-.5, .5), (-.5, .74), (.06, .74), (.2, .66), (.36, .72), (.5, .8), (.5, .3), (.34, .36), (.2, .44), (.0, .42)]
    t.plate([(y * d, z * h) for y, z in side], .1 * w, (0, 0, 0), wood, (0, 0, 90), edge=lit(wood, .22))
    t.box(.028 * w, d * .56, .05 * h, (0, -.2 * d, top), dim(wood, .35), bevel=0)
    limb = [(x * w * u, d * (-.42 + .2 * abs(u * 2) ** 1.8), .62 * h) for x, u in [(1, k / 8 - .5) for k in range(9)]]
    t.tube(limb, [.02 * w + .022 * w * math.sin(math.pi * i / 8) for i in range(9)], lambda k, i: trim if k in (0, 7) else lit(trim, .1), 7)
    t.box(.16 * w, .1 * d, .3 * h, (0, -.42 * d, .5 * h), trim, edge=lit(trim, .3))
    nock = (0, .02 * d, top + .05 * h)
    for x in (0, 8):
        t.tube([limb[x], nock], .006 * w, 'efe8d8', 5)
    t.box(.07 * w, .05 * d, .09 * h, (0, .03 * d, top), trim, edge=lit(trim, .3))
    t.tube([(0, .1 * d, top + .08 * h), (0, -.4 * d, top + .08 * h), (0, -.56 * d, top + .08 * h)], [.012 * w, .012 * w, .012 * w], lit(wood, .4), 6)
    t.lathe([(.032 * w, 0), (0, .09 * d)], lit(trim, .3), (0, -.55 * d, top + .08 * h), 6, (90, 0, 0))
    for x in (-1, 1):
        t.plate([(0, 0), (.09 * d, 0), (.11 * d, .06 * w), (.02 * d, .06 * w)], .006 * w, (x * .012 * w, .01 * d, top + .08 * h), c['cloth'], (0, 0, 90), 0)
    for i in range(5):                        # the wrapped grip, and the trigger below
        t.lathe([(.062 * w, 0), (.07 * w, .018 * d), (.062 * w, .036 * d)], c['grip'] if i % 2 else dim(c['grip'], .15), (0, (.33 - .038 * i) * d, .55 * h), 8, (90, 0, 0))
    t.tube([(0, .1 * d, .44 * h), (0, .13 * d, .24 * h), (0, .09 * d, .1 * h)], [.02 * w, .017 * w, .012 * w], trim, 6)
    t.ring(.09 * h, .02 * h, (0, -.5 * d, .56 * h), trim, (0, 90, 0), 10, 5)


def scythe(p, s):
    t, c, w, h = p.piece('Scythe', (0, 0, .45 * s.h)), s.colors, s.w, s.h
    wood, metal = c['handle'], c['blade']
    x = .28 * w
    line = [(x, 0, 0), (x + .03 * w, 0, .3 * h), (x - .02 * w, 0, .62 * h), (x + .02 * w, 0, .93 * h)]
    t.tube(line, [.013 * h, .014 * h, .013 * h, .014 * h], [dim(wood, .12), wood, lit(wood, .06)], 8)
    for z, k in ((.42, -.01), (.63, -.02)):
        t.tube([(x + k * w, 0, z * h), (x + (k + .16) * w, 0, (z + .015) * h), (x + (k + .17) * w, 0, (z + .06) * h)], [.01 * h, .01 * h, .012 * h], lit(wood, .1), 6)
    n = 9
    outer, inner = [], []
    for i in range(n):
        f = i / (n - 1)
        a = math.pi * (.06 + .56 * f)
        outer.append((x + .04 * w - w * .78 * math.sin(a) ** 1.05 * (f ** .75), .93 * h + .055 * h - .25 * h * f ** 2.1))
    for i in range(n - 1):
        (a, b), k = outer[i], .085 * h * (1 - (i / (n - 1)) ** 2) + .004 * h
        inner.append((a + .012 * w, b - k))
    edge = outer + inner[::-1]
    mid = [(a + (b[0] - a) * .3, z + (b[1] - z) * .3) for (a, z), b in zip(outer[:-1], inner)]
    low = [(a + (b[0] - a) * .62, z + (b[1] - z) * .62) for (a, z), b in zip(outer[:-1], inner)]
    t.wedge(edge, mid + [(outer[-1][0] * .96 + inner[-1][0] * .04, outer[-1][1] * .96 + inner[-1][1] * .04)] + low[::-1], .02 * h, metal, lit(metal, .4))
    t.lathe([(.02 * h, .86 * h), (.026 * h, .88 * h), (.026 * h, .97 * h), (.018 * h, .99 * h)], [c['trim'], c['trim'], lit(c['trim'], .3)], (x + .015 * w, 0, 0), 8)


def hourglass(p, s):
    t, c, r, h = p.piece('Hourglass', (0, 0, s.h / 2)), s.colors, s.w / 2, s.h
    wood, sand, glass = c['wood'], c['sand'], c['glass']
    for z in (0, .9):
        t.lathe([(r * .94, z * h), (r, (z + .02) * h), (r, (z + .08) * h), (r * .94, (z + .1) * h)], [wood, lit(wood, .1), lit(wood, .22)], seg=12)
    line = [(.62, .09), (.74, .2), (.7, .31), (.36, .43), (.1, .5), (.36, .57), (.7, .69), (.74, .8), (.62, .91)]
    t.lathe([(a * r, z * h) for a, z in line], lambda k, i: 'ffffffg' if i == 6 and k in (1, 2, 5, 6) else sand if k in (0, 1, 5) else lit(sand, .15) if k == 4 else glass if i % 3 else lit(glass, .2), seg=10)
    for i in range(3):
        a = TAU * (i + .25) / 3
        t.lathe([(.07 * r, .09 * h), (.1 * r, .2 * h), (.055 * r, .35 * h), (.09 * r, .5 * h), (.055 * r, .65 * h), (.1 * r, .8 * h), (.07 * r, .91 * h)], lambda k, i: lit(wood, .12) if k % 2 else wood, (math.cos(a) * r * .83, math.sin(a) * r * .83, 0), 7)


def bow(p, s):
    t, c, w, h = p.piece('Bow', (-s.w * .1, 0, s.h / 2)), s.colors, s.w, s.h
    wood, trim = c['wood'], c['trim']
    line = [(0, .5), (.35, .47), (.62, .4), (.8, .28), (.78, .14), (.62, .06), (.6, 0)]
    path = [(-w * x, 0, h * (.5 + z)) for x, z in line] + [(-w * x, 0, h * (.5 - z)) for x, z in line[-2::-1]]
    n = len(path)
    t.tube(path, [h * (.009 + .011 * math.sin(math.pi * i / (n - 1))) for i in range(n)], lambda k, i: wood if k % 2 else lit(wood, .08), 7)
    t.lathe([(.024 * h, .42 * h), (.03 * h, .44 * h), (.028 * h, .5 * h), (.03 * h, .56 * h), (.024 * h, .58 * h)], [c['grip'], dim(c['grip'], .15)], (-w * .61, 0, 0), 8)
    for z in (.02, .98, .3, .7):
        x = 0 if z in (.02, .98) else -.79
        t.blob((.035 * h,) * 3, (w * x, 0, h * z), trim, 1, 0, 0)
    t.tube([(-.005 * w, 0, .985 * h), (0, 0, .5 * h), (-.005 * w, 0, .015 * h)], .0035 * h, 'efe8d8', 5)


def spyglass(p, s):
    """Three tubes that slide into each other. They stand up on the large end."""
    t, c, r, h = p.piece('Spyglass', (0, 0, 0)), s.colors, s.w / 2, s.h
    metal, skin = c['metal'], c['grip']

    def tube(q, low, high, wide, skin_):
        q.lathe([(wide * .93, low), (wide * 1.08, low + .01 * h), (wide * 1.08, low + .05 * h), (wide * .95, low + .06 * h), (wide * .95, high - .05 * h), (wide * 1.06, high - .04 * h), (wide * 1.06, high), (wide * .8, high)],
                lambda k, i: [lit(metal, .2), metal, lit(metal, .25), skin_ if i % 2 else dim(skin_, .06), lit(metal, .2), metal, lit(metal, .3)][k] if i >= 0 else dim(metal, .3), seg=12)
    tube(t, 0, .45 * h, r, skin)
    t.lathe([(r * .8, -.004 * h), (r * .8, .03 * h)], c['glass'], seg=12)
    middle = p.piece('Middle tube', (0, 0, .4 * h))
    tube(middle, .4 * h, .75 * h, r * .8, lit(metal, .08))
    last = p.piece('Eye piece', (0, 0, .7 * h))
    tube(last, .7 * h, h, r * .62, lit(metal, .14))
    last.lathe([(r * .4, .98 * h), (r * .4, h * 1.003)], c['glass'], seg=12)


def crown(p, s):
    t, c, r, h = p.piece('Crown'), s.colors, s.w / 2, s.h
    code, n = c['metal'], 8
    t.lathe([(r * .93, 0), (r, .02 * h), (r, .3 * h), (r * .95, .32 * h), (r * .88, .32 * h), (r * .88, .02 * h)], lambda k, i: dim(code, .2) if i < 0 or k > 3 else [lit(code, .3), code if i % 2 else lit(code, .1), lit(code, .3), lit(code, .35)][k], seg=16)
    t.lathe([(r * .9, .1 * h), (r * .9, .4 * h), (0, .62 * h)], c['cloth'], seg=10)
    for i in range(n):
        a = TAU * i / n
        tall = h * (.94 if i % 2 == 0 else .74)
        turn = (0, 0, math.degrees(a) + 90)
        spot = (math.cos(a) * r * .95, math.sin(a) * r * .95, 0)
        wide = r * .36
        t.plate([(-wide, .28 * h), (wide, .28 * h), (wide * .35, .5 * h), (0, tall), (-wide * .35, .5 * h)], .07 * r, spot, code, turn, edge=lit(code, .35))
        t.blob((.13 * r,) * 3, (spot[0], spot[1], tall), c['gem'] if i % 2 == 0 else lit(code, .3), 1, 0, 0)
        t.lathe([(.09 * r, 0), (.07 * r, .05 * r), (0, .08 * r)], c['gem'] if i % 2 == 0 else s.gems[1], (math.cos(a) * r * .985, math.sin(a) * r * .985, .16 * h), 6, (90, 0, math.degrees(a) + 90))


def body(first):
    """All faces that hang together with this one."""
    seen, out = {first}, [first]
    for f in out:
        for e in f.edges:
            for g in e.link_faces:
                if g not in seen:
                    seen.add(g)
                    out.append(g)
    return out


def bodies(bm):
    """The faces of a mesh, one list for each closed body."""
    seen, out = set(), []
    for first in bm.faces:
        if first not in seen:
            out.append(body(first))
            seen.update(out[-1])
    return out


def twins(bm):
    """Corners of one body that lie on top of each other. Two bodies may touch."""
    owner = {v: i for i, part in enumerate(bodies(bm)) for f in part for v in f.verts}
    return sum(owner[a] == owner[b] for a, b in bmesh.ops.find_doubles(bm, verts=list(bm.verts), dist=1e-7)['targetmap'].items())


def groups(prop, slack=.004, standing=True):
    """The bodies that hold on to each other or (standing) are on the ground together, the largest group last.
    A body is (piece, faces, corners, tree, low, high)."""
    shells = []
    for piece in prop.pieces:
        for part in bodies(piece.bm) if piece.name not in prop.free else ():
            verts = {v: i for i, v in enumerate(dict.fromkeys(v for f in part for v in f.verts))}
            spots = [v.co.copy() for v in verts]
            shells.append((piece, part, spots, BVHTree.FromPolygons(spots, [[verts[v] for v in f.verts] for f in part]),
                           [min(p[i] for p in spots) for i in range(3)], [max(p[i] for p in spots) for i in range(3)]))
    near = slack * max(max(s[5][i] for s in shells) - min(s[4][i] for s in shells) for i in range(3))
    ground = min(s[4][2] for s in shells) + near

    def touch(a, b):
        if standing and max(a[4][2], b[4][2]) < ground:
            return True
        if any(a[4][i] > b[5][i] + near or b[4][i] > a[5][i] + near for i in range(3)):
            return False
        if a[3].overlap(b[3]):
            return True
        for one, other in ((a, b), (b, a)):
            for p in one[2]:
                hit, normal, _, far = other[3].find_nearest(p)
                if far < near or (p - hit).dot(normal) < 0:
                    return True
        return False
    out = []
    while shells:
        group = [shells.pop(0)]
        for one in group:
            held = [s for s in shells if touch(one, s)]
            shells = [s for s in shells if not any(s is h for h in held)]
            group += held
        out.append(group)
    return sorted(out, key=len)


def loose(prop, standing=True):
    """Names and middles of what touches neither the rest nor, if that counts, the ground."""
    return [(g[0][0].name, [round((a + b) / 2, 3) for a, b in zip(g[0][4], g[0][5])]) for g in groups(prop, standing=standing)[:-1]]


def snug(prop, join=False):
    """Close small gaps, or on a compact retry bring every detached piece into contact."""
    low, high = span(prop)
    for _ in range(12):
        found = groups(prop, standing=False)
        if len(found) < 2:
            return
        group, rest = found[0], [s for g in found[1:] for s in g]
        best = min(((far, hit - p) for s in group for p in s[2] for other in rest for hit, _, _, far in (other[3].find_nearest(p),)), key=lambda q: q[0])
        if not join and best[0] > .2 * (high - low).length:
            return
        depth = 0 if join else .015 * (high - low).length
        for v in {v for s in group for f in s[1] for v in f.verts}:
            v.co += best[1] * (1 + depth / max(best[0], 1e-6))


# What there is. size: width, depth, height in metres when nobody says anything else.

def kinds(make, colors, **each):
    """each: kind=(size, what is different about it)"""
    return {k: dict(make=v[2] if len(v) > 2 else make, size=v[0], colors={**colors, **{a: b for a, b in v[1].items() if a in colors}},
                    extra={a: b for a, b in v[1].items() if a not in colors}) for k, v in each.items()}


OPTIONS = dict(thick=1, snow=False, extra=False, moss=False, loot=True, degrees=105, one_color=False, runes=False, rotors=4, frozen=False, twisted=False, front='', glow=False, load='', gate=False, berries=False, blade=0, jewel=True, hooked=False, tassel=False, design='', label=True, gems=('d3324ae', '2fa56b', '3d7be0'),
               palette=('e8577a', 'f4f0e6', '8a6be0', 'f0a13a'))
MODELS = dict(
    tree=kinds(oak, dict(leaves='5f9e3d', bark='7b4f34', flower='e8577a'),
               oak=((4.4, 4.4, 5), {}), pine=((2.9, 2.9, 5.2), dict(leaves='2f7d55', bark='6b4630'), pine),
               birch=((2.7, 2.7, 5.2), dict(leaves='93b943', bark='ece7da'), birch), palm=((4.6, 4.6, 5.4), dict(leaves='4fa548', bark='a5794f'), palm),
               willow=((5, 5, 4.6), dict(leaves='8fb65a', bark='6e4e38'), willow), redwood=((2.6, 2.6, 9), dict(leaves='3f7a4c', bark='9a4f36'), redwood), cypress=((1.7, 1.7, 5.8), dict(leaves='3c7446', bark='6f4b33'), cypress),
               bare=((3.6, 3.6, 4.6), dict(bark='6a5548'), bare), cactus=((1.2, .5, 1.8), dict(leaves='5b9a55'), cactus)),
    bush=kinds(bush, dict(leaves='559640', extra='e2476a'), round=((1.2, 1.1, .8), {}), berry=((1.2, 1.1, .85), dict(extra='d63a4e', berries=True))),
    grass=kinds(grass, dict(leaves='78b23f'), tuft=((.5, .5, .42), {}), flowers=((.6, .6, .55), {}, flowers)),
    rock=kinds(rock, dict(stone='8b919c', moss='6f9d42'), boulder=((1.3, 1.1, .9), {}), cluster=((1.8, 1.4, 1), {}), pillar=((.9, .8, 1.5), {})),
    chest=kinds(chest, dict(wood='9b6236', trim='5a5f6dm', lock='e3ab3cm', glow='ffc648e', gem='', moss='6f9d42'), wood=((1, .64, .72), {}), flat=((1, .62, .6), {}),
                barrel=((.95, .66, .78), {}), stone=((1.05, .68, .66), dict(wood='8d929b', trim='6c7280'))),
    crate=kinds(crate, dict(wood='b27d48', trim='5a5f6dm'), braced=((.9, .9, .9), {}), plain=((.9, .9, .9), {}), lid=((.9, .7, .6), {})),
    barrel=kinds(barrel, dict(wood='a5683a', trim='5a5f6dm'), upright=((.66, .66, .92), {}), tap=((.66, .66, .92), {}), lid=((.66, .66, .92), {})),
    sword=kinds(sword, dict(blade=STEEL, guard='d9a441m', grip='6a3b2a', pommel='d9a441m', gem='d3324ag', runes='5fd6e8e'),
                long=((.26, .06, 1.15), {}), broad=((.3, .08, 1.05), {}), curved=((.24, .06, 1.05), dict(grip='2c3350')),
                katana=((.1, .1, 1.1), dict(guard='3a3d49m', grip='2b2b38', pommel='3a3d49m', jewel=False)), dagger=((.12, .04, .36), {}), twin=((.24, .06, 1.7), {}), rapier=((.25, .15, 1.05), {})),
    axe=kinds(axe, dict(blade=STEEL, handle='8a5a36', trim='6b707em', grip='4b2f27', gem='3d7be0g'), single=((.42, .08, .95), {}), double=((.62, .08, 1.05), {})),
    spear=kinds(spear, dict(blade=STEEL, handle='8a5a36', trim='d9a441m', grip='4b2f27', cloth='c23b3b'),
                leaf=((.16, .06, 2.1), dict(tassel=True)), trident=((.34, .06, 2), dict(handle='3f6f8f')), halberd=((.46, .06, 2.1), {})),
    hammer=kinds(hammer, dict(blade='8e99aam', handle='8a5a36', trim='d9a441m', grip='4b2f27', gem='3fb8e8g', runes='5fd6e8e'),
                 war=((.46, .24, 1), {}), mallet=((.44, .26, .85), dict(trim='6b707em')), mace=((.24, .24, .85), {})),
    shield=kinds(shield, dict(face='2f5fa8', pattern='e9e2cf', rim='8d96a6m', boss='d9a441m'),
                 heater=((.72, .16, .92), dict(design='cross')), round=((.85, .16, .85), dict(face='b03a34', design='quarters')), tower=((.7, .16, 1.15), dict(face='3c7a52', design='stripe'))),
    potion=kinds(potion, dict(liquid='d8344c', glass='bfe0eag', cork='b98654', band='c79a4a'),
                 round=((.17, .17, .26), {}), tall=((.12, .12, .3), dict(liquid='3b82e0')), cone=((.18, .18, .27), dict(liquid='53b848'))),
    coin=kinds(coin, dict(metal='f3b52fm'), star=((.3, .05, .3), {}), crown=((.3, .05, .3), {}), plain=((.3, .05, .3), {})),
    gem=kinds(jewel, dict(stone='2f9fe8g'), brilliant=((.26, .26, .24), {}), emerald=((.2, .12, .28), dict(stone='1fb573g')), shard=((.2, .2, .5), dict(stone='9a5bf0g'))),
    key=kinds(key, dict(metal='e9b23cm', gem='d3324ag'), clover=((.14, .035, .34), {}), round=((.13, .035, .34), dict(metal='a9b4c4m'))),
    torch=kinds(torch, dict(wood='8a5a36', metal='4d5261m', grip='5a3b2c', flame='f2622ae'), hand=((.16, .16, .72), {}), wall=((.16, .3, .72), {})),
    lantern=kinds(lantern, dict(metal='4d5261m', light='ffc14de', roof='6b707em'), hand=((.24, .24, .42), {}), hanging=((.24, .24, .42), {}), paper=((.32, .32, .5), dict(light='f0694fe', roof='6b4530', metal='4a3a34')), post=((.5, .5, 3.1), {})),
    fence=kinds(fence, dict(wood='a8763f', gate='c08a4a', trim='4d5261m'), picket=((3.2, .14, 1), dict(wood='f1ece0')), rail=((3.2, .16, 1.1), {}),
                iron=((3.2, .12, 1.4), dict(wood='3d414fm')), wall=((3.2, .4, .95), dict(wood='9aa0a8'))),
    house=kinds(house, dict(walls='f0e2c4', roof='b8513a', beams='6b4530', stone='9a9ca6', door='8a5a36', windows='ffd36be', trim='4d5261m', shutters='4f8a8b', flowers='e8577a'),
                cottage=((4.6, 4, 4.4), {}), townhouse=((4.4, 4, 6.2), dict(roof='4a6d8c', shutters='b0563f')), chapel=((4.2, 6, 7.4), dict(walls='f3eee2', roof='5c6f8f')),
                tower=((3.4, 3.4, 8), dict(walls='a7a9b2', roof='7a4a9c'))),
    well=kinds(well, dict(stone='9a9ca6', wood='8a5a36', roof='b8513a', water='3f97c8g', trim='4d5261m'), stone=((1.9, 1.8, 2.6), {})),
    fountain=kinds(fountain, dict(stone='b4b3b8', water='4fb3e0g'), tiered=((3.4, 3.4, 2.5), {})),
    stall=kinds(stall, dict(wood='9b6a3c', cloth='d2453c', stripe='f7f0e0'), market=((2.5, 1.9, 2.45), {})),
    platform=kinds(platform, dict(top='7cb84a', side='94623e', rock='8b8d98', glow='3fe0d0e'), grass=((3, 3, 1.2), {}), stone=((3, 3, .5), dict(top='b4b6bd', side='8b8f9a')),
                   wood=((3, 2, .45), dict(top='b98348', side='80552f')), hover=((1.6, 1.6, .3), dict(top='c9d3de', side='4b5568m'))),
    bench=kinds(bench, dict(wood='a8703c', trim='4d5261m'), back=((1.6, .55, .9), {}), plain=((1.5, .42, .48), {}), stone=((1.5, .48, .46), dict(wood='9a9ca6'))),
    table=kinds(table, dict(wood='9b6a3c'), long=((1.8, .85, .78), {}), round=((1, 1, .76), {})),
    pond=kinds(pond, dict(water='3f97c8g', stone='8b919c', leaves='5f9e3d', flowers='f2a7c3'), stones=((3.2, 2.7, .34), {}), frozen=((3.2, 2.7, .34), dict(water='bfe3f3g', frozen=True))),
    door=kinds(standing_door, dict(wood='9b6236', frame='6b4530', trim='4d5261m', handle='d9a441m'), plank=((1.1, .2, 2.2), {}), arched=((1.2, .22, 2.4), {})),
    scroll=kinds(scroll, dict(paper='e3c98f', seal='b8322f', wood='7b4f34', ink='5f4630'), open=((.5, .09, .62), {}), rolled=((.46, .09, .09), {})),
    cone=kinds(cone, dict(body='ee6a24', stripe='f4f1ea'), traffic=((.38, .38, .55), {})),
    block=kinds(block, dict(stone='9fd8f0g'), ice=((1, 1, 1), {}), stone=((1, 1, 1), dict(stone='9a9ca6'))),
    trough=kinds(trough, dict(wood='9b6a3c', water='3f97c8g', trim='4d5261m'), water=((1.7, .65, .6), {})),
    planter=kinds(planter, dict(pot='a8703c', leaves='559640', flowers='e8577a'), box=((1.4, .5, .62), {}), pot=((.6, .6, .75), dict(pot='c06a45')), bed=((1.8, 1.8, .6), dict(pot='9a9ca6'))),
    bridge=kinds(bridge, dict(stone='a3a3aa', wood='9b6a3c'), stone=((6, 2.4, 2), {}), wood=((5, 2, 1.9), {})),
    gazebo=kinds(gazebo, dict(wood='f0e8d6', roof='4f8a8b', stone='9a9ca6', trim='d9a441m'), eight=((3.8, 3.8, 3.9), {})),
    tent=kinds(tent, dict(cloth='c8503c', stripe='f3ead6', wood='8a5a36', trim='4a6d8c'), camp=((2.3, 2.6, 1.8), {})),
    windmill=kinds(windmill, dict(walls='f0e6d0', roof='b8513a', beams='6b4530', stone='9a9ca6', door='8a5a36', windows='ffd36be', sails='f7f1e2', trim='4d5261m'), tower=((8, 6, 9), {})),
    clocktower=kinds(clocktower, dict(walls='d9c3a0', roof='4a6d8c', beams='6b4530', stone='9a9ca6', door='8a5a36', windows='ffd36be', trim='d9a441m'), square=((3.2, 3.2, 10), {})),
    arch=kinds(arch, dict(stone='a3a3aa', moss='6f9d42'), stone=((3.6, .9, 3.6), {})),
    orb=kinds(orb, dict(stone='8a4df0e', metal='d9a441m'), stand=((.5, .5, .62), {}), floating=((.8, .8, .7), {}), plain=((.4, .4, .4), dict(stone='8a4df0g'))),
    pedestal=kinds(pedestal, dict(stone='a9abb5', trim='b0733am'), round=((.8, .8, 1), {}), sundial=((.8, .8, 1), {})),
    rune=kinds(rune, dict(stone='8b8f9c', runes='6fd6ffe', moss='6f9d42'), slab=((.8, .32, 1.5), {})),
    sign=kinds(sign, dict(wood='9b6a3c'), arrows=((1.1, .16, 1.9), {}), board=((1.1, .16, 1.6), {}), notice=((1.7, .4, 2.1), {})),
    cart=kinds(cart, dict(wood='9b6a3c', trim='4d5261m'), hand=((2.4, 1.25, 1.2), dict(load='hay'))),
    campfire=kinds(campfire, dict(stone='8b919c', wood='7b4f34', flame='f2622ae'), ring=((1.1, 1.1, .9), {})),
    mushroom=kinds(mushroom, dict(cap='d23b36', stem='f1e6d2', spots='fbf6ea'), group=((.7, .6, .5), {}), single=((.5, .5, .55), {})),
    staff=kinds(staff, dict(handle='7b4f34', trim='d9a441m', grip='3d3350', stone='5fd0ffe'), crystal=((.2, .2, 1.7), {})),
    statue=kinds(statue, dict(stone='b4b3b8', trim='b98a4am'), hero=((1.2, 1.2, 3), {})),
    chair=kinds(chair, dict(wood='8a5a36', cloth='a8303c', trim='d9a441m', gem='3d7be0g'), chair=((.48, .48, .95), {}), throne=((.95, .85, 1.9), {})),
    cauldron=kinds(cauldron, dict(metal='4a4e5cm', liquid='6fd04ae'), round=((.8, .8, .75), {})),
    book=kinds(book, dict(cover='7a3340', trim='d9a441m', pages='f3e7c9', gem='3d7be0g', ink='8d7f6c'), closed=((.24, .32, .08), {}), open=((.5, .34, .07), {}), spellbook=((.24, .32, .08), {})),
    boat=kinds(boat, dict(wood='9b6a3c', trim='b8513a'), row=((3, 1.3, .8), {})),
    drone=kinds(drone, dict(body='d5dce6', trim='3d4456m', light='3fe0ffe', rotors='3d4456m'), quad=((.7, .7, .22), {}), dome=((.4, .4, .28), {})),
    bell=kinds(bell, dict(metal='d9a441m'), round=((.5, .5, .62), {})),
    anchor=kinds(anchor, dict(metal='5a5f6dm', wood='8a5a36'), ship=((.9, .12, 1.3), {})),
    bow=kinds(bow, dict(wood='8a5a36', trim='d9a441m', grip='4b2f27', cloth='c23b3b'), recurve=((.42, .05, 1.4), {}), crossbow=((.72, .8, .24), dict(trim='6b707em'), crossbow)),
    scythe=kinds(scythe, dict(blade=STEEL, handle='6f4b33', trim='6b707em'), reaper=((1, .08, 1.9), {})),
    hourglass=kinds(hourglass, dict(wood='8a5a36', sand='e8b85a', glass='cfe8f0g'), brass=((.2, .2, .34), {})),
    spyglass=kinds(spyglass, dict(metal='d2a23fm', grip='6a3b2a', glass='9fd8f0g'), brass=((.09, .09, .5), {})),
    crown=kinds(crown, dict(metal='eab53fm', cloth='a8303c', gem='d3324ag'), royal=((.24, .24, .17), {})),
)


# What a model can do. open and spin move the piece that is made for it, all else moves the whole prop.
ACTIONS = ('open', 'spin', 'swing', 'thrust', 'hover', 'sway')
HELD = ('sword', 'axe', 'hammer', 'spear', 'shield', 'staff', 'torch', 'bow', 'scythe')
OPENS = ('door', 'chest', 'crate', 'barrel', 'book', 'house', 'windmill', 'clocktower', 'fence')
WHOLE = ('house', 'windmill', 'clocktower', 'cart', 'stall')
SCENERY = ('cobble', 'grass', 'sand', 'snow', 'stone', 'none')
SWITCHES = dict(tree=('snow', 'twisted'), rock=('moss',), arch=('moss',), rune=('moss',), chest=('loot', 'glow', 'front', 'moss'), fence=('gate',), sword=('jewel', 'blade', 'hooked', 'runes'),
                axe=('jewel',), hammer=('jewel', 'runes'), key=('jewel',), shield=('design',), potion=('label',), drone=('rotors',), cart=('load',), planter=('one_color',))


BASES = ('book', 'crate', 'barrel', 'chair', 'cauldron', 'potion', 'bell', 'shield', 'lantern', 'spyglass', 'scroll', 'coin')


def catalog():
    """What the brain gets to read: every model with its kinds, usual size, parts that take a color and settings."""
    out = {}
    for name, kinds_ in MODELS.items():
        first = next(iter(kinds_.values()))
        out[name] = dict(kinds={k: list(v['size']) for k, v in kinds_.items()}, colors=list(first['colors']), options=list(SWITCHES.get(name, ())),
                         opens=name in OPENS, held=name in HELD, base=name in BASES)
    return out


PLAIN = ('a5713f', '9a9ca6', 'e6e4e0', '7d808a', 'c98f63', 'c9b26b', '6a4630')      # wood, stone, clay and leather never shine like the metal that they stand in for


def settle(spec):
    """Every setting of one prop, from the few that were chosen."""
    kinds_ = MODELS[spec['model']]
    name = spec.get('kind') or next(iter(kinds_))
    kind = kinds_[name]
    w, d, h = kind['size']
    s = SimpleNamespace(**{**OPTIONS, **kind['extra'], **spec.get('options', {})})
    s.kind = name
    # a color without a word on how it shines keeps the shine of that part
    s.colors = {**kind['colors'], **{k: v if len(v) > 6 or v in PLAIN else v + kind['colors'][k][6:] for k, v in spec.get('colors', {}).items()}}
    s.one_color = s.one_color or 'flowers' in spec.get('colors', {})
    s.degrees = abs(spec.get('degrees') or s.degrees)
    given = spec.get('size', {})
    scale = min((given[k] / v for k, v in (('width', w), ('depth', d), ('height', h)) if k in given), default=1)
    if spec['model'] in WHOLE:                # doors and stones keep their proportions: made at its usual size, then fitted
        given, scale = {}, 1
    s.w, s.d, s.h = given.get('width', w * scale), given.get('depth', d * scale), given.get('height', h * scale)
    return s, kind['make']


def build(spec, palette):
    s, make = settle(spec)
    p = Prop(spec.get('seed', 1), palette)
    make(p, s)
    if spec.get('build'):                     # chunky or slender: its proportions, the height stays unless it is held
        wide, tall = dict(chunky=(1.32, .8 if spec['model'] in HELD else 1), slender=(.74, 1))[spec['build']]
        stretch(p, (wide, wide, tall))
    if s.twisted and s.kind not in ('oak', 'birch'):     # a straight kind leans instead
        low, high = span(p)
        for piece in p.pieces:
            for v in piece.bm.verts:
                v.co.x += .2 * (v.co.z - low.z) * (1 - .3 * (v.co.z - low.z) / (high.z - low.z)) * (1 if spec.get('seed', 1) % 2 else -1)
    if not s.blade:
        fit(p, spec.get('size', {}))
    return p


def span(prop):
    spots = [v.co for piece in prop.pieces for v in piece.bm.verts]
    return Vector(min(q[i] for q in spots) for i in range(3)), Vector(max(q[i] for q in spots) for i in range(3))


def stretch(prop, scale):
    for piece in prop.pieces:
        for v in piece.bm.verts:
            v.co = Vector(v.co[i] * scale[i] for i in range(3))
        piece.pivot = Vector(piece.pivot[i] * scale[i] for i in range(3))


def fit(prop, given):
    """A size he named is the size it gets, measured on what was made."""
    if given:
        low, high = span(prop)
        have = high - low
        want = [given.get(name) for name in ('width', 'depth', 'height')]
        even = next(v / have[i] for i, v in enumerate(want) if v)
        stretch(prop, [v / have[i] if v else even if len(given) == 1 else 1 for i, v in enumerate(want)])


def dips(p):
    """True if the moving part is lowest and does not carry the rest: a mill wheel beside its house hangs into the water,
    the wheels of a cart hold it up."""
    if len(p.pieces) < 2:
        return False
    body, moving = ([v.co for v in q.bm.verts] for q in p.pieces[:2])
    base, low = min(v.z for v in body), min(v.z for v in moving)
    tall = max(v.z for v in body) - base
    if low >= base or base - low > .5 * tall:
        return False
    feet = [v for v in moving if v.z < low + .25 * (base - low)]
    middle = [(min(v[i] for v in body) + max(v[i] for v in body)) / 2 for i in (0, 1)]
    return not all(min(v[i] for v in feet) <= middle[i] <= max(v[i] for v in feet) for i in (0, 1))


def assembled(new, palette):
    """Something no model covers, put together from plain solids. rows: shape, color, moving, middle x y, bottom z, size, turn."""
    if 'base' in new:
        p = build(dict(model=new['base'], kind=new.get('base_kind')), palette)
        main = p.pieces[0]
        main.name = new['name'][:40]
    else:
        p = Prop(1, palette)
        main = p.piece(new['name'][:40])
    pieces = {False: main}
    motion = new.get('motion')
    if any(row[2] for row in new['parts']) and not all(row[2] for row in new['parts']):
        pieces[True] = p.piece('Moving part', motion[3:] if motion else (0, 0, 0))
        pieces[True].motion = tuple(motion[:3]) if motion else None
    vessel = any(row[0] == 'cup' for row in new['parts'])
    for i, (shape, code, moving, x, y, z, w, d, h, *turn) in enumerate(new['parts']):
        if i in new.get('clear', ()):
            code = code[:6] + 't'
        t = pieces.get(moving, main)
        if shape == 'box':
            t.box(w, d, h, (0, 0, -h / 2), code, edge=lit(code, .2))
        elif shape == 'ball':
            if vessel and w == d == h and not any(turn):
                # Contact points at the poles, equator and 45 degrees. Random facets leave gaps
                # that would make snug pull apart an already settled heap.
                profile = [(w / 2 * math.cos(i * math.pi / 8), w / 2 * math.sin(i * math.pi / 8)) for i in range(-3, 4)]
                t.lathe([(0, -w / 2), *profile, (0, w / 2)], code, seg=16, phase=0)
            else:
                t.blob((w, d, h), (0, 0, 0), code, 2, 0, 0)
        elif shape == 'ring':
            t.ring(.43, .07, (0, 0, 0), code, tall=.5)
        elif shape == 'cup':
            t.lathe([(.43, -.5), (.5, .5), (.44, .5), (.37, -.4)], [code, lit(code, .2), dim(code, .2)], seg=16)
        elif shape == 'roof':
            t.plate([(-.5, -.5), (.5, -.5), (0, .5)], 1, (0, 0, 0), code, bevel=.02)
        elif shape == 'arch':
            t.plate([(-.5, -.5), (.5, -.5)] + [(.5 * math.cos(math.pi * i / 10), -.5 + math.sin(math.pi * i / 10)) for i in range(1, 10)], 1, (0, 0, 0), code, bevel=.02)
        elif shape == 'gem':
            t.lathe([(0, -.5), (.5, .1), (0, .5)], lambda k, i: (code, lit(code, .25), dim(code, .15))[(i + k) % 3], seg=8)
        else:
            top = {'cylinder': 1, 'cone': 0, 'stump': .68}[shape]
            t.lathe([(.5, -.5), (.5 * top, .5)], code, seg=14, bevel=.02 if top == 1 else 0, edge=lit(code, .2))
        made = {v for f in body(t.last) for v in f.verts}
        if shape not in ('box', 'ball'):
            for v in made:
                v.co = Vector((v.co.x * w, v.co.y * d, v.co.z * h))
        move = Matrix.Translation((x, y, z + h / 2)) @ Euler([math.radians(a) for a in turn or (0, 0, 0)]).to_matrix().to_4x4()
        for v in made:
            v.co = move @ v.co
    snug(p, new.get('join', False))
    low = min(v.co.z for v in main.bm.verts) if dips(p) else span(p)[0].z
    for piece in p.pieces:                    # down to the ground, all together
        for v in piece.bm.verts:
            v.co.z -= low
    for piece in p.pieces[1:]:
        piece.pivot.z -= low
    fit(p, new.get('size', {}))
    return p


# Arrangements

def terrain(p, across, deep, code, plaza=0, hole=0, lanes=(), paving='b9b3aa', stream=None, taken=()):
    """A piece of ground with an edge: soil below, a paved round in the middle, ways out, stones and tufts at the rim."""
    t, rng = p.piece('Ground'), p.rng
    n = 40
    wild = [rng.uniform(.985, 1.012) for _ in range(n)]

    def rim(k, z):
        out = []
        for i in range(n):
            a = TAU * i / n
            c, q = math.cos(a), math.sin(a)
            box = (abs(c) ** 4 + abs(q) ** 4) ** -.25
            out.append((c * box * across / 2 * k * wild[i], q * box * deep / 2 * k * wild[i], z))
        return out
    size = min(across, deep)
    thick = min(.9, .05 * size + .1)
    soil = '94623e' if code != 'eef4fa' else '8b8d98'
    t.loft([rim(1 - .5 * thick / size * 2, -thick), rim(1 - .1 * thick / size, -.4 * thick), rim(1, -.3 * thick), rim(1, -.06 * thick), rim(1 - .12 * thick / size, 0)],
           lambda k, i: code if i < 0 and k else dim(soil, .2) if i < 0 else [soil if (i // 2) % 2 else dim(soil, .1), dim(code, .3), dim(code, .12) if i % 2 else dim(code, .18), lit(code, .1)][k])

    def slab(points, shade, tall):
        t.shell([(x, y, z) for z in (-.02, tall) for x, y in points], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], shade)

    def inside(x, y, margin=.4):
        return abs(x / (across / 2 - margin)) ** 4 + abs(y / (deep / 2 - margin)) ** 4 < 1
    step = max(.62, plaza / 9)
    if plaza:
        near = max(hole - .3, 0)
        rings = max(1, round((plaza - near) / step))
        wide = (plaza - near) / rings
        for k in range(rings):
            r0, r1 = near + wide * k + .02, near + wide * (k + 1) - .02
            count = max(6, round(TAU * (r0 + r1) / 2 / (wide * 1.25)))
            shift = rng.random()
            last = k == rings - 1
            for i in range(count):
                a0, a1 = TAU * (i + shift) / count + .02 / r1, TAU * (i + 1 + shift) / count - .02 / r1
                stone_ = pick(paving, int(((i + .5 + shift) / count % 1) * 4 * (len(paving) if isinstance(paving, list) else 1)))
                shade = p.tone(dim(stone_, .2) if last else stone_, .07)
                slab([(q * math.cos(a), q * math.sin(a)) for q, a in ((max(r0, .02), a0), (r1, a0), (r1, a1), (max(r0, .02), a1))], shade, .06 if last else rng.uniform(.035, .05))
    for angle, wide in lanes:
        c, q = math.cos(angle), math.sin(angle)
        far = plaza + .05
        k = 0
        while inside(c * (far + step), q * (far + step), .1):
            cuts = (-1, -.3, .4, 1) if k % 2 else (-1, -.45, .25, 1)
            for a, b in zip(cuts, cuts[1:]):
                a, b = a * wide / 2 + .02, b * wide / 2 - .02
                slab([(c * f - q * g, q * f + c * g) for f, g in ((far + .02, a), (far + step - .02, a), (far + step - .02, b), (far + .02, b))], p.tone(pick(paving, 0), .07), rng.uniform(.03, .045))
            far += step
            k += 1
    if stream:                                # water across the whole ground, at this y
        y, wide = stream
        xs = [x for x in (across / 2 * (i / 30 - 1) for i in range(61)) if inside(x, y - wide / 2 - .3, .12) and inside(x, y + wide / 2 + .3, .12)]
        for low, high, shade, tall in ((-wide / 2 - .2, wide / 2 + .2, dim(code, .22), .015), (-wide / 2, wide / 2, '4fb3e0g', .03)):
            t.loft([[(x, y + (low if j else high) + .12 * math.sin(x * 1.3), z) for j, z in ((0, -.03), (1, -.03), (1, tall), (0, tall))] for x in xs], shade)
    for i in range(int(8 + size * .7)):       # stones and tufts near the rim
        a = TAU * (i + rng.uniform(-.3, .3)) / int(8 + size * .7)
        box = (abs(math.cos(a)) ** 4 + abs(math.sin(a)) ** 4) ** -.25 * rng.uniform(.88, .94)
        x, y = math.cos(a) * box * across / 2, math.sin(a) * box * deep / 2
        if any(abs(math.sin(a - b)) * math.hypot(x, y) < w / 2 + .3 and math.cos(a - b) > 0 for b, w in lanes) or stream and abs(y - stream[0]) < stream[1] or any(math.hypot(x - a, y - b) < c + .3 for a, b, c in taken):
            continue
        if i % 3 == 0:
            k = rng.uniform(.25, .5)
            stone(t, rng, (k, k * .85, k * .6), (x, y, -.02), '9a9ca6', None, 16)
        elif code not in ('eef4fa', 'e2c48d'):
            tuft(t, rng, (x, y, -.01), .3, rng.uniform(.25, .4), lit(code, .05), 5)


GROUNDS = dict(cobble='7cb84a', grass='7cb84a', sand='e2c48d', snow='eef4fa', stone='a9abb5')
BUILDINGS = ('house', 'windmill', 'clocktower')
MIDDLE = ('fountain', 'well', 'gazebo', 'statue', 'campfire', 'clocktower', 'orb', 'tree', 'pedestal', 'rune')


class Yard:
    """Finds a place for each prop so that nothing overlaps."""
    def __init__(self, half, lanes=()):
        self.half, self.lanes, self.taken = half, lanes, []

    def fits(self, x, y, r, lane=True):
        if math.hypot(x, y) > .5 and (abs(x / max(.1, self.half - r)) ** 4 + abs(y / max(.1, self.half - r)) ** 4) > 1:
            return False
        if lane and any(math.cos(math.atan2(y, x) - a) > 0 and abs(math.sin(math.atan2(y, x) - a)) * math.hypot(x, y) < r + w / 2 for a, w in self.lanes):
            return False
        return all(math.hypot(x - a, y - b) >= r + q for a, b, q in self.taken)

    def take(self, x, y, r):
        self.taken.append((x, y, r))


def placed(prop, x, y, turn, lift=0):
    """Its faces where they will stand, to see what they would cut into."""
    c, s = math.cos(turn), math.sin(turn)
    spots, faces = [], []
    for piece in prop.pieces:
        index = {v: len(spots) + i for i, v in enumerate(piece.bm.verts)}
        spots += [(x + c * v.co.x - s * v.co.y, y + s * v.co.x + c * v.co.y, v.co.z + lift) for v in piece.bm.verts]
        faces += [[index[v] for v in f.verts] for f in piece.bm.faces]
    return BVHTree.FromPolygons(spots, faces)


def inward(x, y):
    """The turn that lets a front look at the middle."""
    return math.atan2(-x, y) if math.hypot(x, y) > .01 else 0


def pick(value, i):
    return value[i % len(value)] if isinstance(value, (list, tuple)) else value


def several(item, rng, palette, seed):
    """All pieces of one item of the design, each a little different."""
    count, vary = item.get('count', 1), item.get('vary')
    names = list(range(count))
    if vary:                                  # both ends of the range occur, the order is mixed
        rng.shuffle(names)
    for i in range(count):
        spec = dict(item, seed=seed + i, colors={k: pick(v, i) for k, v in item.get('colors', {}).items()})
        if vary:
            spec['size'] = {vary[0]: vary[1] + (vary[2] - vary[1]) * (names[i] / (count - 1) if count > 1 else .5)}
        elif count > 1 and item['model'] in ('tree', 'bush', 'rock', 'grass', 'mushroom') and not item.get('exact'):
            _, _, h = MODELS[item['model']][item.get('kind') or next(iter(MODELS[item['model']]))]['size']
            spec['size'] = {'height': item.get('size', {}).get('height', h) * rng.uniform(.88, 1.06)} if set(item.get('size', {})) <= {'height'} else item['size']
        yield build(spec, palette), spec


def fresh(design, rng, palette):
    out = []
    for new in design.get('new', []):
        count, vary = new.get('count', 1), new.get('vary')
        steps = [i / max(1, count - 1) for i in range(count)]
        rng.shuffle(steps)
        for f in steps:
            sized = dict(new, size={vary[0]: vary[1] + (vary[2] - vary[1]) * f}) if vary else new
            out.append((assembled(sized, palette), dict(new, model='new')))
    return out


def reach(prop):
    low, high = span(prop)
    return max(abs(low.x), abs(high.x)), max(abs(low.y), abs(high.y))


def attach(out, links):
    """Place measured geometry, not the planner's nominal sizes. Children follow their support."""
    by_item = {spec.get('nth', i): i for i, (_, _, _, _, spec) in enumerate(out) if spec['model'] != 'ground'}
    for child, relation, host in links:
        idx, parent = by_item[child], by_item[host]
        prop, _, _, _, spec = out[idx]
        carrier, x, y, _, under = out[parent]
        low, high = span(carrier)
        a, b = span(prop)
        if relation == 'in':
            scale = min(1, min(.8 * width / size for width, size in zip(high - low, b - a)))
            if scale < 1:
                stretch(prop, (scale,) * 3)
                a, b = span(prop)
        elif relation == 'around':
            # The inside of a circular band clears the diagonal of its host.
            diameter = math.hypot(high.x - low.x, high.y - low.y) / .72
            scale = max(1, diameter / min(b.x - a.x, b.y - a.y))
            stretch(prop, (scale, scale, 1))
            a, b = span(prop)
        offset = (low + high - a - b) / 2
        if relation == 'on':
            offset.z = high.z - a.z
            # Bounds can touch over a void. Check the nearest actual surface before committing.
            tree = placed(carrier, 0, 0, 0)
            gaps = ((distance, hit - point) for piece in prop.pieces for v in piece.bm.verts
                    for point in (v.co + offset,) for hit, _, _, distance in (tree.find_nearest(point),))
            gap, delta = min(gaps, key=lambda q: q[0])
            if gap > 1e-5 and not tree.overlap(placed(prop, offset.x, offset.y, 0, offset.z)):
                offset += delta
        out[idx] = (prop, x + offset.x, y + offset.y, 0, dict(spec, lift=under.get('lift', -low.z) + offset.z))
    return out


def compose(design, palette):
    """A list of (prop, x, y, turn, spec), the ground first. What stands on something else gets its place and height."""
    riders = [i for i in design.get('items', []) if i.get('on')]
    out = laid(dict(design, items=[i for i in design.get('items', []) if not i.get('on')]), palette) if riders else laid(design, palette)
    if design.get('links'):
        return attach(out, design['links'])
    for k, item in enumerate(riders):
        if item['on'] == 'all':
            things = [q for q in out if q[4]['model'] != 'ground']
            top = max(span(q[0])[1].z + q[4].get('lift', 0) for q in things)
            for prop, spec in several(item, random.Random(k), palette, 900 + 50 * k):
                low, high = span(prop)
                out.append((prop, sum(q[1] for q in things) / len(things), sum(q[2] for q in things) / len(things), 0, dict(spec, lift=top + .3 * (high.z - low.z))))
            continue
        hosts = [q for q in out if q[4]['model'] == item['on']]
        if not hosts:
            raise ValueError(f"There is no {item['on']} to put the {item['model']} on.")
        for i, (prop, spec) in enumerate(several(item, random.Random(k), palette, 900 + 50 * k)):
            host, x, y, turn, under = hosts[i % len(hosts)]
            if item.get('count', 1) > len(hosts):     # several on one: side by side
                a, far = i * 2.4, .5 * max(reach(host)) * math.sqrt((i + .3) / item['count'])
                x, y = x + far * math.cos(a), y + far * math.sin(a)
            out.append((prop, x, y, turn, dict(spec, host=out.index(hosts[i % len(hosts)]), lift=span(host)[1].z + under.get('lift', 0) + spec.get('lift', .12 if 'hover' in spec.get('action', []) else 0))))
    return out


def laid(design, palette):
    rng = random.Random(design.get('seed', 1))
    how, items = design.get('arrange', 'single'), design.get('items', [])
    if how == 'square':
        return square(design, palette, rng)
    all_ = [(prop, spec) for k, item in enumerate(items) for prop, spec in several(item, rng, palette, 100 * k + design.get('seed', 1))]
    all_ += fresh(design, rng, palette)
    out = []
    if how == 'ring' and len(all_) > 1 and (middle := next((q for q in all_ if q[1].get('place') == 'centre'), None)):
        rest = [q for q in all_ if q is not middle]      # the others stand around it
        wide = max(max(reach(prop)) for prop, _ in rest)
        far = max(max(reach(middle[0])) + wide * 1.25, wide * 1.12 / math.sin(math.pi / max(3, len(rest))), design.get('apart', 0) / 2 / math.sin(math.pi / max(3, len(rest))))
        out = [(middle[0], 0, 0, 0, middle[1])]
        for i, (prop, spec) in enumerate(rest):
            a = math.pi / 4 + TAU * i / len(rest)
            out.append((prop, far * math.cos(a), far * math.sin(a), inward(far * math.cos(a), far * math.sin(a)), spec))
    elif len(all_) == 1:
        out = [(all_[0][0], 0, 0, 0, all_[0][1])]
    elif how == 'row' or how == 'single':
        x, last = 0, None
        for prop, spec in all_:
            low, high = span(prop)
            gap = .1 * (high.x - low.x) + .1 * min(1, high.x - low.x)
            if last is not None:
                x = max(x, last + design.get('apart', 0) + low.x)
            last = x - low.x
            out.append((prop, x - low.x, 0, 0, spec))
            x += high.x - low.x + gap
        middle = (x - gap) / 2
        out = [(prop, a - middle, b, c, spec) for prop, a, b, c, spec in out]
    elif how == 'ring':
        wide = max(max(reach(prop)) for prop, _ in all_)
        far = max(wide * 1.15 / math.sin(math.pi / max(3, len(all_))), wide * 1.6, design.get('apart', 0) / 2 / math.sin(math.pi / max(3, len(all_))))
        for i, (prop, spec) in enumerate(all_):
            a = math.pi / 2 + TAU * i / len(all_)
            x, y = far * math.cos(a), far * math.sin(a)
            out.append((prop, x, y, inward(x, y), spec))
    else:                                     # a loose group, dense in the middle
        sizes = [max(reach(prop)) * (1.03 if spec['model'] == 'tree' else 1.1) for prop, spec in all_]
        order = sorted(range(len(all_)), key=lambda i: -sizes[i])
        best = None
        for attempt in range(48):             # a loose group in which none hides behind another, from any of the four sides
            yard, spread, start = Yard(1e6), .42 + .016 * attempt, attempt * .7 + design.get('seed', 1)
            for i in order:
                k = 0
                while not yard.fits(*(spot := (spread * sizes[i] * math.sqrt(k) * math.cos(k * 2.4 + start) * 1.1, spread * sizes[i] * math.sqrt(k) * math.sin(k * 2.4 + start) * .95)), sizes[i]):
                    k += 1
                yard.take(*spot, sizes[i])
            seen = 1
            for a in (-.49, 1.08):            # sideways and in depth, as the camera has it
                c, s = math.cos(a), math.sin(a)
                for m, (x, y, p) in enumerate(yard.taken):
                    for u, v, q in yard.taken[m + 1:]:
                        seen = min(seen, math.hypot((x - u) * c + (y - v) * s, .5 * ((y - v) * c - (x - u) * s)) / (p + q))
            wide = max(math.hypot(x, y) + p for x, y, p in yard.taken) / sum(sizes)
            if best is None or seen - .22 * wide > best[0]:
                best = seen - .22 * wide, list(yard.taken)
        near = min(math.hypot(x - u, y - v) for m, (x, y, _) in enumerate(best[1]) for u, v, _ in best[1][m + 1:])
        wider = max(1, design.get('apart', 0) / near)
        for i, (x, y, _) in zip(order, best[1]):
            prop, spec = all_[i]
            free = spec['model'] in ('tree', 'bush', 'rock', 'grass', 'mushroom')
            out.append((prop, x * wider, y * wider, rng.uniform(0, TAU) if free else rng.uniform(-.3, .3), spec))
    if design.get('spread') and len(out) > 1:     # as far apart as the space he named
        def across(k):
            return max(max(q[i] * k + max(reach(q[0])) for q in out) - min(q[i] * k - max(reach(q[0])) for q in out) for i in (1, 2))
        low, high = 1, 60
        for _ in range(40):
            k = (low + high) / 2
            low, high = (k, high) if across(k) < design['spread'] else (low, k)
        out = [(prop, x * low, y * low, turn, spec) for prop, x, y, turn, spec in out]
    if design.get('ground', 'none') != 'none':
        far = [max(abs(q[1 + i]) + max(reach(q[0])) for q in out) * 2.15 + .8 for i in (0, 1)]
        across, deep = max(design.get('across') or 0, far[0]), max(design.get('across') or 0, far[1], .45 * far[0])
        p = Prop(7, palette)
        terrain(p, across, deep, GROUNDS[design['ground']], paving=design.get('paving') or 'b9b3aa', taken=[(x, y, max(reach(prop))) for prop, x, y, _, _ in out])
        out.insert(0, (p, 0, 0, 0, dict(model='ground')))
    return out


def square(design, palette, rng):
    """A place where people live: something in the middle, houses around it that look at it, ways out, and life in between."""
    seed = design.get('seed', 1)
    todo = [(prop, spec) for k, item in enumerate(design.get('items', [])) for prop, spec in several(item, rng, palette, 100 * k + seed)]
    todo += fresh(design, rng, palette)
    solid = []

    def stands(prop, x, y, turn):
        """True if it cuts into nothing that is there. Then it counts for the next one."""
        for q in out[len(solid):]:
            solid.append(placed(*q[:4]))
        tree = placed(prop, x, y, turn)
        return not any(tree.overlap(other) for other in solid)
    named = {spec['model'] for _, spec in todo}
    out = []

    def draw(test, one=False):
        got = [q for q in todo if test(q[1])]
        got = got[:1] if one else got
        for q in got:
            todo.remove(q)
        return got
    middle = draw(lambda s: s['model'] in MIDDLE[:3] and s.get('place') == 'centre', True)
    if sum(s['model'] in MIDDLE[:3] for _, s in todo) != 1 and not middle:
        middle = draw(lambda s: s.get('place') == 'centre', True)
    if not middle and not named & set(MIDDLE) and design.get('fill', True):
        spec = dict(model='planter', kind='bed', size={'width': 3}, filler=True)
        middle = [(build(spec, palette), spec)]
    for name in MIDDLE:
        if not middle and sum(s['model'] == name for _, s in todo) == 1:
            middle = draw(lambda s, name=name: s['model'] == name, True)
    if design.get('homes') and not any(s.get('kind') != 'chapel' for _, s in todo if s['model'] == 'house') and (design.get('across') or 20) > 18:
        like = next((s.get('colors') or {} for _, s in todo if s['model'] in BUILDINGS), {})     # he named no houses, but it is a village
        roof = design.get('roofs') or ([mix(like['roof'], c, .25) for c in ('b8513a', '4a6d8c', 'e8d9b0')] if 'roof' in like else ['b8513a', 'a8743a', '4a6d8c', '7d8c3f'])
        if design.get('walls'):
            like = dict(like, walls=design['walls'])
        same = {k: v for k, v in like.items() if k in ('walls', 'beams', 'stone', 'door')}
        todo += [(build(dict(model='house', seed=seed + 60 + i, colors=dict(same, roof=roof[i % len(roof)])), palette), dict(model='house', filler=True))
                 for i in range(max(0, min(5, int((design.get('across') or 27) / 9)) - sum(s['model'] in BUILDINGS for _, s in todo)))]
    homes = draw(lambda s: s['model'] in BUILDINGS)
    gates = draw(lambda s: s['model'] == 'arch')
    bridges = draw(lambda s: s['model'] == 'bridge')
    core = max(reach(middle[0][0])) if middle else 0
    wide = [reach(prop) for prop, _ in homes]
    deep = max((d for _, d in wide), default=0)
    need = sum(2 * w + 1.6 for w, _ in wide) / math.radians(292) if homes else 0
    around = max(need, core + 3.4 + deep) if homes else core + 3.4
    across = design.get('across') or max(16, 2 * (around + deep + 2.2))
    half = across / 2
    if homes:
        limit = half - deep - .5
        if around > limit:                    # houses too big for the place he named: smaller ones, all by the same amount
            k = max(.35, min(1, (half - .5) / (around + deep + .3)))
            for prop, _ in homes:
                stretch(prop, (k, k, k))
            if middle and core > .3 * half:
                q = .3 * half / core
                stretch(middle[0][0], (q, q, q))
                core *= q
            wide, deep, around = [(w * k, d * k) for w, d in wide], deep * k, min(limit + deep * (1 - k), max(need * k, core + 2 + deep * k))
        else:
            around = min(limit, max(around, .64 * half))
            k = min(1.4, .3 * half / deep, (around - max(core + 2, .38 * half) - .5) / deep, .98 * around * math.radians(292) / max(.1, sum(2 * w + 1.4 for w, _ in wide)))
            if k > 1.08 and not any(s.get('size') for _, s in homes):      # a wide place gets larger houses
                for prop, _ in homes:
                    stretch(prop, (k, k, k))
                wide, deep = [(w * k, d * k) for w, d in wide], deep * k
    plaza = max(core + 1, around - deep - .5) if homes else max(core + 2.2, .55 * half)
    total = len(homes)
    arc = math.radians(292)
    gap = min(arc / max(1, total - 1) if total > 1 else 0, math.radians(78) if total > 2 else math.radians(95))
    angles = [math.pi / 2 + (i - (total - 1) / 2) * gap for i in range(total)]
    front = -math.pi / 2
    way = max(1.5, min(2.6, .07 * across))
    lanes = [(front, way)]
    spaces = [(a + b) / 2 for a, b in zip(angles, angles[1:])]
    if total and gap * around - 2 * max(w for w, _ in wide) > way + .4 or not total:
        lanes += [(a, way * .8) for a in ((spaces[0], spaces[-1]) if len(spaces) > 1 else spaces or (0, math.pi))]
    yard = Yard(half - .3, lanes)
    if middle:
        prop, spec = middle[0]
        out.append((prop, 0, 0, 0, spec))
        yard.take(0, 0, core + .5)
    for (prop, spec), a, (w, d) in zip(sorted(homes, key=lambda q: q[1]['model'] == 'house'), sorted(angles, key=lambda a: abs(a - math.pi / 2)), sorted(wide, reverse=True)):
        w, d = reach(prop)
        x, y = around * math.cos(a), around * math.sin(a)
        out.append((prop, x, y, inward(x, y), spec))
        for k in ((-1, 0, 1) if w > d * 1.05 else (0,)):       # a long house is three circles side by side
            q = inward(x, y)
            r = min(w, d) * .96 if k == 0 or w > d * 1.05 else max(w, d)
            yard.take(x + k * (w - r) * math.cos(q), y + k * (w - r) * math.sin(q), r)
    stream = None
    for prop, spec in bridges:                # over water, on the way in
        w, d = reach(prop)
        y = -(half - w - .3)
        y = min(y, -(plaza + w * .75)) if plaza + w * .75 < half - .6 else y
        stream = (y, max(1.2, w * 1.05))
        out.append((prop, 0, y, math.pi / 2, spec))
        yard.take(0, y, w)
        for x in range(-int(half), int(half) + 1):
            yard.take(x, y, stream[1] * .5)
    for i, (prop, spec) in enumerate(gates):
        a = lanes[i % len(lanes)][0] if not bridges else lanes[(i + 1) % len(lanes)][0]
        far = min(plaza + .6, half - 1)
        x, y = far * math.cos(a), far * math.sin(a)
        out.append((prop, x, y, inward(x, y), spec))
        yard.take(x, y, max(reach(prop)))

    def ringed(things, far, start, tight=1.0, face=True):
        """Around the middle, evenly, each moved on until it stands free."""
        for i, (prop, spec) in enumerate(things):
            r = max(reach(prop)) * tight
            base = start + TAU * i / len(things)
            for far_ in (far - r, far - r - .8, far - r + .9, far + r + .5, half - r - .6, far * .5):
                spot = next(((far_ * math.cos(base + q), far_ * math.sin(base + q)) for k in range(37) for q in (math.radians(5 * (k // 2 + k % 2) * (1 if k % 2 else -1)),)
                             if yard.fits(far_ * math.cos(base + q), far_ * math.sin(base + q), r, spec['model'] != 'lantern')
                             and stands(prop, far_ * math.cos(base + q), far_ * math.sin(base + q), inward(math.cos(base + q), math.sin(base + q)) if face else 0)), None)
                if spot:
                    break
            else:
                raise ValueError(f"No free place for {spec['model']}. Use fewer things or a larger place.")
            yard.take(*spot, r)
            out.append((prop, *spot, inward(*spot) if face else 0, spec))
    big = draw(lambda s: s['model'] in ('stall', 'cart', 'fountain', 'well', 'statue', 'campfire', 'new', 'tent'))
    ringed(big, plaza, math.radians(-145) if len(big) != 2 else math.radians(200), .9)
    ringed(draw(lambda s: s['model'] in ('bench', 'table')), max(core + 2, plaza * .74), math.radians(-60), .8)
    lamps = draw(lambda s: s['model'] in ('lantern', 'torch'))
    if not lamps and not named & {'lantern', 'torch'} and design.get('fill', True):
        lamps = [(build(dict(model='lantern', kind='post', seed=5), palette), dict(model='lantern', filler=True)) for _ in range(4)]
    ringed(lamps, plaza - .1, math.radians(-68), .9)
    ringed(draw(lambda s: s['model'] in ('planter', 'sign', 'pedestal', 'rune', 'orb', 'arch')), plaza - .4, math.radians(-110), .85)
    trees = draw(lambda s: s['model'] in ('tree', 'bush', 'rock', 'grass', 'mushroom'))
    rest = draw(lambda s: True)
    ringed(rest, plaza - .3, math.radians(-30), .9)

    def scatter(things, near, tight, tries=260):
        for prop, spec in things:
            r = max(reach(prop)) * tight
            for _ in range(tries):
                a, far = rng.uniform(0, TAU), rng.uniform(near, half * 1.05)
                x, y = far * math.cos(a), far * math.sin(a)
                if yard.fits(x, y, r) and (not stream or abs(y - stream[0]) > stream[1] / 2 + r) and stands(prop, x, y, a):
                    yard.take(x, y, r)
                    out.append((prop, x, y, a, spec))
                    break
            else:
                if not spec.get('filler'):
                    ringed([(prop, spec)], half - .5, rng.uniform(0, TAU), tight, False)
    scatter(trees, plaza + .5, .62)
    if design.get('fill', True):
        leaves = {'sand': ('palm', '9aa84a'), 'snow': ('pine', '2f7d55')}.get(design.get('ground'), ('oak', '5f9e3d'))
        extra = []
        if 'tree' not in named:
            extra += [dict(model='tree', kind=leaves[0], colors={'leaves': leaves[1]}, size={'height': rng.uniform(3, 4.2) * min(1.3, max(.8, half / 12))}, options=dict(snow=design.get('ground') == 'snow'))
                      for _ in range(int(3 + half / 3 + half * half * .025))]
        extra += [dict(model='bush', kind='round', size={'height': rng.uniform(.5, .85)}) for _ in range(int(4 + half / 2 + half * half * .02)) if 'bush' not in named]
        extra += [dict(model='rock', kind='boulder', size={'height': rng.uniform(.3, .6)}) for _ in range(3) if 'rock' not in named]
        goods_ = [dict(model='barrel'), dict(model='crate', size={'height': .75}), dict(model='barrel'), dict(model='crate', size={'height': .55}), dict(model='planter', kind='pot'), dict(model='planter', kind='pot')]
        goods_ = [q for q in goods_ if q['model'] not in named]
        for i, spec in enumerate(goods_):     # beside the doors and the stall
            hosts = [(x, y, prop) for prop, x, y, _, s in out if s['model'] in ('house', 'stall')]
            if hosts:
                prop = build(dict(spec, seed=i + 1), palette)
                x, y, host = hosts[(i // 2) % len(hosts)]
                w, d = reach(host)
                a, r = inward(x, y), max(reach(prop)) * .75
                for side in (w * .62, -w * .72, w * .8, -w * .9, w + r, -w - r):
                    for ahead in (d + r + .1, d + r + .5):
                        spot = (x + side * math.cos(a) + ahead * math.sin(a), y + side * math.sin(a) - ahead * math.cos(a))
                        way = a + .3 * (-1) ** i
                        if yard.fits(*spot, 0) and stands(prop, *spot, way):
                            break
                    else:
                        continue
                    yard.take(*spot, r)
                    out.append((prop, *spot, way, dict(spec, filler=True)))
                    break
        if not named & {'fence', 'planter'}:  # a front garden or two: a fence with flowers behind it
            for prop, x, y, turn, s in [q for q in out if q[4]['model'] == 'house'][:4]:
                w, d = reach(prop)
                for side in (-1, 1):
                    long = min(3.2, .2 * half)
                    px, py = x + side * (w + long * .55) * math.cos(turn), y + side * (w + long * .55) * math.sin(turn)
                    if yard.fits(px, py, long * .5):
                        rail = build(dict(model='fence', kind='picket', seed=3, size={'width': long, 'height': .8}), palette)
                        bed = build(dict(model='planter', kind='box', seed=side + 3, size={'width': long * .7}), palette)
                        spot = (px + d * .7 * math.sin(turn), py - d * .7 * math.cos(turn), turn)
                        if stands(rail, *spot) and stands(bed, px + .2 * math.sin(turn), py - .2 * math.cos(turn), turn):
                            yard.take(px, py, long * .5)
                            out.append((rail, *spot, dict(model='fence', filler=True)))
                            out.append((bed, px + .2 * math.sin(turn), py - .2 * math.cos(turn), turn, dict(model='planter', filler=True)))
                            break
        scatter([(build(dict(spec, seed=20 + i), palette), dict(spec, filler=True)) for i, spec in enumerate(extra)], plaza + .4, .66, 60)
    p = Prop(7, palette)
    ground = design.get('ground') if design.get('ground') not in (None, 'none') else 'cobble'
    terrain(p, across, across, GROUNDS[ground], plaza, core * .96 if middle and middle[0][1]['model'] in ('fountain', 'well') else 0, lanes, design.get('paving') or 'b9b3aa', stream, yard.taken)
    out.insert(0, (p, 0, 0, 0, dict(model='ground')))
    return out
