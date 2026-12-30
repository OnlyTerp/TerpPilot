extends Node2D
# What the games on one screen share: the field, the hero's place, the way things are drawn.
const Art := preload("art.gd")
const FIELD := Rect2(0, 64, 960, 440)
## Drawn behind the pieces: "" is the sky of the place, "plate" a calm board
@export var back := ""
var game
var hearts := true
var hero := Vector2(480, 440)
var face := 1.0
var stride := 0.0
var dice := RandomNumberGenerator.new()

func load_level(index: int):
	dice.seed = 11 + index * 7
	setup(index)
	queue_redraw()

func setup(_index: int):
	pass

func tick(_delta: float):
	pass

func hint() -> String:
	return "Arrows"

func where() -> Vector2:
	return hero

func eye() -> Vector2:
	return Vector2(480, 270)

func respawn():
	pass

func _process(_delta):
	queue_redraw()

func player(size := 24.0, turn := 0.0):
	if game.safe > 0 and fmod(game.clock, .2) < .08 and game.state == "play":
		return
	if game.shield:
		draw_circle(hero, size * 1.5, Color(.4, .75, 1, .3))
	Art.figure(self, game.hero.get("look", "person"), game.hero.get("tint", "teal"), hero, size * (1.4 if game.boost("big") else .65 if game.boost("small") else 1.0), game.clock, stride, face, turn)

func ground(color := Color(0, 0, 0, 0)):
	if back == "plate" or color.a:
		draw_rect(FIELD, color if color.a else Color(Art.INK, .55))

func walk(delta: float, speed: float, free: bool, size := 24.0):
	var stick: Vector2 = game.stick()
	speed *= 1.5 if game.boost("fast") else .6 if game.boost("slow") else 1.0
	hero += Vector2(stick.x, stick.y if free else 0.0) * speed * delta
	hero = hero.clamp(FIELD.position + Vector2(size, size), FIELD.end - Vector2(size, size))
	if stick.x:
		face = signf(stick.x)
	stride = stride + delta * 15 if stick else 0.0

func power(name: String):
	match name:
		"heal": game.heal()
		"shield": game.shield += 1
		"time": game.clock = maxf(0, game.clock - 8)
		"star": game.safe = 6.0
		_: game.boosts[name] = game.clock + 6
	game.toast({"heal": "One more heart", "shield": "Shield!", "time": "+8 seconds", "star": "Nothing can hurt you!", "fast": "Speed!", "big": "Giant!", "small": "Tiny!", "slow": "Slow...", "triple": "Triple shot!", "wide": "Wide!"}.get(name, name))
	game.sound.play("power")
	game.tell("power", name)
