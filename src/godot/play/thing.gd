extends Node2D
# One figure in a level: a treasure, an enemy, a danger, the exit, somebody to talk to.
# Everything about it is in the Inspector. Copy it to have another one.
const Art := preload("art.gd")
## pickup, foe, hazard, boss, goal, friend, shop, post, hide, zone, gate, patch, pal
@export var role := "pickup"
@export var label := "coin"
@export var look := "coin"
@export var tint := "gold"
@export var size := 16.0
## still, patrol, hop, fly, swoop, chase, wander, roam, sleep, fall, roll, circle, lap
@export var does := "still"
@export var speed := 70.0
@export var reach := 80.0
@export var health := 1
## Every so many seconds it shoots; 0 is never
@export var shoots := 0.0
## stomp, shot, both, none
@export var beaten := "none"
## heal, shield, fast, high, big, small, jump, time, key, star
@export var power := ""
@export var points := 1
@export var counts := true
@export var says := ""
@export var price := 3
## Something to do beside it with E: water, feed, mine, fish, ...
@export var verb := ""
## One of these is used up for it
@export var needs := ""
## So many times E
@export var hits := 1
@export var height := 0.0
## What a companion does on the way: collect, fight, or nothing
@export var helps := ""
## Not to be seen until the hero comes near
@export var secret := false
## A halo of light around it
@export var glows := false
## It stands at this water: lake, river, sea, ...
@export var by := ""
## Goes left and right, or else up and down
@export var level_way := true
var world
var base := Vector2.ZERO
var floor_node
var age := 0.0
var now := Vector2.ZERO
var hp := 1
var gone := false
var over := false           # the hero is in the air above it
var used := false
var face := -1.0
var dive := -1.0
var dive_to := Vector2.ZERO
var sore := 0.0
var wait := 0.0
var awake := true
var chasing := false
var lap := 0
var near := false
var phase := 0.0
var stage := 0              # fishing: 1 the line is out, 2 a bite, 3 reeling in
var heading := Vector2.ZERO  # of one that roams: it turns when it likes, and at every wall
var turn_in := 0.0
var walked := 0.0
var dice := RandomNumberGenerator.new()

func setup(owner_world, index: int):
	world = owner_world
	base = position
	now = position
	hp = health
	phase = fposmod(index * 1.7, 3.0)
	dice.seed = 31 + index * 97 + 7 * world.game.level
	wait = shoots * (.5 + .13 * (index % 4)) if shoots else 0.0
	if not world.flat and role in ["foe", "pickup", "hazard", "boss"]:
		for f in world.floors:
			if f.rect().grow(4).has_point(position + Vector2(0, size + 6)) or f.does != "still" and absf(f.base.x - base.x) < f.size.x / 2 and absf(f.base.y - base.y) < 140:
				floor_node = f

func prompt() -> String:
	if role == "chore":
		if stage:
			return ["", "Wait for a bite ...", "A bite!  E", "Reel in!  E  E  E"][stage]
		return "E  %s" % ("Cast the line" if verb == "fish" else "%s%s" % [verb.capitalize(), "  (1 %s)" % needs if needs else ""])
	return {"friend": "E  Talk", "shop": "E  Buy: %d" % price, "stall": "E  Sell"}.get(role, "")

func pull():
	# E beside a fishing place
	match stage:
		0:
			stage = 1
			wait = 1.0 + fposmod(phase * .7 + age, 1.3)
			world.game.sound.play("jump", .7)
			world.game.tell("cast", label)
		1:
			stage = 0
			world.game.toast("Too early")
		2:
			stage = 3
			world.game.tell("bite", label)
		3:
			hits -= 1
			world.game.sound.play("tick", 1.5 - .1 * hits)
			world.game.burst(world.seen(now, height + size), "sky", 4)
			if hits <= 0:
				world.game.tell("reel", label)
				world.finish_chore(self)

func fish_step(delta: float, far: float):
	if stage and far > 150:
		stage = 0
	if not stage or stage == 3:
		return
	wait -= delta
	if wait <= 0 and stage == 1:
		stage = 2
		wait = 1.5
		world.game.sound.play("power")
	elif wait <= 0:
		stage = 0
		world.game.toast("It got away")

func rider() -> Vector2:
	return floor_node.way() if floor_node else Vector2.ZERO

func wave(a: float) -> float:
	# There and back again between -reach and reach, at an even speed
	var span := reach * 4 / maxf(1, speed)
	var part := fposmod(a / span + .25, 1.0)
	return reach * (4 * part - 1 if part < .5 else 3 - 4 * part)

