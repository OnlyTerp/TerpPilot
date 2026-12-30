extends "board.gd"
# They walk along the road. Build towers beside it with what they leave behind.
@export var foe := {"name": "slime", "look": "slime", "tint": "green"}
@export var guard := {"name": "tower", "look": "castle", "tint": "sky"}
@export var home := {"name": "castle", "look": "house", "tint": "red"}
@export var many := 8
@export var turns := 3
const ROAD := [Vector2(-30, 150), Vector2(250, 150), Vector2(250, 400), Vector2(520, 400), Vector2(520, 170), Vector2(780, 170), Vector2(780, 390), Vector2(905, 390)]
const PLACES := [Vector2(150, 250), Vector2(345, 250), Vector2(345, 325), Vector2(430, 300), Vector2(610, 270), Vector2(690, 270), Vector2(690, 350), Vector2(870, 270), Vector2(150, 90), Vector2(420, 470)]
const PRICE := 5
var foes := []
var towers := {}
var shots := []
var gold := 0
var wave := 0
var left := 0
var next_in := 0.0
var beaten := 0
var chosen := 0

func setup(_index: int):
	foes.clear()
	towers.clear()
	shots.clear()
	gold = 11
	wave = 0
	left = 0
	next_in = 4.0
	beaten = 0
	game.need = many * turns
	hero = Vector2(905, 380)

func hint() -> String:
	return "Click a ring to build (%d gold); click a tower again to make it stronger" % PRICE

func counters() -> Array:
	return ["Gold %d" % gold, "Wave %d / %d" % [wave, turns]]

func road(far: float) -> Vector2:
	for i in ROAD.size() - 1:
		var part: float = ROAD[i].distance_to(ROAD[i + 1])
		if far <= part:
			return ROAD[i].lerp(ROAD[i + 1], far / part)
		far -= part
	return ROAD[-1]

func whole() -> float:
	var out := 0.0
	for i in ROAD.size() - 1:
		out += ROAD[i].distance_to(ROAD[i + 1])
	return out

func tick(delta: float):
	next_in -= delta
	if next_in <= 0:
		if left > 0:
			left -= 1
			foes.append({"far": 0.0, "hp": 2.0 + wave * 1.5 + game.level, "full": 2.0 + wave * 1.5 + game.level, "at": ROAD[0]})
			next_in = 1.0
		elif foes.is_empty() and wave < turns:
			wave += 1
			left = many
			next_in = 1.0
			game.toast("Wave %d" % wave)
			game.tell("wave")
	for pair in [[KEY_LEFT, -1], [KEY_RIGHT, 1]]:
		if game.hit_key([pair[0]]):
			chosen = posmod(chosen + pair[1], PLACES.size())
	var build := chosen if game.hit_key([KEY_SPACE, KEY_ENTER]) else -1
	if game.clicked:
		for i in PLACES.size():
			if PLACES[i].distance_to(game.mouse) < 34:
				build = i
	if build >= 0:
		chosen = build
		var cost: int = PRICE * (1 + int(towers.get(build, {}).get("level", 0)))
		if gold >= cost and towers.get(build, {}).get("level", 0) < 3:
			gold -= cost
			if towers.has(build):
				towers[build].level += 1
				game.tell("stronger")
			else:
				towers[build] = {"level": 1, "wait": 0.0}
			game.sound.play("power")
			game.burst(PLACES[build], "gold", 12)
			game.tell("build", guard.name)
		else:
			game.sound.play("bump")
	for f in foes:
		f.far += (58 + 6 * wave) * game.pace * delta
		f.at = road(f.far)
		if f.far >= whole():
			f.hp = 0
			beaten += 1
			game.safe = 0
			game.hurt(foe.name)
			if game.state != "play":
				return
	for i in towers:
		var t: Dictionary = towers[i]
		t.wait -= delta
		if t.wait > 0:
			continue
		for f in foes:
			if f.hp > 0 and f.at.distance_to(PLACES[i]) < 150 + 12 * t.level:
				t.wait = .8 / (.7 + .3 * t.level)
				shots.append({"at": PLACES[i] - Vector2(0, 20), "to": f, "age": 0.0})
				game.sound.play("shoot", 1.4)
				game.tell("fire")
				break
	for s in shots:
		s.at = s.at.move_toward(s.to.at, 460 * delta)
		if s.at.distance_to(s.to.at) < 8:
			s.age = 9
			if s.to.hp > 0:
				s.to.hp -= 1
				if s.to.hp <= 0:
					gold += 1
					beaten += 1
					game.got += 1
					game.beat(foe.name, 1, s.to.at, foe.tint)
	shots = shots.filter(func(s): return s.age < 5)
	foes = foes.filter(func(f): return f.hp > 0)
	if beaten >= many * turns and foes.is_empty():
		game.done()

func _draw():
	if not game:
		return
	draw_rect(FIELD, Art.shade(game.theme, 4))
	for i in 50:
		draw_circle(Vector2((i * 173) % 960, 74 + (i * 97) % 420), 4, Art.shade(game.theme, 4).darkened(.13))
	for ring in 2:
		for i in ROAD.size() - 1:
			draw_line(ROAD[i], ROAD[i + 1], Art.INK if ring == 0 else Art.shade(game.theme, 5).lightened(.35), 50 if ring == 0 else 44)
			draw_circle(ROAD[i + 1], 25 if ring == 0 else 22, Art.INK if ring == 0 else Art.shade(game.theme, 5).lightened(.35))
	Art.figure(self, home.look, home.tint, hero, 44, game.clock)
	for i in PLACES.size():
		if i == chosen or not towers.has(i):
			draw_arc(PLACES[i], 26, 0, TAU, 30, Art.GOLD if i == chosen else Color(1, 1, 1, .6), 4)
		if towers.has(i):
			draw_circle(PLACES[i], 150 + 12 * towers[i].level, Color(1, 1, 1, .05))
			Art.figure(self, guard.look, guard.tint, PLACES[i] - Vector2(0, 10), 24 + 4 * towers[i].level, game.clock)
			for k in towers[i].level:
				Art.figure(self, "star", "gold", PLACES[i] + Vector2(-14 + 14 * k, 26), 7)
	for f in foes:
		Art.figure(self, foe.look, foe.tint, f.at, 20, game.clock, game.clock * 9)
		draw_rect(Rect2(f.at + Vector2(-20, -32), Vector2(40, 7)), Art.INK)
		draw_rect(Rect2(f.at + Vector2(-19, -31), Vector2(38 * f.hp / f.full, 5)), Art.TINT.red)
	for s in shots:
		Art.figure(self, game.hero.get("shot", {}).get("look", "bolt"), "gold", s.at, 8)
