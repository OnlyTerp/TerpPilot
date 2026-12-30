extends Node2D
# The arena owns the rules. The parent owns the clock, score, retries and scene changes.
const INK := Color("232a3e")
const GOLD := Color("ffd35f")
const RED := Color("ff6255")
const LEAF := Color("81d673")
const STEP := 48
var game
var hero
var mode: String
var hint: String
var clock := 0.0
var cell := Vector2i.ZERO
var targets := []
var boxes := []
var direction := Vector2i.RIGHT
var crops := [0.0, 0.0, 0.0]
var shot := Vector2.ZERO
var hits := 0
var wave := 0
var ball := Vector2.ZERO
var speed := Vector2.ZERO
var opponent := 480.0
var lane := 0

func prepare(owner_game):
	game = owner_game
	hero = game.hero
	mode = game.mode
	game.spawn = Vector2(480, 460)
	match mode:
		"river": hint = "Arrows to hop across the logs to the far bank"
		"traffic": hint = "Cross all lanes with the arrows     ·     Avoid the cars"
		"space": hint = "Move left / right     ·     Space to blast rocks     ·     Survive the countdown"
		"dodge": hint = "Move left / right     ·     Avoid asteroids until time runs out"
		"bricks": hint = "Left / right     ·     Bounce the ball to clear the bricks"
		"rally": hint = "Left / right     ·     Send the ball past the red paddle"
		"bounce": hint = "Drag or use arrows     ·     Keep the ball in play"
		"snake":
			hint = "Arrows to steer     ·     Eat the apples     ·     Avoid your tail and the edge"
			game.spawn = tile(Vector2i(4, 1))
		"crates":
			hint = "Arrows to push the crates onto the gold docks     ·     Avoid the red edge"
			game.spawn = tile(Vector2i(2, 3))
			if game.door:
				hint = "Push crates to the plates     ·     Walk through the gate"
		"farm":
			hint = "Left / right     ·     Space to plant or sell a ripe crop     ·     Avoid thorns"
			game.spawn = Vector2(480, 350)

func reset():
	clock = .18 if mode == "snake" else 0.0
	game.score -= game.collected * game.worth
	game.collected = 0
	boxes.clear()
	targets.clear()
	lane = 0
	opponent = 480
	hits = 0
	wave = 0
	shot = Vector2.ZERO
	ball = Vector2(480, 224)
	speed = Vector2(202, 248)
	match mode:
		"bricks":
			for i in 8:
				boxes.append(Rect2(40 + 110 * i, 103, 106, 39))
		"snake":
			cell = Vector2i(4, 1)
			direction = Vector2i.RIGHT
			boxes = [Vector2i(3, 1), Vector2i(2, 1)]
			targets = [Vector2i(14, 1), Vector2i(14, 6), Vector2i(3, 6), Vector2i(3, 1)]
		"crates":
			cell = Vector2i(2, 3)
			var x: int = 6 + game.level
			boxes = [Vector2i(x, 2), Vector2i(x - 1, 5)]
			targets = [Vector2i(x + 3, 2), Vector2i(x + 4, 5)]
		"farm": crops.fill(0.0)
		"space", "dodge": drop()
	queue_redraw()

func tile(place: Vector2i) -> Vector2:
	return Vector2(72, 110) + Vector2(place) * STEP

func drop():
	ball = Vector2(480 if not wave else 94 + (wave * 317) % 772, 78)
	wave += 1

func _input(event):
	if mode == "bounce" and game.state == "play" and event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		hero.position.x = clampf(event.position.x, 44, 916)

func step(dx: int, dy: int, delta: float):
	clock -= delta
	hero.animate(dx, delta)
	if mode in ["snake", "crates"]:
		grid(Vector2i(dx, 0) if dx else Vector2i(0, dy), delta)
	elif mode in ["river", "traffic"]:
		cross(dx, dy, delta)
	else:
		hero.position.x = clampf(hero.position.x + dx * 470 * delta, 44, 916)
		match mode:
			"farm": grow(delta)
			"bricks", "rally", "bounce": bounce(delta)
			"space", "dodge": fly(delta)
	queue_redraw()

