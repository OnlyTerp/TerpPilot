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
            if event is InputEventKey:
                bindings[action] = OS.get_keycode_string(event.physical_keycode if event.physical_keycode else event.keycode)
                break
    var scene = load(ProjectSettings.get_setting('application/run/main_scene'))
    if not scene is PackedScene:
        quit(2)
        return
    change_scene_to_packed(scene)

func collect(n, rows, labels):
    if rows.size() >= 300 or (n is CanvasItem and not n.is_visible_in_tree()):
        return
    var row := {'name': str(n.name), 'type': n.get_class()}
    if n is CanvasItem:
        var pos = n.get_global_transform_with_canvas().origin
        row.x = round(pos.x)
        row.y = round(pos.y)
    if n is Control:
        row.w = round(n.size.x)
        row.h = round(n.size.y)
    if n is Label or n is Button or n is RichTextLabel:
        labels.append(n.text.left(160))
    if n is Button and not n.disabled:
        row.button = n.text
    if n is ColorRect:
        row.color = n.color.to_html(false)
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
    if DisplayServer.get_name() != 'headless':
        var view = root.get_texture().get_image()
        if view and not view.is_empty():
            view.save_png(box + '/frame.png')
    var payload = {'keys': bindings, 'nodes': rows, 'text': '\n'.join(labels),
        'width': ProjectSettings.get_setting('display/window/size/viewport_width', 1152),
        'height': ProjectSettings.get_setting('display/window/size/viewport_height', 648)}
    var path = box + '/' + str(serial)
    var out = FileAccess.open(path + '.tmp', FileAccess.WRITE)
    out.store_string(JSON.stringify(payload))
    out.close()
    DirAccess.rename_absolute(path + '.tmp', path + '.state')
    var deadline = Time.get_ticks_msec() + 10000
    while not FileAccess.file_exists(path + '.input'):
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
    click = step.get('click')
    if click != null:
        mouse(click, true)
    Input.flush_buffered_events()
    left = int(step.frames)
    serial += 1
    return false
