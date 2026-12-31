extends "board.gd"
# Plant, water, wait, pick, sell, and buy a better field.
@export var crop := {"name": "carrot", "look": "carrot", "tint": "orange"}
@export var need := 30
@export var grow_in := 5.0
## Comes for the crop. It flies off when the hero is near
@export var pest := {}
## With a market stall the harvest is carried there: name, look, tint
@export var stall := {}
var carried := 0
const STALL := Vector2(868, 150)
var beds := []
var gold := 0
var watering := false
var faster := 0
var thief := {}
var thief_in := 6.0
const SHOP := Rect2(790, 400, 150, 92)

func setup(_index: int):
	hearts = false
	beds.clear()
	for i in 12:
		beds.append({"at": Vector2(210 + 150 * (i % 4), 180 + 112 * (i >> 2)), "age": -1.0, "wet": false})
	gold = 0
	carried = 0
	thief = {}
	thief_in = 6
	faster = 0
	hero = Vector2(480, 460)
	game.need = need

func hint() -> String:
	return "Arrows walk   ·   Space plants, waters and picks   ·   B buys sunshine (%d)" % price()

func price() -> int:
	return 6 + 5 * faster

func counters() -> Array:
	return ["Gold %d" % gold] + (["Carried %d" % carried] if stall else [])

func ripe(bed: Dictionary) -> bool:
	return bed.age >= grow_in

func near():
	var best = null
	for bed in beds:
		if bed.at.distance_to(hero) < 66 and (best == null or bed.at.distance_to(hero) < best.at.distance_to(hero)):
			best = bed
	return best

func tick(delta: float):
	walk(delta, 300, true)
	for bed in beds:
		if bed.age >= 0 and bed.age < grow_in:
			var was: float = bed.age
			bed.age = minf(grow_in, bed.age + delta * (1 + .5 * faster) * (1.8 if bed.wet else 1.0))
			if bed.age >= grow_in and was < grow_in:
				game.tell("ripe", crop.name)
	if pest:
		steal(delta)
	if game.hit_key([KEY_B, KEY_E]) or game.clicked and SHOP.has_point(game.mouse):
		if gold >= price():
			gold -= price()
			faster += 1
			game.sound.play("power")
			game.toast("Everything grows faster")
			game.tell("buy", "sunshine")
		else:
			game.sound.play("bump")
	if not game.hit_key([KEY_SPACE, KEY_ENTER]):
		return
	if stall and hero.distance_to(STALL) < 80:
		if carried:
			for i in carried:
				gold += 2
				game.take(crop.name, 2, STALL)
			game.tell("sell", stall.name)
			carried = 0
			if game.got >= game.need:
				game.done()
		else:
			game.toast("Nothing to sell yet")
		return
	var bed = near()
	if bed == null:
		return
	if bed.age < 0:
		bed.age = 0
		bed.wet = false
		game.sound.play("tick")
		game.tell("plant", crop.name)
	elif ripe(bed):
		bed.age = -1
		if stall:
			carried += 1
			game.sound.play("tick", 1.4)
			game.burst(bed.at, crop.tint, 10)
			game.tell("pick", crop.name)
			return
		gold += 2
		game.take(crop.name, 2, bed.at)
		if game.got >= game.need:
			game.done()
	elif not bed.wet:
		bed.wet = true
		game.sound.play("take", .7)
		game.burst(bed.at, "sky", 10)
		game.tell("water")

func steal(delta: float):
	if thief.is_empty():
		thief_in -= delta
		var full := beds.filter(func(b): return b.age > 1)
		if thief_in <= 0 and full:
			thief = {"at": Vector2(980, 90), "bed": full[dice.randi_range(0, full.size() - 1)], "eats": 0.0, "off": false}
		return
	var to: Vector2 = Vector2(-60, 60) if thief.off else thief.bed.at - Vector2(0, 24)
	thief.at = thief.at.move_toward(to, (330 if thief.off else 120) * delta)
	if thief.off:
		if thief.at.x < -40:
			thief = {}
			thief_in = 5
	elif hero.distance_to(thief.at) < 95:
		thief.off = true
		game.add(1, thief.at)
		game.sound.play("beat")
		game.burst(thief.at, pest.tint, 10)
		game.tell("scare", pest.name)
	elif thief.at == to:
		thief.eats += delta
		if thief.eats > 2.5:
			thief.bed.age = -1.0
			thief.off = true
			game.sound.play("hurt")
			game.toast("The %s ate one!" % pest.name)
			game.tell("eaten", pest.name)

func _draw():
	if not game:
		return
	draw_rect(FIELD, Art.shade(game.theme, 4))
	for i in 50:
		draw_circle(Vector2((i * 173) % 960, 74 + (i * 97) % 420), 4, Art.shade(game.theme, 4).darkened(.13))
	var mine = near()
	for bed in beds:
		Art.plate(self, Rect2(bed.at - Vector2(56, 38), Vector2(112, 76)), Color("6d4430") if bed.wet else Color("95633f"), 12, 4, Art.GOLD if bed == mine else Art.INK)
		for i in 3:
			draw_line(bed.at + Vector2(-42, -18 + 18 * i), bed.at + Vector2(42, -18 + 18 * i), Color(0, 0, 0, .14), 4)
		if bed.age >= 0:
			var part: float = bed.age / grow_in
			for i in 3:
				var p: Vector2 = bed.at + Vector2(-32 + 32 * i, 4)
				if ripe(bed):
					Art.figure(self, crop.look, crop.tint, p - Vector2(0, 4 + 3 * sin(game.clock * 4 + i)), 17, game.clock)
				else:
					Art.figure(self, "plant", "green", p, 6 + 9 * part)
	if stall:
		Art.figure(self, stall.look, stall.tint, STALL, 42, game.clock)
		Art.words(self, stall.name, STALL + Vector2(-70, 62), 17, Art.PAPER, 140, 6)
		for i in mini(carried, 6):
			Art.figure(self, crop.look, crop.tint, hero + Vector2(-24 + 10 * i, -40), 9, game.clock)
	if thief:
		Art.figure(self, pest.look, pest.tint, thief.at, 22, game.clock, 0, 1.0 if not thief.off else -1.0)
	Art.plate(self, SHOP, Color("34406e"), 14, 3, Art.GOLD if gold >= price() else Art.INK)
	Art.figure(self, "sunflower", "gold", SHOP.position + Vector2(38, 46), 26, game.clock)
	Art.words(self, "B  %d" % price(), SHOP.position + Vector2(78, 54), 22, Art.GOLD)
	player(27)