func grid(move: Vector2i, delta: float):
	if clock <= 0 and (move or mode == "snake"):
		if mode == "snake":
			if move and move != -direction:
				direction = move
			move = direction
		clock = maxf(.09, .18 - .032 * floori(float(game.collected) / game.accelerate))
		var next := cell + move
		if not Rect2i(0, 0, 18, 8).has_point(next):
			game.die("edge")
			return
		if mode == "snake":
			if boxes.has(next):
				game.die("tail")
				return
			boxes.push_front(cell)
			if next == targets[game.collected % targets.size()]:
				game.take()
			else:
				boxes.pop_back()
		elif boxes.has(next):
			var dest := next + move
			if boxes.has(dest) or not Rect2i(0, 0, 18, 8).has_point(dest):
				return
			boxes[boxes.find(next)] = dest
			if targets.has(dest):
				game.take()
			if targets.has(next):
				game.collected -= 1
				game.score -= 1
		cell = next
		if game.collected == game.coins and (not game.door or cell == Vector2i(16, 3)):
			game.complete()
			return
	hero.position = hero.position.move_toward(tile(cell), 560 * delta)

func drift(index: int) -> float:
	var direction_sign := 1 if index % 2 else -1
	var rate := 50 if mode == "river" else 70
	return fposmod(480 + direction_sign * game.elapsed * (rate + index * 2), 320)

func cross(dx: int, dy: int, delta: float):
	if clock <= 0 and (dx or dy):
		clock = .18
		lane = clampi(lane - dy, 0, 7)
		hero.position.x = clampf(hero.position.x + dx * 48, 35, 925)
	var y := 460 - 52 * lane
	hero.position.y = move_toward(hero.position.y, y, 410 * delta)
	if lane and hero.position.y == y:
		if lane == 7:
			game.complete()
			return
		var offset := absf(wrapf(hero.position.x - drift(lane), -160, 160))
		if (mode == "traffic" and offset < 52) or (mode == "river" and offset > 101):
			game.die("hit")
		elif lane > game.collected:
			game.take()

func grow(delta: float):
	if hero.position.x < 85 or hero.position.x > 875:
		game.die("thorns")
		return
	for i in crops.size():
		if crops[i] > 0:
			crops[i] += delta
		if game.jump and absf(hero.position.x - (220 + 260 * i)) < 60:
			if crops[i] >= 1.6:
				crops[i] = 0
				game.take()
				if game.collected == game.coins:
					game.complete()
					return
			elif crops[i] == 0:
				crops[i] = .01

func fly(delta: float):
	ball.y += 267 * delta
	if mode == "space" and game.jump and shot.y <= 0:
		shot = hero.position - Vector2(0, 23)
	shot.y = maxf(0, shot.y - 700 * delta)
	if shot.y > 0 and shot.distance_to(ball) < 28:
		hits += 1
		shot = Vector2.ZERO
		drop()
	elif game.near(ball):
		game.die("hit")
		return
	elif ball.y > 510:
		drop()
	if game.timer - game.left >= game.collected + 1:
		game.take()

func bounce(delta: float):
	ball += speed * delta
	if ball.x < 32 or ball.x > 928:
		speed.x = -speed.x
		ball.x = clampf(ball.x, 32, 928)
	if ball.y > 435 and speed.y > 0:
		if absf(ball.x - hero.position.x) > 78:
			game.die("miss")
			return
		if mode == "bounce":
			game.take()
			if game.collected == game.coins:
				game.complete()
				return
		speed.y *= -1
		speed.x = clampf(speed.x + 2 * (ball.x - hero.position.x), -330, 330)
		if absf(speed.x) < 155:
			speed.x = -155 if speed.x < 0 else 155
	elif mode == "rally":
		opponent = move_toward(opponent, ball.x, (92 + 25 * game.collected) * delta)
		if ball.y < 112 and speed.y < 0:
			if absf(ball.x - opponent) > 72:
				game.take()
				if game.collected == game.coins:
					game.complete()
					return
				speed *= 1.08
			speed.y *= -1
	else:
		if ball.y <= 78:
			speed.y = absf(speed.y)
		for brick in boxes:
			if brick.grow(10).has_point(ball):
				boxes.erase(brick)
				speed.y *= -1
				game.take()
				if boxes.is_empty():
					game.complete()
				return