func place(ahead := 0.0) -> Vector2:
	var a: float = age + ahead * world.game.pace * (1.5 if role == "boss" and hp * 2 <= health else 1.0)
	match does:
		"patrol", "roll": return base + (Vector2(wave(a), 0) if level_way or not world.flat else Vector2(0, wave(a)))
		"hop": return base + Vector2(wave(a), -absf(sin(a * 4)) * 34)
		"fly": return base + Vector2(wave(a), 24 * sin(a * 2.6))
		"wander": return base + Vector2(reach * sin(a * speed / 95), reach * .7 * sin(a * speed / 62 + phase)) if world.flat else base + Vector2(wave(a), 0)
		"circle": return base + Vector2.from_angle(a * speed / maxf(20, reach)) * reach
		"fall":
			var cycle := (a + phase) * speed / 250
			return Vector2(base.x + reach * sin(floorf(cycle) * 2.4), lerpf(base.y - 420, base.y, fposmod(cycle, 1)))
		"swoop":
			if dive >= 0:
				var u := clampf((dive + ahead) / 1.25, 0, 1)
				return Vector2(lerpf(now.x, dive_to.x, minf(1, ahead * 2.2)), lerpf(base.y, dive_to.y, sin(u * PI)))
			return base + Vector2(wave(a), 10 * sin(a * 3))
		"boss":
			if world.flat:
				return now.lerp(base + Vector2(reach * sin(a * .8), reach * .5 * sin(a * 1.3)), minf(1, ahead))
			return base + Vector2(wave(a), -90 * maxf(0, sin(a * 1.7)) if hp * 2 <= health or not shoots else 0.0)
		"roam", "flee": return now + heading * speed * world.game.pace * minf(ahead, maxf(.1, turn_in))
		"chase", "sleep":
			if chasing and ahead:
				return now + now.direction_to(world.me.at) * speed * world.game.pace * ahead
	return now if does in ["chase", "sleep", "lap", "pal"] else base

func roam_step(delta: float):
	turn_in -= delta * world.game.pace
	if turn_in <= 0:
		turn_in = dice.randf_range(.5, 1.9)
		# Now and then home again, or they would all end in one corner
		var far := now.distance_to(base) > reach * 3
		if world.flat:
			heading = now.direction_to(base) if far else Vector2.from_angle(dice.randf() * TAU)
		else:
			heading = Vector2(signf(base.x - now.x) if far else [-1.0, 1.0][dice.randi() % 2], 0)
		world.game.tell("roam", label)
	var to: Vector2 = now + heading * speed * world.game.pace * delta
	if world.flat:
		var free: Vector2 = world.free_way(now, to, size * .8)
		if absf(free.x - to.x) > .01:
			heading.x = -heading.x
		if absf(free.y - to.y) > .01:
			heading.y = -heading.y
		if free.distance_to(to) > .01:
			world.game.tell("bounced", label)
		now = free
	else:
		if absf(to.x - base.x) > reach:
			heading.x = signf(base.x - to.x)
			to.x = clampf(to.x, base.x - reach, base.x + reach)
			world.game.tell("bounced", label)
		now = Vector2(to.x, base.y - absf(sin(age * 5)) * 26)

func pal_step(delta: float):
	# Comes along beside the hero, and lends a hand
	var me: Vector2 = world.me.at + Vector2(-44 * world.face, -18.0 if not world.flat else 10.0)
	var old := now
	if now.distance_to(me) > 600:
		now = me
	elif now.distance_to(me) > 14:
		now = now.move_toward(me, maxf(150, now.distance_to(me) * 2.6) * delta)
	height = world.me.up
	walked += old.distance_to(now)
	if walked > 240 and not used:
		used = true
		world.game.tell("pal", label)
	wait -= delta
	if wait > 0 or not helps:
		return
	for x in world.things:
		if x.gone or x.now.distance_to(now) > 105:
			continue
		if helps == "collect" and x.role == "pickup" and x.power != "key":
			wait = 1.2
			world.game.fx.float_up(label, world.seen(now, height), Art.TINT.sky)
			world.pick(x)
			world.game.tell("fetched", label)
			return
		if helps == "fight" and x.role == "foe" and x.beaten != "none":
			wait = 2.5
			x.sore = 0
			world.game.fx.float_up(label, world.seen(now, height), Art.TINT.sky)
			x.struck("shot" if x.beaten == "shot" else "stomp")
			world.game.tell("fought", label)
			return

