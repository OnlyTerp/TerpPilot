extends Node3D
# The same level in 3D. Every figure is built from the shapes it is drawn with.
const Art := preload("art.gd")
const Models := preload("models.gd")
const UNIT := .025
var world
var camera := Camera3D.new()
var models := {}
var hero: Node3D
var shots := []
var paints := {}
var props := {}
var gear: Node3D            # what the hero holds, wears, rides on or sits in
var line: Node3D            # a fishing line
var dots := []
var here := Vector3.ZERO
var tilt := 0.0             # how steep the ground is
var weather: Environment
var shade_: Node3D          # the ghost of the best time
var flood := []             # what rises

func calm(color: Color) -> Color:
	return color.darkened(.24) if color.get_luminance() > .8 else color        # white in the sun would show nothing

func paint(color: Color, edge := false) -> StandardMaterial3D:
	var key := "%s%s" % [color.to_html(), edge]
	if not paints.has(key):
		var skin := StandardMaterial3D.new()
		skin.albedo_color = color
		skin.roughness = .9
		if edge:
			skin.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			skin.cull_mode = BaseMaterial3D.CULL_FRONT
		paints[key] = skin
	return paints[key]

func ring(body: Node3D, mesh: Mesh, by := Vector3.ONE):
	# The dark outline: the same body a little bigger, seen from inside
	var edge := MeshInstance3D.new()
	edge.mesh = mesh
	edge.scale = by
	edge.material_override = paint(Art.INK, true)
	edge.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	body.add_child(edge)

var ponds := {}

func spot(at: Vector2, up := 0.0) -> Vector3:
	return Vector3(at.x, up + at.y * tilt, at.y) * UNIT

func screen(at: Vector2, up: float) -> Vector2:
	return camera.unproject_position(spot(at, up)) * Vector2(960, 540) / camera.get_viewport().get_visible_rect().size if camera.is_inside_tree() else Vector2(480, 270)

func block(at: Vector3, size: Vector3, color: Color, plain := false) -> MeshInstance3D:
	var part := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	if tilt and size.z >= 1:
		size.z *= sqrt(1 + tilt * tilt)
		part.rotation.x = -atan(tilt)
	mesh.size = size
	part.mesh = mesh
	part.material_override = paint(color)
	part.position = at
	if not plain:
		var wide := BoxMesh.new()
		wide.size = size + Vector3.ONE * .07
		ring(part, wide)
	add_child(part)
	return part

func prop(what: String) -> Node3D:
	# One of the ready-made models: colours, points, directions and triangles, packed as text in models.gd
	if not props.has(what):
		var row: Array = Models.DATA[what]
		var raw := Marshalls.base64_to_raw(row[2]).decompress(row[0], FileAccess.COMPRESSION_DEFLATE)
		var hues := raw.decode_u16(0)
		var points := raw.decode_u16(2)
		var corners := raw.decode_u16(4)
		var at := 6 + 3 * hues
		var spots := PackedVector3Array()
		var ways := PackedVector3Array()
		var colors := PackedColorArray()
		var order := PackedInt32Array()
		for i in points:
			spots.append(Vector3(raw.decode_s16(at + 6 * i), raw.decode_s16(at + 6 * i + 2), raw.decode_s16(at + 6 * i + 4)) / 10000.0)
			var way := at + 6 * points + 3 * i
			ways.append(Vector3(raw.decode_s8(way), raw.decode_s8(way + 1), raw.decode_s8(way + 2)).normalized())
			var hue := 6 + 3 * raw[at + 9 * points + i]
			colors.append(Color8(raw[hue], raw[hue + 1], raw[hue + 2]))
		for i in corners:
			order.append(raw.decode_u16(at + 10 * points + 2 * i))
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = spots
		arrays[Mesh.ARRAY_NORMAL] = ways
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = order
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var skin := StandardMaterial3D.new()
		skin.vertex_color_use_as_albedo = true
		skin.vertex_color_is_srgb = true
		skin.roughness = .9
		mesh.surface_set_material(0, skin)
		props[what] = mesh
	var whole := Node3D.new()
	var body := MeshInstance3D.new()
	body.mesh = props[what]
	body.position.y = Models.DATA[what][1] - 1.0
	whole.add_child(body)
	return whole

