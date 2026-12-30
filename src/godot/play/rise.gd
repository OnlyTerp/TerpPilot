extends Node2D
# Something that keeps coming: a tide, lava, a flood, a wall of fire. What it is made of and how fast is in the options of the game.
const Art := preload("art.gd")
var world
var game
var name_ := "tide"
var tint := "blue"
var seconds := 60.0
## below: up from the bottom. around: in from the borders. behind: after the hero. full: the whole place fills up
var way := "below"
var part := 0.0
var told := 0
var line := 0.0             # where it stands now: a height, a distance from the border, or a place on the way
var held := 0.0             # thrown back after a hit

func setup(owner_world):
	world = owner_world
	game = world.game
	var what: Dictionary = game.options.rise
	name_ = what.name
	tint = what.tint
	seconds = what.seconds
	way = what.way
	z_index = 3
	measure()

func measure():
	match way:
		"below" when world.flat: line = 190 - 144 * part        # under islands: how far below them it still is
		"below":
			var from: float = world.limit.end.y - (0.0 if world.way == "up" else 60.0)
			line = from + 60 - 17.0 * maxf(0, game.clock - 3) + held if world.way == "up" else lerpf(534, 462, part) + held
		"behind": line = world.limit.position.x - 260 + 52.0 * game.clock - held
		"around": line = 8 + 104 * part
		"full": line = part

func step(delta: float):
	part = clampf((game.clock - held) / seconds, 0, 1) if way == "full" else clampf(game.clock / seconds, 0, 1)
	held = maxf(0, held - delta * 6) if way != "full" else held
	measure()
	var stage := int(8 * part)
	if stage > told:
		told = stage
		game.tell("tide", name_)
	if way == "full" and part >= 1:
		held = game.clock
		told = 0
		game.toast("The %s is over your head!" % name_)
		game.safe = 0
		game.hurt(name_)
	elif way in ["around", "behind"] and over(world.me.at) and game.hurt(name_) and game.state == "play":
		if way == "behind":
			held += 240
		else:
			world.me.v = world.me.at.direction_to(world.area.get_center()) * 420

func over(at: Vector2) -> bool:
	match way:
		"below": return not world.flat and at.y + 12 > line
		"behind": return at.x - 14 < line
		"around": return not world.area.grow(-line).has_point(at)
	return false

func color(clear := .72) -> Color:
	return Color(Art.paint(tint), clear)

func _process(_delta):
	queue_redraw()

func _draw():
	if not world or game.view != "2d":
		return
	var t: float = game.clock
	match way:
		"below":
			var from: float = world.limit.position.x - 900
			var to: float = world.limit.end.x + 900
			draw_rect(Rect2(from, line, to - from, 1500), color())
			for i in int((to - from) / 60):
				draw_circle(Vector2(from + 60 * i + 14 * sin(t * 2 + i), line + 7), 17, color())
				draw_line(Vector2(from + 60 * i + 10, line + 20 + 5 * sin(t * 3 + i)), Vector2(from + 60 * i + 34, line + 20 + 5 * sin(t * 3 + i)), Color(1, 1, 1, .5), 3)
		"behind":
			draw_rect(Rect2(line - 1500, -2000, 1500, 4000), color())
			for i in 40:
				draw_circle(Vector2(line - 6 + 9 * sin(t * 5 + i * 2), -900 + 46 * i), 27, color())
		"around":
			var a: Rect2 = world.area
			for r in [Rect2(a.position, Vector2(a.size.x, line)), Rect2(a.position.x, a.end.y - line, a.size.x, line), Rect2(a.position.x, a.position.y + line, line, a.size.y - 2 * line), Rect2(a.end.x - line, a.position.y + line, line, a.size.y - 2 * line)]:
				draw_rect(r, color())
			draw_rect(a.grow(-line - 3 * sin(t * 2)), Color(1, 1, 1, .7), false, 4)
		"full":
			draw_rect(world.area, color(.12 + .4 * part))
			for i in 60:
				var at := Vector2(world.area.position.x + (i * 197) % int(world.area.size.x), world.area.position.y + (i * 89) % int(world.area.size.y))
				draw_line(at + Vector2(8 * sin(t * 2 + i), 0), at + Vector2(20 + 8 * sin(t * 2 + i), 0), Color(1, 1, 1, .2 + .5 * part), 3)
