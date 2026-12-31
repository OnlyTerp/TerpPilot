extends Node2D
# Draws the hero and everything that was shot. The rules are in world.gd and its two kinds.
const Art := preload("art.gd")
var world

func _process(_delta):
	queue_redraw()

func _draw():
	var game = world.game
	if game.view != "2d" or world.me.is_empty():
		return
	for s in world.shots:
		Art.figure(self, s.look, s.tint, s.at - Vector2(0, s.up), 9, game.clock, 0, signf(s.v.x) if s.v.x else 1.0, s.age * 9 if s.look in ["ball", "star", "rock"] else 0.0)
	if game.safe > 0 and fmod(game.clock, .2) < .08 and game.state == "play":
		return
	var at: Vector2 = world.me.at
	var r: float = world.size()
	if world.flat:
		draw_set_transform(at + Vector2(0, r * .8), 0, Vector2(1, .45))
		draw_circle(Vector2.ZERO, r * .9, Color(0, 0, 0, .22))
		draw_set_transform(Vector2.ZERO)
	if game.shield:
		draw_circle(at - Vector2(0, world.me.up), r * 1.6, Color(.4, .75, 1, .3))
	if world.has("jet"):
		var back := at + Vector2(-world.face * r * .7, -world.me.up + r * .1)
		if world.flaming:
			for i in 3:
				draw_circle(back + Vector2(2 * sin(game.clock * 40 + i), r * (.9 + .5 * i)), r * (.42 - .1 * i), [Art.TINT.red, Art.TINT.orange, Art.TINT.yellow][i])
		Art.plate(self, Rect2(back - Vector2(r * .35, r * .6), Vector2(r * .7, r * 1.3)), Color("8a93b8"), 5, 3)
		if world.fuel < 1:
			draw_rect(Rect2(at + Vector2(-20, -world.me.up - r * 2.1), Vector2(40, 6)), Art.INK)
			draw_rect(Rect2(at + Vector2(-19, -world.me.up - r * 2.1 + 1), Vector2(38 * world.fuel, 4)), Art.TINT.orange)
	var float_: float = world.hover + 3 * sin(game.clock * 3) if world.hover else 0.0
	if world.flat:
		float_ += world.lift * .5 + world.hopping()
	Art.hero(self, game.hero, at - Vector2(0, world.me.up + float_), r * 1.12, game.clock, world.stride, world.face, world.figure_turn())
	if world.hidden():
		Art.words(self, "hidden", at - Vector2(28, r + 14), 15, Art.PAPER, -1, 5)
