"""The Blender half of TerpPilot, installed together with blender_props.py. Only Blender's main thread touches the open scene.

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
import shutil
import sys
import tempfile
import time

import bmesh
import bpy
from bpy.app.handlers import persistent
from bpy_extras import view3d_utils
from mathutils import Euler, Matrix, Vector
import numpy as np

from . import blender_props as props

bl_info = {
    'name': 'TerpPilot', 'author': 'TerpPilot', 'version': (0, 5, 2), 'blender': (4, 2, 0),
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


def called(ctx, name):
    """The one mesh of that name: "coral fan" is CoralFan, and Coral_Fan.001 only if there is no other."""
    flat = lambda x: re.sub(r'[\W_]+', '', x.casefold())
    there = [o for o in ctx.selectable_objects if o.type == 'MESH']
    for same in (lambda o: o.name.casefold() == name.casefold(), lambda o: flat(o.name) == flat(name), lambda o: flat(re.sub(r'\.\d+$', '', o.name)) == flat(name),
                 lambda o: re.sub(r'(?:mesh|obj|geo|model)$', '', flat(o.name)) == re.sub(r'(?:mesh|object|model)$', '', flat(name))):
        if hits := [o for o in there if same(o)]:
            break
    require(len(hits) == 1, f"{'There are several' if hits else 'There is no'} {name} in this scene. " + listed(ctx))
    return hits[0]


def listed(ctx):
    graph, unit = ctx.evaluated_depsgraph_get(), ctx.scene.unit_settings.scale_length
    rows = []
    for o in [o for o in ctx.selectable_objects if o.type == 'MESH' and len(o.data.vertices)][:25]:
        low, high = measured([o], graph)
        w, d, h = (high - low) * unit
        rows.append(f"{o.name}{' (selected)' if o.select_get() else ''}, {w:.3g} m wide, {d:.3g} m deep, {h:.3g} m tall")
    return 'Objects: ' + '; '.join(rows) + '.' if rows else 'There is no visible mesh in it.'


def select(ctx, cmd, hwnd):
    obj = pointed(ctx, hwnd) if cmd['action'] == 'point' else called(ctx, cmd['name'])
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
        expected = obj.scale.copy()
        for i in axes:
            expected[i] *= factor
        require(expected != obj.scale, 'That would leave the scale unchanged.')
        obj.scale = expected
        ctx.view_layer.update()
        require(obj.scale == expected, 'Blender did not keep the requested scale.')
        return 'Scale is now ' + ', '.join(f'{v:g}' for v in obj.scale) + '.'
    i = 'XYZ'.index(axis)
    if action == 'move':
        require(not obj.lock_location[i], 'That location axis is locked.')
        expected = obj.location.copy()
        expected[i] += distance(ctx, cmd)
        require(expected != obj.location, 'That move is too small to change the location.')
        obj.location = expected
        ctx.view_layer.update()
        require(obj.location == expected, 'Blender did not keep the requested location.')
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
    rgba = (*(cmd.get('rgb') or COLORS[color]), 1)
    mat = bpy.data.materials.new('Prop ' + color.title())
    mat.use_nodes = True
    mat.diffuse_color = rgba
    mat.metallic = float(style in ('metal', 'metallic') or color in ('gold', 'silver'))
    mat.roughness = {'matte': .9, 'glossy': .12}.get(style, .4)
    inputs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs
    inputs['Base Color'].default_value = rgba
    inputs['Metallic'].default_value = mat.metallic
    inputs['Roughness'].default_value = mat.roughness
    assign(obj, mat)
    return f'Assigned a new {color} material to the mesh.'


def assign(obj, mat):
    obj.data.materials.append(mat)
    obj.active_material_index = len(obj.material_slots) - 1
    for face in obj.data.polygons:
        face.material_index = obj.active_material_index
    require(obj.active_material == mat and all(face.material_index == obj.active_material_index for face in obj.data.polygons),
            'Blender did not assign that material to every face.')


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
            normals = f'{open_edges} open or non-manifold edges; inconsistent normals along {inconsistent} edges'
        elif open_edges:
            normals = f'{open_edges} open or non-manifold edges; cannot confirm outward normals'
        elif bm.calc_volume(signed=True) < 0:
            normals = 'negative signed volume; check inward normals'
        else:
            normals = 'no obvious winding problems with normals'
    finally:
        bm.free()
    return f'{count:,} triangles, {budget} the general Roblox limit of 20,000. Scale {scale}; {normals}.'


def add_mesh(ctx, shape):
    mesh = bpy.ops.mesh
    make = {'cube': mesh.primitive_cube_add, 'plane': mesh.primitive_plane_add, 'cone': mesh.primitive_cone_add,
            'cylinder': mesh.primitive_cylinder_add, 'uv sphere': mesh.primitive_uv_sphere_add,
            'ico sphere': mesh.primitive_ico_sphere_add, 'torus': mesh.primitive_torus_add}
    require(shape in make, 'Choose one of the supported mesh shapes.')
    require(ctx.collection.is_editable and not ctx.space_data.local_view, 'Use an editable collection outside Local View.')
    before = len(ctx.scene.objects)
    at = ctx.scene.cursor.location.copy()
    # Torus is a Python operator, without the built-in primitives' enter_editmode option.
    result = make[shape](location=at, align='WORLD', **({} if shape == 'torus' else {'enter_editmode': False}))
    require('FINISHED' in result and len(ctx.scene.objects) == before + 1 and single(ctx).location == at,
            'I could not verify the new mesh at the 3D cursor. Check the Outliner.')
    return f'Added a {shape} at the 3D cursor.'


def view(ctx, side):
    directions = {'top': (0, 0, 1), 'bottom': (0, 0, -1), 'front': (0, -1, 0),
                  'back': (0, 1, 0), 'right': (1, 0, 0), 'left': (-1, 0, 0)}
    require(side in directions, 'Choose an axis view.')
    space = ctx.space_data
    require(sum(a.type == 'VIEW_3D' for a in ctx.screen.areas) == 1 and not space.region_quadviews,
            'Keep just one 3D viewport open to change the view.')
    region = space.region_3d
    require(not region.lock_rotation and not space.lock_camera, 'Unlock the view and camera first.')
    direction = Vector(directions[side])
    rotation = direction.to_track_quat('Z', 'Y')
    if side in ('top', 'bottom'):
        rotation = Matrix.Rotation(0 if side == 'top' else math.pi, 3, 'X').to_quaternion()
    require(region.view_perspective != 'ORTHO' or region.view_rotation != rotation, f'Already in {side} view.')
    region.view_perspective = 'ORTHO'
    region.view_rotation = rotation
    region.update()
    ctx.area.tag_redraw()
    require(region.view_perspective == 'ORTHO' and (region.view_rotation @ Vector((0, 0, 1))).dot(direction) > .99999,
            'Blender did not switch to the requested view.')
    return f'Switched to {side} view.'


def edit(ctx, cmd, hwnd):
    act = cmd['action']
    require(ctx.mode == 'OBJECT' or ctx.mode == 'EDIT_MESH' and act in ('extrude', 'bevel'), 'Switch to Object Mode for that edit.')
    if act in ('point', 'select'):
        return select(ctx, cmd, hwnd)
    if act == 'add':
        return add_mesh(ctx, cmd['shape'])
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
    # A fixed widescreen crop would cut off the top and bottom of a square camera.
    factor = min(1, 480 / max(r.resolution_x, r.resolution_y))
    width, height = (max(4, round(n * factor)) for n in (r.resolution_x, r.resolution_y))
    # Never run a compositor File Output node or write to the project's configured destination.
    settings = [(r, 'engine', 'CYCLES'), (r, 'use_compositing', False), (r, 'use_sequencer', False),
                (r, 'use_stamp', False), (r, 'resolution_percentage', 100), (r, 'resolution_x', width),
                (r, 'resolution_y', height), (scene.cycles, 'samples', 2), (scene.cycles, 'use_denoising', False),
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


# Triangles in one mesh: what Roblox takes, and a sensible weight for the others. A whole scene has its own limit.
LIMITS = {'roblox': 20000, 'unity': 60000, 'godot': 40000, '': 20000}
SCENE = 220000
CODE = re.compile('[0-9a-f]{6}[mge]?')
SOLIDS = ('box', 'ball', 'cylinder', 'cup', 'cone', 'stump', 'gem', 'ring', 'roof', 'arch')
pending_asset = {}


def numeric(value, low, high, what):
    require(type(value) in (int, float) and low <= value <= high, f'{what} has to be a number from {low:g} to {high:g}.')


def exact(data, allowed, where):
    require(isinstance(data, dict) and set(data) <= set(allowed.split()), f'{where}: use only {allowed.replace(" ", ", ")}.')


def sized(size, where):
    exact(size, 'width depth height', where + ' size')
    for value in size.values():
        numeric(value, .01, 200, where + ' size in metres')


def ranged(item):
    if 'vary' in item:
        vary = item['vary']
        require(isinstance(vary, list) and len(vary) == 3 and vary[0] in ('width', 'depth', 'height'), 'vary is ["height", smallest, largest].')
        numeric(vary[1], .01, 200, 'vary')
        numeric(vary[2], vary[1], 200, 'vary')


def acting(spec, where):
    actions = spec.get('action', [])
    require(isinstance(actions, list) and all(a in props.ACTIONS for a in actions) and len(actions) == len(set(actions)) <= 3,
            f'{where}: action is a list from {", ".join(props.ACTIONS)}.')
    require(spec.get('axis', 'Z') in ('X', 'Y', 'Z'), f'{where}: axis is X, Y or Z.')
    for key, low, high in (('degrees', 1, 360), ('travel', .005, 20), ('seconds', .1, 60), ('lift', 0, 50)):
        if key in spec:
            numeric(spec[key], low, high, f'{where} {key}')


def validate_design(design, engine):
    """A design is data from a model. Everything in it is checked against the library before anything is made."""
    require(engine in LIMITS, 'Unknown game target.')
    exact(design, 'items new arrange across apart spread ground paving seed fill homes mood roofs walls links', 'The design')
    items, new = design.get('items', []), design.get('new', [])
    require(isinstance(items, list) and isinstance(new, list) and 1 <= len(items) + len(new) <= 24, 'Use 1 to 24 items.')
    if 'links' in design:
        links = design['links']
        require(isinstance(links, list) and 0 < len(links) < len(items) + len(new) and design.get('arrange', 'single') == 'single', 'Use attachments only for single assemblies.')
        require(all(t.get('count', 1) == 1 and not t.get('action') and not t.get('on') for t in items + new), 'Only attach individual static parts.')
        attached = set()
        for child, relation, host in links:
            require(all(type(i) is int and 0 <= i < len(items) + len(new) for i in (child, host)) and child != host and
                    child not in attached and host not in attached and relation in ('on', 'around', 'in'), 'Use distinct attached parts.')
            attached.add(child)
    require(design.get('arrange', 'single') in ('single', 'row', 'ring', 'grove', 'square'), 'arrange is single, row, ring, grove or square.')
    require(design.get('ground', 'none') in props.SCENERY, f'ground is one of {", ".join(props.SCENERY)}.')
    require(design.get('mood', '') in ('', *props.MOODS), f'mood is one of {", ".join(props.MOODS)}.')
    roofs = design.get('roofs', [])
    require(isinstance(roofs, list) and all(isinstance(c, str) and CODE.fullmatch(c) for c in [*roofs, design.get('walls', 'ffffff')]), 'roofs is a list of colors, walls one color.')
    paving = design.get('paving', 'b9b3aa')
    require(paving and all(isinstance(c, str) and CODE.fullmatch(c) for c in (paving if isinstance(paving, list) else [paving])), 'paving is six hex digits, or a list of them for segments.')
    require(type(design.get('seed', 1)) is int and 0 <= design.get('seed', 1) < 10000 and type(design.get('fill', True)) is type(design.get('homes', True)) is bool, 'seed is a whole number, fill true or false.')
    if design.get('across') is not None:
        numeric(design['across'], 2, 200, 'across')
    if design.get('apart') is not None:
        numeric(design['apart'], .1, 40, 'apart')
    if design.get('spread') is not None:
        numeric(design['spread'], .5, 150, 'spread')
    total = 0
    for item in items:
        exact(item, 'model kind count size vary exact colors options action degrees travel seconds lift place on axis build', 'An item')
        name = item.get('model')
        require(name in props.MODELS, f'There is no model {name!r}. Use new for it, or one of {", ".join(props.MODELS)}.')
        kinds, options = props.MODELS[name], item.get('options', {})
        require(item.get('kind') is None or item['kind'] in kinds, f'{name} has the kinds {", ".join(kinds)}.')
        count = item.get('count', 1)
        require(type(count) is int and 1 <= count <= 40, 'count is 1 to 40.')
        total += count
        sized(item.get('size', {}), name)
        require(item.get('build', 'chunky') in ('chunky', 'slender'), 'build is chunky or slender.')
        ranged(item)
        parts = next(iter(kinds.values()))['colors']
        require(isinstance(item.get('colors', {}), dict) and set(item.get('colors', {})) <= set(parts), f'{name} takes colors for {", ".join(parts)}.')
        for value in item.get('colors', {}).values():
            require(all(isinstance(c, str) and CODE.fullmatch(c) for c in (value if isinstance(value, list) else [value])) and value, 'A color is six hex digits, with m for metal, g for polished or e for glowing.')
        allowed = props.SWITCHES.get(name, ())
        require(isinstance(options, dict) and set(options) <= set(allowed), f'{name} takes the options {", ".join(allowed) or "none"}.')
        for key, value in options.items():
            if key == 'blade':
                numeric(value, .05, 5, 'blade')
            elif key == 'rotors':
                require(type(value) is int and 3 <= value <= 8, 'rotors is 3 to 8.')
            else:
                require(value in {'design': ('plain', 'cross', 'stripe', 'quarters'), 'load': ('hay', 'apples', 'pumpkins', ''), 'front': ('plain', 'gems', 'gems1', 'gems2', 'gems4', 'gems5', 'star', 'moon', 'cross')}.get(key, (True, False)), f'Unknown value for {key}.')
        acting(item, name)
        require('on' not in item or item['on'] == 'all' and len(items) + len(new) > 1 or any(i.get('model') == item['on'] and 'on' not in i for i in items), f'{name}: on is the model it stands on, and that has to be an item too.')
        require('open' not in item.get('action', []) or name in props.OPENS, f'A {name} has nothing that opens.')
        if name in ('crate', 'barrel') and 'open' in item.get('action', []):
            item['kind'] = 'lid'
        if name == 'fence' and 'open' in item.get('action', []):
            item.setdefault('options', {})['gate'] = True
    for thing in new:
        exact(thing, 'name parts motion count vary size action degrees travel seconds lift axis base base_kind join clear', 'A new thing')
        if 'clear' in thing:
            require(isinstance(thing['clear'], list) and len(thing['clear']) <= 80 and all(type(i) is int and 0 <= i < 80 for i in thing['clear']), 'Identify the transparent solids.')
        require(re.fullmatch(r'[A-Za-z][\w -]{0,39}', str(thing.get('name'))), 'Give the new thing a short name.')
        require(isinstance(thing.get('parts'), list) and 1 <= len(thing['parts']) <= 80, 'Use 1 to 80 solids.')
        require('base' not in thing or thing['base'] in props.BASES, 'Use a listed library base.')
        require('base_kind' not in thing or 'base' in thing and thing['base_kind'] in props.MODELS[thing['base']], 'Use a listed kind for that base.')
        require(type(thing.get('join', False)) is bool, 'join must be true or false.')
        require(not thing.get('join') or len(thing['parts']) <= 6, 'Use at most six solids for a compact build.')
        require('base' not in thing or len(thing['parts']) <= 12, 'Use at most twelve solids with a base.')
        for shape, code, moving, *coords in thing['parts']:
            require(shape in SOLIDS and CODE.fullmatch(code) and type(moving) is bool and len(coords) in (6, 9), 'Use a listed shape, six hex digits and 6 or 9 numbers.')
            require(all(type(x) in (int, float) and abs(x) <= 360 for x in coords) and all(.002 <= x <= 150 for x in coords[3:6]), 'Check the dimensions in metres.')
        sized(thing.get('size', {}), 'New thing')
        ranged(thing)
        require(type(thing.get('count', 1)) is int and 1 <= thing.get('count', 1) <= 40, 'count is 1 to 40.')
        total += thing.get('count', 1)
        acting(thing, 'New thing')
        if motion := thing.get('motion'):
            kind, axis, amount, *pivot = motion
            require(kind in ('open', 'spin') and axis in ('X', 'Y', 'Z') and len(pivot) == 3 and any(p[2] for p in thing['parts']) and
                    all(type(x) in (float, int) and abs(x) <= 360 for x in [amount, *pivot]) and amount, 'Check motion and pivot, and mark the moving parts.')
    require(total <= 60, 'Use at most 60 things.')


def extent(points):
    axes = tuple(zip(*points))
    return Vector(tuple(map(min, axes))), Vector(tuple(map(max, axes)))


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


def keys(obj, path, index, frames, straight=False):
    """frames: (seconds, value), at 24 to the second."""
    for at, value in frames:
        channel = getattr(obj, path)
        channel[index] = value
        obj.keyframe_insert(data_path=path, index=index, frame=1 + round(at * 24))
    if straight:                              # a wheel turns evenly
        action = obj.animation_data.action
        curves = action.fcurves if hasattr(action, 'fcurves') else action.layers[0].strips[0].channelbag(obj.animation_data.action_slot).fcurves
        for curve in curves:
            if curve.data_path == path and curve.array_index == index:
                for point in curve.keyframe_points:
                    point.interpolation = 'LINEAR'
    getattr(obj, path)[index] = frames[0][1]


def animate(spec, group, tall, unit):
    """group: (object, motion that its piece is made for), the main piece first."""
    root, held = group[0][0], spec['model'] in props.HELD
    for act in spec.get('action', []):
        seconds, turn = spec.get('seconds'), math.radians(spec.get('degrees', 0))
        target = root
        own = [(obj, motion) for obj, motion in group if motion and motion[0] == act]
        if act == 'open':
            require(own, 'Nothing on this one opens.')
            for target, (_, axis, amount) in own:
                angle = math.copysign(turn or math.radians(abs(amount)), amount)
                index, start = 'XYZ'.index(axis), target.rotation_euler['XYZ'.index(axis)]
                keys(target, 'rotation_euler', index, [((seconds or 1) * a, start + angle * b) for a, b in ((0, 0), (.7, 1.06), (1, 1))])
        elif act == 'spin':
            index = 'XYZ'.index(spec.get('axis', 'Z'))
            if own and 'hover' not in spec['action']:
                target, index = own[0][0], 'XYZ'.index(own[0][1][1])
            start, seconds = target.rotation_euler[index], seconds or 4
            keys(target, 'rotation_euler', index, [(seconds * i / 4, start + math.tau * i / 4) for i in range(5)], True)
        elif act == 'swing':
            start, seconds = root.rotation_euler[1], seconds or (.9 if held else 2.4)
            wide = turn or math.radians(110 if held else 25)
            steps = ((0, 0), (.3, -.3), (.55, 1), (.7, .94), (1, 0)) if held else ((0, 0), (.25, 1), (.5, 0), (.75, -1), (1, 0))
            keys(root, 'rotation_euler', 1, [(seconds * a, start + wide * b) for a, b in steps])
        elif act == 'thrust':
            start, far = root.location.z, spec.get('travel', .4 * tall) / unit
            keys(root, 'location', 2, [((seconds or .8) * a, start + far * b) for a, b in ((0, 0), (.3, -.15), (.55, 1), (1, 0))])
        elif act == 'hover':
            start, far = root.location.z, spec.get('travel', min(.3, max(.03, .16 * tall))) / unit
            keys(root, 'location', 2, [((seconds or 3) * a, start + far * b) for a, b in ((0, 0), (.25, .5), (.5, 1), (.75, .5), (1, 0))])
        else:
            start = root.rotation_euler[0]
            keys(root, 'rotation_euler', 0, [((seconds or 4) * a, start + math.radians(3) * b) for a, b in ((0, 0), (.25, 1), (.5, 0), (.75, -1), (1, 0))])
    for obj, _ in group:
        if obj.animation_data and obj.animation_data.action:
            obj.animation_data.action.name = ' and '.join(spec['action']).title()
            obj['terppilot_loop'] = all(a in ('spin', 'hover', 'sway') or a == 'swing' and not held for a in spec['action'])


def assemble(ctx, design, source=None, close=None, made=None, inks=None):
    """Makes the objects in the scene that is open now. Checks each body on the way.
    close: gets the things in a square that he named and that are too small to see from afar.
    made: gets the measurements of each thing, for the comparison with his words."""
    scene = ctx.scene
    unit = scene.unit_settings.scale_length
    group_id = secrets.token_hex(12)
    collection = bpy.data.collections.new('Game asset')
    scene.collection.children.link(collection)
    objects = []

    def add(name, mesh, spot, parent=None):
        obj = bpy.data.objects.new(name, mesh)
        obj['terppilot_set'] = group_id
        collection.objects.link(obj)
        obj.location, obj.parent = spot, parent
        objects.append(obj)
        return obj
    if source:
        mesh = worn(source, design['level'])
        low, high = extent(v.co for v in mesh.vertices)
        center = (low + high) / 2
        center.z = low.z
        mesh.transform(Matrix.Translation(-center))
        obj = add('Worn ' + source.name, mesh, center + Vector(((high.x - low.x) * 1.1, 0, 0)))
        mod = obj.modifiers.new('Edge highlights', 'BEVEL')
        mod.width, mod.segments, mod.material = min(high - low) * .045, 1, 1
        ctx.view_layer.update()
        return objects
    palette, roots = props.Palette(design.get('mood', '')), []
    items = design.get('items', [])
    design = dict(design, items=[dict(q, nth=k) for k, q in enumerate(items)], new=[dict(q, nth=len(items) + k) for k, q in enumerate(design.get('new', []))])
    for prop, x, y, turn, spec in props.compose(design, palette):
        if spec['model'] == 'new':
            lost = props.loose(prop, standing=False)
            require(not lost, f'{len(lost)} part(s) of {spec["name"]} touch nothing, one at {lost[0][1] if lost else ""}. Let every part overlap its neighbour.')
        low, high = props.span(prop)
        lift = spec.get('lift', .25 * min(1.6, max(high.z - low.z, .6 * (high.x - low.x))) if 'hover' in spec.get('action', []) else 0)
        if 'lift' not in spec and 'hover' not in spec.get('action', []) and spec['model'] != 'ground' and design.get('new'):
            lift = -low.z
        group, root = [], None
        for piece in prop.pieces:
            motion, pivot = piece.motion, piece.pivot.copy()
            mesh = piece.mesh()
            mesh.transform(Matrix.Scale(1 / unit, 4))
            if root is None:
                root, base = add(piece.name, mesh, (Matrix.Rotation(turn, 3, 'Z') @ pivot + Vector((x, y, lift))) / unit), pivot
                root.rotation_euler.z = turn
                root['terppilot_model'] = spec.get('name') or spec['model']
                group.append((root, motion))
            else:
                group.append((add(f'{root.name} {piece.name}'[:60], mesh, (pivot - base) / unit, root), motion))
        if lift and 'host' not in spec:
            root['terppilot_lift'] = lift
        if 'host' in spec:                    # what stands on something moves with it
            carrier = roots[spec['host']]
            ctx.view_layer.update()
            place = root.matrix_world.copy()
            root.parent = carrier
            root.matrix_basis = carrier.matrix_world.inverted() @ place
        roots.append(root)
        if made is not None and spec['model'] != 'ground':
            made.append((prop, spec, group))
        if close is not None and design.get('arrange') == 'square' and not spec.get('filler') and spec['model'] not in ('ground', *props.BUILDINGS):
            close += [obj for obj, _ in group]
        if spec.get('action'):
            animate(spec, group, high.z - low.z, unit)
    palette.finish()
    if inks is not None:
        inks.append(palette.codes)
    ctx.view_layer.update()
    return objects


def facts(made, unit, palette):
    """What was really built, read from the finished meshes and motions: sizes in metres, colors on the faces."""
    out = []
    for prop, spec, group in made:
        root = group[0][0]
        lows, highs, shades = [], [], {}
        for obj, _ in group:
            spots = np.empty(3 * len(obj.data.vertices), dtype=np.float32)
            obj.data.vertices.foreach_get('co', spots)
            spots = spots.reshape(-1, 3) + (np.array(obj.location) if obj is not root else 0)
            lows.append(spots.min(0))
            highs.append(spots.max(0))
            faces, cells = obj.data.polygons, props.Palette.CELLS
            uv, first, area = np.empty(2 * len(obj.data.loops), np.float32), np.empty(len(faces), np.int32), np.empty(len(faces), np.float32)
            obj.data.uv_layers['Palette'].uv.foreach_get('vector', uv)
            faces.foreach_get('loop_start', first)
            faces.foreach_get('area', area)
            at = (uv.reshape(-1, 2)[first] * cells).astype(int)
            for index, share in enumerate(np.bincount(at[:, 0] + cells * at[:, 1], area)):
                if share:
                    shades[palette[index]] = shades.get(palette[index], 0) + float(share)
        low, high = np.min(lows, 0), np.max(highs, 0)
        fact = dict(item=spec.get('nth'), model=spec['model'] if spec['model'] != 'new' else spec['name'], size=[float(v) * unit for v in high - low], colors={c: round(v / sum(shades.values()), 4) for c, v in shades.items()})
        if 'hover' in spec.get('action', []):
            fact['lift'] = float(root.matrix_world.translation.z + low[2]) * unit
        if prop.edge is not None:
            fact['blade'] = float(high[2]) * unit + prop.pieces[0].pivot.z - prop.edge
        for obj, _ in group:
            action = obj.animation_data and obj.animation_data.action
            for curve in action.fcurves if action else ():
                values = [k.co[1] for k in curve.keyframe_points]
                if curve.data_path == 'location' and curve.array_index == 2 and max(values) - min(values) > 1e-6:
                    first = values[0]
                    fact['travel'] = (max(values) - (first if 'thrust' in spec['action'] else min(values))) * unit
                if curve.data_path == 'rotation_euler' and set(spec['action']) & {'open', 'swing', 'spin'}:
                    far = abs(values[-1] - values[0]) if 'open' in spec['action'] else max(abs(v - values[0]) for v in values)
                    fact.setdefault('degrees', []).append(math.degrees(far))
        out.append(fact)
    return out


def check_mesh(mesh, *, needs_uv=True):
    require(mesh.polygons and (not needs_uv or mesh.uv_layers.active), 'Missing faces or UVs.')
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        require(all(v.is_manifold and v.link_faces for v in bm.verts), 'Loose or non-manifold vertex.')
        require(all(e.is_manifold and e.is_contiguous for e in bm.edges), 'Hole or inconsistent normals.')
        require(not props.twins(bm), 'Doubled vertices.')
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


def corners(objects, graph):
    """The box around each mesh, in the scene. The ground is round, so its own points."""
    return [obj.matrix_world @ Vector(c) for obj in objects if obj.type == 'MESH'
            for c in ([v.co for v in obj.data.vertices] if obj.name.startswith('Ground') else obj.evaluated_get(graph).bound_box)]


def measured(objects, graph):
    """Lowest and highest corner of what is really there, turned objects too."""
    lows, highs = [], []
    for obj in objects:
        if obj.type == 'MESH':
            mesh = obj.evaluated_get(graph).data
            spots = np.empty(3 * len(mesh.vertices), dtype=np.float32)
            mesh.vertices.foreach_get('co', spots)
            world = np.array(obj.matrix_world)
            spots = spots.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
            lows.append(spots.min(0))
            highs.append(spots.max(0))
    return Vector(np.min(lows, 0)), Vector(np.max(highs, 0))


def audit(ctx, objects, engine):
    graph = ctx.evaluated_depsgraph_get()
    total, seen = 0, set()
    for obj in objects:
        if obj.type != 'MESH':
            continue
        mesh = obj.evaluated_get(graph).data
        count = triangles(mesh)
        total += count
        require(count <= LIMITS[engine], f'{obj.name} has {count:,} triangles, over the {LIMITS[engine]:,} for one mesh.')
        if engine == 'roblox':
            require(len(mesh.materials) <= 1, f'{obj.name} needs one material at most for Roblox; combine its colors on one sheet.')
        if obj.data.name not in seen:
            seen.add(obj.data.name)
            try:
                check_mesh(mesh)
            except ValueError as exc:
                raise ValueError(f'{obj.name}: {exc}') from exc
    require(total <= SCENE, f'{total:,} triangles, over the {SCENE:,} for one scene; use fewer things.')
    points = corners(objects, graph)
    low, high = measured(objects, graph)
    dimensions = (high - low) * ctx.scene.unit_settings.scale_length
    return f'{total:,} triangles, ' + ' x '.join(f'{x:.3g}' for x in dimensions) + ' metres.', points


@contextmanager
def studio(ctx):
    # Do not render the user's scene, compositor, lights, materials or background.
    original = ctx.window.scene
    existing = {item for store in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.collections,
                                    bpy.data.actions, bpy.data.armatures, bpy.data.lights, bpy.data.cameras, bpy.data.worlds, bpy.data.images) for item in store}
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
            if obj.animation_data:
                ids.update(strip.action for track in obj.animation_data.nla_tracks for strip in track.strips if strip.action)
        if stage.world:
            ids.add(stage.world)
        for mat in [m for m in ids if isinstance(m, bpy.types.Material) and m.node_tree]:
            ids.update(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image)
        bpy.data.batch_remove(ids=ids - existing)


def pictures(scene, points, side=400, views=4, close=(), quick=False):
    """Four sides in one light. With a motion every second view shows it on the way, in a square it goes closer."""
    r = scene.render
    r.engine = 'CYCLES'
    scene.cycles.samples = 4 if quick else 16
    scene.cycles.use_denoising = not quick and bool(getattr(bpy.app.build_options, 'openimagedenoise', True))
    scene.cycles.device = 'CPU'
    r.use_compositing = r.use_sequencer = False
    r.resolution_x = r.resolution_y = side
    r.resolution_percentage = 100
    scene.view_settings.view_transform = 'Standard'
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes['Background'].inputs
    sky['Color'].default_value, sky['Strength'].default_value = (.62, .76, 1, 1), .75
    ctx = bpy.context
    actors = [o for o in scene.objects if o.animation_data and o.animation_data.action]
    half, (low, high), fonts = 1, extent(points), set(bpy.data.fonts)
    size = [f'{v:.3g}' for v in (high - low) * scene.unit_settings.scale_length]
    if actors:
        end = max(o.animation_data.action.frame_range[1] for o in actors)
        names = {o.animation_data.action.name for o in actors}
        half = round(end if names == {'Open'} else 1 + (end - 1) * (.55 if any('Swing' in n or 'Thrust' in n for n in names) else .125 if names == {'Spin'} else .4))
        scene.frame_set(half)
        ctx.view_layer.update()
        points = points + corners(scene.objects, ctx.evaluated_depsgraph_get())
        scene.frame_set(1)
    lo, hi = extent(points)
    center, span = (lo + hi) / 2, (hi - lo).length
    far = 30 * span
    mesh = bpy.data.meshes.new('Floor')
    mesh.from_pydata([(-far, -far, 0), (far, -far, 0), (far, far, 0), (-far, far, 0)], [], [(0, 1, 2, 3)])
    paint(mesh, 'c2c4cb')
    floor = bpy.data.objects.new('Floor', mesh)
    ground = min(lo.z, 0) if not any(o.parent for o in scene.objects) else min(0, *(c.z for c in corners([o for o in scene.objects if not o.parent], ctx.evaluated_depsgraph_get())))
    floor.location = (center.x, center.y, ground - .001 * span)
    scene.collection.objects.link(floor)
    for direction, energy, soft in (((-.7, -1, 1.5), 3.1, .06), ((1, -.3, .6), .5, .6)):
        lamp = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
        lamp.data.energy, lamp.data.angle, lamp.data.color = energy, soft, (1, .95, .86)
        lamp.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(lamp)
    cam = bpy.data.objects.new('Review', bpy.data.cameras.new('Review'))
    cam.data.lens = 70
    scene.collection.objects.link(cam)
    scene.camera = cam
    label = bpy.data.objects.new('Size', bpy.data.curves.new('Size', 'FONT'))      # how large it is, in the corner of the first view
    label.data.body = f'{size[0]} m wide, {size[2]} m high'
    ink = bpy.data.materials.new('Ink')
    ink.use_nodes = True
    ink.node_tree.nodes.clear()
    glow, out = ink.node_tree.nodes.new('ShaderNodeEmission'), ink.node_tree.nodes.new('ShaderNodeOutputMaterial')
    glow.inputs['Color'].default_value = (.03, .035, .06, 1)
    ink.node_tree.links.new(glow.outputs[0], out.inputs['Surface'])
    label.data.materials.append(ink)
    label.parent, label.visible_shadow = cam, False
    scene.collection.objects.link(label)
    alone = sum(o.type == 'MESH' and not o.parent for o in scene.objects) < 3      # the floor is one
    rise = .72 if not alone or hi.z - lo.z < .5 * max(hi.x - lo.x, hi.y - lo.y) and len(points) > 60 else .38
    cols = 2 if views > 1 else 1
    sheet = bpy.data.images.new('Four sides', width=cols * side, height=cols * side)
    pixels = array('f', [0]) * (cols * cols * side * side * 4)
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'views.png')
            for i in range(views):
                scene.frame_set(half if i % 2 else 1)
                a = math.radians(-28 + 90 * i)
                shown = corners(close, ctx.evaluated_depsgraph_get()) if close and i % 2 else points
                if shown is not points:       # over the roofs, from where most of it can be seen
                    middle = sum(shown, Vector()) / len(shown)
                    reach = max((p - middle).length for p in shown) * 4.2

                    def free(view):
                        eye = middle + Vector((math.sin(view[0]), -math.cos(view[0]), view[1])).normalized() * reach
                        return sum(not scene.ray_cast(ctx.evaluated_depsgraph_get(), eye, (p - eye).normalized(), distance=(p - eye).length * .97)[0] for p in shown)
                    a, height = max(((a + math.radians(q), up) for up in (.5, .75, 1.05) for q in range(-80, 81, 20)), key=lambda v: free(v) - .06 * len(shown) * v[1])
                direction = Vector((math.sin(a), -math.cos(a), rise if shown is points else height)).normalized()
                q = (-direction).to_track_quat('-Z', 'Y')
                cam.rotation_euler = q.to_euler()
                inverse = q.inverted()
                aim = sum(shown, Vector()) / len(shown)
                for _ in range(3):            # in the middle of the picture, and as large as it goes
                    seen = [inverse @ (p - aim) for p in shown]
                    away = max(max(abs(p.x), abs(p.y)) * 1.05 * 70 / 18 + p.z for p in seen)
                    low, high = extent([(p.x / (away - p.z), p.y / (away - p.z), 0) for p in seen])
                    aim += q @ ((low + high) / 2 * away)
                seen = [inverse @ (p - aim) for p in shown]
                away = max(max(abs(p.x), abs(p.y)) * 1.05 * 70 / 18 + p.z for p in seen)
                cam.location = aim + away * direction
                cam.data.clip_start, cam.data.clip_end = away / 100, away * 50
                label.hide_render, near = i > 0, away * .02
                label.location, label.data.size = (-near * .245, -near * .243, -near), near * .03
                require('FINISHED' in bpy.ops.render.render(scene=scene.name), 'Four-side render failed.')
                bpy.data.images['Render Result'].save_render(path, scene=scene)
                view = bpy.data.images.load(path, check_existing=False)
                try:
                    row = side * 4
                    data = array('f', [0]) * (side * row)
                    view.pixels.foreach_get(data)
                    for y in range(side):
                        offset = ((y + (cols - 1 - i // 2) * side) * cols + i % 2) * row
                        pixels[offset:offset+row] = data[y*row:(y+1)*row]
                finally:
                    bpy.data.images.remove(view)
            sheet.pixels.foreach_set(pixels)
            sheet.filepath_raw = path
            sheet.file_format = 'PNG'
            sheet.save()
            return base64.b64encode(Path(path).read_bytes()).decode('ascii')
    finally:
        scene.frame_set(1)
        bpy.data.images.remove(sheet)
        written = label.data
        bpy.data.objects.remove(label)
        bpy.data.curves.remove(written)
        bpy.data.materials.remove(ink)
        for font in set(bpy.data.fonts) - fonts:
            bpy.data.fonts.remove(font)


def beside(before, after):
    """Two isolated four-view PNGs. Neither a path nor image data comes from the request."""
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / 'pair.png')
        for column, encoded in enumerate((before, after)):
            Path(path).write_bytes(base64.b64decode(encoded))
            image = bpy.data.images.load(path, check_existing=False)
            try:
                if not column:
                    width, height = image.size
                    stride = width * 4
                    pixels = array('f', [0]) * (stride * height)
                    pair = array('f', [0]) * (2 * stride * height)
                image.pixels.foreach_get(pixels)
                for y in range(height):
                    offset = (2 * y + column) * stride
                    pair[offset:offset + stride] = pixels[y * stride:(y + 1) * stride]
            finally:
                bpy.data.images.remove(image)
        sheet = bpy.data.images.new('Before and after', width=2 * width, height=height)
        try:
            sheet.pixels.foreach_set(pair)
            sheet.filepath_raw, sheet.file_format = path, 'PNG'
            sheet.save()
            return base64.b64encode(Path(path).read_bytes()).decode('ascii')
        finally:
            bpy.data.images.remove(sheet)


def exports():
    folder = Path.home() / 'TerpPilot Exports'
    folder.mkdir(exist_ok=True)
    return folder


def title(objects):
    return re.sub(r'[^\w-]+', '-', next((o.name for o in objects if o.type == 'MESH' and o.name != 'Ground'), 'Asset').split('.')[0])[:40]


def textures(meshes):
    return list({n.image for o in meshes for m in o.data.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image})


def roundtrip(ctx, objects, engine, fmt, publish, out=None, *, subfolder='', color='', hinge=None, handoff=None):
    """Game props use a ground pivot without moving the source or changing a hinge."""
    if not engine or not handoff and not all(o.get('terppilot_set') for o in objects):
        return checked_export(ctx, objects, engine, fmt, publish, out, subfolder=subfolder, color=color, hinge=hinge)
    from .blender_models import STUD, transform
    unit = ctx.scene.unit_settings.scale_length
    with studio(ctx) as stage:
        stage.unit_settings.scale_length = 1
        stage.render.fps, stage.render.fps_base = 24, 1
        copies, motions = {}, {}
        for i, obj in enumerate(objects, 1):
            part = copies[obj] = obj.copy()
            stage.collection.objects.link(part)
            name = re.sub(r'\.\d{3,}', '', obj.name)
            name = re.sub(r'[^\w]+', '_', name).strip('_')[:40] or 'Part'
            part.name = f'{name}_{i}' + ('-col' if engine == 'godot' and not handoff and obj.type == 'MESH' else '')
            part.select_set(True)
            if part.animation_data and (action := part.animation_data.action):
                clip = re.sub(r'\.\d+$', '', action.name)
                if engine == 'godot' and part.get('terppilot_loop'):
                    clip += '-loop'
                motions[part] = clip
        for original, part in copies.items():
            require(not original.parent or original.parent in copies, 'The asset has a parent outside the selection.')
            part.parent = copies.get(original.parent)
        stage.frame_set(1)
        pieces = list(copies.values())
        ctx.view_layer.objects.active = pieces[0]
        low, high = measured(pieces, ctx.evaluated_depsgraph_get())
        foot = (low + high) / 2
        foot.z = low.z - min(o.get('terppilot_lift', 0) for o in pieces if not o.parent) / unit
        # Blender -Y becomes model front +Z in Godot and Unity; Studio faces -Z.
        frame = bpy.data.objects.new('AssetFrame', None)
        stage.collection.objects.link(frame)
        frame.select_set(True)
        if handoff:
            frame.matrix_world = transform(handoff, low, high, unit)
        else:
            frame.matrix_world = (Matrix.Rotation(math.pi if engine == 'roblox' else 0, 4, 'Z')
                                  @ Matrix.Scale(unit / STUD if engine == 'roblox' else unit, 4) @ Matrix.Translation(-foot))
        for part in pieces:
            if not part.parent:
                part.parent = frame
        clips = list(dict.fromkeys(motions.values()))
        clip = ' And '.join(clips)
        asset = title(objects)
        stage.name = clip if fmt == 'fbx' and clip else asset + 'Asset'
        if motions:
            stage.frame_end = round(max(o.animation_data.action.frame_range[1] for o in motions))
        if fmt == 'glb' and engine == 'godot' and len(clips) > 1:
            # Keep one-shots independent of looping actions on other parts.
            for part, name in motions.items():
                data = part.animation_data
                action, data.action = data.action, None
                track = data.nla_tracks.new()
                track.name = name
                track.strips.new(name, 1, action)
            clip = ''
        stage.frame_set(1)
        pieces.append(frame)
        report = checked_export(ctx, pieces, engine, fmt, publish, out, asset=asset, clip=clip)
        if handoff:
            w, d, h = (high - low) * frame.matrix_world.to_scale().x
            return f'Copy of {asset}, {h:.4g} metres tall, {w:.4g} wide, {d:.4g} deep. Y up, -Z forward, bottom centre. With motion. {report}'
        return report


def checked_export(ctx, objects, engine, fmt, publish, out, *, subfolder='', color='', hinge=None, asset='', clip=''):
    """Writes the file, opens it again in an empty scene and compares. Only then it gets its name."""
    require(fmt in ('fbx', 'glb', 'obj'), 'Choose FBX, GLB or OBJ.')
    meshes = [obj for obj in objects if obj.type == 'MESH']
    animated = fmt != 'obj' and any(o.animation_data and (o.animation_data.action or o.animation_data.nla_tracks) for o in objects)
    name = asset or title(objects)
    count, unit = sum(triangles(o.data) for o in meshes), ctx.scene.unit_settings.scale_length
    low, high = measured(meshes, ctx.evaluated_depsgraph_get())
    folder = exports() if publish else None
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = Path(temp) / f'{out.stem if out else name}.{fmt}'
        images = textures(meshes)
        if fmt == 'fbx':
            result = bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'MESH', 'EMPTY'},
                                              bake_anim=animated, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                                              use_mesh_modifiers=True, path_mode='COPY', embed_textures=True, apply_scale_options='FBX_SCALE_UNITS',
                                              axis_up='Y', axis_forward='-Z', use_triangles=True)
        elif fmt == 'obj':
            # The MTL must name the copies beside the OBJ, not the source images.
            originals = [(img, img.filepath_raw, img.file_format) for img in images]
            try:
                for i, img in enumerate(images):
                    img.filepath_raw, img.file_format = str(path.with_name(f'{path.stem}{i or ""}.png')), 'PNG'
                    img.save(filepath=img.filepath_raw, save_copy=True)
                result = bpy.ops.wm.obj_export(filepath=str(path), export_selected_objects=True, apply_modifiers=True, path_mode='STRIP',
                                               export_triangulated_mesh=engine == 'roblox', forward_axis='NEGATIVE_Z', up_axis='Y')
            finally:
                for img, source, kind in originals:
                    img.filepath_raw, img.file_format = source, kind
        else:
            options = {}
            if animated and asset:
                options = dict(export_anim_slide_to_zero=True, export_animation_mode='ACTIVE_ACTIONS' if clip else 'NLA_TRACKS',
                               export_nla_strips_merged_animation_name=clip)
            result = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, use_active_scene=True,
                                               export_apply=True, export_animations=animated, export_yup=True, **options)
        require('FINISHED' in result, 'The game export did not finish.')
        with studio(ctx) as reopened:
            if fmt == 'fbx':
                result = bpy.ops.import_scene.fbx(filepath=str(path), use_image_search=False)
            elif fmt == 'obj':
                result = bpy.ops.wm.obj_import(filepath=str(path))
            else:
                result = bpy.ops.import_scene.gltf(filepath=str(path))
            copies = [obj for obj in reopened.objects if obj.type == 'MESH']
            require('FINISHED' in result and len(copies) == len(meshes) and
                    all(o.data.polygons for o in copies) and (all(o.data.uv_layers and o.data.materials for o in copies) or not all(o.data.uv_layers and o.data.materials for o in meshes)),
                    'The exported meshes or UVs did not reopen correctly.')
            require(sum(triangles(o.data) for o in copies) == count or any(o.modifiers for o in meshes), 'The exported file has other triangles.')
            # Generated glTF clips start at zero, not Blender's frame one.
            reopened.frame_set(hinge['start'] if hinge else 0 if asset and fmt == 'glb' else 1)
            ctx.view_layer.update()
            a, b = measured(copies, ctx.evaluated_depsgraph_get())
            require(all(abs(x - y) <= .01 * y + .000001 for x, y in zip((b - a) * reopened.unit_settings.scale_length, (high - low) * unit)),
                    f'The exported {fmt.upper()} has another size: {tuple(round(v, 3) for v in b - a)} for {tuple(round(v, 3) for v in high - low)}.')
            if color:
                copy, = copies
                require(all(abs(v - 1) < .00001 for v in copy.scale), 'The reopened scale is not applied.')
                require(len(copy.data.materials) == 1 and copy.active_material and
                        all(abs(x-y) < .001 for x, y in zip(copy.active_material.diffuse_color, color)),
                        'The exported material did not reopen in the requested color.')
            got = textures(copies)
            require(bool(got) == bool(images) and all(max(img.size) and img.has_data | (len(img.pixels) > 0) for img in got), 'The colors did not reopen.')
            require(not animated or any(o.animation_data and o.animation_data.action for o in reopened.objects),
                    'The exported animation did not reopen.')
            if hinge:
                verify_hinge(reopened, copies[0], hinge)
        if out:                               # a tool named the place
            for part in Path(temp).iterdir():
                shutil.copyfile(part, out if part == path else out.parent / part.name)
        if folder:
            final = folder / f'{name}-{secrets.token_hex(3)}{"" if fmt == "obj" else "." + fmt}'
            if subfolder:
                final = folder / subfolder / final.name
                require(not os.path.lexists(final.parent), 'That folder already exists. Choose a new one.')
                # Publish the complete verified export, never write inside an existing directory.
                ready = Path(temp) / 'ready'
                ready.mkdir()
                os.link(path, ready / final.name)
                ready.rename(final.parent)
            elif fmt == 'obj':                  # with its colors, so a folder
                final.mkdir()
                for part in Path(temp).iterdir():
                    os.link(part, final / part.name)
                final = final / path.name
            else:
                os.link(path, final)          # exclusive, never overwrite an existing file
            shown = final.relative_to(folder).as_posix()
            still = ' OBJ files carry no motion.' if fmt == 'obj' and any(o.animation_data for o in objects) else ''
            units = ' Import in studs without merging meshes.' if asset and engine == 'roblox' else ''
            collision = ' In Godot add collision to the OBJ, or export GLB for automatic collision.' if asset and engine == 'godot' and fmt == 'obj' else ''
            return f'Saved and reopened {shown} in TerpPilot Exports.{still}{units}{collision}'
        return f'Test {fmt.upper()} reopened.'


def gamecopy(ctx, cmd, out=None):
    """Bake the measured world-space shape into a fresh mesh. Leave the original and its undo stack alone."""
    if 'target' in cmd:
        from . import blender_models
        return blender_models.export(ctx, cmd, sys.modules[__name__])
    more = dict(axis='height', times=0, name='', rgb=[])
    exact({**more, **cmd}, 'action folder value color axis times name rgb', 'Game copy')
    cmd = {**more, **cmd}
    color, folder, rgb = cmd['color'], cmd['folder'], cmd['rgb'] or list(COLORS.get(cmd['color'], ()))
    require(ctx.mode == 'OBJECT', 'Switch to Object Mode first.')
    require(isinstance(color, str) and len(color) <= 40 and (not color or len(rgb) == 3 and all(type(c) in (int, float) and 0 <= c <= 1 for c in rgb)), 'Choose a plain color.')
    require(cmd['axis'] in ('height', 'width', 'depth', 'longest') and type(cmd['times']) in (int, float) and 0 <= cmd['times'] <= 1000, 'Give one size in metres.')
    require(isinstance(folder, str) and (not folder or re.fullmatch(r'[\w-]{1,48}', folder) and
            not re.fullmatch(r'(?i)con|prn|aux|nul|(?:com|lpt)[0-9¹²³]', folder)), 'Give a short new folder name, not a path.')
    size = number(cmd, .001, 10000) if cmd['value'] else 0
    source = called(ctx, cmd['name']) if cmd['name'] else single(ctx)
    require(not (source.animation_data or source.constraints or source.data.shape_keys) and source.data.polygons, 'Select a static mesh without constraints, motion or shape keys.')
    graph, unit = ctx.evaluated_depsgraph_get(), ctx.scene.unit_settings.scale_length
    low, high = measured([source], graph)
    spans = dict(width=high.x - low.x, depth=high.y - low.y, height=high.z - low.z)
    spans['longest'] = max(spans.values()) if cmd['axis'] == 'longest' else 0
    require(max(spans.values()) > 1e-6 and (not size or spans[cmd['axis']] > 1e-6), f"The mesh has no {cmd['axis']}.")
    factor = size / spans[cmd['axis']] if size else (cmd['times'] or 1) * unit
    transform = Matrix.Scale(factor, 4) @ source.matrix_world.to_3x3().to_4x4()
    require(abs(transform.determinant()) > 1e-15, 'The mesh has a zero scale.')
    with studio(ctx) as stage:
        stage.unit_settings.scale_length = 1
        mesh = bpy.data.meshes.new_from_object(source.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        obj = bpy.data.objects.new(source.name, mesh)
        stage.collection.objects.link(obj)
        ctx.view_layer.objects.active = obj
        obj.select_set(True)
        mesh.transform(transform)
        if transform.determinant() < 0:
            mesh.flip_normals()
        if color:
            mesh.materials.clear()
            finish(obj, dict(color=color, finish='', rgb=rgb))
        mesh.update()
        ctx.view_layer.update()
        low, high = measured([obj], ctx.evaluated_depsgraph_get())
        now = dict(width=high.x - low.x, depth=high.y - low.y, height=high.z - low.z)
        now['longest'] = max(now.values())
        require(not size or abs(now[cmd['axis']] - size) < size * .0001, 'Could not verify the size.')
        report = roundtrip(ctx, [obj], 'godot', 'glb', out is None, out, subfolder=folder, color=rgb if color else '')
    shown = f'{size:g} metre{"s" * (size != 1)} tall, scale applied' if size and cmd['axis'] == 'height' else f"{now['height']:.4g} metres tall, {now['width']:.4g} wide, {now['depth']:.4g} deep, scale applied"
    return dict(say=f"{color.capitalize() + ' copy' if color else 'Copy'} of {source.name}, {shown}. {report} Kept the original.")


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


def viewport(ctx):
    area = ctx.area if ctx.area and ctx.area.type == 'VIEW_3D' else None
    return area and area.spaces.active


def bar_in_region(ctx, hwnd, bar):
    """Physical screen rectangle to Blender region pixels, with the origin at bottom left."""
    x, y, w, h = bar
    user = ctypes.windll.user32
    point, rect = wintypes.POINT(x, y), wintypes.RECT()
    if not (user.ScreenToClient(hwnd, ctypes.byref(point)) and user.GetClientRect(hwnd, ctypes.byref(rect)) and rect.right and rect.bottom):
        return None
    sx, sy = ctx.window.width / rect.right, ctx.window.height / rect.bottom
    return point.x * sx - ctx.region.x, ctx.window.height - (point.y + h) * sy - ctx.region.y, w * sx, h * sy


def frame_clear(view, region, bar, corners):
    """Fit all eight corners above, below, left or right of the bar. Choose the closest view."""
    w, h = region.width, region.height
    x, y, wide, tall = bar
    if x >= w or y >= h or x + wide <= 0 or y + tall <= 0:
        return
    view.update()
    ortho = view.view_perspective == 'ORTHO'
    focal = view.window_matrix[0][0] * w / 2 * (view.view_distance if ortho else 1)
    turn = view.view_rotation.inverted()
    points = [turn @ (p - view.view_location) for p in corners]

    def fit(axis, start, end, span):
        # At distance d a corner projects to focal * (x - pan) / (d - z).
        # Intersect all the allowed pan intervals to find the first d that fits.
        left, right = (start - span / 2) / focal, (end - span / 2) / focal
        low = max(p[axis] + (0 if ortho else right * p.z) for p in points)
        high = min(p[axis] + (0 if ortho else left * p.z) for p in points)
        return (low - high) / (right - left), (low + high) / 2, (left + right) / 2

    best = None
    for l, b, r, t in ((0, y + tall, w, h), (0, 0, w, y), (0, 0, x, h), (x + wide, 0, w, h)):
        gap = .08 * min(r - l, t - b)
        if gap < 1:
            continue
        dx, px, ax = fit(0, l + gap, r - gap, w)
        dy, py, ay = fit(1, b + gap, t - gap, h)
        distance = max(.02, dx, dy)
        if best is None or distance < best[0]:
            best = distance, Vector((px - distance * ax, py - distance * ay, 0))
    if best:
        view.view_distance = best[0]
        view.view_location += view.view_rotation @ best[1]


def show(space, objects, unit, frame, *, region=None, bar=None):
    """Colors in the Solid view, which shows plain gray otherwise. Frame a newly made model clear of the bar.
    Returns how it was: a view is not part of Blender's undo."""
    view, look = space.region_3d, space.shading
    before = dict(color=look.color_type)
    if look.type == 'SOLID' and look.color_type == 'MATERIAL':
        look.color_type = 'TEXTURE'
    if frame:
        before.update(place=view.view_location.copy(), far=view.view_distance, turn=view.view_rotation.copy(), how=view.view_perspective)
        corners = [o.matrix_world @ Vector(c) for o in objects if o.type == 'MESH' for c in o.bound_box]
        low, high = extent(corners)
        view.view_perspective = 'PERSP' if view.view_perspective == 'CAMERA' else view.view_perspective
        view.view_location = (low + high) / 2
        view.view_distance = max(.02, (high - low).length * max(1, space.lens / 50) * 1.25)
        view.view_rotation = Euler((math.radians(68), 0, math.radians(-28))).to_quaternion()
        if bar and region:
            frame_clear(view, region, bar, corners)
    return before


