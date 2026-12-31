extends SceneTree
# Plays a finished game the way a person does: with keys and the mouse, in this window only.
# It reads what is on the screen from the game, and never sets, moves or calls anything in it.
# It looks a second ahead with the hero's own way of moving. The file is not part of the game.
const LEFT := KEY_LEFT
const RIGHT := KEY_RIGHT
const UP := KEY_UP
const DOWN := KEY_DOWN
var game
var world
var held := {}
var seen := {}
var trail := []
var photos := {}
var ticks := 0
var budget := 60 * 300
var facts := {}
var plan := {}
var plan_left := 0
var danger := false
var path := []
var path_at := -99
var best_near := INF
var near_since := 0
var dice := RandomNumberGenerator.new()
var memory := {}
var room := false
var losses := 0
var falls_too := false
var effects_at := -1
var effects_seen := 0
var effects_before := {}
var diary := []             # [second, what, who]: the first times of everything that happened
var cast := {}              # what stood there, and how it moved by itself
var spans := {}             # one figure: where it has been
var course := {}            # every number: at first, lowest, highest, at last
var shown := {}             # the counters at the top: at first and at last
var texts := []             # what was only written on the screen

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
	key(code, false)
	key(code, true)
	key(code, false)

func only(codes: Array):
	for code in held.keys():
		if held[code] and not codes.has(code):
			key(code, false)
	for code in codes:
		key(code, true)

func point(at: Vector2, press := true):
	# A click at a place of the 960 x 540 picture
	var real: Vector2 = root.get_final_transform() * at
	var move := InputEventMouseMotion.new()
	move.position = real
	move.global_position = real
	root.push_input(move)
	if not press:
		return
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		event.position = real
		event.global_position = real
		root.push_input(event)

func photo(label: String):
	if photos.has(label) or photos.size() > 15:
		return
	photos[label] = second()
	if DisplayServer.get_name() == "headless":
		return
	RenderingServer.render_loop_enabled = true
	await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://%s.png" % label)
	RenderingServer.render_loop_enabled = false

func step(many := 1):
	for i in many:
		await physics_frame
		ticks += 1

func note(what: String, who := ""):
	if not seen.has(what):
		seen[what] = {}
	seen[what][who] = seen[what].get(who, 0) + 1
	if seen[what][who] <= 3:
		diary.append([second(), what, who])

func second() -> float:
	return snappedf(ticks / 60.0, .1)

func number(what: String, value: float):
	if not course.has(what):
		course[what] = [value, value, value, value]
	var row: Array = course[what]
	row[1] = minf(row[1], value)
	row[2] = maxf(row[2], value)
	row[3] = value

func watch():
	# Looks at the running game like somebody with a notebook: what moves how, which number changes, what is written
	if game.state != "play" or ticks % 6:
		return
	number("score", game.score)
	number("hearts", game.hp)
	number("dark", game.dark)
	number("night", game.night)
	number("tempo", game.pace / game.tempo)
	number("gauge", game.gauge)
	number("fog", game.mist() if game.options.get("fog") else 0.0)
	if game.timer:
		number("clock", game.left)
	if game.options.get("watch"):
		number("watch", game.watch)
	if game.fx.notice_left > 0 and (texts.is_empty() or texts[-1][1] != game.fx.notice) and texts.size() < 30:
		texts.append([second(), game.fx.notice])
	if ticks % 30 == 0:
		var rows: Array = (world.counters() if world.has_method("counters") else []) + (["%d / %d" % [game.got, game.need]] if game.need else [])
		for i in rows.size():
			var name: String = str(rows[i]).rstrip("0123456789/ .") if rows[i].rstrip("0123456789/ .") else "counter"
			if not shown.has(name):
				shown[name] = [rows[i], rows[i]]
			shown[name][1] = rows[i]
	if "me" in world and "floors" in world:
		number("speed", world.me.v.length())
		number("height", world.me.up if world.flat else 0.0)
		number("size", world.size())
		var plan_: Vector2 = world.map.get_meta("rooms", Vector2.ZERO)
		if plan_:
			var cell: Vector2 = ((world.me.at - world.area.position) / (world.area.size / plan_)).floor()
			if not seen.get("room", {}).has(str(cell)):
				note("room", str(cell))
		if world.get("rise"):
			number("rise", world.rise.line if world.rise.way != "full" else world.rise.part)
	if "town" in world:
		number("homes", world.homes)
		number("a second", world.auto)
	if "speed" in world and "kinds" in world:
		number("speed", world.speed * game.pace)
	if not "things" in world:
		return
	var many := {}
	for x in world.things:
		if x.gone:
			continue
		var key := "%s|%s|%s|%s" % [x.role, x.label, x.look, x.tint]
		many[key] = many.get(key, 0) + 1
		var id: int = x.get_instance_id()       # the figure itself is gone when its level is
		if not spans.has(id):
			spans[id] = [x.now, x.now, x.now, 0, 0, 0, Vector2.ZERO, key]
		var row: Array = spans[id]
		var step_: Vector2 = x.now - row[2]
		row[0] = Vector2(minf(row[0].x, x.now.x), minf(row[0].y, x.now.y))
		row[1] = Vector2(maxf(row[1].x, x.now.x), maxf(row[1].y, x.now.y))
		if step_.length() > .5:
			row[3] += 1
			if step_.normalized().dot(x.now.direction_to(world.me.at)) > .8:
				row[4] += 1
			if row[6] and row[6].dot(step_.normalized()) < .5:
				row[5] += 1
			row[6] = step_.normalized()
		row[2] = x.now
	for key in many:
		if not cast.has(key):
			cast[key] = {"many": 0, "second": second(), "level": game.level + 1}
		cast[key].many = maxi(cast[key].many, many[key])

func gathered() -> Dictionary:
	# One line for each sort of figure
	for row in spans.values():
		var c: Dictionary = cast[row[7]] if cast.has(row[7]) else {}
		if row[1].distance_to(row[0]) > Vector2(c.get("wide", 0), c.get("high", 0)).length():
			c.wide = roundi(row[1].x - row[0].x)
			c.high = roundi(row[1].y - row[0].y)
			c.turns = row[5]
			c.steps = row[3]
			c.after = row[4]
	return cast

func end(problem: String):
	only([])
	if problem:
		await photo("problem")
	var report := {"failed": problem, "seen": seen, "facts": facts, "ticks": ticks, "photos": photos.keys(), "taken": photos, "level": game.level + 1, "levels": game.level_count,
		"diary": diary, "cast": gathered(), "course": course, "shown": shown, "texts": texts, "sounds": game.sound.heard, "music": game.options.get("music", "jolly"), "ending": game.options.get("ending", {}), "seconds": second(),
		"state": game.state, "score": game.score, "got": game.got, "need": game.need, "why": game.why, "losses": losses, "where": str(world.where()) if world.has_method("where") else ""}
	var file := FileAccess.open("res://proof.json", FileAccess.WRITE)
	file.store_string(JSON.stringify(report))
	file.close()
	quit()

