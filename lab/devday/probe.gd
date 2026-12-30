@tool
extends EditorPlugin
## Reads the open scene for the day's checks, and does by hand what a person would do. It answers files in .godot/devday and knows nothing of TerpPilot.
const AT := "res://.godot/devday/"
const KEYS := ["position", "rotation_degrees", "scale", "visible", "modulate", "text", "energy", "color", "wait_time", "autostart", "one_shot", "zoom", "speed", "jump_velocity", "damage", "worth", "amount", "lifetime", "emitting", "z_index", "collision_layer", "collision_mask", "disabled", "volume_db"]

func _process(_d: float) -> void:
	if not FileAccess.file_exists(AT + "ask"): return
	var q = JSON.parse_string(FileAccess.get_file_as_string(AT + "ask"))
	DirAccess.remove_absolute(AT + "ask")
	var wrong := ""
	if q is Dictionary and q.get("act", "") != "read": wrong = act(q)
	var f := FileAccess.open(AT + "tmp", FileAccess.WRITE)
	f.store_string(JSON.stringify({"wrong": wrong, "state": state()}))
	f.close()
	DirAccess.rename_absolute(AT + "tmp", AT + "say")

func plain(v):
	if v is Vector2 or v is Vector2i: return [v.x, v.y]
	if v is Vector3: return [v.x, v.y, v.z]
	if v is Color: return [snappedf(v.r, .001), snappedf(v.g, .001), snappedf(v.b, .001), snappedf(v.a, .001)]
	if v is float: return snappedf(v, .0001)
	return v if v is bool or v is int or v is String else str(v)

func state() -> Dictionary:
	var root := EditorInterface.get_edited_scene_root()
	var nodes := {}
	if root:
		for n in [root] + root.find_children("*", "", true, true):
			var d := {"kind": n.get_class(), "parent": str(n.get_parent().name) if n != root else ""}
			for k in KEYS:
				if k in n: d[k] = plain(n.get(k))
			if n.get_script(): d["script"] = n.get_script().resource_path
			if n.scene_file_path and n != root: d["scene"] = n.scene_file_path
			nodes[str(n.name)] = d
	var chosen := []
	for n in EditorInterface.get_selection().get_selected_nodes(): chosen.append(str(n.name))
	var unsaved := false
	if root: unsaved = root.scene_file_path in EditorInterface.get_unsaved_scenes()
	return {"nodes": nodes, "scene": root.scene_file_path if root else "", "playing": EditorInterface.is_playing_scene(), "selected": chosen, "unsaved": unsaved}

func find(name) -> Node:
	var root := EditorInterface.get_edited_scene_root()
	if not root: return null
	return root if str(root.name) == str(name) else root.find_child(str(name), true, true)

func act(q: Dictionary) -> String:
	var root := EditorInterface.get_edited_scene_root()
	var undo := get_undo_redo()
	var what = q["act"]
	if what == "play": EditorInterface.play_main_scene(); return ""
	if what == "unselect": EditorInterface.get_selection().clear(); return ""
	if what == "stop": EditorInterface.stop_playing_scene(); return ""
	if what == "reload":
		if EditorInterface.is_playing_scene(): EditorInterface.stop_playing_scene()
		EditorInterface.get_resource_filesystem().scan_sources()
		EditorInterface.reload_scene_from_path("res://scenes/main.tscn"); return ""
	if what == "save":
		return "" if EditorInterface.save_scene() == OK else "not saved"
	if what == "keep":
		var all := PackedScene.new(); all.pack(root); return "" if ResourceSaver.save(all, q["path"]) == OK else "not kept"
	if what == "touch":
		undo.create_action("by hand"); undo.add_do_property(root, "name", str(root.name)); undo.add_undo_property(root, "name", str(root.name)); undo.commit_action(); return ""
	if what == "add":
		var p := find(q.get("parent", root.name))
		if not p or not ClassDB.can_instantiate(q["kind"]): return "no such parent or class"
		var n: Node = ClassDB.instantiate(q["kind"]); n.name = q.get("name", q["kind"])
		undo.create_action("add"); undo.add_do_method(p, "add_child", n, true); undo.add_do_property(n, "owner", root); undo.add_do_reference(n); undo.add_undo_method(p, "remove_child", n); undo.commit_action(); return ""
	var n := find(q.get("node", ""))
	if not n: return "there is no node " + str(q.get("node", ""))
	match what:
		"set":
			if not q["property"] in n: return "it has no " + q["property"]
			var was = n.get(q["property"]); var to = q["to"]
			if to is Array: to = Vector2(to[0], to[1]) if was is Vector2 else Vector3(to[0], to[1], to[2]) if was is Vector3 else Color(to[0], to[1], to[2], to[3] if to.size() > 3 else 1.0)
			elif was is Color: to = Color(str(to))
			undo.create_action("set"); undo.add_do_property(n, q["property"], to); undo.add_undo_property(n, q["property"], was); undo.commit_action()
		"rename": undo.create_action("rename"); undo.add_do_property(n, "name", q["to"]); undo.add_undo_property(n, "name", str(n.name)); undo.commit_action()
		"remove": var p := n.get_parent(); undo.create_action("remove"); undo.add_do_method(p, "remove_child", n); undo.add_undo_method(p, "add_child", n); undo.add_undo_property(n, "owner", root); undo.add_undo_reference(n); undo.commit_action()
		"select":
			if not q.get("more"): EditorInterface.get_selection().clear()
			EditorInterface.get_selection().add_node(n)
		"copy": var c := n.duplicate(); undo.create_action("copy"); undo.add_do_method(n.get_parent(), "add_child", c, true); undo.add_do_property(c, "owner", root); undo.add_do_reference(c); undo.add_undo_method(n.get_parent(), "remove_child", c); undo.commit_action()
		_: return "nobody can " + str(what)
	return ""