def unshow(space, before):
    if space.shading.type == 'SOLID' and space.shading.color_type == 'TEXTURE':
        space.shading.color_type = before['color']
    if 'place' in before:
        view = space.region_3d
        view.view_location, view.view_distance, view.view_rotation, view.view_perspective = before['place'], before['far'], before['turn'], before['how']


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


def asset(ctx, cmd, bar=None):
    require(ctx.mode == 'OBJECT' and ctx.preferences.edit.use_global_undo and ctx.preferences.edit.undo_steps >= 2,
            'Use Object Mode with Global Undo on.')
    act = cmd['action']
    if act == 'begin':
        pending_asset.clear()
        source = named_source(ctx, cmd['wear'])
        ticket = secrets.token_hex(16)
        pending_asset.update(ticket=ticket, scene=ctx.scene.as_pointer(), unit=ctx.scene.unit_settings.scale_length,
                             source=source_geometry(source), wear=cmd['wear'], expires=time.monotonic() + 600)
        return dict(ticket=ticket, catalog=props.catalog())
    job = pending_asset
    require(job and job['ticket'] == cmd['ticket'] and job['scene'] == ctx.scene.as_pointer()
            and job['unit'] == ctx.scene.unit_settings.scale_length and time.monotonic() < job['expires'],
            'The Blender scene or request changed. Ask again.')
    source = named_source(ctx, job['wear'])
    require(source_geometry(source) == job['source'], 'The selected prop changed.')
    if act == 'draft':
        design, engine = cmd['design'], cmd['engine']
        if cmd.get('compare'):
            require(job.get('ready', {}).get('new') and design.get('new') and job['engine'] == engine, 'Preview the new design first.')
            job['best'] = {key: job[key] for key in ('ready', 'engine', 'say', 'picture')}
        else:
            job.pop('best', None)
        job.pop('ready', None)
        try:
            if source:
                require(design['wear'] == job['wear'] and design['level'] in (1, 2, 3) and engine == '', 'Unknown finish.')
                check_mesh(source.data, needs_uv=False)
            else:
                validate_design(design, engine)
            with studio(ctx) as stage:
                close, made, made_with = [], [], []
                objects = assemble(ctx, design, source, close, made, made_with)
                unit = ctx.scene.unit_settings.scale_length
                made = facts(made, unit, made_with[0]) if made_with else []
                ground = [o for o in objects if o.name.startswith('Ground')]
                low, high = measured(ground or objects, ctx.evaluated_depsgraph_get())
                wide = max(high.x - low.x, high.y - low.y) * unit
                faces = sum(triangles(o.data) for o in objects if o.type == 'MESH')
                say, points = audit(ctx, objects, engine)
                picture = pictures(stage, points, side=256, close=close, quick=True) if design.get('new') else pictures(stage, points, close=close)
                spots = [o.location * ctx.scene.unit_settings.scale_length for o in objects if not o.parent and not o.name.startswith('Ground')]
                near = min(((a - b).to_2d().length for i, a in enumerate(spots) for b in spots[i + 1:]), default=0) if len(spots) < 41 else 0
        except ValueError as exc:
            return dict(problem=str(exc))
        job.update(ready=design, engine=engine, say=say, picture=picture)
        if cmd.get('compare'):
            picture = beside(job['best']['picture'], picture)
        return dict(say=say, picture=picture, near=near, made=made, wide=wide, faces=faces)
    if act == 'picture':                      # save just the winner, never the comparison
        if cmd.get('best'):
            require(job.get('best'), 'There is no earlier draft.')
            job.update(job.pop('best'))
        require(job.get('picture'), 'There is no picture yet.')
        path = exports() / f'Preview-{secrets.token_hex(3)}.png'
        with path.open('xb') as f:
            f.write(base64.b64decode(job['picture']))
        return dict(say=f'The picture is {path.name} in TerpPilot Exports.')
    require(act == 'install' and job.get('ready'), 'Preview the new design first.')
    design, engine, say = job['ready'], job['engine'], job['say']
    pending_asset.clear()
    fmt = cmd['export'] if isinstance(cmd['export'], str) else ('glb' if engine == 'godot' else 'fbx')
    with studio(ctx):
        objects = assemble(ctx, design, source)
        checked, _ = audit(ctx, objects, engine)
        require(say.startswith(checked), 'The prop changed after the preview.')
        for obj in objects:
            obj.select_set(True)
        ctx.view_layer.objects.active = objects[-1]
        result = roundtrip(ctx, objects, engine, fmt, cmd['export'])

    def place(context):
        for old in context.selected_objects:
            old.select_set(False)
        added = assemble(context, design, source)
        for obj in added:
            obj.select_set(True)
        context.view_layer.objects.active = added[0]
        return f'Added {len(added)} object{"s" if len(added) > 1 else ""}. {say} {result}'
    space = viewport(ctx)
    empty = not any(o.type == 'MESH' and o.visible_get() for o in ctx.scene.objects)
    done = voiced(ctx, dict(make=place, whole=True))
    if space:
        frame = not source and (empty or bar and space.region_3d.view_perspective != 'CAMERA')
        before = show(space, ctx.selected_objects, ctx.scene.unit_settings.scale_length, frame, region=ctx.region, bar=bar)
        group.setdefault('looked', (space, before))
    return done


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
            job['say'] = job['make'](context) if 'make' in job else edit(context, job['command'], job['hwnd'])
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
    if act in ('begin', 'draft', 'picture', 'install'):
        bar = bar_in_region(ctx, job['hwnd'], job['bar']) if act == 'install' and job.get('bar') else None
        return asset(ctx, cmd, bar)
    if act == 'gamecopy':
        return gamecopy(ctx, cmd)
    if act == 'scene':
        return scene_job(ctx, cmd)
    if act == 'export' and any(o.get('terppilot_set') for o in ctx.selected_objects):
        return export_asset(ctx, cmd)
    if act == 'list':
        return dict(say=listed(ctx))
    if act == 'inspect':
        require(ctx.mode == 'OBJECT', 'Switch to Object Mode to check the evaluated mesh.')
        return dict(say=inspect(ctx, single(ctx)))
    if act == 'view':
        return dict(say=view(ctx, cmd['side']))
    if act in ('render', 'export'):
        return dict(say=output(ctx, cmd))
    if act == 'undo':
        require(together(ctx) and cmd.get('mark', group['mark']) == group['mark'] and bpy.ops.ed.undo.poll(),
                'I cannot safely undo that group. Check Blender’s Undo History.')
        op = group['op']
        looked = group.get('looked')
        forget()
        require('FINISHED' in bpy.ops.ed.undo('EXEC_DEFAULT', True), 'Blender could not undo the voice edits.')
        if looked and viewport(ctx) == looked[0]:
            unshow(*looked)
        ops = ctx.window_manager.operators
        require(not ops or ops[-1].as_pointer() != op, 'I could not verify that undo. Check Undo History.')
        return dict(say='Undid the last group of Blender edits. Exported files stay.')
    return voiced(ctx, job)


