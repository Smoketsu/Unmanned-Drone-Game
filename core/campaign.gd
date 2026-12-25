extends Node
## The campaign (autoload name: Campaign): which missions are won, which upgrades
## are bought, and the save file that keeps both after the browser closes.
## Points are never stored. They follow from the wins, kills and upgrades, so the
## save cannot contradict itself.

## Upgrade points for the first win of a mission.
const WIN_POINTS: int = 2
## Destroyed enemies that earn one more point. Lost missions count too, so a player
## who is stuck still gets stronger.
const KILLS_PER_POINT: int = 20
## How many times each upgrade can be bought. Every level costs one point.
const MAX_LEVEL: int = 3
## Every upgrade.
##   id: name in the save file; never change it.
##   title, effect: what the menu says. Keep effect within 36 characters, for phones.
##   parts: what one level adds. Key: "node:property" below player/player.tscn's root.
##     Value: the amount added. The property must be an exported number.
const UPGRADES: Array[Dictionary] = [
	{
		"id": "hull", "title": "Armour", "effect": "+25 hull, repairs faster",
		"parts": {".:max_health": 25.0, ".:repair_rate": 3.0},
	},
	{
		"id": "motors", "title": "Motors", "effect": "Faster, survives harder bumps",
		"parts": {".:cruise_speed": 5.0, ".:boost_speed": 8.0, ".:acro_thrust": 5.0, ".:safe_impact_speed": 4.0},
	},
	{
		"id": "gun", "title": "Gun", "effect": "Fires faster, +15 rounds",
		"parts": {"Camera/Gun:fire_rate": 1.5, "Camera/Gun:magazine_size": 15},
	},
	{
		"id": "missiles", "title": "Missiles", "effect": "+1 missile, reloads faster",
		"parts": {"Missiles:capacity": 1, "Missiles:refill_time": -1.0},
	},
	{
		"id": "bombs", "title": "Bombs", "effect": "+1 bomb, reloads faster",
		"parts": {"Bombs:capacity": 1, "Bombs:refill_time": -1.5},
	},
	{
		"id": "bullet_time", "title": "Bullet time", "effect": "Lasts longer, recharges faster",
		"parts": {"BulletTime:drain_time": 1.0, "BulletTime:refill_time": -2.0},
	},
]
## Asks Safari to keep the save. Safari may otherwise delete it after seven days of
## browsing without a visit, and it can still say no; it agrees more readily when the
## game was added to the home screen. Only for iPhones, because Firefox would show the
## player a permission question.
const KEEP_SAVE: String = "navigator.storage?.persist?.().catch(() => {});"

## Where the save lives. In a browser, Godot keeps user:// in IndexedDB and writes
## it there about a second after save().
var save_path: String = "user://campaign.cfg"
## Ids of the missions won at least once.
var won: Array = []
## Enemies destroyed so far, in all missions together.
var kills: int = 0
## Bought upgrades. Key: upgrade id. Value: level, 1 to MAX_LEVEL.
var levels: Dictionary = {}
## Index in MissionList.MISSIONS of the mission being flown, or -1.
var flying: int = -1
## Points held when the current mission started, to tell how many it earned.
var points_before: int = 0


func _ready() -> void:
	Events.mission_requested.connect(_on_mission_requested)
	Events.enemy_killed.connect(_on_enemy_killed)
	Events.mission_ended.connect(_on_mission_ended)
	Events.pause_changed.connect(_on_pause_changed)
	if OS.has_feature("web_ios"):
		JavaScriptBridge.eval(KEEP_SAVE, true)
	load_save()


## Points ready to spend.
func points() -> int:
	# spent: levels bought so far.
	var spent: int = 0
	# upgrade: one entry of the list.
	for upgrade in UPGRADES:
		spent += level(upgrade["id"])
	@warning_ignore("integer_division")
	return maxi(won.size() * WIN_POINTS + kills / KILLS_PER_POINT - spent, 0)


## Points gained since the current or last mission started.
func earned() -> int:
	return points() - points_before


## id: upgrade id. Returns how many levels of it are bought.
func level(id: String) -> int:
	return levels.get(id, 0)


## Buys one level of an upgrade, if it can be paid for. id: upgrade id.
func buy(id: String) -> void:
	if points() > 0 and level(id) < MAX_LEVEL:
		levels[id] = level(id) + 1
		save()


## index: place in MissionList.MISSIONS. Returns true once the mission before it is won.
func is_unlocked(index: int) -> bool:
	return index == 0 or is_won(index - 1) or is_won(index)


## index: place in MissionList.MISSIONS. Returns true if that mission was won before.
func is_won(index: int) -> bool:
	return won.has(MissionList.MISSIONS[index]["id"])


## Adds the bought upgrades to a new drone. Call it before the drone enters the
## tree, because its parts copy their full hull, magazine and so on in _ready.
## player: the drone, fresh from its scene.
func fit(player: Node) -> void:
	# upgrade: one entry of the list.
	for upgrade in UPGRADES:
		# target: "node:property" to raise.
		for target: String in upgrade["parts"]:
			# part: the node that owns the property. property: its name.
			var part: Node = player.get_node(target.get_slice(":", 0))
			var property: String = target.get_slice(":", 1)
			part.set(property, part.get(property) + upgrade["parts"][target] * level(upgrade["id"]))


## Replaces the progress in memory with the save file, or with a new campaign if there is none.
func load_save() -> void:
	won = []
	kills = 0
	levels = {}
	# file: the save. A missing or broken one leaves it empty, which gives the defaults.
	var file: ConfigFile = ConfigFile.new()
	if file.load(save_path) != OK:
		return
	won = file.get_value("campaign", "won", [])
	kills = file.get_value("campaign", "kills", 0)
	levels = file.get_value("campaign", "levels", {})


func save() -> void:
	# file: the save being written.
	var file: ConfigFile = ConfigFile.new()
	file.set_value("campaign", "won", won)
	file.set_value("campaign", "kills", kills)
	file.set_value("campaign", "levels", levels)
	# error: OK, or why the write failed.
	var error: Error = file.save(save_path)
	if error != OK:
		push_warning("Campaign not saved: ", error_string(error))


## scene_path: res:// path of the mission being started or restarted.
func _on_mission_requested(scene_path: String) -> void:
	flying = -1
	# i: place in the mission list.
	for i in MissionList.MISSIONS.size():
		if MissionList.MISSIONS[i]["scene"] == scene_path:
			flying = i
	points_before = points()


## _enemy: the enemy that was destroyed, not needed here.
func _on_enemy_killed(_enemy: Node3D) -> void:
	if flying >= 0:
		kills += 1


## success: true for a win. _reason: end-screen sentence, not needed here.
func _on_mission_ended(success: bool, _reason: String) -> void:
	if flying < 0:
		return
	if success and not is_won(flying):
		won.append(MissionList.MISSIONS[flying]["id"])
	flying = -1
	save()


## Saves the kills whenever the game pauses. That covers quitting to the menu and
## leaving the browser, which may close the game without telling it.
## paused: the new pause state.
func _on_pause_changed(paused: bool) -> void:
	if paused and flying >= 0:
		save()
