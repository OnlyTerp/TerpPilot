extends Node2D
# The frame around every game: levels, hearts, score, clock, screens, sounds and effects.
# The World node below holds the rules of this kind of game. Change the values in the Inspector.
signal told(what: String, who: String)

const Art := preload("art.gd")
@export var title := "Game"
@export var theme := "meadow"
@export var view := "2d"
@export var lives := 3
@export var timer := 0
@export var level_count := 1
@export var level_scenes: Array[PackedScene]
## kind (reach, collect, beat, survive, score, cover, laps), name, look, tint, count
@export var goal := {}
## name, look, tint, moves, speed, jump, shot
@export var hero := {}
## menu, story, music, best, keep, hurry, credits, retry
@export var options := {}
## When something happens, do something: {"when": "beat", "who": "", "then": "shake", "amount": 1}
@export var rules: Array[Dictionary]
@export var slot := ""

@onready var world = $World
@onready var hud = $HUD
@onready var sound = $Sound
@onready var fx = $Front/Fx
@onready var camera: Camera2D = $Camera
var state := ""
var before := ""
var level := 0
var hp := 3
var score := 0
var best := 0
var scores := []            # the five best
var ghosts := {}            # the fastest way through a lap or a level: time and path
var best_time := 0.0
var watch := 0.0            # runs from the first key or click of a level
var gauge := 1.0            # fuel, air, ... : drains, and a pickup fills it again
var night := 0.0
var walked := 0.0           # how far the hero has gone in this level
var opened := 1
var got := 0
var need := 0
var clock := 0.0
var left := 0.0
var safe := 0.0
var shield := 0
var pace := 1.0
var rewards := 0            # one for each solved puzzle
var stars := 0              # three for a quick level, one for a slow one
var tempo := 1.0            # the speed from the settings
var why := ""
var shaking := 0.0
var strength := 0.0
var dark := 0.0
var combo := 0
var combo_left := 0.0
var held := {}
var tapped := {}
var mouse := Vector2.ZERO
var clicked := false
var lapse := {}
var boosts := {}

func _ready():
	get_window().content_scale_size = Vector2i(960, 540)
	get_window().content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	get_window().content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	var painter := RenderingServer.get_video_adapter_name().to_lower()
	if get_tree().current_scene != null and (painter.contains("basic render") or painter.contains("llvmpipe") or painter.contains("swiftshader")):
		# No graphics card: the processor paints. Fewer and coarser pictures leave something for the rest of the PC
		Engine.max_fps = 30
		get_viewport().scaling_3d_scale = .5
	if not options.get("keep"):
		opened = level_count                # every level can be chosen, unless they are to be unlocked one by one
	recall()
	world.game = self
	for extra in extras():
		extra.setup(self)
	begin(0)
	if options.get("menu", true):
		show_state("title")

func extras() -> Array:
	return $Extras.get_children() if has_node("Extras") else []

func path() -> String:
	return ("res://" if get_tree().current_scene == null else "user://") + slot + ".json"

func recall():
	if not slot or not FileAccess.file_exists(path()):
		return
	var file := FileAccess.open(path(), FileAccess.READ)
	var data = JSON.parse_string(file.get_as_text()) if file and file.get_length() < 400000 else null
	if data is Dictionary:
		best = int(data.get("best", 0))
		best_time = float(data.get("time", 0))
		if data.get("scores") is Array:
			scores = data.scores.slice(0, 5).map(func(x): return int(x))
		if options.get("keep"):
			opened = clampi(int(data.get("opened", 1)), 1, level_count)
		if data.get("ghosts") is Dictionary:
			for key in data.ghosts:
				var row = data.ghosts[key]
				if row is Dictionary and row.get("path") is Array and row.path.size() % 3 == 0:
					ghosts[key] = {"time": float(row.get("time", 0)), "path": range(row.path.size() / 3).map(func(i): return Vector3(row.path[3 * i], row.path[3 * i + 1], row.path[3 * i + 2]))}

