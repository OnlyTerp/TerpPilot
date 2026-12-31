extends "board.gd"
# Watch and listen, then do the same. One more each time.
@export var need := 6
@export var looks: PackedStringArray = ["star", "heart", "leaf", "gem"]
@export var tints: PackedStringArray = ["gold", "red", "green", "sky"]
var row := []
var show_at := 0
var time := 0.0
var showing := true
var step_ := 0
var lit := -1
var lit_left := 0.0

func setup(_index: int):
	game.need = need
	row.clear()
	longer()

func longer():
	row.append(dice.randi_range(0, 3))
	again()

func again():
	showing = true
	show_at = 0
	time = .7
	step_ = 0
	lit = -1

func hint() -> String:
	return "Watch..." if showing else "Your turn: click, or press 1 to 4"

func pad(i: int) -> Rect2:
	return Rect2(275 + 210 * (i % 2), 82 + 208 * (i >> 1), 200, 198)

func light(i: int):
	lit = i
	lit_left = .34
	game.sound.play("take", [.75, 1.0, 1.25, 1.5][i])

func tick(delta: float):
	lit_left -= delta
	if lit_left <= 0:
		lit = -1
	if showing:
		time -= delta * game.pace
		if time <= 0:
			if show_at == row.size():
				showing = false
				return
			light(row[show_at])
			show_at += 1
			time = .56
		return
	for i in 4:
		if game.clicked and pad(i).has_point(game.mouse) or game.hit_key([KEY_1 + i]):
			light(i)
			if i != row[step_]:
				game.tell("wrong")
				if game.hurt("wrong one") and game.state == "play":
					again()
				return
			step_ += 1
			if step_ == row.size():
				game.take("round", row.size(), pad(i).get_center())
				if game.got >= game.need:
					game.done()
				else:
					longer()
			return

func _draw():
	if not game:
		return
	Art.plate(self, Rect2(262, 70, 436, 430), Color(Art.INK, .9), 26, 0)
	for i in 4:
		var color := Art.paint(tints[i])
		Art.plate(self, pad(i), color if lit == i else color.darkened(.42), 24, 4, Art.PAPER if lit == i else Art.INK)
		Art.figure(self, looks[i], "white" if lit == i else tints[i], pad(i).get_center(), 58 if lit == i else 48, game.clock)
	Art.figure(self, game.hero.get("look", "robot"), game.hero.get("tint", "teal"), Vector2(130, 300), 64, game.clock)
	Art.words(self, "Watch" if showing else "Your turn", Vector2(40, 408), 24, Art.PAPER, 180, 7)