func start():
	dice.seed = 5
	var args := OS.get_cmdline_user_args()
	if args.size() > 1:
		budget = int(args[1]) * 60
	var scene: PackedScene = load(args[0])
	game = scene.instantiate()
	root.add_child(game)
	game.told.connect(note)
	world = game.world
	room = "area" in world
	await step(3)
	facts.hearts = game.lives
	budget += 60 * 40 * game.level_count
	if game.options.get("menu", true):
		if game.state != "title":
			return await end("no title screen")
		await photo("title")
		if not await screens():
			return
		tap(KEY_ENTER)
		await step(2)
	if not await story():
		return
	if game.state != "play":
		return await end("Play does not start the game")
	await step(20)
	await photo("start")
	if not await pausing():
		return
	if world.get("hearts") != false and game.lives > 0 or game.timer:
		if not await losing():
			return
	if not await winning():
		return
	await photo("won")
	facts.win_score = game.score
	tap(KEY_ENTER)
	await step(2)
	if not await story():
		return
	if game.state != "play" or game.level or game.score > 0:
		return await end("Play again does not start over")
	note("again")
	if game.timer and not seen.has("lost") and game.goal.get("kind") != "survive":
		# Nobody plays: does the clock end it?
		only([])
		for i in 60 * (game.timer + 4):
			await step(1)
			if game.state != "play":
				break
		if game.state != "lost":
			return await end("the clock runs out and nothing happens")
		note("lost")
		await photo("lost")
		tap(KEY_ENTER)
		await step(2)
		if not await story():
			return
		note("retry")
	if game.options.get("ghost") and not seen.has("ghost"):
		# The second time: does the best run come along?
		for i in 60 * 8:
			await move()
			if seen.has("ghost"):
				await photo("ghost")
				break
	if game.options.get("keep") and game.level_count > 1:
		# They are open now, one after another: choose one
		if not await homewards():
			return
		for i in game.hud.items.map(func(b): return b.text).find("Levels"):
			tap(KEY_DOWN)
			await step(1)
		tap(KEY_ENTER)
		await step(2)
		if game.state != "levels" or game.hud.items[1].disabled:
			return await end("a level that was finished does not stay open")
		if not await choosing():
			return
	if game.options.get("keep") or game.options.get("best"):
		var other = scene.instantiate()
		root.add_child(other)
		await step(2)
		if game.options.get("best") and other.best < facts.win_score or game.options.get("keep") and other.opened < game.level_count or game.options.get("best") and facts.win_score > 0 and other.scores.is_empty() or game.options.get("ghost") and other.ghosts.size() < game.ghosts.size():
			return await end("it forgot what it should keep")
		note("kept")
		if game.options.get("best"):
			game.visible = false
			game.hud.visible = false
			await photo("scores")
			game.visible = true
			game.hud.visible = true
		other.free()
	await end("")

func story() -> bool:
	if game.state != "talk":
		return true
	await step(12)
	var part = game.hud.typed
	await photo("story")
	if part >= game.hud.speech.length() and game.hud.speech.length() > 20:
		await end("the text is not typed out")
		return false
	tap(KEY_ENTER)
	await step(1)
	if game.state == "talk":
		if game.hud.typed < game.hud.speech.length():
			await end("a key does not show the whole text")
			return false
		note("skip text")
		tap(KEY_ENTER)
		await step(1)
	if game.state != "play":
		await end("the text does not go away")
		return false
	return true

func screens() -> bool:
	# Every button of the title is reached with the arrows
	var names: Array = game.hud.items.map(func(b): return b.text)
	for name in names:
		if name in ["Play", "Quit", "New game", "Continue"]:
			continue
		for i in names.find(name):
			tap(KEY_DOWN)
			await step(1)
		tap(KEY_ENTER)
		await step(2)
		if game.state != name.to_lower():
			await end("the button %s does nothing" % name)
			return false
		if name == "Settings":
			var before = game.sound.volume
			tap(KEY_LEFT)
			await step(1)
			if game.sound.volume >= before:
				await end("the volume does not change")
				return false
			tap(KEY_RIGHT)
			var tempo = game.tempo
			for item in game.hud.items:
				if item.text.begins_with("Speed"):
					point(item.get_global_rect().get_center())
					await step(2)
					if game.tempo == tempo:
						await end("the speed setting does nothing")
						return false
					for i in 2:
						point(item.get_global_rect().get_center())
						await step(2)
			await photo("settings")
		elif name == "Levels":
			await photo("levels")
			if game.options.get("keep") and game.level_count > 1 and not game.hud.items[1].disabled:
				await end("levels are not locked")
				return false
			if game.level_count > 1 and not game.hud.items[1].disabled:
				if not await choosing():
					return false
				continue
		note("screen", name)
		tap(KEY_ESCAPE)
		await step(2)
		if game.state != "title":
			await end("%s does not go back" % name)
			return false
	return true

func choosing() -> bool:
	# On the page of levels: the second one, and is it really the second one that starts?
	point(game.hud.items[1].get_global_rect().get_center())
	await step(3)
	if game.state != "play" or game.level != 1:
		await end("choosing a level does not start it")
		return false
	note("chosen", "level 2")
	await step(12)
	await photo("level2")
	return await homewards()

func homewards() -> bool:
	tap(KEY_ESCAPE)
	await step(2)
	for item in game.hud.items:
		if item.text == "Main menu":
			point(item.get_global_rect().get_center())
	await step(2)
	if game.state != "title":
		await end("the way back to the title does not work")
		return false
	return true

func press(name: String, code: int):
	# With the mouse if there is a button for it on the screen
	if game.hud.spots.has(name):
		point(game.hud.spots[name][0].get_center())
		note("clicked", name)
	else:
		tap(code)

func pausing() -> bool:
	tap(KEY_ESCAPE)
	await step(2)
	var before = game.clock
	await step(5)
	if game.state != "pause" or game.clock != before:
		await end("pause does not stop the game")
		return false
	await photo("pause")
	point(game.hud.items[0].get_global_rect().get_center())
	await step(2)
	if game.state != "play":
		await end("Resume does not go on")
		return false
	note("pause")
	return true

func losing() -> bool:
	danger = true
	for i in 60 * maxi(maxi(75, game.timer + 5), 3 * world.gates.size() * int(game.goal.get("count", 1)) if "gates" in world else 0):
		await move()
		if game.state == "lost":
			break
		if game.state == "won":
			break
	danger = false
	only([])
	memory.clear()
	if game.state == "won":
		# So friendly that it was won on the way
		facts.easy = true
		await step(1)
		tap(KEY_ENTER)
		await step(2)
		return await story()
	if game.state != "lost":
		await end("nothing in it can be lost")
		return false
	note("lost")
	await photo("lost")
	tap(KEY_ENTER)
	await step(2)
	if not await story():
		return false
	if game.state != "play" or game.hp != game.lives:
		await end("Try again does not work")
		return false
	note("retry")
	return true

func tides() -> int:
	return seen.get("tide", {}).values().reduce(func(a, b): return a + b, 0)

func linger():
	# What only comes with time is waited for once, before the way to the end
	var o: Dictionary = game.options
	if not "things" in world:
		return
	if not seen.has("jump") and world.has("jump") and world.flat and not world.hollow:
		# Nothing in the way has to be jumped over, but he can: how high and how long?
		tap(KEY_SPACE)
		for i in 90:
			await step(1)
			watch()
			if i > 20 and world.me.up > 15:
				await photo("jump")
	if world.has("jet") and not seen.has("jet"):
		for i in 170:
			if world.me.on != null or world.flat and world.me.up <= 0:
				key(KEY_SPACE, false)
				await step(2)
				if seen.has("jet") or i > 120:
					break
				key(KEY_SPACE, true)
			await step(1)
			watch()
			if i == 40:
				await photo("jet")
		only([])
	if world.has("jump") and world.flat and not world.hollow and not seen.has("leap"):
		await leaping()
	for i in 60 * 45:
		var open_: bool = o.get("rise") and tides() < 5 or o.get("hurry") and not seen.has("faster") or o.get("day") and not seen.has("night") or o.get("dim") and game.dark < .25
		if not open_ or game.state != "play" or game.hp < facts.hearts or o.get("gauge") and game.gauge < .5 or game.timer and game.left < .6 * game.timer:
			return
		only([])
		await step(1)
		watch()
		if tides() > 3:
			await photo("tide")

