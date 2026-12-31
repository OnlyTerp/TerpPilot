extends Node2D
# What the side view and the view from above share: the figures of a level, shots, touching.
const Art := preload("art.gd")
const Hero := preload("hero.gd")
const Thing := preload("thing.gd")
const Ghost := preload("ghost.gd")
const Rise := preload("rise.gd")
@export var speed := 250.0
@export var jump := 500.0
@export var gravity := 1240.0
## double, glide, dash, shoot, run (by itself), fly, drive, eat
@export var moves: PackedStringArray
## Enemies that keep coming: label, look, tint, count, waves, does, speed, health, beaten, points
@export var waves := {}
@export var way := "across"
## The whole ground is slippery
@export var icy := false
## The hero floats this high over the ground. For the eye only
@export var hover := 0.0
var game
var flat := false
var map
var floors := []
var things := []
var gates := []
var shots := []
var me := {}
var body
var spawn := Vector2.ZERO
var saved: Vector2
var face := 1.0
var aim := Vector2.RIGHT
var stride := 0.0
var moving := false
var ready_in := 0.0
var spent := 0
var purse := 0
var gold := 0               # what a stall paid for the things he brought
var bag := {}
var keys := 0
var keys_all := 0
var extra_jump := false
var fuel := 1.0              # of the jetpack
var flaming := false
var wave := 0
var wave_left := 0
var wave_age := 0.0
var next_in := 0.0
var beaten_all := 0
var gate := 0
var hearts := true
var ghost
var rise

func load_level(index: int):
	for node in get_children():
		node.free()
	floors.clear()
	things.clear()
	gates.clear()
	shots.clear()
	map = game.level_scenes[index].instantiate()
	add_child(map)
	for node in map.get_children():
		if node.name.begins_with("Start"):
			spawn = node.position
	for node in map.get_children():
		if "sway" in node:
			node.setup(self)
			floors.append(node)
	for node in map.get_children():
		if "role" in node:
			node.setup(self, things.size())
			things.append(node)
			if node.role == "gate":
				gates.append(node)
	saved = spawn
	spent = 0
	purse = 0
	gold = 0
	bag.clear()
	keys = 0
	keys_all = things.filter(func(x): return x.role == "pickup" and x.power == "key").size()
	extra_jump = false
	wave = 0
	wave_left = 0
	wave_age = 99.0
	next_in = 1.0
	beaten_all = 0
	gate = 0
	match game.goal.get("kind", "reach"):
		"beat": game.need = int(waves.get("count", 0)) * int(waves.get("waves", 0)) + things.filter(func(x): return x.role in ["foe", "boss"] and x.beaten != "none").size()
		"laps": game.need = gates.size() * int(game.goal.get("count", 3))
		"cover": game.need = things.filter(func(x): return x.role == "patch").size()
		"score": game.need = int(game.goal.get("count", 10))
		_: game.need = things.filter(func(x): return x.role in ["chore", "stall"] or x.role == "pickup" and x.counts).size()
	body = Hero.new()
	body.world = self
	add_child(body)
	ghost = null
	rise = null
	begin_view()
	respawn()
	if game.options.get("rise"):
		rise = Rise.new()
		add_child(rise)
		rise.setup(self)
	if game.options.get("ghost"):
		ghost = Ghost.new()
		add_child(ghost)
		ghost.setup(self)

func begin_view():
	pass

func fresh() -> Dictionary:
	return {"at": saved, "v": Vector2.ZERO, "up": 0.0, "rise": 0.0, "on": null, "jumps": 0, "late": 0.0, "early": 0.0, "dash": 0.0}

func follow(delta: float):
	# What goes on beside the hero: the water that comes, the ghost of his best time
	if rise:
		rise.step(delta)
	if ghost and game.state == "play":
		ghost.step(delta)

func respawn():
	me = fresh()
	face = 1
	aim = Vector2.RIGHT
	shots.clear()

func where() -> Vector2:
	return seen(me.at, me.up)

func seen(at: Vector2, up := 0.0) -> Vector2:
	return at - Vector2(0, up)

func has(move: String) -> bool:
	return moves.has(move)

