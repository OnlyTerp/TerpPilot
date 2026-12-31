extends CanvasLayer
# Counters at the top, the hint at the bottom, and every screen with buttons.
const Art := preload("art.gd")
var game
var bar: Node2D
var meters: Node2D
var meter_width := 1.0
var room := 932.0
var items := []
var chosen := 0
var speaker := ""
var speech := ""
var typed := 0.0
var volume: HSlider
var time := 0.0
var glad := -9.0            # when the one beside the board last cheered
var spots := {}             # what can be clicked in the top bar while playing: its place and its key

func _ready():
	game = get_parent()
	meters = Node2D.new()
	add_child(meters)
	meters.draw.connect(_paint_counts)
	bar = Node2D.new()
	add_child(bar)
	bar.draw.connect(_paint)

func refresh():
	meters.queue_redraw()
	bar.queue_redraw()

func _process(delta):
	time += delta
	if game.state == "talk":
		typed = minf(speech.length(), typed + 45 * delta)

func box(color: Color, edge: Color) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.border_color = edge
	style.set_border_width_all(3)
	style.set_corner_radius_all(12)
	return style

func button(caption: String, at: Rect2, action: Callable, off := false) -> Button:
	var item := Button.new()
	item.text = caption
	item.position = at.position
	item.size = at.size
	item.disabled = off
	item.add_theme_font_size_override("font_size", 21)
	for look in [["normal", Color("34406e"), Color("55659c")], ["hover", Color("43528a"), Art.GOLD], ["focus", Color(0, 0, 0, 0), Art.GOLD], ["pressed", Art.TINT.teal, Art.PAPER], ["disabled", Color("282e4d"), Color("3a4268")]]:
		item.add_theme_stylebox_override(look[0], box(look[1], look[2]))
	item.pressed.connect(func(): game.sound.play("click"); action.call())
	add_child(item)
	items.append(item)
	return item

func stack(rows: Array, top: int):
	for row in rows:
		button(row[0], Rect2(360, top, 240, 46), row[1])
		top += 54
	if items.size():
		items[0].grab_focus()

func title():
	game.show_state("title")

func quit():
	get_tree().quit()

func show_state(state: String):
	for item in items:
		item.queue_free()
	items.clear()
	if volume:
		volume.queue_free()
		volume = null
	var home := [["Main menu", title]] if game.options.get("menu", true) else []
	match state:
		"title":
			var rows := [["Play", start]]
			if game.options.get("keep") and game.opened > 1:
				rows = [["Continue", func(): game.begin(game.opened - 1)], ["New game", start]]
			if game.level_count > 1 and game.options.get("levels", true):
				rows.append(["Levels", func(): game.show_state("levels")])
			rows.append(["Settings", func(): game.show_state("settings")])
			if game.options.get("credits"):
				rows.append(["Credits", func(): game.show_state("credits")])
			rows.append(["Quit", quit])
			stack(rows, 236)
		"pause": stack([["Resume", func(): game.show_state("play")], ["Restart", game.again], ["Settings", func(): game.show_state("settings")]] + home + [["Quit", quit]], 182)
		"lost": stack([["Try again", game.again]] + home, 296)
		"won": stack([["Play again", func(): game.begin(0)]] + home, 312)
		"levels":
			for i in game.level_count:
				button(str(i + 1), Rect2(285 + 80 * (i % 5), 200 + 74 * (i / 5), 64, 58), func(): game.begin(i), i >= game.opened)
			button("Back", Rect2(360, 400, 240, 46), title)
			items[0].grab_focus()
		"settings":
			volume = HSlider.new()
			volume.position = Vector2(360, 222)
			volume.size = Vector2(240, 34)
			volume.step = 5
			volume.value = game.sound.volume * 100
			volume.value_changed.connect(func(v): game.sound.set_volume(v / 100.0); game.sound.play("take"))
			add_child(volume)
			var back: String = "pause" if game.before == "pause" else "title"
			var tune := button("Music: %s" % ("on" if game.sound.music else "off"), Rect2(360, 274, 240, 46), func(): pass)
			tune.pressed.connect(func(): game.sound.music = not game.sound.music; game.sound.set_volume(game.sound.volume); tune.text = "Music: %s" % ("on" if game.sound.music else "off"))
			var word := func() -> String: return {.75: "slow", 1.0: "normal", 1.3: "fast"}.get(game.tempo, "normal")
			var speed := button("Speed: %s" % word.call(), Rect2(360, 320, 240, 42), func(): pass)
			speed.pressed.connect(func(): game.set_tempo({.75: 1.0, 1.0: 1.3, 1.3: .75}[game.tempo]); speed.text = "Speed: %s" % word.call())
			var full := button("Full screen", Rect2(360, 368, 240, 42), func(): pass)
			full.pressed.connect(func(): get_window().mode = Window.MODE_WINDOWED if get_window().mode == Window.MODE_FULLSCREEN else Window.MODE_FULLSCREEN)
			button("Back", Rect2(360, 416, 240, 42), func(): game.show_state(back))
			volume.grab_focus()
		"credits":
			button("Back", Rect2(360, 382, 240, 46), title)
			items[0].grab_focus()
	link()
	refresh()

