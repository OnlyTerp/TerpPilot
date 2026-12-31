extends "board.gd"
# In a row, against the program: drop them in columns, or three in a row on a small board.
## 4 in a row on seven columns, or 3 in a row on a board of nine
@export var row := 4
@export var need := 2
var cells := []
var turn := 1
var wait := 0.0
var over := []
var chosen := 3
var fall := {}

func setup(_index: int):
	game.need = need
	fresh()

func cols() -> int:
	return 7 if row == 4 else 3

func rows() -> int:
	return 6 if row == 4 else 3

func fresh():
	cells.clear()
	for i in cols() * rows():
		cells.append(0)
	turn = 1
	wait = 0
	over.clear()
	fall.clear()

func hint() -> String:
	return ("Click a column, or arrows and Space" if row == 4 else "Click a field, or press 1 to 9") + "   ·   %d wins" % need

func tile() -> float:
	return 68.0 if row == 4 else 132.0

func at(i: int) -> Vector2:
	return Vector2(480, 288) + Vector2(i % cols() - (cols() - 1) / 2.0, floori(i / float(cols())) - (rows() - 1) / 2.0) * tile()

func places() -> Array:
	if row == 3:
		return range(9).filter(func(i): return cells[i] == 0)
	var out := []
	for x in 7:
		for y in range(5, -1, -1):
			if cells[y * 7 + x] == 0:
				out.append(y * 7 + x)
				break
	return out

func line(who: int) -> Array:
	for y in rows():
		for x in cols():
			for way in [Vector2i(1, 0), Vector2i(0, 1), Vector2i(1, 1), Vector2i(1, -1)]:
				var got := []
				for k in row:
					var c: Vector2i = Vector2i(x, y) + way * k
					if Rect2i(0, 0, cols(), rows()).has_point(c) and cells[c.y * cols() + c.x] == who:
						got.append(c.y * cols() + c.x)
				if got.size() == row:
					return got
	return []

func wins(who: int) -> int:
	for i in places():
		cells[i] = who
		var yes := not line(who).is_empty()
		cells[i] = 0
		if yes:
			return i
	return -1

func put(i: int):
	cells[i] = turn
	fall[i] = game.clock
	game.sound.play("bump" if row == 4 else "tick")
	game.tell("put", "you" if turn == 1 else "rival")
	over = line(turn)
	if over or places().is_empty():
		wait = 1.3
		if over and turn == 1:
			game.take("round", 1, at(over[1]))
		elif over:
			game.tell("lost round")
		else:
			game.toast("A draw")
	else:
		wait = .55 if turn == 1 else 0.0
	turn = 3 - turn

func tick(delta: float):
	if wait > 0:
		wait -= delta
		if wait > 0:
			return
		if over or places().is_empty():
			var lost: bool = over.size() > 0 and cells[over[0]] == 2
			if lost:
				game.safe = 0
				game.hurt("rival")
			if game.state == "play":
				if game.got >= game.need:
					game.done()
				else:
					fresh()
			return
	if turn == 2:
		var i := wins(2)
		if i < 0 and dice.randf() < .8:
			i = wins(1)
		if i < 0:
			var free := places()
			i = free[dice.randi_range(0, free.size() - 1)]
		put(i)
		return
	var pick := -1
	if row == 4:
		if game.hit_key([KEY_LEFT]): chosen = posmod(chosen - 1, 7)
		if game.hit_key([KEY_RIGHT]): chosen = posmod(chosen + 1, 7)
		if game.clicked:
			chosen = clampi(int((game.mouse.x - at(0).x) / tile() + .5), 0, 6)
		if game.clicked or game.hit_key([KEY_SPACE, KEY_ENTER, KEY_DOWN]):
			for i in places():
				if i % 7 == chosen:
					pick = i
	else:
		for i in 9:
			if (game.clicked and at(i).distance_to(game.mouse) < tile() * .5 or game.hit_key([KEY_1 + i])) and cells[i] == 0:
				pick = i
	if pick >= 0:
		put(pick)

func _draw():
	if not game or cells.is_empty():
		return
	Art.plate(self, Rect2(at(0) - Vector2.ONE * tile() * .56, Vector2(cols(), rows()) * tile() + Vector2.ONE * tile() * .12), Color("3a56b0") if row == 4 else Color(Art.INK, .9), 18, 4)
	for i in cells.size():
		if row == 4:
			draw_circle(at(i), tile() * .41, Color("24366f"))
		else:
			Art.plate(self, Rect2(at(i) - Vector2.ONE * tile() * .46, Vector2.ONE * tile() * .92), Color("34406e"), 12, 0)
		if cells[i]:
			var part := clampf((game.clock - fall.get(i, 0.0)) * 4, 0, 1)
			var p := at(i) - Vector2(0, (1 - part * part) * 260 if row == 4 else 0.0)
			var glow: bool = over.has(i) and fmod(game.clock, .4) < .2
			draw_circle(p, tile() * .41, Art.INK)
			draw_circle(p, tile() * .37, Art.PAPER if glow else Art.TINT.gold if cells[i] == 1 else Art.TINT.red)
			Art.figure(self, game.hero.get("look", "star") if cells[i] == 1 else "robot", game.hero.get("tint", "teal") if cells[i] == 1 else "grey", p, tile() * .24, game.clock)
	if row == 4 and turn == 1 and wait <= 0:
		Art.figure(self, "bolt", "gold", Vector2(at(chosen).x, 74 + 3 * sin(game.clock * 5)), 9)