func size() -> float:
	return (20.0 if not game.boost("big") else 30.0) * (1 + minf(.8, .06 * game.got) if has("eat") else 1.0) * (.6 if game.boost("small") else 1.0)

func fast() -> float:
	return speed * ((1.2 if has("run") else 1.5) if game.boost("fast") else 1.0) * (.6 if game.boost("slow") else 1.0)

func high() -> float:
	return jump * (1.25 if game.boost("high") else 1.0)

func can_double() -> bool:
	return has("double") and (extra_jump or not things.any(func(x): return x.power == "jump"))

func jetting(delta: float):
	# Space held in the air: up, until it is empty. On the ground it fills again
	if not has("jet"):
		return
	var up: bool = game.down([KEY_SPACE, KEY_UP, KEY_W] if not flat else [KEY_SPACE]) and me.on == null and fuel > 0 and (not flat or me.up > 0)
	if up and not flaming:
		game.sound.play("jump", .5)
		game.tell("jet")
	flaming = up
	fuel = clampf(fuel + (-delta / 1.6 if up else delta * 1.2 if me.on != null or flat and me.up <= 0 else 0.0), 0, 1)

func lifted(s: Dictionary, hold: bool, delta: float) -> float:
	# How fast it goes up with the jetpack: the same for him and for the test that looks ahead
	return delta * 2300 if has("jet") and hold and s.on == null and fuel > 0 else 0.0

func hopping() -> float:
	return 24 * absf(sin(stride * PI / 7)) if has("hop") else 0.0

func hidden() -> bool:
	return things.any(func(x): return x.role == "hide" and x.now.distance_to(me.at) < x.size + 8)

func unlocked() -> bool:
	return keys >= keys_all

func open_goal() -> bool:
	return game.got >= game.need and unlocked() and waves_done() and not things.any(func(x): return x.role == "boss" and not x.gone)

func waves_done() -> bool:
	return waves.is_empty() or wave >= int(waves.waves) and wave_left <= 0 and not things.any(func(x): return x.role == "foe" and not x.gone and x.label == waves.label)

func next_gate():
	return gates[gate % gates.size()] if gates.size() else null

func counting() -> Dictionary:
	# What the number at the top is about: the treasure, or what the goal names
	if game.goal.get("kind") in ["reach", "collect"]:
		for x in things:
			if x.role == "pickup" and x.counts or x.role == "chore":
				return {"look": x.look, "tint": x.tint}
	if gates.size():
		return {"look": "flag", "tint": "gold"}
	for x in things:
		if x.role == "patch":
			return {"look": x.look, "tint": x.tint}
	return game.goal

func counters() -> Array:
	var out := []
	if gates.size():
		out.append("Lap %d / %d" % [mini(floori(gate / float(gates.size())) + 1, int(game.goal.get("count", 3))), int(game.goal.get("count", 3))])
	if waves:
		out.append("Wave %d / %d" % [wave, int(waves.waves)])
	if keys_all and game.goal.get("look") != "key":
		out.append("Keys %d / %d" % [keys, keys_all])
	if trade():
		out.append("Gold %d" % gold)
	elif things.any(func(x): return x.role == "shop"):
		out.append("Purse %d" % (purse - spent))
	var jobs := {}
	for x in things:
		if x.role == "chore":
			var word: String = "Catch" if x.verb == "fish" else x.verb.capitalize()
			jobs[word] = jobs.get(word, Vector2i.ZERO) + Vector2i(int(x.used), 1)
	for x in things:
		if x.role == "chore" and x.needs and out.size() < 3:
			out.append("%s %d" % [x.needs.capitalize(), bag.get(x.needs, 0)])
			break
	for word in jobs:
		if out.size() < 3:
			out.append("%s %d / %d" % [word, jobs[word].x, jobs[word].y])
	return out

func trade() -> bool:
	return things.any(func(x): return x.role == "stall")

func money() -> int:
	return gold if trade() else purse - spent

func prompt() -> String:
	for x in things:
		if x.near and not x.gone:
			return x.prompt()
	return ""

func free_way(_from: Vector2, to: Vector2, _size: float, _up := 0.0) -> Vector2:
	return to

