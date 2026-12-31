extends Node2D
# Something to stand on, or a wall. Move it and change its size in the level scene.
const Art := preload("art.gd")
@export var size := Vector2(300, 220)
## still, lift, slide, swing, crumble, bounce, ice, wall, door
@export var does := "still"
## ground, plank, cloud, stone, wood, ice, leaf, moon, hedge, island
## What a swaying one is: a log, a boat. Empty is a plate
@export var raft := ""
@export var look := "ground"
@export var tint := ""
## A figure from looks.gd that is on every platform: a cookie, a book. Empty is none
@export var figure := ""
@export var figure_tint := "red"
## Only seen from above or in 3D: how high its top is
@export var top := 0.0
@export var sway := 56.0
@export var phase := 0.0
var world
var base := Vector2.ZERO
var stood := -9.0

func setup(owner_world):
	world = owner_world
	base = position

func gone(ahead := 0.0) -> bool:
	var now: float = world.game.clock + ahead - stood
	return does == "crumble" and stood >= 0 and now > .75 and now < 3.2 or does == "door" and world.unlocked() or does == "shutter" and fposmod(world.game.clock + ahead + phase, 3.4) > 1.5

func way(ahead := 0.0) -> Vector2:
	var turn: float = (world.game.clock + ahead) * 1.5 + phase
	if does == "swing":
		return Vector2(sway * 1.25 * sin(turn), -sway * .5 * sin(turn) * sin(turn))
	return Vector2(0, sway * sin(turn)) if does == "lift" else Vector2(sway * sin(turn), 0) if does == "slide" else Vector2.ZERO

func rect(ahead := 0.0) -> Rect2:
	var at := base + way(ahead)
	return Rect2(at - Vector2(size.x / 2, size.y / 2 if world.flat else 0.0), size)

func solid() -> bool:
	return does in ["wall", "door", "shutter"] or not world.flat and size.y > 70

func _process(_delta):
	if not world:
		return
	position = base + way()
	var was := visible
	visible = not gone()
	if does == "shutter" and was != visible and base.distance_to(world.me.at) < 420:
		world.game.sound.play("open", 1.4 if visible else 1.8)
	if does == "crumble" and stood >= 0 and visible and world.game.clock - stood < 1:
		position.x += 2 * sin(world.game.clock * 60)
	queue_redraw()