def voiced(ctx, job):
    """One step in Blender's undo history. He takes it back with one word."""
    require(ctx.preferences.edit.use_global_undo and ctx.preferences.edit.undo_steps >= 2, 'Enable Global Undo in Blender first.')
    # A multi-object job is one boundary, even between two ordinary voice edits.
    same = not (job.get('whole') or group.get('whole')) and together(ctx)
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
    group.update(op=ops[-1].as_pointer(), scene=ctx.scene.as_pointer(), mode=ctx.mode, file=bpy.data.filepath, whole=job.get('whole'))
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
            if job['command']['action'] in ('render', 'export', 'gamecopy'):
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


def alone():
    """Switches off the single file of an older TerpPilot: two would answer the same requests."""
    for module in ('blender_pilot', 'terppilot_blender'):
        if module == __package__ or module not in bpy.context.preferences.addons:
            continue
        old = sys.modules.get(module)
        bpy.ops.preferences.addon_disable(module=module)
        if old and bpy.app.timers.is_registered(old.tick):
            bpy.app.timers.unregister(old.tick)
        if not hasattr(bpy.types, 'WM_OT_terppilot_edit'):
            bpy.utils.register_class(VoiceEdit)
    # Blender strips bl_info when it loads an extension from a manifest.
    (slot / 'version').write_text('0.5.2', encoding='ascii')


