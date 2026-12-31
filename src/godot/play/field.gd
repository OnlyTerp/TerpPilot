extends "world.gd"
# Seen from above, from behind in 3D, or through the hero's eyes. Up and down are ways to go.
## Outside of the floors there is nothing to stand on
@export var hollow := false
var area := Rect2(0, 64, 960, 440)
var turn := 0.0
var solid
var walls := []
var cells := {}
var marks := []              # the way, shown for a moment after H
var marks_left := 0.0
var road := PackedVector2Array()        # a winding track: beside it one is slow
var road_color := Color.GRAY
var off_road := false
var lift := 0.0             # rising air carries him up. For the eye

func begin_view():
	flat = true
	area = map.get_meta("area", Rect2(0, 64, 960, 440))
	walls = floors.filter(func(f): return f.solid())
	turn = -PI / 2
	road = map.get_meta("road", PackedVector2Array())
	if road.size():
		var tint: String = map.get_meta("road_tint", "grey")
		road_color = Color("6d7391") if tint == "grey" else Color("b07a48") if tint == "brown" else Art.paint(tint) if tint != "rainbow" else Color.WHITE
		turn = road[0].angle_to_point(road[4])
	if game.view != "2d":
		game.get_node("Sky").visible = false
		solid = load(get_script().resource_path.get_base_dir() + "/solid.gd").new()
		add_child(solid)
		solid.setup(self)
	queue_redraw()

func load_level(index: int):
	flat = true
	super(index)

func hint() -> String:
	if has("run"):
		return "Left / Right steer   ·   Down brakes" + ("   ·   Space jump" if has("jump") else "")
	var out := "Up walk   ·   Left / Right turn" if game.view == "first" else "Arrows drive" if has("drive") else "Arrows move"
	if has("jump"):
		out += "   ·   Space jump"
	if has("shoot"):
		out += "   ·   %s %s" % ["F" if has("jump") else "Space", game.hero.get("shot", {}).get("name", "shoot")]
	if has("dash"):
		out += "   ·   Shift dash"
	if things.any(func(x): return x.role in ["friend", "shop", "chore", "stall"]):
		out += "   ·   E use"
	return out

func eye() -> Vector2:
	if game.view != "2d":
		return Vector2(480, 270)
	var low := Vector2(area.position.x + 480, area.position.y - 64 + 270)
	var top := Vector2(area.end.x - 480, area.end.y + 36 - 270)
	var to := Vector2(clampf(me.at.x, low.x, maxf(low.x, top.x)), clampf(me.at.y, low.y, maxf(low.y, top.y)))
	return to if game.camera.position.distance_to(to) > 500 else game.camera.position.lerp(to, .12)

func on_screen() -> Vector2:
	return me.at - game.camera.position + Vector2(480, 270) if game.view == "2d" else Vector2(480, 330)

func seen(at: Vector2, up := 0.0) -> Vector2:
	if game.view != "2d" and solid:
		return solid.screen(at, up)
	return at - Vector2(0, up)

func bump(at: Vector2, r: float, ahead := 0.0, up := -999.0) -> bool:
	if not area.grow(-r).has_point(at) and not hollow:
		return true
	for f in walls:
		if f.gone(ahead) or f.top > 0 and up >= f.top - 4:
			continue
		var q: Rect2 = f.rect(ahead)
		if absf(at.x - q.get_center().x) < q.size.x / 2 + r and absf(at.y - q.get_center().y) < q.size.y / 2 + r:
			return true
	return false

func blocked(at: Vector2, r: float) -> bool:
	return bump(at, r)

func free_way(from: Vector2, to: Vector2, r: float, up := -999.0) -> Vector2:
	if not bump(to, r, 0.0, up):
		return to
	if not bump(Vector2(to.x, from.y), r, 0.0, up):
		return Vector2(to.x, from.y)
	if not bump(Vector2(from.x, to.y), r, 0.0, up):
		return Vector2(from.x, to.y)
	return from

func under(at: Vector2, up: float, ahead: float):
	# The highest floor below the feet
	var best = null
	for f in floors:
		if (not f.solid() or f.top > 0 and f.does == "wall") and not f.gone(ahead) and f.rect(ahead).grow(6).has_point(at) and f.top <= up + 9 and (best == null or f.top > best.top):
			best = f
	return best

