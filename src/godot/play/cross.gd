extends "board.gd"
# Hop over the lanes. On the road keep away from what drives, on the river stay on what floats.
## Each lane from below: "road", "river" or "grass"
@export var lanes: PackedStringArray = ["road", "road", "road", "grass", "river", "river"]
@export var car := {"name": "car", "look": "car", "tint": "red"}
@export var log_ := {"name": "log", "look": "", "tint": "brown"}
@export var prize := {}
@export var need := 3
const LANE := 50
var lane := 0
var x := 480.0
var hop := 0.0
var from := Vector2.ZERO
var carried := 0
var prizes := []
var homes := []

func setup(_index: int):
	homes.clear()
	game.need = need
	back_home()
	fill()

func fill():
	prizes.clear()
	if prize:
		for i in lanes.size():
			if lanes[i] != "river" and i % 2 == 0:
				prizes.append(Vector2(200 + (i * 271 + homes.size() * 97) % 560, row(i + 1)))

func back_home():
	lane = 0
	carried = 0
	x = 480
	hero = Vector2(x, row(0))
	hop = 0

func row(i: int) -> float:
	return 478.0 - LANE * i

func hint() -> String:
	return "Arrows hop"

func pace_of(i: int) -> float:
	return (58 + (i * 37) % 50 + 12 * game.level) * game.pace * (1 if i % 2 else -1)

func gap() -> float:
	return 320.0

func off(i: int, at: float, ahead := 0.0) -> float:
	# How far this place is from the middle of the nearest car or log of a lane
	return wrapf(at - (i * 131 + (game.clock + ahead) * pace_of(i)), -gap() / 2, gap() / 2)

func bad(i: int, at: float, ahead := 0.0) -> bool:
	if i < 1 or i > lanes.size():
		return false
	var d := absf(off(i, at, ahead))
	return d < 58 if lanes[i - 1] == "road" else d > 72 if lanes[i - 1] == "river" else false

func tick(delta: float):
	if hop > 0:
		hop -= delta
	else:
		var to := Vector2i.ZERO
		if game.hit_key([KEY_UP, KEY_W, KEY_SPACE]): to = Vector2i.UP
		elif game.hit_key([KEY_DOWN, KEY_S]) and lane > 0: to = Vector2i.DOWN
		elif game.hit_key([KEY_LEFT, KEY_A]): to = Vector2i.LEFT
		elif game.hit_key([KEY_RIGHT, KEY_D]): to = Vector2i.RIGHT
		if to:
			hop = .12
			from = hero
			lane -= to.y
			x = clampf(x + to.x * 56, 30, 930)
			face = float(to.x) if to.x else face
			game.sound.play("jump", 1.2)
			game.tell("hop")
	if lane >= 1 and lane <= lanes.size() and lanes[lane - 1] == "river":
		x += pace_of(lane) * delta
		if hop <= 0 and carried != lane and not bad(lane, x):
			carried = lane
			game.tell("ride", log_.name)
	hero = Vector2(x, row(lane)) if hop <= 0 else from.lerp(Vector2(x, row(lane)), 1 - hop / .12)
	stride = 9 * hop
	if hop > 0:
		return
	if bad(lane, x) or x < 10 or x > 950:
		var who: String = car.name if lane <= lanes.size() and lanes[lane - 1] == "road" else "water"
		game.safe = 0
		if game.hurt(who) and game.state == "play":
			back_home()
		return
	for p in prizes:
		if p.distance_to(hero) < 34:
			prizes.erase(p)
			game.take(prize.name, 1, p, false)
			break
	if lane > lanes.size():
		homes.append(x)
		game.take(game.goal.get("name", "home"), 5, hero)
		if game.got >= game.need:
			game.done()
			return
		back_home()
		fill()

func _draw():
	if not game:
		return
	var grass := Art.shade(game.theme, 4)
	draw_rect(Rect2(0, 64, 960, 440), grass)
	for i in range(1, lanes.size() + 1):
		var y := row(i)
		var kind := lanes[i - 1]
		if kind == "grass":
			for k in 16:
				draw_circle(Vector2(30 + 62 * k, y + (k % 3) * 6 - 6), 5, grass.darkened(.15))
			continue
		draw_rect(Rect2(0, y - 25, 960, 50), Color("4a5070") if kind == "road" else Color("3f9fd0"))
		if kind == "road":
			for k in 12:
				draw_rect(Rect2(20 + 84 * k, y - 27, 40, 4), Color(1, 1, 1, .5))
		for k in range(-2, 4):
			var at := fposmod(i * 131 + game.clock * pace_of(i), gap()) + k * gap()
			if kind == "road":
				Art.figure(self, car.look, ["red", "blue", "yellow", "purple", "teal", "orange"][(i + k + 6) % 6] if car.look in ["car", "truck"] else car.tint, Vector2(at, y - 2), 27, game.clock, game.clock * 9, signf(pace_of(i)))
			elif log_.look:
				for j in 3:
					Art.figure(self, log_.look, log_.tint, Vector2(at - 56 + 56 * j, y), 27)
			else:
				Art.plate(self, Rect2(at - 88, y - 19, 176, 38), Art.TINT.brown, 17, 3)
				draw_line(Vector2(at - 64, y - 7), Vector2(at + 50, y - 7), Art.TINT.brown.lightened(.3), 4)
	var top := row(lanes.size() + 1)
	draw_rect(Rect2(0, 64, 960, maxf(0, top + 25 - 64)), grass.lightened(.12))
	for h in homes:
		Art.figure(self, game.goal.get("look", "flag"), game.goal.get("tint", "gold"), Vector2(h, top - 4), 22)
	if homes.size() < 1:
		for i in 4:
			Art.figure(self, game.goal.get("look", "flag"), game.goal.get("tint", "gold"), Vector2(130 + 235 * i, top - 4), 20, game.clock)
	for p in prizes:
		Art.figure(self, prize.look, prize.tint, p, 15, game.clock)
	player(24)