func model(look: String, tint: String, size: float) -> Node3D:
	if look == "tree" and Models.DATA.has("snowtree"):
		look = "snowtree"
		tint = ""
	if Models.DATA.has(look) and (tint == "" or tint == Models.DATA[look][3]):
		var ready_made := prop(look)
		ready_made.scale = Vector3.ONE * size * UNIT
		add_child(ready_made)
		return ready_made
	var whole := Node3D.new()
	var rows: Array = Art.parts(look, tint, .1)
	var before := []
	for row in rows:
		var n: Array = row[5]
		var part := MeshInstance3D.new()
		var center := Vector2.ZERO
		var deep := .2
		var wide: Mesh
		for p in row[0]:
			center += p / row[0].size()
		match row[4]:
			"c", "e":
				var ball := SphereMesh.new()
				ball.radial_segments = 20
				ball.rings = 10
				ball.radius = 1
				ball.height = 2
				part.mesh = ball
				wide = ball
				var ry: float = n[3] if row[4] == "e" else n[2]
				deep = minf(n[2], ry)
				part.scale = Vector3(n[2], ry, deep)
				center = Vector2(n[0], n[1])
			"r":
				var brick := BoxMesh.new()
				deep = clampf(minf(n[2], n[3]) * .5, .08, .5)
				brick.size = Vector3(n[2], n[3], deep * 2)
				part.mesh = brick
				var bigger := BoxMesh.new()
				bigger.size = brick.size + Vector3.ONE * .12
				wide = bigger
			_:
				deep = .09 if row[4] == "p" else clampf(float(n[4]) * .5, .05, .2)
				part.mesh = plate(row[0], deep, center)
				wide = plate(row[1], deep + .05, center)
		# A shape inside an earlier one lies on its skin, on both sides
		var out := 0.0
		for old in before:
			if Geometry2D.is_point_in_polygon(center, old[0]) and old[1] >= deep * .8:
				out = maxf(out, old[1] * .93)
		before.append([row[0], out + deep if out else deep])
		part.material_override = paint(row[2])
		var legs: bool = row[3] in ["@a", "@b"]
		if out <= 0:
			ring(part, wide, Vector3.ONE + Vector3.ONE * .065 / part.scale if row[4] in ["c", "e"] else Vector3.ONE)
		for side in [1, -1] if out > 0 or legs else [1]:
			var copy: MeshInstance3D = part if side == 1 else part.duplicate()
			copy.position = Vector3(center.x, -center.y, side * (out if out > 0 else .22 if legs else 0.0))
			if out > 0 and row[4] in ["c", "e"]:
				copy.scale.z = maxf(.05, deep * .35)
			copy.set_meta("move", ("@b" if row[3] == "@a" else "@a") if legs and side == -1 else row[3])
			copy.set_meta("home", copy.position)
			whole.add_child(copy)
	whole.scale = Vector3.ONE * size * UNIT
	add_child(whole)
	return whole

func plate(shape: PackedVector2Array, deep: float, center: Vector2) -> ArrayMesh:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var add := func(a: Vector3, b: Vector3, c: Vector3, normal: Vector3):
		# Godot shows a triangle from the side where its corners run clockwise
		for v in [a, c, b] if (b - a).cross(c - a).dot(normal) > 0 else [a, b, c]:
			tool.set_normal(normal)
			tool.add_vertex(v)
	var order := Geometry2D.triangulate_polygon(shape)
	for side in [1.0, -1.0]:
		for i in range(0, order.size(), 3):
			var at := range(3).map(func(k): return Vector3(shape[order[i + k]].x - center.x, center.y - shape[order[i + k]].y, deep * side))
			add.call(at[0], at[1], at[2], Vector3(0, 0, side))
	for i in shape.size():
		var a := shape[i]
		var b := shape[(i + 1) % shape.size()]
		var out := (b - a).orthogonal().normalized()
		if Geometry2D.is_point_in_polygon((a + b) / 2 + out * .01, shape):
			out = -out
		var p := Vector3(a.x - center.x, center.y - a.y, deep)
		var q := Vector3(b.x - center.x, center.y - b.y, deep)
		var back := Vector3(0, 0, 2 * deep)
		add.call(p, q, q - back, Vector3(out.x, -out.y, 0))
		add.call(p, q - back, p - back, Vector3(out.x, -out.y, 0))
	return tool.commit()

