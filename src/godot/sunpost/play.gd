extends SceneTree
# Independent test driver. Only input events cross into the game, never teleports,
# node edits, calls to a game action, or input on the user's desktop.

var game
var hero
var held := {}
var events := []
var reached := 0
var score := 0
var route := 0
var previous := 0
var shots := false
var ticks := 0

func _initialize():
	start.call_deferred()

func key(code: int, down: bool):
	if held.get(code, false) == down:
		return
	held[code] = down
	var event := InputEventKey.new()
	event.pressed = down
	event.keycode = code
	event.physical_keycode = code
	Input.parse_input_event(event)
	Input.flush_buffered_events()

func tap(code: int):
	key(code, true)
	key(code, false)

func click(control: Control):
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		event.position = control.get_global_rect().get_center()
		root.push_input(event, true)

func release():
	for code in held.keys():
		key(code, false)

func photo(label: String):
	if DisplayServer.get_name() == "headless":
		# The dummy renderer never emits frame_post_draw. Keep the same input cadence.
		await process_frame
		return
	RenderingServer.render_loop_enabled = true
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.save_png("res://" + label + ".png")
	RenderingServer.render_loop_enabled = false

func end(error: String):
	var report := {"failed": error, "events": events, "levels": reached, "score": score,
		"ticks": ticks, "position": str(hero.position), "level": game.level, "state": game.state}
	var file := FileAccess.open("res://proof.json", FileAccess.WRITE)
	file.store_string(JSON.stringify(report))
	file.close()
	quit()

