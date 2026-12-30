extends Node2D
# A real 3D camera, walking along the lantern court. The overlay is our compass.
var game
var hint := "WASD to walk   ·   Q / E to look   ·   Find the gold gate"
var markers := []
var distance := 0.0
var end_z := 0.0
@onready var player: CharacterBody3D = $Walker

func block(p: Vector3, size: Vector3, color: String) -> MeshInstance3D:
	var part := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = size
	var surface := StandardMaterial3D.new()
	surface.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	surface.albedo_color = Color(color)
	mesh.material = surface
	part.mesh = mesh
	part.position = p
	$Court.add_child(part)
	return part

func prepare(run):
	game = run
	game.hero.hide()
	game.get_node("Sky").hide()
	game.spawn = Vector2.ZERO
	for node in $Court.get_children():
		node.free()
	markers.clear()
	end_z = -maxf(14, game.coins * 3 + 3)
	for i in ceili(-end_z / 2) + 4:
		var z := 4.0 - 2 * i
		block(Vector3(0, -.08, z), Vector3(6, .16, 2), "43425a" if i % 2 else "353e58")
		for sign_x in [-1, 1]:
			block(Vector3(3 * sign_x, 1.5, z), Vector3(.25, 3, 2), "885571" if i % 2 else "723e56")
			block(Vector3(2.8 * sign_x, 1.6, z), Vector3(.24, .48, .24), "ffd35f")
	for i in game.coins:
		var marker := block(Vector3(0, 1.3, -3 * (i + 1)), Vector3(.42, .42, .12), "ffd35f")
		marker.rotation.z = PI / 4
		markers.append(marker)
	block(Vector3(0, 1.5, end_z - .7), Vector3(6, 3, .25), "221e31")
	for x in [-1, 1]:
		block(Vector3(x, 1.3, end_z), Vector3(.18, 2.6, .18), "ffd35f")
	block(Vector3(0, 2.66, end_z), Vector3(2.18, .2, .18), "ffd35f")
	block(Vector3(0, .03, 2.8), Vector3(6, .1, 1.6), "e84246")

func reset():
	player.position = Vector3(0, 1.5, 0)
	player.rotation = Vector3.ZERO
	distance = 0.0
	queue_redraw()

func step(dx: int, dy: int, delta: float):
	player.rotate_y(-game.axis(KEY_Q, KEY_E, KEY_Q, KEY_E) * delta * 1.1)
	var walk := player.basis * Vector3(dx, 0, dy).normalized() * 4.8 * delta
	player.position = (player.position + walk).clamp(Vector3(-2.6, 1.5, end_z), Vector3(2.6, 1.5, 3))
	distance += walk.length()
	game.hero.position = Vector2(player.position.x, player.position.z) * 30
	for marker in markers:
		marker.rotate_y(delta * 1.75)
		if marker.visible and player.position.distance_to(marker.position) < .85:
			marker.hide()
			game.take()
	if player.position.z >= 2:
		game.die("lava")
	elif player.position.z <= end_z + .5 and absf(player.position.x) < 1 and game.collected == game.coins:
		game.complete()
	queue_redraw()

func _draw():
	var hand := Vector2(545 + 20 * sin(distance * 4), 450)
	draw_rect(Rect2(hand, Vector2(86, 65)), Color("232a3e"))
	draw_rect(Rect2(hand + Vector2(10, 8), Vector2(66, 29)), Color("1fe5bd"))
	draw_circle(Vector2(480, 270), 3, Color.WHITE)
