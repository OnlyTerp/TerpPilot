extends Node2D

const INK := Color("192034")
const GOLD := Color("ffd35f")
const PAPER := Color("fff3dd")
@onready var game = get_parent().get_parent()

func _draw():
	if name == "Landscape":
		sky()
	else:
		display()

func sky():
	draw_rect(Rect2(0, 0, 960, 540), Color("ffad78"))
	draw_circle(Vector2(712, 179), 88, Color("ffd68f"))
	draw_circle(Vector2(712, 179), 69, Color("fff0be"))
	for i in 9:
		var y := 96 + (i * 71) % 136
		draw_rect(Rect2((i * 157) % 920, y, 74 + 6 * i, 4), Color("ffdaa2"))
	for row in 2:
		var color := Color("db7366") if row == 0 else Color("8d5267")
		var offset := int(game.get_node("Camera").position.x * (.08 + .12 * row)) if game.parallax else 0
		for i in 13:
			var x := posmod(94 * i - 22 * row - offset, 1222) - 94
			var y := 160 + row * 99 + (i * 57 + row * 70) % 140
			draw_colored_polygon(PackedVector2Array([Vector2(x - 84, 540), Vector2(x, y), Vector2(x + 45, y), Vector2(x + 124, 540)]), color)
	for i in 3:
		var v := Vector2(548 + 27 * i, 121 - 14 * i)
		draw_polyline(PackedVector2Array([v - Vector2(8, 5), v, v + Vector2(8, -5)]), INK, 2)

func text(caption: String, x: int, y: int, size: int = 19, color: Color = PAPER, width: int = -1):
	draw_string(ThemeDB.fallback_font, Vector2(x, y), caption, HORIZONTAL_ALIGNMENT_CENTER if width > 0 else HORIZONTAL_ALIGNMENT_LEFT, width, size, color)

func display():
	if game.state == "title":
		return
	draw_rect(Rect2(0, 0, 960, 60), INK)
	text("Level %d / %d" % [game.level + 1, game.levels.size()], 26, 37, 22, GOLD)
	if game.coins:
		text("%s   %d / %d" % [game.pickup.capitalize(), game.collected, game.coins], 214, 37)
	if game.timer:
		text("%d s" % ceili(game.left), 588, 37)
	if game.state == "talk":
		return
	text("P   Pause", 845, 37, 17)
	if game.state == "play":
		var hint := "Arrows or A / D     ·     Space to jump     ·     R to restart"
		if game.double:
			hint = "Arrows or A / D     ·     Space twice to double jump     ·     R to restart"
		if game.mode == "runner":
			hint = "Space to jump     ·     Clear the gaps and obstacles     ·     R to restart"
		elif game.maze:
			hint = "Arrows or WASD     ·     Reach the exit     ·     R to restart"
		elif game.mode == "range":
			hint = "Left / right     ·     Space to shoot the targets     ·     R to restart"
		elif game.mode == "rain":
			hint = "Left / right     ·     Dodge red blocks     ·     R to restart"
		elif not game.trail:
			hint = game.arcade.hint + "     ·     R to restart"
		elif game.saving:
			hint = "Checkpoint saved    ·    L to restore" if game.can_load else "Reach the flag to save    ·    L to load a saved checkpoint"
		elif game.saved:
			hint = "Checkpoint saved     ·     Space to jump     ·     R to restart"
		elif game.coins and game.hero.position.x > game.finish.x - 270 and game.collected < game.coins:
			hint = "Collect the remaining pickups to unlock the exit"
		draw_rect(Rect2(0, 500, 960, 40), Color("192034e0"))
		text(hint, 0, 527, 17, PAPER, 960)
		return
	if game.state == "lost" and game.down_time < .2:
		draw_rect(Rect2(0, 0, 960, 540), Color(1, .1, .1, .3 - game.down_time))
	var height := 308 if game.state == "lost" and game.menu else 252
	if game.state == "pause":
		height = 364 if game.menu else 308
	draw_rect(Rect2(279, 145, 402, height), INK)
	var caption := "Paused"
	if game.state == "won":
		caption = "You win!"
	elif game.state == "lost":
		caption = "Game over" if game.hp <= 0 else "Try again"
	text(caption, 279, 220, 42, GOLD, 402)
	text("Time ran out" if game.cause == "time" else "Score   %d" % game.score, 279, 250, 18, PAPER, 402)
