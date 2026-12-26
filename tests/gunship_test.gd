extends Node
## Headless check of the gunship in the real first and third missions.
## Run: godot --headless --fixed-fps 60 --path . res://tests/gunship_test.tscn
## Exits 0 when everything passes, 1 otherwise.

## Number of failed checks.
var failures: int = 0


## ok: the condition that must hold. what: its description.
func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	failures += 0 if ok else 1


## count: physics steps to let pass.
func steps(count: int) -> void:
	# _i: step counter, unused.
	for _i in count:
		await get_tree().physics_frame


## Sends one press of an action that the game reads as an event. action: its name.
func press(action: StringName) -> void:
	# event: the made-up press.
	var event := InputEventAction.new()
	event.action = action
	event.pressed = true
	Input.parse_input_event(event)
	await steps(3)
	Input.action_release(action)


func _ready() -> void:
	# Keep the test away from the real save, and start without one.
	Campaign.save_path = "user://gunship_test.cfg"
	DirAccess.remove_absolute(Campaign.save_path)
	Campaign.load_save()
	# main: the whole game. ui: its menus and HUD. sound: its audio.
	var main: Node = preload("res://core/main.tscn").instantiate()
	add_child(main)
	var ui: CanvasLayer = main.get_node("UI")
	var sound: Node = main.get_node("Audio")
	main.start_mission(MissionList.MISSIONS[0]["scene"])
	await steps(5)
	# player: the drone main spawned. ship: its gunship station.
	var player: Player = get_tree().get_first_node_in_group("player")
	var ship: Gunship = player.gunship
	check(not ship.on and not ui.hud.get_node("Thermal").visible, "a mission starts in the drone")

	await press(&"gunship")
	check(ship.on and player.global_position.y > 150.0, "the gunship key goes up to the gunship")
	check(ui.hud.get_node("Gunship").visible and ui.hud.get_node("Thermal").visible and not ui.hud.get_node("Ammo").visible, "the HUD changes over")
	check(sound.get_node("Engines").playing and not sound.get_node("Motor").playing, "the engines replace the motor")
	# before: where the crosshair rests. place: where the gunship is.
	var before: Vector3 = ship.spot
	var place: Vector3 = player.global_position
	await steps(300)
	check(ship.spot.distance_to(before) < 1.0 and player.global_position.distance_to(place) > 30.0, "it circles while the crosshair stays on its spot")
	check(player.get_node("Camera/Gun").process_mode == PROCESS_MODE_DISABLED, "the drone's weapons rest")

	# soldier: an enemy to shoot at, the nearest to the middle of the circle.
	var soldier: Enemy = null
	# enemy: one enemy of the mission.
	for enemy: Node3D in get_tree().get_nodes_in_group("enemies"):
		if enemy is Enemy and (soldier == null or enemy.global_position.distance_to(ship.centre) < soldier.global_position.distance_to(ship.centre)):
			soldier = enemy
	ship.centre = soldier.global_position * Vector3(1, 0, 1)
	ship.spot = soldier.global_position
	await steps(200)
	ship.spot = soldier.global_position
	await steps(20)
	check(ship.seen.has(soldier), "it sees enemies from above")
	# mesh: one part of that soldier's model.
	var mesh: MeshInstance3D = soldier.find_children("*", "MeshInstance3D", true, false)[0]
	check(mesh.material_override == ship.hot, "enemies show as hot")

	# gun: each cannon in turn has to destroy something.
	for gun in 3:
		await press(StringName("gun_%d" % (gun + 1)))
		# target: the soldier, or another enemy once it is dead.
		var target: Enemy = null
		for enemy: Node3D in get_tree().get_nodes_in_group("enemies"):
			if target == null or enemy.global_position.distance_to(ship.spot) < target.global_position.distance_to(ship.spot):
				target = enemy
		# killed: set when it dies.
		var killed: Array[bool] = [false]
		target.died.connect(func() -> void: killed[0] = true)
		# _try: half second; the crosshair is held on the target meanwhile.
		for _try in 40:
			if killed[0]:
				break
			ship.centre = target.global_position * Vector3(1, 0, 1)
			ship.spot = target.global_position + Vector3.UP
			Input.action_press("fire")
			await steps(15)
			Input.action_release("fire")
			await steps(15)
		check(killed[0], "the %s destroys what it aims at" % Gunship.GUNS[gun]["name"])
	check(ship.reload_left[2] > 0.0 or ship.loaded[2] == 1, "the big cannon reloads by itself")

	# leash: the furthest the crosshair got from the middle while aiming away.
	var leash: float = 0.0
	# _i: step counter, unused.
	for _i in 120:
		player.mouse_step += Vector2(60, -60)
		await steps(1)
		leash = maxf(leash, ((ship.spot - ship.centre) * Vector3(1, 0, 1)).length())
	check(leash <= Gunship.LEASH + 1.0, "aiming past the edge moves the circle")
	ship.centre = Vector3(0, 0, 100)
	ship.spot = ship.centre
	await press(&"gunship")
	check(not ship.on and player.global_position.y < 60.0 and all_plain(), "the key goes back to the drone, and enemies look normal")
	check(player.get_node("Camera/Gun").process_mode == PROCESS_MODE_INHERIT and ui.hud.get_node("Ammo").visible, "the drone's weapons and HUD are back")

	# The whole of the third mission's flying can be done from above.
	Gunship.preferred = true
	main.start_mission(MissionList.MISSIONS[2]["scene"])
	await steps(5)
	player = get_tree().get_first_node_in_group("player")
	ship = player.gunship
	check(ship.on, "a new mission starts where the last one left off")
	# first: the first objective, which is a place to reach.
	var first: Objective = main.mission.steps[0]
	ship.centre = first.global_position * Vector3(1, 0, 1)
	ship.spot = ship.centre
	await steps(5)
	check(main.mission.steps[0] != first, "circling over a place counts as reaching it")
	player.take_damage(50.0)
	check(is_equal_approx(player.health, 75.0), "the gunship shrugs off half the damage")
	player.take_damage(1000.0)
	await steps(2)
	check(ui.result.visible, "losing the gunship ends the mission")
	main.return_to_menu()
	check(not ui.hud.get_node("Gunship").visible and not sound.get_node("Engines").playing, "the menu is quiet and clean")
	Gunship.preferred = false
	DirAccess.remove_absolute(Campaign.save_path)
	get_tree().quit(1 if failures else 0)


## True when no living enemy is still drawn as hot.
func all_plain() -> bool:
	# enemy: one enemy. part: one of its meshes.
	for enemy: Node3D in get_tree().get_nodes_in_group("enemies"):
		for part: MeshInstance3D in enemy.find_children("*", "MeshInstance3D", true, false):
			if part.material_override != null:
				return false
	return true