func shoot(at: Vector2, v: Vector2, mine: bool, from = null):
	var shot: Dictionary = game.hero.get("shot", {})
	shots.append({"at": at, "v": v, "mine": mine, "age": 0.0, "look": shot.get("look", "bolt") if mine else "ball", "tint": shot.get("tint", "gold") if mine else "red", "who": from.label if from else "", "up": me.up if mine else 0.0})

func shot_step(delta: float):
	ready_in = maxf(0, ready_in - delta)
	var trigger := [KEY_F, KEY_X, KEY_CTRL] + ([KEY_SPACE, "click"] if flat and not has("jump") else [])
	if has("shoot") and ready_in <= 0 and (game.down(trigger) or game.hit_key(trigger)):
		ready_in = .28
		shoot(me.at + aim * 20, aim * 480, true)
		game.sound.play("shoot")
		game.tell("fire", game.hero.get("name", ""))
	for s in shots:
		s.at += s.v * delta
		s.age += delta
		if blocked(s.at, 5):
			s.age = 9
		elif s.mine:
			for x in things:
				if not x.gone and x.role in ["foe", "boss"] and x.beaten in ["shot", "both"] and x.now.distance_to(s.at) < x.size + 12:
					s.age = 9
					x.struck("shot")
					break
		elif s.at.distance_to(me.at) < size() + 5 and absf(me.up) < 40 and not hidden():
			s.age = 9
			game.hurt(s.who)
	shots = shots.filter(func(s): return s.age < 1.9)

func blocked(_at: Vector2, _r: float) -> bool:
	return false

func meets(s: Dictionary, x, ahead: float) -> bool:
	# Would the hero in this state touch it by then?
	var d: Vector2 = (x.place(ahead) if ahead else x.now) - s.at
	var reach: float = (x.size + size()) * .74
	return absf(d.x) < reach and absf(d.y) < reach and absf(s.up - x.height) < 40

func above(s: Dictionary, x, ahead: float) -> bool:
	if flat:
		return s.rise < 0 and s.up > x.height + 8
	return s.v.y > 0 and s.at.y < (x.place(ahead) if ahead else x.now).y - x.size * .35

func dangerous(x) -> bool:
	return not x.gone and x.role in ["foe", "boss", "hazard"] and x.sore <= 0 and not (x.does == "sleep" and not x.awake) and not (has("eat") and x.size < size())

const GOES := ["mine", "chop", "dig", "break", "smash", "clean", "sweep", "rescue", "catch", "pop", "collect", "harvest", "pick", "fish", "free", "extinguish", "scrub", "wipe"]

