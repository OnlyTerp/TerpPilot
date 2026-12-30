extends Node
# Every sound is worked out here from a few notes when the game starts. No files, nothing to license.
const RATE := 22050
# frequency at the start and the end, seconds, how rough
const NOISES := {
	"take": [[880, 880, .06, 0], [1320, 1320, .13, 0]], "jump": [[300, 620, .14, 0]], "hurt": [[320, 90, .24, .5]], "shoot": [[900, 260, .1, .25]],
	"beat": [[240, 520, .07, .3], [620, 980, .12, 0]], "win": [[523, 523, .12, 0], [659, 659, .12, 0], [784, 784, .12, 0], [1047, 1047, .3, 0]],
	"lose": [[392, 392, .16, 0], [330, 330, .16, 0], [262, 196, .4, 0]], "click": [[620, 700, .05, 0]], "power": [[440, 880, .12, 0], [660, 1320, .2, 0]],
	"open": [[196, 392, .22, .15]], "bump": [[150, 90, .08, .3]], "tick": [[1100, 1100, .03, 0]]}
const TUNES := {
	"jolly": [[0, 4, 7, 12, 7, 4, 9, 7, 5, 9, 12, 9, 7, 11, 14, 11], 261.6, .19], "calm": [[0, 7, 12, 16, 12, 7, 5, 12, 9, 12, 16, 12, 7, 14, 11, 7], 196.0, .34],
	"tense": [[0, 0, 3, 0, 6, 5, 3, 0, 1, 1, 5, 1, 8, 6, 5, 1], 146.8, .17], "spooky": [[0, 6, 3, 9, 6, 12, 8, 3, 1, 7, 4, 10, 7, 13, 9, 4], 164.8, .36]}
var volume := .6
var music := true
var tune: AudioStreamPlayer
var voices := []
var made := {}
var last := 0
var heard := 0

func _ready():
	for i in 6:
		var voice := AudioStreamPlayer.new()
		add_child(voice)
		voices.append(voice)
	for name in NOISES:
		made[name] = _noise(NOISES[name])
	tune = AudioStreamPlayer.new()
	add_child(tune)
	var mood: String = get_parent().options.get("music", "jolly")
	if TUNES.has(mood):
		tune.stream = _tune(TUNES[mood])
		tune.play()
	set_volume(volume)

func set_volume(value: float):
	volume = value
	tune.volume_db = linear_to_db(maxf(.0001, value * .3 if music else 0.0))

func play(name: String, pitch := 1.0):
	last = (last + 1) % voices.size()
	var voice: AudioStreamPlayer = voices[last]
	voice.stream = made.get(name, made.click)
	voice.volume_db = linear_to_db(maxf(.0001, volume * .7))
	voice.pitch_scale = pitch
	voice.play()
	heard += 1

func _wav(samples: PackedFloat32Array, rate: int) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(samples.size() * 2)
	for i in samples.size():
		bytes.encode_s16(i * 2, int(clampf(samples[i], -1, 1) * 30000))
	var wave := AudioStreamWAV.new()
	wave.format = AudioStreamWAV.FORMAT_16_BITS
	wave.mix_rate = rate
	wave.data = bytes
	return wave

func _noise(notes: Array) -> AudioStreamWAV:
	var out := PackedFloat32Array()
	var dice := RandomNumberGenerator.new()
	dice.seed = 7
	for note in notes:
		var many := int(note[2] * RATE)
		var turn := 0.0
		for i in many:
			var part := float(i) / many
			turn += lerpf(note[0], note[1], part) / RATE
			var tone := sin(turn * TAU) * .7 + sin(turn * TAU * 2) * .2
			out.append(lerpf(tone, dice.randf_range(-1, 1), note[3]) * minf(1, 14 * (1 - part)) * minf(1, i / 60.0) * (1 - .6 * part) * .6)
	return _wav(out, RATE)

func _tune(song: Array) -> AudioStreamWAV:
	var rate := 11025
	var beat := int(song[2] * rate)
	var out := PackedFloat32Array()
	out.resize(beat * 32)
	for n in 32:
		var high: float = song[1] * pow(2, song[0][n % 16] / 12.0) * (2.0 if n < 16 else 1.5 if n % 4 == 3 else 2.0)
		var low: float = song[1] * pow(2, song[0][n / 4 * 4 % 16] / 12.0) * .5
		for i in beat:
			var t := float(i) / rate
			var fade := 1.0 - float(i) / beat
			out[n * beat + i] = sin(t * high * TAU) * .28 * fade * fade + (absf(fposmod(t * low, 1) - .5) * 4 - 1) * .3 * minf(1, fade * 4) * minf(1, i / 40.0)
	var wave := _wav(out, rate)
	wave.loop_mode = AudioStreamWAV.LOOP_FORWARD
	wave.loop_end = out.size()
	return wave
