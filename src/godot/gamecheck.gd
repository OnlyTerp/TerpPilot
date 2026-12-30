# Run with --script on a disposable copy. No expressions, scene edits or user input outside this process.
extends SceneTree

var box: String
var held := []
var serial := 0
var left := 3
var bindings := {}
var click: Variant

func _initialize():
    box = OS.get_cmdline_user_args()[0]
    for action in InputMap.get_actions():
        if action.begins_with('ui_'):
            continue
        for event in InputMap.action_get_events(action):
            if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
                bindings[action] = 'MouseLeft'
            if event is InputEventKey:
                bindings[action] = OS.get_keycode_string(event.physical_keycode if event.physical_keycode else event.keycode)
                break
    var scene = load(ProjectSettings.get_setting('application/run/main_scene'))
    if not scene is PackedScene:
        quit(2)
        return
    change_scene_to_packed(scene)
    # In a software display render on demand rather than drawing every idle tick.
    if OS.get_environment('LIBGL_ALWAYS_SOFTWARE') == '1':
        RenderingServer.render_loop_enabled = false

func collect(n, rows, labels):
    if rows.size() >= 300 or (n is CanvasItem and not n.is_visible_in_tree()):
        return
    var row := {'name': str(n.name), 'type': n.get_class()}
    if n is CanvasItem:
        var pos = n.get_global_transform_with_canvas().origin
        row.x = round(pos.x)
        row.y = round(pos.y)
    if n is Node3D:
        row.x = snapped(n.global_position.x, 0.001)
        row.y = snapped(n.global_position.y, 0.001)
        row.z = snapped(n.global_position.z, 0.001)
    if n is CharacterBody2D or n is CharacterBody3D:
        row.floor = n.is_on_floor()
        row.vy = snapped(n.velocity.y, 0.001)
        if n is CharacterBody2D:
            row.world_x = snapped(n.global_position.x, 0.01)
            row.world_y = snapped(n.global_position.y, 0.01)
    if n is Control:
        row.w = round(n.size.x)
        row.h = round(n.size.y)
    if n is Label or n is Button or n is RichTextLabel:
        labels.append(n.text.left(160))
    if n is Button and not n.disabled:
        row.button = n.text
    if n is AnimatedSprite2D:
        row.frame = n.frame
    rows.append(row)
    for child in n.get_children():
        collect(child, rows, labels)

func key(code, down):
    var event := InputEventKey.new()
    event.keycode = OS.find_keycode_from_string(code)
    event.physical_keycode = event.keycode
    event.pressed = down
    Input.parse_input_event(event)

func mouse(at, down):
    var event := InputEventMouseButton.new()
    event.position = Vector2(at[0], at[1])
    event.global_position = event.position
    event.button_index = MOUSE_BUTTON_LEFT
    event.pressed = down
    Input.parse_input_event(event)

func _process(_delta):
    if not get_multiplayer().multiplayer_peer is OfflineMultiplayerPeer:
        return true
    if click != null:
        mouse(click, false)
        click = null
    left -= 1
    if left > 0:
        return false
    var rows := []
    var labels := []
    if current_scene:
        collect(current_scene, rows, labels)
    var payload = {'keys': bindings, 'nodes': rows, 'text': '\n'.join(labels),
        'width': ProjectSettings.get_setting('display/window/size/viewport_width', 1152),
        'height': ProjectSettings.get_setting('display/window/size/viewport_height', 648)}
    var camera := root.get_camera_3d()
    if camera:
        var forward := -camera.global_basis.z
        payload.forward = [forward.x, forward.z]
    var path = box + '/' + str(serial)
    var out = FileAccess.open(path + '.tmp', FileAccess.WRITE)
    out.store_string(JSON.stringify(payload))
    out.close()
    DirAccess.rename_absolute(path + '.tmp', path + '.state')
    var deadline = Time.get_ticks_msec() + 10000
    while not FileAccess.file_exists(path + '.input'):
        if FileAccess.file_exists(box + '/capture'):
            DirAccess.remove_absolute(box + '/capture')
            RenderingServer.force_draw(false)
            var view = root.get_texture().get_image()
            if not view or view.is_empty() or view.save_png(box + '/new.png') != OK:
                return true
            DirAccess.rename_absolute(box + '/new.png', box + '/frame.png')
        if Time.get_ticks_msec() > deadline:
            return true
        OS.delay_msec(2)
    var step = JSON.parse_string(FileAccess.get_file_as_string(path + '.input'))
    for code in held:
        if code not in step.keys:
            key(code, false)
    for code in step.keys:
        if code not in held:
            key(code, true)
    held = step.keys
    if step.has('pointer') or step.has('click'):
        var point = step.get('pointer', step.get('click'))
        var motion := InputEventMouseMotion.new()
        motion.position = Vector2(point[0], point[1])
        motion.global_position = motion.position
        motion.relative = motion.position - root.get_mouse_position()
        Input.parse_input_event(motion)
    click = step.get('click')
    if click != null:
        mouse(click, true)
    Input.flush_buffered_events()
    left = int(step.frames)
    serial += 1
    return false
