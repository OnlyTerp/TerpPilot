extends CanvasLayer

signal play
signal volume_changed(value: float)
var options := false
var heading: Label
var volume: HSlider
var start: Button
var settings: Button
var leave: Button
var credits: Button
var note: Label
var back: Button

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
	heading.position = Vector2(300, 111)
	heading.size = Vector2(360, 68)
	heading.add_theme_font_size_override("font_size", 44)
	heading.add_theme_color_override("font_color", Color("ffd35f"))
	add_child(heading)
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
	show_options(false)

func change(value: float):
	heading.text = "Volume %d" % int(value)
	volume_changed.emit(value / 100.0)

func show_credits():
	show_options(true)
	heading.text = "Credits"
	volume.hide()
	note.show()
	back.grab_focus()

func show_options(open: bool):
	options = open
	back.visible = open
	volume.visible = open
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
	play.emit()

func _input(event):
	if visible and options and event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		show_options(false)