func finish(won: bool):
	# The end of a game, lost or won: its score goes on the list
	if score > 0 and options.get("best"):
		scores.append(score)
		scores.sort_custom(func(a, b): return a > b)
		scores = scores.slice(0, 5)
	if won and options.get("watch") and (best_time == 0 or watch < best_time):
		best_time = watch
	remember()

func remember():
	best = maxi(best, score)
	if not slot or not (options.get("best") or options.get("keep")):
		return
	var file := FileAccess.open(path(), FileAccess.WRITE)
	if file:
		var ways := {}
		for key in ghosts:
			ways[key] = {"time": ghosts[key].time, "path": ghosts[key].path.reduce(func(out, p): return out + [roundi(p.x), roundi(p.y), roundi(p.z)], [])}
		file.store_string(JSON.stringify({"best": best, "time": best_time, "scores": scores, "opened": opened if options.get("keep") else 1, "ghosts": ways}))

func begin(index := 0):
	level = clampi(index, 0, level_count - 1)
	score = 0
	rewards = 0
	stars = 0
	hp = lives
	load_level()

func load_level():
	got = 0
	need = 0
	clock = 0
	left = timer
	safe = 0
	shield = 0
	gauge = 1
	night = 0
	walked = 0
	if level == 0:
		watch = 0
	pace = (1.0 + .06 * level) * tempo
	dark = .78 if options.get("dark") else 0.0
	combo = 0
	combo_left = 0
	lapse.clear()
	boosts.clear()
	fx.clear()
	world.load_level(level)
	why = ""
	show_state("play")
	for extra in extras():
		extra.begin()
	tell("start")
	var story: String = options.get("story", "")
	if story and level == 0 and score == 0 and before != "title_again":
		talk(options.get("teller", ""), story)

func show_state(next: String):
	before = state
	state = next
	held.clear()
	tapped.clear()
	clicked = false
	hud.show_state(next)

# ---- what a game tells the frame -------------------------------------------------------------

func tell(what: String, who := ""):
	told.emit(what, who)
	if options.get("mascot") and what in ["match", "take", "beat", "level", "win", "place", "join", "solved", "row", "perfect", "order", "land"] and hud.time - hud.glad > 3:
		hud.glad = hud.time
		tell("cheer", options.mascot.name)
	for rule in rules:
		if rule.get("when") == what and rule.get("who", "") in ["", who]:
			follow_rule(rule)

func follow_rule(rule: Dictionary):
	var amount: float = rule.get("amount", 1.0)
	match rule.get("then"):
		"say": toast(rule.get("text", ""))
		"shake": shake(6 * amount)
		"burst": burst(spot(), rule.get("tint", "gold"), int(18 * amount))
		"flash": fx.flash(Art.paint(rule.get("tint", "white")))
		"sound": sound.play(rule.get("sound", "power"))
		"points": add(int(amount), spot())
		"cost":
			score = maxi(0, score - int(amount))
			fx.float_up("-%d" % int(amount), spot(), Art.TINT.red)
		"heal": heal(int(amount))
		"hurry": pace *= amount
		"dark": dark = clampf(dark + .2 * amount, 0, .85)
		"light": dark = 0
		"shield": shield += 1
		"fast", "slow", "big", "small", "high": boosts[rule.then] = clock + rule.get("seconds", 5.0)
	told.emit("rule", "%s %s" % [rule.get("when"), rule.get("then")])

func set_tempo(value: float):
	pace *= value / tempo
	tempo = value

func boost(what: String) -> bool:
	return boosts.get(what, -1.0) > clock

func mist() -> float:
	# How thick the fog is: 1, or less and less with the way he has gone
	return clampf(1 - walked / 2600.0, .15, 1) if str(options.get("fog")) == "thins" else 1.0

