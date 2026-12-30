extends Node2D

@export var speed := 64.0
@export var travel := 42.0
@export var tint := Color("e84246")
var direction := 1
var offset := 0.0

func step(center: Vector2, delta: float):
	offset = move_toward(offset, direction * travel, speed * delta)
	if absf(offset) >= travel:
		direction *= -1
	position = center + Vector2(offset, -16)
	queue_redraw()

func _draw():
	var ink := Color("291c34")
	draw_set_transform(Vector2.ZERO, 0, Vector2(direction, 1))
	for side in [-1, 1]:
		draw_rect(Rect2(10 * side - 4, 8, 9, 8), ink)
		draw_line(Vector2(side * 7, -6), Vector2(side * 13, -21), ink, 4)
	draw_circle(Vector2.ZERO, 17, ink)
	draw_circle(Vector2.ZERO, 14, tint)
	draw_rect(Rect2(-4, -6, 18, 10), ink)
	draw_line(Vector2(1, -5), Vector2(10, 0), Color.WHITE, 3)
