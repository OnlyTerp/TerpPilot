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
	if hidden or not FileAccess.file_exists(here + ".ask"):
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
				actions[p.name.substr(6)] = set_to.get("events", []).map(func(e): return e.as_text())
	return {scene = root.scene_file_path if root else "", opened = EditorInterface.get_open_scenes(), root = str(root.name) if root else "", nodes = nodes, chosen = chosen, playing = EditorInterface.get_playing_scene(),
		script = ed.get_current_script().resource_path if ed and ed.get_current_script() else "", main = str(ProjectSettings.get_setting("application/run/main_scene", "")),
		project = str(ProjectSettings.get_setting("application/config/name", "")), layers = layers, actions = actions, truncated = nodes.size() >= MOST, version = Engine.get_version_info()}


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
		groups.append({made = plan.made.map(func(n): return _name(n)), values = actual})
	_choose(made)
	return _with(_after(root), {groups = groups})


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
	return -1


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
	if code.text != text.replace(a.old, a.new):
		if code.text != text and code.get_version() != doc.version:
			code.undo()
		if code.text == text:
			return {wrong = "The edit was not exact. The script is as it was."}
		return {wrong = "I could not restore the previous text. Check the script before saving."}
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


func do_save(_a: Dictionary) -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	if root and root.scene_file_path == "":
		return {wrong = "this scene has no name yet. Press Ctrl+S and give it one"}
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


func do_scan(_a: Dictionary) -> Dictionary:
	var fs := EditorInterface.get_resource_filesystem()
	if not fs.is_scanning():
		fs.scan()
	var end := Time.get_ticks_msec() + 20000
	await get_tree().process_frame
	while fs.is_scanning() and Time.get_ticks_msec() < end:
		await get_tree().process_frame
	return {over = not fs.is_scanning()}


var _saved_settings := false


func _store_input(place: String, value: Variant) -> void:
	ProjectSettings.set_setting(place, value)
	_saved_settings = ProjectSettings.save() == OK


func do_action(a: Dictionary) -> Dictionary:
	var place: String = "input/" + a.name
	var was = ProjectSettings.get_setting(place) if ProjectSettings.has_setting(place) else null
	if a.get("back", false):
		ProjectSettings.set_setting(place, null if a.events.is_empty() and not a.get("had", false) else {deadzone = 0.2, events = _events(a.events)})
		return {saved = ProjectSettings.save() == OK}
	var now: Array = was.events.duplicate() if was and not a.get("only", false) else []
	for e in _events(a.get("off", [])):
		now = now.filter(func(x): return not x.is_match(e))
	var events := _events(a.events)
	if events.size() != a.events.size():
		return {wrong = "Godot did not recognize that key"}
	for e in events:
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
	return _with(_after(ProjectSettings), {had = was != null, before = _plain(was.events) if was else [], now = actual.map(func(e): return e.as_text()), saved = true})


func _plain(events: Array) -> Array:
	var out := []
	for e in events:
		if e is InputEventKey:
			out.append({key = OS.get_keycode_string(e.physical_keycode if e.physical_keycode else e.keycode), logical = e.physical_keycode == 0, shift = e.shift_pressed, ctrl = e.ctrl_pressed, alt = e.alt_pressed})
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
