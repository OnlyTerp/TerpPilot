"""Install this file in Blender. Only Blender's main thread touches the open scene.

A local mailbox carries data, not scripts, paths, operator names or expressions.
Blender's operator history owns undo, including edits to unsaved scenes.
"""
from array import array
import base64
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import json
import math
import os
from pathlib import Path
import re
import secrets
import tempfile
import time

import bmesh
import bpy
from bpy.app.handlers import persistent
from bpy_extras import view3d_utils
from mathutils import Euler, Matrix, Vector

bl_info = {
    'name': 'TerpPilot', 'author': 'TerpPilot', 'version': (0, 2, 0), 'blender': (4, 2, 0),
    'description': 'Voice edits to a game mesh from TerpPilot for Windows', 'category': 'Object',
}

COLORS = {'red': (1, .02, .02), 'blue': (.01, .08, .9), 'green': (.02, .65, .03), 'yellow': (1, .8, .01),
          'orange': (1, .2, .01), 'white': (1, 1, 1), 'black': (.005,) * 3, 'purple': (.4, .02, .8),
          'pink': (1, .25, .5), 'brown': (.28, .08, .03), 'gray': (.3,) * 3, 'grey': (.3,) * 3,
          'silver': (.75, .77, .8), 'gold': (1, .65, .08)}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(cmd, low, high):
    value = cmd['value']
    require(type(value) in (float, int) and low <= value <= high and value != 0, 'Give a smaller nonzero amount.')
    return value


def distance(ctx, cmd, low=-10000):
    value = number(cmd, low, 10000)
    return value / ctx.scene.unit_settings.scale_length if cmd['metric'] else value


def single(ctx):
    obj = ctx.active_object
    require(obj and obj.type == 'MESH' and obj.select_get() and len(ctx.selected_objects) == 1,
            'Select just one mesh in Blender first.')
    require(obj.visible_get() and len(obj.data.vertices), 'Select a visible mesh with vertices.')
    return obj


def pointed(ctx, hwnd):
    # Win32 has its origin at top left, Blender at bottom left. Use the actual client size for DPI scaling.
    user = ctypes.windll.user32
    point, rect = wintypes.POINT(), wintypes.RECT()
    require(user.GetCursorPos(ctypes.byref(point)) and user.ScreenToClient(hwnd, ctypes.byref(point)) and
            user.GetClientRect(hwnd, ctypes.byref(rect)) and rect.right and rect.bottom, 'I cannot locate the pointer.')
    x = point.x * ctx.window.width / rect.right
    y = ctx.window.height - 1 - point.y * ctx.window.height / rect.bottom
    for area in ctx.screen.areas:
        if area.type != 'VIEW_3D' or area.spaces.active.region_quadviews or area.spaces.active.local_view:
            continue
        for region in area.regions:
            if region.type != 'WINDOW' or not (region.x <= x < region.x + region.width and region.y <= y < region.y + region.height):
                continue
            at, view = (x - region.x, y - region.y), area.spaces.active.region_3d
            start = view3d_utils.region_2d_to_origin_3d(region, view, at)
            ray = view3d_utils.region_2d_to_vector_3d(region, view, at)
            hit = ctx.scene.ray_cast(ctx.evaluated_depsgraph_get(), start, ray)[4]
            if hit and hit.visible_get(viewport=area.spaces.active):
                return hit
    raise ValueError('Point at a mesh in a normal 3D viewport, or select it by name.')


def select(ctx, cmd, hwnd):
    if cmd['action'] == 'point':
        obj = pointed(ctx, hwnd)
    else:
        name = cmd['name'].casefold()
        matches = [o for o in ctx.selectable_objects if o.name.casefold() == name]
        require(len(matches) == 1, 'I need one exact, visible object name from the Outliner.')
        obj = matches[0]
    require(obj.type == 'MESH' and obj in ctx.selectable_objects, 'That is not a selectable mesh.')
    for old in ctx.selected_objects:
        old.select_set(False)
    obj.select_set(True)
    ctx.view_layer.objects.active = obj
    require(single(ctx) == obj, 'Blender did not select that mesh.')
    return 'Selected the mesh.'


def transform(ctx, obj, cmd):
    action, axis = cmd['action'], cmd['axis']
    require(not (obj.parent or obj.children or obj.constraints or obj.animation_data),
            'Select a static prop without parents, children or constraints.')
    if action == 'scale':
        factor = number(cmd, .001, 100)
        axes = ['XYZ'.index(axis)] if axis else range(3)
        require(not any(obj.lock_scale[i] for i in axes), 'That scale axis is locked.')
        for i in axes:
            obj.scale[i] *= factor
        return 'Scale is now ' + ', '.join(f'{v:g}' for v in obj.scale) + '.'
    i = 'XYZ'.index(axis)
    if action == 'move':
        require(not obj.lock_location[i], 'That location axis is locked.')
        obj.location[i] += distance(ctx, cmd)
        return f'{axis} is now {obj.location[i]:g}.'
    require(not any(obj.lock_rotation), 'Unlock the rotation axes first.')
    angle = math.radians(number(cmd, -3600, 3600))
    matrix = Matrix.Rotation(angle, 4, axis) @ obj.matrix_world
    matrix.translation = obj.matrix_world.translation
    obj.matrix_world = matrix
    ctx.view_layer.update()
    require(all((a - b).length < .001 for a, b in zip(matrix.col, obj.matrix_world.col)), 'Check the rotation in Blender.')
    return f"Rotated {cmd['value']:g} degrees around world {axis}."


