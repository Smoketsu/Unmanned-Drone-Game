extends Node
## Headless check of bullet time against the real main scene.
## Run: godot --headless --fixed-fps 60 --path . res://tests/bullet_time_test.tscn
## Exits 0 when everything passes, 1 otherwise.

## Number of failed checks.
var failures: int = 0


## ok: the condition that must hold. what: its description.
func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	failures += 0 if ok else 1


## count: physics steps to let pass; 60 are one real second at any time scale.
func steps(count: int) -> void:
	# _i: step counter, unused.
	for _i in count:
		await get_tree().physics_frame


## Presses the bullet time control once.
func press() -> void:
	Input.action_press("bullet_time")
	await steps(2)
	Input.action_release("bullet_time")
	await steps(1)


func _ready() -> void:
	# Keep the test away from the real save, and start without one.
	Campaign.save_path = "user://bullet_time_test.cfg"
	DirAccess.remove_absolute(Campaign.save_path)
	Campaign.load_save()
	# main: the whole game, started the way a player starts it.
	var main: Node = preload("res://core/main.tscn").instantiate()
	add_child(main)
	# hud, sound: what the player sees and hears.
	var hud: Control = main.get_node("UI").hud
	var sound: Node = main.get_node("Audio")
	main.get_node("UI").mission_buttons.get_child(0).pressed.emit()
	await steps(2)
	# player: the drone. It is frozen in place by the test, not by the game.
	var player: Player = get_tree().get_first_node_in_group("player")
	# ability: the node under test.
	var ability: BulletTime = player.get_node("BulletTime")
	# Enemies must not end the mission during the test.
	player.max_health = 1e9
	player.health = 1e9

	# yaw_before, flown_before: heading and game time before one second at normal speed.
	var yaw_before: float = player.yaw
	var flown_before: float = player.flight_time
	Input.action_press("look_left")
	await steps(60)
	# normal_turn: radians turned in that second.
	var normal_turn: float = angle_difference(yaw_before, player.yaw)
	check(absf(player.flight_time - flown_before - 1.0) < 0.05, "one second passes at normal speed")

	await press()
	check(ability.active and is_equal_approx(Engine.time_scale, ability.slow_scale), "the control slows time")
	check(hud.slowed and hud.get_node("BulletTime").text == "TIME SLOWED", "HUD shows it")
	check(sound.time_pitch < 1.0 and sound.get_node("SlowIn").playing, "sound drops in pitch")
	yaw_before = player.yaw
	flown_before = player.flight_time
	await steps(60)
	check(absf(player.flight_time - flown_before - ability.slow_scale) < 0.05, "the world runs at the slow speed")
	check(absf(angle_difference(yaw_before, player.yaw) - normal_turn) < 0.1, "aiming keeps its full speed")
	Input.action_release("look_left")
	check(absf(ability.charge - (1.0 - 1.0 / ability.drain_time)) < 0.05, "the charge drains in real time (left: %.2f)" % ability.charge)
	check(is_equal_approx(hud.get_node("BulletTimeBar").value, snappedf(ability.charge, 0.001)), "the meter shows the charge")

	await press()
	check(not ability.active and Engine.time_scale == 1.0, "a second press ends it early")
	await press()
	await steps(roundi(ability.drain_time * 60.0))
	check(not ability.active and Engine.time_scale == 1.0, "an empty charge ends it")
	await press()
	check(not ability.active, "it cannot start without enough charge")
	await steps(roundi(ability.refill_time * 60.0))
	check(ability.charge == 1.0, "the charge refills")

	await press()
	main.get_node("UI")._start(MissionList.MISSIONS[0]["scene"])
	check(Engine.time_scale == 1.0 and not hud.slowed and sound.time_pitch == 1.0, "a restart returns to normal speed")
	await steps(2)
	player = get_tree().get_first_node_in_group("player")
	await press()
	check(Engine.time_scale < 1.0, "it works after a restart")
	player.take_damage(1000.0)
	check(Engine.time_scale == 1.0, "losing the drone returns to normal speed")
	await press()
	check(Engine.time_scale == 1.0, "it cannot start once the mission is over")
	get_tree().quit(1 if failures else 0)
