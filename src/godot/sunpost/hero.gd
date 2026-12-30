extends CharacterBody2D

@export var speed := 260.0
@export var jump_speed := 485.0
@export var gravity := 1240.0
var jumps := 0
var facing := 1
var stride := 0.0
var coyote := 0.0
var buffer := 0.0

func step(direction: float, jump: bool, double: bool, delta: float):
	if is_on_floor():
		jumps = 0
		coyote = .08
	else:
		coyote = maxf(0.0, coyote - delta)
	velocity.y += gravity * delta
	buffer = .1 if jump else maxf(0, buffer - delta)
	if buffer > 0 and (coyote > 0 or (double and jumps == 1)):
		buffer = 0
		velocity.y = -jump_speed
		jumps += 1
		coyote = 0.0
	velocity.x = direction * speed
	move_and_slide()
	animate(direction, delta)

func animate(direction: float, delta: float):
	if direction:
		facing = signi(int(direction))
		stride += delta * 17.0
	else:
		stride = 0.0
	queue_redraw()

func _draw():
	var ink := Color("232a3e")
	var kick := int(sin(stride) * 4)
	var teal := Color("1fe5bd")
	if get_parent().avatar:
		draw_circle(Vector2.ZERO, 18, ink)
		draw_circle(Vector2.ZERO, 15, teal)
		draw_rect(Rect2(-17, 4, 34, 14), teal)
		for side in [-1, 1]:
			draw_circle(Vector2(side * 6 + facing * 3, -2), 3, ink)
		return
	match get_parent().mode:
		"bricks", "rally", "bounce":
			draw_rect(Rect2(-68, -12, 136, 22), teal)
			draw_rect(Rect2(-48, 4, 96, 6), Color("469d94"))
			return
		"space", "dodge":
			draw_colored_polygon(PackedVector2Array([Vector2(-24, 16), Vector2(0, -26), Vector2(24, 16)]), teal)
			draw_circle(Vector2(0, 1), 7, ink)
			draw_line(Vector2(0, 16), Vector2(0, 26 + kick), Color("ffae58"), 7)
			return
		"river":
			draw_circle(Vector2.ZERO, 18, teal)
			for side in [-1, 1]:
				var eye := Vector2(side * 12, -14)
				draw_circle(eye, 9, teal)
				draw_circle(eye, 5, ink)
				draw_circle(Vector2(side * 17, 11), 7, teal)
			draw_line(Vector2(-8, 5), Vector2(8, 5), ink, 2)
			return
	draw_set_transform(Vector2.ZERO, 0, Vector2(facing, 1))
	for side in [-1, 1]:
		draw_rect(Rect2(side * (6 + kick) - 4, 10, 9, 9), ink)
	draw_rect(Rect2(-11, -7, 22, 21), ink)
	draw_rect(Rect2(-9, -6, 18, 17), Color("1fe5bd"))
	draw_circle(Vector2(0, -12), 14, ink)
	draw_circle(Vector2(0, -12), 11, Color("1fe5bd"))
	draw_rect(Rect2(0, -17, 12, 10), ink)
	draw_rect(Rect2(7, -15, 3, 5), Color.WHITE)
	draw_line(Vector2(-8, -3), Vector2(-23, -6 + kick), Color("ffd35f"), 5)
	draw_rect(Rect2(-11, -5, 22, 5), Color("ff8a42"))
