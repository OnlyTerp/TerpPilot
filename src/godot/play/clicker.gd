extends "board.gd"
# Click, earn, buy something that earns for you.
@export var thing := {"name": "cookie", "look": "cookie", "tint": "skin"}
@export var money := "cookies"
## Each: name, look, tint, price, gives (click or auto), amount
@export var shop: Array[Dictionary]
@export var need := 500
## The thing itself gets bigger: name of a meter, or ""
@export var meter := ""
## A button to start afresh with everything counting double
@export var prestige := false
## Somebody who comes by, buys and pays: name, look, tint
@export var visitor := {}
## Houses, trees, ...: more and more of them stand there the further it goes, and each pays: name, look, tint
@export var town := {}
## What is hoarded lies there as a heap that gets higher: name, look, tint
@export var pile := {}
## Now and then this one floats by; a click on it earns a lot: name, look, tint, seconds
@export var bonus := {}
## New places to unlock, one with each badge: names of themes
@export var places: PackedStringArray
## What hatches from it, one with each badge: figures from looks.gd
@export var pets: PackedStringArray
@export var pet_tints: PackedStringArray
var home_place := ""
var bonus_at := Vector2.INF
var bonus_left := 0.0
var bonus_in := 0.0
var homes := 0
var doubled := 1
var since := 0.0
var guests := []
var open := {}
var have := 0.0
var all := 0.0
var each := 1.0
var auto := 0.0
var owned := []
var bounce := 0.0
var tapped_at := -9.0
var stage := 0
var bubbles := []
var notice_y := 396.0

func setup(index: int):
	hearts = false
	have = 0
	all = 0
	each = 1
	auto = 0
	doubled = 1
	since = 0
	guests.clear()
	open.clear()
	homes = 1
	bonus_left = 0
	bonus_in = minf(12, bonus.get("seconds", 12))
	bonus_at = Vector2.INF
	if places:
		home_place = game.theme if not home_place else home_place
		game.theme = home_place
	stage = 0
	owned = shop.map(func(_s): return 0)
	game.need = need * (index + 1)
	hero = Vector2(300, 300)

func hint() -> String:
	return "Click the %s, or Space   ·   %s" % [thing.name, "1 to %d buy" % shop.size() if shop.size() > 1 else "1 buys"]

func price(i: int) -> int:
	return ceili(int(shop[i].get("price", 10)) * pow(1.35, owned[i]))

func locked(i: int) -> bool:
	# The dear ones show themselves once enough was earned
	return owned[i] == 0 and unlockable(i) and all < int(shop[i].get("price", 10)) * .4

func unlockable(i: int) -> bool:
	return i > 1 or shop[i].get("locked", false)

func card(i: int) -> Rect2:
	var tall := minf(92, (420.0 if not prestige else 362.0) / shop.size() - 8)
	return Rect2(585, 76 + i * (tall + 8), 355, tall)

func gain(many: float):
	have += many
	all += many
	since += many
	game.got = mini(int(all), game.need)
	game.score = int(all)

func fresh_start() -> Rect2:
	return Rect2(585, 446, 355, 50)

func ripe() -> bool:
	return prestige and since >= need * .2