func leaping():
	# Over something that hurts, on purpose: a run-up, a jump, and down on the other side
	var before: int = game.hp
	var one = null
	for i in 60 * 7:
		var low: Array = world.things.filter(func(x): return x.role == "hazard" and not x.gone and x.does == "still" and (not world.has("run") or x.now.y < world.me.at.y - 60))
		if low.is_empty() or seen.has("leap") or game.state != "play" or game.hp < before:
			break
		low.sort_custom(func(a, b): return a.now.distance_to(world.me.at) < b.now.distance_to(world.me.at))
		if one == null or world.me.up <= 0 and not low.has(one):
			one = low[0]
		var to: Vector2 = one.now - world.me.at
		var way := []
		if absf(to.x) > 8:
			way.append(KEY_RIGHT if to.x > 0 else KEY_LEFT)
		if absf(to.y) > 8 and not world.has("run"):
			way.append(KEY_DOWN if to.y > 0 else KEY_UP)
		only(way)
		if world.me.on != null or world.me.up <= 0:
			if to.length() < 26 + world.fast() * .24 and world.me.v.normalized().dot(to.normalized()) > .9:
				tap(KEY_SPACE)
		await step(1)
		watch()
	only([])

func winning() -> bool:
	var last := -1
	memory.clear()
	plan.clear()
	await linger()
	while ticks < budget:
		if game.level != last:
			last = game.level
			fresh_level()
		await move()
		if ticks % 40 == 0 and game.state == "play" and photos.size() < 11 and ticks > 60 * photos.get("play%d" % (photos.size() - 1), 0) + 260:
			await photo("play%d" % photos.size())
		if game.state == "won":
			return true
		if game.state == "lost":
			losses += 1
			if losses > 5:
				await end("could not win: %s" % game.why)
				return false
			only([])
			await step(1)
			tap(KEY_ENTER)
			await step(2)
			if not await story():
				return false
			fresh_level()
	await end("could not win in time")
	return false

func measure() -> Dictionary:
	var out := {"hearts": game.hp, "score": game.score, "dark": snappedf(game.dark, .1), "pace": snappedf(game.pace, .1), "notice": game.fx.notice if game.fx.notice_left > 1 else "", "boosts": game.boosts.size()}
	if world.has_method("where"):
		out["hero x"] = roundi(world.where().x)
		out["hero y"] = roundi(world.where().y)
	if "things" in world:
		out["enemies"] = alive(["foe", "boss"]).size()
		out["pickups"] = alive(["pickup"]).size()
	return out

func try_extras():
	# Presses the keys of new rules now and then, and writes down what changed after a rule said it acted
	if danger or not game.has_node("Extras"):
		return
	if effects_at >= 0 and ticks > effects_at + 40:
		var now := measure()
		var changed := {}
		for what in now:
			if now[what] != effects_before.get(what):
				changed[what] = [effects_before.get(what), now[what]]
		facts.get_or_add("effects", []).append(changed)
		effects_at = -1
	var acted: int = 0
	for extra in game.extras():
		acted += extra.did
	if effects_at < 0:
		if acted > effects_seen and facts.get("effects", []).size() < 6:
			effects_at = ticks
		else:
			effects_before = measure()
	effects_seen = acted
	for code in game.options.get("tries", []):
		if ticks % 90 == 45 and game.state == "play":
			tap(OS.find_keycode_from_string(code))

func fresh_level():
	only([])               # a new level wants the keys pressed anew
	best_near = INF
	near_since = ticks
	path.clear()
	plan_left = 0
	memory.erase("floor")

func move():
	if game.state == "play" and not danger:
		if game.options.get("hint") and not seen.has("hint") and game.clock > .4:
			press("Hint", KEY_H)
		if "shuffles" in world and world.style != "join" and not seen.has("shuffle") and game.clock > .2:
			press("Shuffle", KEY_S)
	if game.state == "talk":
		await story()
		return
	if game.state != "play":
		await step(1)
		return
	if world.has_method("advance"):
		walk()
	else:
		board()
	try_extras()
	await step(1)
	watch()
	for what in ["hatched", "newplace", "bonus", "pulled", "found", "ghost", "tide", "town", "fetched", "fought", "pal", "extra", "swoop", "chase", "shoot", "angry", "wind", "buy", "cover", "gate", "wave", "post", "combo", "build", "boss", "bite", "hook", "place", "chore", "sell", "prestige", "visitor", "hint", "bomb", "bumper"]:
		if seen.has(what) and not photos.has(what) and photos.size() < 12 and (what != "tide" or tides() > 3):
			await photo(what)

# ---- a hero who walks ------------------------------------------------------------------------

func alive(roles: Array) -> Array:
	return world.things.filter(func(x): return not x.gone and x.role in roles)

func aim_for():
	# What a player would go for next. Returns the thing, or null for the way on.
	var me: Vector2 = world.me.at
	if danger:
		# Each kind of danger has to hurt once
		var bad := alive(["foe", "boss", "hazard"])
		var fresh := bad.filter(func(x): return not seen.get("hurt", {}).has(x.label) and memory.get(x, 0) < 1800)
		bad = fresh if fresh else bad
		if world.flat and world.has("run"):
			bad = bad.filter(func(x): return x.now.y < me.y - 20)
		bad.sort_custom(func(a, b): return a.now.distance_to(me) < b.now.distance_to(me))
		falls_too = fresh.is_empty()
		if bad:
			memory[bad[0]] = memory.get(bad[0], 0) + 4
			return bad[0]
		return null
	var next = world.next_gate()
	if next and game.goal.kind == "laps":
		for x in alive(["hazard"]):
			if not seen.get("spin", {}).has(x.label) and x.now.distance_to(me) < 260:
				return x                 # once into every kind of puddle
		return next
	var todo := []
	for x in alive(["pickup", "friend", "shop", "chore", "stall", "post", "foe", "boss", "patch", "hide", "zone", "goal"]).filter(func(x): return not drowned(x)):
		match x.role:
			"friend", "hide":
				if not memory.has(x):
					todo.append(x)
			"shop":
				if not x.used and world.money() >= x.price:
					todo.append(x)
			"stall":
				if not x.used and world.purse > world.spent and not alive(["pickup"]).any(func(y): return y.counts):
					todo.append(x)
			"chore":
				if not x.used and (not x.needs or world.bag.get(x.needs, 0) > 0):
					todo.append(x)
			"post":
				if not x.used:
					todo.append(x)
			"zone":
				if world.flat and not x.used:
					todo.append(x)
			"foe", "boss":
				if x.beaten != "none" and (x.role == "boss" or game.goal.kind in ["beat", "score"] or not seen.get("beat", {}).has(x.label)):
					if not (x.beaten == "stomp" and world.flat and not world.has("jump")):
						todo.append(x)
			"goal":
				if world.open_goal():
					todo.append(x)
			_:
				if memory.get(x, 0) < 900:
					todo.append(x)
	if world.flat and world.has("run"):
		todo = todo.filter(func(x): return x.now.y < me.y - 20 and (x.role == "goal" or absf(x.now.x - me.x) < me.y - x.now.y))
	if todo.is_empty():
		for x in alive(["pickup", "patch"]):
			memory.erase(x)             # those it gave up on get another chance
		return null
	if world.flat and not world.hollow:
		todo.sort_custom(func(a, b): return cost(a, me) < cost(b, me))
	else:
		# Along the way: what is on the nearest floor of the route comes first
		todo.sort_custom(func(a, b): return route(a) < route(b))
	return todo[0]