func contacts():
	# E is for the nearest one there is something to do with
	var one = null
	for x in things:
		if x.role in ["friend", "shop", "chore", "stall"] and not x.gone:
			x.near = false
			if x.role == "chore" and x.used or x.now.distance_to(me.at) >= (78 if x.verb != "fish" else 100):
				continue
			if one == null or worth(x) < worth(one):
				one = x
	if one:
		one.near = true
		if game.hit_key([KEY_E, KEY_ENTER]):
			use(one)
			if game.state != "play":
				return
	pull()
	for x in things:
		if x.secret and x.now.distance_to(me.at) < 170:
			x.secret = false
			game.sound.play("open", 1.4)
			game.burst(seen(x.now, x.height), "gold", 14)
			game.toast("You found it: %s" % x.label)
			game.tell("found", x.label)
		if x.role == "goal" and not x.over and open_goal():
			x.over = true
			if game.need > 0:
				game.sound.play("open", .8)
				game.tell("opened", x.label)
		if x.role in ["foe", "hazard"] and not x.gone:
			leap_over(x)
	for x in things:
		if x.gone or x.role in ["zone", "hide", "pal"]:
			continue
		if x.role in ["friend", "shop", "chore", "stall"]:
			continue
		if not meets(me, x, 0):
			continue
		match x.role:
			"pickup": pick(x)
			"patch":
				x.gone = true
				x.hide()
				game.got += 1
				game.add(x.points)
				if game.got % 4 == 0:
					game.sound.play("tick", .8 + .01 * (game.got % 40))
				game.tell("cover", x.label)
				game.tell("take", x.label)
				if not things.any(func(y): return y.role == "patch" and not y.gone and y.base.y == x.base.y):
					game.add(10, seen(x.now))
					game.sound.play("power")
					game.toast("Row done!")
					game.tell("row")
			"post":
				if not x.used:
					x.used = true
					saved = x.now - Vector2(0, 4)
					game.sound.play("open")
					game.toast("Checkpoint")
					game.tell("post", x.label)
			"goal":
				if open_goal():
					game.tell("reach", x.label)
					game.done()
					return
				elif not x.used:
					x.used = true
					game.toast("Not yet: %s" % ("beat the boss first" if game.got >= game.need and unlocked() else "find what is missing"))
			"gate":
				if x == next_gate():
					gate += 1
					game.got += 1
					game.sound.play("tick")
					game.add(2)
					game.tell("gate", x.label)
					if gate % gates.size() == 0 and game.got < game.need:
						game.toast("Next lap!")
						if ghost:
							ghost.finish()
						game.tell("lap")
			"foe", "boss", "hazard":
				if has("eat") and x.role == "foe" and x.size < size():
					x.gone = true
					x.hide()
					game.beat(x.label, x.points, seen(x.now), x.tint)
				elif above(me, x, 0) and x.beaten in ["stomp", "both"]:
					if x.struck("stomp"):
						bounce(1.0 if x.role == "boss" else .72)
						if x.role == "boss":
							game.safe = maxf(game.safe, 1.1)
				elif x.role == "hazard" and game.goal.get("kind") == "laps":
					# On a race track it costs time, not a heart
					if not game.boost("slow"):
						game.boosts.slow = game.clock + 1.6
						me.v = me.v.rotated(.9) * .4
						game.sound.play("hurt", 1.3)
						game.toast("Slippery!")
						game.tell("spin", x.label)
				elif x.does == "lap":
					# Two cars that touch: both lose a moment, nobody loses a heart
					if not game.boost("slow"):
						game.boosts.slow = game.clock + .7
						me.v = (me.at - x.now).normalized() * 260
						game.shake(4)
						game.sound.play("bump")
						game.tell("bump", x.label)
				elif dangerous(x) and not hidden():
					if game.hurt(x.label):
						knock(x.now)
						if game.state != "play":
							return

func pull():
	# A magnet: what is to be picked up flies to the hero
	if not game.boost("magnet"):
		return
	for x in things:
		if x.role == "pickup" and not x.gone and not x.power and x.now.distance_to(me.at) < 210:
			x.base = x.base.move_toward(me.at, 7)
			x.position = x.base
			x.now = x.base
			x.floor_node = null
			if not x.over:
				x.over = true
				game.tell("pulled", x.label)

func leap_over(x):
	# Jumped over it, and came down on the other side without touching it
	var d: Vector2 = x.now - me.at
	var beside: float = d.length() if flat else absf(d.x)
	if meets(me, x, 0) or not flat and absf(d.y) > 260:
		x.over = false
	elif beside < x.size and me.on == null and (me.up > x.height + 8 if flat else d.y > x.size * .5):
		x.over = true
	elif x.over and beside > x.size + 6 and (me.up <= 0 or me.on != null if flat else me.on != null):
		x.over = false
		game.tell("leap", x.label)

func worth(x) -> float:
	var idle: bool = x.role == "stall" and purse <= spent or x.role in ["friend", "shop"] and x.used or x.role == "chore" and x.needs and bag.get(x.needs, 0) < 1
	return x.now.distance_to(me.at) + (200.0 if idle else 0.0)

func knock(from: Vector2):
	me.v = Vector2(signf(me.at.x - from.x) * 200, -220) if not flat else (me.at - from).normalized() * 320

func bounce(part: float):
	if flat:
		me.rise = jump * part
	else:
		me.v.y = -jump * part
		me.jumps = 1

func pick(x):
	x.gone = true
	x.hide()
	purse += x.points if x.counts else 0
	bag[x.label] = bag.get(x.label, 0) + 1
	if x.power == "key":
		keys += 1
		if unlocked():
			game.toast("Unlocked!")
			game.sound.play("open")
			game.tell("unlocked", x.label)
	game.take(x.label, x.points if x.power != "key" or x.counts else 0, seen(x.now, x.height), x.counts)
	power(x.power)

