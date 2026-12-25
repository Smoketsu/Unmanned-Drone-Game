extends Node
## Headless check of mission unlocking, upgrade points, upgrade effects and the save.
## Run: godot --headless --fixed-fps 60 --path . res://tests/campaign_test.tscn
## Exits 0 when everything passes, 1 otherwise.

## Number of failed checks.
var failures: int = 0


## ok: the condition that must hold. what: its description.
func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	failures += 0 if ok else 1


## Flies one mission in signals only.
## index: place in the mission list. kills: enemies destroyed. success: true to win it.
func fly(index: int, kills: int, success: bool) -> void:
	Events.mission_requested.emit(MissionList.MISSIONS[index]["scene"])
	# _i: kill counter, unused.
	for _i in kills:
		Events.enemy_killed.emit(null)
	Events.mission_ended.emit(success, "")


func _ready() -> void:
	# Keep the test away from the real save, and start without one.
	Campaign.save_path = "user://campaign_test.cfg"
	DirAccess.remove_absolute(Campaign.save_path)
	Campaign.load_save()
	check(Campaign.is_unlocked(0) and not Campaign.is_unlocked(1) and Campaign.points() == 0, "a new campaign has one mission and no points")

	fly(0, Campaign.KILLS_PER_POINT, false)
	check(Campaign.earned() == 1 and not Campaign.is_unlocked(1), "a lost mission pays for kills but unlocks nothing")
	fly(0, 0, true)
	check(Campaign.earned() == Campaign.WIN_POINTS and Campaign.is_unlocked(1) and not Campaign.is_unlocked(2), "a win pays and unlocks the next mission")
	fly(0, 0, true)
	Events.mission_ended.emit(true, "")
	Events.enemy_killed.emit(null)
	check(Campaign.earned() == 0 and Campaign.kills == Campaign.KILLS_PER_POINT, "a second win and late kills pay nothing")

	# _i: purchase counter, unused. There are 3 points, so the last try must fail.
	for _i in 4:
		Campaign.buy("missiles")
	check(Campaign.level("missiles") == 3 and Campaign.points() == 0, "points buy levels until they run out")
	Campaign.load_save()
	check(Campaign.is_won(0) and Campaign.kills == Campaign.KILLS_PER_POINT and Campaign.level("missiles") == 3, "progress survives loading")
	Events.mission_requested.emit(MissionList.MISSIONS[0]["scene"])
	Events.enemy_killed.emit(null)
	Events.pause_changed.emit(true)
	Campaign.load_save()
	check(Campaign.kills == Campaign.KILLS_PER_POINT + 1, "pausing saves the kills")

	# scene: the drone. plain, fitted: one without and one with every upgrade.
	var scene: PackedScene = preload("res://player/player.tscn")
	var plain: Node = scene.instantiate()
	var fitted: Node = scene.instantiate()
	Campaign.levels = {}
	Campaign.fit(fitted)
	# upgrade: one entry of the list. target: "node:property" it raises.
	for upgrade in Campaign.UPGRADES:
		for target: String in upgrade["parts"]:
			# path: the same place, split into node and property.
			var path: PackedStringArray = target.split(":")
			check(plain.get_node(path[0]).get(path[1]) == fitted.get_node(path[0]).get(path[1]), "without upgrades %s is unchanged" % target)
		Campaign.levels[upgrade["id"]] = Campaign.MAX_LEVEL
	Campaign.fit(fitted)
	for upgrade in Campaign.UPGRADES:
		for target: String in upgrade["parts"]:
			# path: as above. before, after: the property without and with the upgrade.
			var path: PackedStringArray = target.split(":")
			var before: float = plain.get_node(path[0]).get(path[1])
			var after: float = fitted.get_node(path[0]).get(path[1])
			check(after > 0.0 and is_equal_approx(after - before, upgrade["parts"][target] * Campaign.MAX_LEVEL), "%s goes from %s to %s" % [target, before, after])
	add_child(fitted)
	check(fitted.health == 175.0 and fitted.get_node("Camera/Gun").ammo == 85 and fitted.get_node("Missiles").left == 7, "the drone starts with everything full")

	plain.free()
	# file: a save that is not one.
	var file: FileAccess = FileAccess.open(Campaign.save_path, FileAccess.WRITE)
	file.store_string("[campaign\nwon=")
	file.close()
	Campaign.load_save()
	check(Campaign.won.is_empty() and Campaign.is_unlocked(0), "a broken save starts a new campaign")
	DirAccess.remove_absolute(Campaign.save_path)
	get_tree().quit(1 if failures else 0)
