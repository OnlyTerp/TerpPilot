extends "board.gd"
# One key keeps it in the air. Fly through the gaps.
@export var need := 10
@export var gap := 158.0
@export var speed := 185.0
@export var pipe := {"look": "", "tint": "green"}
@export var prize := {}
var posts := []
var rise := 0.0
var made := 0

func setup(index: int):
	posts.clear()
	made = 0
	hero = Vector2(240, 270)
	rise = 0
	game.need = need
	for i in 4:
		add(620 + 270 * i, index)

func add(x: float, index: int):
	made += 1
	posts.append({"x": x, "y": 180.0 + (made * 97 + index * 41) % 215, "past": false, "prize": not prize.is_empty(), "open": gap - 6 * index})

func hint() -> String:
	return "Space or click to flap"

func tick(delta: float):
	if game.hit_key([KEY_SPACE, KEY_UP, KEY_W]) or game.clicked:
		rise = -330
		game.sound.play("jump", 1.3)
		game.tell("flap")
	rise = minf(rise + 980 * delta, 460)
	hero.y += rise * delta
	if hero.y < 78:
		hero.y = 78
		rise = 0
	for post in posts:
		post.x -= speed * game.pace * delta
		if absf(post.x - hero.x) < 52 and absf(hero.y - post.y) > post.open / 2 - 17:
			if game.hurt("pipe") and game.state != "play":
				return
		if post.prize and Vector2(post.x, post.y).distance_to(hero) < 40:
			post.prize = false
			game.take(prize.name, 2, Vector2(post.x, post.y), false)
		if not post.past and post.x < hero.x - 40:
			post.past = true
			game.take("gap", 1, hero)
			if game.got >= game.need:
				game.done()
				return
	if hero.y > 490:
		hero.y = 480
		rise = -380
		if game.hurt("ground") and game.state != "play":
			return
	if posts[0].x < -60:
		posts.pop_front()
		add(posts[-1].x + 270, game.level)

func _draw():
	if not game:
		return
	draw_rect(Rect2(0, 488, 960, 60), Art.shade(game.theme, 5))
	draw_rect(Rect2(0, 488, 960, 10), Art.shade(game.theme, 4))
	for post in posts:
		var color := Art.paint(pipe.tint)
		for part in [Rect2(post.x - 34, 40, 68, post.y - post.open / 2 - 40), Rect2(post.x - 34, post.y + post.open / 2, 68, 490 - post.y - post.open / 2)]:
			Art.plate(self, part, color, 6, 3)
			draw_rect(Rect2(part.position + Vector2(9, 4), Vector2(9, part.size.y - 8)), color.lightened(.35))
		for y in [post.y - post.open / 2 - 26, post.y + post.open / 2]:
			Art.plate(self, Rect2(post.x - 42, y, 84, 26), color, 6, 3)
		if post.prize:
			Art.figure(self, prize.look, prize.tint, Vector2(post.x, post.y), 16, game.clock)
	player(23, clampf(rise / 700, -.5, .6))
