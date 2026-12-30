extends Node2D

@export var speed := 64.0
@onready var travel: float = $Right.position.x
@export var tint := Color("e84246")
@export var slime := false
@export var bat := false
@export var dwell := 0
@export var chase := false
var chasing := false
var wait := 0.0
var age := 0.0
var direction := 1
var offset := 0.0

func step(center: Vector2, delta: float, player := Vector2.INF):
	chasing = chase and position.distance_to(player) < 105
	if chasing:
		var goal := clampf(player.x - center.x, -158, 158)
		direction = 1 if goal >= offset else -1
		offset = move_toward(offset, goal, 1.5 * speed * delta)
		wait = 0
	elif wait > 0:
		wait -= delta
		if wait < delta * .5:
			wait = 0
	else:
		var target: float = $Right.position.x if direction > 0 else $Left.position.x
		offset = move_toward(offset, target, speed * delta)
		if offset == target:
			direction *= -1
			wait = dwell
	position = center + Vector2(offset, -16)
	if slime or bat:
		age += delta
		position.y -= 26 if bat else absf(sin(5 * age)) * 22
	queue_redraw()

func _draw():
	var ink := Color("291c34")
	draw_set_transform(Vector2.ZERO, 0, Vector2(direction, 1))
	if bat:
		for side in [-1, 1]:
			var wing := Vector2(32 * side, -14 * sin(12 * age))
			draw_colored_polygon(PackedVector2Array([Vector2.ZERO, wing, Vector2(17 * side, 10)]), ink)
			draw_line(Vector2(side * 5, 0), Vector2(11 * side, -18), ink, 7)
		draw_circle(Vector2.ZERO, 13, ink)
		draw_circle(Vector2.ZERO, 10, tint)
		draw_line(Vector2(0, -3), Vector2(8, 0), Color.WHITE, 4)
		return
	if slime:
		draw_circle(Vector2.ZERO, 17, tint)
		draw_rect(Rect2(-18, 2, 36, 14), tint)
		for i in [-1, 1]:
			draw_circle(Vector2(i * 7, -4), 4, ink)
		return
	for side in [-1, 1]:
		draw_rect(Rect2(10 * side - 4, 8, 9, 8), ink)
		draw_line(Vector2(side * 7, -6), Vector2(side * 13, -21), ink, 4)
	draw_circle(Vector2.ZERO, 17, ink)
	draw_circle(Vector2.ZERO, 14, tint)
	draw_rect(Rect2(-4, -6, 18, 10), ink)
	draw_line(Vector2(1, -5), Vector2(10, 0), Color.WHITE, 3)