@persistent
def loaded(*args):
    clear_file()
    timers = bpy.app.timers
    if not timers.is_registered(tick):
        timers.register(tick, persistent=True)
    # A startup .blend can load before the one-shot callback runs. Only
    # after registration may we switch off a previous helper and signal ready.
    if not timers.is_registered(alone) and not (slot / 'version').exists():
        timers.register(alone, persistent=True)


def register():
    global slot
    slot = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot' / 'Blender' / str(os.getpid())
    slot.mkdir(parents=True, exist_ok=True)
    (slot / 'version').unlink(missing_ok=True)
    bpy.utils.register_class(VoiceEdit)
    bpy.app.handlers.depsgraph_update_post.append(changed)
    for hooks in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre):
        hooks.append(forget)
    bpy.app.handlers.load_pre.append(clear_file)
    bpy.app.handlers.load_post.append(loaded)
    loaded()


def unregister():
    (slot / 'version').unlink(missing_ok=True)
    for job in (tick, alone):
        if bpy.app.timers.is_registered(job):
            bpy.app.timers.unregister(job)
    for hooks in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre):
        hooks.remove(forget)
    bpy.app.handlers.load_pre.remove(clear_file)
    bpy.app.handlers.load_post.remove(loaded)
    bpy.app.handlers.depsgraph_update_post.remove(changed)
    bpy.utils.unregister_class(VoiceEdit)
    clear_file()


