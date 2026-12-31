extends "board.gd"
# One step at a time: push things onto their places, or slide over the ice.
# In a level: # wall, @ hero, $ to push, . place for it, * something to take, > the way out, space free
@export var maps: PackedStringArray
## For the hint: the way through each level, U D L R
@export var answers: PackedStringArray
## Everything slides until something stops it
@export var ice := false
@export var block := {"name": "crate", "look": "crate", "tint": "orange"}
@export var mark := {"name": "spot", "look": "", "tint": "gold"}
## With colours: which place belongs to each block, in the order of the map, "2,0,1"
@export var pairs: PackedStringArray
## Steps on these hurt and lead nowhere: name, look, tint
@export var danger := {}
@export var prize := {"name": "star", "look": "star", "tint": "gold"}
var map: PackedStringArray
var size := Vector2i.ZERO
var tile := 54.0
var me := Vector2i.ZERO
var boxes := []
var marks := []
var prizes := []
var unlocked := false
var door := Vector2i(-1, -1)
var moves := 0
var past := []
var shown := {}
var went := ""
var mates := []
var traps := []
const HUES := ["red", "sky", "green", "gold", "purple", "orange", "pink", "teal"]

func setup(index: int):
	hearts = false
	map = maps[index % maps.size()].split("|")
	size = Vector2i(map[0].length(), map.size())
	tile = minf(900.0 / size.x, 432.0 / size.y)
	boxes.clear()
	marks.clear()
	prizes.clear()
	traps.clear()
	past.clear()
	shown.clear()
	went = ""
	moves = 0
	unlocked = false
	door = Vector2i(-1, -1)
	for y in size.y:
		for x in size.x:
			var c := Vector2i(x, y)
			match map[y][x]:
				"@": me = c
				"$": boxes.append(c)
				".": marks.append(c)
				"*": prizes.append(c)
				">": door = c
				"^": traps.append(c)
				"&":
					boxes.append(c)
					marks.append(c)
	mates = Array(pairs[index % pairs.size()].split(",")).map(func(n): return int(n)) if pairs else []
	hero = at(me)
	count()

func at(c) -> Vector2:
	return Vector2(480, 284) + (Vector2(c) - Vector2(size - Vector2i.ONE) / 2.0) * tile

func wall(c: Vector2i) -> bool:
	return c.x < 0 or c.y < 0 or c.x >= size.x or c.y >= size.y or map[c.y][c.x] == "#"

func hint() -> String:
	return "Arrows %s   ·   Z undo   ·   R again" % ("slide" if ice else "push")

func left_over() -> int:
	return (answers[game.level % answers.size()].length() * 3 >> 1) + 8 - moves

func counters() -> Array:
	return ["Moves left %d" % maxi(0, left_over())] if game.options.get("limit") else ["Moves %d" % moves]

func help():
	var way: String = answers[game.level % answers.size()]
	if way.begins_with(went) and went.length() < way.length():
		game.toast("Go %s" % {"U": "up", "D": "down", "L": "left", "R": "right"}[way[went.length()]])
	else:
		game.toast("Go back with Z or R, then ask again")

func count():
	if marks.size():
		game.need = marks.size()
		game.got = marks.filter(func(m): return boxes.has(m)).size() if mates.is_empty() else range(boxes.size()).filter(func(i): return boxes[i] == marks[mates[i]]).size()