def topology(ctx, obj, cmd):
    edit = obj.mode == 'EDIT'
    require(not obj.data.shape_keys, 'Choose a prop without shape keys.')
    bm = bmesh.from_edit_mesh(obj.data) if edit else bmesh.new()
    try:
        if not edit:
            bm.from_mesh(obj.data)
        before = len(bm.verts)
        if cmd['action'] == 'extrude':
            if cmd['top']:
                world = obj.matrix_world
                top = max((world @ v.co).z for v in bm.verts)
                faces = [f for f in bm.faces if all(abs((world @ v.co).z - top) < .00001 for v in f.verts)]
                delta = world.to_3x3().inverted() @ Vector((0, 0, distance(ctx, cmd)))
            else:
                require(edit, 'Select a face in Edit Mode first, or say extrude the top face.')
                faces = [f for f in bm.faces if f.select and not f.hide]
            require(len(faces) == 1 and not faces[0].hide, 'I need just one visible face to extrude.')
            face = faces[0]
            if not cmd['top']:
                # Face normals and displacements transform differently with nonuniform scale.
                inverse = obj.matrix_world.to_3x3().inverted()
                normal = inverse.transposed() @ face.normal
                require(normal.length > 0, 'The face has no normal.')
                delta = inverse @ (normal.normalized() * distance(ctx, cmd))
            region = bmesh.ops.extrude_face_region(bm, geom=[face, *face.edges])['geom']
            bmesh.ops.translate(bm, verts=[v for v in region if isinstance(v, bmesh.types.BMVert)], vec=delta)
            if edit:
                for f in bm.faces:
                    f.select_set(False)
                for f in region:
                    if isinstance(f, bmesh.types.BMFace):
                        f.select_set(True)
        else:
            require(edit, 'Select the edges in Edit Mode, or say bevel this in Object Mode.')
            edges = [e for e in bm.edges if e.select and not e.hide]
            require(edges, 'Select edges to bevel first.')
            bmesh.ops.bevel(bm, geom=edges, offset=distance(ctx, cmd, 0), segments=cmd['segments'], affect='EDGES', clamp_overlap=True)
        require(len(bm.verts) > before, 'Blender could not change those edges or faces.')
        bm.normal_update()
        if edit:
            bmesh.update_edit_mesh(obj.data)
        else:
            bm.to_mesh(obj.data)
        return f'The mesh now has {len(bm.verts)} vertices.'
    finally:
        if not edit:
            bm.free()


def finish(obj, cmd):
    color, style = cmd['color'], cmd['finish']
    rgba = (*COLORS[color], 1)
    mat = bpy.data.materials.new('Prop ' + color.title())
    mat.use_nodes = True
    mat.diffuse_color = rgba
    mat.metallic = float(style in ('metal', 'metallic') or color in ('gold', 'silver'))
    mat.roughness = {'matte': .9, 'glossy': .12}.get(style, .4)
    inputs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs
    inputs['Base Color'].default_value = rgba
    inputs['Metallic'].default_value = mat.metallic
    inputs['Roughness'].default_value = mat.roughness
    obj.data.materials.append(mat)
    obj.active_material_index = len(obj.material_slots) - 1
    for face in obj.data.polygons:
        face.material_index = obj.active_material_index
    require(obj.active_material == mat, 'Blender did not assign that material.')
    return f'Assigned a new {color} material to the mesh.'


def bounds(obj):
    points = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return sum(points, Vector()) / 8, points


def prepare(obj, cmd):
    require(not (obj.parent or obj.children or obj.constraints or obj.animation_data or obj.modifiers or obj.data.shape_keys),
            'Apply only to a static prop without parents, children, modifiers or shape keys.')
    require(min(map(abs, obj.scale)) > 1e-6 and not any(obj.lock_scale) and not any(obj.lock_location), 'Check for zero scale or locked axes.')
    require(tuple(obj.delta_scale) == (1, 1, 1) and not obj.delta_location.length, 'Clear delta transforms first.')
    matrix = obj.matrix_world.copy()
    if cmd['action'] != 'apply':
        pivot, _ = bounds(obj)
        if cmd.get('bottom', True):
            pivot.z = min((matrix @ v.co).z for v in obj.data.vertices)
        obj.location = pivot
    if cmd['action'] != 'origin':
        obj.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    bake = obj.matrix_world.inverted() @ matrix
    obj.data.transform(bake)
    if bake.determinant() < 0:
        obj.data.flip_normals()
    obj.data.update()
    return f'Origin at {tuple(round(v, 4) for v in obj.location)}, scale {tuple(round(v, 4) for v in obj.scale)}.'


def unwrap(obj):
    require(obj.data.polygons and not any(v.hide for v in obj.data.vertices), 'Unhide the mesh and check it has faces.')
    layers = obj.data.uv_layers
    layer = layers.new(name='Game UV', do_init=False)
    require(layer, 'Blender has no room for another UV map.')
    layers.active = layer
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        require('FINISHED' in bpy.ops.uv.smart_project(island_margin=.02), 'Smart UV Project could not unwrap this mesh.')
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    require(any(v.uv.length for v in layers.active.data), 'The new UV map is empty.')
    layers.active.active_render = True
    return 'Unwrapped the mesh into a new UV map.'


def camera(ctx, obj):
    scene = ctx.scene
    cam = scene.camera
    if not cam:
        cam = bpy.data.objects.new('Prop camera', bpy.data.cameras.new('Prop camera'))
        scene.collection.objects.link(cam)
        scene.camera = cam
    require(cam.is_editable and cam.type == 'CAMERA' and cam.data.type == 'PERSP'
            and not (cam.constraints or cam.animation_data or cam.parent or cam.children or cam.data.shift_x or cam.data.shift_y
                     or any(cam.lock_location) or any(cam.lock_rotation)),
            'Use an unlocked perspective camera without lens shift, animation, constraints or parenting.')
    center, points = bounds(obj.evaluated_get(ctx.evaluated_depsgraph_get()))
    radius = max((p - center).length for p in points)
    direction = (cam.location - center).normalized() if (cam.location - center).length else Vector((1, -1, .7)).normalized()
    frame = cam.data.view_frame(scene=scene)[0]
    half_angle = math.atan2(min(abs(frame.x), abs(frame.y)), abs(frame.z))
    dist = 1.15 * radius / math.sin(half_angle)
    require(dist + radius < cam.data.clip_end and dist - radius > cam.data.clip_start, 'Adjust the camera clipping range first.')
    cam.matrix_world = Matrix.Translation(center + direction * dist) @ (-direction).to_track_quat('-Z', 'Y').to_matrix().to_4x4()
    ctx.view_layer.update()
    require((center - cam.location).angle(cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))) < .001, 'Check the camera aim.')
    return 'Framed the prop with the scene camera.'


