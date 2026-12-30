extends Node2D

signal status_changed
@export var pickup_scene: PackedScene
@export var goal_scene: PackedScene
@export var checkpoint_scene: PackedScene
@export var spikes_scene: PackedScene
@export var guide_scene: PackedScene
@export var shop_scene: PackedScene
@export var parallax := false
@export var shop := false
@export var dialogue := false
@export var saving := false
@export var unlock := false
@export var price := 1
@export var checkpoint_at := 0
@export var dialogue_at := 0
@export var shop_at := 0
var goal
var trap
var merchant
var guide
var posts := []
var use_item := false
var goal_hit := false
var spent := 0
var can_load := false

@export var levels: Array[PackedScene]
@export var coins := 0
@export var worth := 1
@export var pickup := "coin"
@export var lives := 1
@export var timer := 0
@export var checkpoint := 0
@export var door := false
@export var spikes := false
@export var lava := false
@export var moving := false
@export var double := false
@export var auto_retry := false
@export var mode := "trail"
@export var level_select := false
@export var avatar := false
@export var floating := false
@export var stone := false
@export var high := false
@export var prompt := false
@export var best := false
var high_score := 0
@export var glow := false
@export var walls := false
@export var fade := false
@export var patrol_scene: PackedScene
@export var menu_scene: PackedScene
@export var guards := 0
@export var speed := 64
@export var accelerate := 5
@export var stomp := false
@export var tint := "red"

@onready var hero = $Player
@onready var trail := mode in ["trail", "runner"]
@onready var maze := mode in ["maze", "cave"]
@onready var arcade = get_node_or_null("Arcade")
var level := 0
var state := "play"
var hp := 1
var score := 0
var collected := 0
var elapsed := 0.0
var left := 0.0
var spawn := Vector2.ZERO
var saved := 0
var cause := ""
var islands := []
var pickups := []
var patrols := []
var finish := Vector2.ZERO
var pressed := {}
var jump := false
var down_time := 0.0
var menu
@onready var action: Button = $HUD/Pause/Action
@onready var restart: Button = $HUD/Pause/Restart
@onready var leave: Button = $HUD/Pause/Leave
@onready var title: Button = $HUD/Pause/Title
var chime := AudioStreamPlayer.new()

func _ready():
	get_window().content_scale_size = Vector2i(960, 540)
	get_window().content_scale_mode = Window.CONTENT_SCALE_MODE_VIEWPORT
	get_window().content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	for button in [action, restart, leave, title]:
		button.size = Vector2(220, 46)
		button.add_theme_font_size_override("font_size", 18)
	action.position = Vector2(370, 270)
	action.pressed.connect(resume)
	restart.position = Vector2(370, 327)
	restart.text = "Restart   ·   R"
	restart.pressed.connect(begin)
	title.position = Vector2(370, 384)
	title.text = "Main menu"
	title.pressed.connect(show_title)
	leave.position = Vector2(370, 441 if menu_scene else 384)
	leave.text = "Quit"
	leave.pressed.connect(get_tree().quit)
	action.focus_neighbor_bottom = action.get_path_to(restart)
	restart.focus_neighbor_top = restart.get_path_to(action)
	restart.focus_neighbor_bottom = restart.get_path_to(title if menu_scene else leave)
	leave.focus_neighbor_top = leave.get_path_to(title if menu_scene else restart)
	title.focus_neighbor_top = title.get_path_to(restart)
	title.focus_neighbor_bottom = title.get_path_to(leave)
	var wave := AudioStreamWAV.new()
	wave.mix_rate = 22050
	var bytes := PackedByteArray()
	for i in 2000:
		bytes.append(int(95 * sin(i * .23) * (1.0 - i / 2000.0)) & 255)
	wave.data = bytes
	chime.stream = wave
	chime.volume_db = -12
	add_child(chime)
	begin()
	if menu_scene:
		menu = menu_scene.instantiate()
		menu.play.connect(choose)
		menu.volume_changed.connect(volume)
		add_child(menu)
		show_title()

