extends "board.gd"
# Wait for the bite, hook it, then tap while the marker is in the green to reel it in.
@export var fish := {"name": "fish", "look": "fish", "tint": "orange"}
@export var need := 4
@export var taps := 5
var mood := "wait"
var time := 0.0
var mark := 0.0
var pulled := 0
var bob := Vector2(560, 330)
var swimmers := []

func setup(_index: int):
	game.need = need
	swimmers.clear()
	for i in 6:
		swimmers.append([dice.randf() * 960, 370 + 20 * i, dice.randf_range(30, 70) * (1 if i % 2 else -1)])
	cast()

func cast():
	mood = "wait"
	time = dice.randf_range(1.4, 3.4)
	pulled = 0

func hint() -> String:
	return {"wait": "Wait for the bite...", "bite": "Space! Now!", "reel": "Space whenever the marker is in the green"}[mood]

func green() -> bool:
	return absf(sin(mark)) < .34

func tick(delta: float):
	time -= delta
	for s in swimmers:
		s[0] = fposmod(s[0] + s[2] * delta + 40, 1040) - 40
	var press: bool = game.hit_key([KEY_SPACE, KEY_ENTER]) or game.clicked
	match mood:
		"wait":
			if press:
				game.toast("Too early")
				game.sound.play("bump")
				cast()
			elif time <= 0:
				mood = "bite"
				time = 1.1
				game.sound.play("open", 1.6)
				game.tell("bite")
		"bite":
			if press:
				mood = "reel"
				mark = 1.2
				game.sound.play("jump")
				game.tell("hook")
			elif time <= 0:
				game.hurt("one that got away")
				if game.state == "play":
					cast()
		"reel":
			mark += delta * (3.4 + .25 * game.got) * game.pace
			if press:
				if green():
					pulled += 1
					game.sound.play("tick", 1 + pulled * .1)
					game.tell("reel")
					if pulled >= taps:
						game.take(fish.name, 1, Vector2(420, 260))
						if game.got >= game.need:
							game.done()
						else:
							cast()
				else:
					game.shake(4)
					if game.hurt("line that broke") and game.state == "play":
						cast()

func _draw():
	if not game:
		return
	draw_rect(Rect2(0, 320, 960, 190), Color("3f9fd0"))
	for i in 24:
		draw_line(Vector2(i * 42 + 6 * sin(game.clock * 2 + i), 320 + (i % 5) * 34), Vector2(i * 42 + 18 + 6 * sin(game.clock * 2 + i), 320 + (i % 5) * 34), Color("8fd6f5"), 3)
	for s in swimmers:
		Art.figure(self, fish.look, fish.tint, Vector2(s[0], s[1]), 13, game.clock, 0, signf(s[2]))
	Art.plate(self, Rect2(-20, 300, 390, 30), Art.TINT.brown, 8, 3)
	for x in [60, 210, 340]:
		Art.plate(self, Rect2(x, 326, 20, 90), Art.TINT.brown.darkened(.2), 5, 3)
	hero = Vector2(290, 262)
	player(36)
	var dip := 16.0 * absf(sin(game.clock * 14)) if mood == "bite" else 3 * sin(game.clock * 2)
	var end := bob + Vector2(0, dip) if mood != "reel" else bob.lerp(Vector2(400, 300), float(pulled) / taps) + Vector2(5 * sin(game.clock * 20), 0)
	draw_line(Vector2(314, 262), Vector2(410, 170), Art.INK, 7)
	draw_line(Vector2(314, 262), Vector2(410, 170), Art.TINT.brown, 4)
	draw_line(Vector2(410, 170), end, Color(1, 1, 1, .8), 2)
	if mood == "reel":
		Art.figure(self, fish.look, fish.tint, end + Vector2(0, 12), 24, game.clock, 0, -1)
		Art.plate(self, Rect2(560, 110, 330, 40), Color(Art.INK, .92), 20, 3)
		draw_rect(Rect2(725 - 155 * .34, 116, 310 * .34, 28), Art.TINT.green)
		draw_rect(Rect2(721 + 155 * sin(mark), 104, 8, 52), Art.GOLD)
		for i in taps:
			draw_circle(Vector2(600 + 28 * i, 172), 9, Art.TINT.green if i < pulled else Color(Art.INK, .7))
	else:
		draw_circle(end, 11, Art.INK)
		draw_circle(end, 8, Art.TINT.red)
	if mood == "bite":
		Art.words(self, "!", end - Vector2(9, 26), 54, Art.TINT.red, -1, 10)