func link():
	# These buttons lie next to each other in a CanvasLayer, so Godot does not see an order by itself
	var row: Array = ([volume] if volume else []) + items
	for i in row.size():
		var item: Control = row[i]
		var back: Control = row[i - 1]
		var on: Control = row[(i + 1) % row.size()]
		for side in ["focus_neighbor_top", "focus_neighbor_left", "focus_previous"]:
			if item != volume or side != "focus_neighbor_left":
				item.set(side, item.get_path_to(back))
		for side in ["focus_neighbor_bottom", "focus_neighbor_right", "focus_next"]:
			if item != volume or side != "focus_neighbor_right":
				item.set(side, item.get_path_to(on))

func start():
	game.begin(0)

func say(who: String, text: String):
	speaker = who
	speech = text
	typed = 0

func key(code: int) -> bool:
	match game.state:
		"talk":
			if code in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_ESCAPE, KEY_E]:
				if typed < speech.length():
					typed = speech.length()         # the first press shows all of it
				else:
					game.show_state("play")
					game.tell("talked", speaker)
				return true
		"pause":
			if code in [KEY_ESCAPE, KEY_P]:
				game.show_state("play")
				return true
		"settings":
			if code == KEY_ESCAPE:
				items[-1].pressed.emit()
				return true
		"levels", "credits":
			if code == KEY_ESCAPE:
				title()
				return true
	if code == KEY_R and game.state in ["lost", "won"]:
		if game.state == "won":
			game.begin(0)
		else:
			game.again()
		return true
	return false

func _click(at: Vector2) -> bool:
	return game.state == "talk" and at.y > 0

func _unhandled_input(event):
	if event is InputEventMouseButton and event.pressed and game.state == "talk":
		key(KEY_ENTER)

func touch(at: Vector2) -> int:
	# The key that a click there stands for, or 0
	for what in spots:
		if spots[what][0].has_point(at):
			return spots[what][1]
	return 0

func presses() -> Array:
	var out := []
	if game.options.get("hint"):
		out.append(["Hint", KEY_H])
	if game.world.has_method("mix") or "shuffles" in game.world and game.world.style != "join":
		out.append(["Shuffle", KEY_S])
	if game.goal.get("kind") == "solve":
		if "past" in game.world:
			out.append(["Undo", KEY_Z])
		out.append(["Reset", KEY_R])
	return out

func chip(x: float, width: float) -> float:
	Art.plate(meters, Rect2(x, 12, width, 40), Color(Art.INK, .86), 12, 0)
	return x + width + 10

func chip_text(x: float, text: String, width: float) -> float:
	var next := chip(x, width)
	Art.words(meters, text, Vector2(x + 13, 39), 18)
	return next

func fit_meters():
	# A figure resets the drawing transform. Scale the whole strip instead,
	# including its icons, as soon as either side has its current width.
	var tight := minf(1, room / meter_width)
	meters.scale = Vector2.ONE * tight
	meters.position = Vector2(0, 32 * (1 - tight))

