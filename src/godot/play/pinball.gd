extends "board.gd"
# A pinball table: launch the ball, keep it up with two flippers, hit the bumpers.
@export var need := 300
@export var bumper := {"name": "bumper", "look": "star", "tint": "pink"}
@export var ball_tint := "white"
const R := 11.0
const LEFT_ := Vector2(392, 446)
const RIGHT_ := Vector2(548, 446)
const LONG := 66.0
var ball := Vector2.ZERO
var v := Vector2.ZERO
var waiting := true
var angle := [.45, .45]
var swing := [0.0, 0.0]
var lamps := []
var walls := []
var slow_for := 0.0
var spared := false          # one free ball for each heart
var saved := 0.0             # a ball lost right after its launch comes back

func setup(index: int):
	game.need = need + 100 * index
	hero = Vector2(180, 380)
	angle = [.45, .45]
	lamps = []
	for p in [Vector2(400, 190), Vector2(540, 190), Vector2(470, 260), Vector2(372, 300), Vector2(566, 300)]:
		lamps.append({"at": p, "lit": -9.0})
	# The edge of the table, the lane of the launcher and the slopes to the flippers
	walls = [[Vector2(300, 150), Vector2(300, 392)], [Vector2(300, 392), LEFT_], [Vector2(640, 180), Vector2(640, 392)], [Vector2(640, 392), RIGHT_], [Vector2(676, 150), Vector2(676, 500)], [Vector2(640, 392), Vector2(640, 500)],
		[Vector2(300, 150), Vector2(350, 88)], [Vector2(350, 88), Vector2(620, 80)], [Vector2(620, 80), Vector2(676, 150)]]
	serve()

func serve():
	waiting = true
	ball = Vector2(658, 470)
	v = Vector2.ZERO

func hint() -> String:
	return "Space launches the ball" if waiting else "Left and Right move the flippers"

func tip(i: int) -> Vector2:
	return (LEFT_ if i == 0 else RIGHT_) + Vector2(cos(angle[i]) * (1 if i == 0 else -1), sin(angle[i])) * LONG

func tick(delta: float):
	var keys := [[KEY_LEFT, KEY_A, KEY_Z], [KEY_RIGHT, KEY_D, KEY_M]]
	for i in 2:
		var to := -.5 if game.down(keys[i]) or game.hit_key(keys[i]) else .45
		var was: float = angle[i]
		angle[i] = move_toward(was, to, 13 * delta)
		swing[i] = (was - angle[i]) / delta
		if game.hit_key(keys[i]):
			game.sound.play("bump", 1.6)
			game.tell("flip")
	if waiting:
		if game.hit_key([KEY_SPACE, KEY_ENTER]) or game.clicked:
			waiting = false
			v = Vector2(0, -930 - dice.randf() * 60)
			game.sound.play("jump", .8)
			saved = game.clock + 7
			game.tell("launch")
		return
	for part in 4:
		_move(delta / 4)
		if waiting or game.state != "play":
			return

func _move(delta: float):
	v.y += 560 * game.pace * delta
	v = v.limit_length(1000)
	ball += v * delta
	for w in walls:
		_edge(w[0], w[1], .72, 0.0)
	for i in 2:
		var pivot := LEFT_ if i == 0 else RIGHT_
		_edge(pivot, tip(i), .4, swing[i] * clampf(pivot.distance_to(ball), 0, LONG) if swing[i] > 0 else 0.0)
	for lamp in lamps:
		var way: Vector2 = ball - lamp.at
		if way.length() < R + 24:
			ball = lamp.at + way.normalized() * (R + 24)
			v = way.normalized() * maxf(330, v.length() * .9)
			lamp.lit = game.clock
			game.got = mini(game.need, game.got + 10)
			game.add(10, lamp.at)
			game.sound.play("take", .9 + .1 * lamps.find(lamp))
			game.burst(lamp.at, bumper.tint, 8)
			game.tell("bumper", bumper.name)
			if game.got >= game.need:
				game.done()
				return
	# A ball that lies still gets a small push
	slow_for = slow_for + delta if v.length() < 25 else 0.0
	if slow_for > .8:
		v = Vector2(dice.randf_range(-160, 160), -260)
	if ball.y > 530 or not Rect2(280, 60, 420, 480).has_point(ball):
		var lane := ball.x > 640
		if game.clock < saved and not lane and not spared:
			spared = true
			game.toast("Ball save!")
			serve()
			return
		spared = spared and lane
		if lane or game.hurt("gap between the flippers") and game.state == "play" or game.state == "play":
			serve()

func _edge(a: Vector2, b: Vector2, spring: float, push: float):
	var near := Geometry2D.get_closest_point_to_segment(ball, a, b)
	var way := ball - near
	if way.length() >= R + 4 or way == Vector2.ZERO:
		return
	var normal := way.normalized()
	ball = near + normal * (R + 4)
	var into := v.dot(normal)
	if into < 0:
		v -= normal * into * (1 + spring)
	if push > 0 and normal.y < 0:
		v += normal * push * 1.15

func _draw():
	if not game:
		return
	draw_colored_polygon(PackedVector2Array([Vector2(300, 150), Vector2(350, 88), Vector2(620, 80), Vector2(676, 150), Vector2(676, 502), Vector2(300, 502)]), Color(Art.INK, .92))
	for i in 9:
		draw_circle(Vector2(340 + 36 * i, 130 + 9 * sin(i + game.clock * 2)), 3, Art.GOLD if int(game.clock * 3 + i) % 3 else Art.TINT.red)
	for lamp in lamps:
		var lit: bool = game.clock - lamp.lit < .35
		draw_circle(lamp.at, 30 if lit else 26, Art.PAPER if lit else Art.INK)
		draw_circle(lamp.at, 23, Art.paint(bumper.tint).lightened(.5 if lit else 0.0))
		Art.figure(self, bumper.look, "white" if lit else bumper.tint, lamp.at, 14)
	for w in walls:
		draw_line(w[0], w[1], Color("8a93b8"), 8)
		draw_circle(w[0], 4, Color("8a93b8"))
	for i in 2:
		var pivot := LEFT_ if i == 0 else RIGHT_
		for ring in [[17.0, Art.INK], [10.0, Art.TINT.red]]:
			draw_line(pivot, tip(i), ring[1], ring[0])
			draw_circle(pivot, ring[0] * .62, ring[1])
			draw_circle(tip(i), ring[0] * .5, ring[1])
	draw_rect(Rect2(648, 484, 20, 16), Art.TINT.orange)
	draw_circle(ball, R + 2, Art.INK)
	draw_circle(ball, R, Art.paint(ball_tint))
	# A stripe that turns with the way it rolls: one sees it spin
	var roll := Vector2.from_angle(ball.x * .09 + ball.y * .05)
	draw_line(ball - roll * (R - 2), ball + roll * (R - 2), Art.TINT.sky, 3)
	draw_circle(ball - Vector2(3, 4), 2.5, Color.WHITE)
	player(46)