func tick(delta: float):
	if visitor:
		if floori((game.clock + 4) / 5) > floori((game.clock + 4 - delta) / 5):
			guests.append(0.0)
		for i in guests.size():
			var was: float = guests[i]
			guests[i] += delta / 4
			if was < .5 and guests[i] >= .5:
				gain(4 * each + auto)
				game.sound.play("take")
				game.fx.float_up("+%d" % int(4 * each + auto), Vector2(430, 400))
				game.tell("visitor", visitor.name)
		guests = guests.filter(func(g): return g < 1)
	if bonus:
		bonus_in -= delta
		if bonus_in <= 0:
			bonus_in = bonus.get("seconds", 30)
			bonus_left = 7.0
			game.toast("A %s! Quick, click it" % bonus.name)
			game.sound.play("open", 1.4)
			game.tell("bonus", bonus.name)
		if bonus_left > 0:
			bonus_left -= delta
			bonus_at = Vector2(60 + 62 * (7 - bonus_left), 230 + 60 * sin(bonus_left * 2))
			if game.clicked and game.mouse.distance_to(bonus_at) < 40:
				var gift := 10 * each + 10 * auto
				gain(gift)
				bonus_left = 0
				game.clicked = false
				game.sound.play("power")
				game.burst(bonus_at, bonus.tint, 30)
				game.fx.float_up("+%d" % int(gift), bonus_at)
				game.tell("caught", bonus.name)
		if bonus_left <= 0:
			bonus_at = Vector2.INF
	if town:
		var many := 1 + int(11 * minf(1, all / game.need))
		if many > homes:
			homes = many
			game.sound.play("open", 1.2)
			game.burst(home(homes - 1), town.tint, 14)
			game.tell("town", town.name)
		if floori(game.clock / 5) > floori((game.clock - delta) / 5):
			gain(homes)
			game.fx.float_up("+%d" % homes, home(homes >> 1))
	if ripe() and (game.clicked and fresh_start().has_point(game.mouse) or game.hit_key([KEY_0])):
		doubled *= 2
		have = 0
		since = 0
		auto = 0
		each = doubled
		owned.fill(0)
		game.sound.play("win")
		game.fx.flash(Color(Art.GOLD, .5))
		game.toast("Prestige! Everything counts %d times" % doubled)
		game.tell("prestige")
	bounce = maxf(0, bounce - delta * 5)
	gain(auto * delta)
	if auto and floori(game.clock) > floori(game.clock - delta):
		bubbles.append([hero + Vector2(dice.randf_range(-90, 90), -40), 1.0])
	for b in bubbles:
		b[0].y -= 60 * delta
		b[1] -= delta
	bubbles = bubbles.filter(func(b): return b[1] > 0)
	if game.clicked and game.mouse.distance_to(hero) < 140 or game.hit_key([KEY_SPACE, KEY_ENTER]):
		gain(each)
		bounce = 1
		game.sound.play("take", 1 + dice.randf() * .2)
		game.fx.float_up("+%d" % int(each), hero + Vector2(dice.randf_range(-70, 70), -80))
		game.burst(hero + Vector2(0, -20), thing.tint, 5)
		game.tell("click")
	for i in shop.size():
		if (game.clicked and card(i).has_point(game.mouse) or game.hit_key([KEY_1 + i])):
			if have >= price(i) and not locked(i):
				have -= price(i)
				owned[i] += 1
				if shop[i].get("gives", "auto") == "click":
					each += shop[i].get("amount", 1) * doubled
				else:
					auto += shop[i].get("amount", 1) * doubled
				game.sound.play("power")
				game.burst(card(i).get_center(), shop[i].tint, 14)
				game.tell("buy", shop[i].name)
			else:
				game.sound.play("bump")
	for i in shop.size():
		if unlockable(i) and not open.has(i) and not locked(i):
			open[i] = true
			game.toast("New: %s" % shop[i].name)
			game.sound.play("open")
			game.tell("unlock", shop[i].name)
	var next := int(5.0 * all / game.need)
	if next > stage:
		stage = next
		game.burst(Vector2(66 + 437 * next / 5.0, 446), "gold", 24)
		game.sound.play("open", 1.5)
		game.tell("grow", thing.name)
		if game.hero.get("look") != thing.look:
			game.tell("grow", game.hero.name)
		if pile:
			game.tell("pile", pile.name)
		if stage <= pets.size():
			game.burst(hero, "white", 30)
			game.toast("A little %s hatched!" % pets[stage - 1])
			game.tell("hatched", pets[stage - 1])
		if places and stage <= places.size():
			game.theme = places[stage - 1]
			game.toast("New place: %s" % game.theme)
			game.tell("newplace", game.theme)
	if all >= game.need:
		game.done()

func home(i: int) -> Vector2:
	return Vector2(178 + 31 * i, 414 - 9 * (i % 2))

func short(n: float) -> String:
	return str(int(n)) if n < 10000 else "%.1fk" % (n / 1000)