def triangles(mesh):
    return len(mesh.loops) - 2 * len(mesh.polygons)


def inspect(ctx, obj):
    mesh = obj.evaluated_get(ctx.evaluated_depsgraph_get()).data
    count = triangles(mesh)
    budget = 'over' if count > 20000 else 'within'
    scale = 'unapplied' if any(abs(v - 1) > .00001 for v in obj.scale) else 'applied'
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        open_edges = sum(not e.is_manifold for e in bm.edges)
        inconsistent = sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
        if inconsistent:
            normals = f'inconsistent normals along {inconsistent} edges'
        elif open_edges:
            normals = f'{open_edges} open or non-manifold edges; cannot confirm outward normals'
        elif bm.calc_volume(signed=True) < 0:
            normals = 'negative signed volume; check inward normals'
        else:
            normals = 'no obvious winding problems with normals'
    finally:
        bm.free()
    return f'{count:,} triangles, {budget} the general Roblox limit of 20,000. Scale {scale}; {normals}.'


def edit(ctx, cmd, hwnd):
    act = cmd['action']
    require(ctx.mode == 'OBJECT' or ctx.mode == 'EDIT_MESH' and act in ('extrude', 'bevel'), 'Switch to Object Mode for that edit.')
    if act in ('point', 'select'):
        return select(ctx, cmd, hwnd)
    obj = single(ctx)
    require(obj.is_editable and len(obj.users_scene) == 1, 'Select a local, editable object used in just this scene.')
    if act in ('move', 'rotate', 'scale'):
        return transform(ctx, obj, cmd)
    if act == 'rename':
        name = cmd['name']
        require(re.fullmatch(r'[\w][\w. -]{0,60}', name) and len(name.encode()) <= 63 and name not in bpy.data.objects, 'Use a new, short object name.')
        obj.name = name
        require(obj.name == name, 'Blender changed the name. Check the Outliner.')
        return 'Renamed the object.'
    if act == 'camera':
        return camera(ctx, obj)
    if act == 'mirror':
        axis = 'XYZ'.index(cmd['axis'])
        mod = obj.modifiers.new('Prop mirror', 'MIRROR')
        mod.use_axis = tuple(i == axis for i in range(3))
        return f"Mirror modifier on {'XYZ'[list(mod.use_axis).index(True)]}."
    if act == 'bevel':
        require(1 <= cmd['segments'] <= 12, 'Use one to twelve bevel segments.')
        if ctx.mode == 'OBJECT' and not cmd['edges']:
            width = distance(ctx, cmd, 0)
            mod = obj.modifiers.new('Prop bevel', 'BEVEL')
            mod.width, mod.segments = width, cmd['segments']
            return f'Bevel modifier, width {mod.width:g}, {mod.segments} segments.'
    require(obj.data.is_editable and obj.data.users == 1, 'Make this mesh single-user first so other props do not change.')
    if act in ('extrude', 'bevel'):
        return topology(ctx, obj, cmd)
    if act in ('apply', 'origin', 'prepare'):
        return prepare(obj, cmd)
    if act == 'uv':
        return unwrap(obj)
    if act == 'material':
        return finish(obj, cmd)
    if act == 'low':
        graph = ctx.evaluated_depsgraph_get()
        before = triangles(obj.evaluated_get(graph).data)
        require(before >= 8, 'Too few triangles to simplify reliably.')
        mod = obj.modifiers.new('Low poly', 'DECIMATE')
        mod.ratio = .5
        mod.use_collapse_triangulate = True
        ctx.view_layer.update()
        after = triangles(obj.evaluated_get(graph).data)
        if after >= before:
            obj.modifiers.remove(mod)
            raise ValueError('Decimate could not reduce this mesh.')
        for face in obj.data.polygons:
            face.use_smooth = False
        return f'Flat shaded, down from {before} to {after} triangles. The modifier is adjustable.'
    raise ValueError('Unknown Blender edit.')


def preview(scene, path):
    require(scene.camera and scene.camera.type == 'CAMERA', 'Aim a camera first.')
    r = scene.render
    # Never run a compositor File Output node or write to the project's configured destination.
    settings = [(r, 'engine', 'CYCLES'), (r, 'use_compositing', False), (r, 'use_sequencer', False),
                (r, 'use_stamp', False), (r, 'resolution_percentage', 100), (r, 'resolution_x', 480),
                (r, 'resolution_y', 270), (scene.cycles, 'samples', 2), (scene.cycles, 'use_denoising', False),
                (scene.cycles, 'device', 'CPU'), (r.image_settings, 'file_format', 'PNG')]
    saved = []
    try:
        for target, key, value in settings:
            saved.append((target, key, getattr(target, key)))
            setattr(target, key, value)
        require('FINISHED' in bpy.ops.render.render(write_still=False), 'The preview did not finish.')
        bpy.data.images['Render Result'].save_render(str(path), scene=scene)
    finally:
        for target, key, value in reversed(saved):
            setattr(target, key, value)


def output(ctx, cmd):
    require(ctx.mode == 'OBJECT', 'Switch to Object Mode first.')
    render = cmd['action'] == 'render'
    fmt = 'png' if render else cmd['format']
    require(render or fmt in ('fbx', 'glb'), 'Choose FBX or GLB.')
    folder = Path.home() / 'TerpPilot Exports'
    folder.mkdir(exist_ok=True)
    name = 'Preview' if render else re.sub(r'[^\w -]', '_', single(ctx).name)[:50]
    path = folder / f'{name}-{secrets.token_hex(5)}.{fmt}'
    require(not path.exists(), 'That file already exists.')
    if render:
        preview(ctx.scene, path)
    elif fmt == 'fbx':
        result = bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'MESH'},
                                          bake_anim=False, use_mesh_modifiers=True, path_mode='STRIP',
                                          apply_scale_options='FBX_SCALE_UNITS', axis_up='Y',
                                          axis_forward='Z' if cmd['engine'] == 'roblox' else '-Z')
        require('FINISHED' in result, 'The FBX export did not finish.')
    else:
        result = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True,
                                           export_apply=True, export_animations=False, export_yup=True)
        require('FINISHED' in result, 'The GLB export did not finish.')
    with path.open('rb') as f:
        require(f.read(16).startswith({'png': b'\x89PNG', 'fbx': b'Kaydara FBX', 'glb': b'glTF'}[fmt]),
                'I could not verify the exported file.')
    return f'Saved {path.name} in TerpPilot Exports in your home folder.'