func step(delta: float):
	if gone:
		return
	var old := now
	sore = maxf(0, sore - delta)
	age += delta * world.game.pace
	var me: Vector2 = world.me.at
	var far := now.distance_to(me)
	if verb == "fish":
		fish_step(delta, far)
	match does:
		"swoop":
			if dive >= 0:
				dive += delta
				now.x = move_toward(now.x, dive_to.x, 230 * delta)
				now.y = lerpf(base.y, dive_to.y, sin(clampf(dive / 1.25, 0, 1) * PI))
				if dive >= 1.25:
					dive = -1
					age = 0
					base.x = clampf(now.x, base.x - 1, base.x + 1)
			else:
				now = now.move_toward(place(), 200 * delta)
				if absf(me.x - now.x) < 120 and age > 1.6 and not world.hidden():
					dive = 0
					dive_to = me
					world.game.tell("swoop", label)
		"chase", "sleep":
			if does == "sleep":
				var was := awake
				awake = fposmod(age + phase, 5.6) > 3.1
				if awake != was:
					world.game.tell("wake" if awake else "asleep", label)
			var sees: bool = awake and not world.hidden() and far < reach * (1.0 if does == "sleep" else 1.6) + 60
			if sees != chasing:
				chasing = sees
				if sees:
					world.game.tell("chase", label)
				elif awake and not world.game.safe:
					world.game.tell("away", label)
			var to := now
			if sees:
				to = me
			elif does == "chase":
				to = base + Vector2(wave(age), 0)
			elif not awake:
				to = now
			else:
				to = base
			if not world.flat:
				to.y = base.y
				if floor_node:
					to.x = clampf(to.x, floor_node.rect().position.x + size, floor_node.rect().end.x - size)
			var next := now.move_toward(to, speed * world.game.pace * delta)
			now = world.free_way(now, next, size * .7)
		"boss": boss_step(delta)
		"roam": roam_step(delta)
		"flee":
			# It runs about, and away from who comes near. A little slower than the hero, so it can be caught
			if far < 150 and world.flat:
				if not chasing:
					chasing = true
					world.game.tell("flee", label)
				now = world.free_way(now, now + me.direction_to(now) * speed * 1.4 * world.game.pace * delta, size * .8)
			else:
				chasing = false
				roam_step(delta)
		"pal": pal_step(delta)
		"lap": lap_step(delta)
		_: now = place() + rider()
	if role in ["pickup", "goal", "post"] and does == "still":
		now = base + rider()
	if absf(now.x - old.x) > .05:
		face = signf(now.x - old.x)
	elif shoots:
		face = signf(me.x - now.x) if me.x != now.x else face
	position = now
	if shoots and (not used or role == "boss"):
		wait -= delta * world.game.pace
		if wait <= 0 and far < 620:
			wait = shoots
			fire()

func fire():
	var to: Vector2 = now.direction_to(world.me.at)
	if not world.flat and role != "boss":
		to = Vector2(signf(world.me.at.x - now.x), 0)
	var fan := [0.0]
	if role == "boss":
		fan = [-.2, .2] if hp * 2 > health else [-.35, 0.0, .35]
	for turn in fan:
		world.shoot(now + to * size, to.rotated(turn) * 210, false, self)
	world.game.tell("shoot", label)

func boss_step(delta: float):
	if not used and now.distance_to(world.me.at) < 520:
		# The last fight begins with all hearts
		used = true
		wait = maxf(wait, 1.6)
		if world.game.lives > 0:
			world.game.hp = maxi(world.game.hp, world.game.lives)
		world.game.toast("%s!" % label.capitalize())
		world.game.sound.play("open", .6)
	var angry := 1.0 if hp * 2 > health else 1.5
	age += delta * (angry - 1)
	if world.flat:
		var to := base + Vector2(reach * sin(age * .8), reach * .5 * sin(age * 1.3))
		now = now.move_toward(to, 170 * angry * delta)
	else:
		now = place()

func lap_step(delta: float):
	var gates: Array = world.gates
	if gates.is_empty():
		return
	var to: Vector2 = gates[lap % gates.size()].base + Vector2(16 * sin(phase * 5), 16 * cos(phase * 5))
	now = now.move_toward(to, speed * world.game.pace * delta)
	if now.distance_to(to) < 6:
		lap += 1
		if lap >= gates.size() * int(world.game.goal.get("count", 3)) + 1:
			world.game.lose(label)

func struck(how: String) -> bool:
	# Somebody jumped on it or a shot met it. True when that counted.
	if gone or sore > 0 or not beaten in [how, "both"]:
		return false
	hp -= 1
	sore = 1.0 if role == "boss" and how == "stomp" else .12
	if hp > 0:
		world.game.sound.play("bump")
		world.game.burst(world.seen(now, height), tint, 6)
		world.game.tell("struck", label)
		if hp * 2 <= health and hp * 2 + 2 > health and role == "boss":
			world.game.toast("It is angry now!")
			world.game.tell("angry", label)
		return true
	gone = true
	hide()
	world.game.beat(label, maxi(points, 1), world.seen(now, height), tint)
	return true

