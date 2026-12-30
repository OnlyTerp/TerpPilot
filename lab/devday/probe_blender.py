"""Inside Blender: reads the open scene for the day's checks, and does by hand what a person would do. It answers files in DEVDAY_BLENDER and knows nothing of TerpPilot."""
import json, math, os, sys
import bpy
AT = os.environ["DEVDAY_BLENDER"]


def color(o):
    m = o.active_material
    if not m: return None
    b = m.node_tree and next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None); return [round(x, 3) for x in (b.inputs["Base Color"].default_value if b else m.diffuse_color)[:3]]


def state():
    out = {}
    for o in bpy.context.scene.objects:
        d = dict(kind=o.type.lower(), location=[round(x, 4) for x in o.location], scale=[round(x, 4) for x in o.scale], rotation=[round(math.degrees(x), 2) for x in o.rotation_euler], size=[round(x, 4) for x in o.dimensions], hidden=o.hide_get() or o.hide_viewport, parent=o.parent.name if o.parent else "")
        if o.type == "MESH": e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles(); d.update(triangles=len(e.loop_triangles), color=color(o), modifiers=[m.type.lower() for m in o.modifiers], uv=len(o.data.uv_layers))
        out[o.name] = d
    return dict(objects=out, selected=[o.name for o in bpy.context.view_layer.objects.selected], active=bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else "", mode=bpy.context.mode, unsaved=bpy.data.is_dirty, file=os.path.relpath(bpy.data.filepath, os.path.expanduser("~")) if bpy.data.filepath else "")


def act(q):
    ops, what = bpy.ops, q["act"]; o = bpy.data.objects.get(q.get("object", ""))
    def only(x): ops.object.mode_set(mode="OBJECT") if bpy.context.mode != "OBJECT" else None; ops.object.select_all(action="DESELECT"); x.select_set(True); bpy.context.view_layer.objects.active = x
    if what == "keep": ops.wm.save_as_mainfile(filepath=q["path"], copy=True); return
    if what == "unselect": ops.object.select_all(action="DESELECT"); return
    if what == "touch": ops.ed.undo_push(message="by hand"); return
    if what == "save": ops.wm.save_mainfile(); return
    if what == "add":
        getattr(ops.mesh, {"cube": "primitive_cube_add", "sphere": "primitive_uv_sphere_add", "cylinder": "primitive_cylinder_add", "plane": "primitive_plane_add", "cone": "primitive_cone_add"}[q["kind"]])(); bpy.context.object.name = q.get("name") or bpy.context.object.name
        return
    if what == "export": os.makedirs(os.path.dirname(q["path"]), exist_ok=True); ops.export_scene.gltf(filepath=q["path"], export_format="GLB"); return
    if not o: raise ValueError(f"there is no object {q.get('object')}")
    if what == "select": (o.select_set(True), setattr(bpy.context.view_layer.objects, "active", o)) if q.get("more") else only(o); return
    only(o)
    if what == "delete": ops.object.delete()
    elif what == "copy": ops.object.duplicate(); bpy.context.object.name = q.get("name") or bpy.context.object.name
    elif what == "bevel": m = o.modifiers.new("Bevel", "BEVEL"); m.width, m.segments = q.get("width", .05), q.get("segments", 3)
    elif what == "apply_scale": ops.object.transform_apply(location=False, rotation=False, scale=True)
    elif what == "set":
        if "location" in q: o.location = q["location"]
        if "scale" in q: o.scale = q["scale"] if isinstance(q["scale"], list) else [q["scale"]] * 3
        if "rotation" in q: o.rotation_euler = [math.radians(x) for x in q["rotation"]]
        if "hidden" in q: o.hide_set(bool(q["hidden"]))
        if "color" in q: m = bpy.data.materials.new("Paint"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*q["color"][:3], 1); o.data.materials.clear(); o.data.materials.append(m)
        if "name" in q: o.name = q["name"]
        ops.ed.undo_push(message="by hand")
    else: raise ValueError(f"nobody can {what}")


def look():
    try: q = json.load(open(AT + "/ask")); os.remove(AT + "/ask")
    except (OSError, ValueError): return .05
    wrong = ""
    try:
        if q["act"] == "open": bpy.ops.wm.open_mainfile(filepath=q["path"])          # all windows are new ones after that
        w = bpy.context.window_manager.windows[0]; area = next(a for a in w.screen.areas if a.type == "VIEW_3D"); region = next(r for r in area.regions if r.type == "WINDOW")
        with bpy.context.temp_override(window=w, area=area, region=region):
            if q["act"] not in ("read", "open"): act(q)
            bpy.context.view_layer.update()
    except Exception as e: wrong = repr(e)[:400]
    json.dump(dict(wrong=wrong, state=state()), open(AT + "/tmp", "w")); os.replace(AT + "/tmp", AT + "/say"); return .05


def first():
    """The first scene of a new project: a crate, a barrel and a floor."""
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    names = json.loads(os.environ.get("DEVDAY_OBJECTS", '["Crate","Barrel","Floor"]')); m = bpy.ops.mesh
    m.primitive_cube_add(size=1, location=(0, 0, .5)); bpy.context.object.name = names[0]; bpy.context.object.scale = (1, 1, 1.2)
    m.primitive_cylinder_add(radius=.4, depth=1.1, location=(2, 0, .55)); bpy.context.object.name = names[1]; m.primitive_plane_add(size=8); bpy.context.object.name = names[2]; bpy.ops.wm.save_as_mainfile(filepath=os.environ["DEVDAY_BLEND"])


if not bpy.data.filepath: first()
bpy.app.timers.register(look, persistent=True)
kit = os.environ.get("DEVDAY_BLENDER_KIT", "")
if kit and os.path.exists(kit):          # the add-on that this version brings for Blender, switched on as its user has it
    import importlib.util
    sys.path.insert(0, os.environ["DEVDAY_ELSEWHERE"]); import windows
    from windows import KNOWN, thing
    from pathlib import Path
    import ctypes
    front = lambda: int((Path(AT) / "front").read_text() or 0)
    KNOWN["user32"].update(GetForegroundWindow=front, GetWindowThreadProcessId=lambda h, out=None: (setattr(thing(out), "value", os.getpid() if front() else 0) if out is not None else None, 1)[1])
    spec = importlib.util.spec_from_file_location("terppilot_kit", kit); it = importlib.util.module_from_spec(spec); sys.modules["terppilot_kit"] = it; spec.loader.exec_module(it); it.register()