# Conservative whole-asset budgets, not engine import guarantees.
LIMITS = {'roblox': 20000, 'unity': 60000, 'godot': 40000, '': 20000}
pending_asset = {}


def validate_design(design, engine):
    require(engine in LIMITS, 'Unknown game target.')
    parts, motion = design['parts'], design['motion']
    require(1 <= len(parts) <= 128, 'Use at most 128 expanded solids.')
    for row in parts:
        name, shape, color, moving, *coords = row
        require(re.fullmatch(r'[\w.-]{1,40}', name) and type(moving) is bool and
                shape in ('box', 'roof', 'cylinder', 'stump', 'cone', 'ball', 'gem', 'ring', 'arch', 'curve') and
                re.fullmatch('[0-9a-f]{6}m?', color), 'Use a short name, a listed shape and six hex digits.')
        require(len(coords) == 9 and all(type(x) in (int, float) and abs(x) <= 360 for x in coords)
                and all(.001 <= x <= 150 for x in coords[3:6]), 'Check the dimensions in metres.')
    require(bool(motion) == any(r[3] for r in parts), 'Use + on the moving parts and supply one motion.')
    if motion:
        kind, axis, amount, *pivot = motion
        require(kind in ('open', 'turn', 'swing', 'hover') and axis in ('X', 'Y', 'Z') and len(pivot) == 3 and
                all(type(x) in (float, int) and abs(x) <= 360 for x in [amount, *pivot]) and
                0 < abs(amount) <= (10 if kind == 'hover' else 360), 'Check motion and pivot.')


def extent(points):
    axes = tuple(zip(*points))
    return Vector(tuple(map(min, axes))), Vector(tuple(map(max, axes)))


def seat(design):
    # Move disconnected stacks together. A vertical gap under a trunk should
    # not be fixed by dropping each leaf independently or stretching the trunk.
    parts, motion = design['parts'], design['motion']
    boxes = []
    for row in parts:
        x, y, z, w, d, h, *angles = row[4:]
        rotation = Euler(tuple(map(math.radians, angles))).to_matrix()
        half = Vector(tuple(sum(abs(a) * b for a, b in zip(axis, (w, d, h))) / 2 for axis in rotation))
        center = Vector((x, y, z + h/2))
        boxes.append((center - half, center + half))
    if not motion or motion[0] != 'hover':
        remaining = set(range(len(parts)))
        pivot_shift = None
        while remaining:
            first = min(remaining, key=lambda i: boxes[i][0].z)
            remaining.remove(first)
            stack = [first]
            for i in stack:
                lo, hi = boxes[i]
                touching = [j for j in remaining if all(lo[k] <= boxes[j][1][k] + .0001 and
                                                        boxes[j][0][k] <= hi[k] + .0001 for k in range(3))]
                stack.extend(touching)
                remaining.difference_update(touching)
            gap = boxes[first][0].z
            for i in stack:
                low, _ = boxes[i]
                for j, (_, high) in enumerate(boxes):
                    if j not in remaining and j not in stack and high.z < low.z and all(
                            low[k] < high[k] and boxes[j][0][k] < boxes[i][1][k] for k in (0, 1)):
                        gap = min(gap, low.z - high.z)
            for i in stack:
                parts[i][6] -= gap
                for corner in boxes[i]:
                    corner.z -= gap
            if motion and pivot_shift is None and any(parts[i][3] for i in stack):
                motion[-1] -= gap
                pivot_shift = gap
    if 'size' in design:
        label, size = design['size']
        require(type(size) in (float, int) and .001 <= size <= 150, 'Check target size.')
        lo, hi = extent(corner for box in boxes for corner in box)
        span = hi - lo
        ratio = size / {'wide': span.x, 'tall': span.z, 'high': span.z, 'deep': span.y, 'long': max(span)}[label]
        for row in parts:
            row[4:10] = [x * ratio for x in row[4:10]]
        if motion:
            motion[3:] = [x * ratio for x in motion[3:]]
            if motion[0] == 'hover':
                motion[2] *= ratio


def solid(shape, size, angles):
    bm = bmesh.new()
    try:
        if shape == 'box':
            bmesh.ops.create_cube(bm, size=1)
        elif shape == 'ball':
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
        elif shape in ('arch', 'curve'):
            if shape == 'arch':
                profile = [(math.cos(i*math.pi/10), math.sin(i*math.pi/10)) for i in range(11)]
                points = [(x, y, z) for x in (-1, 1) for y, z in profile]
            else:
                profile = [(t*t + side*.16*(1-t**5), t) for side in (-1, 1)
                           for t in ([i/10 for i in range(11)] if side < 0 else [i/10 for i in reversed(range(10))])]
                points = [(x, y, z) for y in (-1, 1) for x, z in profile]
            n = len(profile)
            vs = [bm.verts.new(v) for v in points]
            bm.faces.new(vs[:n])
            bm.faces.new(vs[n:])
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new([vs[i], vs[j], vs[n+j], vs[n+i]])
        elif shape == 'roof':
            vs = [bm.verts.new((x, y, z)) for y in (-1, 1) for x, z in ((-1, -1), (1, -1), (0, 1))]
            for face in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
                bm.faces.new([vs[i] for i in face])
        elif shape == 'ring':
            rows = []
            for i in range(16):
                a = math.tau * i / 16
                row = []
                for j in range(6):
                    b = math.tau * j / 6
                    r = 1 + .16 * math.cos(b)
                    row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), math.sin(b))))
                rows.append(row)
            for i in range(16):
                for j in range(6):
                    bm.faces.new([rows[i-1][j-1], rows[i][j-1], rows[i][j], rows[i-1][j]])
        elif shape == 'gem':
            belt = [bm.verts.new((math.cos(i * math.pi / 4), math.sin(i * math.pi / 4), .2)) for i in range(8)]
            for z in (-1, 1):
                tip = bm.verts.new((0, 0, z))
                for i in range(8):
                    bm.faces.new([tip, belt[i-1], belt[i]])
        else:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=1,
                                  radius2={'cylinder': 1, 'cone': 0, 'stump': .68}[shape], depth=2)
        lo, hi = extent(v.co for v in bm.verts)
        rotation = Euler(tuple(map(math.radians, angles))).to_matrix()
        for v in bm.verts:
            v.co = rotation @ Vector(tuple(((v.co[i] - lo[i]) / (hi[i] - lo[i]) - .5) * size[i] for i in range(3)))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        # These generated primitives are single closed shells. Recalculation
        # alone can choose the inside of a thin, rotated frond.
        bm.normal_update()
        if bm.calc_volume(signed=True) < 0:
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        return mesh_from(bm)
    finally:
        bm.free()