func afloat() -> bool:
	# Is the ground here water to swim, sail or fly over? Who walks gets a beach
	return theme in ["sea", "lake"] and not options.get("rise") and (hero.get("look") in ["boat", "submarine", "spaceship", "paperplane", "jellyfish", "fish", "shark", "duck", "octopus", "turtle", "penguin", "seagull", "heron", "crab", "plane", "ufo", "rocket", "balloon", "bird"] or hero.get("with", {}).get("how") == "rides")

func spot() -> Vector2:
	return world.where() if world.has_method("where") else Vector2(480, 270)

func add(points: int, at := Vector2.INF):
	if options.get("combo") and points > 0:
		combo = combo + 1 if combo_left > 0 else 1
		combo_left = 2.0
		points *= combo
		if combo > 1:
			tell("combo")
	score += points
	best = maxi(best, score)
	if at != Vector2.INF and points:
		fx.float_up("%+d" % points + ("  x%d" % combo if combo > 1 else ""), at)

func take(who: String, points: int, at: Vector2, counts := true):
	if counts:
		got += 1
	add(points, at)
	if options.get("gauge") and options.gauge.get("refill", "") in ["", who]:
		gauge = minf(1, gauge + .4)
		tell("refill", options.gauge.name)
	sound.play("take", 1 + .04 * mini(got, 12))
	burst(at, "gold", 8)
	tell("take", who)

func beat(who: String, points: int, at: Vector2, tint := "red"):
	add(points, at)
	sound.play("beat")
	burst(at, tint, 16)
	shake(3)
	tell("beat", who)

func hurt(who: String) -> bool:
	if safe > 0 or state != "play":
		return false
	safe = 1.4
	if shield:
		shield -= 1
		sound.play("bump")
		burst(spot(), "blue", 14)
		tell("shielded", who)
		return false
	hp -= 1
	sound.play("hurt")
	shake(7)
	fx.flash(Color(Art.TINT.red, .5))
	tell("hurt", who)
	if hp <= 0:
		lose(who)
	return true

func heal(many := 1):
	hp = mini(hp + many, maxi(lives, hp) if hp > lives else lives + 2)
	sound.play("power")
	fx.float_up("+%d" % many, spot(), Art.TINT.red)
	tell("heal")

func lose(who: String):
	if state != "play":
		return
	why = who
	finish(false)
	sound.play("lose")
	tell("lose", who)
	show_state("lost")

func done():
	if state != "play":
		return
	if world.get("ghost"):
		world.ghost.finish()
	sound.play("win")
	for tint in ["gold", "pink", "sky"]:
		burst(spot(), tint, 20)
	opened = maxi(opened, mini(level + 2, level_count))
	rewards += 1
	var quick: float = options.get("par", 45)
	var earned := 3 if clock < quick else 2 if clock < 2 * quick else 1
	stars += earned
	tell("stars")
	tell("level")
	if level + 1 < level_count:
		level += 1
		remember()
		var kept := score
		load_level()
		score = kept
		toast("Level %d" % (level + 1) + ("   " + "*".repeat(earned) if options.get("stars") else ""))
	else:
		finish(true)
		tell("win")
		show_state("won")

func again():
	# After losing: the same level from its beginning, with new hearts. The score stays what it was worth.
	hp = lives
	score = 0
	load_level()

func talk(who: String, text: String):
	show_state("talk")
	hud.say(who, text)
	tell("talk", who)

func toast(text: String):
	if text:
		fx.toast(text)

func burst(at: Vector2, tint: String, many := 12):
	fx.burst(at, Art.paint(tint), many)

func shake(much: float):
	strength = maxf(strength, much * float(options.get("shake", 1.0)))
	shaking = .28

# ---- keys and the clock ----------------------------------------------------------------------