func show_title():
	set_state("title")
	menu.show()
	menu.show_options(false)

func volume(value: float):
	chime.volume_db = linear_to_db(maxf(.00001, value)) - 8
	chime.play()

func begin():
	choose(0)

func choose(index: int):
	if state == "title":
		chime.play()
	level = index
	score = 0
	hp = lives
	load_level()

func load_level():
	for node in $World.get_children():
		node.free()
	patrols.clear()
	pickups.clear()
	islands.clear()
	posts.clear()
	goal_hit = false
	spent = 0
	use_item = false
	saved = 0
	collected = 0
	elapsed = 0
	var map = levels[level].instantiate()
	$World.add_child(map)
	if trail:
		islands = map.get_node("Ground").get_children()
		pickups = map.get_node("Pickups").get_children()
		for body in islands:
			body.set_meta("top", body.position.y)
		spawn = islands[0].position + Vector2(-150, -20)
		finish = islands.back().position + Vector2(120, 0)
	else:
		arcade.prepare(self)
	if goal_scene:
		goal = feature(goal_scene, finish - Vector2(0, 19))
		goal.touched.connect(func(_block): goal_hit = true)
	for item in pickups:
		item.follow(self, item.position)
		item.touched.connect(collect)
	for i in range(1, checkpoint + 1):
		var mark = feature(checkpoint_scene, post(i) - Vector2(0, 19))
		mark.touched.connect(reach.bind(i))
		posts.append(mark)
	if spikes:
		trap = feature(spikes_scene, center(guards) - Vector2(0, 10))
		trap.touched.connect(func(_block): die("spike"))
	if dialogue:
		guide = feature(guide_scene, spot(dialogue_at, 1))
		guide.activated.connect(talk)
	if shop:
		merchant = feature(shop_scene, spot(shop_at, islands.size() - 2))
		merchant.activated.connect(buy)
	for i in guards:
		var enemy = patrol_scene.instantiate()
		enemy.speed = speed
		enemy.tint = Color(tint)
		$World.add_child(enemy)
		patrols.append(enemy)
		enemy.step(center(i), 0.0)
	respawn()

func feature(scene: PackedScene, at: Vector2):
	var item = scene.instantiate()
	$World.add_child(item)
	item.follow(self, at)
	return item

func spot(index: int, fallback: int) -> Vector2:
	return islands[index - 1 if index else fallback].position - Vector2(0, 19)

func collect(item):
	item.hide()
	take()

func reach(_mark, index: int):
	if index != saved + 1:
		return
	saved = index
	spawn = post(saved) + Vector2(3, -42)
	if saving:
		can_load = $Save.store(self)

func wallet() -> int:
	return score - spent

func buy(item):
	if item.used or wallet() < price:
		return
	item.used = true
	spent += price
	hp += 1
	chime.play()
	status_changed.emit()

func talk(item):
	item.used = true
	set_state("talk")

func center(index: int) -> Vector2:
	if maze:
		return Vector2(480, 160 + 100 * index)
	return islands[index + 1].position

func respawn():
	hero.position = spawn
	hero.velocity = Vector2.ZERO
	hero.jumps = 0
	hero.buffer = 0.0
	hero.coyote = 0.0
	down_time = 0.0
	left = timer
	cause = ""
	if not trail and not maze:
		arcade.reset()
	if mode == "runner":
		hero.speed = 235 + 12 * level
	set_state("play")
	follow()

func set_state(next: String):
	state = next
	status_changed.emit()
	jump = false
	pressed.clear()
	action.visible = state in ["pause", "lost", "won"]
	title.visible = state in ["pause", "lost"] and menu_scene != null
	restart.visible = state == "lost" or state == "pause"
	leave.visible = state == "pause"
	if action.visible:
		action.text = {"won": "Play again", "pause": "Resume", "lost": "Retry"}[state] + "   ·   Enter"
		action.grab_focus()

