extends Node2D

const INK := Color("192034")
@onready var game = get_parent().get_parent()

func _ready():
	if game.is_in_group("sunpost_game"):
		game.status_changed.connect(queue_redraw)

func _draw():
	if game.state == "title":
		return
	var font := ThemeDB.fallback_font
	match name:
		"Points":
			var total := "Score   %d" % game.score
			if game.shop:
				total = "Wallet   %d" % game.wallet()
			draw_string(font, Vector2(417, 37), total, HORIZONTAL_ALIGNMENT_LEFT, -1, 19, Color("fff3dd"))
		"Health":
			draw_string(font, Vector2(700, 37), "Lives   %d" % game.hp, HORIZONTAL_ALIGNMENT_LEFT, -1, 19, Color("fff3dd"))
			draw_rect(Rect2(700, 44, 92, 5), Color("73454f"))
			draw_rect(Rect2(700, 44, 92.0 * game.hp / maxi(game.hp, game.lives), 5), Color("1fe5bd"))
		"Dialogue":
			if game.state != "talk":
				return
			draw_rect(Rect2(192, 106, 576, 148), INK)
			draw_string(font, Vector2(220, 145), "Gatekeeper", HORIZONTAL_ALIGNMENT_LEFT, -1, 22, Color("ffd35f"))
			var message := "Gather the treasures to open the gate." if game.coins else "Watch the gaps and head for the gold flag."
			draw_string(font, Vector2(220, 184), message, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color.WHITE)
			draw_string(font, Vector2(220, 226), "Enter    ·    Continue", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("1fe5bd"))