func setup(owner_world):
	world = owner_world
	tilt = .24 if world.has("run") else 0.0
	var place: String = world.game.theme
	var light := DirectionalLight3D.new()
	light.rotation = Vector3(-1.0, -.6, 0)
	light.light_energy = .72
	light.shadow_enabled = true
	add_child(light)
	var air := WorldEnvironment.new()
	var look := Environment.new()
	var sky := Sky.new()
	var colors := ProceduralSkyMaterial.new()
	colors.sky_top_color = Art.shade(place, 0)
	colors.sky_horizon_color = Art.shade(place, 1)
	colors.ground_horizon_color = Art.shade(place, 1)
	colors.ground_bottom_color = Art.shade(place, 3)
	sky.sky_material = colors
	look.background_mode = Environment.BG_SKY
	look.sky = sky
	look.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	look.ambient_light_color = Color.WHITE
	look.ambient_light_energy = .38
	if world.game.options.get("fog"):
		look.fog_enabled = true
		look.fog_light_color = Art.shade(place, 1)
		look.fog_density = .1
		if "fog_mode" in look:            # from Godot 4.3 on: clear around the hero, white behind
			look.set("fog_mode", 1)
			look.fog_density = .96
			look.set("fog_depth_begin", 6.0)
		look.fog_sky_affect = 1.0
	weather = look
	air.environment = look
	add_child(air)
	camera.fov = 62 if world.game.view == "3d" else 74
	camera.near = .03
	add_child(camera)
	camera.make_current()
	_build(place)
	for x in world.things:
		add_thing(x)
	hero = model(world.game.hero.get("look", "person"), world.game.hero.get("tint", "teal"), world.size() * 1.12)
	hero.visible = world.game.view == "3d"
	var more: Dictionary = world.game.hero.get("with", {})
	if more and hero.visible:
		if more.how == "inside":
			gear = MeshInstance3D.new()
			var globe := SphereMesh.new()
			globe.radius = world.size() * 1.6 * UNIT
			globe.height = 2 * globe.radius
			gear.mesh = globe
			var glass := StandardMaterial3D.new()
			glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			glass.albedo_color = Color(.7, .9, 1, .28)
			gear.material_override = glass
			for i in 2:
				var band := MeshInstance3D.new()
				var hoop := TorusMesh.new()
				hoop.inner_radius = globe.radius * .97
				hoop.outer_radius = globe.radius * 1.05
				band.mesh = hoop
				band.rotation.z = i * PI / 2
				band.material_override = paint(Art.TINT.sky)
				gear.add_child(band)
			add_child(gear)
		else:
			gear = model(more.look, more.tint, world.size() * {"rides": 1.05, "wears": .5}.get(more.how, 1.0 if more.look in ["umbrella", "balloon"] else .65))
	here = Vector3.ZERO