func _paint_counts():
	if game.state == "title":
		return
	var x := 14.0
	if game.lives > 0 and game.options.get("bar") and game.world.get("hearts") != false:
		var next := chip(x, 168)
		Art.figure(meters, "heart", "red", Vector2(x + 24, 32), 11)
		meters.draw_rect(Rect2(x + 44, 23, 112, 18), Color("39415f"))
		meters.draw_rect(Rect2(x + 46, 25, 108.0 * clampf(float(game.hp) / maxi(game.hp, game.lives), 0, 1), 14), Art.TINT.green if game.hp > 1 else Art.TINT.red)
		x = next
	elif game.lives > 0 and game.world.get("hearts") != false:
		var many: int = maxi(game.hp, game.lives)
		var next := chip(x, 20 + 30 * mini(many, 8))
		for i in mini(many, 8):
			Art.figure(meters, "heart", "red" if i < game.hp else "black", Vector2(x + 24 + 30 * i, 32), 11)
		x = next
	if game.need > 0:
		var width := 92.0 + 11 * ("%d / %d" % [game.got, game.need]).length()
		var next := chip(x, width)
		var sort: Dictionary = game.world.counting() if game.world.has_method("counting") else game.goal
		Art.figure(meters, sort.get("look", "star"), sort.get("tint", "gold"), Vector2(x + 25, 32), 12)
		Art.words(meters, "%d / %d" % [game.got, game.need], Vector2(x + 48, 39), 20)
		x = next
	for extra in game.world.counters() if game.world.has_method("counters") else []:
		var next := chip(x, 28.0 + ThemeDB.fallback_font.get_string_size(extra, HORIZONTAL_ALIGNMENT_LEFT, -1, 19).x)
		Art.words(meters, extra, Vector2(x + 14, 39), 19)
		x = next
	if game.options.get("combo"):
		x = chip_text(x, "Combo x%d" % (maxi(1, game.combo) if game.combo_left > 0 else 1), 116)
	if game.timer:
		var next := chip(x, 78)
		Art.figure(meters, "clock", "white", Vector2(x + 23, 32), 12)
		Art.words(meters, str(ceili(game.left)), Vector2(x + 43, 39), 20, Art.TINT.red if game.left < 6 else Art.PAPER)
		x = next
	if game.options.get("watch"):
		x = chip_text(x, "Time %.1f" % game.watch, 104)
	if game.options.get("speedo") and "me" in game.world:
		x = chip_text(x, "%d km/h" % int(game.world.me.v.length() * .4), 98)
	if game.options.get("gauge"):
		var named: String = str(game.options.gauge.name).capitalize()
		var wide := 126 + ThemeDB.fallback_font.get_string_size(named, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x
		var next := chip(x, wide)
		Art.words(meters, named, Vector2(x + 14, 39), 18)
		meters.draw_rect(Rect2(x + wide - 100, 25, 86, 14), Color("39415f"))
		meters.draw_rect(Rect2(x + wide - 98, 27, 82 * game.gauge, 10), Art.TINT.red if game.gauge < .3 else Art.TINT.green)
		x = next
	if game.options.get("reward"):
		var gift: Dictionary = game.options.reward
		var next := chip(x, 74)
		Art.figure(meters, gift.look, gift.tint, Vector2(x + 24, 32), 12)
		Art.words(meters, str(game.rewards), Vector2(x + 46, 39), 20)
		x = next
	if game.options.get("stars"):
		var next := chip(x, 74)
		Art.figure(meters, "star", "gold", Vector2(x + 24, 32), 12)
		Art.words(meters, str(game.stars), Vector2(x + 46, 39), 20)
		x = next
	meter_width = x
	fit_meters()

func _paint():
	if game.state == "title":
		_paint_title()
		return
	var right := 946.0
	if game.goal.get("kind") != "clicks":
		var text := "Score %d" % game.score
		right -= 30 + 10.5 * text.length()
		Art.plate(bar, Rect2(right, 12, 30 + 10.5 * text.length(), 40), Color(Art.INK, .86), 12, 0)
		Art.words(bar, text, Vector2(right + 15, 39), 19, Art.GOLD)
	if game.level_count > 1:
		right -= 116
		Art.plate(bar, Rect2(right, 12, 106, 40), Color(Art.INK, .86), 12, 0)
		Art.words(bar, "Level %d/%d" % [game.level + 1, game.level_count], Vector2(right + 12, 39), 17)
	spots.clear()
	for press in presses():
		var wide_: float = 24 + 10.0 * press[0].length()
		right -= wide_ + 10
		var spot := Rect2(right, 12, wide_, 40)
		spots[press[0]] = [spot, press[1]]
		Art.plate(bar, spot, Color("4a5fa8"), 12, 2, Art.GOLD)
		Art.words(bar, press[0], Vector2(right, 39), 17, Art.PAPER, wide_)
	room = right - 8
	fit_meters()
	if game.options.get("map") and game.state in ["play", "talk"]:
		_paint_map()
	if game.options.get("mascot") and game.state == "play":
		var who: Dictionary = game.options.mascot
		var happy := time - glad < 1.5
		var up := 26 * absf(sin((time - glad) * 9)) if happy else 0.0
		Art.figure(bar, who.look, who.tint, Vector2(92, 430 - up), 42, time, time * 14 if happy else 0.0)
		if happy:
			Art.words(bar, "Hooray!", Vector2(22, 364 - up), 24, Art.GOLD, 140, 8)
		elif who.get("sleepy"):
			Art.words(bar, "z  Z  z", Vector2(22, 374 + 4 * sin(time * 2)), 20, Art.PAPER, 140, 6)
		Art.words(bar, who.name, Vector2(12, 494), 15, Art.PAPER, 160, 5)
	if game.state == "play":
		var near: String = game.world.prompt() if game.world.has_method("prompt") and game.view != "2d" else ""
		if near:
			var broad := 40 + 11.0 * near.length()
			Art.plate(bar, Rect2(480 - broad / 2, 458, broad, 36), Color(Art.INK, .88), 12, 0)
			Art.words(bar, near, Vector2(480 - broad / 2, 483), 20, Art.GOLD, broad)
		var hint: String = game.world.hint() + "".join(game.options.get("keys", []).map(func(k): return "   ·   " + k)) + ("   ·   H hint" if game.options.get("hint") else "") + "   ·   P pause"
		var wide := minf(944, 40 + 8.6 * hint.length())
		Art.plate(bar, Rect2(480 - wide / 2, 505, wide, 28), Color(Art.INK, .74), 10, 0)
		Art.words(bar, hint, Vector2(480 - wide / 2, 525), 16, Art.PAPER, wide)
		return
	if game.state == "talk":
		Art.plate(bar, Rect2(130, 356, 700, 138), Color(Art.INK, .95), 16, 3, Art.GOLD)
		if speaker:
			Art.words(bar, speaker, Vector2(160, 390), 21, Art.GOLD)
		bar.draw_multiline_string(ThemeDB.fallback_font, Vector2(160, 420), speech.left(int(typed)), HORIZONTAL_ALIGNMENT_LEFT, 640, 19, 2, Art.PAPER)
		Art.words(bar, "Enter", Vector2(740, 480), 16, Art.TINT.teal)
		return
	bar.draw_rect(Rect2(0, 0, 960, 540), Color(.07, .08, .18, .5))
	var tall: float = {"pause": 372.0, "lost": 296.0, "won": 312.0}.get(game.state, 372.0)
	Art.plate(bar, Rect2(270, 112, 420, tall), Art.INK, 20, 4, Art.GOLD if game.state == "won" else Color("55659c"))
	var heading: String = {"pause": "Paused", "lost": "Game over", "won": "You win!", "levels": "Levels", "settings": "Settings", "credits": "Credits"}.get(game.state, "")
	Art.words(bar, heading, Vector2(270, 164), 36, Art.GOLD, 420)
	if game.state == "lost":
		Art.words(bar, "Time ran out" if game.why == "time" else ("The %s got you" % game.why if game.why else "Try once more"), Vector2(270, 210), 20, Art.PAPER, 420)
		Art.words(bar, "Score %d" % game.score, Vector2(270, 246), 22, Art.PAPER, 420)
	elif game.state == "won":
		for i in 70:                # confetti
			var at := Vector2((i * 137) % 960 + 14 * sin(time * 2 + i), fposmod(i * 83 + time * (90 + i % 50), 560) - 10)
			bar.draw_set_transform(at, time * 3 + i, Vector2(1, .5))
			bar.draw_rect(Rect2(-5, -5, 10, 10), [Art.GOLD, Art.TINT.pink, Art.TINT.sky, Art.TINT.green][i % 4])
		bar.draw_set_transform(Vector2.ZERO)
		Art.hero(bar, game.hero, Vector2(480, 214 + 5 * sin(time * 6)), 30, time)
		Art.words(bar, "Score %d" % game.score + ("     Best %d" % game.best if game.options.get("best") else "") + ("     Time %.1f" % game.watch if game.options.get("watch") else ""), Vector2(270, 284), 22, Art.PAPER, 420)
		var end: Dictionary = game.options.get("ending", {})
		if end:
			Art.figure(bar, end.look, end.tint, Vector2(800, 270 - 8 * sin(time * 2)), 104, time)
			Art.plate(bar, Rect2(170, 446, 620, 44), Color(Art.INK, .9), 12, 0)
			Art.words(bar, end.text, Vector2(170, 475), 20, Art.PAPER, 620)
	elif game.state == "settings":
		Art.words(bar, "Volume %d" % int(game.sound.volume * 100), Vector2(270, 206), 18, Art.PAPER, 420)
	elif game.state == "credits":
		bar.draw_multiline_string(ThemeDB.fallback_font, Vector2(300, 230), "%s\n\nMade with Godot and TerpPilot.\nPictures and sounds are made by the program." % game.title, HORIZONTAL_ALIGNMENT_CENTER, 360, 19, 6, Art.PAPER)

func _paint_map():
	# A small picture of the whole level: walls, treasure, enemies, the way out and the hero
	var w = game.world
	var area: Rect2 = w.area if "area" in w else w.limit.grow(70)
	var part := minf(180 / area.size.x, 116 / area.size.y)
	var sheet := Rect2(Vector2(938 - area.size.x * part, 66), area.size * part)
	Art.plate(bar, sheet.grow(6), Color(Art.INK, .84), 8, 2, Art.PAPER)
	for f in w.floors:
		var r: Rect2 = f.rect().intersection(area)
		bar.draw_rect(Rect2(sheet.position + (r.position - area.position) * part, (r.size * part).max(Vector2(2, 2))), Color("8a93b8"))
	for x in w.things:
		if not x.gone and x.role != "zone":
			var color: Color = Art.TINT.red if x.role in ["foe", "boss", "hazard"] else Art.TINT.green if x.role == "goal" else Art.TINT.sky if x.role in ["friend", "shop", "stall", "hide"] else Art.GOLD
			bar.draw_circle((sheet.position + (x.now - area.position) * part).clamp(sheet.position, sheet.end), 3.5, color)
	bar.draw_circle((sheet.position + (w.me.at - area.position) * part).clamp(sheet.position, sheet.end), 5, Color.WHITE)

func _paint_title():
	bar.draw_rect(Rect2(0, 0, 960, 540), Color(.07, .08, .18, .3))
	Art.words(bar, game.title, Vector2(30, 128 + 4 * sin(time * 2)), 62 if game.title.length() < 22 else 44, Art.GOLD, 900, 14)
	Art.hero(bar, game.hero, Vector2(214, 344 + 6 * sin(time * 3)), 78, time)
	var other: Dictionary = game.options.get("cover", game.goal)
	if other.get("look"):
		Art.figure(bar, other.look, other.get("tint", "gold"), Vector2(752, 350 - 6 * sin(time * 3)), 62, time, 0, -1)
	if game.options.get("best"):
		Art.words(bar, ("Best score %d" % game.best if game.scores.size() < 2 else "Best scores   " + "   ".join(game.scores.map(func(s): return str(s)))) + ("     Best time %.1f" % game.best_time if game.best_time else ""), Vector2(30, 176), 22, Art.PAPER, 900, 8)
	elif game.options.get("slogan"):
		Art.words(bar, game.options.slogan, Vector2(30, 176), 20, Art.PAPER, 900, 8)