func _input(event):
	if event is InputEventMouse:
		mouse = get_viewport().get_canvas_transform().affine_inverse() * event.position
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and state == "play" and hud.touch(event.position):
			if event.pressed:
				if hud.touch(event.position) == KEY_R:
					again()
				else:
					tapped[hud.touch(event.position)] = true
		elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and state == "play":
			held["click"] = event.pressed
			clicked = clicked or event.pressed
		return
	if not event is InputEventKey or event.echo:
		return
	var code: int = event.keycode
	if state == "play":
		held[code] = event.pressed
		if event.pressed:
			tapped[code] = true
			if code in [KEY_ESCAPE, KEY_P]:
				show_state("pause")
			elif code == KEY_R:
				again()
	elif event.pressed and hud.key(code):
		get_viewport().set_input_as_handled()

func down(codes: Array) -> bool:
	return codes.any(func(c): return held.get(c, false))

func hit_key(codes: Array) -> bool:
	return codes.any(func(c): return tapped.get(c, false))

func stick() -> Vector2:
	return Vector2(int(down([KEY_RIGHT, KEY_D])) - int(down([KEY_LEFT, KEY_A])), int(down([KEY_DOWN, KEY_S])) - int(down([KEY_UP, KEY_W])))

func _physics_process(delta):
	if state != "play":
		return
	clock += delta
	safe = maxf(0, safe - delta)
	combo_left = maxf(0, combo_left - delta)
	if options.get("hurry") and floori(clock / options.hurry) > lapse.get("hurry", 0):
		lapse.hurry = floori(clock / options.hurry)
		pace = minf(pace * 1.12, 2.2)
		toast("Faster!")
		tell("faster")
	if options.get("hurry_by"):
		# "Faster every ten points": what counts is the score, or how many he took
		var reached := floori((score if options.hurry_by.what == "score" else got) / float(options.hurry_by.many))
		if reached > lapse.get("hurry_by", 0):
			pace = minf(pace * 1.1, 2.2)
			toast("Faster!")
			tell("faster", "%d %s" % [reached * int(options.hurry_by.many), options.hurry_by.said])
		lapse.hurry_by = reached
	if options.get("dim"):
		dark = minf(.82, .82 * clock / options.dim)
	if watch > 0 or not tapped.is_empty() or clicked:
		watch += delta
	if options.get("day"):
		night = .5 - .5 * cos(clock * TAU / options.day)
		if night > .5 and not lapse.get("night", false):
			tell("night")
		lapse.night = night > .5
	if options.get("gauge"):
		gauge -= delta / options.gauge.get("seconds", 40)
		if gauge <= 0:
			gauge = .6
			safe = 0
			if hurt("empty " + str(options.gauge.name)) and state != "play":
				return
	if options.get("hint") and hit_key([KEY_H]):
		if world.has_method("help"):
			world.help()
			sound.play("open")
			tell("hint")
	for i in rules.size():
		if rules[i].get("when") == "every":
			var turn := floori(clock / maxf(1, rules[i].get("seconds", 10)))
			if turn > lapse.get(i, 0):
				lapse[i] = turn
				follow_rule(rules[i])
	world.tick(delta)
	if "me" in world and "floors" in world:
		walked += world.me.v.length() * delta
	if options.get("beam") and dark > .3 and walked > 90 and not lapse.get("beam", false):
		lapse.beam = true
		tell("beam", options.beam)
	if state == "play" and options.get("limit") and world.has_method("left_over") and world.left_over() < 0:
		lose("last move")
		return
	for extra in extras():
		if state == "play":
			extra.tick(delta)
	tapped.clear()
	clicked = false
	if state == "play" and timer:
		var was := ceili(left)
		left = maxf(0, timer - clock)
		if left <= 5 and ceili(left) < was:
			sound.play("tick")
		if left <= 0:
			if goal.get("kind") == "survive":
				done()
			else:
				lose("time")

func _process(delta):
	shaking = maxf(0, shaking - delta)
	if shaking <= 0:
		strength = 0
	camera.position = world.eye() if world.has_method("eye") else Vector2(480, 270)
	camera.offset = Vector2(sin(shaking * 90), cos(shaking * 70)) * strength * (shaking / .28)
	$Sky/Back.shift = camera.position - Vector2(480, 270)
	hud.refresh()
