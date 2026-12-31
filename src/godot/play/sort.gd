extends "board.gd"
# Things come along a conveyor belt. Each goes into its own box, or they are taken in the order of a recipe card.
## bins, recipe
@export var style := "bins"
## name, look, tint: what comes along
@export var goods: Array[Dictionary]
@export var bin := {"name": "box", "look": "box", "tint": "brown"}
@export var need := 10
const BELT := 208.0
const HAND := 330.0
var items := []
var next_in := .2
var made := 0
var card := []
var done_ := 0
var hot := -1.0             # H shows where the first one goes until then
var flying := []

func setup(_index: int):
	items.clear()
	flying.clear()
	next_in = .2
	made = 0
	done_ = 0
	hot = -1
	hero = Vector2(HAND, 330) if style == "recipe" else Vector2(76, 330)
	game.need = need
	new_card()

func hint() -> String:
	return "Space or a click takes what is in the golden frame" if style == "recipe" else "1 to %d or a click: into this one" % goods.size()

func counters() -> Array:
	return ["Order %d / %d" % [done_, card.size()]] if style == "recipe" else []

func new_card():
	card.clear()
	done_ = 0
	for i in 3 + mini(game.level, 3):
		card.append(dice.randi_range(0, goods.size() - 1))

func help():
	hot = game.clock + 4
	if style == "recipe":
		game.toast("Next: %s" % goods[card[done_]].name)

func box(i: int) -> Rect2:
	var wide := 700.0 / goods.size()
	return Rect2(200 + wide * i, 330, wide - 18, 150)

func pace_() -> float:
	return (105 + 12 * game.level) * game.pace

func framed():
	for item in items:
		if absf(item.x - HAND) < 40:
			return item
	return null

func tick(delta: float):
	next_in -= delta * game.pace
	if next_in <= 0:
		next_in = 1.5 if style == "recipe" else 2.3
		made += 1
		# What is wanted next comes often enough
		items.append({"x": 1000.0, "kind": card[done_] if style == "recipe" and made % 2 else dice.randi_range(0, goods.size() - 1)})
	for item in items:
		item.x -= pace_() * delta
	for f in flying:
		f.t += delta * 3
	flying = flying.filter(func(f): return f.t < 1)
	if items and items[0].x < (-30.0 if style == "recipe" else 130.0):
		var gone: Dictionary = items.pop_front()
		if style == "bins":
			game.hurt("missed %s" % goods[gone.kind].name)
			if game.state != "play":
				return
	if style == "recipe":
		if game.hit_key([KEY_SPACE, KEY_ENTER]) or game.clicked:
			var item = framed()
			if item:
				take(item)
		return
	for i in goods.size():
		if items and (game.hit_key([KEY_1 + i]) or game.clicked and box(i).has_point(game.mouse)):
			var item: Dictionary = items.pop_front()
			flying.append({"from": Vector2(item.x, BELT), "to": box(i).get_center(), "kind": item.kind, "t": 0.0})
			if item.kind == i:
				right(item.kind, box(i).get_center())
			else:
				game.tell("wrong", goods[item.kind].name)
				game.hurt("wrong %s" % bin.name)
			return

func take(item: Dictionary):
	items.erase(item)
	if item.kind != card[done_]:
		game.tell("wrong", goods[item.kind].name)
		game.hurt("wrong order")
		return
	flying.append({"from": Vector2(item.x, BELT), "to": Vector2(520, 420), "kind": item.kind, "t": 0.0})
	done_ += 1
	right(item.kind, Vector2(520, 400))
	if done_ >= card.size() and game.state == "play" and game.got < game.need:
		game.add(5, Vector2(520, 380))
		game.sound.play("power")
		game.toast("Order done!")
		game.tell("order")
		new_card()

func right(kind: int, at_: Vector2):
	game.take(goods[kind].name, 1, at_)
	if game.got >= game.need:
		game.tell("solved")
		game.done()

func _draw():
	if not game or goods.is_empty():
		return
	Art.plate(self, Rect2(-20, BELT + 22, 1000, 42), Color("4a5070"), 8, 4)
	for i in 26:
		var x := fposmod(i * 40.0 - game.clock * pace_(), 1040) - 40
		draw_line(Vector2(x, BELT + 28), Vector2(x + 12, BELT + 58), Color("6b7192"), 5)
	for i in 9:
		draw_circle(Vector2(60 + 105 * i, BELT + 66), 9, Art.INK)
	if style == "bins":
		for i in goods.size():
			var r := box(i)
			var mine: bool = hot > game.clock and items and items[0].kind == i
			Art.plate(self, r, Art.paint(goods[i].tint).darkened(.12), 14, 5, Art.GOLD if mine else Art.INK)
			Art.figure(self, bin.look, bin.tint, r.get_center() + Vector2(0, 26), 36, game.clock)
			Art.figure(self, goods[i].look, goods[i].tint, r.get_center() - Vector2(0, 26), 21, game.clock)
			Art.words(self, "%d  %s" % [i + 1, goods[i].name], r.position + Vector2(0, 142), 16, Art.PAPER, r.size.x, 6)
	else:
		Art.plate(self, Rect2(HAND - 38, BELT - 40, 76, 76), Color(1, .9, .4, .22), 12, 4, Art.GOLD)
		Art.plate(self, Rect2(690, 296, 240, 194), Color("fff6e4"), 12, 4)
		Art.words(self, "Recipe", Vector2(690, 326), 20, Art.INK, 240)
		for i in card.size():
			var p := Vector2(735 + 74 * (i % 3), 366 + 72 * floori(i / 3.0))
			if i == done_:
				draw_circle(p, 31, Art.GOLD)
			Art.figure(self, goods[card[i]].look, goods[card[i]].tint, p, 21, game.clock)
			if i < done_:
				draw_line(p + Vector2(-14, 2), p + Vector2(-3, 14), Art.TINT.green, 7)
				draw_line(p + Vector2(-3, 14), p + Vector2(18, -14), Art.TINT.green, 7)
		Art.plate(self, Rect2(430, 462, 180, 16), Color("fdf9f0"), 8, 3)
		for i in done_:
			Art.figure(self, goods[card[i]].look, goods[card[i]].tint, Vector2(520, 446 - 24 * i), 21, game.clock)
	for i in items.size():
		var bob := 3 * sin(game.clock * 7 + i)
		if i == 0 and style == "bins":
			draw_circle(Vector2(items[i].x, BELT - 4), 33, Color(1, .9, .4, .45))
		Art.figure(self, goods[items[i].kind].look, goods[items[i].kind].tint, Vector2(items[i].x, BELT - 4 + bob), 24, game.clock)
	for f in flying:
		Art.figure(self, goods[f.kind].look, goods[f.kind].tint, f.from.lerp(f.to, f.t) - Vector2(0, 60 * sin(f.t * PI)), 22, game.clock)
	player(34)
