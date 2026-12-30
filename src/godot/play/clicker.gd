extends "board.gd"
# Click, earn, buy something that earns for you.
@export var thing := {"name": "cookie", "look": "cookie", "tint": "skin"}
@export var money := "cookies"
## Each: name, look, tint, price, gives (click or auto), amount
@export var shop: Array[Dictionary]
@export var need := 500
## The thing itself gets bigger: name of a meter, or ""
@export var meter := ""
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
	stage = 0
	owned = shop.map(func(_s): return 0)
	game.need = need * (index + 1)
	hero = Vector2(300, 300)

func hint() -> String:
	return "Click the %s, or Space   ·   %s" % [thing.name, "1 to %d buy" % shop.size() if shop.size() > 1 else "1 buys"]

func price(i: int) -> int:
	return ceili(int(shop[i].get("price", 10)) * pow(1.35, owned[i]))

func card(i: int) -> Rect2:
	var tall := minf(92, 420.0 / shop.size() - 8)
	return Rect2(585, 76 + i * (tall + 8), 355, tall)

func gain(many: float):
	have += many
	all += many
	game.got = mini(int(all), game.need)
	game.score = int(all)

func tick(delta: float):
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
		game.sound.play("tick", 1 + dice.randf() * .3)
		game.fx.float_up("+%d" % int(each), hero + Vector2(dice.randf_range(-70, 70), -80))
		game.burst(hero + Vector2(0, -20), thing.tint, 5)
		game.tell("click")
	for i in shop.size():
		if (game.clicked and card(i).has_point(game.mouse) or game.hit_key([KEY_1 + i])):
			if have >= price(i):
				have -= price(i)
				owned[i] += 1
				if shop[i].get("gives", "auto") == "click":
					each += shop[i].get("amount", 1)
				else:
					auto += shop[i].get("amount", 1)
				game.sound.play("power")
				game.burst(card(i).get_center(), shop[i].tint, 14)
				game.tell("buy", shop[i].name)
			else:
				game.sound.play("bump")
	var next := int(5.0 * all / game.need)
	if next > stage:
		stage = next
		game.tell("grow")
	if all >= game.need:
		game.done()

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
		Art.figure(self, game.hero.get("look", "person"), game.hero.get("tint", "teal"), Vector2(118 + 14 * part, 392 - 34 * part), (30 + 42 * part) * (1 + .1 * sin(bounce * PI)), game.clock)
	for b in bubbles:
		Art.words(self, "+%s" % short(auto), b[0], 17, Color(Art.GOLD, b[1]), -1, 5)
	Art.plate(self, Rect2(70, 458, 445, 24), Color(Art.INK, .9), 12, 0)
	Art.plate(self, Rect2(74, 462, maxf(16, 437 * part), 16), Art.TINT.green, 8, 0)
	Art.words(self, (meter + "  " if meter else "Goal  ") + "%s / %s" % [short(all), short(game.need)], Vector2(70, 477), 15, Art.PAPER, 445, 5)
	for i in shop.size():
		var r := card(i)
		var can: bool = have >= price(i)
		Art.plate(self, r, Color("3c4a80") if can else Color("282e4d"), 14, 3, Art.GOLD if can else Color("3a4268"))
		Art.figure(self, shop[i].look, shop[i].tint, r.position + Vector2(44, r.size.y / 2), minf(28, r.size.y * .38), game.clock if can else 0.0)
		Art.words(self, "%d  %s" % [i + 1, shop[i].name], r.position + Vector2(86, r.size.y / 2 - 4), 19, Art.PAPER)
		Art.words(self, "+%s %s" % [short(shop[i].get("amount", 1)), "a click" if shop[i].get("gives", "auto") == "click" else "a second"], r.position + Vector2(86, r.size.y / 2 + 18), 15, Art.TINT.teal)
		Art.words(self, short(price(i)), r.position + Vector2(268, r.size.y / 2 + 8), 21, Art.GOLD if can else Color("8a93b8"))
		Art.words(self, "x%d" % owned[i], r.position + Vector2(318, r.size.y / 2 + 7), 16, Art.PAPER)