func drowned(x) -> bool:
	return world.get("rise") != null and world.rise.way == "around" and world.rise.over(x.now)

func cost(x, me: Vector2) -> float:
	return x.now.distance_to(me) + (3000 if x.role == "goal" else 700 if x.role == "boss" else -900 if x.role in ["friend", "hide", "shop"] else 0)

func route(x) -> float:
	var i := floor_of(x.base, x.height)
	return i * 1000 + (x.base.x if world.way != "up" else 0.0) * .1 + (900 if x.role == "goal" else 0)

func floor_of(at: Vector2, up := 0.0) -> int:
	var best := 0
	var near := INF
	for i in world.floors.size():
		var f = world.floors[i]
		if f.solid() and world.flat or f.does == "wall":
			continue
		var r: Rect2 = f.rect()
		var gap := Vector2(maxf(0, maxf(r.position.x - at.x, at.x - r.end.x)), maxf(0, r.position.y - at.y - 90) + maxf(0, at.y - r.position.y) * 2)
		if world.flat:
			gap = Vector2(maxf(0, maxf(r.position.x - at.x, at.x - r.end.x)), maxf(0, maxf(r.position.y - at.y, at.y - r.end.y)))
		if gap.length() < near:
			near = gap.length()
			best = i
	return best

func walk():
	if plan_left > 0:
		plan_left -= 1
		carry_on()
		return
	var target = aim_for()
	if danger and target == null:
		only([UP if world.flat else RIGHT] if not world.flat or world.hollow else [])
		return
	var me: Dictionary = world.me
	var to: Vector2 = target.now if target else me.at + (Vector2(480 - me.at.x, -300) if world.flat and world.has("run") else Vector2(600, 0))
	var want_up: float = target.height if target else 0.0
	if target and target.role in ["chore", "stall"] and target.near:
		only([])
		if target.stage != 1 and every(9):
			tap(KEY_E)
		return
	if target and target.role in ["friend", "shop"] and target.near:
		tap(KEY_E)
		memory[target] = 1
		only([])
		return
	if target and target.role == "hide" and world.hidden():
		memory[target] = 1
		note("hidden", target.label)
	if target and target.role in ["pickup", "patch"] and target.now.distance_to(me.at) < 130:
		memory[target] = memory.get(target, 0) + 3
	var shooting: bool = world.has("shoot") and not danger and alive(["foe", "boss"]).any(func(x): return x.beaten in ["shot", "both"] and x.now.distance_to(me.at) < 400 and (world.flat or absf(x.now.y - me.at.y) < x.size + 16 and signf(x.now.x - me.at.x) == world.face))
	if shooting:
		tap(KEY_F)
	var stomping: bool = target != null and target.role in ["foe", "boss"] and target.beaten in ["stomp", "both"] and not danger
	if stomping and target.role == "boss" and target.sore > 0:
		to.x = target.now.x + (150 if me.at.x > target.now.x else -150)        # it cannot be hit again yet: keep off
		stomping = false
	var keeping: bool = target != null and target.role in ["foe", "boss"] and target.beaten == "shot" and not danger and not (world.flat and not world.hollow and world.bump_line(me.at, target.now))
	if world.flat and not world.hollow:
		to = along(me.at, to) if not keeping or world.bump_line(me.at, to) else to
	else:
		to = over(me, target, to)
	# Try what a second of each move would bring
	var choices := []
	var ways := [Vector2.ZERO, Vector2.LEFT, Vector2.RIGHT]
	if world.flat:
		ways = [Vector2.ZERO]
		for i in 8:
			ways.append(Vector2.from_angle(i * PI / 4))
	var grounded: bool = me.on != null or world.flat and not world.hollow and me.up <= 0
	var jumps: bool = not world.flat or world.has("jump")
	if not world.flat and world.way == "up" and world.thin(me.on):
		choices.append([Vector2.DOWN, false, 3])
	for stick in ways:
		choices.append([stick, false, 0])
		if jumps and (grounded or world.has("fly")):
			choices.append([stick, true, 0])
			if world.can_double():
				choices.append([stick, true, 1])
			if stick and grounded:
				for later in [4, 8, 13]:            # run on and jump a little later
					choices.append([stick, true, 10 + later])
			if stick and not world.flat:
				choices.append([stick, true, 2])
				choices.append([stick, false, 3])
		elif jumps and world.can_double() and me.jumps == 1:
			choices.append([stick, true, 0])
	var top := -INF
	var stuck: bool = ticks - near_since > 420
	for choice in choices:
		var worth := look_ahead(choice, to, want_up, stomping, keeping, target)
		if stuck:
			worth += dice.randf() * 260
		if worth > top:
			top = worth
			plan = {"stick": choice[0], "jump": choice[1] and choice[2] < 10, "more": choice[2], "age": 0}
	var close: float = (to - me.at).length()
	if close < best_near - 8 or target != memory.get("target"):
		best_near = close
		near_since = ticks
		memory.target = target
	elif ticks - near_since > 700:
		best_near = INF
		near_since = ticks
	if OS.get_cmdline_user_args().size() > 2 and (ticks % 30 < 3 or OS.get_cmdline_user_args()[2] == "2"):
		print(ticks, " at ", me.at.round(), " on ", me.on != null, " jumps ", me.jumps, " for ", target.label if target else "-", " ", to.round(), " plan ", plan, " worth ", top)
	plan_left = 3 if not (plan.jump and grounded) else 5
	carry_on()

func carry_on():
	var keys := []
	var stick: Vector2 = plan.stick
	if game.view == "first" and stick:
		var off := wrapf(stick.angle() - world.turn, -PI, PI)
		if absf(off) > .16:
			keys.append(RIGHT if off > 0 else LEFT)
		if absf(off) < .5:
			keys.append(UP)
	else:
		if stick.x < -.3: keys.append(LEFT)
		if stick.x > .3: keys.append(RIGHT)
		if stick.y < -.3: keys.append(UP if world.flat else KEY_W)
		if stick.y > .3: keys.append(DOWN)
	if plan.jump and (plan.age == 0 or plan.more == 2):
		keys.append(KEY_SPACE)
	if plan.more == 1 and plan.age == 4:
		plan_left = 0
	if world.has("glide") and world.me.v.y > 0 and not world.flat:
		keys.append(KEY_SPACE)
	if world.has("dash") and not seen.has("dash") and (world.me.on or world.flat) and stick:
		keys.append(KEY_SHIFT)
	if held.get(KEY_SPACE, false) and plan.jump and plan.age == 0:
		key(KEY_SPACE, false)
	only(keys)
	plan.age += 1

