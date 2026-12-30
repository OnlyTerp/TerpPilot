extends "board.gd"
# A slab swings from side to side. Drop it onto the tower; what hangs over falls off.
@export var need := 12
@export var look := ""
var slabs := []
var x := 0.0
var time := 0.0
var bits := []
const TALL := 34
const COLORS := ["red", "orange", "yellow", "green", "teal", "sky", "blue", "purple", "pink"]

func setup(_index: int):
	slabs = [{"x": 480.0, "w": 260.0}]
	bits.clear()
	time = 0
	game.need = need

func hint() -> String:
	return "Space or click to drop"

func wide() -> float:
	return slabs[-1].w

func place(ahead := 0.0) -> float:
	return 480 + 330 * sin((time + ahead) * (1.5 + .06 * slabs.size() + .12 * game.level) * game.pace)

func tick(delta: float):
	time += delta
	x = place()
	for b in bits:
		b.y += 420 * delta
	bits = bits.filter(func(b): return b.y < 600)
	if not (game.hit_key([KEY_SPACE, KEY_DOWN, KEY_ENTER]) or game.clicked):
		return
	var below: Dictionary = slabs[-1]
	var off: float = x - below.x
	if absf(off) >= below.w:
		game.hurt("miss")
		return
	if absf(off) < 9:
		off = 0
		game.toast("Perfect!")
		game.tell("perfect")
	var w: float = below.w - absf(off)
	if off:
		bits.append({"x": x + signf(off) * w / 2, "w": absf(off), "y": height(slabs.size()), "tint": COLORS[slabs.size() % 9]})
	slabs.append({"x": below.x + off / 2, "w": minf(260, w + (14 if off == 0 else 0))})
	game.take("floor", 1 if off else 3, Vector2(below.x, height(slabs.size() - 1)))
	time = 1.4 if slabs.size() % 2 else 0.0
	if game.got >= game.need:
		game.done()
	elif w < 14:
		game.lose("tiny top")

func height(i: int) -> float:
	return 462.0 - TALL * i + maxf(0, (slabs.size() - 7) * TALL)

func _draw():
	if not game or slabs.is_empty():
		return
	for i in slabs.size():
		if height(i) < 540:
			var r := Rect2(slabs[i].x - slabs[i].w / 2, height(i), slabs[i].w, TALL)
			Art.plate(self, r, Art.paint(COLORS[i % 9]), 6, 3)
			draw_rect(Rect2(r.position + Vector2(6, 5), Vector2(maxf(0, r.size.x - 12), 5)), Color(1, 1, 1, .4))
			if look and slabs[i].w > 40:
				Art.figure(self, look, COLORS[(i + 3) % 9], r.get_center(), 12)
	var top := Rect2(x - wide() / 2, height(slabs.size()) - 26, wide(), TALL)
	Art.plate(self, top, Art.paint(COLORS[slabs.size() % 9]), 6, 3)
	Art.figure(self, game.hero.get("look", "star"), game.hero.get("tint", "gold"), Vector2(x, top.position.y - 24), 22, game.clock)
	for b in bits:
		Art.plate(self, Rect2(b.x - b.w / 2, b.y, b.w, TALL), Art.paint(b.tint), 5, 3)
