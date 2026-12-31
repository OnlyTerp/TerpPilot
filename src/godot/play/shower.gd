extends "board.gd"
# Things come towards the hero: catch the good ones, dodge or shoot the others.
## down: they fall. up: the hero slides down and they come from below. left: they come from the right
@export var way := "down"
## Each: role (good, bad, power), name, look, tint, points, beaten, power, health, weave
@export var kinds: Array[Dictionary]
@export var shooting := false
@export var free := false
@export var every := .75
@export var speed := 190.0
@export var need := 10
## It comes at the end of every level, not only of the last
@export var boss_each := false
## So many waves in each level, each faster and denser than the one before; 0 is one long stream
@export var waves := 0
var wave := 0
var calm := 0.0
## A formation that marches instead of single ones
@export var rows := 0
@export var boss := {}
@export var grows := false
## Stands at the bottom and must not be hit: name, look, tint
@export var guard := {}
var items := []
var shots := []
var next_in := 0.0
var ready_in := 0.0
var made := 0
var march := 1.0
var chief := {}
var beaten := 0

func setup(index: int):
	items.clear()
	shots.clear()
	made = 0
	beaten = 0
	next_in = .5
	wave = 0
	calm = 0
	march = 1
	chief = {}
	hero = Vector2(480, 456) if way == "down" else Vector2(480, 120) if way == "up" else Vector2(120, 290)
	game.need = need if game.goal.get("kind") != "survive" else 0
	if rows:
		var bad: Array = kinds.filter(func(k): return k.role == "bad")
		for row in rows:
			for i in 8:
				items.append(_item(bad[row % bad.size()], Vector2(150 + 82 * i, 100 + 48 * row)))
		game.need = rows * 8
	if boss and (boss_each or index == game.level_count - 1):
		chief = {"hp": int(boss.get("health", 12)), "age": 0.0, "at": Vector2(480, 130) if way != "left" else Vector2(840, 280), "wait": 1.5, "here": false, "gone": false}

func hint() -> String:
	var move := "Arrows move" if free or way == "left" else "Left / Right move"
	return move + ("   ·   Space %s" % game.hero.get("shot", {}).get("name", "shoot") if shooting else "")

func counters() -> Array:
	var out := ["Wave %d / %d" % [clampi(wave, 1, waves), waves]] if waves else []
	return out + (["%s %d" % [boss.name, maxi(0, chief.hp)]] if chief and chief.here and not chief.gone else [])

func _item(kind: Dictionary, at: Vector2) -> Dictionary:
	return {"kind": kind, "at": at, "from": at, "age": 0.0, "hp": int(kind.get("health", 1)), "size": 19.0 * kind.get("size", 1.0), "wait": dice.randf_range(1.5, 4)}

func heading() -> Vector2:
	return {"down": Vector2.DOWN, "up": Vector2.UP, "left": Vector2.LEFT}[way]

func spawn():
	var good: Array = kinds.filter(func(k): return k.role == "good")
	var bad: Array = kinds.filter(func(k): return k.role == "bad")
	var extra: Array = kinds.filter(func(k): return k.role == "power")
	made += 1
	var pool: Array = extra if extra and made % 9 == 0 else good if good and (bad.is_empty() or made % 5 in [1, 3]) else bad
	if pool.is_empty():
		pool = kinds
	var kind: Dictionary = pool[made % pool.size()]
	var at := Vector2(dice.randf_range(50, 910), 50 if way == "down" else 530) if way != "left" else Vector2(990, dice.randf_range(95, 470))
	if kind.role == "bad" and made % 4 == 0 and not guard:            # now and then right at the hero, so that standing still is no plan
		at = Vector2(hero.x, at.y) if way != "left" else Vector2(at.x, hero.y)
	items.append(_item(kind, at))

func tick(delta: float):
	walk(delta, 330, free or way == "left")
	ready_in = maxf(0, ready_in - delta)
	if shooting and ready_in <= 0 and (game.down([KEY_SPACE, KEY_F, "click"]) or game.hit_key([KEY_SPACE, KEY_F])):
		ready_in = .26
		for turn in [-.22, 0.0, .22] if game.boost("triple") else [0.0]:
			shots.append({"at": hero - heading() * 24, "v": -heading().rotated(turn) * 560, "mine": true})
		game.sound.play("shoot")
		game.tell("fire")
	if rows:
		_march(delta)
	elif not (chief and chief.here):
		if waves and game.need and mini(waves, 1 + game.got * waves / game.need) > wave:
			wave += 1
			calm = 1.0 if wave > 1 else 0.0
			game.toast("Wave %d" % wave)
			game.sound.play("open", 1.2)
			game.tell("wave")
		calm = maxf(0, calm - delta)
		next_in -= delta * game.pace * (0.0 if calm > 0 else 1.0 + .06 * wave)
		if next_in <= 0:
			next_in = every
			spawn()
	for item in items:
		item.age += delta
		if not rows:
			item.at += heading() * speed * game.pace * item.kind.get("pace", 1.0) * delta
			if item.kind.get("weave"):
				var side := heading().orthogonal()
				item.at += side * cos(item.age * 3) * 110 * delta
	for shot in shots:
		shot.at += shot.v * delta
	_meet()
	if game.state != "play":
		return
	if chief:
		_boss(delta)
	items = items.filter(func(i): return i.hp > 0 and Rect2(-80, -20, 1160, 620).has_point(i.at))
	shots = shots.filter(func(s): return Rect2(-40, 40, 1040, 500).has_point(s.at) and not s.get("spent"))
	if game.goal.get("kind") != "survive" and game.got >= game.need:
		if chief and not chief.gone:
			if not chief.here:
				chief.here = true
				items.clear()
				game.toast("%s!" % str(boss.name).capitalize())
				game.tell("boss", boss.name)
		else:
			game.done()