def selection(ctx):
    objects = ctx.selected_objects
    require(1 <= len(objects) <= 300 and all(o.type == 'MESH' and o.visible_get() and o.data.polygons
            and o.is_editable and len(o.users_scene) == 1 for o in objects),
            'Select one to 300 visible local meshes in just this scene.')
    return objects


def shared_finish(objects, cmd):
    target = cmd['target']
    if target:
        require(re.fullmatch('[a-z]{1,32}', target), 'Give one kind of object.')
        singular = target[:-2] if target.endswith('xes') else target.removesuffix('s')
        require(all(singular in re.findall('[a-z]+', o.name.casefold()) for o in objects),
                'Select only the meshes of the kind you named.')
    require(cmd['finish'] in ('metallic', 'metal', 'wood', 'matte', 'glossy') and cmd['color'] in COLORS,
            'Choose a plain finish or worn wood.')
    require(all(o.data.users == 1 and o.data.is_editable and len(o.material_slots) < 32766 for o in objects),
            'Make every selected mesh single-user before sharing a finish.')
    finish(objects[0], cmd)
    mat = objects[0].active_material
    if cmd['finish'] == 'wood':
        mat.name = 'Worn wood'
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Roughness'].default_value = mat.roughness = .86
        grain = tree.nodes.new('ShaderNodeTexWave')
        grain.inputs['Scale'].default_value = 6
        grain.inputs['Distortion'].default_value = 9
        grain.inputs['Detail'].default_value = 4
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color = (.12, .047, .021, 1)
        ramp.color_ramp.elements[1].color = (.56, .32, .15, 1)
        bump = tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .18
        bump.inputs['Distance'].default_value = .025
        tree.links.new(grain.outputs['Fac'], ramp.inputs[0])
        tree.links.new(ramp.outputs[0], shader.inputs['Base Color'])
        tree.links.new(grain.outputs['Fac'], bump.inputs['Height'])
        tree.links.new(bump.outputs[0], shader.inputs['Normal'])
        require(shader.inputs['Normal'].is_linked and shader.inputs['Base Color'].is_linked, 'Check the wood shader.')
    for obj in objects[1:]:
        assign(obj, mat)
    label = 'worn wood' if cmd['finish'] == 'wood' else f"{cmd['color']} {cmd['finish']}"
    return f'{len(objects)} selected meshes share one {label} material.'