func look_ahead(choice: Array, to: Vector2, up: float, stomping: bool, keeping: bool, target) -> float:
	var s: Dictionary = world.me.duplicate()
	var stick: Vector2 = choice[0]
	var worth := 0.0
	var dt := 1.0 / 30
	var flying: bool = s.on == null and (not world.flat or world.hollow)
	var steps := (48 if flying else 34) if not world.flat or world.hollow else 16
	var near := 2000.0
	var bad := []
	var bonus := 0.0
	for x in world.things:
		if x == target and x.role == "hazard" and not danger:
			continue
		if (world.dangerous(x) or x.role == "boss" and not x.gone or x.does == "sleep" and not x.gone) and x.now.distance_to(s.at) < 520:
			if danger and world.flat and not world.hollow and x.does in ["chase", "sleep"] and world.bump_line(x.now, s.at):
				continue            # there is a wall between: waiting here for it is no use
			bad.append(x)
	for k in steps:
		var ahead := (k + 1) * dt
		var press: bool = choice[1] and (k == maxi(0, choice[2] - 10) or choice[2] == 1 and k == 11)
		var way := stick
		if choice[2] == 2 and k > 8 or choice[2] == 3 and k > 4:
			way = Vector2.ZERO
		if not world.advance(s, way, press, world.has("glide"), dt, ahead):
			return 2000.0 if danger and falls_too else -4000.0 + k * 20 - near
		if s.on == null and k > 1:
			flying = true
		for x in bad:
			if x.sore > ahead:
				continue
			if world.meets(s, x, ahead):
				if danger:
					return 3000.0 - k * 20
				if x.beaten in ["stomp", "both"] and world.above(s, x, ahead):
					return 2500.0 - k * 10 if stomping and x == target else 200.0 - k - near
				if game.safe < ahead + .1 and not world.hidden():
					return -2500.0 + k * 30 - near
		if not danger:
			for shot in world.shots:
				if not shot.mine and (shot.at + shot.v * ahead).distance_to(s.at) < world.size() + 14 and game.safe < ahead:
					worth -= 60
		var d: Vector2 = to - s.at
		var far := absf(d.x) + absf(d.y) * (1.0 if world.flat else .45) + (absf(up - s.up) * .5 if world.flat else 0.0)
		near = minf(near, far)
		if world.flat and not world.hollow and far < 9 and not danger:
			return worth + 60 - k
		if target and target.role in ["pickup", "goal", "post", "patch", "gate", "hide", "hazard"] and world.meets(s, target, ahead):
			if not bonus:
				bonus = 1500.0 - k * 12
			if world.flat and not world.hollow:
				break
		if flying and s.on != null and (not world.flat or world.hollow):
			# It landed. Can it stand there, or does it slide off the other side?
			for i in 7:
				if not world.advance(s, Vector2.ZERO, false, false, dt, ahead + i * dt) or s.on == null:
					worth -= 260
					break
			break
		if k > 1 and (s.v.y < -world.high() * 1.3 if not world.flat else s.rise > world.high() * 1.3):
			break                   # a spring threw it up again
	var last: Vector2 = to - s.at
	var rest := absf(last.x) + absf(last.y) * (1.0 if world.flat else .45)
	if keeping:
		# Stay at a distance from what is shot at
		var far_off: float = target.now.distance_to(s.at)
		rest = absf(far_off - 210) + (absf(target.now.y - s.at.y) * 2 if not world.flat else 0.0)
		if not world.flat and signf(target.now.x - s.at.x) != (signf(stick.x) if stick.x else world.face):
			rest += 90
		near = rest
	if not world.flat and s.on == null and s.v.y > 60:
		var under: bool = world.floors.any(func(f): return not f.gone(1) and f.rect(1).position.y > s.at.y and absf(f.rect(1).get_center().x - s.at.x) < f.size.x / 2 + 40)
		if not under:
			worth -= 900
	if world.flat and world.hollow and s.on == null and world.under(s.at, s.up + 10, 1.0) == null:
		worth -= 900
	if choice[1]:
		worth -= 6
	if choice[2] >= 10:
		worth -= 2 * choice[2]          # or it would put the jump off for ever in front of a box
	if world.flat and not world.hollow and not keeping:
		return worth + bonus if bonus else worth - rest * .4 - near * .65       # to pass there counts more than to stop there
	return worth + bonus if bonus else worth - rest * .75 - near * .3

func over(me: Dictionary, target, to: Vector2) -> Vector2:
	# Floor by floor along the level
	if me.on != null and world.floors.has(me.on) and me.on.does != "wall":
		memory.floor = world.floors.find(me.on)
	else:
		for f in world.floors:
			if f.does == "bounce" and (f.rect().grow(8).has_point(me.at) and me.up < f.top + 70 if world.flat else absf(f.rect().get_center().x - me.at.x) < f.size.x / 2 and absf(me.at.y + 20 - f.rect().position.y) < 60):
				memory.floor = world.floors.find(f)
	var here: int = memory.get("floor", 0)
	var there: int = floor_of(target.base, target.height) if target else world.floors.size() - 1
	if here == there:
		return to
	var next: int = here + signi(there - here)
	while next != there and world.floors[next].solid() and world.flat:
		next += signi(there - here)
	var r: Rect2 = world.floors[next].rect(.35)
	if world.flat:
		return Vector2(clampf(me.at.x, r.position.x + 30, r.end.x - 30), clampf(me.at.y, r.position.y + 30, r.end.y - 30))
	return Vector2(clampf(me.at.x, r.position.x + minf(40, r.size.x / 2), r.end.x - minf(40, r.size.x / 2)), r.position.y - 20)

func shut(at: Vector2, r: float) -> bool:
	# A wall, or a danger that does not move
	if world.get("rise") and world.rise.way == "around" and not danger and world.rise.over(at) and not world.rise.over(world.me.at):
		return true
	if world.bump(at, r):
		# A door that slides open by itself is only waited for
		return not world.floors.any(func(f): return f.does == "shutter" and f.rect().grow(r).has_point(at))
	if danger or game.goal.kind == "laps":
		return false
	for x in world.things:
		if x.role == "hazard" and x.does == "still" and absf(x.base.x - at.x) < (x.size + world.size()) * .78 and absf(x.base.y - at.y) < (x.size + world.size()) * .78:
			return true
	return false

func shut_line(from: Vector2, to: Vector2) -> bool:
	for i in range(1, ceili(from.distance_to(to) / 14) + 1):
		if shut(from.move_toward(to, i * 14), world.size() * .66):
			return true
	return false

func along(from: Vector2, to: Vector2) -> Vector2:
	# The way around walls, on a grid of 24 pixels
	if not shut_line(from, to):
		return to
	if ticks - path_at < 24 and path.size() and path[-1].distance_to(to) < 40:
		return corner(from)
	path_at = ticks
	var area: Rect2 = world.area
	var cell := 24.0
	var size := Vector2i((area.size / cell).ceil())
	var at := func(p: Vector2) -> Vector2i: return Vector2i(((p - area.position) / cell).floor()).clamp(Vector2i.ZERO, size - Vector2i.ONE)
	var first: Vector2i = at.call(from)
	var last: Vector2i = at.call(to)
	var came := {last: last}
	var line := [last]
	var i := 0
	while i < line.size() and not came.has(first):
		var c: Vector2i = line[i]
		i += 1
		for way in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT, Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]:
			var n: Vector2i = c + way
			if came.has(n) or n.x < 0 or n.y < 0 or n.x >= size.x or n.y >= size.y:
				continue
			if way.x and way.y and (shut(area.position + (Vector2(c.x + way.x, c.y) + Vector2(.5, .5)) * cell, world.size() * .72) or shut(area.position + (Vector2(c.x, c.y + way.y) + Vector2(.5, .5)) * cell, world.size() * .72)):
				continue
			var middle: Vector2 = area.position + (Vector2(n) + Vector2(.5, .5)) * cell
			if n != first and n != last and shut(middle, world.size() * .72):
				continue
			came[n] = c
			line.append(n)
	path = []
	if not came.has(first):
		return to
	var c := first
	while c != last:
		c = came[c]
		path.append(area.position + (Vector2(c) + Vector2(.5, .5)) * cell)
	path.append(to)
	return corner(from)

func corner(from: Vector2) -> Vector2:
	var out: Vector2 = path[0]
	for p in path:
		if shut_line(from, p):
			break
		out = p
	if out == path[0]:
		var near := INF
		for i in path.size():
			if path[i].distance_to(from) < near:
				near = path[i].distance_to(from)
				out = path[mini(i + 1, path.size() - 1)]
	return out

# ---- games on one screen ---------------------------------------------------------------------

const WAYS := {"L": LEFT, "R": RIGHT, "U": UP, "D": DOWN}