func start():
	game = load(OS.get_cmdline_user_args()[0]).instantiate()
	root.add_child(game)
	hero = game.get_node("Player")
	await process_frame
	await physics_frame
	if game.menu:
		if game.state != "title" or not game.menu.visible:
			return end("menu")
		if game.level_select and game.levels.size() > 1 and not game.menu.selector.is_item_disabled(1):
			return end("levels already unlocked")
		if game.fade:
			for i in 25:
				await physics_frame
		await photo("menu")
		events.append("menu")
		if game.prompt:
			var alpha = game.menu.prompt.modulate.a
			for i in 17:
				await physics_frame
			if not game.menu.prompt.visible or absf(game.menu.prompt.modulate.a - alpha) < .1:
				return end("title prompt")
			events.append("prompt")
		tap(KEY_DOWN)
		await physics_frame
		tap(KEY_ENTER)
		await physics_frame
		if not game.menu.options:
			return end("settings")
		var before = game.chime.volume_db
		tap(KEY_LEFT)
		await physics_frame
		if game.chime.volume_db >= before:
			return end("volume")
		if not game.menu.fullscreen.visible:
			return end("screen control")
		await photo("settings")
		events.append("settings")
		tap(KEY_ESCAPE)
		await physics_frame
		tap(KEY_DOWN)
		tap(KEY_DOWN)
		await physics_frame
		tap(KEY_ENTER)
		await physics_frame
		if not game.menu.note.visible:
			return end("credits")
		events.append("credits")
		tap(KEY_ESCAPE)
		await physics_frame
		tap(KEY_ENTER)
		await physics_frame
		if game.state != "play" or game.menu.visible:
			return end("play")
		events.append("play")
	await photo("start")
	tap(KEY_ESCAPE)
	var frozen = hero.position
	await physics_frame
	if game.state != "pause" or hero.position != frozen:
		return end("pause")
	await photo("pause")
	click(game.action)
	if game.state != "play":
		return end("resume click")
	events.append("resume click")
	if game.menu:
		tap(KEY_ESCAPE)
		tap(KEY_DOWN)
		tap(KEY_DOWN)
		tap(KEY_ENTER)
		await physics_frame
		if game.state != "title" or not game.menu.visible:
			return end("return to title")
		tap(KEY_ENTER)
		events.append("return")
	if game.state != "play":
		return end("resume")
	events.append("pause")
	if game.mode == "bounce":
		var drag := InputEventMouseMotion.new()
		drag.position = Vector2(180, 444)
		drag.button_mask = MOUSE_BUTTON_MASK_LEFT
		# Mouse motion is in viewport pixels, independent of the rehearsal window's origin.
		root.push_input(drag, true)
		await physics_frame
		if absf(hero.position.x - drag.position.x) > 1:
			return end("paddle drag")
		events.append("drag")
		tap(KEY_R)
	if game.mode == "first_person":
		key(KEY_E, true)
		for i in 6:
			await physics_frame
		release()
		if absf(game.arcade.player.rotation.y) < .05:
			return end("look around")
		tap(KEY_R)
		events.append("first person")
	if game.double:
		await physics_frame
		if game.unlock:
			tap(KEY_SPACE)
			for i in 12:
				await physics_frame
			tap(KEY_SPACE)
			await physics_frame
			if hero.jumps != 1:
				return end("already unlocked")
			tap(KEY_R)
			key(KEY_RIGHT, true)
			for i in 35:
				await physics_frame
			release()
			if game.collected == 0:
				return end("missing jump pickup")
			events.append("unlock jump")
		tap(KEY_SPACE)
		for i in 12:
			await physics_frame
		var before = hero.velocity.y
		tap(KEY_SPACE)
		await physics_frame
		if not (hero.jumps == 2 and hero.velocity.y < before):
			return end("double jump")
		events.append("double")
		tap(KEY_R)
	if game.guards:
		var guard = game.patrols[0]
		var initial = guard.position.x
		var right = initial
		var stationary := 0
		for i in ceili(60.0 * guard.travel / guard.speed) + 60 * guard.dwell + 5:
			await physics_frame
			# A freshly restarted level hasn't stepped yet. Only count time at the far marker.
			if guard.position.x == right and is_equal_approx(guard.offset, guard.travel):
				stationary += 1
			right = maxf(right, guard.position.x)
		if guard.dwell:
			if absi(stationary - guard.dwell * 60) > 1:
				return end("wait: %d frames" % stationary)
			events.append("wait")
			events.append("at marker: %d frames" % stationary)
		if right - initial < 8 or guard.position.x >= right:
			return end("patrol did not reverse")
		events.append("patrol")
		tap(KEY_R)
	await lose()
	if game.menu:
		if game.state != "lost" or not game.title.visible:
			return end("loss menu")
		click(game.title)
		if game.state != "title" or not game.menu.visible:
			return end("loss menu")
		events.append("loss menu")
		if game.best:
			if not game.menu.record.visible or game.score == 0 or not game.menu.record.text.ends_with(": %d" % game.score):
				return end("high score")
			events.append("high score")
		tap(KEY_ENTER)
		await lose()
	if game.state != "lost" or game.hp != game.lives - 1 or game.cause == "time":
		return end("death")
	events.append("death")
	await photo("death")
	if game.auto_retry:
		for i in 48:
			await physics_frame
			if game.state == "play":
				break
	else:
		tap(KEY_ENTER)
		await physics_frame
	if game.state != "play" or hero.position.distance_to(game.spawn) > 4:
		return end("retry")
	events.append("retry")
	tap(KEY_R)
	await physics_frame
	if game.maze and game.guards:
		key(KEY_RIGHT, true)
		for i in 120:
			await physics_frame
			if game.state == "lost":
				break
		release()
		if game.state != "lost" or game.cause != "hit":
			return end("maze patrol")
		events.append("contact")
		tap(KEY_R)
	var limit := 11000 if game.mode in ["bricks", "rally"] else 1600
	for i in (game.levels.size() * maxi(limit, 60 * (game.timer + 1)) + 1300):
		ticks += 1
		await physics_frame
		if game.guards and not events.has("chase"):
			var enemy = game.patrols[0]
			if enemy.chasing and enemy.direction * (hero.position.x - enemy.position.x) > 0:
				events.append("chase")
		if game.state == "won":
			break
		if game.state == "talk":
			release()
			await photo("dialogue")
			tap(KEY_ENTER)
			if game.state != "play":
				return end("conversation")
			events.append("dialogue")
		if game.dialogue and game.guide.ready_to_use and not game.guide.used:
			tap(KEY_E)
		if game.shop and game.merchant.ready_to_use and not game.merchant.used:
			var wallet = game.wallet()
			var lives = game.hp
			tap(KEY_E)
			await physics_frame
			if game.wallet() != wallet - game.price or game.hp != lives + 1:
				return end("payment")
			events.append("purchase")
			await photo("shop")
		if game.level > previous:
			if game.menu and game.level_select:
				if game.menu.selector.is_item_disabled(game.level):
					return end("level stayed locked")
				events.append("unlock")
			release()
			previous = game.level
			route = 0
		if game.state == "lost":
			release()
			if game.guards and game.cause == "hit" and not events.has("contact"):
				events.append("contact")
				tap(KEY_R)
				continue
			if game.spikes and game.cause == "spike" and not events.has("spike"):
				events.append("spike")
				tap(KEY_R)
				continue
			if game.saved and not events.has("checkpoint") and game.cause == "fall":
				var post = game.spawn
				tap(KEY_ENTER)
				await physics_frame
				if hero.position.distance_to(post) > 8 or not game.saved:
					return end("checkpoint")
				events.append("checkpoint")
				if game.saving:
					tap(KEY_R)
					await physics_frame
					if game.saved:
						return end("new game retained checkpoint")
					tap(KEY_L)
					await physics_frame
					if not game.saved or hero.position.distance_to(post) > 8:
						return end("load")
					events.append("restore")
				continue
			return end(game.cause)
		match game.mode:
			"trail", "runner": play_trail()
			"maze", "cave": play_maze()
			"first_person": key(KEY_UP, true)
			"range":
				var dx = (360 if ticks < 24 else game.arcade.rock.x) - hero.position.x
				key(KEY_LEFT, dx < -5)
				key(KEY_RIGHT, dx > 5)
				if absf(dx) < 6 and not game.arcade.shot.y:
					tap(KEY_SPACE)
			"rain":
				var dest = game.arcade.prize.x if game.coins else 65
				key(KEY_LEFT, hero.position.x > dest + 5)
				key(KEY_RIGHT, hero.position.x < dest - 5)
			_: play_board()
		if not shots and ((game.trail and hero.velocity.y < -120) or (not game.trail and hero.position.distance_to(game.spawn) > 6)):
			shots = true
			await photo("jump")
			await photo("moving")
			await photo("next")
	release()
	if game.state != "won" or game.level != game.levels.size() - 1:
		return end("goal")
	if game.mode == "space" and not game.arcade.hits:
		return end("no shots landed")
	reached = game.level + 1
	score = game.score
	events.append("finish")
	await photo("finish")
	tap(KEY_R)
	await physics_frame
	if game.state != "play" or game.score or game.level or game.hp != game.lives or hero.position.distance_to(game.spawn) > 4:
		return end("restart")
	events.append("restart")
	end("")

