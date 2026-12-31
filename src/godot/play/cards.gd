extends "board.gd"
# Turn two cards over at a time and find what belongs together.
@export var looks: PackedStringArray = ["apple", "star", "fish", "gem", "cat", "flower"]
@export var tints: PackedStringArray = ["red", "gold", "orange", "sky", "purple", "pink"]
@export var pairs := 6
var cards := []
var open := []
var close_in := 0.0
var turns := 0
var chosen := 0
var cols := 4

func setup(index: int):
	hearts = false
	var many := mini(looks.size(), pairs + index * 2)
	cards.clear()
	open.clear()
	turns = 0
	chosen = 0
	for i in many:
		cards.append({"kind": i, "up": false, "found": false, "turn": 0.0})
		cards.append({"kind": i, "up": false, "found": false, "turn": 0.0})
	for i in range(cards.size() - 1, 0, -1):
		var k := dice.randi_range(0, i)
		var kept: Dictionary = cards[i]
		cards[i] = cards[k]
		cards[k] = kept
	cols = ceili(cards.size() / 3.0) if cards.size() > 8 else 4
	game.need = many

func box(i: int) -> Rect2:
	var rows := ceili(float(cards.size()) / cols)
	var h := minf(134, 420.0 / rows - 10)
	var w := minf(h * .85, 900.0 / cols - 12)
	var all := Vector2(cols * (w + 12), rows * (h + 10))
	return Rect2(Vector2(480, 286) - all / 2 + Vector2((i % cols) * (w + 12) + 6, floori(i / float(cols)) * (h + 10) + 5), Vector2(w, h))

func hint() -> String:
	return "Click a card, or arrows and Space"

func counters() -> Array:
	return ["Turns %d" % turns]

func help():
	# Marks a card that belongs to the open one, or any that is not found yet
	for i in cards.size():
		if not cards[i].found and not cards[i].up and (open.is_empty() or cards[i].kind == cards[open[0]].kind):
			chosen = i
			return

func tick(delta: float):
	for card in cards:
		card.turn = move_toward(card.turn, 1.0 if card.up or card.found else 0.0, delta * 6)
	if close_in > 0:
		close_in -= delta
		if close_in <= 0:
			for i in open:
				cards[i].up = false
			open.clear()
		return
	for pair in [[KEY_LEFT, -1], [KEY_RIGHT, 1], [KEY_UP, -cols], [KEY_DOWN, cols]]:
		if game.hit_key([pair[0]]):
			chosen = posmod(chosen + pair[1], cards.size())
	var pick := chosen if game.hit_key([KEY_SPACE, KEY_ENTER]) else -1
	if game.clicked:
		for i in cards.size():
			if box(i).has_point(game.mouse):
				pick = i
				chosen = i
	if pick < 0 or cards[pick].up or cards[pick].found:
		return
	cards[pick].up = true
	open.append(pick)
	game.sound.play("tick")
	game.tell("flip")
	if open.size() < 2:
		return
	turns += 1
	if cards[open[0]].kind == cards[open[1]].kind:
		for i in open:
			cards[i].found = true
		game.take(looks[cards[pick].kind], maxi(1, 10 - floori(turns / 3.0)), box(pick).get_center())
		open.clear()
		if game.got >= game.need:
			game.done()
	else:
		close_in = .75
		game.tell("wrong")

func _draw():
	if not game:
		return
	for i in cards.size():
		var card: Dictionary = cards[i]
		var r := box(i)
		var wide := absf(1 - 2 * card.turn)
		var part := Rect2(r.get_center() - Vector2(r.size.x * maxf(.06, wide) / 2, r.size.y / 2), Vector2(r.size.x * maxf(.06, wide), r.size.y))
		if i == chosen and not card.found:
			Art.plate(self, part.grow(5), Art.GOLD, 14, 0)
		if card.turn > .5:
			Art.plate(self, part, Art.PAPER if not card.found else Color("d9f7dd"), 12, 3)
			if wide > .5:
				Art.figure(self, looks[card.kind], tints[card.kind], r.get_center(), r.size.x * .34, game.clock)
		else:
			Art.plate(self, part, Art.paint(game.hero.get("tint", "teal")).darkened(.12), 12, 3)
			if wide > .5:
				Art.plate(self, part.grow(-9), Art.paint(game.hero.get("tint", "teal")), 8, 0)
				Art.figure(self, game.hero.get("look", "star"), "white", r.get_center(), r.size.x * .24)