func _process(_delta):
	if world:
		queue_redraw()

func _draw():
	if not world or world.game.view != "2d" or gone or secret:
		return
	var t: float = world.game.clock + phase
	if glows:
		for i in 3:
			draw_circle(Vector2(0, 4 * sin(t * 4) if role == "pickup" else 0.0), size * (1.25 + .4 * i) + 2 * sin(t * 5), Color(Art.paint(tint).lightened(.55), .24))
	var stride := t * speed / 9 if role in ["foe", "boss", "pal"] and does in ["patrol", "chase", "wander", "roam", "lap", "boss", "sleep", "pal"] and (does != "sleep" or awake) else 0.0
	match role:
		"pickup":
			if power:
				draw_circle(Vector2(0, 4 * sin(t * 4)), size * 1.55, Color(1, 1, .8, .28))
			Art.figure(self, look, tint, Vector2(0, 4 * sin(t * 4)), size, t)
		"goal":
			if by:
				draw_set_transform(Vector2(0, size * .9), 0, Vector2(1, .5 if world.flat else .16))
				draw_circle(Vector2.ZERO, 128, Color("e8d7a0"))
				draw_circle(Vector2.ZERO, 114, Color("3f9be0"))
				for i in 3:
					draw_arc(Vector2(-40 + 40 * i, 50 - 30 * (i % 2) + 4 * sin(t * 2 + i)), 22, .4, 2.7, 8, Color(1, 1, 1, .6), 5)
				draw_set_transform(Vector2.ZERO)
			if world.open_goal():
				draw_circle(Vector2(0, 0), size * 1.35 + 4 * sin(t * 4), Color(1, .9, .5, .3))
			Art.figure(self, look, tint if world.open_goal() else "grey", Vector2.ZERO, size, t)
		"post": Art.figure(self, "flag", "teal" if used else "white", Vector2.ZERO, size, t)
		"gate":
			var next: bool = world.next_gate() == self
			if look == "finishflag":
				for i in 24:
					draw_rect(Rect2(-14 + 14 * (i % 2), -84 + 14 * (i >> 1), 14, 14), Art.INK if (i + (i >> 1)) % 2 else Art.PAPER)
				Art.figure(self, look, tint, Vector2(0, -100), 24, t)
			draw_arc(Vector2.ZERO, size, 0, TAU, 40, Color(Art.GOLD if next else Color.WHITE, .9 if next else .3), 6 if next else 3)
		"patch": Art.figure(self, look, tint, Vector2.ZERO, size, t)
		"hide":
			Art.figure(self, look, tint, Vector2.ZERO, size, t)
		"zone":
			for i in 5:
				var y := fposmod(-t * 90 + i * reach * 2 / 5, reach * 2)
				draw_line(Vector2(-size * .6 + i * size * .3, reach - y), Vector2(-size * .6 + i * size * .3, reach - y - 26), Color(1, 1, 1, .5), 4)
		"friend", "shop", "chore", "stall":
			if stage:
				var hand: Vector2 = world.me.at + Vector2(world.face * 22, -16) - position
				draw_line(hand, Vector2(0, 6 * sin(t * (4 if stage == 1 else 20))), Art.PAPER, 2)
			Art.figure(self, look, tint, Vector2(0, -absf(5 * sin(t * 5)) if used else 0.0), size, t, 0, face, 0, .7 if sore > .05 else 0.0)
			if used and role == "chore":
				Art.figure(self, "heart", "red", Vector2(size * .8, -size - 6), 9, t)
				return
			var line := prompt() if near else label
			var width := 26 + 9.5 * line.length()
			Art.plate(self, Rect2(-width / 2, -size - 40, width, 28), Color(Art.INK, .88), 9, 0)
			Art.words(self, line, Vector2(-width / 2, -size - 20), 16, Art.GOLD, width)
		_:
			if does == "sleep":
				if awake:
					draw_circle(Vector2.ZERO, reach + 60, Color(1, .35, .3, .12))
				else:
					Art.words(self, "z  z", Vector2(-10, -size - 6 + 3 * sin(t * 3)), 18, Art.PAPER, -1, 5)
			Art.figure(self, look, tint, Vector2.ZERO, size, t, stride, face, t * 6 if look == "saw" else (now.x + now.y - base.x - base.y) / size if does == "roll" else 0.0, .8 if sore > .05 else 0.0)
			if health > 1 and role != "hazard":
				var wide := maxf(44, size * 1.7)
				draw_rect(Rect2(-wide / 2 - 2, -size - 20, wide + 4, 11), Art.INK)
				draw_rect(Rect2(-wide / 2, -size - 18, wide * hp / health, 7), Art.TINT.red)