func _build(place: String):
	var grass := Art.shade(place, 4)
	var soil := Art.shade(place, 5)
	if not world.hollow:
		var a: Rect2 = world.area
		var wet: bool = world.game.afloat()
		var pier: bool = world.map.get_meta("pier", false)
		var ground := Color("b98552") if pier else Color("3f9fd0") if wet else soil if place in ["space", "kitchen", "school", "castle", "cave", "haunted", "volcano", "city", "neon"] else grass
		if place in ["sea", "lake"] and not wet and not pier:
			ground = Color("dcbf7e")
		elif ground.get_luminance() > .8:
			ground = Art.shade(place, 2).lerp(Color("b9c9dc"), .5)          # white in the sun would show nothing
		block(spot(a.get_center(), -20), Vector3(a.size.x * UNIT, 1, a.size.y * UNIT), ground.darkened(.15), true)
		var cols := int(a.size.x / 80)
		var rows := int(a.size.y / 80)
		for i in cols:
			for k in rows:
				if (i + k) % 2:
					block(spot(a.position + Vector2(80 * i + 40, 80 * k + 40), .2), Vector3(80 * UNIT, .012, 80 * UNIT), ground.darkened(.07), true)
		block(spot(a.get_center(), -24 if not pier else -70), Vector3(a.size.x * UNIT + 90, 1, a.size.y * UNIT + 90), Color("3f9fd0") if pier else ground.darkened(.3) if not wet else ground.darkened(.12), true)
		var road: PackedVector2Array = world.road
		for i in road.size():
			var from := road[i]
			var to := road[(i + 1) % road.size()]
			for row in [[142.0, .5, world.road_color.lightened(.3)], [122.0, .9, world.road_color if world.road_color != Color.WHITE else world.rainbow(i)]]:
				var piece := block(spot((from + to) / 2, row[1] + .01 * (i % 3)), Vector3((from.distance_to(to) + 34) * UNIT, .012, row[0] * UNIT), row[2], true)
				piece.rotation.y = -from.angle_to_point(to)
			if i % 3 == 0 and world.road_color != Color.WHITE:
				var dash := block(spot((from + to) / 2, 1.5), Vector3(from.distance_to(to) * .7 * UNIT, .012, 5 * UNIT), Color.WHITE, true)
				dash.rotation.y = -from.angle_to_point(to)
		var scenery: Array = Models.SCENERY
		for i in 34:
			# Something to see behind the border
			var turn := i * TAU / 34
			var far := 1.14 + .16 * ((i * 7) % 5)
			var at := a.get_center() + Vector2(cos(turn) * a.size.x * far * .62, sin(turn) * a.size.y * far * .72)
			if not a.grow(40 if not pier else 190).has_point(at):
				var size: float = (44.0 + 12 * ((i * 5) % 4)) * {"flower": .4, "mushroom": .5, "gem": .5, "cup": .45, "shield": .5, "bush": .6, "candy": .5, "cake": .7, "barrel": .6, "fire": .7, "house": 1.5, "castle": 2.0, "skyscraper": 2.6, "windmill": 2.0}.get(scenery[i % scenery.size()][0], 1.0)
				var thing := model(scenery[i % scenery.size()][0], scenery[i % scenery.size()][1], size)
				thing.position = spot(at, size * .9)
				thing.rotation.y = i * 1.3
		if pier:
			for i in 8:
				for side in [a.position.x + 6, a.end.x - 6]:
					block(spot(Vector2(side, a.position.y + (i + .5) * a.size.y / 8), -14), Vector3(.45, 2.4, .45), Color("7a5233"))
		elif world.game.view == "3d":
			for side in 4:
				var wide: bool = side < 2
				var at := Vector2(a.get_center().x if wide else (a.position.x - 14 if side == 2 else a.end.x + 14), (a.position.y - 14 if side == 0 else a.end.y + 14) if wide else a.get_center().y)
				block(spot(at, 10), Vector3((a.size.x + 56 if wide else 28.0) * UNIT, 20 * UNIT, (28.0 if wide else a.size.y) * UNIT), soil)
	for f in world.floors:
		var r: Rect2 = f.rect()
		if f.does == "wall" and f.top > 0:           # a log or a box to jump over
			models[f] = block(spot(r.get_center(), f.top - 14), Vector3(r.size.x, 28, r.size.y) * UNIT, Art.paint(f.tint if f.tint else "brown"))
			models[f].set_meta("rise", f.top - 14)
			continue
		if f.solid() and Art.FIGURES.has(f.look):
			models[f] = model(f.look, f.tint if f.tint else "grey", maxf(r.size.x, r.size.y) * .8)
			models[f].set_meta("rise", maxf(r.size.x, r.size.y) * .8)
			continue
		var color := Art.paint(f.tint) if f.tint else Color("dfe9f5") if f.look in ["cloud", "ice"] else Color("cfd3ea") if f.look == "moon" else Art.TINT.green if f.look in ["leaf", "hedge"] else Art.TINT.brown if f.look in ["wood", "plank"] else Color("a7b0cb") if f.look == "stone" else grass
		if f.solid():
			var tall := 34.0 if world.game.view == "3d" else 110.0        # from behind, nobody may vanish behind a wall
			color = Art.TINT.orange if f.does == "door" else Art.TINT.sky if f.does == "shutter" else color if f.look != "ground" else soil.lightened(.12)
			var wall := block(spot(r.get_center(), tall / 2), Vector3(r.size.x * UNIT, tall * UNIT, r.size.y * UNIT), color)
			models[f] = wall
			wall.set_meta("rise", tall / 2)
		else:
			var slab := block(spot(r.get_center(), f.top - 16), Vector3(r.size.x, 32, r.size.y) * UNIT, soil if f.look == "ground" else calm(color).darkened(.12))
			models[f] = slab
			slab.set_meta("rise", f.top - 16)
			var lid := MeshInstance3D.new()
			var mesh := BoxMesh.new()
			mesh.size = Vector3(r.size.x + 5, 9, r.size.y + 5) * UNIT
			lid.mesh = mesh
			lid.material_override = paint(calm(color) if f.does != "bounce" else Art.TINT.red)
			var rim := BoxMesh.new()
			rim.size = mesh.size + Vector3.ONE * .07
			ring(lid, rim)
			lid.position.y = 13 * UNIT
			slab.add_child(lid)