func _meet():
	for item in items:
		if item.hp <= 0:
			continue
		var kind: Dictionary = item.kind
		if kind.role != "good" and kind.get("beaten", "shot" if shooting and kind.role == "bad" else "") == "shot":
			for shot in shots:
				if shot.mine and not shot.get("spent") and shot.at.distance_to(item.at) < item.size + 9:
					shot.spent = true
					item.hp -= 1
					if item.hp <= 0:
						beaten += 1
						if rows or game.goal.get("kind") == "beat":
							game.got += 1
						game.beat(kind.name, int(kind.get("points", 1)), item.at, kind.tint)
						break
					game.sound.play("bump")
		if guard and kind.role == "bad" and item.at.y > 440 and absf(item.at.x - 480) < 48:
			item.hp = 0
			game.burst(item.at, guard.tint, 14)
			game.tell("hit", guard.name)
			if game.hurt("hit on the %s" % guard.name) and game.state != "play":
				return
			continue
		var reach: float = item.size + size() * .66
		if item.hp > 0 and item.at.distance_to(hero) < reach:
			if kind.role == "good":
				item.hp = 0
				game.take(kind.name, int(kind.get("points", 1)), item.at, game.goal.get("kind") in ["collect", "score", "reach"])
			elif kind.role == "power":
				item.hp = 0
				power(kind.power)
			elif game.hurt(kind.name):
				item.hp = 0
				if game.state != "play":
					return
	for shot in shots:
		if not shot.mine and shot.at.distance_to(hero) < size() + 3:
			shot.spent = true
			game.hurt(shot.who)
			if game.state != "play":
				return

func size() -> float:
	return 22.0 * (1 + minf(.9, .05 * game.got) if grows else 1.0)

func _march(delta: float):
	var pace: float = (26 + 5 * beaten) * game.pace
	var turn := false
	for item in items:
		item.at.x += march * pace * delta
		if item.at.x < 40 or item.at.x > 920:
			turn = true
		item.wait -= delta
		if item.wait <= 0:
			item.wait = dice.randf_range(3.5, 9)
			shots.append({"at": item.at + Vector2(0, 20), "v": Vector2(0, 210), "mine": false, "who": item.kind.name})
	if turn:
		march = -march
		for item in items:
			item.at.x = clampf(item.at.x, 41, 919)
			item.at.y += 13
			if item.at.y > 420:
				game.lose(item.kind.name)
				return

func _boss(delta: float):
	if not chief.here or chief.gone:
		return
	chief.age += delta
	var angry: bool = chief.hp * 2 <= int(boss.get("health", 12))
	var swing := sin(chief.age * (1.5 if angry else .9)) * (320 if way != "left" else 150)
	chief.at = Vector2(480 + swing, 135) if way == "down" else Vector2(480 + swing, 440) if way == "up" else Vector2(850, 285 + swing)
	chief.wait -= delta
	if chief.wait <= 0:
		chief.wait = 1.0 if angry else 1.6
		if angry and not chief.get("told"):
			chief.told = true
			game.toast("It is angry now!")
			game.tell("angry", boss.name)
		for turn in [-.5, -.25, 0.0, .25, .5] if angry else [-.3, 0.0, .3]:
			shots.append({"at": chief.at, "v": chief.at.direction_to(hero).rotated(turn) * 210, "mine": false, "who": boss.name})
		game.tell("shoot", boss.name)
	for shot in shots:
		if shot.mine and not shot.get("spent") and shot.at.distance_to(chief.at) < 52:
			shot.spent = true
			chief.hp -= 1
			game.sound.play("bump")
			game.burst(shot.at, boss.tint, 5)
			if chief.hp <= 0:
				chief.gone = true
				game.beat(boss.name, 25, chief.at, boss.tint)
				return
	if chief.at.distance_to(hero) < 60:
		game.hurt(boss.name)

func _draw():
	if not game:
		return
	ground()
	for i in 26:
		var p := Vector2((i * 197) % 960, 64 + fposmod(i * 83 + game.clock * 150 * (.5 + (i % 3) * .3) * (1 if way == "down" else -1), 440)) if way != "left" else Vector2(960 - fposmod(i * 131 + game.clock * 220 * (.5 + (i % 3) * .3), 960), 74 + (i * 97) % 420)
		draw_line(p, p - heading() * 16, Color(1, 1, 1, .22), 3)
	if guard:
		Art.figure(self, guard.look, guard.tint, Vector2(480, 462), 34, game.clock)
	for item in items:
		Art.figure(self, item.kind.look, item.kind.tint, item.at, item.size, game.clock + item.age, 0, -1.0 if way == "left" else 1.0, item.age * 1.4 if item.kind.look in ["rock", "saw", "ball"] else 0.0)
	for shot in shots:
		var look: String = game.hero.get("shot", {}).get("look", "bolt") if shot.mine else "ball"
		Art.figure(self, look, game.hero.get("shot", {}).get("tint", "gold") if shot.mine else "red", shot.at, 9, game.clock)
	if chief and chief.here and not chief.gone:
		Art.figure(self, boss.look, boss.tint, chief.at, 54, game.clock, 0, -1)
		draw_rect(Rect2(chief.at + Vector2(-50, -76), Vector2(100, 11)), Art.INK)
		draw_rect(Rect2(chief.at + Vector2(-48, -74), Vector2(96.0 * chief.hp / int(boss.get("health", 12)), 7)), Art.TINT.red)
	player(size() * 1.15, clampf(game.stick().x * .16, -.2, .2) if way != "left" else game.stick().y * .2)