func advance(s: Dictionary, stick: Vector2, press: bool, hold: bool, delta: float, ahead := 0.0) -> bool:
	var pace := fast()
	if s.dash > 0:
		s.dash -= delta
		pace *= 2.4
	var want := stick.limit_length(1) * pace
	if has("run"):              # down the slope by itself: left and right steer, down brakes
		want = Vector2(stick.x * pace * .95, -pace * (.55 if stick.y > 0 else 1.0) * game.pace)
	var slip: bool = has("drive") or icy or s.on != null and s.on.does == "ice"
	s.v = s.v.move_toward(want, (620 if slip else 2600) * delta)
	var r := size() * .62
	if bump(s.at, r, ahead, s.up):
		r *= .5                 # it was tiny when it came here, and grew beside a wall
	var to: Vector2 = s.at + s.v * delta
	var free := free_way(s.at, to, r, s.up)
	if absf(free.x - to.x) > .01:
		s.v.x = 0.0
	if absf(free.y - to.y) > .01:
		s.v.y = 0.0
	s.at = free
	if s.on and s.on.does == "slide":
		s.at += s.on.way(ahead) - s.on.way(ahead - delta)
	if not hollow and not has("jump"):
		return true
	s.early = .11 if press else maxf(0, s.early - delta)
	s.late = .09 if s.on != null or not hollow and s.up <= 0 else maxf(0, s.late - delta)
	if s.early > 0 and (s.late > 0 or s.jumps == 1 and can_double()) and has("jump"):
		s.rise = high()
		s.jumps = s.jumps + 1 if s.late <= 0 else 1
		s.early = 0.0
		s.late = 0.0
		s.on = null
	s.rise -= gravity * delta
	if has("jet"):
		s.rise = minf(s.rise + lifted(s, hold, delta), maxf(s.rise, 230))
	s.up += s.rise * delta
	var ground = under(s.at, s.up - s.rise * delta, ahead)
	var level: float = ground.top if ground else -900.0 if hollow else 0.0
	if s.rise <= 0 and s.up <= level:
		s.up = level
		s.rise = 0.0
		s.jumps = 0
		s.on = ground
		if ground and ground.does == "bounce":
			s.rise = high() * 1.4
			s.jumps = 1
			s.on = null
	elif s.rise < 0 or s.up > level:
		s.on = null
	return s.up > -160

func tick(delta: float):
	var stick: Vector2 = game.stick()
	if game.view == "first":
		turn += stick.x * 2.4 * delta
		stick = Vector2.from_angle(turn) * -stick.y
	var press: bool = game.hit_key([KEY_SPACE])
	var before = me.on
	var jumps: int = me.jumps
	if has("dash"):
		me.dash = maxf(-.6, me.dash - delta if me.dash <= 0 else me.dash)
		if game.hit_key([KEY_SHIFT, KEY_C]) and me.dash <= -.5:
			me.dash = .16
			game.tell("dash")
	jetting(delta)
	var alive := advance(me, stick, press, game.down([KEY_SPACE]), delta)
	if road.size():
		var beside := off(me.at)
		if beside:
			game.boosts.slow = maxf(game.boosts.get("slow", 0.0), game.clock + .1)
			if not off_road:
				game.tell("offroad")
		off_road = beside
	if me.jumps > jumps:
		game.sound.play("jump", 1.0 if me.jumps == 1 else 1.3)
		game.tell("jump" if me.jumps == 1 else "double")
	if me.on and me.on != before:
		if me.on.does == "crumble" and (me.on.stood < 0 or game.clock - me.on.stood > 3.2):
			me.on.stood = game.clock
			game.tell("crumble")
		if me.on.does in ["slide", "ice"]:
			game.tell(me.on.does)
	if me.rise > high() * 1.3:
		game.tell("spring")
	moving = me.v.length() > 24
	if moving:
		if absf(me.v.x) > 12:
			face = signf(me.v.x)
		aim = me.v.normalized()
		if has("hop") and floori(stride / 7.0) < floori((stride + delta * 15) / 7.0):
			game.sound.play("jump", 1.6)
			game.tell("hopped")
		stride += delta * 15
		if has("drive"):
			turn = lerp_angle(turn, me.v.angle(), minf(1, 9 * delta))
	else:
		stride = 0
	if has("shoot"):
		var close := 330.0
		for x in things:
			if not x.gone and x.role in ["foe", "boss"] and x.beaten in ["shot", "both"] and x.now.distance_to(me.at) < close:
				close = x.now.distance_to(me.at)
				aim = me.at.direction_to(x.now)
	if not alive:
		game.safe = 0
		game.hurt(rise.name_ if rise and hollow else "fall")
		if game.state == "play":
			respawn()
		return
	for x in things:
		x.step(delta)
	follow(delta)
	if game.state != "play":
		return
	var up := 0.0
	for x in things:
		if x.role == "zone" and x.now.distance_to(me.at) < x.size + 34:
			up = 95.0
			game.boosts.fast = game.clock + 1.0
			if not x.used:
				x.used = true
				game.sound.play("jump", .6)
				game.tell("wind", x.label)
	lift = move_toward(lift, up, 140 * delta)
	for f in floors:
		if f.does == "shutter" and f.rect().grow(8).has_point(me.at) and game.clock - f.stood > 3:
			f.stood = game.clock
			game.tell("shutter")
		elif f.does == "door" and f.stood < 0 and unlocked() and f.rect().grow(8).has_point(me.at):
			f.stood = game.clock
			game.tell("door")
	marks_left -= delta
	if marks_left < 0:
		marks.clear()
	wave_step(delta)
	contacts()
	if game.state != "play":
		return
	shot_step(delta)
	finish_check()