func resume():
	match state:
		"pause": set_state("play")
		"won": begin()
		"lost":
			if hp <= 0:
				hp = lives
				if not saved:
					score -= collected * worth
					load_level()
					return
			respawn()

func die(reason: String):
	cause = reason
	hp -= 1
	set_state("lost")

func take():
	collected += 1
	score += worth
	high_score = maxi(high_score, score)
	status_changed.emit()
	chime.play()

func complete():
	if level + 1 == levels.size():
		set_state("won")
	else:
		level += 1
		if menu and level_select:
			menu.selector.set_item_disabled(level, false)
		load_level()

func _input(event):
	if state == "title" or not event is InputEventKey or event.echo:
		return
	pressed[event.keycode] = event.pressed
	if not event.pressed:
		return
	if state == "talk" and event.keycode in [KEY_ENTER, KEY_ESCAPE]:
		set_state("play")
	elif event.keycode == KEY_R:
		begin()
	elif saving and event.keycode == KEY_L and state == "play":
		can_load = $Save.restore(self)
	elif event.keycode == KEY_E and state == "play":
		use_item = true
	elif event.keycode in [KEY_ESCAPE, KEY_P] and state in ["pause", "play"]:
		set_state("pause" if state == "play" else "play")
	elif state == "play" and event.keycode in [KEY_SPACE, KEY_UP, KEY_W]:
		jump = true

func axis(a: int, b: int, c: int, d: int) -> int:
	return int(pressed.get(b, false) or pressed.get(d, false)) - int(pressed.get(a, false) or pressed.get(c, false))

func follow():
	var limit := finish.x - 420 if trail else 480.0
	$Camera.position = Vector2(clampf(hero.position.x, 480, limit), 270)
	$Camera.force_update_scroll()
	if parallax:
		$Sky/Landscape.queue_redraw()

func post(index: int) -> Vector2:
	var island := checkpoint_at - 1 if checkpoint_at else roundi(index * (islands.size() - 1.0) / (checkpoint + 1))
	return islands[island].position - Vector2(135, 0)

func _physics_process(delta):
	$HUD/Score.queue_redraw()
	if state == "lost":
		down_time += delta
		if auto_retry and down_time >= .6:
			resume()
	if state != "play":
		return
	elapsed += delta
	if timer:
		left -= delta
		if left <= 0:
			if mode in ["space", "dodge"]:
				if collected < coins:
					take()
				complete()
			elif mode == "rain" and not coins:
				complete()
			else:
				die("time")
			return
	var direction := axis(KEY_LEFT, KEY_RIGHT, KEY_A, KEY_D)
	if trail:
		if moving:
			for body in islands:
				if body is AnimatableBody2D:
					body.position.y = body.get_meta("top") + 16 * sin(elapsed * 2)
		if mode == "runner":
			hero.speed = minf(295, hero.speed + 3 * delta)
		hero.step(1 if mode == "runner" else direction, jump, double and (not unlock or collected > 0), delta)
		jump = false
		if hero.position.y > 510:
			die("fall")
			return
		for i in posts.size():
			posts[i].used = i < saved
			posts[i].step(post(i + 1) - Vector2(0, 19))
		if shop:
			merchant.step(spot(shop_at, islands.size() - 2))
		if dialogue:
			guide.step(spot(dialogue_at, 1))
		use_item = false
		if spikes:
			trap.step(center(guards) - Vector2(0, 10))
		if state != "play":
			return
	else:
		arcade.step(direction, axis(KEY_UP, KEY_DOWN, KEY_W, KEY_S), delta)
		jump = false
		if not maze or state != "play":
			return
	follow()
	for i in patrols.size():
		var enemy = patrols[i]
		if not enemy.visible:
			continue
		enemy.step(center(i), delta, hero.position)
		if near(enemy.position):
			if stomp and hero.velocity.y > 0 and hero.position.y < enemy.position.y - 15:
				enemy.hide()
				hero.velocity.y = -280
			else:
				die("hit")
				return
	for item in pickups:
		if trail:
			item.position.y = islands[item.get_meta("island")].position.y - 29
		item.step(item.position)
	goal.step(finish - Vector2(0, 19))
	if goal_hit:
		complete()
	queue_redraw()