func lose():
	# Deliberately walk into a pit, wall hazard, or the path of a falling block.
	if game.trail:
		key(KEY_RIGHT, true)
	elif game.mode == "first_person":
		key(KEY_DOWN, true)
	elif game.maze or game.mode in ["crates", "farm"]:
		key(KEY_LEFT, true)
	elif game.mode in ["river", "traffic"]:
		key(KEY_UP, true)
		for i in 3:
			await physics_frame
		release()
	for i in 180:
		await physics_frame
		if game.state == "lost":
			break
	release()

func steer(dx: float, dy: float = 0.0):
	key(KEY_LEFT, dx < 0)
	key(KEY_RIGHT, dx > 0)
	key(KEY_UP, dy < 0)
	key(KEY_DOWN, dy > 0)

func play_board():
	var board = game.arcade
	match game.mode:
		"space", "dodge":
			var dx: float = (65 if game.mode == "dodge" or ticks < 10 else board.ball.x) - hero.position.x
			steer(dx if absf(dx) > 5 else 0)
			if game.mode == "space" and absf(dx) <= 5 and board.shot.y <= 0:
				tap(KEY_SPACE)
		"bricks", "rally", "bounce":
			var dx: float = board.ball.x - hero.position.x
			if ticks < 12:
				dx += .2 * board.speed.x
			steer(dx if absf(dx) > 4 else 0)
		"traffic", "river":
			var lane: int = board.lane + 1
			var offset := absf(wrapf(hero.position.x - board.drift(lane), -160, 160))
			var safe := offset < 75 if game.mode == "river" else offset > 77
			steer(0, -1 if lane == 7 or safe else 0)
		"snake":
			var delta: Vector2i = board.targets[game.collected % board.targets.size()] - board.cell
			steer(delta.x, delta.y)
		"crates":
			var cell: Vector2i = board.cell
			if game.collected == game.coins:
				steer(0, 3 - cell.y) if cell.y != 3 else steer(16 - cell.x)
				return
			var box: Vector2i = board.boxes[game.collected]
			if cell.y == box.y:
				steer(1)
			elif cell.x >= box.x:
				steer(-1)
			else:
				steer(0, box.y - cell.y)
		"farm":
			var i: int = game.collected
			var dx: float = 220 + i * 260 - hero.position.x
			steer(dx if absf(dx) > 6 else 0)
			if absf(dx) <= 6 and (board.crops[i] == 0 or board.crops[i] >= 1.6):
				tap(KEY_SPACE)

