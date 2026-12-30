extends "board.gd"
# Notes come down four lanes. Hit the key when they reach the line.
@export var need := 24
@export var looks: PackedStringArray = ["star", "heart", "music", "gem"]
@export var tints: PackedStringArray = ["gold", "red", "purple", "sky"]
const KEYS := [[KEY_LEFT, KEY_D, KEY_1], [KEY_DOWN, KEY_F, KEY_2], [KEY_UP, KEY_J, KEY_3], [KEY_RIGHT, KEY_K, KEY_4]]
const NAMES := ["Left", "Down", "Up", "Right"]
const LINE := 430.0
var notes := []
var next_in := 0.0
var glow := [0.0, 0.0, 0.0, 0.0]
var row := 0

func setup(_index: int):
	notes.clear()
	next_in = .8
	row = 0
	game.need = need

func hint() -> String:
	return "The four arrow keys, when a note is on the line"

func lane(i: int) -> float:
	return 300.0 + 120 * i

func tick(delta: float):
	next_in -= delta * game.pace
	if next_in <= 0:
		next_in = [.5, .5, .75, .5, .25][notes.size() % 5] + .12
		notes.append({"lane": dice.randi_range(0, 3), "y": 60.0, "hit": false})
	for i in 4:
		glow[i] = maxf(0, glow[i] - delta * 4)
	for n in notes:
		n.y += 230 * game.pace * delta
	for i in 4:
		if not game.hit_key(KEYS[i]):
			continue
		glow[i] = 1.0
		var close: Array = notes.filter(func(n): return n.lane == i and absf(n.y - LINE) < 46)
		if close:
			var n: Dictionary = close[0]
			notes.erase(n)
			row += 1
			var well := absf(n.y - LINE) < 18
			game.take("note", 2 if well else 1, Vector2(lane(i), LINE))
			if well:
				game.tell("perfect")
			if game.got >= game.need:
				game.done()
				return
		else:
			row = 0
			game.sound.play("bump")
	for n in notes:
		if n.y > LINE + 50:
			n.y = 999
			row = 0
			if game.hurt("missed note") and game.state != "play":
				return
	notes = notes.filter(func(n): return n.y < 900)

func counters() -> Array:
	return ["Row %d" % row]

func _draw():
	if not game:
		return
	Art.plate(self, Rect2(232, 56, 496, 460), Color(Art.INK, .88), 18, 0)
	for i in 4:
		draw_rect(Rect2(lane(i) - 54, 64, 108, 440), Color(Art.paint(tints[i]), .1 + .3 * glow[i]))
		draw_circle(Vector2(lane(i), LINE), 38, Color(Art.paint(tints[i]), .35 + .5 * glow[i]))
		draw_arc(Vector2(lane(i), LINE), 38, 0, TAU, 40, Art.PAPER, 4)
		Art.words(self, NAMES[i], Vector2(lane(i) - 54, 494), 16, Art.PAPER, 108)
	for n in notes:
		Art.figure(self, looks[n.lane], tints[n.lane], Vector2(lane(n.lane), n.y), 27, game.clock)
	Art.figure(self, game.hero.get("look", "cat"), game.hero.get("tint", "teal"), Vector2(120, 380 + 10 * absf(sin(game.clock * 6))), 62, game.clock, game.clock * 9)
	Art.figure(self, game.hero.get("look", "cat"), game.hero.get("tint", "teal"), Vector2(840, 380 + 10 * absf(cos(game.clock * 6))), 62, game.clock, game.clock * 9, -1)