func add_thing(x):
	if x.by and not ponds.has(x):
		for row in [[150, Color("e8d7a0"), .6], [134, Color("3f9be0"), 1.4]]:
			var pond := MeshInstance3D.new()
			var disc := CylinderMesh.new()
			disc.top_radius = row[0] * UNIT
			disc.bottom_radius = row[0] * UNIT
			disc.height = 1.0 * UNIT
			pond.mesh = disc
			pond.material_override = paint(row[1])
			pond.position = spot(x.base, x.height + row[2])
			pond.rotation.x = -atan(tilt)
			add_child(pond)
		ponds[x] = true
	if x.role == "gate":
		var circle := MeshInstance3D.new()
		var hoop := TorusMesh.new()
		hoop.inner_radius = x.size * UNIT * .85
		hoop.outer_radius = x.size * UNIT
		circle.mesh = hoop
		circle.material_override = paint(Art.GOLD)
		add_child(circle)
		models[x] = circle
		if x.look == "finishflag":
			for i in 24:
				block(spot(x.base + Vector2(-7 + 14 * (i % 2), -77 + 14 * (i >> 1)), .5), Vector3(14, 1, 14) * UNIT, Art.INK if (i + (i >> 1)) % 2 else Color("d9d9e6"), true)
			var pole := model("finishflag", "white", 28)
			pole.position = spot(x.base + Vector2(0, -98), 28)
	elif x.look == "hoop":
		var whole := Node3D.new()
		var circle := MeshInstance3D.new()
		var hoop := TorusMesh.new()
		hoop.inner_radius = x.size * UNIT * 1.5
		hoop.outer_radius = x.size * UNIT * 1.9
		circle.mesh = hoop
		circle.rotation.x = PI / 2
		circle.material_override = paint(Art.paint(x.tint))
		whole.add_child(circle)
		add_child(whole)
		models[x] = whole
	elif x.role == "zone":
		# Rising air
		var column := MeshInstance3D.new()
		var tube := CylinderMesh.new()
		tube.top_radius = x.size * UNIT * 1.5
		tube.bottom_radius = x.size * UNIT
		tube.height = 5
		column.mesh = tube
		var air := StandardMaterial3D.new()
		air.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		air.albedo_color = Color(1, .95, .6, .4)
		column.material_override = air
		add_child(column)
		models[x] = column
	else:
		models[x] = model(x.look, "grey" if x.role == "goal" and not world.open_goal() else x.tint, x.size)
		models[x].set_meta("open", world.open_goal())

