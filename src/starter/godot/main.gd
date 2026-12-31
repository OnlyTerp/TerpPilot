extends Node2D
# Catch the stars, dodge the rocks. Change these numbers here or in the Inspector.
@export var basket_speed := 620.0
@export var fall_speed := 170.0
@export var start_lives := 3

const SIZE := Vector2(860, 560)
var basket := SIZE.x / 2
var things: Array = []
var score := 0
var lives := 0
var wait := 0.0
var playing := false


func _ready() -> void:
	RenderingServer.set_default_clear_color(Color("1a2130"))
	$Message.text = "Star catcher\nPress Space to play. The arrow keys move the basket."


func start() -> void:
	basket = SIZE.x / 2
	things.clear()
	score = 0
	lives = start_lives
	wait = 0.0
	playing = true
	$Message.text = ""


func _unhandled_input(event: InputEvent) -> void:
	if not playing and event.is_action_pressed("ui_accept"):
		start()


func _process(delta: float) -> void:
	if playing:
		move(delta)
	$Score.text = "Stars %d    Lives %d" % [score, lives]
	queue_redraw()


func move(delta: float) -> void:
	basket = clampf(basket + Input.get_axis("ui_left", "ui_right") * basket_speed * delta, 50, SIZE.x - 50)
	var faster := 1.0 + score / 25.0
	wait -= delta
	if wait <= 0:
		things.append({"at": Vector2(randf_range(30, SIZE.x - 30), -20), "rock": randf() < 0.32})
		wait = 0.75 / faster
	var left: Array = []
	for thing in things:
		thing.at.y += fall_speed * faster * delta
		if thing.at.y > SIZE.y - 58 and thing.at.y < SIZE.y - 22 and absf(thing.at.x - basket) < 58:
			if thing.rock:
				lives -= 1
			else:
				score += 1
		elif thing.at.y < SIZE.y + 20:
			left.append(thing)
	things = left
	if lives <= 0:
		playing = false
		$Message.text = "You caught %d\nPress Space to play again." % score


func _draw() -> void:
	for thing in things:
		if thing.rock:
			draw_circle(thing.at, 15, Color("7d8799"))
		else:
			var points := PackedVector2Array()
			for i in 10:
				points.append(thing.at + Vector2.UP.rotated(PI * i / 5) * (7 if i % 2 else 16))
			draw_colored_polygon(points, Color("ffd54a"))
	draw_rect(Rect2(basket - 46, SIZE.y - 44, 92, 26), Color("5cc8ff"))
