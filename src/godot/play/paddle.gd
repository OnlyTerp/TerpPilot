extends "board.gd"
# A ball and a paddle: break the bricks, beat the other side, or keep the ball in the air.
## bricks, rival, juggle
@export var style := "bricks"
@export var rows := 4
@export var need := 5
@export var speed := 300.0
@export var powers: PackedStringArray
## A halo of light around the ball
@export var ball_glows := false
@export var ball_name := "ball"
@export var ball_look := "ball"
@export var ball_tint := "gold"
@export var brick_look := ""
## What falls out of some bricks
@export var gift := {}
var ball := Vector2.ZERO
var v := Vector2.ZERO
var bricks := []
var falling := []
var rival := 480.0
var stuck := true
var wide := 0.0
var turns := 0.0
@export var pastel := false
## The paddle is a striped pool float
@export var floats := false
const COLORS := ["red", "orange", "yellow", "green", "teal", "blue", "purple", "pink"]

func setup(index: int):
	hero = Vector2(480, 470)
	bricks.clear()
	falling.clear()
	rival = 480
	wide = 0
	if style == "bricks":
		for row in mini(7, rows + index):
			for i in 10:
				if (i + row * 2 + index) % 7 or index == 0:
					bricks.append({"box": Rect2(43 + 88 * i, 84 + 30 * row, 82, 25), "tint": COLORS[row % 8], "hp": 2 if index and row == 0 else 1})
	game.need = bricks.size() if style == "bricks" else need
	serve()

func serve():
	stuck = true
	ball = hero - Vector2(0, 26)

func hint() -> String:
	return ("Space throws the ball   ·   " if stuck else "") + "Left / Right or the mouse"

func half() -> float:
	return 95.0 if wide > game.clock else 66.0

func _input(event):
	if game and game.state == "play" and event is InputEventMouseMotion:
		hero.x = clampf(game.mouse.x, half(), 960 - half())

func tick(delta: float):
	hero.x = clampf(hero.x + game.stick().x * 560 * delta, half(), 960 - half())
	if stuck:
		ball = hero - Vector2(0, 26)
		if game.hit_key([KEY_SPACE, KEY_UP]) or game.clicked:
			stuck = false
			v = Vector2(.42 if dice.randf() < .5 else -.42, -1).normalized() * speed * game.pace
			game.sound.play("jump")
		return
	turns += delta * 6
	for part in 2:                  # two short steps, so that a fast ball does not pass through a corner
		_move(delta / 2)
		if stuck or game.state != "play":
			return
	for item in falling:
		item.at.y += 150 * delta
		if item.at.y > 455 and absf(item.at.x - hero.x) < half() + 12 and item.at.y < 486:
			item.at.y = 900
			if item.power == "wide":
				wide = game.clock + 9
			power(item.power)
	falling = falling.filter(func(i): return i.at.y < 540)

func _move(delta: float):
	ball += v * delta
	if ball.x < 13 or ball.x > 947:
		v.x = absf(v.x) if ball.x < 13 else -absf(v.x)
		game.sound.play("tick")
	if style != "rival" and ball.y < 77:
		v.y = absf(v.y)
	if v.y > 0 and ball.y > 452 and ball.y < 482 and absf(ball.x - hero.x) < half() + 9:
		var off := (ball.x - hero.x) / half()
		var much := minf(v.length() * 1.02, 560)
		v = Vector2(off * .95, -1).normalized() * much
		game.sound.play("bump", 1.3)
		game.tell("bounce")
		if style == "juggle":
			game.take("bounce", 1, ball)
			if game.got >= game.need:
				game.done()
				return
	if ball.y > 512:
		if game.hurt("miss"):
			if game.state == "play":
				serve()
		else:
			serve()
		return
	if style == "rival":
		rival = move_toward(rival, ball.x, (165 + 26 * game.level + 12 * game.got) * delta)
		if v.y < 0 and ball.y < 112 and ball.y > 84 and absf(ball.x - rival) < 74:
			v.y = absf(v.y)
			v.x += (ball.x - rival) * 2.2
			game.sound.play("bump")
		elif ball.y < 66:
			game.take("point", 1, Vector2(ball.x, 90))
			if game.got >= game.need:
				game.done()
			else:
				serve()
		return
	for brick in bricks:
		var box: Rect2 = brick.box.grow(10)
		if box.has_point(ball):
			var into: Vector2 = ball - brick.box.get_center()
			if absf(into.x) / box.size.x > absf(into.y) / box.size.y:
				v.x = absf(v.x) * signf(into.x)
			else:
				v.y = absf(v.y) * signf(into.y)
			brick.hp -= 1
			if brick.hp <= 0:
				bricks.erase(brick)
				game.got += 1
				game.beat("brick", 1, brick.box.get_center(), brick.tint)
				if powers.size() and game.got % 7 == 3:
					falling.append({"at": brick.box.get_center(), "power": powers[(game.got / 7) % powers.size()]})
				if bricks.is_empty():
					game.done()
			else:
				game.sound.play("bump")
			return

func _draw():
	if not game:
		return
	ground(Color(Art.INK, .42))
	for brick in bricks:
		Art.plate(self, brick.box, Art.paint(brick.tint).lerp(Color.WHITE, .5 if pastel else 0.0), 7, 3)
		draw_rect(Rect2(brick.box.position + Vector2(8, 5), Vector2(brick.box.size.x - 16, 4)), Color(1, 1, 1, .45 if brick.hp == 1 else .95))
		if brick_look:
			Art.figure(self, brick_look, brick.tint, brick.box.get_center(), 10)
	if style == "rival":
		Art.plate(self, Rect2(rival - 66, 80, 132, 18), Art.TINT.red, 9, 3)
	for item in falling:
		if gift:
			draw_circle(item.at, 20, Color(1, 1, .8, .3))
			Art.figure(self, gift.look, gift.tint, item.at, 14, game.clock)
			continue
		Art.figure(self, {"heal": "heart", "wide": "gem", "shield": "shield", "star": "star", "slow": "snail", "fast": "bolt"}.get(item.power, "star"), {"heal": "red"}.get(item.power, "gold"), item.at, 14, game.clock)
	Art.plate(self, Rect2(hero.x - half(), 460, half() * 2, 20), Art.paint(game.hero.get("tint", "teal")), 10, 3)
	if floats:
		for i in 5:
			draw_rect(Rect2(hero.x + half() * (.4 * i - .9), 463, half() * .2, 14), Color.WHITE)
	Art.figure(self, game.hero.get("look", "star"), game.hero.get("tint", "teal"), Vector2(hero.x, 488), 15, game.clock)
	if ball_glows:
		for i in 3:
			draw_circle(ball, 19 + 9 * i + 2 * sin(game.clock * 6), Color(Art.paint(ball_tint).lightened(.4), .26))
	Art.figure(self, ball_look, ball_tint, ball, 12, game.clock, 0, 1, turns)