func _draw():
	draw_rect(Rect2(0, 60, 960, 440), INK)
	match mode:
		"river", "traffic":
			for i in range(1, 7):
				var y := 460 - i * 52
				draw_rect(Rect2(0, y - 25, 960, 50), Color("225078") if mode == "river" else Color("3b4057"))
				for j in range(-1, 4):
					var x := drift(i) + j * 320
					if mode == "river":
						draw_rect(Rect2(x - 105, y - 18, 210, 36), Color("b66b4c"))
						draw_line(Vector2(x - 98, y - 12), Vector2(x + 90, y - 12), Color("ffc88f"), 3)
					else:
						draw_rect(Rect2(x - 42, y - 17, 84, 34), RED)
						draw_rect(Rect2(x - 24, y - 14, 48, 28), INK)
						draw_rect(Rect2(x - 14, y - 14, 28, 28), Color("ffb960"))
			draw_rect(Rect2(0, 60, 960, 48), Color("48816a"))
		"bricks", "rally", "bounce":
			draw_circle(ball, 11, GOLD)
			if mode == "rally":
				draw_rect(Rect2(opponent - 62, 87, 124, 15), RED)
			else:
				for brick in boxes:
					draw_rect(brick, RED)
					draw_rect(Rect2(brick.position, Vector2(106, 6)), GOLD)
		"space", "dodge":
			for i in 92:
				draw_circle(Vector2((i * 43) % 960, 60 + fposmod(i * 73 + 44 * game.elapsed, 440)), 1 + i % 2, Color("8d8da6"))
			draw_circle(ball, 20, RED)
			draw_circle(ball - Vector2(6, 5), 8, Color("a94840"))
			if mode == "space":
				$Projectile.visible = shot.y > 0
				$Projectile.position = shot
		"snake", "crates":
			draw_rect(Rect2(46, 84, 868, 388), RED, false, 3)
			for i in 18:
				for j in 8:
					draw_rect(Rect2(tile(Vector2i(i, j)) - Vector2(23, 23), Vector2(46, 46)), Color("303550"))
			if mode == "snake":
				game.treasure(self, tile(targets[game.collected % targets.size()]))
			else:
				if game.door:
					var gate := Rect2(tile(Vector2i(16, 3)) - Vector2(22, 22), Vector2(44, 44))
					draw_rect(gate, LEAF, false, 4)
					if game.collected < game.coins:
						draw_rect(gate.grow(-6), RED)
				for target in targets:
					draw_rect(Rect2(tile(target) - Vector2(21, 21), Vector2(42, 42)), GOLD, false, 4)
			for box in boxes:
				var p := tile(box)
				draw_rect(Rect2(p - Vector2(16, 16), Vector2(32, 32)), LEAF if mode == "snake" or targets.has(box) else Color("c86d45"))
				if mode == "crates":
					draw_line(p - Vector2(14, 14), p + Vector2(14, 14), GOLD, 4)
		"farm":
			for x in [0, 875]:
				draw_rect(Rect2(x, 240, 85, 160), RED)
			for i in crops.size():
				var p := Vector2(220 + i * 260, 289)
				draw_rect(Rect2(p - Vector2(65, 14), Vector2(130, 28)), Color("bd7848"))
				if crops[i] > 0:
					var stem := p - Vector2(0, 12 + 65 * minf(crops[i], 1.6))
					draw_line(p, stem, LEAF, 9)
					draw_circle(stem, 21, GOLD if crops[i] >= 1.6 else LEAF)