func _draw():
	if not world or world.game.view != "2d":
		return
	var place: String = world.game.theme
	var grass := Art.shade(place, 4) if not tint else Art.paint(tint)
	var soil := Art.shade(place, 5)
	var deep := Art.shade(place, 6)
	var w := size.x
	var r := Rect2(Vector2(-w / 2, -size.y / 2 if world.flat else 0.0), size)
	if world.flat:
		_flat(r, grass, soil, deep)
		return
	if does == "wall" and Art.FIGURES.has(look):
		Art.figure(self, look, tint if tint else "orange", Vector2(0, size.y / 2), size.y * .54)
		return
	if does == "bounce":
		# A big mushroom
		Art.plate(self, Rect2(-size.x * .14, 14, size.x * .28, 52), Art.TINT.skin, 9, 3)
		var cap := PackedVector2Array()
		for i in 21:
			cap.append(Vector2(-cos(i * PI / 20) * size.x * .5, 27 - sin(i * PI / 20) * 27))
		draw_colored_polygon(cap, Art.INK)
		for i in cap.size():
			cap[i] = cap[i] * Vector2(.965, .8) + Vector2(0, 3.5)
		draw_colored_polygon(cap, Art.TINT.red)
		for i in 3:
			draw_circle(Vector2((i - 1) * size.x * .26, 14 - 3 * (i % 2)), 5.5, Art.PAPER)
		return
	if does == "swing":
		# A board that hangs from two ropes, high up on a branch
		var hook := base - position + Vector2(0, -250)
		for side in [-1, 1]:
			draw_line(hook + Vector2(side * 26, 0), Vector2(side * (w / 2 - 14), 6), Art.INK, 7)
			draw_line(hook + Vector2(side * 26, 0), Vector2(side * (w / 2 - 14), 6), Color("d9b27c"), 4)
		Art.plate(self, Rect2(hook + Vector2(-60, -14), Vector2(120, 18)), Art.TINT.brown, 8, 3)
		Art.plate(self, Rect2(r.position, Vector2(w, 18)), Art.TINT.skin, 7, 3)
		return
	if raft and does == "slide":
		if raft in ["log", "boat", "leaf", "cloud", "whale", "turtle"]:
			Art.figure(self, raft, "brown", Vector2(0, 15), size.x * .5, 0)
			return
		var many := maxi(1, int(size.x / 50))
		for i in many:
			Art.figure(self, raft, "brown", Vector2((i + .5) * size.x / many - size.x / 2, size.x / many * .42), size.x / many * .5, 0)
		return
	match look:
		"cloud":
			for i in ceili(w / 34):
				draw_circle(Vector2(r.position.x + 17 + i * (w - 34) / maxf(1, ceili(w / 34) - 1), 17), 23, Art.INK)
			draw_rect(Rect2(r.position.x + 14, 8, w - 28, 26), Art.INK)
			for i in ceili(w / 34):
				draw_circle(Vector2(r.position.x + 17 + i * (w - 34) / maxf(1, ceili(w / 34) - 1), 17), 19.5, Color.WHITE if not tint else grass)
			draw_rect(Rect2(r.position.x + 14, 2, w - 28, 28), Color.WHITE if not tint else grass)
		"leaf":
			draw_colored_polygon(PackedVector2Array([Vector2(r.position.x - 5, 0), Vector2(r.end.x + 5, 0), Vector2(r.end.x - 22, 27), Vector2(r.position.x + 22, 27)]), Art.INK)
			draw_colored_polygon(PackedVector2Array([Vector2(r.position.x + 1, 3), Vector2(r.end.x - 1, 3), Vector2(r.end.x - 24, 23), Vector2(r.position.x + 24, 23)]), Art.TINT.green if not tint else grass)
			draw_line(Vector2(r.position.x + 12, 9), Vector2(r.end.x - 12, 9), Art.TINT.green.lightened(.35), 4)
		"moon":
			Art.plate(self, Rect2(r.position, Vector2(w, minf(size.y, 60))), Color("cfd3ea"), 26, 3)
			for i in int(w / 60):
				draw_circle(Vector2(r.position.x + 34 + 60 * i, 22 + 9 * (i % 2)), 9, Color("a9aed0"))
		"pancake":
			for row in 3:
				var y := 15.0 - 8 * row
				Art.plate(self, Rect2(r.position.x + 5 * row - 4, y, w + 8 - 10 * row, 14), [Color("c77f3c"), Color("dd9a50"), Color("f3c47c")][row], 7, 3)
			for i in int(w / 44):
				var x := r.position.x + 26 + 44 * i
				draw_line(Vector2(x, 2), Vector2(x, 12 + 7 * (i % 2)), Color("a5561f"), 7)
			Art.plate(self, Rect2(-13, -7, 26, 10), Art.TINT.yellow, 3, 2)
		"island":
			# Earth that hangs in the air: grass on top, and it gets narrow below
			var under := PackedVector2Array([Vector2(r.position.x, 12), Vector2(r.end.x, 12)])
			for i in range(9, -1, -1):
				var x := r.position.x + w * (.08 + .84 * i / 9.0)
				under.append(Vector2(x, 34 + (size.y + minf(w, 260) * .2 - 34) * sin(PI * (i + .6) / 10.2) + 7 * (i % 2)))
			draw_colored_polygon(under, soil)
			under.append(under[0])
			draw_polyline(under, Art.INK, 3)
			for i in int(w / 62):
				Art.plate(self, Rect2(r.position.x + w * .5 - 31 * int(w / 62) + 62 * i + 18, 34 + 10 * (i % 2), 22, 12), deep, 5, 0)
			Art.plate(self, Rect2(r.position, Vector2(w, 21)), grass, 10, 3)
			for i in int(w / 26):
				draw_circle(Vector2(r.position.x + 14 + 26 * i, 19), 7, grass)
		"plank", "wood":
			var tall := minf(size.y, 34) if size.y < 71 else size.y
			Art.plate(self, Rect2(r.position, Vector2(w, tall)), soil if tall > 40 else Art.TINT.brown, 8, 3)
			Art.plate(self, Rect2(r.position, Vector2(w, 17)), grass if tint or tall > 40 else Art.TINT.skin, 8, 3)
			for i in int(w / 74):
				draw_line(Vector2(r.position.x + 74 * (i + 1), 3), Vector2(r.position.x + 74 * (i + 1), 14), Art.INK, 2)
		"stone":
			Art.plate(self, r, Color("7d86a6"), 6, 3)
			for row in mini(6, int(size.y / 36) + 1):
				for i in int(w / 58) + 1:
					var x := r.position.x + 5 + 58 * i - 29 * (row % 2)
					var from := maxf(x, r.position.x + 4)
					var to := minf(x + 52, r.end.x - 4)
					if to - from > 8 and 4 + 36 * row + 26 < size.y:
						draw_rect(Rect2(from, 5 + 36 * row, to - from, 27), Color("a7b0cb") if row == 0 else Color("8d96b5"))
		"ice":
			Art.plate(self, r, Color("8fd0ee"), 8, 3)
			draw_rect(Rect2(r.position + Vector2(3, 3), Vector2(w - 6, 10)), Color.WHITE)
			for i in int(w / 60):
				draw_line(Vector2(r.position.x + 20 + 60 * i, 24), Vector2(r.position.x + 38 + 60 * i, minf(size.y, 60) - 8), Color(1, 1, 1, .6), 4)
		_:
			Art.plate(self, r, soil, 12, 3)
			for i in int(w / 40):
				var x := r.position.x + 14 + 40 * i
				for row in int(size.y / 48):
					if (i * 7 + row * 3) % 4 < 2:
						Art.plate(self, Rect2(x, 34 + 48 * row, 22, 12), deep, 5, 0)
			Art.plate(self, Rect2(r.position, Vector2(w, 21)), grass, 10, 3)
			for i in int(w / 26):
				draw_circle(Vector2(r.position.x + 14 + 26 * i, 19), 7, grass)
	if figure and does == "still":
		for i in maxi(1, int(w / 96)):
			var at := Vector2((i + .5) * w / maxi(1, int(w / 96)) - w / 2, 27 if size.y < 71 else 44)
			Art.figure(self, figure, figure_tint, at, 19)
	if does in ["lift", "slide"]:
		for side in [-1, 1]:
			var way_to := Vector2(0, 7) if does == "lift" else Vector2(7, 0)
			draw_line(Vector2(0, 11) + way_to * side * .5, Vector2(0, 11) + way_to * side * 1.4, Art.INK, 5)
	elif does == "crumble":
		for i in 3:
			draw_polyline(PackedVector2Array([Vector2(-w / 3 + i * w / 3, 2), Vector2(-w / 3 + 8 + i * w / 3, 11), Vector2(-w / 3 - 3 + i * w / 3, 18)]), Art.INK, 2)

