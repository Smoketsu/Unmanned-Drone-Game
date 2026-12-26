extends Node3D
## Headless check of flight, guns and damage.
## Run: godot --headless --fixed-fps 60 --path . res://tests/flight_test.tscn
## Exits 0 when everything passes, 1 otherwise.

## Number of failed checks.
var failures: int = 0
## Last result heard on Events.mission_ended: "", "won" or "lost".
var result: String = ""


## ok: the condition that must hold. what: its description.
func check(ok: bool, what: String) -> void:
	print("ok   " if ok else "FAIL ", what)
	failures += 0 if ok else 1


## count: physics steps to let pass.
func steps(count: int) -> void:
	# _i: step counter, unused.
	for _i in count:
		await get_tree().physics_frame


## at: start position. Returns a fresh drone there.
func spawn(at: Vector3) -> Player:
	# drone: the new player.
	var drone: Player = preload("res://player/player.tscn").instantiate()
	drone.position = at
	add_child(drone)
	return drone


## at: position. size: box size in metres. dummy: true for a shootable target.
func box(at: Vector3, size: Vector3, dummy: bool) -> StaticBody3D:
	# body: the new object.
	var body: StaticBody3D = StaticBody3D.new()
	if dummy:
		body.set_script(preload("res://core/target_dummy.gd"))
		body.collision_layer = 4
	# shape: its collision box.
	var shape: CollisionShape3D = CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	shape.shape.size = size
	body.add_child(shape)
	body.position = at
	add_child(body)
	return body


func _ready() -> void:
	Events.mission_ended.connect(func(success: bool, _r: String) -> void: result = "won" if success else "lost")

	# drone: the player under test.
	var drone: Player = spawn(Vector3(0, 50, 0))
	await steps(60)
	check(absf(drone.position.y - 50.0) < 0.01, "assisted mode holds height")
	Input.action_press("move_forward")
	await steps(120)
	Input.action_release("move_forward")
	check(drone.position.z < -20.0 and drone.velocity.length() < drone.cruise_speed + 0.1, "W flies forward up to cruise speed")
	drone.queue_free()

	drone = spawn(Vector3(0, 200, 0))
	drone.acro = true
	await steps(60)
	check(absf(drone.position.y - 200.0) < 0.1, "acro hovers when level")
	Input.action_press("move_back")
	await steps(60)
	Input.action_release("move_back")
	check(drone.velocity.y < -5.0, "acro falls with the throttle cut")
	drone.velocity = Vector3.ZERO
	drone.pitch = -0.7
	Input.action_press("move_forward")
	await steps(60)
	Input.action_release("move_forward")
	check(drone.velocity.z < -5.0, "acro pitched down flies forward")
	drone.queue_free()

	# manual: true for acro. Neither mode may flip, however far the player drags.
	for manual: bool in [false, true]:
		drone = spawn(Vector3(0, 500, 0))
		drone.acro = manual
		# upright: smallest upward part of the drone's own up direction; below 0 is upside down.
		var upright: float = 1.0
		# pull: a drag in mouse pixels per step, along each axis and diagonally.
		for pull: Vector2 in [Vector2(60, 0), Vector2(0, 60), Vector2(-60, -60)]:
			# _i: step counter, unused.
			for _i in 90:
				drone.mouse_step += pull
				await steps(1)
				upright = minf(upright, drone.basis.y.y)
		check(upright > 0.2, "%s never flips over" % ("acro" if manual else "assisted"))
		await steps(240)
		check(absf(drone.bank) < 0.05, "%s rolls back to level" % ("acro" if manual else "assisted"))
		drone.queue_free()

	drone = spawn(Vector3(0, 50, 0))
	# gun: the drone's weapon.
	var gun: Gun = drone.get_node("Camera/Gun")
	# target: 50 hit points straight ahead, so five rounds.
	var target: Node3D = box(Vector3(0, 50, -60), Vector3(2, 2, 2), true)
	# grazed: its edge is 0.5 m off the line of fire, so only aim assist reaches it.
	var grazed: Node3D = box(Vector3(1.5, 50, -90), Vector3(2, 2, 2), true)
	# safe: behind a wall, so it must survive.
	box(Vector3(0, 50, -100), Vector3(20, 20, 1), false)
	var safe: Node3D = box(Vector3(0, 50, -110), Vector3(2, 2, 2), true)
	await steps(2)
	Input.action_press("fire")
	await steps(90)
	check(not is_instance_valid(target), "gun destroys the target")
	check(not is_instance_valid(grazed), "aim assist catches a near miss")
	await steps(180)
	check(gun.reload_left > 0.0 or gun.ammo > 20, "empty magazine reloads by itself")
	check(is_instance_valid(safe) and safe.health == 50.0, "walls stop rounds")
	Input.action_release("fire")
	drone.queue_free()

	box(Vector3(0, 50, -20), Vector3(20, 20, 1), false)
	drone = spawn(Vector3(0, 50, 0))
	drone.velocity = Vector3(0, 0, -45)
	await steps(5)
	Input.action_press("move_forward")
	Input.action_press("boost")
	await steps(60)
	Input.action_release("move_forward")
	Input.action_release("boost")
	check(drone.health < 100.0 and drone.health > 0.0, "a hard crash costs hull (left: %.0f)" % drone.health)
	# hurt: hull left right after a hit.
	drone.take_damage(5.0)
	var hurt: float = drone.health
	await steps(int(drone.repair_delay * 60.0) - 30)
	check(drone.health == hurt, "the hull waits before repairing itself")
	await steps(90)
	check(drone.health > hurt and drone.health <= drone.max_health, "the hull repairs itself after a while")
	drone.take_damage(1000.0)
	check(result == "lost" and not drone.active, "losing the hull ends the mission")
	result = ""
	drone.take_damage(10.0)
	check(result == "", "a destroyed drone reports it only once")
	get_tree().quit(1 if failures else 0)