func every(many: int) -> bool:
	# A person does not press sixty times a second
	if ticks < memory.get("wait", 0):
		return false
	memory.wait = ticks + many
	return true

func steer(to: Vector2, near := 8.0):
	var keys := []
	var d: Vector2 = to - world.hero
	if d.x < -near: keys.append(LEFT)
	if d.x > near: keys.append(RIGHT)
	if d.y < -near: keys.append(UP)
	if d.y > near: keys.append(DOWN)
	only(keys)

func board():
	match str(world.get_script().resource_path).get_file():
		"shower.gd": bot_shower()
		"paddle.gd": bot_paddle()
		"snake.gd": bot_snake()
		"cross.gd": bot_cross()
		"flap.gd": bot_flap()
		"crates.gd": bot_crates()
		"cards.gd": bot_cards()
		"gems.gd": bot_gems()
		"tiles.gd": bot_tiles()
		"clicker.gd": bot_clicker()
		"moles.gd": bot_moles()
		"stack.gd": bot_stack()
		"quiz.gd": bot_quiz()
		"echo.gd": bot_echo()
		"drop.gd": bot_drop()
		"tower.gd": bot_tower()
		"four.gd": bot_four()
		"fishing.gd": bot_fishing()
		"beams.gd": bot_beams()
		"kick.gd": bot_kick()
		"farm.gd": bot_farm()
		"links.gd": bot_links()
		"pipes.gd": bot_pipes()
		"sort.gd": bot_sort()
		"pinball.gd": bot_pinball()
		"beat.gd": bot_beat()

func bot_shower():
	if ticks % 3:
		return
	if world.guard and not danger and not (world.chief and world.chief.here):
		# First what would fall on the guarded one, the lowest before the others
		var one = null
		for item in world.items:
			if item.kind.role == "bad" and item.at.y < world.hero.y - 40:
				var haste: float = item.at.y + (600 if absf(item.at.x - 480) < 70 else -absf(item.at.x - world.hero.x))
				if one == null or haste > one[0]:
					one = [haste, item.at.x]
		var off: float = (one[1] if one else 480.0) - world.hero.x
		only([KEY_SPACE] + ([LEFT] if off < -9 else [RIGHT] if off > 9 else []))
		return
	var best := -INF
	var pick := Vector2.ZERO
	var ways := [Vector2.ZERO, Vector2.LEFT, Vector2.RIGHT]
	if world.free or world.way == "left":
		ways += [Vector2.UP, Vector2.DOWN, Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]
	var line: Vector2 = world.heading()
	for way in ways:
		var worth: float = -.02 * absf(world.hero.x - 480) if world.way != "left" else -.03 * (absf(world.hero.x - 160) + absf(world.hero.y - 284))
		for k in range(1, 25):
			var t := k / 24.0
			var at: Vector2 = (world.hero + way * 330 * minf(t, .35)).clamp(Vector2(24, 88), Vector2(936, 480))
			for item in world.items:
				var p: Vector2 = item.at + line * world.speed * game.pace * item.kind.get("pace", 1.0) * t if not world.rows else item.at
				var close: bool = p.distance_to(at) < item.size + world.size() * .66 + (10 if item.kind.role == "bad" else 0)
				if close:
					worth += (400.0 if item.kind.role != "bad" else -900.0) * (1 if not danger else -1) / k
			for shot in world.shots:
				if not shot.mine and (shot.at + shot.v * t).distance_to(at) < world.size() + 14:
					worth += (-700.0 if not danger else 700.0) / k
			if k == 8:
				for item in world.items:
					var off := absf(item.at.x - at.x) if world.way != "left" else absf(item.at.y - at.y)
					if danger and item.kind.role == "bad" or not danger and item.kind.role == "good":
						worth -= off * .1
					elif not danger and world.shooting:
						worth += maxf(0, 60 - off) * (.6 if world.rows == 0 else 1.0) * (5.0 * item.at.y / 200 if world.guard and absf(item.at.x - 480) < 60 else 1.0)
				if world.chief and world.chief.here and not danger:
					worth -= (absf(world.chief.at.x - at.x) if world.way != "left" else absf(world.chief.at.y - at.y)) * .3
				if world.rows and not danger and world.items:
					var close: Array = world.items.map(func(i): return absf(41 + pingpong(i.at.x - 41 + world.march * (26 + 5 * world.beaten) * game.pace * (432 - i.at.y) / 560, 878) - at.x))
					worth -= close.min() * .8
		if worth > best:
			best = worth
			pick = way
	var keys := []
	if pick.x < 0: keys.append(LEFT)
	if pick.x > 0: keys.append(RIGHT)
	if pick.y < 0: keys.append(UP)
	if pick.y > 0: keys.append(DOWN)
	if world.shooting and not danger:
		keys.append(KEY_SPACE)
	only(keys)

func bot_paddle():
	if world.stuck:
		only([])
		if every(20):
			tap(KEY_SPACE)
		return
	if danger:
		steer(Vector2(900 if world.ball.x < 480 else 60, world.hero.y))
		return
	var aim_: float = world.ball.x
	if world.v.y > 0:
		aim_ = world.ball.x + world.v.x * (460 - world.ball.y) / world.v.y
		aim_ = 13 + pingpong(aim_ - 13, 934)
	# Not always with the middle, or the ball goes up and down for ever
	var side := sin(floorf(world.turns / 9) * 1.7) * 36
	if world.style == "bricks" and world.bricks.size() < 12 and world.bricks and world.v.y > 0:
		var to: Vector2 = world.bricks[0].box.get_center() - Vector2(aim_, 460)
		side = -clampf(to.x / absf(to.y) / .95, -.8, .8) * world.half()
	if world.style == "rival":
		side = -40.0 if world.rival < 480 else 40.0
	steer(Vector2(aim_ + side, world.hero.y), 6)

func bot_snake():
	if danger:
		only([])
		tap(UP)
		return
	var head: Vector2i = world.body[0]
	if memory.get("head") == head:
		return
	memory.head = head
	var best := -INF
	var pick := Vector2i.ZERO
	for way in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
		var next: Vector2i = head + way
		if way == -world.way or not world.open(next):
			continue
		var seen_ := {next: 0}
		var line := [next]
		var i := 0
		var far := 999
		while i < line.size() and i < 190:
			if line[i] == world.meal:
				far = mini(far, seen_[line[i]])
			for w in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
				if world.open(line[i] + w) and not seen_.has(line[i] + w):
					seen_[line[i] + w] = seen_[line[i]] + 1
					line.append(line[i] + w)
			i += 1
		var worth: float = minf(line.size(), world.body.size() * 2 + 6) * 40.0 - far
		if worth > best:
			best = worth
			pick = way
	if pick and pick != world.way:
		tap({Vector2i.UP: UP, Vector2i.DOWN: DOWN, Vector2i.LEFT: LEFT, Vector2i.RIGHT: RIGHT}[pick])

func bot_cross():
	if world.hop > 0 or not every(3):
		return
	if danger:
		tap(UP)
		return
	var now: int = world.lane
	var safe := func(lane: int, x: float) -> bool: return range(2, 20).all(func(k): return not world.bad(lane, x + (world.pace_of(lane) * k / 30.0 if lane >= 1 and lane <= world.lanes.size() and world.lanes[lane - 1] == "river" else 0.0), k / 30.0))
	var x: float = world.x
	for p in world.prizes:
		if absf(p.y - world.row(now)) < 8 and absf(p.x - x) > 28 and now % 2 == 1:
			var way := signi(int(p.x - x))
			if safe.call(now, x + way * 56):
				tap(LEFT if way < 0 else RIGHT)
				return
	if safe.call(now + 1, x):
		tap(UP)
	elif not safe.call(now, x):
		if safe.call(now, x - 56) and x > 90: tap(LEFT)
		elif safe.call(now, x + 56) and x < 870: tap(RIGHT)
		elif now > 0 and safe.call(now - 1, x): tap(DOWN)
	elif now >= 1 and now <= world.lanes.size() and world.lanes[now - 1] == "river" and (x < 120 or x > 840):
		tap(RIGHT if x < 120 else LEFT)

