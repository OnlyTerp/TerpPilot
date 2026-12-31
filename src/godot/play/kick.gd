extends "board.gd"
# A pitch with two goals: run with the ball, get past the others and shoot it past the keeper.
@export var need := 3
@export var foes := 2
@export var foe := {"name": "defender", "look": "person", "tint": "red"}
@export var keeper := {"name": "goalie", "look": "person", "tint": "gold"}
@export var ball_look := "ball"
@export var ball_tint := "white"
@export var ice := false
const HIGH := 214.0          # the posts
const LOW := 338.0
var ball := Vector2.ZERO
var v := Vector2.ZERO
var mine := false
var free_for := 0.0          # so long nobody can take the ball after a kick
var others := []
var guard_y := 276.0
var against := 0
var run := 0.0
var wait := 0.0

func setup(_index: int):
	game.need = need
	against = 0
	kick_off()

func kick_off():
	hero = Vector2(300, 276)
	ball = Vector2(480, 276)
	v = Vector2.ZERO
	mine = false
	free_for = 0
	wait = .7
	guard_y = 276
	others.clear()
	var many := mini(foes + game.level, 5)
	for i in many:
		others.append({"at": Vector2(700 - 70 * (i % 2), 276 + (i - (many - 1) / 2.0) * 96), "home": 276 + (i - (many - 1) / 2.0) * 96, "face": -1.0, "rest": 0.0})

func hint() -> String:
	return "Arrows run   ·   Space shoots, with Up or Down into a corner"

func where() -> Vector2:
	return hero

func tick(delta: float):
	wait -= delta
	if wait > 0:
		return
	free_for -= delta
	walk(delta, 235, true, 22)
	var stick: Vector2 = game.stick()
	if mine:
		run += delta
		if run > .8:
			run = -99
			game.tell("dribble")
		ball = ball.lerp(hero + Vector2(27 * face, 12), minf(1, delta * 16))
		if game.hit_key([KEY_SPACE]) or game.clicked:
			var to := Vector2(940, 276 + 53 * stick.y) if face > 0 and hero.x > 420 else hero + (stick if stick else Vector2(face, 0)) * 200
			v = (to - ball).normalized() * 640
			mine = false
			free_for = .35
			game.sound.play("jump")
			game.tell("kick")
	else:
		ball += v * delta
		v = v.move_toward(Vector2.ZERO, (120 if ice else 210) * delta)
		if free_for <= 0 and ball.distance_to(hero + Vector2(0, 8)) < 34:
			mine = true
			run = 0
	_others(delta)
	_edges()

func _others(delta: float):
	var next = null
	for one in others:
		one.rest -= delta
		if next == null or one.at.distance_to(ball) < next.at.distance_to(ball):
			next = one
	for one in others:
		var to: Vector2 = ball if one == next else Vector2(clampf(ball.x + 150, 380, 780), one.home + (ball.y - 276) * .3)
		if one.at.distance_to(to) > 4:
			one.at += one.at.direction_to(to) * (112 + 9 * game.level) * game.pace * delta
			one.face = signf(to.x - one.at.x)
		if one.rest <= 0 and free_for <= 0 and one.at.distance_to(ball) < 30:
			if mine:
				game.sound.play("bump")
				game.shake(3)
				game.tell("steal", foe.name)
			one.rest = 1.6 if mine else .9
			mine = false
			free_for = .3
			v = ball.direction_to(Vector2(20, 276 + dice.randf_range(-45, 45))) * 340
	guard_y = move_toward(guard_y, clampf(ball.y, HIGH + 18, LOW - 18), (78 + 10 * game.level) * game.pace * delta)
	if not mine and v.x > 0 and ball.x > 892 and ball.x < 922 and absf(ball.y - guard_y) < 30:
		v = Vector2(-300, dice.randf_range(-160, 160))
		free_for = .1
		game.sound.play("bump")
		game.tell("saved", keeper.name)

func _edges():
	var between := ball.y > HIGH and ball.y < LOW
	if ball.x > 932 and between and not mine:
		game.take("goal", 1, Vector2(890, 180))
		if game.got >= game.need:
			game.done()
		else:
			game.toast("Goal!")
			kick_off()
		return
	if ball.x < 28 and between and not mine:
		against += 1
		if game.hurt("goal of the others") and game.state != "play":
			return
		kick_off()
		return
	if ball.x < 26 or ball.x > 934:
		v.x = absf(v.x) if ball.x < 480 else -absf(v.x)
	if ball.y < 78 or ball.y > 490:
		v.y = absf(v.y) if ball.y < 276 else -absf(v.y)
	ball = ball.clamp(Vector2(20 if between else 26, 78), Vector2(940 if between else 934, 490))

func _draw():
	if not game:
		return
	var floor_ := Color("dff1fa") if ice else Color("4f9e4a")
	for i in 10:
		draw_rect(Rect2(96 * i, 64, 96, 440), floor_.darkened(.06 if i % 2 else 0.0))
	var line := Color("c8404a") if ice else Color(1, 1, 1, .85)
	draw_rect(Rect2(22, 72, 916, 424), line, false, 4)
	draw_line(Vector2(480, 72), Vector2(480, 496), line, 4)
	draw_arc(Vector2(480, 276), 74, 0, TAU, 40, line, 4)
	for x in [22, 838]:
		draw_rect(Rect2(x, 176, 100, 200), line, false, 4)
	for x in [0, 936]:
		draw_rect(Rect2(x, HIGH, 24, LOW - HIGH), Color(Art.INK, .45))
		for i in 7:
			draw_line(Vector2(x, HIGH + i * 20.6), Vector2(x + 24, HIGH + i * 20.6), Color(1, 1, 1, .7), 1.5)
		for y in [HIGH, LOW]:
			draw_line(Vector2(x, y), Vector2(x + 24, y), Color.WHITE, 7)
	# The scoreboard
	Art.plate(self, Rect2(410, 80, 140, 44), Color(Art.INK, .92), 10, 3)
	Art.words(self, "%d : %d" % [game.got, against], Vector2(410, 112), 30, Color.WHITE, 140, 4)
	for one in others:
		Art.figure(self, foe.look, foe.tint, one.at, 24, game.clock, game.clock * 12, one.face)
	Art.figure(self, keeper.look, keeper.tint, Vector2(908, guard_y), 27, game.clock, 0, -1)
	player(26)
	Art.figure(self, ball_look, ball_tint, ball, 12, game.clock, 0, 1, ball.x * .06)
	if wait > 0 and game.state == "play":
		Art.words(self, "Ready...", Vector2(0, 200), 44, Color.WHITE, 960, 10)