def at_budget(ctx, objects, cmd):
    limit = cmd['limit']
    require(type(limit) is int and 100 <= limit <= 200000 and type(cmd['face']) is bool, 'Give a triangle limit.')
    faces = [o for o in objects if re.search(r'(?i)(?:^|[. _-])(?:face|head)(?:$|[. _-])', o.name)]
    targets = [o for o in objects if o not in faces]
    require(targets and (faces or not cmd['face']), 'Select the body and its separate Face or Head mesh.')
    if cmd.get('rig'):
        if cmd.get('target'):
            require(all(cmd['target'] in re.findall('[a-z]+', o.name.casefold()) for o in objects),
                    'Select only the character you named.')
        rigs = {o.find_armature() for o in objects}
        require(None not in rigs and len(rigs) == 1, 'Select only meshes bound to the same armature.')
    else:
        require(len(targets) == 1 and not targets[0].modifiers, 'Select one static body, or name the rig and its head.')
    require(all(not (o.data.shape_keys or o.animation_data or o.constraints) and
                all(m.type in ('ARMATURE', 'SUBSURF') and m.show_viewport and m.show_render and
                    (m.type != 'SUBSURF' or m.levels == m.render_levels) for m in o.modifiers) for o in targets),
            'Use matching preview and render detail, with only rig and subdivision modifiers.')
    graph = ctx.evaluated_depsgraph_get()
    protected = sum(triangles(o.evaluated_get(graph).data) for o in faces)
    count = sum(triangles(o.evaluated_get(graph).data) for o in targets)
    if count + protected < limit:
        return f'Already under the limit at {count + protected:,} triangles. No reduction needed.'
    ratio = (limit - protected - 4 * len(targets)) / count
    require(.1 <= ratio < 1, 'Too little of the body would remain after reserving the protected meshes.')
    shape = [measured([o], graph) for o in targets]
    added = []
    try:
        for obj in targets:
            mod = obj.modifiers.new('Triangle budget', 'DECIMATE')
            added.append((obj, mod))
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
        ctx.view_layer.update()
        after = sum(triangles(o.evaluated_get(graph).data) for o in objects)
        require(0 < after < limit, 'The adjustable modifiers could not meet the limit.')
        for obj, (low, high) in zip(targets, shape):
            a, b = measured([obj], graph)
            require(max((a - low).length, (b - high).length) <= .02 * (high - low).length,
                    'The reduction changed the outline too much.')
    except (ValueError, RuntimeError):
        for obj, mod in added:
            obj.modifiers.remove(mod)
        raise
    return f'{after:,} triangles at this frame including {protected:,} untouched. Added {len(added)} adjustable modifiers.'