func power(gift: String):
	match gift:
		"heal": game.heal()
		"shield":
			game.shield += 1
			game.toast("Shield!")
		"fast", "high", "big", "small", "slow", "magnet":
			game.boosts[gift] = game.clock + 6
			game.toast({"fast": "Speed!", "high": "Super jump!", "big": "Giant!", "small": "Tiny!", "slow": "Slow...", "magnet": "Magnet!"}[gift])
		"jump":
			extra_jump = true
			game.toast("Now you can jump twice!")
		"time":
			if game.timer:
				game.clock -= 8
				game.toast("+8 seconds")
		"star":
			game.safe = 6
			game.toast("Nothing can hurt you!")
	if gift and gift != "key":
		game.sound.play("power")
		game.tell("power", gift)

func use(x):
	if x.role == "friend":
		x.used = true
		game.talk(x.label, x.says if x.says else "Hello! Good luck out there.")
	elif x.role == "chore":
		chore(x)
	elif x.role == "stall":
		if purse > spent:
			var paid: int = (purse - spent) * x.price
			gold += paid
			if not x.used:
				game.got += 1
			spent = purse
			x.used = true
			game.sound.play("take")
			game.fx.float_up("+%d gold" % paid, seen(x.now, x.height))
			game.burst(seen(x.now, x.height), "gold", 16)
			game.tell("sell", x.label)
		else:
			game.toast("Nothing to sell yet")
	elif money() >= x.price:
		if trade():
			gold -= x.price
		else:
			spent += x.price
		x.used = true
		power(x.power if x.power else "heal")
		game.tell("buy", x.label)
	else:
		game.toast("You need %d" % x.price)

func chore(x):
	if x.verb == "fish":
		x.pull()
		return
	if x.needs and bag.get(x.needs, 0) < 1:
		game.toast("First find: %s" % x.needs)
		return
	x.hits -= 1
	if x.hits > 0:
		x.sore = .15
		game.sound.play("bump")
		game.burst(seen(x.now, x.height), x.tint, 7)
		return
	if x.needs:
		bag[x.needs] -= 1
	finish_chore(x)

func finish_chore(x):
	x.used = true
	if x.verb in GOES:
		x.gone = true
		x.hide()
	game.take(x.label, x.points, seen(x.now, x.height))
	game.tell("chore", x.label)

func wave_step(delta: float):
	if not waves:
		return
	var living := things.filter(func(x): return x.role == "foe" and not x.gone).size()
	wave_age += delta
	if wave_left <= 0 and (living == 0 or wave_age > 14) and wave < int(waves.waves):
		wave_age = 0.0
		wave += 1
		wave_left = int(waves.count)
		next_in = .9
		game.toast("Wave %d" % wave)
		game.tell("wave")
	next_in -= delta
	if wave_left > 0 and next_in <= 0:
		wave_left -= 1
		next_in = 1.1
		var foe := Thing.new()
		for key in ["label", "look", "tint", "does", "speed", "health", "beaten", "points", "size", "shoots", "reach"]:
			if waves.has(key):
				foe.set(key, waves[key])
		foe.role = "foe"
		foe.speed *= 1 + .18 * (wave - 1)            # every wave is faster than the one before
		foe.position = door_way(things.size())
		map.add_child(foe)
		foe.setup(self, things.size())
		things.append(foe)

func door_way(_i: int) -> Vector2:
	return spawn

func finish_check():
	if game.state != "play":
		return
	match game.goal.get("kind", "reach"):
		"collect", "laps", "cover":
			if game.got >= game.need and open_goal() and not things.any(func(x): return x.role == "goal"):
				game.done()
		"beat":
			game.got = things.filter(func(x): return x.role in ["foe", "boss"] and x.beaten != "none" and x.gone).size()
			if game.got >= game.need and not things.any(func(x): return x.role == "goal"):
				game.done()
		"score":
			game.got = mini(game.score, game.need)
			if game.got >= game.need and not things.any(func(x): return x.role == "goal"):
				game.done()

func figure_turn() -> float:
	return 0.0