func _process(_delta):
	if not world or not world.me or world.me.is_empty():
		return
	var time: float = world.game.clock
	for f in world.floors:
		models[f].visible = not f.gone()
		models[f].position = spot(f.rect().get_center(), models[f].get_meta("rise"))
	for x in world.things:
		if not models.has(x):
			add_thing(x)
			if not models.has(x):
				continue
		if x.role == "goal" and models[x].get_meta("open") != world.open_goal():
			models[x].queue_free()
			add_thing(x)
		var m: Node3D = models[x]
		m.visible = not x.gone and not x.secret
		if x.glows and not m.has_meta("glow"):
			var halo := MeshInstance3D.new()
			var ball_ := SphereMesh.new()
			ball_.radius = x.size * UNIT * 2.0
			ball_.height = ball_.radius * 2
			halo.mesh = ball_
			var light := StandardMaterial3D.new()
			light.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			light.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			light.albedo_color = Color(Art.paint(x.tint).lightened(.5), .3)
			halo.material_override = light
			halo.scale = Vector3.ONE / m.scale
			halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			m.add_child(halo)
			m.set_meta("glow", true)
		if x.gone:
			continue
		var bob := 5 * sin(time * 4 + x.phase) if x.role == "pickup" else 0.0
		m.position = spot(x.now, x.height + x.size + bob)
		if x.look == "hoop":
			m.rotation.y = .5 * sin(time + x.phase)
		elif x.role == "pickup":
			m.rotation.y = time * 1.8
		elif x.role == "gate":
			m.scale = Vector3.ONE * (1.0 if world.next_gate() == x else .6)
		elif x.role in ["foe", "boss", "pal"]:
			var to: Vector2 = x.now - x.get_meta("was", x.now)
			if to.length() > .1:
				m.rotation.y = lerp_angle(m.rotation.y, -to.angle(), .2)
			x.set_meta("was", x.now)
			stir(m, time * 9, time)
		if x.does == "roll":
			m.rotation = Vector3((x.now.y - x.base.y) / x.size, 0, -(x.now.x - x.base.x) / x.size)
	hero.position = spot(world.me.at, world.me.up + world.size() + (world.hover * 2.4 + 5 * sin(time * 3) if world.hover else 0.0) + world.lift + world.hopping())
	if gear:
		_carry(_delta)
	_extras()
	_around(time)
	if world.moving and world.game.hero.get("look") != "ball":
		hero.rotation.y = lerp_angle(hero.rotation.y, -world.me.v.angle(), .25)
	hero.visible = world.game.view == "3d" and not (world.game.safe > 0 and fmod(time, .2) < .08)
	if world.game.hero.get("look") == "ball":
		hero.rotate_object_local(Vector3(0, 0, 1), -world.me.v.length() * _delta * UNIT / maxf(.1, world.size() * UNIT))
	else:
		stir(hero, world.stride, time)
	for shot in shots:
		shot.queue_free()
	shots.clear()
	for s in world.shots:
		var ball := MeshInstance3D.new()
		var mesh := SphereMesh.new()
		mesh.radius = .16
		mesh.height = .32
		ball.mesh = mesh
		ball.material_override = paint(Art.paint(s.tint))
		ball.position = spot(s.at, 20 + s.up)
		add_child(ball)
		shots.append(ball)
	var want: Vector3
	if world.game.view == "first":
		want = spot(world.me.at, world.me.up + 42)
		camera.position = want
		camera.rotation = Vector3(-.08, -world.turn - PI / 2, 0)
		return
	want = spot(world.me.at, maxf(world.me.up, -40) * .7 + 20)
	here = want if here == Vector3.ZERO or here.distance_to(want) > 9 else here.lerp(want, .12)
	camera.position = here + Vector3(0, 4.4, 5.2)
	camera.look_at(here + Vector3(0, .1, -1.3))

func _carry(delta: float):
	var r: float = world.size() * UNIT
	var ahead := Vector3(cos(hero.rotation.y), 0, -sin(hero.rotation.y))
	var how: String = world.game.hero.with.how
	gear.visible = hero.visible
	match how:
		"inside":
			hero.position.y += r * .55
			gear.position = hero.position
			var v := Vector3(world.me.v.x, 0, world.me.v.y)
			if v.length() > 8:
				gear.rotate(Vector3.UP.cross(v).normalized(), v.length() * UNIT * delta / (r * 1.6))
		"rides":
			hero.position.y += r * .9
			gear.position = hero.position - Vector3(0, r * 1.15, 0)
			gear.rotation.y = hero.rotation.y
		"wears":
			gear.position = hero.position + Vector3(0, r * 1.25, 0) + ahead * r * .15
			gear.rotation.y = hero.rotation.y
		_:
			var above: bool = world.game.hero.with.look in ["umbrella", "balloon"]
			gear.position = hero.position + (Vector3(0, r * 1.5, 0) + ahead * r * .3 if above else ahead * r * 1.0 + Vector3(0, 0, r * .3))
			gear.rotation.y = hero.rotation.y