func _draw():
	if not game or owned.size() != shop.size():
		return
	var part := clampf(all / game.need, 0, 1)
	Art.plate(self, Rect2(20, 72, 545, 426), Color(Art.INK, .3), 20, 0)
	for i in 12:
		draw_colored_polygon(PackedVector2Array([hero, hero + Vector2.from_angle(i * TAU / 12 + game.clock * .2) * 205, hero + Vector2.from_angle(i * TAU / 12 + .22 + game.clock * .2) * 205]), Color(1, 1, .85, .1))
	Art.words(self, "%s %s" % [short(have), money], Vector2(20, 116), 36, Art.PAPER, 545, 9)
	Art.words(self, "%s a click     %s a second" % [short(each), short(auto)], Vector2(20, 142), 17, Art.PAPER, 545, 6)
	for i in shop.size():
		for k in mini(owned[i], 7):
			Art.figure(self, shop[i].look, shop[i].tint, hero + Vector2.from_angle(i * 1.1 + k * TAU / 7 + game.clock * .25) * (150 + 10 * (i % 2)), 17, game.clock + k)
	Art.figure(self, thing.look, thing.tint, hero, (66 + 34 * part) * (1 + .12 * sin(bounce * PI)), game.clock)
	if game.hero.get("look") != thing.look:
		Art.hero(self, game.hero, Vector2(118 + 14 * part, 392 - 34 * part), (30 + 42 * part) * (1 + .1 * sin(bounce * PI)), game.clock)
	if town:
		for i in homes:
			Art.figure(self, town.look, town.tint, home(i), 15 if i < homes - 1 else 18, game.clock)
		Art.words(self, "%s: %d" % [str(town.name).capitalize(), homes], Vector2(20, 166), 17, Art.GOLD, 545, 6)
	if pile:
		var put := 0
		for row in 7:
			for k in 13 - 2 * row:
				if put < int(4 + 45 * part):
					Art.figure(self, pile.look, pile.tint, Vector2(320 + 19 * (row + k), 430 - 15 * row), 12)
				put += 1
	for g in guests:
		var there: float = 1 - absf(2 * g - 1)
		Art.figure(self, visitor.look, visitor.tint, Vector2(545 - 115 * there, 418), 26, game.clock, game.clock * 12, -1.0 if g < .5 else 1.0)
	for i in mini(stage, pets.size()):
		Art.figure(self, pets[i], pet_tints[i], Vector2(208 + 62 * i, 416 - 8 * absf(sin(game.clock * 3 + i))), 24, game.clock)
	if bonus_at != Vector2.INF:
		draw_circle(bonus_at, 40 + 4 * sin(game.clock * 8), Color(1, .9, .4, .4))
		Art.figure(self, bonus.look, bonus.tint, bonus_at, 27, game.clock)
	if prestige:
		var can_: bool = ripe()
		Art.plate(self, fresh_start(), Color("8a4a9a") if can_ else Color("282e4d"), 14, 3, Art.GOLD if can_ else Color("3a4268"))
		Art.words(self, "0  Prestige: start afresh, all x%d" % (doubled * 2), fresh_start().position + Vector2(0, 32), 19, Art.PAPER if can_ else Color("8a93b8"), 355)
	for b in bubbles:
		Art.words(self, "+%s" % short(auto), b[0], 17, Color(Art.GOLD, b[1]), -1, 5)
	Art.plate(self, Rect2(70, 458, 445, 24), Color(Art.INK, .9), 12, 0)
	Art.plate(self, Rect2(74, 462, maxf(16, 437 * part), 16), Art.TINT.green, 8, 0)
	for i in 5:
		# A badge for every fifth of the way
		var spot := Vector2(74 + 437 * (i + 1) / 5.0 - 8, 446)
		Art.figure(self, "star", "gold" if stage > i else "ink", spot, 13 + (2 * sin(game.clock * 5 + i) if stage > i else 0.0), game.clock)
	Art.words(self, (meter + "  " if meter else "Goal  ") + "%s / %s" % [short(all), short(game.need)], Vector2(70, 477), 15, Art.PAPER, 445, 5)
	for i in shop.size():
		var r := card(i)
		var can: bool = have >= price(i) and not locked(i)
		Art.plate(self, r, Color("3c4a80") if can else Color("282e4d"), 14, 3, Art.GOLD if can else Color("3a4268"))
		if locked(i):
			Art.words(self, "Locked: earn %s" % short(int(shop[i].get("price", 10)) * .4), r.position + Vector2(30, r.size.y / 2 + 7), 18, Color("8a93b8"))
			continue
		Art.figure(self, shop[i].look, shop[i].tint, r.position + Vector2(44, r.size.y / 2), minf(28, r.size.y * .38), game.clock if can else 0.0)
		Art.words(self, "%d  %s" % [i + 1, shop[i].name], r.position + Vector2(86, r.size.y / 2 - 4), 19, Art.PAPER)
		Art.words(self, "+%s %s" % [short(shop[i].get("amount", 1)), "a click" if shop[i].get("gives", "auto") == "click" else "a second"], r.position + Vector2(86, r.size.y / 2 + 18), 15, Art.TINT.teal)
		Art.words(self, short(price(i)), r.position + Vector2(268, r.size.y / 2 + 8), 21, Art.GOLD if can else Color("8a93b8"))
		Art.words(self, "x%d" % owned[i], r.position + Vector2(318, r.size.y / 2 + 7), 16, Art.PAPER)