func _flat(r: Rect2, grass: Color, soil: Color, _deep: Color):
	if does == "door":
		Art.plate(self, r, Art.TINT.orange, 6, 4)
		Art.figure(self, "key", "gold", Vector2.ZERO, 13)
	elif does == "shutter":
		Art.plate(self, r, Art.TINT.sky, 6, 4)
		draw_line(Vector2(0, -r.size.y / 2 + 6) if r.size.x > r.size.y else Vector2(-r.size.x / 2 + 3, 0), Vector2(0, r.size.y / 2 - 6) if r.size.x > r.size.y else Vector2(r.size.x / 2 - 3, 0), Art.INK, 4)
	elif does == "wall" and Art.FIGURES.has(look):
		draw_circle(Vector2(0, r.size.y * .4), r.size.x * .55, Color(0, 0, 0, .18))
		Art.figure(self, look, tint if tint else "grey", Vector2(0, -r.size.y * .1), maxf(r.size.x, r.size.y) * .66)
	elif does == "wall":
		match look:
			"hedge":
				Art.plate(self, r, Art.TINT.green.darkened(.25), 9, 3)
				for i in maxi(1, int(r.size.x / 22)):
					for k in maxi(1, int(r.size.y / 22)):
						draw_circle(r.position + Vector2(11 + 22 * i, 9 + 22 * k), 9, Art.TINT.green.darkened(.1 + .06 * ((i + k) % 2)))
			"wood":
				Art.plate(self, r, Art.TINT.brown, 7, 3)
				Art.plate(self, Rect2(r.position + Vector2(5, 4), r.size - Vector2(10, 14)), Art.TINT.skin.darkened(.1), 5, 0)
			_:
				Art.plate(self, r, soil, 7, 3)
				Art.plate(self, Rect2(r.position + Vector2(4, 4), r.size - Vector2(8, 14)), soil.lightened(.2), 5, 0)
	else:
		Art.plate(self, r, grass, 10, 3)
		draw_rect(Rect2(r.position + Vector2(8, 8), r.size - Vector2(16, 16)), grass.lightened(.1))
