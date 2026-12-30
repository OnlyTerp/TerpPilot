extends Node2D
# What a rule that was written for this game alone may do. Such a script fills in begin, tick, paint and happened.
const Art := preload("art.gd")
var game
var did := 0

func setup(owner_game):
	game = owner_game
	game.told.connect(func(what, who): if what != "extra": happened(what, who))

func begin(): pass
func tick(_delta: float): pass
func paint(): pass
func happened(_what: String, _who: String): pass

func _process(_delta):
	queue_redraw()

func _draw():
	if game and game.state != "title":
		paint()

# ---- to ask ----
func hero() -> Vector2:
	return game.world.where()

func speed_of_hero() -> Vector2:
	return game.world.me.v if "me" in game.world else Vector2.ZERO

func facing() -> float:
	return game.world.face

func on_ground() -> bool:
	return "me" in game.world and (game.world.me.on != null or game.world.flat)

func pressed(name: String) -> bool:
	return game.hit_key([OS.find_keycode_from_string(name)])

func held(name: String) -> bool:
	return game.down([OS.find_keycode_from_string(name)])

func clicked() -> bool:
	return game.clicked

func mouse() -> Vector2:
	return game.mouse

func time() -> float:
	return game.clock

func hearts() -> int:
	return game.hp

func score() -> int:
	return game.score

func some(role: String) -> Array:
	# Where the living figures of this role are: foe, boss, pickup, hazard, friend, goal
	return game.world.things.filter(func(x): return x.role == role and not x.gone).map(func(x): return x.now) if "things" in game.world else []

func grounds() -> Array:
	return game.world.floors.map(func(f): return f.rect()) if "floors" in game.world else []

func random(low: float, high: float) -> float:
	return game.fx.dice.randf_range(low, high)

# ---- to do ----
func done():
	did += 1
	game.tell("extra", name)

func push(v: Vector2):
	if "me" in game.world:
		game.world.me.v = v
		game.world.me.on = null

func carry(to: Vector2):
	# Moves the hero there, but not through walls
	if "me" in game.world:
		game.world.me.at = game.world.free_way(game.world.me.at, to, 14)
	else:
		game.world.hero = to.clamp(Vector2(24, 88), Vector2(936, 480))

func strike(at: Vector2, reach: float) -> bool:
	# Hits the enemy that is there
	if "things" in game.world:
		for x in game.world.things:
			if not x.gone and x.role in ["foe", "boss"] and x.now.distance_to(at) < reach + x.size:
				x.sore = 0
				return x.struck(x.beaten if x.beaten in ["stomp", "shot"] else "stomp") if x.beaten != "none" else false
	return false

func grab(at: Vector2, reach: float) -> bool:
	if "things" in game.world:
		for x in game.world.things:
			if not x.gone and x.role == "pickup" and x.now.distance_to(at) < reach + x.size:
				game.world.pick(x)
				return true
	return false

func hurt(who: String):
	game.hurt(who)

func heal():
	game.heal()

func points(many, at = null):
	game.add(int(many), at if at is Vector2 else hero())

func say(text: String):
	game.toast(text)

func sparks(at = null, color = "gold"):
	# Either order will do
	if at is String:
		var kept = at
		at = color
		color = kept
	game.burst(at if at is Vector2 else hero(), str(color), 14)

func shake():
	game.shake(7)

func sound(name_: String):
	game.sound.play(name_)

func dark(much: float):
	game.dark = clampf(much, 0, .85)

func pace(much: float):
	game.pace = clampf(much, .4, 2.0)

func boost(name_: String, seconds: float):
	game.boosts[name_] = game.clock + minf(seconds, 20)

# ---- to draw ----
func _wide(size) -> float:
	return size.x if size is Vector2 else float(size)

func figure(look: String, color: String, at: Vector2, size = 20.0):
	Art.figure(self, look, color, at, clampf(_wide(size), 4, 200), game.clock)

func circle(at: Vector2, radius, color: String):
	radius = _wide(radius)
	draw_circle(at, clampf(radius, 1, 400) + 3, Art.INK)
	draw_circle(at, clampf(radius, 1, 400), Art.paint(color))

func glow(at: Vector2, radius, color: String):
	radius = _wide(radius)
	draw_circle(at, clampf(radius, 1, 400), Color(Art.paint(color), .3))

func line(from: Vector2, to: Vector2, color: String, width: float):
	draw_line(from, to, Art.INK, clampf(width, 1, 40) + 5)
	draw_line(from, to, Art.paint(color), clampf(width, 1, 40))

func box(at: Vector2, size: Vector2, color: String):
	Art.plate(self, Rect2(at - size / 2, size), Art.paint(color), 6, 3)

func text(what, at: Vector2, size: float, color := "white"):
	Art.words(self, str(what), at, int(clampf(size, 10, 60)), Art.paint(color), -1, 6)