def lods(ctx, source):
    require(not (source.animation_data or source.parent or source.constraints or source.data.shape_keys) and
            all(m.type in ('SUBSURF', 'BEVEL', 'TRIANGULATE', 'DECIMATE') for m in source.modifiers),
            'Select a static, unparented prop for lower-detail copies.')
    graph = ctx.evaluated_depsgraph_get()
    counts = [triangles(source.evaluated_get(graph).data)]
    levels = []
    try:
        for index, ratio in enumerate((.6, .3), 1):
            obj = source.copy()
            levels.append(obj)
            obj.name = f'{source.name[:48]}_LOD{index}'
            obj.hide_render = True
            ctx.scene.collection.objects.link(obj)
            mod = obj.modifiers.new('Lower detail', 'DECIMATE')
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            ctx.view_layer.update()
            count = triangles(obj.evaluated_get(graph).data)
            require(0 < count < counts[-1], 'I could not make two successively lighter meshes.')
            counts.append(count)
            obj.hide_set(True)
    except (ValueError, RuntimeError):
        for obj in levels:
            bpy.data.objects.remove(obj, do_unlink=True)
        raise
    return f'Kept {counts[0]:,} triangles. Two hidden LOD copies share the source mesh: {counts[1]:,} and {counts[2]:,} evaluated.'


def collision(ctx, objects, shape):
    require(shape in ('box', 'hull'), 'Choose a box or convex hull.')
    graph = ctx.evaluated_depsgraph_get()
    low, high = measured(objects, graph)
    center = (low + high) / 2
    require(min(high - low) > 1e-6, 'A collision volume needs three dimensions.')
    bm = bmesh.new()
    try:
        if shape == 'box':
            bmesh.ops.create_cube(bm, size=1)
            bmesh.ops.scale(bm, vec=high - low, verts=list(bm.verts))
        else:
            require(sum(len(o.evaluated_get(graph).data.vertices) for o in objects) <= 100000,
                    'Use fewer than 100,000 vertices for a convex hull.')
            for obj in objects:
                source = obj.evaluated_get(graph)
                for v in source.data.vertices:
                    bm.verts.new(source.matrix_world @ v.co - center)
            bmesh.ops.convex_hull(bm, input=list(bm.verts))
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        require(bm.faces and all(e.is_manifold for e in bm.edges) and bm.calc_volume() > 1e-12,
                'The selection did not yield a closed collision volume.')
        a, b = extent([v.co for v in bm.verts])
        require(max((a + center - low).length, (b + center - high).length) < .0001 * (high - low).length,
                'The collision bounds do not match the selection.')
        mesh = bpy.data.meshes.new('Collision')
        bm.to_mesh(mesh)
    finally:
        bm.free()
    proxy = bpy.data.objects.new(f'{objects[0].name[:44]}_Collision_{shape}', mesh)
    proxy.location = center
    proxy.display_type = 'WIRE'
    proxy.hide_render = True
    ctx.scene.collection.objects.link(proxy)
    return f'Added {proxy.name}, a separate wire collision mesh with {triangles(mesh)} triangles. No physics settings changed.'


def size_at_base(ctx, obj, height):
    require(min(obj.scale) > 0 and not any(obj.lock_scale) and not any(obj.lock_location)
            and tuple(obj.delta_scale) == (1, 1, 1) and not obj.delta_location.length,
            'Use positive scale and clear transform locks and deltas first.')
    graph = ctx.evaluated_depsgraph_get()
    low, high = measured([obj], graph)
    require(high.z > low.z, 'This mesh has no height.')
    pivot = (low + high) / 2
    pivot.z = low.z
    factor = height / (high.z - low.z) / ctx.scene.unit_settings.scale_length
    original = obj.matrix_world.copy()
    scale = obj.scale.copy()
    location = obj.location.copy()
    obj.location = pivot
    obj.scale = (1, 1, 1)
    ctx.view_layer.update()
    bake = obj.matrix_world.inverted() @ Matrix.Translation(pivot) @ Matrix.Scale(factor, 4) @ Matrix.Translation(-pivot) @ original
    obj.data.transform(bake)
    obj.data.update()
    ctx.view_layer.update()
    a, b = measured([obj], graph)
    if max((a - pivot - (low - pivot) * factor).length, (b - pivot - (high - pivot) * factor).length,
           (obj.matrix_world.translation - pivot).length) > .0001 * (high.z - low.z) * factor:
        obj.data.transform(bake.inverted())
        obj.data.update()
        obj.location, obj.scale = location, scale
        raise ValueError('I could not verify that pivot and size.')
    return f'Height {(b.z-a.z)*ctx.scene.unit_settings.scale_length:g} metres. Scale applied, pivot at bottom center.'


