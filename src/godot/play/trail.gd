extends "world.gd"
# Seen from the side: run, jump, climb. Levels are floors and figures in the Level scenes.
## What he climbs along: a trunk, a tower, a cliff of this colour behind the ledges. Empty is nothing
@export var spine := ""
var bottom := 640.0
var limit := Rect2()
var wob := 0.0             # he wobbles after a jump and a landing
var deep := 640.0           # a fall ends here, without what rises

func begin_view():
	limit = Rect2(floors[0].rect().position, Vector2.ZERO)
	for f in floors:
		limit = limit.merge(f.rect())
	deep = (limit.end.y if way == "up" else 470.0) + 130
	bottom = deep

func _draw():
	if not spine or limit.size == Vector2.ZERO:
		return
	var wide := 74.0 if spine in ["green", "brown"] else 300.0
	var top := limit.position.y - 260
	var color := Art.paint(spine).darkened(.12)
	Art.plate(self, Rect2(480 - wide / 2, top, wide, limit.end.y - top + 200), Color(color, .9), 14, 4)
	if spine == "green":
		for i in int((limit.end.y - top) / 90):
			var side := 1 if i % 2 else -1
			var at := Vector2(480 + side * (wide / 2 + 20), top + 60 + 90 * i)
			draw_colored_polygon(PackedVector2Array([Vector2(480 + side * wide / 2, at.y + 14), at + Vector2(side * 16, -20), at + Vector2(side * 44, -6), at + Vector2(side * 18, 16)]), color.lightened(.25))
			draw_arc(Vector2(480, at.y), wide / 2 - 8, .3, 2.4, 12, color.darkened(.25), 4)
	else:
		for i in int((limit.end.y - top) / 44):
			for k in int(wide / 60) + 1:
				var x := 480 - wide / 2 + 12 + 60 * k + 22 * (i % 2)
				if x + 34 < 480 + wide / 2:
					draw_line(Vector2(x, top + 30 + 44 * i), Vector2(x + 30, top + 30 + 44 * i), color.darkened(.22), 4)

func respawn():
	super()
	if rise and rise.way == "below" and rise.over(me.at - Vector2(0, 40)):
		# Where he began is under water now: the lowest dry ground
		rise.held += 90
		rise.measure()
		var dry := floors.filter(func(f): return f.does == "still" and f.rect().position.y < rise.line - 60)
		if dry:
			dry.sort_custom(func(a, b): return a.rect().position.y > b.rect().position.y)
			me.at = Vector2(dry[0].rect().get_center().x, dry[0].rect().position.y - 20)

func hint() -> String:
	var out := "Space jump" if has("run") else "Arrows run   ·   Space jump" + ("   ·   Down drops" if way == "up" else "")
	if can_double():
		out += " twice"
	if has("glide"):
		out += ", hold to glide"
	if has("shoot"):
		out += "   ·   F " + game.hero.get("shot", {}).get("name", "shoot")
	if has("dash"):
		out += "   ·   Shift dash"
	if things.any(func(x): return x.role in ["friend", "shop", "chore", "stall"]):
		out += "   ·   E use"
	return out

func eye() -> Vector2:
	var x := clampf(me.at.x + 110 * face, limit.position.x + 480, maxf(limit.position.x + 480, limit.end.x - 480)) if way != "up" else 480.0
	var y := minf(270.0 if way != "up" else limit.end.y - 260, me.at.y + (30 if way == "up" else 10))
	var to := Vector2(x, y if way == "up" or me.at.y < 200 else 270.0)
	return to if game.camera.position.distance_to(to) > 500 else game.camera.position.lerp(to, .09)

func on_screen() -> Vector2:
	return me.at - game.camera.position + Vector2(480, 270)

