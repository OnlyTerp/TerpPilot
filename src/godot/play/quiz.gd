extends "board.gd"
# A question and up to four answers.
## Each: ask, right, wrong (a list). Without any it makes sums by itself.
@export var questions: Array[Dictionary]
@export var need := 8
## plus, minus, times: what the sums are about
@export var sums := "plus"
var now := {}
var answers := []
var wait := 0.0
var picked := -1
var turn := 0

func setup(_index: int):
	turn = 0
	wait = 0
	game.need = mini(need, questions.size()) if questions else need
	ask()

func ask():
	picked = -1
	if questions:
		now = questions[(turn + game.level * game.need) % questions.size()]
	else:
		var a := dice.randi_range(2, 9 + 4 * game.level)
		var b := dice.randi_range(2, 9 + 3 * game.level)
		var sum_: String = ["plus", "minus", "times"][turn % 3] if sums == "mixed" else sums
		if sum_ == "minus" and b > a:
			var kept := a
			a = b
			b = kept
		var is_ := a * b if sum_ == "times" else a - b if sum_ == "minus" else a + b
		now = {"ask": "%d %s %d = ?" % [a, {"plus": "+", "minus": "-", "times": "x"}[sum_], b], "right": str(is_), "wrong": [str(is_ + 1 + dice.randi_range(0, 2)), str(absi(is_ - 1 - dice.randi_range(0, 1)) + (20 if is_ < 2 else 0)), str(is_ + 10)]}
	turn += 1
	answers = [now.right] + Array(now.get("wrong", []))
	for i in range(answers.size() - 1, 0, -1):
		var k := dice.randi_range(0, i)
		var kept = answers[i]
		answers[i] = answers[k]
		answers[k] = kept

func hint() -> String:
	return "Click the answer, or press 1 to %d" % answers.size()

func card(i: int) -> Rect2:
	return Rect2(150 + 340 * (i % 2), 300 + 92 * (i >> 1), 320, 78)

func help():
	for i in answers.size():
		if answers[i] != now.right and answers.size() > 2:
			answers.remove_at(i)            # one wrong answer less
			return

func tick(delta: float):
	if wait > 0:
		wait -= delta
		if wait <= 0:
			if game.got >= game.need:
				game.done()
			else:
				ask()
		return
	for i in answers.size():
		if game.clicked and card(i).has_point(game.mouse) or game.hit_key([KEY_1 + i]):
			picked = i
			wait = .8
			if answers[i] == now.right:
				game.take("answer", 1, card(i).get_center())
			else:
				game.tell("wrong")
				game.hurt("wrong answer")
			return

func _draw():
	if not game or now.is_empty():
		return
	Art.plate(self, Rect2(110, 84, 740, 186), Color(Art.INK, .93), 20, 4, Art.GOLD)
	Art.figure(self, game.hero.get("look", "owl"), game.hero.get("tint", "brown"), Vector2(186, 176), 44, game.clock)
	draw_multiline_string(ThemeDB.fallback_font, Vector2(256, 160), str(now.ask), HORIZONTAL_ALIGNMENT_LEFT, 560, 38 if str(now.ask).length() < 30 else 25, 3, Art.PAPER)
	for i in answers.size():
		var color := Color("34406e")
		if picked >= 0 and answers[i] == now.right:
			color = Art.TINT.green.darkened(.2)
		elif picked == i:
			color = Art.TINT.red.darkened(.15)
		Art.plate(self, card(i), color, 16, 3)
		Art.words(self, "%d   %s" % [i + 1, answers[i]], card(i).position + Vector2(0, 48), 24 if str(answers[i]).length() < 20 else 17, Art.PAPER, 320)