func near(point: Vector2) -> bool:
	var d = (point - hero.position).abs()
	return d.x < 27 and d.y < 33

func _draw():
	if trail:
		for body in islands:
			var p = body.position - Vector2(180, 0)
			draw_rect(Rect2(p, Vector2(360, 48 if floating else 220)), Color("232a3e"))
			if stone:
				for j in 6:
					var corner: Vector2 = p + Vector2(j * 60, 0)
					draw_rect(Rect2(corner, Vector2(57, 44)), Color("687487"))
					draw_rect(Rect2(corner, Vector2(57, 6)), Color("ced5e2"))
					draw_rect(Rect2(corner + Vector2(8, 30), Vector2(43, 8)), Color("475169"))
				continue
			draw_rect(Rect2(p, Vector2(360, 8)), Color("ffce88"))
			draw_rect(Rect2(p + Vector2(0, 8), Vector2(360, 10)), Color("b56857"))
			for j in 12:
				draw_rect(Rect2(p + Vector2(30 * j, 18), Vector2(26, 18 + (j * 29) % (13 if floating else 90))), Color("373751"))
		if walls:
			for i in patrols.size():
				for side in [-1, 1]:
					var limit := center(i) + Vector2(side * (patrols[i].travel + 23), 0)
					draw_rect(Rect2(limit - Vector2(6, 33), Vector2(12, 33)), Color("232a3e"))
		if lava:
			draw_rect(Rect2(0, 480, finish.x + 60, 60), Color("ff532b"))
			draw_rect(Rect2(0, 480, finish.x + 60, 6), Color("ffd35f"))

func flag_on(canvas: CanvasItem, p: Vector2, color: Color):
	canvas.draw_line(p, p - Vector2(0, 76), Color("232a3e"), 5)
	canvas.draw_rect(Rect2(p - Vector2(0, 74), Vector2(36, 24)), color)

func treasure(canvas: CanvasItem, p: Vector2):
	var gold := Color("ffd35f")
	if glow:
		for radius in [28, 23, 18]:
			canvas.draw_circle(p, radius, Color(1, .9, .53, .18))
	canvas.draw_circle(p, 14, Color("232a3e"))
	match pickup:
		"apple":
			canvas.draw_circle(p, 10, Color("ff6148"))
			canvas.draw_line(p - Vector2(0, 7), p - Vector2(-5, 12), Color("82d861"), 4)
		"star":
			var points := PackedVector2Array()
			for i in 10:
				points.append(p + Vector2.UP.rotated(i * PI / 5) * (6 if i % 2 else 13))
			canvas.draw_colored_polygon(points, gold)
		"gem", "diamond":
			canvas.draw_colored_polygon(PackedVector2Array([p + Vector2.UP * 12, p + Vector2.RIGHT * 10, p + Vector2.DOWN * 12, p + Vector2.LEFT * 10]), Color("76deff"))
		"key":
			canvas.draw_circle(p - Vector2(5, 0), 6, gold)
			canvas.draw_line(p, p + Vector2(10, 0), gold, 4)
			canvas.draw_line(p + Vector2(8, 0), p + Vector2(8, 6), gold, 4)
		_:
			var width := .3 + .7 * absf(cos(elapsed * 4))
			canvas.draw_set_transform(p, 0, Vector2(width, 1))
			canvas.draw_circle(Vector2.ZERO, 11, gold)
			canvas.draw_line(Vector2(0, -6), Vector2(0, 6), Color("b96821"), 3)
			canvas.draw_set_transform(Vector2.ZERO)