func bot_flap():
	if danger:
		return
	var next = null
	for post in world.posts:
		if post.x > world.hero.x - 50:
			next = post
			break
	var line: float = next.y + 26 if next else 290.0
	if world.hero.y > line and world.rise > -60:
		if every(6):
			tap(KEY_SPACE)

func bot_crates():
	if not memory.has("ways"):
		var file := FileAccess.open("res://ways.json", FileAccess.READ)
		memory.ways = JSON.parse_string(file.get_as_text())
	if memory.get("at_level", -1) != game.level:
		memory.at_level = game.level
		memory.step = 0
	if world.hero != world.at(world.me) or not every(4):
		return
	var way: String = memory.ways[game.level % world.maps.size()]
	if not seen.has("undo") and world.past.size() == 1 and memory.step == 1:
		press("Undo", KEY_Z)
		memory.step = 0
		return
	if world.traps and not seen.has("hurt") and memory.step == 0:
		for go in WAYS:
			if world.traps.has(world.me + {"L": Vector2i.LEFT, "R": Vector2i.RIGHT, "U": Vector2i.UP, "D": Vector2i.DOWN}[go]):
				tap(WAYS[go])
				return
	if memory.step < way.length():
		tap(WAYS[way[memory.step]])
		memory.step += 1

func bot_cards():
	if world.close_in > 0 or not every(12):
		return
	if memory.get("at_level", -1) != game.level:
		memory.at_level = game.level
		memory.known = {}
	var known: Dictionary = memory.known
	for i in world.cards.size():
		if world.cards[i].up:
			known[i] = world.cards[i].kind          # only what has been turned over
	var shut := range(world.cards.size()).filter(func(i): return not world.cards[i].up and not world.cards[i].found)
	var pick := -1
	if world.open.size() == 1:
		for i in shut:
			if known.get(i, -1) == world.cards[world.open[0]].kind:
				pick = i
	else:
		for i in shut:
			for k in shut:
				if i != k and known.has(i) and known.has(k) and known[i] == known[k]:
					pick = i
	if pick < 0:
		for i in shut:
			if not known.has(i):
				pick = i
				break
	if pick < 0 and shut:
		pick = shut[0]
	if pick >= 0:
		point(world.box(pick).get_center())

func bot_gems():
	if world.busy > 0 or not every(8):
		return
	if seen.get("swap", {}).get("", 0) > 2 and not seen.has("shuffle"):
		memory.pair = null
		press("Shuffle", KEY_S)
		return
	if world.first.x >= 0 and memory.get("pair"):
		point(world.at(memory.pair[1]))
		memory.pair = null
		return
	var best = null
	var most := 0
	for y in 7:
		for x in 9:
			for way in [Vector2i(1, 0), Vector2i(0, 1)]:
				var a := Vector2i(x, y)
				if world.good(a, a + way):
					world.swap(a, a + way)
					var many: int = world.runs().size() + y
					world.swap(a, a + way)
					if many > most:
						most = many
						best = [a, a + way]
	if best:
		memory.pair = best
		point(world.at(best[0]))

func bot_tiles():
	if not every(7):
		return
	if memory.get("at_level", -1) != game.level or memory.get("round", -1) != seen.get("start", {}).get("", 0) + seen.get("shuffle", {}).get("", 0):
		memory.at_level = game.level
		memory.round = seen.get("start", {}).get("", 0) + seen.get("shuffle", {}).get("", 0)
		memory.step = 0
	match world.style:
		"slide", "lights":
			if memory.step < world.back_way.size():
				point(world.at(world.back_way[memory.step]))
				memory.step += 1
		"join":
			var best := -INF
			var pick := ""
			for way in [["L", Vector2i.LEFT], ["D", Vector2i.DOWN], ["R", Vector2i.RIGHT], ["U", Vector2i.UP]]:
				var next: Array = world.pushed(way[1])
				if next[0] == world.cells:
					continue
				var worth: float = next[1] * 1.0 + next[0].count(0) * 14.0
				for i in 16:
					worth += next[0][i] * [0, 0, 1, 2, 1, 1, 2, 3, 2, 3, 5, 8, 14, 10, 7, 5][i] * .25
				if way[0] == "U":
					worth -= 200
				if worth > best:
					best = worth
					pick = way[0]
			if pick:
				tap(WAYS[pick])

func bot_clicker():
	if world.bonus and world.bonus_at != Vector2.INF:
		if every(6):
			point(world.bonus_at)
		return
	if world.ripe() and not seen.has("prestige") and seen.get("buy", {}).size() >= world.shop.size() and every(10):
		tap(KEY_0)
		return
	var fresh: Array = range(world.shop.size()).filter(func(i): return world.owned[i] == 0)
	for i in range(world.shop.size() - 1, -1, -1):
		if world.have >= world.price(i) and not world.locked(i) and (fresh.is_empty() or fresh.has(i) or world.owned[i] < 2) and every(6):
			if i % 2:
				tap(KEY_1 + i)
			else:
				point(world.card(i).get_center())
			return
	if every(8):
		point(world.hero)

func bot_moles():
	for i in 9:
		var h: Dictionary = world.holes[i]
		if h.up > 0 and h.up < world.stay / game.pace - .2 and h.hit == 0 and (h.kind == "good") != danger and every(6):
			if i % 2:
				tap(KEY_1 + i)
			else:
				point(h.at - Vector2(0, 18))
			return

func bot_stack():
	var off := absf(world.place(1.0 / 60) - world.slabs[-1].x)
	if (off > world.wide() * .8 if danger else off < 7) and every(12):
		tap(KEY_SPACE)

func bot_quiz():
	if world.wait > 0 or not every(20):
		return
	for i in world.answers.size():
		if (world.answers[i] == world.now.right) != danger:
			if i % 2:
				tap(KEY_1 + i)
			else:
				point(world.card(i).get_center())
			return

func bot_echo():
	if world.showing or not every(14):
		return
	var i: int = world.row[world.step_]
	if danger:
		i = (i + 1) % 4
	if i % 2:
		tap(KEY_1 + i)
	else:
		point(world.pad(i).get_center())

func bot_drop():
	if not every(3):
		return
	if memory.get("piece") != world.grid.count(-1) or not memory.has("goal"):
		memory.piece = world.grid.count(-1)
		var best := INF
		var form: Array = world.shape
		for turn in 4:
			for x in range(-2, 11):
				var at := Vector2i(x, world.at.y)
				if not world.fits(form, at):
					continue
				while world.fits(form, at + Vector2i.DOWN):
					at.y += 1
				var grid: Array = world.grid.duplicate()
				for c in form:
					if c.y + at.y >= 0:
						grid[(c.y + at.y) * 10 + c.x + at.x] = 1
				var full := range(16).filter(func(y): return range(10).all(func(i): return grid[y * 10 + i] >= 0)).size()
				var holes := 0
				var high := 0
				var rough := 0
				var last := -1
				for i in 10:
					var tall := 0
					for y in 16:
						if grid[y * 10 + i] >= 0:
							tall = maxi(tall, 16 - y)
						elif tall:
							holes += 1
					high += tall
					rough += absi(tall - last) if last >= 0 else 0
					last = tall
				var cost := high * .51 + holes * 3.6 + rough * .18 - full * 7.6
				if cost < best:
					best = cost
					memory.goal = [turn, x]
			form = world.turned(form)
		memory.turned = 0
	if memory.turned < memory.goal[0]:
		memory.turned += 1
		tap(UP)
	elif world.at.x != memory.goal[1] and memory.get("tries", 0) < 14:
		memory.tries = memory.get("tries", 0) + 1
		tap(LEFT if world.at.x > memory.goal[1] else RIGHT)
	else:
		memory.tries = 0
		memory.erase("goal")
		tap(KEY_SPACE)

