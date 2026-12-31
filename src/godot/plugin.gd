@tool
extends EditorPlugin
## TerpPilot's helper inside the Godot editor. It does the few things below when TerpPilot asks, each as one step that Ctrl+Z takes back.
## It opens no port and talks to nobody else: a question comes as a file in .godot/terppilot/ of this project, and the answer goes there too.
## Nothing that comes in is ever run as code. Say "take your helper out of this project" to remove it.

const PLACE := "res://.godot/terppilot/"
const MOST := 600                                # nodes told of one scene

var here := ""                                   # what this editor's files begin with: another editor may have the same project open
var breaks := {}                                 # the debugger -> what stopped the game, and where
var hidden := false
var last_camera := 0
var last_view := Transform3D.IDENTITY
var last_lens := Vector3.ZERO
var watch_at := 0
var moved_at := -5000


func _enter_tree() -> void:
	hidden = DisplayServer.get_name() == "headless"          # an export starts the project a second time, without a window
	if hidden:
		return
	here = PLACE + str(OS.get_process_id())
	DirAccess.make_dir_recursive_absolute(PLACE)
	for f in DirAccess.get_files_at(PLACE):
		if f.ends_with(".say") or f.ends_with(".tmp"):
			DirAccess.remove_absolute(PLACE + f)
	DirAccess.remove_absolute(here + ".ask")
	_write(here + ".here", {version = 1, pid = OS.get_process_id()})
	for d in EditorInterface.get_base_control().find_children("*", "ScriptEditorDebugger", true, false):
		if d.has_signal("breaked") and d.has_signal("stack_dump"):
			d.connect("breaked", _broke.bind(d))
			d.connect("stack_dump", _stack.bind(d))
			d.connect("started", _begun.bind(d))


func _exit_tree() -> void:
	if not hidden:
		for end in [".here", ".ask"]:
			DirAccess.remove_absolute(here + end)


func _process(_delta: float) -> void:
	if hidden:
		return
	if Time.get_ticks_msec() >= watch_at:
		_watch_view()
	if not FileAccess.file_exists(here + ".ask"):
		return
	var asked = JSON.parse_string(FileAccess.get_file_as_string(here + ".ask"))
	DirAccess.remove_absolute(here + ".ask")
	if not asked is Dictionary:
		return
	var out := {}
	var what := "do_" + str(asked.get("act", ""))
	if has_method(what):
		out = await call(what, asked)
	else:
		out = {wrong = "this helper is too old for that"}
	_write(PLACE + str(asked.get("id", "")).validate_filename() + ".say", out)


func _write(path: String, d: Dictionary) -> void:
	var f := FileAccess.open(path + ".tmp", FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(d))
		f.close()
		DirAccess.rename_absolute(path + ".tmp", path)


# ---- the running game ------------------------------------------------------------
func _begun(d: Node) -> void:
	breaks.erase(d)


func _broke(really: bool, _can: bool, reason: String, _stack_there: bool, d: Node) -> void:
	if really:
		breaks[d] = {text = reason, stack = []}


func _stack(frames: Array, d: Node) -> void:
	if breaks.has(d):
		breaks[d].stack = frames


func do_errors(_a: Dictionary) -> Dictionary:
	var out := []
	for d in breaks:
		if is_instance_valid(d):
			out.append({kind = "stopped", text = breaks[d].text, stack = breaks[d].stack.map(func(f): return [f.file, f.line, f.function])})
	for d in EditorInterface.get_base_control().find_children("*", "ScriptEditorDebugger", true, false):
		for t in d.find_children("*", "Tree", true, false):
			var top: TreeItem = t.get_root()
			if t.columns != 2 or top == null:
				continue
			var item := top.get_first_child()
			while item:
				var at = item.get_metadata(0)
				if at is Array and at.size() == 2 and str(at[0]).begins_with("res://"):
					var why := ""
					var more := item.get_first_child()
					while more:
						why += more.get_text(0) + " " + more.get_text(1) + "\n"
						more = more.get_next()
					out.append({kind = "listed", text = item.get_text(1), more = why.left(1500), stack = [[at[0], at[1], ""]]})
				item = item.get_next()
	var ed := EditorInterface.get_script_editor()
	if ed and ed.get_current_editor() and ed.get_current_script():
		for l in ed.get_current_editor().find_children("*", "", true, false):
			if (l is Label or l is Button or l is RichTextLabel) and l.visible:
				var m := RegEx.create_from_string("\\((\\d+), ?(\\d+)\\): ?(.+)").search(str(l.text))
				if m:
					out.append({kind = "script", text = m.get_string(3), stack = [[ed.get_current_script().resource_path, int(m.get_string(1)), ""]]})
					break
	return {errors = out.slice(-30), playing = EditorInterface.is_playing_scene()}


func do_run(a: Dictionary) -> Dictionary:
	if EditorInterface.is_playing_scene():
		EditorInterface.stop_playing_scene()
		await get_tree().create_timer(0.3).timeout
	breaks.clear()
	# Godot's ordinary pre-play autosave also writes unrelated dirty tabs.
	# Keep the preference unchanged outside the synchronous play call.
	var settings := EditorInterface.get_editor_settings()
	var option := "run/auto_save/save_before_running"
	var separate := settings.has_setting(option) and bool(settings.get_setting(option))
	if separate:
		var root := EditorInterface.get_edited_scene_root()
		var target: String = a.get("scene", "")
		if target.is_empty() and not a.get("current", false):
			target = ProjectSettings.get_setting("application/run/main_scene", "")
			if target.begins_with("uid://"):
				target = ResourceUID.get_id_path(ResourceUID.text_to_id(target))
		# Do not rewrite a clean scene just to observe a bug. Script edits
		# live in CodeEdit rather than the scene's undo history.
		if not a.get("checked", false) and root and (target.is_empty() or target == root.scene_file_path) and _has_edits(root):
			var result := do_save_scene({})
			if result.has("wrong"):
				return result
		settings.set_setting(option, false)
	if a.get("scene", ""):
		EditorInterface.play_custom_scene(a.scene)
	elif a.get("current", false):
		EditorInterface.play_current_scene()
	else:
		EditorInterface.play_main_scene()
	if separate:
		settings.set_setting(option, true)
	return {playing = EditorInterface.is_playing_scene()}


func _has_edits(root: Node) -> bool:
	var manager := get_undo_redo()
	var history := manager.get_history_undo_redo(manager.get_object_history_id(root))
	if history and (history.has_undo() or history.has_redo()):
		return true
	var ed := EditorInterface.get_script_editor()
	var tab := ed.get_current_editor()
	if tab and tab.get_base_editor() is CodeEdit:
		var code: CodeEdit = tab.get_base_editor()
		return code.get_version() != code.get_saved_version()
	return false


func do_stop(_a: Dictionary) -> Dictionary:
	var was := EditorInterface.is_playing_scene()
	EditorInterface.stop_playing_scene()
	return {was = was, playing = EditorInterface.is_playing_scene()}


# ---- what is there ---------------------------------------------------------------
func _name(n: Node) -> String:
	return str(EditorInterface.get_edited_scene_root().get_path_to(n))


func _node(path: String) -> Node:
	var root := EditorInterface.get_edited_scene_root()
	return root.get_node_or_null(NodePath(path)) if root else null


func _describe(n: Node, root: Node) -> Dictionary:
	var d := {path = str(root.get_path_to(n)), kind = n.get_class(), uid = str(n.get_instance_id())}
	if n is AnimatedSprite2D or n is AnimatedSprite3D:
		d.frames = 0
		if n.sprite_frames:
			for sort in n.sprite_frames.get_animation_names():
				d.frames += n.sprite_frames.get_frame_count(sort)
	if n is Node2D or n is Control or n is Node3D:
		d.where = _told(n.global_position)
	if n is Light2D:
		d.tint = _told(n.color)
	elif n is Light3D:
		d.tint = _told(n.light_color)
	elif n is CanvasItem:
		d.tint = _told(n.modulate * n.self_modulate)
	elif n is MeshInstance3D and n.mesh and n.mesh.get_surface_count() == 1:
		var material = n.get_active_material(0)
		if material is BaseMaterial3D:
			d.tint = _told(material.albedo_color)
	var s = n.get_script()
	if s:
		d.script = s.resource_path
	if n.scene_file_path and n != root:
		d.scene = n.scene_file_path
	if "collision_layer" in n and "collision_mask" in n:
		d.layer = n.collision_layer
		d.mask = n.collision_mask
	if "shape" in n and "disabled" in n:
		d.shape = "" if n.shape == null else n.shape.get_class()
		d.off = n.disabled
	return d