func _around(time: float):
	if world.game.options.get("fog"):
		if "fog_mode" in weather:
			weather.set("fog_depth_end", lerpf(70, 13, world.game.mist()))
		else:
			weather.fog_density = .1 * world.game.mist()
	if world.ghost:
		if not shade_:
			shade_ = model(world.game.hero.get("look", "person"), world.game.hero.get("tint", "teal"), world.size() * 1.12)
			for part in shade_.find_children("*", "MeshInstance3D", true, false):
				part.transparency = .62
				part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		shade_.visible = world.ghost.shown
		var to := spot(Vector2(world.ghost.now.x, world.ghost.now.y), world.ghost.now.z + world.size())
		if to.distance_to(shade_.position) > .02:
			shade_.rotation.y = -atan2(to.z - shade_.position.z, to.x - shade_.position.x)
		shade_.position = to
	if not world.rise:
		return
	if flood.is_empty():
		var wet := StandardMaterial3D.new()
		wet.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		wet.albedo_color = world.rise.color(.78)
		wet.roughness = .2
		for i in 4 if world.rise.way == "around" else 1:
			var part := MeshInstance3D.new()
			part.mesh = BoxMesh.new()
			part.material_override = wet
			add_child(part)
			flood.append(part)
	var a: Rect2 = world.area
	var wave := .04 * sin(time * 2)
	if world.rise.way == "around":
		var w: float = world.rise.line
		var sides := [Rect2(a.position - Vector2(40, 40), Vector2(a.size.x + 80, w + 40)), Rect2(a.position.x - 40, a.end.y - w, a.size.x + 80, w + 40), Rect2(a.position.x - 40, a.position.y + w, w + 40, a.size.y - 2 * w), Rect2(a.end.x - w, a.position.y + w, w + 40, a.size.y - 2 * w)]
		for i in 4:
			flood[i].position = spot(sides[i].get_center(), 4 + 10 * world.rise.part) + Vector3(0, wave, 0)
			flood[i].scale = Vector3(sides[i].size.x * UNIT, .35, sides[i].size.y * UNIT)
	else:
		var high: float = lerpf(-190, -46, world.rise.part) if world.hollow else lerpf(-8, 34, world.rise.part)
		flood[0].position = spot(a.get_center(), high) + Vector3(0, wave, 0)
		flood[0].scale = Vector3(a.size.x * UNIT + (80 if world.hollow else 0), .3, a.size.y * UNIT + (80 if world.hollow else 0))

func _extras():
	# The fishing line, and the dots that show the way
	var out = null
	for x in world.things:
		if x.stage and not x.gone:
			out = x
	if out and not line:
		line = MeshInstance3D.new()
		var thread := BoxMesh.new()
		thread.size = Vector3(.04, .04, 1)
		line.mesh = thread
		line.material_override = paint(Art.PAPER)
		add_child(line)
	if line:
		line.visible = out != null
	if out:
		var a := hero.position + Vector3(0, .35, 0)
		var b: Vector3 = models[out].position
		line.position = (a + b) / 2
		line.look_at(b)
		line.scale.z = a.distance_to(b)
	var marks: Array = world.marks
	while dots.size() < marks.size():
		var dot := MeshInstance3D.new()
		var ball := SphereMesh.new()
		ball.radius = .13
		ball.height = .26
		dot.mesh = ball
		dot.material_override = paint(Art.GOLD)
		add_child(dot)
		dots.append(dot)
	for i in dots.size():
		dots[i].visible = i < marks.size()
		if i < marks.size():
			dots[i].position = spot(marks[i], 10)

func stir(m: Node3D, stride: float, time: float):
	for part in m.get_children():
		var home: Vector3 = part.get_meta("home", Vector3.ZERO)
		match part.get_meta("move", ""):
			"@a": part.position = home + Vector3(sin(stride) * .2, maxf(0, cos(stride)) * .14 if stride else 0.0, 0)
			"@b": part.position = home + Vector3(-sin(stride) * .2, maxf(0, -cos(stride)) * .14 if stride else 0.0, 0)
			"@w": part.rotation.x = sin(time * 15) * .5
