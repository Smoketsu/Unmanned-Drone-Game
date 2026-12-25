extends Node
## Headless check of menus, HUD and sound against the real main scene.
## Run: godot --headless --path . res://tests/ui_test.tscn
## Exits 0 when everything passes, 1 otherwise.

## Number of failed checks.
var failures: int = 0


## ok: the condition that must hold. what: its description.
func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	failures += 0 if ok else 1


func _ready() -> void:
	# Keep the test away from the real save, and start without one.
	Campaign.save_path = "user://ui_test.cfg"
	DirAccess.remove_absolute(Campaign.save_path)
	Campaign.load_save()
	# main: the whole game, started the way a player starts it.
	var main: Node = preload("res://core/main.tscn").instantiate()
	add_child(main)
	# ui, sound: the two scenes main loads by path.
	var ui: CanvasLayer = main.get_node("UI")
	var sound: Node = main.get_node("Audio")
	# hud: the readouts under test.
	var hud: Control = ui.hud
	check(ui.menu.visible and not hud.visible, "game opens on the menu")
	check(ui.mission_buttons.get_child_count() == MissionList.MISSIONS.size() + 1, "one button per mission, and the upgrades")
	check(not ui.mission_buttons.get_child(0).disabled and ui.mission_buttons.get_child(1).disabled, "only the first mission is open")

	ui.mission_buttons.get_child(0).pressed.emit()
	await get_tree().process_frame
	check(hud.visible and not ui.menu.visible, "a mission button starts the mission")
	check(sound.get_node("Motor").playing, "motor sound runs")
	# player: the drone main just spawned.
	var player: Player = get_tree().get_first_node_in_group("player")
	player.take_damage(80.0)
	check(hud.get_node("Health").text == "HULL 20" and hud.damage_glow == 1.0, "HUD shows damage")
	check(sound.get_node("Hurt").playing, "damage makes a sound")
	Events.ammo_changed.emit(7, 40, false)
	check(hud.get_node("Ammo").text == "07 / 40", "HUD shows ammo")
	Events.jamming_changed.emit(0.8)
	check(hud.interference.visible and sound.get_node("Static").playing, "jamming shows and sounds")
	Events.objective_changed.emit("Fly home")
	check(hud.get_node("Objective").text == "Fly home", "HUD shows the objective")

	# place: angle in degrees of a marker around the drone; all must draw without errors.
	for place: float in [0.0, 90.0, 180.0, 270.0]:
		# marker: a stand-in objective, 50 m away.
		var marker := Node3D.new()
		marker.position = player.position + Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(place)) * 50.0
		marker.add_to_group("objective_markers")
		main.mission.add_child(marker)
	await get_tree().process_frame

	main._pause()
	check(ui.pause.visible and not sound.get_node("Motor").playing, "pausing shows the screen and stops the motor")
	ui.resume.pressed.emit()
	check(ui.pause.visible or not get_tree().paused, "pause screen stays until the game really resumes")
	main._set_paused(false)
	check(hud.visible and sound.get_node("Motor").playing and sound.get_node("Static").playing, "resuming brings back the HUD and both loops")

	player.take_damage(1000.0)
	check(ui.result.visible and not sound.get_node("Motor").playing, "losing the drone shows the result")
	# title, restart: the result screen's headline and first button.
	var title: Label = ui.result.get_node("Box/Title")
	var restart: Button = ui.result.get_node("Box/Restart")
	check(title.text == "SIGNAL LOST" and restart.disabled, "result says lost and ignores early clicks")
	Events.mission_ended.emit(true, "Late.")
	check(title.text == "SIGNAL LOST", "a second result is ignored")
	await get_tree().create_timer(1.0).timeout
	check(not restart.disabled, "result buttons switch on")
	restart.pressed.emit()
	await get_tree().process_frame
	check(hud.visible and hud.get_node("Health").text == "HULL 100", "restart gives a fresh HUD")
	check(not hud.interference.visible, "restart clears the jamming")
	ui.pause.get_node("Box/Menu").pressed.emit()
	check(ui.menu.visible and main.mission == null, "quit returns to the menu")

	# Win the first mission, spend a point, then fly the second one.
	ui.mission_buttons.get_child(0).pressed.emit()
	Events.mission_ended.emit(true, "Won.")
	check(ui.next.visible and Campaign.earned() == 2, "winning offers the next mission and earns points")
	await get_tree().create_timer(1.0).timeout
	ui.shop_buttons[1].pressed.emit()
	check(ui.upgrades.visible, "the result screen opens the upgrades")
	ui.upgrade_buttons.get_child(0).pressed.emit()
	check(Campaign.level("hull") == 1 and Campaign.points() == 1, "a click buys an upgrade")
	ui.get_node("Root/Upgrades/Box/Back").pressed.emit()
	check(ui.result.visible, "back returns to the result")
	ui.next.pressed.emit()
	await get_tree().process_frame
	check(main.mission.name == "Chokepoint" and hud.get_node("Health").text == "HULL 125", "the next mission starts with the upgrade")
	ui.pause.get_node("Box/Menu").pressed.emit()
	check(not ui.mission_buttons.get_child(1).disabled and ui.mission_buttons.get_child(2).disabled, "the menu opens the second mission only")
	DirAccess.remove_absolute(Campaign.save_path)
	get_tree().quit(1 if failures else 0)
