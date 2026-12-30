extends Node
# A unique, generated save slot per game. Only integers and pickup indices, never objects.
@export var slot := ""

func path() -> String:
	var base := "res://" if get_tree().current_scene == null else "user://"
	return base + "sunpost-" + slot + ".json"

func store(game) -> bool:
	var taken := []
	for i in game.pickups.size():
		if not game.pickups[i].visible:
			taken.append(i)
	var file := FileAccess.open(path(), FileAccess.WRITE)
	if not file:
		return false
	file.store_string(JSON.stringify([game.level, game.saved, taken]))
	file.close()
	return true

func restore(game) -> bool:
	var file := FileAccess.open(path(), FileAccess.READ)
	if not file or file.get_length() > 512:
		return false
	var data = JSON.parse_string(file.get_as_text())
	if not data is Array or data.size() != 3 or not data[0] is float or not data[1] is float or not data[2] is Array:
		return false
	if data[0] < 0 or data[0] >= game.levels.size() or data[1] < 1 or data[1] > game.checkpoint:
		return false
	var taken := {}
	for index in data[2]:
		if not index is float or index < 0 or index >= game.coins or index != floor(index) or taken.has(index):
			return false
		taken[index] = true
	game.choose(int(data[0]))
	game.saved = int(data[1])
	game.spawn = game.post(game.saved) + Vector2(3, -42)
	for index in taken:
		game.pickups[int(index)].hide()
	game.collected = taken.size()
	game.score = (game.level * game.coins + taken.size()) * game.worth
	game.respawn()
	return true
