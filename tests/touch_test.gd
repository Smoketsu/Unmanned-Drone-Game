extends Node
## Headless check of the phone controls against the real main scene.
## Run: godot --headless --fixed-fps 60 --path . res://tests/touch_test.tscn
## Exits 0 when everything passes, 1 otherwise. The gyro needs a browser.

## Number of failed checks.
var failures: int = 0


## ok: the condition that must hold. what: its description.
func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	failures += 0 if ok else 1


## finger: its number. at: position in HUD pixels. down: true to touch, false to lift.
func touch(finger: int, at: Vector2, down: bool) -> void:
	# event: the made-up touch.
	var event := InputEventScreenTouch.new()
	event.index = finger
	event.position = at
	event.pressed = down
	get_viewport().push_input(event, true)


## finger: its number. at: new position in HUD pixels. step: movement since the last one.
func drag(finger: int, at: Vector2, step: Vector2) -> void:
	# event: the made-up drag.
	var event := InputEventScreenDrag.new()
	event.index = finger
	event.position = at
	event.relative = step
	get_viewport().push_input(event, true)


func _ready() -> void:
	# The narrowest phone shape still sold, held sideways: 16 to 9.
	get_window().size = Vector2i(1280, 720)
	# Keep the test away from the real save, and start without one.
	Campaign.save_path = "user://touch_test.cfg"
	DirAccess.remove_absolute(Campaign.save_path)
	Campaign.load_save()
	# main: the whole game, started the way a player starts it.
	var main: Node = preload("res://core/main.tscn").instantiate()
	add_child(main)
	# ui: the menus. pad: the controls under test.
	var ui: CanvasLayer = main.get_node("UI")
	var pad: TouchControls = ui.hud.get_node("Touch")
	check(not TouchControls.in_use and not pad.visible, "no touch controls before a touch")
	touch(0, Vector2(5, 5), true)
	touch(0, Vector2(5, 5), false)
	check(TouchControls.in_use and pad.visible and ui.tilt_buttons[0].visible, "a touch switches them on")
	check(Input.emulate_mouse_from_touch, "menus still get clicks from touches")

	ui.mission_buttons.get_child(0).pressed.emit()
	await get_tree().process_frame
	await get_tree().process_frame
	check(Input.mouse_mode == Input.MOUSE_MODE_VISIBLE and not get_tree().paused, "a mission starts without capturing a mouse")
	check(not Input.emulate_mouse_from_touch, "touches are not clicks while flying")
	# player: the drone main just spawned.
	var player: Player = get_tree().get_first_node_in_group("player")

	# thumb: where the left thumb lands.
	var thumb: Vector2 = Vector2(150, pad.size.y - 140)
	touch(0, thumb, true)
	drag(0, thumb + Vector2(0, -35), Vector2(0, -35))
	check(is_equal_approx(Input.get_action_strength("move_forward"), 0.5), "half a push is half speed")
	drag(0, thumb + Vector2(0, -120), Vector2(0, -85))
	check(Input.get_action_strength("move_forward") == 1.0 and Input.is_action_pressed("boost"), "a far push boosts")
	# trigger: middle of the fire button.
	var trigger: Vector2 = pad._spot(TouchControls.BUTTONS[0])
	touch(1, trigger, true)
	check(Input.is_action_pressed("fire") and Input.is_action_pressed("move_forward"), "both thumbs work together")
	# yaw: heading before aiming.
	var yaw: float = player.yaw
	drag(1, trigger + Vector2(60, 0), Vector2(60, 0))
	await get_tree().physics_frame
	await get_tree().physics_frame
	check(player.yaw < yaw - 0.1, "dragging the fire button right turns right")
	# slow: middle of the bullet time button.
	var slow: Vector2 = pad._spot(TouchControls.BUTTONS[4])
	touch(2, slow, true)
	await get_tree().physics_frame
	await get_tree().physics_frame
	touch(2, slow, false)
	check(Engine.time_scale < 1.0, "SLOW starts bullet time")
	# msl: middle of the missile button.
	var msl: Vector2 = pad._spot(TouchControls.BUTTONS[5])
	touch(2, msl, true)
	await get_tree().physics_frame
	await get_tree().physics_frame
	touch(2, msl, false)
	check(player.get_node("Missiles").left == 3, "MSL fires a missile")
	touch(0, thumb, false)
	check(not Input.is_action_pressed("move_forward") and not Input.is_action_pressed("boost"), "lifting the thumb stops")
	check(Input.is_action_pressed("fire"), "the other thumb keeps firing")

	# mode, stop: middles of the MODE and pause buttons, the last two in the list.
	var mode: Vector2 = pad._spot(TouchControls.BUTTONS[-2])
	var stop: Vector2 = pad._spot(TouchControls.BUTTONS[-1])
	touch(2, mode, true)
	touch(2, Vector2.ZERO, false)
	# Made-up action events arrive one or two frames later.
	await get_tree().create_timer(0.1).timeout
	check(player.acro, "MODE switches to acro")
	touch(2, stop, true)
	await get_tree().create_timer(0.1).timeout
	check(get_tree().paused and ui.pause.visible, "the pause button pauses")
	check(not Input.is_action_pressed("fire") and Input.emulate_mouse_from_touch, "pausing lets go of everything")
	ui.resume.pressed.emit()
	check(not get_tree().paused and ui.hud.visible, "resume works at once")

	# readouts: HUD parts that must stay clear of each other on a phone.
	var readouts: Array[Rect2] = []
	# part: one readout's node name.
	for part: String in ["Signal", "Health", "HealthBar", "BulletTime", "BulletTimeBar", "Objective", "Mode", "Ammo", "Ordnance", "Speed", "Altitude"]:
		readouts.append(ui.hud.get_node(part).get_global_rect())
	# a, b: two different readouts.
	var clear: bool = true
	for a in readouts.size():
		for b in a:
			clear = clear and not readouts[a].grow(-1.0).intersects(readouts[b].grow(-1.0))
	check(clear, "readouts do not overlap")
	TouchControls.in_use = false
	get_tree().quit(1 if failures else 0)