func off(at: Vector2) -> bool:
	for i in range(0, road.size(), 2):
		if road[i].distance_to(at) < 84:
			return false
	return true

func help():
	# Dots on the floor: the way to what comes next
	var next = null
	for x in things:
		if not x.gone and not x.used and (x.role in ["pickup", "chore"] or x.role == "goal" and open_goal()):
			if next == null or next.role == "goal" or x.now.distance_to(me.at) < next.now.distance_to(me.at):
				next = x
	if next == null:
		return
	var cell := 32.0
	var size_ := Vector2i((area.size / cell).ceil())
	var at := func(p: Vector2) -> Vector2i: return Vector2i(((p - area.position) / cell).floor()).clamp(Vector2i.ZERO, size_ - Vector2i.ONE)
	var middle := func(c: Vector2i) -> Vector2: return area.position + (Vector2(c) + Vector2(.5, .5)) * cell
	var last: Vector2i = at.call(next.now)
	var came := {last: last}
	var line := [last]
	var first: Vector2i = at.call(me.at)
	var i := 0
	while i < line.size() and not came.has(first):
		for way_ in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
			var n: Vector2i = line[i] + way_
			if Rect2i(Vector2i.ZERO, size_).has_point(n) and not came.has(n) and (n == first or not bump(middle.call(n), 9)):
				came[n] = line[i]
				line.append(n)
		i += 1
	marks.clear()
	marks_left = 5.0
	while came.has(first) and first != last:
		first = came[first]
		marks.append(middle.call(first))

func door_way(i: int) -> Vector2:
	var at := Vector2.ZERO
	for k in 12:
		var side := (i + k) * 2.399
		at = (area.get_center() + Vector2(cos(side) * area.size.x, sin(side) * area.size.y) * .47).clamp(area.position + Vector2(30, 30), area.end - Vector2(30, 30))
		if not bump(at, 22) and at.distance_to(me.at) > 200:
			break
	return at

func figure_turn() -> float:
	if game.hero.get("look") == "ball":
		return stride * .6 * face
	return clampf(me.v.y / 900, -.3, .3) * face if has("drive") or has("fly") else 0.0

func _process(_delta):
	if game and (game.afloat() or game.options.get("hint")):
		queue_redraw()

func _draw():
	if not game or game.view != "2d" or hollow:
		return
	var place: String = game.theme
	if not place in ["space", "sky"]:
		var wet: bool = game.afloat()
		var ground := Color("3f9fd0") if wet else Art.shade(place, 5) if place in ["kitchen", "school", "castle", "cave", "haunted", "volcano", "city", "neon"] else Art.shade(place, 4)
		draw_rect(area.grow(400), ground.darkened(.28))
		draw_rect(area.grow(6), Art.INK)
		draw_rect(area, ground)
		var cols := int(area.size.x / 60)
		var rows := int(area.size.y / 60) + 1
		for i in cols:
			for k in rows:
				var at := area.position + Vector2(60 * i, 60 * k)
				if place in ["kitchen", "school", "castle", "city", "neon", "cave", "haunted"]:
					if (i + k) % 2:
						draw_rect(Rect2(at, Vector2(60, minf(60, area.end.y - at.y))), ground.lightened(.09))
				elif wet:
					var x := 16 + (i * 37 + k * 23) % 30 + 5 * sin(game.clock * 2 + i + k)
					if at.y + 30 < area.end.y:
						draw_line(at + Vector2(x, 28), at + Vector2(x + 18, 28), ground.lightened(.35), 3)
				elif (i * 7 + k * 5) % 3 == 0 and at.y + 40 < area.end.y:
					var p := at + Vector2(20 + (i * 13) % 25, 22 + (k * 17) % 20)
					for blade in [-4, 0, 4]:
						draw_line(p, p + Vector2(blade, -8), ground.darkened(.14), 3)
	else:
		draw_rect(area, Color(1, 1, 1, .16), false, 2)
	if road.size():
		var line := road.duplicate()
		line.append(road[0])
		line.append(road[1])
		for row in [[146.0, Art.INK], [138.0, road_color.lightened(.3)], [122.0, road_color]]:
			draw_polyline(line, row[1], row[0])
			for p in road:
				draw_circle(p, row[0] / 2, row[1])
		for i in range(0, road.size(), 3):
			draw_line(road[i], road[(i + 1) % road.size()], rainbow(i) if road_color == Color.WHITE else Color(1, 1, 1, .55), 40.0 if road_color == Color.WHITE else 5.0)
	for i in marks.size():
		draw_circle(marks[i], 6 + 2 * sin(game.clock * 8 - i), Art.INK)
		draw_circle(marks[i], 4 + 2 * sin(game.clock * 8 - i), Art.GOLD)

func rainbow(i: int) -> Color:
	return Color.from_hsv(fposmod(i / 24.0, 1), .55, 1)

func bump_line(from: Vector2, to: Vector2) -> bool:
	for i in range(1, ceili(from.distance_to(to) / 14) + 1):
		if bump(from.move_toward(to, i * 14), size() * .66):
			return true
	return false