func tick(delta: float):
	hero = hero.move_toward(at(me), (1300 if ice else 560) * delta)
	if hero != at(me):
		stride += delta * 14
	if game.hit_key([KEY_Z, KEY_U, KEY_BACKSPACE]) and past.size():
		var last: Array = past.pop_back()
		me = last[0]
		boxes = last[1]
		var undone: int = last[2].size() - prizes.size()
		prizes = last[2]
		game.score -= undone
		if not marks.size():
			game.got -= undone
		moves = maxi(0, moves - 1)
		went = went.left(-1)
		game.sound.play("click", .8)
		game.tell("undo")
		count()
		return
	var way := Vector2i.ZERO
	for pair in [[[KEY_LEFT, KEY_A], Vector2i.LEFT], [[KEY_RIGHT, KEY_D], Vector2i.RIGHT], [[KEY_UP, KEY_W], Vector2i.UP], [[KEY_DOWN, KEY_S], Vector2i.DOWN]]:
		if game.hit_key(pair[0]):
			way = pair[1]
	if not way or hero.distance_to(at(me)) > tile * .5:
		return
	if way.x:
		face = way.x
	if traps.has(me + way):
		game.sound.play("hurt")
		game.shake(6)
		game.burst(at(me + way), "red", 12)
		game.tell("hurt", danger.name)
		hero = at(me) + Vector2(way) * tile * .4
		return
	var old := [me, boxes.duplicate(), prizes.duplicate()]
	var pushed := false
	var gone := 0
	while true:
		var next := me + way
		if wall(next):
			break
		var box := boxes.find(next)
		if box >= 0:
			var to := next + way
			if pushed or wall(to) or boxes.has(to) or traps.has(to):
				break
			while ice and not wall(to + way) and not boxes.has(to + way) and not marks.has(to):
				to += way
			boxes[box] = to
			pushed = true
			if ice:
				break
		me = next
		gone += 1
		if prizes.has(me):
			prizes.erase(me)
			game.take(prize.name, 1, at(me), marks.is_empty())
		if not ice or me == door and prizes.is_empty() and game.got >= game.need:
			break
	if not gone and not pushed:
		game.sound.play("bump", .7)
		return
	past.append(old)
	moves += 1
	went += {Vector2i.UP: "U", Vector2i.DOWN: "D", Vector2i.LEFT: "L", Vector2i.RIGHT: "R"}[way]
	game.sound.play("bump" if pushed else "tick", 1.2)
	game.tell("push" if pushed else "move")
	var before: int = game.got
	count()
	if marks.size() and game.got > before:
		game.sound.play("take")
		game.burst(at(me + way), "gold", 12)
		game.tell("place", block.name)
	if door.x >= 0 and not unlocked and game.got >= game.need and prizes.is_empty():
		unlocked = true
		game.sound.play("open")
		game.toast("The %s is open!" % game.goal.get("name", "door"))
		game.tell("opened", game.goal.get("name", "door"))
	if game.got >= game.need and prizes.is_empty() and (door.x < 0 or me == door):
		if door.x >= 0:
			game.tell("reach", game.goal.get("name", "door"))
		game.add(maxi(1, 60 - moves))
		game.tell("solved")
		game.done()

func _draw():
	if not game or map.is_empty():
		return
	var place: String = game.theme
	var light := Color("cfeaf7") if ice else Art.shade(place, 4).lightened(.25)
	draw_rect(Rect2(at(Vector2i.ZERO) - Vector2.ONE * tile / 2, Vector2(size) * tile).grow(9), Color(Art.INK, .85))
	for y in size.y:
		for x in size.x:
			var c := Vector2i(x, y)
			var r := Rect2(at(c) - Vector2.ONE * tile / 2, Vector2.ONE * tile)
			if wall(c):
				Art.plate(self, r, Color("6f9cc4") if ice else Art.shade(place, 5), 7, 2)
				Art.plate(self, Rect2(r.position + Vector2(4, 3), r.size - Vector2(8, 12)), Color("a3cbe6") if ice else Art.shade(place, 5).lightened(.22), 5, 0)
			else:
				draw_rect(r, light if (x + y) % 2 else light.darkened(.06))
				if ice and (x * 3 + y) % 4 == 0:
					draw_line(r.position + Vector2(10, 16), r.position + Vector2(20, 8), Color(1, 1, 1, .8), 3)
	for m in marks:
		if mates:
			draw_circle(at(m), tile * .46, Art.INK)
			draw_circle(at(m), tile * .4, Art.paint(HUES[mates.find(marks.find(m)) % 8]))
			draw_circle(at(m), tile * .28, Art.INK)
		elif mark.look:
			Art.figure(self, mark.look, mark.tint, at(m), tile * .4, game.clock)
		else:
			draw_circle(at(m), tile * .4, Art.INK)
			draw_circle(at(m), tile * .34, Art.TINT.gold)
			draw_circle(at(m), tile * .2, light)
	if door.x >= 0:
		Art.figure(self, game.goal.get("look", "door"), game.goal.get("tint", "gold") if prizes.is_empty() else "grey", at(door), tile * .46, game.clock)
	for t in traps:
		Art.figure(self, danger.look, danger.tint, at(t), tile * .4, game.clock)
	for p in prizes:
		Art.figure(self, prize.look, prize.tint, at(p), tile * .32, game.clock)
	for i in boxes.size():
		var to := at(boxes[i])
		shown[i] = shown.get(i, to).move_toward(to, 14)
		if boxes[i] == marks[mates[i]] if mates else marks.has(boxes[i]):
			draw_circle(shown[i], tile * .5, Color(1, .95, .5, .5))
		Art.figure(self, block.look, HUES[i % 8] if mates else block.tint, shown[i], tile * .4, game.clock)
	player(tile * .43)
