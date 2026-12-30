"""Install this file in Blender. Only Blender's main thread touches the open scene.

A local mailbox carries data, not scripts, paths, operator names or expressions.
Blender's operator history owns undo, including edits to unsaved scenes.
"""
import ctypes
from ctypes import wintypes
import json
import math
import os
from pathlib import Path
import re
import secrets
import time

import bmesh
import bpy
from bpy.app.handlers import persistent
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector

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
    require(obj.active_material == mat and all(face.material_index == obj.active_material_index for face in obj.data.polygons),
            'Blender did not assign that material to every face.')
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
        forget()
        require('FINISHED' in bpy.ops.ed.undo('EXEC_DEFAULT', True), 'Blender could not undo the voice edits.')
        ops = ctx.window_manager.operators
        require(not ops or ops[-1].as_pointer() != op, 'I could not verify that undo. Check Undo History.')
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
                job = json.loads(f.read(2048))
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
