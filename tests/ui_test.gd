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
	# main: the whole game, started the way a player starts it.
	var main: Node = preload("res://core/main.tscn").instantiate()
	add_child(main)
	# ui, sound: the two scenes main loads by path.
	var ui: CanvasLayer = main.get_node("UI")
	var sound: Node = main.get_node("Audio")
	# hud: the readouts under test.
	var hud: Control = ui.hud
	check(ui.menu.visible and not hud.visible, "game opens on the menu")
	check(ui.mission_buttons.get_child_count() == MissionList.MISSIONS.size(), "one button per mission")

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
	get_tree().quit(1 if failures else 0)