func advance(s: Dictionary, stick: Vector2, press: bool, hold: bool, delta: float, ahead := 0.0) -> bool:
	# One step of the hero. The game moves him with it, and the test looks ahead with it.
	var width := size() * .55
	var pace := fast()
	if has("run"):
		stick.x = 1.0
		pace *= game.pace
	if s.dash > 0:
		s.dash -= delta
		pace *= 2.4
	if stick.y > .5 and thin(s.on):
		s.at.y += 12            # down through a thin one
		s.v.y = maxf(s.v.y, 60)
		s.on = null
	var slippery: bool = s.on != null and s.on.does == "ice"
	s.v.x = move_toward(s.v.x, stick.x * pace, (560 if slippery else 2600 if s.on != null else 1900) * delta)
	s.early = .11 if press else maxf(0, s.early - delta)
	s.late = .09 if s.on != null else maxf(0, s.late - delta)
	if s.early > 0 and (s.late > 0 or s.jumps < (2 if can_double() else 1) and s.jumps > 0 or has("fly")):
		s.v.y = -high() * (.62 if has("fly") else 1.0)
		s.jumps = s.jumps + 1 if s.late <= 0 else 1
		s.early = 0.0
		s.late = 0.0
		s.on = null
	var zone := 0
	for x in things:
		if x.role == "zone" and absf(x.base.x - s.at.x) < x.size + 8 and absf(x.base.y - s.at.y) < x.reach + 20:
			zone = 1
			s.v.y = move_toward(s.v.y, -330, 3400 * delta)
	if not zone:
		s.v.y = minf(s.v.y + gravity * delta, 760)
	if has("jet"):
		s.v.y = maxf(s.v.y - lifted(s, hold, delta), minf(s.v.y, -230))
	if has("glide") and hold and s.v.y > 95:
		s.v.y = 95.0
	var feet: float = s.at.y + 20
	s.at += s.v * delta
	var next: float = s.at.y + 20
	var ground = null
	for f in floors:
		var r: Rect2 = f.rect(ahead)
		if s.at.x + width < r.position.x or s.at.x - width > r.end.x or f.gone(ahead):
			continue
		var drop: float = f.way(ahead).y - f.way(ahead - delta).y if f.does in ["lift", "swing"] else 0.0
		if s.v.y >= 0 and feet <= r.position.y - drop + 7 and next >= r.position.y - 1 - maxf(0, drop):
			ground = f
			s.at.y = r.position.y - 20
			if f.does in ["slide", "swing"]:
				s.at.x += f.way(ahead).x - f.way(ahead - delta).x
		elif f.solid() and next > r.position.y + 9 and s.at.y - 20 < r.end.y:
			s.at.x = r.position.x - width - .5 if s.at.x < r.get_center().x else r.end.x + width + .5
			s.v.x = 0.0
	if ground:
		s.v.y = -high() * 1.42 if ground.does == "bounce" else 0.0
		s.jumps = 0 if ground.does != "bounce" else 1
	s.on = ground if ground and ground.does != "bounce" else null
	s.at.x = maxf(s.at.x, limit.position.x + 14)
	return s.at.y < bottom

func thin(f) -> bool:
	return f != null and f.does == "still" and f.size.y < 71 and (way == "up" or f.size.y < 47) and f != floors[0]

func tick(delta: float):
	var stick: Vector2 = game.stick()
	var press: bool = game.hit_key([KEY_SPACE, KEY_UP, KEY_W])
	var before = me.on
	var jumps: int = me.jumps
	if has("dash") and game.hit_key([KEY_SHIFT, KEY_C]) and me.dash <= -.5:
		me.dash = .16
		game.sound.play("jump", 1.5)
		game.tell("dash")
	elif has("dash"):
		me.dash = maxf(-.6, me.dash - delta if me.dash <= 0 else me.dash)
	jetting(delta)
	var alive := advance(me, stick, press, game.down([KEY_SPACE, KEY_UP, KEY_W]), delta)
	if me.jumps > jumps:
		game.sound.play("jump", 1.0 if me.jumps == 1 else 1.3)
		game.tell("jump" if me.jumps == 1 else "double")
	if has("glide") and me.v.y == 95.0:
		if not moving:
			game.tell("glide")
		moving = true
	else:
		moving = false
	wob = maxf(0, wob - delta * 2.2)
	if me.jumps > jumps or me.on and before == null:
		wob = 1.0
	if me.on and me.on != before:
		if me.on.does == "crumble" and (me.on.stood < 0 or game.clock - me.on.stood > 3.2):
			me.on.stood = game.clock
			game.tell("crumble")
		if me.on.does in ["lift", "slide", "swing", "ice"]:
			game.tell(me.on.does)
	if me.v.y < -high() * 1.3:
		game.tell("spring")
	if stick.x or has("run"):
		face = signf(stick.x) if stick.x else 1.0
		aim = Vector2(face, 0)
		stride += delta * 15
	else:
		stride = 0
	if not alive:
		game.safe = 0
		var shield: int = game.shield
		game.shield = 0
		game.hurt(rise.name_ if rise and rise.way == "below" else "fall")
		game.shield = shield
		if game.state == "play":
			respawn()
			game.camera.position = eye()
		return
	follow(delta)
	if game.state != "play":
		return
	if rise and rise.way == "below":
		bottom = minf(deep, rise.line + 12)
	for x in things:
		x.step(delta)
		if x.role == "zone" and absf(x.base.x - me.at.x) < x.size + 8 and absf(x.base.y - me.at.y) < x.reach + 20 and not x.used:
			x.used = true
			game.tell("wind", x.label)
	contacts()
	if game.state != "play":
		return
	shot_step(delta)
	finish_check()
	body.queue_redraw()

func figure_turn() -> float:
	return .24 * wob * sin(game.clock * 21)
