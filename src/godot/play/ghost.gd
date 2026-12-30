extends Node2D
# Remembers the way of the hero, and lets a see-through copy of him run his best one again.
# On a track that is the best lap, elsewhere the best time for this level. It touches nothing.
const Art := preload("art.gd")
const STEP := .1
var world
var game
var run := []               # x, y and height, ten times a second
var clock := 0.0
var now := Vector3.ZERO
var shown := false
var way := 0.0
var laps := false

func setup(owner_world):
	world = owner_world
	game = world.game
	laps = game.goal.get("kind") == "laps"

func place() -> String:
	return "lap" if laps else str(game.level)

func best() -> Dictionary:
	return game.ghosts.get(place(), {})

func step(delta: float):
	if clock >= run.size() * STEP:
		run.append(Vector3(world.me.at.x, world.me.at.y, world.me.up))
	clock += delta
	var path: Array = best().get("path", [])
	shown = path.size() > 1 and clock < (path.size() - 1) * STEP
	if not shown:
		return
	var i := int(clock / STEP)
	var next: Vector3 = path[i].lerp(path[mini(i + 1, path.size() - 1)], clock / STEP - i)
	if now.distance_to(next) < 60:
		if way < 200 and way + now.distance_to(next) >= 200:
			game.tell("ghost", "%.1f" % best().time)
		way += now.distance_to(next)
	now = next

func finish():
	# A lap or a level is done: was it the fastest so far?
	if run.size() > 5 and (best().is_empty() or clock < best().time):
		game.ghosts[place()] = {"time": clock, "path": run.slice(0, 1200)}
		if laps:
			game.toast("Best lap: %.1f" % clock)
		game.tell("best", "%.1f" % clock)
	run = []
	clock = 0.0

func _process(_delta):
	queue_redraw()

func _draw():
	if not shown or game.view != "2d":
		return
	modulate.a = .45
	var r: float = world.size()
	Art.hero(self, game.hero, Vector2(now.x, now.y - now.z), r * 1.1, game.clock, game.clock * 12, 1.0)
	Art.words(self, "best", Vector2(now.x - 14, now.y - now.z - r - 8), 14, Art.PAPER, -1, 5)