func play_trail():
	if game.stomp and game.guards and events.has("contact") and hero.position.x > game.islands[1].position.x - 98:
		var guard = game.patrols[0]
		if not guard.visible and not events.has("stomp") and hero.velocity.y < 0:
			events.append("stomp")
		if not hero.is_on_floor() and not events.has("stomp") and hero.position.y < guard.position.y - 43:
			key(KEY_RIGHT, hero.position.x < guard.position.x - 3)
			key(KEY_LEFT, hero.position.x > guard.position.x + 3)
			return
		if events.has("stomp") and not hero.is_on_floor() and absf(hero.position.x - guard.position.x) < 60:
			key(KEY_RIGHT, false)
			key(KEY_LEFT, false)
			return
	key(KEY_LEFT, false)
	key(KEY_RIGHT, true)
	if not hero.is_on_floor():
		if game.high and hero.jumps == 1 and hero.position.x < game.islands[1].position.x and hero.velocity.y > -180:
			tap(KEY_SPACE)
		return
	for i in game.islands.size() - 1:
		var dx: float = hero.position.x - game.islands[i].position.x
		if dx > 185 or dx < -180:
			continue
		if i > 0 and i <= game.guards and game.patrols[i - 1].travel > 100 and not events.has("contact"):
			break
		if i > 0 and (i <= game.guards or (game.spikes and i == game.guards + 1)) and dx >= -100 and dx < -40:
			if events.has("contact" if i <= game.guards else "spike"):
				tap(KEY_SPACE)
		elif dx >= 108 and not (game.saved and not events.has("checkpoint")):
			if i < game.guards and events.has("contact"):
				# Wait on the safe ledge until the far patrol is coming back.
				# Jumping immediately would land us on its turnaround point.
				var ahead = game.patrols[i]
				if ahead.travel > 100 and (ahead.direction > 0 or ahead.offset > ahead.speed or ahead.offset < 0):
					key(KEY_RIGHT, false)
					return
			tap(KEY_SPACE)
		break

func play_maze():
	var points := [Vector2(96, 108), Vector2(875, 108), Vector2(875, 210), Vector2(80, 210),
		Vector2(80, 310), Vector2(875, 310), Vector2(875, 430), Vector2(84, 430)]
	var dest: Vector2 = points[route]
	var difference: Vector2 = dest - hero.position
	if difference.length() < 5 and route + 1 < points.size():
		route += 1
	key(KEY_LEFT, difference.x < -3)
	key(KEY_RIGHT, difference.x > 3)
	key(KEY_UP, difference.y < -3)
	key(KEY_DOWN, difference.y > 3)
