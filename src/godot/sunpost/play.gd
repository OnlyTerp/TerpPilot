extends SceneTree
# Independent test driver. Only key events cross into the game, never teleports,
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

func release():
	for code in held.keys():
		key(code, false)

func photo(label: String):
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
		await photo("menu")
		events.append("menu")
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
	tap(KEY_P)
	var frozen = hero.position
	await physics_frame
	if game.state != "pause" or hero.position != frozen:
		return end("pause")
	tap(KEY_P)
	events.append("pause")
	if game.double:
		await physics_frame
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
		for i in ceili(60.0 * guard.travel / guard.speed) + 5:
			await physics_frame
			right = maxf(right, guard.position.x)
		if right - initial < 8 or guard.position.x >= right:
			return end("patrol did not reverse")
		events.append("patrol")
		tap(KEY_R)
	# Deliberately walk into a pit, wall hazard, or the path of a falling block.
	if game.mode == "trail":
		key(KEY_RIGHT, true)
	elif game.mode == "maze":
		key(KEY_LEFT, true)
	for i in 180:
		await physics_frame
		if game.state == "lost":
			break
	release()
	if game.state != "lost" or game.hp != game.lives - 1 or game.cause == "time":
		return end("death")
	events.append("death")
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
	if game.mode == "maze" and game.guards:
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
	for i in (game.levels.size() * maxi(1600, 60 * (game.timer + 1)) + 1300):
		ticks += 1
		await physics_frame
		if game.state == "won":
			break
		if game.level > previous:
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
				continue
			return end(game.cause)
		match game.mode:
			"trail": play_trail()
			"maze": play_maze()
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
		if not shots and ((game.mode == "trail" and hero.velocity.y < -120) or (game.mode != "trail" and ticks > 18)):
			shots = true
			await photo("jump")
			await photo("moving")
			await photo("next")
	release()
	if game.state != "won" or game.level != game.levels.size() - 1:
		return end("goal")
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
		return
	for i in game.islands.size() - 1:
		var dx: float = hero.position.x - game.islands[i].position.x
		if dx > 185 or dx < -180:
			continue
		if i > 0 and (i <= game.guards or (game.spikes and i == game.guards + 1)) and dx >= -100 and dx < -40:
			if events.has("contact" if i <= game.guards else "spike"):
				tap(KEY_SPACE)
		elif dx >= 108 and not (game.saved and not events.has("checkpoint")):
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