func do_exact(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	if not root or root.scene_file_path != a.scene or not a.name or "*" in a.name or "?" in a.name:
		return {wrong = "Select the exact node first"}
	var hits := root.find_children(a.name, "Node", true, true)
	if root.name == a.name:
		hits.append(root)
	if hits.size() != 1 or hits[0].name != a.name:
		return {wrong = "Select the exact node first"}
	return _describe(hits[0], root)


func _walk(n: Node, root: Node, out: Array) -> void:
	if out.size() >= MOST:
		return
	out.append(_describe(n, root))
	for c in n.get_children():
		if c.owner == root or n != root and c.owner == n or c.owner and c.owner.scene_file_path:
			_walk(c, root, out)


func do_look(_a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var nodes := []
	var chosen := []
	if root:
		_walk(root, root, nodes)
		for n in EditorInterface.get_selection().get_selected_nodes():
			if n == root or root.is_ancestor_of(n):
				chosen.append(_name(n))
	var ed := EditorInterface.get_script_editor()
	var layers := {}
	for sort in ["2d", "3d"]:
		layers[sort] = {}
		for i in range(1, 33):
			var called = ProjectSettings.get_setting("layer_names/%s_physics/layer_%d" % [sort, i], "")
			if called:
				layers[sort][str(i)] = called
	var actions := {}
	for p in ProjectSettings.get_property_list():
		if p.name.begins_with("input/") and not p.name.begins_with("input/ui_") and not p.name.begins_with("input/spatial_editor"):
			var set_to = ProjectSettings.get_setting(p.name)
			if set_to is Dictionary:
				actions[p.name.substr(6)] = set_to.get("events", []).map(_event_name)
	return {scene = root.scene_file_path if root else "", step = _step(root) if root else 0, top = _top(root) if root else "", opened = EditorInterface.get_open_scenes(), root = str(root.name) if root else "", nodes = nodes, chosen = chosen, playing = EditorInterface.get_playing_scene(),
		script = ed.get_current_script().resource_path if ed and ed.get_current_script() else "", main = str(ProjectSettings.get_setting("application/run/main_scene", "")),
		project = str(ProjectSettings.get_setting("application/config/name", "")), layers = layers, actions = actions, key_location = ClassDB.class_has_method("InputEventKey", "set_location"), truncated = nodes.size() >= MOST, version = Engine.get_version_info()}


func do_kinds(_a: Dictionary) -> Dictionary:
	var own := {}
	for c in ProjectSettings.get_global_class_list():
		own[c.class] = c.path
	return {kinds = Array(ClassDB.get_inheriters_from_class("Node")).filter(func(k): return ClassDB.can_instantiate(k) and not k.begins_with("Editor")), own = own}


func _told(v) -> Variant:
	if v is Color or v is Vector2 or v is Vector3 or v is Vector2i or v is Vector3i:
		var out := []
		for i in (4 if v is Color else 2 if v is Vector2 or v is Vector2i else 3):
			out.append(v[i])
		return out
	if v is Resource:
		return v.resource_path if v.resource_path else v.get_class()
	return v if v is bool or v is int or v is float or v is String else str(v)


func _properties(n: Node) -> Array:
	var list := []
	for p in n.get_property_list():
		if p.usage & PROPERTY_USAGE_EDITOR and not p.usage & PROPERTY_USAGE_READ_ONLY:
			list.append({name = p.name, type = p.type, hint = p.hint, about = str(p.hint_string).left(400), own = bool(p.usage & PROPERTY_USAGE_SCRIPT_VARIABLE), now = _told(n.get(p.name))})
	if n is AnimatedSprite2D:
		list.append({name = "autoplay", type = TYPE_STRING, hint = 0, about = "", own = false, now = str(n.autoplay)})          # it has that, and the inspector does not list it
	return list


func do_defaults(a: Dictionary) -> Dictionary:
	var n: Node
	if a.get("scene", ""):
		var pack := load(a.scene) as PackedScene
		if pack:
			n = pack.instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE)
	elif ClassDB.is_parent_class(a.kind, "Node") and ClassDB.can_instantiate(a.kind) and not a.kind.begins_with("Editor"):
		n = ClassDB.instantiate(a.kind)
	if not n:
		return {wrong = "I need a built-in node class or a scene"}
	var out := {kind = n.get_class(), properties = _properties(n)}
	n.free()
	return out


func do_properties(a: Dictionary) -> Dictionary:
	var out := {}
	for path in a.nodes:
		var n := _node(path)
		if n:
			out[path] = _properties(n)
	return {of = out}


# ---- changing the scene ----------------------------------------------------------
func _after(n: Object) -> Dictionary:
	var h := get_undo_redo().get_object_history_id(n)
	return {history = h, step = get_undo_redo().get_history_undo_redo(h).get_version()}


## Where the history of this scene stands. 1: nobody has changed anything since it was opened.
func _step(root: Node) -> int:
	var r = get_undo_redo().get_history_undo_redo(get_undo_redo().get_object_history_id(root))
	return r.get_version() if r else 1


## The name of the last change. Ours all end the same way, so a number that he brought back by undoing one and doing another is told apart.
func _top(root: Node) -> String:
	var r = get_undo_redo().get_history_undo_redo(get_undo_redo().get_object_history_id(root))
	return str(r.get_current_action_name()) if r else ""


## What he put under this node in this scene himself. What came with an imported model belongs to that model.
func do_inside(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var n := _node(a.node)
	var his := []
	if n:
		for x in n.find_children("*", "", true, false):
			if x.owner == root and not str(n.get_path_to(x)) in ["Solid", "Solid/Bounds"]:
				his.append(str(x.name))
	return {his = his, groups = n.get_groups().filter(func(g): return not str(g).begins_with("_")).size() if n else 0}


func _with(a: Dictionary, b: Dictionary) -> Dictionary:          # Godot 4.2 has no merged()
	a.merge(b, true)
	return a


func _choose(nodes: Array) -> void:
	EditorInterface.get_selection().clear()
	for n in nodes:
		EditorInterface.get_selection().add_node(n)
	if nodes.size() == 1:
		EditorInterface.edit_node(nodes[0])


func do_choose(a: Dictionary) -> Dictionary:
	var found: Array = a.nodes.map(func(p): return _node(p)).filter(func(n): return n != null)
	_choose(found)
	return {chosen = found.map(func(n): return _name(n))}


func do_undo(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var h := int(a.history)
	if h != 0 and (not root or get_undo_redo().get_object_history_id(root) != h):
		return {left = true}
	var u := get_undo_redo().get_history_undo_redo(h)
	if u == null or u.get_version() != int(a.step) or not u.undo():
		return {left = true}
	if u.get_version() == int(a.step) or not u.has_redo():
		return {left = true}
	# Going through the scene history directly bypasses the manager's dirty flag.
	if h != 0:
		EditorInterface.mark_scene_as_unsaved()
	return {left = false}


func do_back(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	for h in [get_undo_redo().get_object_history_id(root) if root else 0, 0]:
		var u := get_undo_redo().get_history_undo_redo(h)
		if u and (u.has_redo() if a.get("redo", false) else u.has_undo()):
			var what := u.get_current_action_name()
			if a.get("redo", false):
				if not u.redo():
					return {what = ""}
				what = u.get_current_action_name()
			elif not u.undo():
				return {what = ""}
			if h != 0:
				EditorInterface.mark_scene_as_unsaved()
			return {what = what}
	return {what = ""}


func _shape_for(n: Node, wanted: String, flat: bool) -> Resource:
	var size := Vector3.ZERO
	for s in n.find_children("*", "", true, false):
		if s is Sprite2D and s.texture:
			var r: Vector2 = s.get_rect().size * s.scale.abs()
			size = Vector3(r.x, r.y, 0)
			break
		if s is AnimatedSprite2D and s.sprite_frames and s.sprite_frames.has_animation(s.animation) and s.sprite_frames.get_frame_count(s.animation) > 0:
			var r: Vector2 = s.sprite_frames.get_frame_texture(s.animation, 0).get_size() * s.scale.abs()
			size = Vector3(r.x, r.y, 0)
			break
		if s is MeshInstance3D and s.mesh:
			size = s.get_aabb().size * s.scale.abs()
			break
	if size == Vector3.ZERO:
		size = Vector3(32, 32, 0) if flat else Vector3.ONE
	var shape: Resource
	if flat:
		match wanted:
			"circle":
				shape = CircleShape2D.new()
				shape.radius = max(size.x, size.y) / 2
			"capsule":
				shape = CapsuleShape2D.new()
				shape.radius = size.x / 2
				shape.height = max(size.y, size.x)
			_:
				shape = RectangleShape2D.new()
				shape.size = Vector2(size.x, size.y)
	else:
		match wanted:
			"circle":
				shape = SphereShape3D.new()
				shape.radius = max(size.x, size.y, size.z) / 2
			"capsule":
				shape = CapsuleShape3D.new()
				shape.radius = max(size.x, size.z) / 2
				shape.height = max(size.y, size.x)
			"cylinder":
				shape = CylinderShape3D.new()
				shape.radius = max(size.x, size.z) / 2
				shape.height = size.y
			_:
				shape = BoxShape3D.new()
				shape.size = size
	return shape


func do_animate(a: Dictionary) -> Dictionary:
	var sheet: Dictionary = a.atlas
	var tex := load(sheet.path) as Texture2D
	var cols := int(sheet.columns)
	var rows := int(sheet.rows)
	var start := int(sheet.first) - 1
	var count := int(sheet.count)
	if tex == null or cols < 1 or rows < 1 or start < 0 or count < 1 or count > mini(cols * rows - start, 1024):
		return {wrong = "I could not read that sheet and frame count"}
	if tex.get_width() % cols or tex.get_height() % rows:
		return {wrong = "the sheet doesn't divide evenly into that grid"}
	var size := Vector2(tex.get_width(), tex.get_height()) / Vector2(cols, rows)
	var frames := SpriteFrames.new()
	var anim := StringName(sheet.animation)
	var sprite: Node = _node(a.into) if a.get("into", "") else null
	if a.get("into", ""):
		if sprite == null or not (sprite is AnimatedSprite2D or sprite is AnimatedSprite3D) or (a.get("uid", "") and str(sprite.get_instance_id()) != a.uid):
			return {wrong = "that sprite is not there any more"}
		if sprite.sprite_frames:
			frames = sprite.sprite_frames.duplicate(true)
			if frames.has_animation(&"default") and frames.get_frame_count(&"default") == 0:
				frames.remove_animation(&"default")
			for gone in [anim, StringName(a.get("instead", ""))]:
				if frames.has_animation(gone):
					frames.remove_animation(gone)
			frames.add_animation(anim)
	if not frames.has_animation(anim):
		frames.rename_animation(&"default", anim)
	frames.set_animation_speed(anim, sheet.fps)
	frames.set_animation_loop(anim, sheet.loop)
	var cells: Array = range(start, start + count)
	if sheet.get("frames", []):
		cells = sheet.frames.map(func(x): return int(x) - 1)
	for i in cells:
		var cell := AtlasTexture.new()
		cell.atlas = tex
		cell.region = Rect2(Vector2(i % cols, floori(float(i) / cols)) * size, size)
		frames.add_frame(anim, cell)
	if sheet.pingpong and count > 2:
		for index in range(count - 2, 0, -1):
			frames.add_frame(anim, frames.get_frame_texture(anim, index))
		count += count - 2
	if frames.get_frame_count(anim) != count or frames.get_animation_loop(anim) != sheet.loop or not is_equal_approx(frames.get_animation_speed(anim), sheet.fps):
		return {wrong = "Godot did not keep the animation settings"}
	if sprite:
		var root := EditorInterface.get_edited_scene_root()
		var u := get_undo_redo()
		u.create_action("Frames of %s (TerpPilot)" % sprite.name, UndoRedo.MERGE_DISABLE, root)
		var empty: bool = a.get("start", false) or sprite.sprite_frames == null or str(sprite.autoplay) == "" or not frames.has_animation(sprite.autoplay)
		for pair in [["sprite_frames", frames]] + ([["animation", anim], ["autoplay", str(anim)]] if empty else []):
			u.add_do_property(sprite, pair[0], pair[1])
			u.add_undo_property(sprite, pair[0], sprite.get(pair[0]))
		u.commit_action()
		return _with(_after(root), {made = [_name(sprite)]})
	return do_add({under = a.under, uid = a.uid, kind = "AnimatedSprite2D", name = a.name, frames = frames, animation = anim})


# The caller shows this fixed script for approval. Neither a path nor text
# supplied by the planner is evaluated. The clip name is data on a new node.
const WALK := """extends Node
@export var player: NodePath
@export var clip: StringName
var held := false

func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.keycode == KEY_W and not event.echo:
		held = event.pressed
		if not held:
			get_node(player).stop()

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and held:
		held = false
		get_node(player).stop()

func _physics_process(_delta: float) -> void:
	if held and not get_node(player).is_playing():
		get_node(player).play(clip)
"""


func do_model_setup(_a: Dictionary) -> Dictionary:
	if not EditorInterface.get_edited_scene_root() is Node3D:
		return {wrong = "Open the 3D level for this model first"}
	return {source = WALK}


func _player_box(root: Node) -> Variant:
	for label in ["Player", "Figure", "Hero"]:
		var n := root.find_child(label, true, false)
		if n is Node3D:
			var b = _box(n)
			if b != null and b.size.y > 0.01:
				return b
	return null


func _solid(box: AABB) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = "Solid"
	var shape := CollisionShape3D.new()
	shape.name = "Bounds"
	shape.shape = BoxShape3D.new()
	shape.shape.size = box.size
	shape.position = box.get_center()
	body.add_child(shape)
	return body


func _along(near: Node3D, bounds: AABB, stride: Vector3, i: int, total: int) -> Variant:
	# Use the path's real length and direction. Leave its walking surface free.
	var t := (i + 0.5) / total
	if near is Path3D and near.curve:
		var length: float = near.curve.get_baked_length()
		if length <= 0:
			return null
		var frame: Transform3D = near.global_transform * near.curve.sample_baked_with_rotation(t * length)
		var side := Vector3(frame.basis.x.x, 0, frame.basis.x.z).normalized()
		return frame.origin + side * (1.0 + maxf(stride.x, stride.z) / 2)
	if bounds.size.x > bounds.size.z:
		return Vector3(bounds.position.x + bounds.size.x * t, bounds.position.y, bounds.end.z + 0.25 + stride.z / 2)
	if bounds.size.z > 0:
		return Vector3(bounds.end.x + 0.25 + stride.x / 2, bounds.position.y, bounds.position.z + bounds.size.z * t)
	return null


# Sampling the editor camera also catches keyboard navigation and trackpads.
# Never touch a scene camera, even while the editor previews one.
func _watch_view(ours := false) -> Camera3D:
	var now := Time.get_ticks_msec()
	watch_at = now + 150
	var viewport := EditorInterface.get_editor_viewport_3d(0)
	var camera := viewport.get_camera_3d() if viewport else null
	if not camera or camera.get_parent() != viewport or camera.owner != null:
		return null
	var lens := Vector3(camera.fov, camera.size, camera.projection)
	if not ours and camera.get_instance_id() == last_camera and (not last_view.is_equal_approx(camera.global_transform) or lens != last_lens):
		moved_at = now
	last_camera = camera.get_instance_id()
	last_view = camera.global_transform
	last_lens = lens
	return camera


func _frame_model(bounds: AABB, beside: Variant) -> void:
	var camera := _watch_view()
	if not camera or Time.get_ticks_msec() - moved_at < 5000:
		return
	var pixels := camera.get_viewport().get_visible_rect().size
	if pixels.x <= 0 or pixels.y <= 0:
		return
	# Game models face -Z. Look from the gap between the two objects,
	# towards the larger one, so the smaller stays in sight.
	var center := bounds.get_center()
	var side := 0.0
	if beside != null and camera.projection == Camera3D.PROJECTION_PERSPECTIVE:
		side = clampf((beside.end.x - center.x) / bounds.size.length(), -0.35, 0.35)
	var view := Basis.looking_at(Vector3(-side, -0.26, 1))
	var inverse := view.transposed()
	var span := pixels / (pixels.y if camera.keep_aspect == Camera3D.KEEP_HEIGHT else pixels.x)
	var slope := tan(deg_to_rad(camera.fov) / 2)
	var distance := 0.0
	var half := 0.0
	for i in 8:
		var p := inverse * (bounds.get_endpoint(i) - center)
		var edge := maxf(absf(p.x) / span.x, absf(p.y) / span.y) / 0.85
		half = maxf(half, edge)
		distance = maxf(distance, p.z + maxf(camera.near * 2, edge / slope))
	if camera.projection == Camera3D.PROJECTION_ORTHOGONAL:
		camera.size = 2 * half
	camera.global_transform = Transform3D(view, center + view.z * distance)
	_watch_view(true)


func _model(plan: Dictionary, options: Dictionary) -> String:
	# Work off-tree: a missing clip, bad neighbour or empty mesh must not
	# leave a half-built body, animation or group in the user's scene.
	var near := _node(options.beside) if options.beside else null
	if not plan.under is Node3D or (options.beside and not near is Node3D):
		return "Use a 3D parent and neighbour for a model"
	var there = _box(near) if near else null
	if near and there == null:
		there = AABB(near.global_position, Vector3.ZERO)
	if not near:
		there = _player_box(plan.under)
	var boxes := []
	var stride := Vector3.ZERO
	plan.owned = []
	plan.placed = []
	plan.neighbour = there
	for i in plan.made.size():
		var n: Node = plan.made[i]
		if not n is Node3D:
			return "The model is not 3D"
		if options.kit:
			var parts := n.find_children("*", "MeshInstance3D", true, false)
			if parts.is_empty() or parts.any(func(m): return m.get_parent() != n or m.skin != null):
				return "Use a kit of separate, static meshes"
			var part: MeshInstance3D = parts[i % parts.size()]
			var piece := MeshInstance3D.new()
			piece.mesh = part.mesh
			piece.transform = n.transform * part.transform
			piece.name = "%s_%03d" % [n.name, i + 1]
			n.free()
			plan.made[i] = piece
			n = piece
			plan.scene = ""
		var box = null
		for m in [n] + n.find_children("*", "MeshInstance3D", true, false):
			if m is MeshInstance3D and m.mesh:
				var local := Transform3D.IDENTITY
				var child: Node = m
				while child != n:
					if child is Node3D:
						local = child.transform * local
					child = child.get_parent()
				# glTF skinned vertex positions already include the bind
				# transform. Applying the skeleton scale again shrinks them.
				var b: AABB = m.get_aabb() if m.skin else local * m.get_aabb()
				box = b if box == null else box.merge(b)
		if box == null:
			return "The imported model has no visible geometry"
		if options.solid:
			if not box.has_volume():
				return "The model has no volume for collision"
			var body := _solid(box)
			n.add_child(body, true)
			plan.owned.append_array([body, body.get_child(0)])
		if options.walk:
			var players := n.find_children("*", "AnimationPlayer", true, false).filter(func(p): return p.has_animation(options.walk))
			if players.size() != 1:
				return "I could not find exactly one player for " + str(options.walk)
			if FileAccess.get_file_as_string(options.control) != WALK:
				return "The walk control changed after review"
			var code := ResourceLoader.load(options.control, "GDScript", ResourceLoader.CACHE_MODE_IGNORE) as GDScript
			# A non-tool script is deliberately not runnable inside the editor.
			if not code or code.get_instance_base_type() != "Node" or code.is_tool():
				return "Godot could not load the walk control"
			var control := Node.new()
			control.name = "WalkInput"
			n.add_child(control, true)
			control.set_script(code)
			control.set("player", control.get_path_to(players[0]))
			control.set("clip", StringName(options.walk))
			plan.owned.append(control)
		var world: AABB = plan.under.global_transform * n.transform * box
		boxes.append(world)
		stride = stride.max(world.size)
	var cols := ceili(sqrt(float(boxes.size())))
	var occupied: Array[AABB] = []
	for i in boxes.size():
		var b: AABB = boxes[i]
		var floor_at := Vector3.ZERO
		if options.along:
			var spot = _along(near, there, stride, i, boxes.size())
			if spot == null:
				return "Choose a path with a curve or a visible surface"
			floor_at = spot
			var space := AABB(floor_at - Vector3(b.size.x, 0, b.size.z) / 2, b.size)
			for earlier in occupied:
				if space.intersects(earlier):
					return "That path is too short for these trees without overlap"
			occupied.append(space)
		else:
			if there != null:
				floor_at = Vector3(there.end.x + 0.25 + stride.x / 2, there.position.y, there.get_center().z)
			floor_at += Vector3((i % cols) * (stride.x + 0.25), 0, floori(float(i) / cols) * (stride.z + 0.25))
		var delta := floor_at - Vector3(b.get_center().x, b.position.y, b.get_center().z)
		plan.made[i].position += plan.under.global_basis.inverse() * delta
		plan.placed.append([floor_at.x, floor_at.y, floor_at.z, b.size.x, b.size.y, b.size.z])
		b.position += delta
		plan.frame = b.merge(plan.get("frame", there if there != null else b))
	return ""


# A follow-up is for the one model still selected, not a new object
# with the same name. Keep its foot on the ground and the same gap.
func do_model_change(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var n := _node(a.node) as Node3D
	if not root or not n or root.scene_file_path != a.scene or str(n.get_instance_id()) != a.uid \
			or EditorInterface.get_selection().get_selected_nodes() != [n] or n.get_parent() != root \
			or _after(root).step != int(a.step) or _after(root).history != int(a.history):
		return {wrong = "The scene or selection changed. Select the model and ask again"}
	var body := n.get_node_or_null("Solid") as StaticBody3D
	var solid: bool = body != null and body.get_node_or_null("Bounds") is CollisionShape3D and not body.get_node("Bounds").disabled
	if a.change == "why" or (a.change == "solid" and solid):
		return _with(_after(root), {solid = solid, changed = false})
	var u := get_undo_redo()
	if a.change == "solid":
		if n.find_children("*", "CollisionObject3D", true, false):
			return {wrong = "This model already has a physics setup. Check its layers first"}
		var b = _box(n)
		if b == null or not b.has_volume():
			return {wrong = "I could not measure this model"}
		body = _solid(n.global_transform.affine_inverse() * b)
		u.create_action("Make solid (TerpPilot)", UndoRedo.MERGE_DISABLE, root)
		u.add_do_method(n, "add_child", body, true)
		u.add_do_method(body, "set_owner", root)
		u.add_do_method(body.get_child(0), "set_owner", root)
		u.add_do_reference(body)
		u.add_undo_method(n, "remove_child", body)
		solid = true
	elif a.change in ["smaller", "bigger"]:
		var factor: float = a.get("times", 0.8 if a.change == "smaller" else 1.25)
		var next := n.transform
		next.basis = next.basis.scaled(Vector3.ONE * factor)
		next.origin += root.global_basis.inverse() * Vector3(float(a.width) * (factor - 1.0) / 2, 0, 0)
		u.create_action("Resize model (TerpPilot)", UndoRedo.MERGE_DISABLE, root)
		u.add_do_property(n, "transform", next)
		u.add_undo_property(n, "transform", n.transform)
	else:
		return {wrong = "Say smaller, bigger or solid"}
	u.commit_action()
	return _with(_after(root), {solid = solid, changed = true})


func _prepare_add(root: Node, a: Dictionary) -> Dictionary:
	var made := []
	var under := _node(a.under)
	if root == null or under == null or (a.get("uid", "") and str(under.get_instance_id()) != a.uid):
		return {wrong = "the parent is not there any more"}
	var pack: PackedScene = load(a.scene) if a.get("scene", "") else null
	if a.get("scene", "") and pack == null:
		return {wrong = "that scene could not be loaded"}
	if pack and a.scene == root.scene_file_path:
		return {wrong = "a scene cannot go into itself"}
	var expected := {}
	for i in int(a.get("count", 1)):
		var n: Node = pack.instantiate(PackedScene.GEN_EDIT_STATE_INSTANCE) if pack else ClassDB.instantiate(a.kind)
		if n == null:
			continue
		n.name = a.name
		if a.has("frames") and n is AnimatedSprite2D:
			n.sprite_frames = a.frames
			n.animation = a.animation
			n.autoplay = a.animation
			expected.animation = str(a.animation)
			expected.autoplay = str(a.animation)
		if a.get("script", ""):
			n.set_script(load(a.script))
		if a.get("text", "") and "text" in n:
			n.text = a.text
		if n is CollisionShape2D or n is CollisionShape3D:
			n.shape = _shape_for(under, a.get("shape", ""), n is CollisionShape2D)
		if a.has("beside"):
			var by := _node(a.beside)
			if by is Node2D and n is Node2D:
				n.position = by.position + Vector2(48, 0) * (i + 1)
			elif by is Node3D and n is Node3D:
				n.position = by.position + Vector3(1.5, 0, 0) * (i + 1)
		made.append(n)
		for edit in a.get("initial", []):
			var value = _as(_editable(n, edit.property), edit.to, n.get(edit.property))
			if value == null:
				for item in made:
					item.free()
				return {wrong = "That node cannot take %s" % edit.property}
			n.set(edit.property, value)
			expected[edit.property] = _told(value)
	if made.size() != int(a.get("count", 1)) or made.is_empty():
		for item in made:
			item.free()
		return {wrong = "Godot could not make those nodes"}
	if a.get("text", ""):
		expected.text = a.text
	return {under = under, made = made, expected = expected, scene = a.get("scene", "")}


func do_add(a: Dictionary) -> Dictionary:
	var result := do_add_many({groups = [a]})
	if result.has("wrong"):
		return result
	var group: Dictionary = result.groups[0]
	result.erase("groups")
	return _with(result, group)


func do_add_many(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var pending := []
	var made := []
	var count := 0
	for group in a.groups:
		count += int(group.get("count", 1))
	if count < 1 or count > 128:
		return {wrong = "ask for between one and 128 nodes"}
	for group in a.groups:
		var plan := _prepare_add(root, group)
		if not plan.has("wrong") and group.has("model"):
			var problem := _model(plan, group.model)
			if problem:
				for item in plan.made:
					item.free()
				plan = {wrong = problem}
		if plan.has("wrong"):
			for item in made:
				item.free()
			return plan
		pending.append(plan)
		made.append_array(plan.made)
	var u := get_undo_redo()
	u.create_action("Add %s (TerpPilot)" % a.groups[0].name, UndoRedo.MERGE_DISABLE, root)
	for plan in pending:
		for n in plan.made:
			u.add_do_method(plan.under, "add_child", n, true)
			u.add_do_method(n, "set_owner", root)
			u.add_do_reference(n)
			u.add_undo_method(plan.under, "remove_child", n)
		for extra in plan.get("owned", []):
			u.add_do_method(extra, "set_owner", root)
	u.commit_action()
	var groups := []
	for plan in pending:
		var actual := {}
		for n in plan.made:
			var ok: bool = n.get_parent() == plan.under and n.owner == root and (not plan.scene or n.scene_file_path == plan.scene)
			for key in plan.expected:
				actual[key] = _told(n.get(key))
				ok = ok and _same(plan.expected[key], actual[key])
			if not ok:
				u.get_history_undo_redo(u.get_object_history_id(root)).undo()
				return {wrong = "Godot did not keep the requested nodes or settings"}
		groups.append({made = plan.made.map(func(n): return _name(n)), values = actual, placed = plan.get("placed", []),
				uid = str(plan.made[0].get_instance_id()) if plan.has("placed") and plan.made.size() == 1 else ""})
	_choose(made)
	if pending.size() == 1 and pending[0].has("frame"):
		_frame_model(pending[0].frame, pending[0].neighbour)
	return _with(_after(root), {groups = groups})


func do_signals(a: Dictionary) -> Dictionary:
	var n := _node(a.node)
	if n == null:
		return {wrong = "it is not there any more"}
	var own := []
	var others := []
	var s: Script = n.get_script()
	if s:
		own = s.get_script_signal_list().map(func(x): return str(x.name))
	for x in n.get_signal_list():
		if not str(x.name) in own:
			others.append(str(x.name))
	return {signals = own + others}


## A sound, or an animation, each time something happens: a lasting connection, or one small script on the player. One step to undo.
func do_when(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var from := _node(a.node) if a.get("node", "") else null
	var under := _node(a.under)
	var target := _node(a.target) if a.get("target", "") else null
	if root == null or under == null or (a.get("node", "") and from == null) or (a.get("target", "") and (target == null or str(target.get_instance_id()) != a.uid)):
		return {wrong = "that node is not there any more"}
	if a.get("source_uid", "") and (from == null or str(from.get_instance_id()) != a.source_uid):
		return {wrong = "the node that triggers this has changed"}
	var fresh := target == null
	var stream: AudioStream = null
	if a.streams.size() == 1:
		stream = load(a.streams[0]) as AudioStream
	elif a.streams.size() > 1:
		stream = AudioStreamRandomizer.new()
		for path in a.streams:
			var one := load(path) as AudioStream
			if one == null:
				return {wrong = "Godot could not read %s" % path}
			stream.add_stream(-1, one)
	if a.streams.size() > 0 and stream == null:
		return {wrong = "Godot could not read that sound"}
	if a.get("loop") != null and a.streams.size() > 0:
		for path in a.streams:
			var why := _loop(path, bool(a.loop))
			if why:
				return {wrong = why}
		if a.streams.size() == 1:
			stream = load(a.streams[0])
	if fresh:
		target = AudioStreamPlayer.new()
		target.name = a.name
	var sprite: bool = target is AnimatedSprite2D or target is AnimatedSprite3D or target is AnimationPlayer
	if sprite:
		var there: bool = target.has_animation(a.animation) if target is AnimationPlayer else target.sprite_frames != null and target.sprite_frames.has_animation(a.animation)
		if not there:
			return {wrong = "%s has no animation %s" % [target.name, a.animation]}
	var u := get_undo_redo()
	u.create_action("Sound of %s (TerpPilot)" % target.name, UndoRedo.MERGE_DISABLE, root)
	if fresh:
		u.add_do_method(under, "add_child", target, true)
		u.add_do_method(target, "set_owner", root)
		u.add_do_reference(target)
	var sets := []
	if stream:
		sets.append(["stream", stream])
	if a.get("volume") != null and not sprite:
		sets.append(["volume_db", float(a.volume)])
	if a.get("start", false):
		sets.append(["autoplay", true])
	if a.get("script", ""):
		var code := load(a.script) as Script
		if code == null or not code.can_instantiate() and code.get_instance_base_type() != "AudioStreamPlayer":
			return {wrong = "Godot could not read %s" % a.script}
		u.add_do_method(target, "set_script", code)
		u.add_undo_method(target, "set_script", null)
		var x: Dictionary = a.exports
		if x.has("when"):
			sets.append(["body", null, from])
			sets.append(["when", int(x.when)])
		if x.has("action"):
			sets.append(["action", str(x.action)])
		if x.has("area"):
			sets.append(["area", null, from])
			sets.append(["by", str(x.by)])
	for pair in sets:
		if pair.size() == 3:
			u.add_do_method(self, "_point", target, pair[0], pair[2])
		else:
			u.add_do_property(target, pair[0], pair[1])
			if not a.get("script", "") or pair[0] in ["stream", "volume_db"]:
				u.add_undo_property(target, pair[0], target.get(pair[0]))
	var call := Callable()
	if a.get("signal", ""):
		var args := 0
		for s in from.get_signal_list():
			if s.name == a.signal:
				args = s.args.size()
		call = Callable(target, "play")
		if sprite:
			if args > 0:
				return {wrong = "%s of %s hands something over, so it needs a script" % [a.signal, from.name]}
			call = call.bind(StringName(a.animation))
		elif args > 0:
			call = call.unbind(args)
		var there := false                      # only the sound or its level changes
		for old in from.get_signal_connection_list(a.signal):
			there = there or old.callable.get_object() == target and old.callable.get_method() == &"play" and not sprite
		if there:
			a.signal = ""
		else:
			u.add_do_method(from, "connect", a.signal, call, Object.CONNECT_PERSIST)
			u.add_undo_method(from, "disconnect", a.signal, call)
	if fresh:
		u.add_undo_method(under, "remove_child", target)
	u.commit_action()
	var ok: bool = target.is_inside_tree() and (not stream or target.stream != null)
	if a.get("signal", ""):
		ok = ok and from.is_connected(a.signal, call)
	var body := ""
	if a.get("script", ""):
		ok = ok and target.get_script() != null
		if ok and a.exports.has("when"):
			body = str(target.get("body"))
			ok = body == str(target.get_path_to(from)) and target.get("when") == int(a.exports.when)
	if not ok:
		u.get_history_undo_redo(u.get_object_history_id(root)).undo()
		return {wrong = "Godot did not keep that; I took it back"}
	_choose([target])
	return _with(_after(root), {target = _name(target), body = body})


## Takes one connection away again that do_when had made.
func do_unwire(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var from := _node(a.node)
	var target := _node(a.target)
	if from == null or target == null:
		return {}
	for old in from.get_signal_connection_list(a.signal):
		if old.callable.get_object() == target and old.callable.get_method() == &"play":
			var u := get_undo_redo()
			u.create_action("Sound of %s (TerpPilot)" % target.name, UndoRedo.MERGE_DISABLE, root)
			u.add_do_method(from, "disconnect", a.signal, old.callable)
			u.add_undo_method(from, "connect", a.signal, old.callable, Object.CONNECT_PERSIST)
			u.commit_action()
			return _after(root)
	return {}


func _point(target: Node, key: String, to: Node) -> void:
	target.set(key, target.get_path_to(to))


## Whether a sound begins again at its end is a setting of its import.
func _loop(path: String, on: bool) -> String:
	var now = load(path)
	var is_on: bool = now.loop_mode != AudioStreamWAV.LOOP_DISABLED if now is AudioStreamWAV else bool(now.get("loop"))
	if is_on == on:
		return ""
	var card := ConfigFile.new()
	if card.load(path + ".import") != OK:
		return "Godot has no import settings for %s" % path.get_file()
	if now is AudioStreamWAV:
		card.set_value("params", "edit/loop_mode", 2 if on else 1)
	else:
		card.set_value("params", "loop", on)
	if card.save(path + ".import") != OK:
		return "I could not change the import settings of %s" % path.get_file()
	EditorInterface.get_resource_filesystem().reimport_files([path])
	now = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_REPLACE)
	is_on = now.loop_mode != AudioStreamWAV.LOOP_DISABLED if now is AudioStreamWAV else bool(now.get("loop"))
	return "" if is_on == on else "Godot did not keep the loop of %s" % path.get_file()


# ---- a model in its place --------------------------------------------------------
func _box(n: Node) -> Variant:
	var out = null
	for m in [n] + n.find_children("*", "VisualInstance3D", true, false):
		if m is GeometryInstance3D and m.is_inside_tree():
			var b: AABB = m.global_transform * m.get_aabb()
			out = b if out == null else out.merge(b)
	return out


func do_settle(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var n := _node(a.node)
	if n == null or not n is Node3D and (a.size or a.ground):
		return {wrong = "size and ground are for a 3D model"}
	if not (n is Node3D or n is Node2D):
		return {}
	var was = n.transform
	if n is Node3D and _box(n) != null:
		var b: AABB = _box(n)
		if a.size:
			var way: String = a.size.keys()[0]
			var now: float = b.size.y if way == "height" else b.size.x if way == "width" else b.size.z if way == "depth" else max(b.size.x, b.size.y, b.size.z)
			if now < 0.00001:
				return {wrong = "the model has no %s" % way}
			n.scale *= float(a.size[way]) / now
	var near := _node(a.beside) if a.get("beside", "") else null
	if a.get("position") != null:
		if n is Node3D:
			n.position = Vector3(a.position[0], a.position[1], a.position[2] if a.position.size() > 2 else 0.0)
		else:
			n.position = Vector2(a.position[0], a.position[1])
	elif near and n is Node3D and near is Node3D:
		var there = _box(near)
		var mine = _box(n)
		if there == null:
			there = AABB(near.global_position, Vector3.ZERO)
		if mine != null:
			var gap: float = clampf(maxf(mine.size.x, there.size.x) * 0.15, 0.05, 0.5)
			# to its right, or to its left if something stands there
			var best := Vector3.ZERO
			for side in [1.0, -1.0]:
				var to := Vector3(there.get_center().x + side * (there.size.x / 2 + gap + mine.size.x / 2), 0, there.get_center().z)
				best = to - Vector3(mine.get_center().x, 0, mine.get_center().z)
				var moved := AABB(mine.position + best, mine.size)
				var free := true
				for other in root.find_children("*", "GeometryInstance3D", true, false):
					if other != n and not n.is_ancestor_of(other) and other.is_inside_tree():
						var o: AABB = other.global_transform * other.get_aabb()
						if o.size.y > 0.02 and o.intersects(AABB(Vector3(moved.position.x, there.position.y + 0.05, moved.position.z), moved.size)) and o.size.x < 20:
							free = false
				if free:
					break
			n.global_position += best
			if not a.ground:
				n.global_position.y += there.position.y - _box(n).position.y
	elif near and n is Node2D and near is Node2D:
		n.global_position = near.global_position + Vector2(48, 0)
	var under := _node(a.upon) if a.get("upon", "") else null
	if under is Node3D and n is Node3D and _box(under) != null and _box(n) != null:
		var top: AABB = _box(under)
		var mine: AABB = _box(n)
		n.global_position += Vector3(top.get_center().x - mine.get_center().x, top.end.y - mine.position.y, top.get_center().z - mine.get_center().z)
	var like := _node(a.like) if a.get("like", "") else null
	if like is Node3D and n is Node3D and _box(like) != null and _box(n) != null:
		n.global_rotation = like.global_rotation
		var there: AABB = _box(like)
		var mine: AABB = _box(n)
		n.global_position += Vector3(there.get_center().x - mine.get_center().x, there.position.y - mine.position.y, there.get_center().z - mine.get_center().z)
	if a.ground and n is Node3D and _box(n) != null:
		var level := 0.0
		if near is Node3D and _box(near) != null:
			level = _box(near).position.y
		n.global_position.y += level - _box(n).position.y
	var now_at = n.transform
	if now_at != was:
		n.transform = was
		var u := get_undo_redo()
		u.create_action("Place %s (TerpPilot)" % n.name, UndoRedo.MERGE_DISABLE, root)
		u.add_do_property(n, "transform", now_at)
		u.add_undo_property(n, "transform", was)
		u.commit_action()
	var out := {at = _told(n.global_position)}
	if near:
		out.near = str(near.name)
	if under:
		out.upon = str(under.name)
	if n is Node3D and _box(n) != null:
		var b: AABB = _box(n)
		out.box = [b.position.x, b.position.y, b.position.z, b.size.x, b.size.y, b.size.z]
	return _with(_after(root), out)


## A sprite gives back the frames that it got by mistake.
func do_unframe(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var n := _node(a.node)
	if not n is AnimatedSprite2D:
		return {wrong = "it is not there any more"}
	var u := get_undo_redo()
	u.create_action("Clear %s (TerpPilot)" % n.name, UndoRedo.MERGE_DISABLE, root)
	for pair in [["autoplay", ""], ["animation", &"default"], ["sprite_frames", null]]:
		u.add_do_property(n, pair[0], pair[1])
	for pair in [["sprite_frames", n.sprite_frames], ["animation", n.animation], ["autoplay", n.autoplay]]:
		u.add_undo_property(n, pair[0], pair[1])
	u.commit_action()
	return _after(root)


func do_rename(a: Dictionary) -> Dictionary:
	var n := _node(a.node)
	if n == null:
		return {wrong = "it is not there any more"}
	var was := str(n.name)
	var u := get_undo_redo()
	u.create_action("Rename to %s (TerpPilot)" % a.to, UndoRedo.MERGE_DISABLE, EditorInterface.get_edited_scene_root())
	u.add_do_property(n, "name", a.to)
	u.add_undo_property(n, "name", was)
	u.commit_action()
	return _with(_after(EditorInterface.get_edited_scene_root()), {was = was, now = str(n.name)})


func do_remove(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var found: Array = a.nodes.map(func(p): return _node(p)).filter(func(n): return n != null and n != root)
	if found.is_empty():
		return {wrong = "the root of a scene stays"}
	var u := get_undo_redo()
	u.create_action("Remove %s (TerpPilot)" % ", ".join(found.map(func(n): return str(n.name))), UndoRedo.MERGE_DISABLE, root)
	EditorInterface.get_selection().clear()
	for n in found:
		var up: Node = n.get_parent()
		var kept: Array = n.find_children("*", "", true, false).filter(func(x): return x.owner == root)
		u.add_do_method(up, "remove_child", n)
		u.add_undo_method(up, "add_child", n, true)
		u.add_undo_method(up, "move_child", n, n.get_index())
		u.add_undo_method(n, "set_owner", root)
		for x in kept:
			u.add_undo_method(x, "set_owner", root)
		u.add_undo_reference(n)
	u.commit_action()
	return _with(_after(root), {gone = found.map(func(n): return str(n.name))})


func do_copy(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var n := _node(a.node)
	if n == null or n == root:
		return {wrong = "the root of a scene cannot be copied inside it"}
	var up := n.get_parent()
	if a.get("name", "") and up.has_node(NodePath(a.name)):
		return {wrong = "that name is taken"}
	var made := []
	var u := get_undo_redo()
	u.create_action("Copy %s (TerpPilot)" % n.name, UndoRedo.MERGE_DISABLE, root)
	for i in int(a.get("count", 1)):
		var c := n.duplicate(Node.DUPLICATE_GROUPS | Node.DUPLICATE_SIGNALS | Node.DUPLICATE_SCRIPTS | Node.DUPLICATE_USE_INSTANTIATION)
		if a.get("name", ""):
			c.name = a.name
		u.add_do_method(up, "add_child", c, true)
		u.add_do_method(c, "set_owner", root)
		var from := n.find_children("*", "", true, false)
		var to := c.find_children("*", "", true, false)
		for k in min(from.size(), to.size()):
			if from[k].owner == root:
				u.add_do_method(to[k], "set_owner", root)
		u.add_do_reference(c)
		u.add_undo_method(up, "remove_child", c)
		made.append(c)
	u.commit_action()
	for c in made:
		if c.get_parent() != up or c.owner != root or (a.get("name", "") and str(c.name) != a.name):
			u.get_history_undo_redo(u.get_object_history_id(root)).undo()
			return {wrong = "Godot did not keep the copy"}
	_choose(made)
	return _with(_after(root), {made = made.map(func(x): return _name(x))})


func _as(type: int, v: Variant, now: Variant) -> Variant:
	match type:
		TYPE_BOOL:
			return bool(v)
		TYPE_INT:
			return int(v)
		TYPE_FLOAT:
			return float(v)
		TYPE_STRING, TYPE_STRING_NAME:
			return str(v)
		TYPE_VECTOR2:
			return Vector2(v[0], v[1])
		TYPE_VECTOR2I:
			return Vector2i(v[0], v[1])
		TYPE_VECTOR3:
			return Vector3(v[0], v[1], v[2])
		TYPE_VECTOR3I:
			return Vector3i(v[0], v[1], v[2])
		TYPE_COLOR:
			return Color(v[0], v[1], v[2], v[3] if v.size() > 3 else now.a)
		TYPE_NODE_PATH:
			return NodePath(str(v))
		TYPE_OBJECT:
			return load(v) if str(v).begins_with("res://") else null
	return null


func _same(x: Variant, y: Variant) -> bool:
	if (x is float or x is int) and (y is float or y is int):
		return is_equal_approx(float(x), float(y))
	if x is Array and y is Array:
		if x.size() != y.size():
			return false
		for i in x.size():
			if not _same(x[i], y[i]):
				return false
		return true
	return typeof(x) == typeof(y) and x == y


func _editable(n: Node, key: String) -> int:
	for p in n.get_property_list():
		if p.name == key and p.usage & PROPERTY_USAGE_EDITOR and not p.usage & PROPERTY_USAGE_READ_ONLY:
			return p.type
	return TYPE_STRING if n is AnimatedSprite2D and key == "autoplay" else -1          # it has that, and the inspector does not list it


func do_change(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var pending := []
	var instances := {}
	if not root or a.changes.is_empty() or a.changes.size() > 128:
		return {wrong = "no scene or too many properties"}
	for edit in a.changes:
		var n := _node(edit.node)
		if not n or (n != root and not root.is_ancestor_of(n)) or (edit.get("uid", "") and str(n.get_instance_id()) != edit.uid):
			return {wrong = "the selected node has changed"}
		# An override on a child of an instanced scene vanishes on save unless
		# the edited root marks that instance's children editable.
		var owner_scene := n.owner
		while n != root and owner_scene != root:
			if not owner_scene or owner_scene.scene_file_path.is_empty():
				return {wrong = "That child does not belong to a saved scene"}
			if not root.is_editable_instance(owner_scene):
				instances[owner_scene] = true
			owner_scene = owner_scene.owner
		var kind := _editable(n, edit.property)
		if kind < 0:
			return {wrong = "%s has no editable %s" % [n.name, edit.property]}
		var was = n.get(edit.property)
		if edit.has("expect") and not _same(_told(was), edit.expect):
			return {wrong = "%s changed since I read it" % edit.property}
		var to = _as(kind, edit.to, was)
		if to == null or (edit.property in ["material", "material_override"] and not to is Material):
			return {wrong = "%s takes something else than that" % edit.property}
		pending.append({node = n, property = edit.property, was = was, to = to})
	var u := get_undo_redo()
	u.create_action("Set %s (TerpPilot)" % (pending[0].property if pending.size() == 1 else "Inspector values"), UndoRedo.MERGE_DISABLE, root)
	for instance in instances:
		u.add_do_method(root, "set_editable_instance", instance, true)
		u.add_undo_method(root, "set_editable_instance", instance, false)
	for edit in pending:
		u.add_do_property(edit.node, edit.property, edit.to)
		u.add_undo_property(edit.node, edit.property, edit.was)
	u.commit_action()
	var results := []
	for edit in pending:
		var now = edit.node.get(edit.property)
		if not _same(_told(now), _told(edit.to)):
			u.get_history_undo_redo(u.get_object_history_id(root)).undo()
			return {wrong = "Godot did not keep %s; I took the edit back" % edit.property}
		edit.node.notify_property_list_changed()
		results.append({was = _told(edit.was), now = _told(now)})
	return _with(_after(root), {changes = results})


func do_set(a: Dictionary) -> Dictionary:
	var result := do_change({changes = [a]})
	if result.has("wrong"):
		return result
	var values: Dictionary = result.changes[0]
	result.erase("changes")
	return _with(result, values)


func do_script(a: Dictionary) -> Dictionary:
	var n := _node(a.node)
	if n == null:
		return {wrong = "it is not there any more"}
	if a.get("text", ""):
		if FileAccess.file_exists(a.path):
			return {wrong = "there is a %s already" % a.path.get_file()}
		DirAccess.make_dir_recursive_absolute(a.path.get_base_dir())
		var f := FileAccess.open(a.path, FileAccess.WRITE)
		if f == null:
			return {wrong = "the file could not be written"}
		f.store_string(a.text)
		f.close()
		EditorInterface.get_resource_filesystem().update_file(a.path)
	var s = load(a.path)
	if not s is Script:
		return {wrong = "%s could not be loaded" % a.path.get_file()}
	var base: String = s.get_instance_base_type()
	if base and not n.is_class(base):
		return {wrong = "%s is written for a %s, and %s is a %s" % [a.path.get_file(), base, n.name, n.get_class()], base = base}
	var u := get_undo_redo()
	u.create_action("Attach %s (TerpPilot)" % a.path.get_file(), UndoRedo.MERGE_DISABLE, n)
	u.add_do_method(n, "set_script", s)
	u.add_undo_method(n, "set_script", n.get_script())
	u.commit_action()
	if a.get("open", false):
		EditorInterface.set_main_screen_editor("Script")
		EditorInterface.edit_script(s)
	EditorInterface.edit_node(n)
	return _with(_after(n), {now = n.get_script().resource_path if n.get_script() else ""})


# ---- files, settings -------------------------------------------------------------
func do_buffer(_a: Dictionary) -> Dictionary:
	var ed := EditorInterface.get_script_editor()
	var script := ed.get_current_script()
	var tab := ed.get_current_editor()
	if (EditorInterface.is_playing_scene() or not script or not tab or not tab.get_base_editor() is CodeEdit
			or not script.resource_path.begins_with("res://") or not script.resource_path.ends_with(".gd")):
		return {}
	var code: CodeEdit = tab.get_base_editor()
	if (not code.is_visible_in_tree() or not code.editable or code.get_caret_count() != 1
			or script.is_tool() or "@tool" in code.text or code.text.length() > 48000):
		return {}
	return {file = script.resource_path, document = str(code.get_instance_id()), version = code.get_version(),
			text = code.text, line = code.get_caret_line() + 1, selection = code.get_selected_text()}


func do_patch(a: Dictionary) -> Dictionary:
	var doc := do_buffer({})
	# JSON numbers come back as floats, unlike the integers in a fresh snapshot.
	if (doc.is_empty() or not a.old or doc.document != a.before.document or doc.file != a.before.file
			or doc.text != a.before.text or doc.version != a.before.version
			or doc.line != a.before.line or doc.selection != a.before.selection):
		return {wrong = "The open script changed, so I left it alone."}
	var text: String = doc.text
	var first := text.find(a.old)
	if first < 0 or first != text.rfind(a.old) or "@tool" in text.replace(a.old, a.new):
		return {wrong = "I could not verify one safe edit."}
	var last: int = first + a.old.length()
	var code: CodeEdit = EditorInterface.get_script_editor().get_current_editor().get_base_editor()
	var start := text.left(first)
	var end := text.left(last)
	code.begin_complex_operation()
	code.select(start.count("\n"), first - start.rfind("\n") - 1, end.count("\n"), last - end.rfind("\n") - 1)
	code.insert_text_at_caret(a.new)
	code.end_complex_operation()
	return {edited = true}


func do_open(a: Dictionary) -> Dictionary:
	var path: String = a.path
	if not FileAccess.file_exists(path):
		return {wrong = "it is not there any more"}
	if a.get("show", false):
		EditorInterface.select_file(path)
		return {file = EditorInterface.get_current_path()}
	if path.get_extension() in ["tscn", "scn"]:
		EditorInterface.open_scene_from_path(path)
		return {scene = EditorInterface.get_edited_scene_root().scene_file_path if EditorInterface.get_edited_scene_root() else ""}
	var r := load(path)
	if r is Script:
		EditorInterface.set_main_screen_editor("Script")
		EditorInterface.edit_script(r, int(a.get("line", -1)))
		await get_tree().process_frame
		var ed := EditorInterface.get_script_editor()
		var line := -1
		if ed.get_current_editor() and ed.get_current_editor().get_base_editor() is CodeEdit:
			line = ed.get_current_editor().get_base_editor().get_caret_line() + 1
		return {script = ed.get_current_script().resource_path if ed.get_current_script() else "", line = line}
	EditorInterface.select_file(path)
	if r:
		EditorInterface.edit_resource(r)
	return {file = path}


func do_save(a: Dictionary) -> Dictionary:
	if EditorInterface.get_edited_scene_root() and EditorInterface.get_edited_scene_root().scene_file_path == "":
		return {wrong = "this scene has no name yet. Press Ctrl+S and give it one"}
	if a.get("only", false):
		if EditorInterface.save_scene() != OK:
			return {wrong = "Godot could not save this scene"}
		return {scene = EditorInterface.get_edited_scene_root().scene_file_path}
	EditorInterface.save_all_scenes()
	var saved := {}
	for path in EditorInterface.get_open_scenes():
		if path.begins_with("res://"):
			saved[path] = FileAccess.get_sha256(path)
	return {saved = saved}


# Never instantiate a project's scripts to inspect the file. PackedScene stores
# Node3D position in its transform; properties at their defaults may be omitted.
func _stored(state: SceneState, path: String, key: String) -> Variant:
	for i in state.get_node_count():
		if str(state.get_node_path(i)) != path:
			continue
		for j in state.get_node_property_count(i):
			var prop := state.get_node_property_name(i, j)
			if prop == key:
				return _told(state.get_node_property_value(i, j))
			if prop == &"transform" and key in ["position", "scale"]:
				var transform = state.get_node_property_value(i, j)
				if transform is Transform3D:
					return _told(transform.origin if key == "position" else transform.basis.get_scale())
		break
	return null


func do_save_checked(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	if not root or not a.scene or root.scene_file_path != a.scene:
		return {wrong = "The active scene changed before saving"}
	for edit in a.checks:
		var n := _node(edit.node)
		if not n or str(n.get_instance_id()) != edit.uid or not _same(_told(n.get(edit.property)), edit.to):
			return {wrong = "The edited node or value changed before saving"}
	if a.script:
		var doc := do_buffer({})
		if doc.is_empty() or doc.file != a.script.file or doc.document != a.script.document or doc.text.sha256_text() != a.script.digest:
			return {wrong = "The reviewed script changed before saving"}
	var result := do_save_scene(a)
	if result.has("wrong"):
		return result
	if a.script and FileAccess.get_file_as_string(a.script.file).replace("\r\n", "\n").sha256_text() != a.script.digest:
		return {wrong = "The saved script does not match the reviewed edit"}
	var disk := ResourceLoader.load(a.scene, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if not disk:
		return {wrong = "Godot could not reopen the saved scene"}
	var live: PackedScene
	for edit in a.checks:
		var stored = _stored(disk.get_state(), edit.node, edit.property)
		if stored == null:
			if not live:
				live = PackedScene.new()
				if live.pack(root) != OK:
					return {wrong = "Godot could not check the saved defaults"}
			if _stored(live.get_state(), edit.node, edit.property) == null:
				continue
		if not _same(stored, edit.to):
			return {wrong = "%s on %s did not match on disk" % [edit.property, edit.node]}
	return {scene = a.scene, verified = true}


func do_save_scene(a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	if not root:
		return {wrong = "no scene is open"}
	if root.scene_file_path == "":
		return {wrong = "this scene has no name yet. Press Ctrl+S and give it one"}
	# A scene save can also flush open external scripts. Never silently
	# include another tab's unsaved changes in a scoped save.
	for tab in EditorInterface.get_script_editor().get_open_script_editors():
		var code := tab.get_base_editor() as CodeEdit
		if code and code.get_version() != code.get_saved_version():
			if not a.get("script") or str(code.get_instance_id()) != a.script.document:
				return {wrong = "An open script has unsaved work. Save it or set it aside first"}
	var err := EditorInterface.save_scene()
	if err != OK:
		return {wrong = "Godot could not save the scene: " + error_string(err)}
	return {scene = root.scene_file_path, sha = FileAccess.get_sha256(root.scene_file_path)}


func do_scan(a: Dictionary) -> Dictionary:
	var fs := EditorInterface.get_resource_filesystem()
	var end := Time.get_ticks_msec() + 20000
	while fs.is_scanning() and Time.get_ticks_msec() < end:
		await get_tree().process_frame
	if fs.is_scanning():
		return {over = false}
	fs.scan()
	var path: String = a.get("wait_for", "")
	# A completed directory scan can precede the first import by several frames, and Godot leaves out a scan that is asked for while it still imports the file before.
	var again := Time.get_ticks_msec() + 1200
	while Time.get_ticks_msec() < end:
		await get_tree().process_frame
		if fs.is_scanning():
			continue
		if not path:
			return {over = true, imported = true}
		if not FileAccess.file_exists(path + ".import"):
			if Time.get_ticks_msec() > again:
				fs.scan()
				again = Time.get_ticks_msec() + 1200
			continue
		if path.get_extension().to_lower() == "glb":
			# A preset card exists *before* import. ResourceLoader.exists
			# accepts it even though the imported scene isn't on disk yet.
			var card := ConfigFile.new()
			if card.load(path + ".import") != OK or not card.has_section_key("remap", "path") \
					or not FileAccess.file_exists(card.get_value("remap", "path")):
				continue
		if ResourceLoader.exists(path, "" if a.get("any", false) else "PackedScene"):
			return {over = true, imported = true}
	return {over = false}


var _saved_settings := false


func _store_input(place: String, value: Variant) -> void:
	ProjectSettings.set_setting(place, value)
	_saved_settings = ProjectSettings.save() == OK


func _location(e: InputEvent) -> int:
	return int(e.get("location")) if e is InputEventKey and "location" in e else 0


func _event_name(e: InputEvent) -> String:
	var side := _location(e)
	return ("Left " if side == 1 else "Right " if side == 2 else "") + e.as_text()


func do_action(a: Dictionary) -> Dictionary:
	var place: String = "input/" + a.name
	var was = ProjectSettings.get_setting(place) if ProjectSettings.has_setting(place) else null
	var events := _events(a.events)
	var off := _events(a.get("off", []))
	if events.size() != a.events.size() or off.size() != a.get("off", []).size():
		return {wrong = "Godot did not recognize that key"}
	if a.get("back", false):
		ProjectSettings.set_setting(place, null if events.is_empty() and not a.get("had", false) else {deadzone = 0.2, events = events})
		return {saved = ProjectSettings.save() == OK}
	var now: Array = was.events.duplicate() if was and not a.get("only", false) else []
	for e in off:
		var count := now.size()
		now = now.filter(func(x): return not x.is_match(e) or (_location(e) != 0 and _location(x) != _location(e)))
		if _location(e) != 0 and now.size() == count:
			return {wrong = "That side of the keyboard isn't bound separately."}
	for e in events:
		if _location(e) != 0 and now.any(func(x): return _location(x) == 0 and x.is_match(e)):
			return {wrong = "Both sides are already bound. Say whether to replace the existing binding."}
		if not now.any(func(x): return x.is_match(e)):
			now.append(e)
	var u := get_undo_redo()
	var change: Dictionary = was.duplicate() if was else {deadzone = 0.2}
	change.events = now
	u.create_action("Bind %s (TerpPilot)" % a.name, UndoRedo.MERGE_DISABLE, ProjectSettings)
	u.add_do_method(self, "_store_input", place, change)
	u.add_undo_method(self, "_store_input", place, was)
	u.commit_action()
	var actual: Array = ProjectSettings.get_setting(place, {}).get("events", [])
	if not _saved_settings or _plain(actual) != _plain(now):
		u.get_history_undo_redo(u.get_object_history_id(ProjectSettings)).undo()
		return {wrong = "Godot could not save that input mapping"}
	return _with(_after(ProjectSettings), {had = was != null, before = _plain(was.events) if was else [], now = actual.map(_event_name), saved = true})


func _plain(events: Array) -> Array:
	var out := []
	for e in events:
		if e is InputEventKey:
			out.append({key = OS.get_keycode_string(e.physical_keycode if e.physical_keycode else e.keycode), logical = e.physical_keycode == 0, location = _location(e), shift = e.shift_pressed, ctrl = e.ctrl_pressed, alt = e.alt_pressed})
		elif e is InputEventMouseButton:
			out.append({mouse = e.button_index})
		elif e is InputEventJoypadButton:
			out.append({pad = e.button_index})
		elif e is InputEventJoypadMotion:
			out.append({axis = e.axis, way = e.axis_value})
	return out


func _events(list: Array) -> Array:
	var out := []
	for d in list:
		var e: InputEvent
		if d.has("key"):
			e = InputEventKey.new()
			var code := OS.find_keycode_from_string(d.key)
			if code == KEY_NONE:
				continue
			if d.get("logical", false):
				e.keycode = code
			else:
				e.physical_keycode = code
			if d.get("location", 0) != 0:
				# JSON numbers are floats; Array.has compares types too.
				if not "location" in e or (d.location != 1 and d.location != 2):
					return []
				e.set("location", int(d.location))
			e.shift_pressed = d.get("shift", false)
			e.ctrl_pressed = d.get("ctrl", false)
			e.alt_pressed = d.get("alt", false)
		elif d.has("mouse"):
			e = InputEventMouseButton.new()
			e.button_index = int(d.mouse)
		elif d.has("pad"):
			e = InputEventJoypadButton.new()
			e.button_index = int(d.pad)
		elif d.has("axis"):
			e = InputEventJoypadMotion.new()
			e.axis = int(d.axis)
			e.axis_value = float(d.way)
		if e:
			e.device = -1
			out.append(e)
	return out


func do_templates(_a: Dictionary) -> Dictionary:
	for w in EditorInterface.get_base_control().find_children("*", "ExportTemplateManager", true, false):
		w.popup_centered_clamped(Vector2i(720, 480) * EditorInterface.get_editor_scale())
		return {shown = true}
	return {shown = false}


func do_leave(_a: Dictionary) -> Dictionary:
	EditorInterface.call_deferred("set_plugin_enabled", "terppilot", false)
	return {}