func bot_tower():
	if danger or not every(30):
		return
	for i in [2, 4, 1, 3, 5, 6, 0]:
		var level: int = world.towers.get(i, {}).get("level", 0)
		if level == 0 and world.gold >= 5:
			point(world.PLACES[i])
			return
	for i in [2, 4, 1]:
		var level: int = world.towers.get(i, {}).get("level", 0)
		if level < 3 and world.gold >= 5 * (1 + level):
			point(world.PLACES[i])
			return

func bot_four():
	if world.wait > 0 or world.turn != 1 or world.over or not every(16):
		return
	var pick := -1
	if not danger:
		pick = world.wins(1)
		if pick < 0:
			pick = world.wins(2)
	if pick < 0:
		var free: Array = world.places()
		if danger:
			var last: Array = free.filter(func(i): return i != world.wins(2) and i != world.wins(1))
			free = last if last else free
			pick = free[dice.randi_range(0, free.size() - 1)]
		else:
			var middle := 4 if world.row == 3 else 38
			free.sort_custom(func(a, b): return world.at(a).distance_to(world.at(middle)) < world.at(b).distance_to(world.at(middle)))
			pick = free[0] if dice.randf() < .75 else free[dice.randi_range(0, free.size() - 1)]
	point(world.at(pick))

func bot_fishing():
	match world.mood:
		"bite":
			if not danger and every(12):
				tap(KEY_SPACE)
		"reel":
			if world.green() != danger and absf(sin(world.mark + .06)) < .3 and every(18):
				tap(KEY_SPACE)

func bot_beams():
	if world.won_in > 0 or not every(12):
		return
	if not memory.has("ways"):
		var file := FileAccess.open("res://ways.json", FileAccess.READ)
		memory.ways = JSON.parse_string(file.get_as_text())
	var want: Dictionary = memory.ways[game.level % world.maps.size()]
	for c in world.mirrors:
		if world.mirrors[c] != int(want.get("%d,%d" % [c.x, c.y], world.mirrors[c])):
			point(world.at(c))
			return

func bot_pinball():
	if world.waiting:
		only([])
		if every(20):
			tap(KEY_SPACE)
		return
	if danger:
		only([])
		return
	var keys := []
	for i in 2:
		var pivot: Vector2 = world.LEFT_ if i == 0 else world.RIGHT_
		var soon: Vector2 = world.ball + world.v / 30
		var near := Geometry2D.get_closest_point_to_segment(soon, pivot, world.tip(i))
		if world.v.y > 0 and near.distance_to(soon) < 24 and near.distance_to(pivot) > 14:
			keys.append([LEFT, RIGHT][i])
	if keys:
		only(keys)
		memory.wait = ticks + 9
	elif ticks > memory.get("wait", 0):
		only([])

func bot_sort():
	if world.items.is_empty() or not every(10):
		return
	if world.style == "recipe":
		var item = world.framed()
		if item and (item.kind == world.card[world.done_]) != danger:
			tap(KEY_SPACE)
		return
	if world.items[0].x > 860:
		return
	var i: int = world.items[0].kind
	if danger:
		i = (i + 1) % world.goods.size()
	if i % 2:
		tap(KEY_1 + i)
	else:
		point(world.box(i).get_center())

func bot_pipes():
	if world.won_in > 0 or not every(9):
		return
	if not memory.has("ways"):
		memory.ways = JSON.parse_string(FileAccess.open("res://ways.json", FileAccess.READ).get_as_text())
	var want: Dictionary = memory.ways[game.level % world.maps.size()]
	for c in want:
		var n: PackedStringArray = c.split(",")
		var cell := Vector2i(int(n[0]), int(n[1]))
		if world.cells[cell] != int(want[c]):
			point(world.at(cell))
			return

func bot_kick():
	if danger:
		steer(Vector2(60, 95))
		return
	if not world.mine:
		steer(world.ball + world.v * .15)
		return
	# Run up at the top or the bottom, and shoot into the other corner
	var top: bool = (game.got + losses + ticks / 420) % 2 == 0
	if world.hero.x > 800:
		memory.back = true
	elif world.hero.x < 660:
		memory.back = false
	if memory.get("back", false):
		steer(Vector2(600, 130.0 if top else 422.0))
	elif world.hero.x < 700 or absf(world.guard_y - (329 if top else 223)) < 62:
		var line := 150.0 if top else 402.0
		for one in world.others:
			if one.at.x > world.hero.x - 10 and one.at.distance_to(world.hero) < 130 and absf(one.at.y - world.hero.y) < 60:
				line = world.hero.y + (-90 if one.at.y > world.hero.y else 90)
		steer(Vector2(760, clampf(line, 90, 480)))
	else:
		only([RIGHT, DOWN if top else UP])
		if every(6):
			tap(KEY_SPACE)

func bot_farm():
	if world.thief and not world.thief.off and world.thief.at.x < 800:
		steer(world.thief.at)
		return
	if world.stall and (world.carried >= 4 or world.carried and world.beds.all(func(b): return b.age >= 0 and b.wet and not world.ripe(b))):
		if world.hero.distance_to(world.STALL) > 50:
			steer(world.STALL + Vector2(-30, 0))
		else:
			only([])
			if every(8):
				tap(KEY_SPACE)
		return
	if world.gold >= world.price() and every(10):
		tap(KEY_B)
		return
	var best = null
	var near := INF
	for bed in world.beds:
		if world.ripe(bed) or bed.age < 0 or not bed.wet:
			var far: float = bed.at.distance_to(world.hero) - (200 if world.ripe(bed) else 0)
			if far < near:
				near = far
				best = bed
	if best == null:
		only([])
	elif world.hero.distance_to(best.at) < 30:
		only([])
		if every(8):
			tap(KEY_SPACE)
	else:
		steer(best.at)

func bot_links():
	if not every(2):
		return
	if memory.get("at_level", -1) != game.level:
		memory.at_level = game.level
		memory.line = []
	if memory.line.is_empty():
		var rows: PackedStringArray = world.answers[game.level % world.answers.size()].split("|")
		for c in world.dots:
			if world.whole(world.dots[c]):
				continue
			# From one dot along the cells of its colour
			var line := [c]
			var more := true
			while more:
				more = false
				for w in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
					var n: Vector2i = line[-1] + w
					if Rect2i(Vector2i.ZERO, world.size).has_point(n) and rows[n.y][n.x] == world.dots[c] and not line.has(n):
						line.append(n)
						more = true
						break
			memory.line = line
			mouse_button(world.at(c), true)
			return
	else:
		memory.line.pop_front()
		if memory.line.is_empty():
			mouse_button(world.hero, false)
		else:
			point(world.at(memory.line[0]), false)

func mouse_button(at: Vector2, down: bool):
	point(at, false)
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = down
	event.position = root.get_final_transform() * at
	event.global_position = event.position
	root.push_input(event)

func bot_beat():
	if danger:
		return
	for n in world.notes:
		if absf(n.y - world.LINE) < 9 and every(3):
			tap([LEFT, DOWN, UP, RIGHT][n.lane])
			return
