extends CanvasLayer

signal play(level: int)
signal volume_changed(value: float)
var options := false
var heading: Label
var prompt: Label
var record: Label
var volume: HSlider
var start: Button
var settings: Button
var leave: Button
var credits: Button
var note: Label
var back: Button
var selector: OptionButton
var fullscreen: CheckButton
var phase := 0.0

func button(caption: String, top: int, action: Callable) -> Button:
	var item := Button.new()
	item.text = caption
	item.position = Vector2(355, top)
	item.size = Vector2(250, 48)
	item.add_theme_font_size_override("font_size", 21)
	item.pressed.connect(action)
	add_child(item)
	return item

func _ready():
	layer = 3
	var panel := ColorRect.new()
	panel.position = Vector2(300, 70)
	panel.size = Vector2(360, 391)
	panel.color = Color("192034")
	add_child(panel)
	heading = Label.new()
	heading.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	heading.position = Vector2(300, 86 if get_parent().level_select else 111)
	heading.size = Vector2(360, 68)
	heading.add_theme_font_size_override("font_size", 44)
	heading.add_theme_color_override("font_color", Color("ffd35f"))
	add_child(heading)
	prompt = Label.new()
	prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt.position = Vector2(300, 423)
	prompt.size = Vector2(360, 32)
	prompt.text = "Press Enter"
	add_child(prompt)
	record = Label.new()
	record.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	record.position = Vector2(300, 30)
	record.size = Vector2(360, 38)
	record.add_theme_color_override("font_color", Color("192034"))
	add_child(record)
	selector = OptionButton.new()
	selector.position = Vector2(355, 153)
	selector.size = Vector2(250, 33)
	add_child(selector)
	for i in get_parent().levels.size():
		selector.add_item("Level %d" % (i + 1))
		selector.set_item_disabled(i, i > 0)
	start = button("Play", 193, begin)
	settings = button("Settings", 251, show_options.bind(true))
	credits = button("Credits", 309, show_credits)
	leave = button("Quit", 367, get_tree().quit)
	note = Label.new()
	note.position = Vector2(310, 222)
	note.size = Vector2(340, 84)
	note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	note.text = "Sunpost\nMade with Godot and TerpPilot\nArt drawn in code"
	add_child(note)
	back = button("Back", 344, show_options.bind(false))
	volume = HSlider.new()
	volume.position = Vector2(355, 242)
	volume.size = Vector2(250, 48)
	volume.step = 5
	volume.value = 60
	volume.value_changed.connect(change)
	add_child(volume)
	fullscreen = CheckButton.new()
	fullscreen.text = "Fullscreen"
	fullscreen.position = Vector2(355, 293)
	fullscreen.size = Vector2(250, 40)
	fullscreen.toggled.connect(toggle)
	add_child(fullscreen)
	link([selector, start, settings, credits, leave] if get_parent().level_select else [start, settings, credits, leave])
	link([volume, fullscreen, back])
	show_options(false)

func link(items: Array):
	# These controls are siblings on a CanvasLayer, not children of a shared Control.
	for i in items.size():
		var item: Control = items[i]
		item.focus_neighbor_top = item.get_path_to(items[i - 1])
		item.focus_neighbor_bottom = item.get_path_to(items[(i + 1) % items.size()])
		item.focus_previous = item.focus_neighbor_top
		item.focus_next = item.focus_neighbor_bottom

func toggle(enabled: bool):
	get_window().mode = Window.MODE_FULLSCREEN if enabled else Window.MODE_WINDOWED

func _process(delta):
	if visible and not options:
		phase += delta
		heading.position.x = 300 + 5 * sin(phase * 2)
		if prompt.visible:
			prompt.modulate.a = .66 + .34 * cos(phase * 5)
		if get_parent().fade and phase < .5:
			for child in get_children():
				child.modulate.a = minf(1, phase / .35)

func change(value: float):
	heading.text = "Volume %d" % int(value)
	volume_changed.emit(value / 100.0)

func show_credits():
	show_options(true)
	heading.text = "Credits"
	fullscreen.hide()
	volume.hide()
	note.show()
	back.grab_focus()

func show_options(open: bool):
	options = open
	back.visible = open
	volume.visible = open
	fullscreen.visible = open
	selector.visible = get_parent().level_select and not open
	prompt.visible = get_parent().prompt and not open
	record.visible = get_parent().best and not open
	record.text = "High score this session: %d" % get_parent().high_score
	fullscreen.set_pressed_no_signal(get_window().mode == Window.MODE_FULLSCREEN)
	note.hide()
	for item in [start, settings, credits, leave]:
		item.visible = not open
	if open:
		change(volume.value)
		volume.grab_focus()
	else:
		heading.text = "Sunpost"
		start.grab_focus()

func begin():
	hide()
	play.emit(selector.selected)

func _input(event):
	if visible and options and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		show_options(false)
