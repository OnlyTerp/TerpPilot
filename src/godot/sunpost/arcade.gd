extends Node2D

var game
var walls := []
var prize := Vector2.ZERO
var rock := Vector2.ZERO
var wave := 0
var shot := Vector2.ZERO

func prepare(owner_game):
	game = owner_game
	if not game.maze:
		game.spawn = Vector2(480, 455)
		reset()
	else:
		game.spawn = Vector2(96, 130)
		game.finish = Vector2(84, 449)
		walls = [Rect2(0, 173, 800, 14), Rect2(160, 273, 800, 14), Rect2(0, 373, 800, 14)]
		for i in game.coins:
			var item = game.pickup_scene.instantiate()
			item.position = Vector2(220 + 255 * (i / 4), 130 + 100 * (i % 4))
			game.pickups.append(item)
			game.get_node("World").add_child(item)
	queue_redraw()

func reset():
	wave = 0
	shot = Vector2.ZERO
	drop()

func drop():
	var x: int = 313 + (wave * 289 + game.level * 23) % 345
	prize = Vector2(x, 78)
	var lane: int = x if game.mode == "range" else x + (146 if x < 480 else -146)
	rock = Vector2(480 if wave == 0 else lane, 78)
	wave += 1

func step(dx: int, dy: int, delta: float):
	var hero = game.hero
	hero.animate(dx, delta)
	var stride := 295 * delta
	if game.maze:
		for shift in [Vector2(dx, 0), Vector2(0, dy)]:
			var p: Vector2 = (hero.position + shift * stride).clamp(Vector2(16, 89), Vector2(944, 475))
			if not walls.any(func(wall): return wall.grow_individual(12, 19, 12, 19).has_point(p)):
				hero.position = p
		if game.mode == "cave":
			queue_redraw()
		if hero.position.x < 54 and hero.position.y < 160:
			game.die("hit")
		return
	hero.position.x = clampf(hero.position.x + dx * stride, 18, 942)
	rock.y += (204 + 9 * game.level) * delta
	prize.y = rock.y
	var hit: bool = game.coins > 0 and game.near(prize)
	if game.mode == "range":
		if game.jump and shot.y <= 0:
			shot = hero.position - Vector2(0, 27)
		shot.y = maxf(0, shot.y - 600 * delta)
		hit = shot.y > 0 and shot.distance_to(rock) < 22
	if game.near(rock):
		game.die("hit")
	elif hit:
		shot = Vector2.ZERO
		game.take()
		if game.collected == game.coins:
			game.complete()
		else:
			drop()
	elif rock.y > 510:
		if game.mode == "range":
			game.die("miss")
		else:
			drop()
	queue_redraw()

func _draw():
	draw_rect(Rect2(0, 60, 960, 440), Color("232a3e"))
	if game.maze:
		for wall in walls:
			draw_rect(wall, Color("ffae78"))
		draw_rect(Rect2(0, 60, 44, 100), Color("f13f4b"))
		if game.mode == "cave":
			var depth := clampf((game.hero.position.y - 110) / 320.0, 0, 1)
			for i in 40:
				var rock := Vector2((93 * i + 101) % 960, 64 + (i * 61) % 430)
				draw_circle(rock, 2 + i % 4, Color("68618b"))
			draw_rect(Rect2(0, 60, 960, 440), Color(0, 0, .09, depth * .68))
			draw_circle(game.hero.position, 82, Color(1, .76, .46, .15))
	else:
		draw_rect(Rect2(rock - Vector2(15, 15), Vector2(30, 30)), Color("f13f4b"))
		if game.mode == "range":
			draw_circle(rock, 9, Color("232a3e"))
			draw_circle(rock, 5, Color("ffd35f"))
			$Projectile.visible = shot.y > 0
			$Projectile.position = shot
		elif game.coins:
			game.treasure(self, prize)