def atlas(obj):
    """Bake opaque, directly UV-mapped base colors by copying texels, not lighting."""
    mesh = obj.data
    require(len(mesh.uv_layers) == 1 and all(slot.link == 'DATA' for slot in obj.material_slots),
            'Use one UV map and mesh materials.')
    used = {f.material_index for f in mesh.polygons}
    sources, tiles = {}, {}
    style = None
    for index in used:
        mat = mesh.materials[index] if index < len(mesh.materials) else None
        require(mat and mat.use_nodes and not mat.node_tree.animation_data, 'Use plain textured materials.')
        tree = mat.node_tree
        nodes = [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED']
        require(len(nodes) == 1 and all(n.type in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL', 'TEX_IMAGE') for n in tree.nodes),
                'I can only combine direct base-color images, not other shader effects.')
        inputs = nodes[0].inputs
        links = inputs['Base Color'].links
        require(len(links) == 1 and all(not i.is_linked for i in inputs if i.name != 'Base Color')
                and inputs['Alpha'].default_value == 1, 'Use opaque materials with only base color linked.')
        tex = links[0].from_node
        require(tex.type == 'TEX_IMAGE' and tex.image and not tex.inputs['Vector'].is_linked and
                tex.projection == 'FLAT' and tex.image.source in ('FILE', 'GENERATED') and
                tex.image.colorspace_settings.name == 'sRGB' and min(tex.image.size) > 0,
                'Use loaded sRGB images without mapping nodes.')
        signature = (inputs['Roughness'].default_value, inputs['Metallic'].default_value,
                     tex.interpolation, tuple(tex.image.size))
        require(style is None or style == signature, 'Match the finishes, image sizes and filtering first.')
        style = signature
        tiles[index] = sources.setdefault(tex.image, len(sources))
    width, height = style[-1]
    cols = math.ceil(math.sqrt(len(sources)))
    rows = math.ceil(len(sources) / cols)
    w, h = cols * width, rows * height
    require(max(w, h) <= 2048, 'Use smaller textures for one sheet up to 2048 pixels.')
    layer = mesh.uv_layers.active
    uv = np.empty(len(layer.data) * 2, dtype=np.float32)
    layer.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    require(np.all((uv >= 0) & (uv <= 1)), 'The UVs repeat outside the image.')
    if len(sources) > 1:
        require(np.all((uv >= (1 / width, 1 / height)) & (uv <= (1 - 1 / width, 1 - 1 / height))),
                'Leave a texel around each image to avoid bleeding.')
        for face in mesh.polygons:
            tile = tiles[face.material_index]
            uv[face.loop_start:face.loop_start + face.loop_total] += (tile % cols, tile // cols)
        uv /= (cols, rows)
    pixels = np.zeros((h, w, 4), dtype=np.float32)
    sample = np.empty(width * height * 4, dtype=np.float32)
    for image, tile in sources.items():
        image.pixels.foreach_get(sample)
        x, y = tile % cols * width, tile // cols * height
        pixels[y:y+height, x:x+width] = sample.reshape(height, width, 4)
    sheet = bpy.data.images.new('Base Color Atlas', width=w, height=h, alpha=False)
    result = mesh.copy()
    material = mesh.materials[next(iter(used))].copy()
    try:
        sheet.pixels.foreach_set(pixels.ravel())
        sheet.update()
        sheet.pack()
        require(sheet.packed_file and tuple(sheet.size) == (w, h), 'Could not pack the base colors.')
        tree = material.node_tree
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        shader.inputs['Base Color'].links[0].from_node.image = sheet
        result.materials.clear()
        result.materials.append(material)
        result.uv_layers.active.data.foreach_set('uv', uv.ravel())
        result.update()
        require(all(f.material_index == 0 for f in result.polygons) and triangles(result) == triangles(mesh),
                'The atlas did not cover every face.')
    except (ValueError, RuntimeError):
        bpy.data.batch_remove(ids=[sheet, result, material])
        raise
    obj.data = result
    return f'Baked {len(used)} materials into one packed {w} by {h} base color sheet on {obj.name}.'


def color_versions(ctx, obj, colors):
    require(isinstance(colors, list) and len(colors) == len(set(colors)) == 3 and all(c in COLORS for c in colors),
            'Name three different plain colors.')
    low, high = measured([obj], ctx.evaluated_depsgraph_get())
    folder = exports()
    target = folder / f'{title([obj])}-{secrets.token_hex(4)}'
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        ready = Path(temp) / 'versions'
        ready.mkdir()
        for color in colors:
            gamecopy(ctx, dict(folder='', value=(high.z - low.z) * ctx.scene.unit_settings.scale_length,
                               color=color), ready / f'{color}.glb')
        require(not os.path.lexists(target), 'That export folder already exists.')
        ready.rename(target)
    return dict(say=f"Reopened three GLBs ({', '.join(colors)}) in TerpPilot Exports/{target.name}. Kept the original.")


def verify_hinge(scene, obj, cmd):
    action = obj.animation_data and obj.animation_data.action
    start, end = cmd['start'], cmd['end']
    require(action and tuple(round(t) for t in action.frame_range) == (start, end), 'The animation frames changed.')
    frame, sub = scene.frame_current, scene.frame_subframe
    try:
        for at, degrees in ((start, cmd['initial']), (end, cmd['value'])):
            scene.frame_set(at)
            goal = Matrix.Rotation(math.radians(degrees), 3, cmd['axis']).to_quaternion()
            require(abs(obj.matrix_world.to_quaternion().dot(goal)) > .99999, 'The hinge angle changed.')
    finally:
        scene.frame_set(frame, subframe=sub)


def hinge(ctx, obj, cmd):
    axis = cmd['axis']
    require(axis in ('X', 'Y', 'Z') and type(cmd['start']) is type(cmd['end']) is int and
            1 <= cmd['start'] < cmd['end'] <= 1000, 'Specify a local axis and two frames.')
    numeric(cmd['initial'], -180, 180, 'starting angle')
    numeric(cmd['value'], -180, 180, 'ending angle')
    require(0 < abs(cmd['value'] - cmd['initial']) <= 180, 'Choose a swing of up to 180 degrees.')
    require(obj.rotation_mode == 'XYZ' and not obj.rotation_euler.to_quaternion().angle and not any(obj.lock_rotation)
            and not obj.delta_rotation_euler.to_quaternion().angle and min(obj.scale) > 0,
            'Use an unlocked XYZ prop with rotation applied and its origin already on the hinge.')
    require(obj.data.uv_layers and obj.data.materials, 'Give the part a UV map and material first.')
    def key(part):
        keys(part, 'rotation_euler', 'XYZ'.index(axis), [((cmd['start'] - 1) / 24, math.radians(cmd['initial'])),
             ((cmd['end'] - 1) / 24, math.radians(cmd['value']))])
    with studio(ctx) as stage:
        part = obj.copy()
        stage.collection.objects.link(part)
        ctx.view_layer.objects.active = part
        part.select_set(True)
        stage.frame_start, stage.frame_end = cmd['start'], cmd['end']
        key(part)
        verify_hinge(stage, part, cmd)
        stage.frame_set(cmd['start'])
        result = roundtrip(ctx, [part], '', 'glb', True, hinge=cmd)
    key(obj)
    verify_hinge(ctx.scene, obj, cmd)
    return f"Animated local {axis} from {cmd['initial']:g} to {cmd['value']:g} degrees, frames {cmd['start']} to {cmd['end']}. {result}"


def evening(ctx):
    scene = ctx.scene
    require(scene.camera and scene.camera.type == 'CAMERA', 'Set a scene camera first.')
    lamp = bpy.data.lights.new('Evening', 'SUN')
    sun = bpy.data.objects.new('Evening', lamp)
    scene.collection.objects.link(sun)
    lamp.energy, lamp.color, lamp.angle = 2.2, (1, .38, .12), .18
    sun.rotation_euler = Vector((.8, 1, -.48)).to_track_quat('-Z', 'Y').to_euler()
    ctx.view_layer.update()
    try:
        require(sun.visible_get() and not sun.hide_render and lamp.energy > 0, 'The evening light is hidden.')
        result = output(ctx, dict(action='render'))
    except (ValueError, OSError, RuntimeError):
        bpy.data.objects.remove(sun, do_unlink=True)
        bpy.data.lights.remove(lamp)
        raise
    return 'Added a low warm sun. ' + result


def scene_job(ctx, cmd):
    task = cmd['task']
    require(ctx.mode == 'OBJECT', 'Use Object Mode for a whole scene request.')
    if task == 'diagnose':
        obj = single(ctx)
        notes = [inspect(ctx, obj)]
        for slot in obj.material_slots:
            mat = slot.material
            if not mat:
                continue
            if mat.node_tree and mat.use_nodes:
                for node in mat.node_tree.nodes:
                    if node.type == 'TEX_IMAGE' and (not node.image or not node.image.has_data):
                        notes.append('An image texture is missing or not loaded.')
                    if node.type == 'BSDF_PRINCIPLED':
                        base = node.inputs['Base Color']
                        if not base.is_linked and max(base.default_value[:3]) < .015:
                            notes.append('Near-black base color on a shader; check the material in the game.')
            elif max(mat.diffuse_color[:3]) < .015:
                notes.append('The material is nearly black.')
        return dict(say=' '.join(dict.fromkeys(notes)) + ' Engine lighting and import settings are not visible here. Nothing changed.')
    if task == 'versions':
        return color_versions(ctx, single(ctx), cmd['colors'])

    def apply(context):
        if task == 'evening':
            return evening(context)
        objects = selection(context)
        if task == 'shared':
            return shared_finish(objects, cmd)
        if task == 'budget':
            return at_budget(context, objects, cmd)
        if task == 'lod':
            return lods(context, single(context))
        if task == 'collision':
            return collision(context, objects, cmd['shape'])
        if task == 'match':
            ref = context.active_object
            require(len(objects) == 2 and ref in objects and len(ref.material_slots) == 1 and ref.active_material,
                    'Select just the target and an active reference with one material.')
            other, = [o for o in objects if o != ref]
            require(other.data.is_editable and other.data.users == 1 and all(slot.link == 'DATA' for slot in other.material_slots),
                    'Make the target mesh single-user with mesh materials first.')
            assign(other, ref.active_material)
            return f'{other.name} now shares {ref.name}’s material. Geometry unchanged.'
        if task == 'names':
            prefix = cmd['prefix']
            require(re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,23}', prefix), 'Give a short prefix.')
            names = [f'{prefix}_{i:03}' for i in range(1, len(objects) + 1)]
            require(not any(n in bpy.data.objects for n in names), 'That series already exists. Choose another prefix.')
            for obj, name in zip(sorted(objects, key=lambda o: o.name), names):
                obj.name = name
            require(sorted(o.name for o in objects) == names, 'Blender changed a name. Check the Outliner.')
            return f'Renamed {len(objects)} selected meshes, {names[0]} to {names[-1]}. Nothing deleted.'
        obj = single(context)
        if cmd.get('target'):
            require(cmd['target'] in re.findall('[a-z]+', obj.name.casefold()), 'Select the named part, not the whole prop.')
        require(not (obj.modifiers or obj.parent or obj.children or obj.constraints or obj.animation_data or obj.data.shape_keys),
                'Select a static mesh without parenting, modifiers or shape keys.')
        if task == 'hinge':
            return hinge(context, obj, cmd)
        require(obj.data.is_editable and obj.data.users == 1, 'Make the selected mesh single-user first.')
        if task == 'size':
            return size_at_base(context, obj, number(cmd, .001, 10000))
        if task == 'atlas':
            return atlas(obj)
        graph = context.evaluated_depsgraph_get()
        lo, hi = measured([obj], graph)
        if task == 'length':
            factor = 1 + number(cmd, .001, 200) / 100
            size = hi - lo
            require(size.z > max(size.x, size.y) and not any(obj.lock_scale), 'Stand the selected part upright with its base at the bottom.')
            world = obj.matrix_world.copy()
            shift = Matrix.Translation((0, 0, lo.z))
            obj.data.transform(world.inverted() @ shift @ Matrix.Scale(factor, 4, (0, 0, 1)) @ shift.inverted() @ world)
            obj.data.update()
            context.view_layer.update()
            a, b = measured([obj], graph)
            require((lo - a).length < .0001 and abs(b.z - a.z - size.z * factor) < .0001, 'Check length and base.')
            return f'Height {size.z:g} to {b.z-a.z:g} units, base still at {a.z:g}.'
        if task == 'forward':
            require(not any(obj.lock_rotation), 'Unlock rotation first.')
            prepare(obj, dict(action='origin'))
            transform(context, obj, dict(action='rotate', axis='Z', value=180))
            bottom, _ = measured([obj], graph)
            require(abs(obj.location.z - bottom.z) < .0001, 'The origin is not at the feet.')
            return 'Origin at the feet. Rotated the stated +Y front to -Y.'
        raise ValueError('Unknown selection job.')

    return voiced(ctx, dict(make=apply, whole=True))