def mesh_from(bm):
    # A separate padded island per face. Project in its plane, not along world Z:
    # even an edge-on side gets usable, non-overlapping texture space.
    bm.normal_update()
    uv = bm.loops.layers.uv.new('Game UV')
    n = math.ceil(math.sqrt(len(bm.faces)))
    for i, f in enumerate(bm.faces):
        u = f.normal.orthogonal().normalized()
        v = f.normal.cross(u)
        projected = [Vector((l.vert.co.dot(u), l.vert.co.dot(v))) for l in f.loops]
        low, high = extent(projected)
        scale = .92 / max(high - low)
        for loop, point in zip(f.loops, projected):
            loop[uv].uv = (Vector((i % n + .04, i // n + .04)) + (point - low) * scale) / n
    mesh = bpy.data.meshes.new('Game mesh')
    bm.to_mesh(mesh)
    return mesh


def paint(mesh, code):
    mat = bpy.data.materials.new('Finish ' + code)
    mat.use_nodes = True
    rgba = tuple((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
                 for c in (x / 255 for x in bytes.fromhex(code[:6]))) + (1,)
    inputs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs
    mat.diffuse_color = inputs['Base Color'].default_value = rgba
    mat.metallic = inputs['Metallic'].default_value = .78 if code.endswith('m') else 0
    mat.roughness = inputs['Roughness'].default_value = .31 if mat.metallic else .68
    mesh.materials.append(mat)


def worn(source, level):
    # Reconstruct geometry only: no drivers, links, custom properties or texture files.
    bm = bmesh.new()
    try:
        verts = [bm.verts.new(source.matrix_world @ v.co) for v in source.data.vertices]
        for poly in source.data.polygons:
            bm.faces.new([verts[i] for i in poly.vertices])
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        mesh = mesh_from(bm)
    finally:
        bm.free()
    for color in ('626561m', 'B1ACA0m', '75422D', '44382C'):
        paint(mesh, color)
    for i, face in enumerate(mesh.polygons):
        face.material_index = 2 if i * 17 % 11 < level else 3 if i % 7 == 2 else 0
    return mesh


def animate(parent, motion, unit):
    kind, axis, amount, *pivot = motion
    parent.location = Vector(pivot) / unit
    path = 'location' if kind == 'hover' else 'rotation_euler'
    index = 'XYZ'.index(axis)
    channel = getattr(parent, path)
    start = channel[index]
    delta = amount / unit if kind == 'hover' else math.radians(amount)
    steps = {'turn': [0, .25, .5, .75, 1], 'open': [0, 1], 'swing': [0, 1, 0, -1, 0], 'hover': [0, 1, 0]}[kind]
    for i, step in enumerate(steps):
        channel[index] = start + delta * step
        parent.keyframe_insert(data_path=path, index=index, frame=1 + i * (24 if kind == 'open' else 12))
    channel[index] = start
    parent.animation_data.action.name = kind.title()


def assemble(ctx, design, source=None, install=False):
    scene = ctx.scene
    unit = scene.unit_settings.scale_length
    if install:
        forget()
        require('FINISHED' in bpy.ops.ed.undo_push(message='Before game asset'), 'Cannot start Blender Undo.')
        for old in ctx.selected_objects:
            old.select_set(False)
    group_id = secrets.token_hex(12)
    collection = bpy.data.collections.new('Game asset')
    scene.collection.children.link(collection)
    objects = []
    joint = None
    for row in ([None] if source else design['parts']):
        if source:
            name, moving = 'Worn ' + source.name, False
            mesh = worn(source, design['level'])
            low, high = extent(v.co for v in mesh.vertices)
            center = (low + high) / 2
            mesh.transform(Matrix.Translation(-center))
            width = min(high - low) * .045
            if install:
                center.x += (high.x - low.x) * 1.1
        else:
            name, shape, code, moving, x, y, bottom, w, d, h, *angles = row
            mesh = solid(shape, (w/unit, d/unit, h/unit), angles)
            paint(mesh, code)
            center = Vector((x, y, bottom + h/2)) / unit
            width = min(w, d, h) * .045 / unit if shape in ('box', 'roof', 'cylinder', 'stump') else 0
        if moving and joint is None:
            joint = bpy.data.objects.new('Action pivot', None)
            joint['terppilot_set'] = group_id
            collection.objects.link(joint)
            animate(joint, design['motion'], unit)
            objects.append(joint)
        obj = bpy.data.objects.new(name, mesh)
        obj['terppilot_set'] = group_id
        collection.objects.link(obj)
        objects.append(obj)
        foot = min(v.co.z for v in mesh.vertices)
        mesh.transform(Matrix.Translation((0, 0, -foot)))
        obj.location = center + Vector((0, 0, foot))
        if moving:
            obj.parent = joint
            obj.location -= joint.location
        if width:
            mod = obj.modifiers.new('Edge highlights', 'BEVEL')
            mod.width, mod.segments = width, 1
            if source:
                mod.material = 1
        if install:
            ctx.view_layer.update()
            obj.select_set(True)
            if moving:
                joint.select_set(True)
            ctx.view_layer.objects.active = obj
            require('FINISHED' in bpy.ops.ed.undo_push(message='Add ' + obj.name), 'Check Blender Undo History.')
    ctx.view_layer.update()
    return objects


def check_mesh(mesh, *, needs_uv=True):
    require(mesh.polygons and (not needs_uv or mesh.uv_layers.active), 'Missing faces or UVs.')
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        require(all(v.is_manifold and v.link_faces for v in bm.verts), 'Loose or non-manifold vertex.')
        require(all(e.is_manifold and e.is_contiguous for e in bm.edges), 'Hole or inconsistent normals.')
        require(not bmesh.ops.find_doubles(bm, verts=list(bm.verts), dist=1e-7)['targetmap'], 'Doubled vertices.')
        require(all(f.calc_area() > 0 for f in bm.faces), 'Zero area face.')
        # One inverted shell can hide inside a larger positive volume.
        seen = set()
        for face in bm.faces:
            if face in seen:
                continue
            todo, volume = [face], 0
            origin = face.verts[0].co
            while todo:
                f = todo.pop()
                if f in seen:
                    continue
                seen.add(f)
                volume += (f.verts[0].co - origin).dot(f.normal) * f.calc_area()
                todo.extend(other for edge in f.edges for other in edge.link_faces if other not in seen)
            require(volume > 0, 'Inward normals.')
    finally:
        bm.free()


def audit(ctx, objects, engine):
    graph = ctx.evaluated_depsgraph_get()
    total, points = 0, []
    for obj in objects:
        if obj.type != 'MESH':
            continue
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.data
        total += triangles(mesh)
        require(total <= LIMITS[engine], f'Over the {LIMITS[engine]} triangle asset budget.')
        try:
            check_mesh(mesh)
        except ValueError as exc:
            raise ValueError(f'{obj.name}: {exc}') from exc
        points.extend(evaluated.matrix_world @ v.co for v in mesh.vertices)
    low, high = extent(points)
    dimensions = (high - low) * ctx.scene.unit_settings.scale_length
    return f'{total} triangles, ' + ' x '.join(f'{x:.3g}' for x in dimensions) + ' metres.', points


@contextmanager
def studio(ctx):
    # Do not render the user's scene, compositor, lights, materials or background.
    original = ctx.window.scene
    existing = {item for store in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.collections,
                                    bpy.data.actions, bpy.data.lights, bpy.data.cameras, bpy.data.worlds) for item in store}
    stage = bpy.data.scenes.new('Isolated asset')
    stage.unit_settings.scale_length = original.unit_settings.scale_length
    ctx.window.scene = stage
    try:
        yield stage
    finally:
        ctx.window.scene = original
        ids = {stage, *stage.collection.children_recursive}
        for obj in stage.objects:
            ids.add(obj)
            if obj.data:
                ids.add(obj.data)
            if obj.type == 'MESH':
                ids.update(m for m in obj.data.materials if m)
            if obj.animation_data and obj.animation_data.action:
                ids.add(obj.animation_data.action)
        if stage.world:
            ids.add(stage.world)
        bpy.data.batch_remove(ids=ids - existing)


def pictures(scene, points, motion=None):
    side = 320
    r = scene.render
    r.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising = 12, False
    scene.cycles.device = 'CPU'
    r.use_compositing = r.use_sequencer = False
    r.resolution_x = r.resolution_y = side
    r.resolution_percentage = 100
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.color = (.29, .34, .42)
    scene.view_settings.view_transform = 'Standard'
    frame = 1
    if motion:
        frame = {'open': 25, 'swing': 13, 'hover': 13, 'turn': 7}[motion[0]]
        scene.frame_set(frame)
        for obj in scene.objects:
            if obj.type == 'MESH':
                points.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        scene.frame_set(1)
    lo, hi = extent(points)
    center = (lo + hi) / 2
    span = (hi - lo).length
    floor = bpy.data.objects.new('Shadow catcher', solid('box', (20 * span, 20 * span, .02 * span), (0, 0, 0)))
    floor.location = (center.x, center.y, lo.z - .0101 * span)
    paint(floor.data, 'a7b2c1')
    scene.collection.objects.link(floor)
    cam = bpy.data.objects.new('Review', bpy.data.cameras.new('Review'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.clip_start, cam.data.clip_end = 'ORTHO', span / 1000, 5 * span
    for direction, energy in [((.6, -1, 1.5), 2.5), ((-.8, .5, 1), 1.65)]:
        lamp = bpy.data.objects.new('Studio', bpy.data.lights.new('Studio', 'SUN'))
        lamp.data.energy = energy
        lamp.data.angle = .2
        lamp.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(lamp)
    sheet = bpy.data.images.new('Four sides', width=2 * side, height=2 * side)
    pixels = array('f', [0]) * (side * side * 16)
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'views.png')
            for i in range(4):
                if motion:
                    scene.frame_set(frame if i % 2 else 1)
                a = math.pi * (.13 + i * .5)
                direction = Vector((math.sin(a), -math.cos(a), .42)).normalized()
                q = (-direction).to_track_quat('-Z', 'Y')
                cam.rotation_euler = q.to_euler()
                cam.location = center + 2 * span * direction
                inverse = q.inverted()
                cam.data.ortho_scale = 2.25 * max(max(abs(c) for c in (inverse @ (p - center))[:2]) for p in points)
                require('FINISHED' in bpy.ops.render.render(scene=scene.name), 'Four-side render failed.')
                result = bpy.data.images['Render Result']
                result.save_render(path, scene=scene)
                view = bpy.data.images.load(path, check_existing=False)
                try:
                    row = side * 4
                    data = array('f', [0]) * (side * row)
                    view.pixels.foreach_get(data)
                    for y in range(side):
                        offset = ((y + (1 - i // 2) * side) * 2 + i % 2) * row
                        pixels[offset:offset+row] = data[y*row:(y+1)*row]
                finally:
                    bpy.data.images.remove(view)
            sheet.pixels.foreach_set(pixels)
            sheet.filepath_raw = path
            sheet.file_format = 'PNG'
            sheet.save()
            return base64.b64encode(Path(path).read_bytes()).decode('ascii')
    finally:
        bpy.data.images.remove(sheet)


def roundtrip(ctx, objects, engine, fmt, publish):
    require(fmt in ('fbx', 'glb'), 'Choose FBX or GLB.')
    meshes = [obj for obj in objects if obj.type == 'MESH']
    animated = any(o.animation_data and o.animation_data.action for o in objects)
    folder = Path.home() / 'TerpPilot Exports' if publish else None
    if folder:
        folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = Path(temp) / ('Asset.' + fmt)
        if fmt == 'fbx':
            result = bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'MESH', 'EMPTY'},
                                              bake_anim=animated, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                                              use_mesh_modifiers=True, path_mode='STRIP', apply_scale_options='FBX_SCALE_UNITS',
                                              axis_up='Y', axis_forward='Z' if engine == 'roblox' else '-Z')
        else:
            result = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, use_active_scene=True,
                                               export_apply=True, export_animations=animated, export_yup=True)
        require('FINISHED' in result, 'The game export did not finish.')
        with studio(ctx) as reopened:
            if fmt == 'fbx':
                result = bpy.ops.import_scene.fbx(filepath=str(path), use_image_search=False)
            else:
                result = bpy.ops.import_scene.gltf(filepath=str(path))
            copies = [obj for obj in reopened.objects if obj.type == 'MESH']
            require('FINISHED' in result and len(copies) == len(meshes) and
                    all(o.data.polygons and o.data.uv_layers and o.data.materials for o in copies),
                    'The exported meshes or UVs did not reopen correctly.')
            require(not animated or any(o.animation_data and o.animation_data.action for o in reopened.objects),
                    'The exported animation did not reopen.')
        if folder:
            final = folder / f'Asset-{secrets.token_hex(5)}.{fmt}'
            os.link(path, final)  # exclusive, never overwrite an existing file
            return f'Saved and reopened {final.name} in TerpPilot Exports.'
        return f'Test {fmt.upper()} reopened.'


def export_asset(ctx, cmd):
    selected = ctx.selected_objects
    key = selected[0].get('terppilot_set')
    require(ctx.mode == 'OBJECT' and key and set(selected) == {o for o in ctx.scene.objects if o.get('terppilot_set') == key}
            and all(o.type in ('EMPTY', 'MESH') for o in selected), 'Select just the whole game asset first.')
    say, _ = audit(ctx, selected, cmd['engine'])
    return dict(say=say + ' ' + roundtrip(ctx, selected, cmd['engine'], cmd['format'], True))


def source_geometry(obj):
    # The user can edit or switch selection while a review card or AI call is open.
    # A name, even with the same dimensions, cannot authenticate the previewed copy.
    if obj is None:
        return None
    mesh = obj.data
    points = array('f', [0]) * (3 * len(mesh.vertices))
    indices = array('i', [0]) * len(mesh.loops)
    mesh.vertices.foreach_get('co', points)
    mesh.loops.foreach_get('vertex_index', indices)
    return obj.as_pointer(), mesh.as_pointer(), obj.matrix_world.copy(), points, indices


def named_source(ctx, wear):
    if not wear:
        return None
    obj = single(ctx)
    require(re.fullmatch(r'[\w.-]{1,48}', wear) and re.search(r'(?<!\w)' + re.escape(wear) + r'(?!\w)', obj.name.casefold()),
            'Select a mesh matching the name you said first.')
    require(not (obj.modifiers or obj.data.shape_keys or obj.animation_data or obj.parent or obj.constraints) and
            0 < triangles(obj.data) <= 20000 and len(obj.data.vertices) <= 60000,
            'Choose a static, unmodified prop with at most 20,000 triangles.')
    return obj


def asset(ctx, cmd):
    require(ctx.mode == 'OBJECT' and ctx.preferences.edit.use_global_undo and ctx.preferences.edit.undo_steps >= 2,
            'Use Object Mode with Global Undo on.')
    act = cmd['action']
    if act == 'begin':
        pending_asset.clear()
        source = named_source(ctx, cmd['wear'])
        ticket = secrets.token_hex(16)
        pending_asset.update(ticket=ticket, scene=ctx.scene.as_pointer(), unit=ctx.scene.unit_settings.scale_length,
                             source=source_geometry(source), wear=cmd['wear'], expires=time.monotonic() + 600)
        return dict(ticket=ticket)
    job = pending_asset
    require(job and job['ticket'] == cmd['ticket'] and job['scene'] == ctx.scene.as_pointer()
            and job['unit'] == ctx.scene.unit_settings.scale_length and time.monotonic() < job['expires'],
            'The Blender scene or request changed. Ask again.')
    source = named_source(ctx, job['wear'])
    require(source_geometry(source) == job['source'], 'The selected prop changed.')
    if act == 'draft':
        job.pop('ready', None)
        design, engine = cmd['design'], cmd['engine']
        try:
            if source:
                require(design['wear'] == job['wear'] and design['level'] in (1, 2, 3) and engine == '', 'Unknown finish.')
                check_mesh(source.data, needs_uv=False)
            else:
                validate_design(design, engine)
                seat(design)
                validate_design(design, engine)
            with studio(ctx) as stage:
                objects = assemble(ctx, design, source)
                say, points = audit(ctx, objects, engine)
                picture = pictures(stage, points, design.get('motion'))
                if design.get('motion'):
                    say += ' Action: ' + design['motion'][0] + '.'
        except ValueError as exc:
            return dict(problem=str(exc))
        job.update(ready=design, engine=engine, say=say)
        return dict(say=say, picture=picture)
    require(act == 'install' and job.get('ready'), 'Preview the new design first.')
    design, engine, say = job['ready'], job['engine'], job['say']
    job.clear()
    fmt = cmd['export'] if isinstance(cmd['export'], str) else ('glb' if engine == 'godot' else 'fbx')
    with studio(ctx):
        objects = assemble(ctx, design, source)
        checked, _ = audit(ctx, objects, engine)
        require(say.startswith(checked), 'The prop changed after the preview.')
        for obj in objects:
            obj.select_set(True)
        ctx.view_layer.objects.active = objects[-1]
        result = roundtrip(ctx, objects, engine, fmt, cmd['export'])
    added = assemble(ctx, design, source, install=True)
    return dict(say=f'Added {sum(o.type == "MESH" for o in added)} parts. {say} {result}')


class VoiceEdit(bpy.types.Operator):
    bl_idname = 'wm.terppilot_edit'
    bl_label = 'TerpPilot voice edits'
    bl_options = {'REGISTER', 'UNDO_GROUPED', 'INTERNAL'}
    pending = None

    def execute(self, context):
        job = VoiceEdit.pending
        if not job:
            return {'CANCELLED'}           # not callable from Repeat Last or a key binding
        try:
            job['say'] = edit(context, job['command'], job['hwnd'])
        except ValueError as exc:
            job['error'] = str(exc)
            return {'CANCELLED'}
        return {'FINISHED'}


group = {}
working = False


@persistent
def forget(*args):
    group.clear()


@persistent
def clear_file(*args):
    forget()
    pending_asset.clear()
    (slot / 'request').unlink(missing_ok=True)


@persistent
def changed(scene, graph):
    # Numeric fields and scripts can push an undo step without registering a new operator.
    if group and not working and graph.updates:
        forget()


def together(ctx):
    ops = ctx.window_manager.operators
    return bool(group and ops and group['op'] == ops[-1].as_pointer() and group['scene'] == ctx.scene.as_pointer()
                and group['mode'] == ctx.mode and group['file'] == bpy.data.filepath)


def dispatch(ctx, job):
    cmd = job['command']
    act = cmd['action']
    if act in ('begin', 'draft', 'install'):
        return asset(ctx, cmd)
    if act == 'export' and any(o.get('terppilot_set') for o in ctx.selected_objects):
        return export_asset(ctx, cmd)
    if act == 'inspect':
        require(ctx.mode == 'OBJECT', 'Switch to Object Mode to check the evaluated mesh.')
        return dict(say=inspect(ctx, single(ctx)))
    if act in ('render', 'export'):
        return dict(say=output(ctx, cmd))
    if act == 'undo':
        require(together(ctx) and cmd.get('mark', group['mark']) == group['mark'] and bpy.ops.ed.undo.poll(),
                'I cannot safely undo that group. Check Blender’s Undo History.')
        forget()
        require('FINISHED' in bpy.ops.ed.undo('EXEC_DEFAULT', True), 'Blender could not undo the voice edits.')
        return dict(say='Undid the last group of Blender edits. Exported files stay.')
    require(ctx.preferences.edit.use_global_undo and ctx.preferences.edit.undo_steps >= 2, 'Enable Global Undo in Blender first.')
    same = together(ctx)
    if not same:
        forget()
        bpy.ops.ed.undo_push(message='Before TerpPilot')
    VoiceEdit.pending = job
    try:
        result = bpy.ops.wm.terppilot_edit('EXEC_DEFAULT', True)
    finally:
        VoiceEdit.pending = None
    require('FINISHED' in result, job.get('error', 'Blender could not make that edit.'))
    ctx.view_layer.update()
    ops = ctx.window_manager.operators
    require(ops and ops[-1].bl_idname == 'WM_OT_terppilot_edit', 'Check Blender’s Undo History before another change.')
    if not same:
        group['mark'] = secrets.token_hex(16)
    group.update(op=ops[-1].as_pointer(), scene=ctx.scene.as_pointer(), mode=ctx.mode, file=bpy.data.filepath)
    return dict(say=job['say'], mark='' if same else group['mark'])


def work(job):
    global working
    require(time.monotonic() <= job['until'] <= time.monotonic() + 3, 'That request expired.')
    windows = bpy.context.window_manager.windows
    user, pid = ctypes.windll.user32, wintypes.DWORD()
    hwnd = user.GetForegroundWindow()
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    require(len(windows) == 1 and hwnd == job['hwnd'] and pid.value == os.getpid(),
            'Keep one Blender window open and in front.')
    win = windows[0]
    require(not bpy.context.window_manager.is_interface_locked and not win.screen.is_animation_playing
            and not getattr(win, 'modal_operators', ()),
            'Wait for Blender to finish and pause playback first.')
    area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
    require(area, 'Open a 3D viewport first.')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.context.view_layer.update()
        working = True
        try:
            result = dispatch(bpy.context, job)
            # Render settings are restored after the render finishes. Flush their delayed
            # scene/camera updates now, not between commands as if they were hand edits.
            if job['command']['action'] in ('render', 'export'):
                bpy.context.view_layer.update()
            return result
        finally:
            working = False


def tick():
    pending = slot / 'request'
    if pending.is_file():
        claim = slot / 'working'
        try:
            pending.replace(claim)
            with claim.open('rb') as f:
                job = json.loads(f.read(32768))
            tag = job['id']
            if not re.fullmatch('[0-9a-f]{32}', tag):
                return .1
            try:
                reply = work(job)
            except ValueError as exc:
                reply = dict(error=str(exc))
            except (RuntimeError, OSError, KeyError, TypeError, AttributeError, ReferenceError):
                reply = dict(error='Blender could not finish. Check the scene and Undo History before trying again.')
            claim.write_text(json.dumps(reply), encoding='utf-8')
            claim.replace(slot / (tag + '.reply'))
        except (OSError, ValueError, TypeError, KeyError):
            # A cancelled or incomplete handoff must not stop the next timer tick.
            claim.unlink(missing_ok=True)
    return .075


def register():
    global slot
    slot = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot' / 'Blender' / str(os.getpid())
    slot.mkdir(parents=True, exist_ok=True)
    clear_file()
    bpy.utils.register_class(VoiceEdit)
    bpy.app.handlers.depsgraph_update_post.append(changed)
    for hooks in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre):
        hooks.append(forget)
    for hooks in (bpy.app.handlers.load_pre, bpy.app.handlers.load_post):
        hooks.append(clear_file)
    bpy.app.timers.register(tick, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    for hooks in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre):
        hooks.remove(forget)
    for hooks in (bpy.app.handlers.load_pre, bpy.app.handlers.load_post):
        hooks.remove(clear_file)
    bpy.app.handlers.depsgraph_update_post.remove(changed)
    bpy.utils.unregister_class(VoiceEdit)
    clear_file()
