extends Node3D
## Headless check of the target lock, the self-aiming gun, missiles and bombs.
## Run: godot --headless --fixed-fps 60 --path . res://tests/weapons_test.tscn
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


## Adds a box. at: position. size: in metres. health: hit points of an enemy, or 0 for a wall.
func box(at: Vector3, size: Vector3, health: float) -> StaticBody3D:
	# body: the new object.
	var body: StaticBody3D = StaticBody3D.new()
	if health > 0.0:
		body.set_script(preload("res://core/target_dummy.gd"))
		body.health = health
		body.collision_layer = 4
		body.add_to_group("enemies")
	# shape: its collision box.
	var shape: CollisionShape3D = CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	shape.shape.size = size
	body.add_child(shape)
	body.position = at
	add_child(body)
	return body


## action: input action to press for one step.
func tap(action: StringName) -> void:
	Input.action_press(action)
	await steps(2)
	Input.action_release(action)


func _ready() -> void:
	# drone: the player, 50 m up and looking along -Z.
	var drone: Player = preload("res://player/player.tscn").instantiate()
	drone.position = Vector3(0, 50, 0)
	add_child(drone)
	# gun, targeting, missiles, bombs: the parts under test.
	var gun: Gun = drone.get_node("Camera/Gun")
	var targeting: Targeting = drone.get_node("Targeting")
	var missiles: Launcher = drone.get_node("Missiles")
	var bombs: Launcher = drone.get_node("Bombs")
	# cube: size of every enemy here.
	var cube: Vector3 = Vector3(2, 2, 2)

	await steps(10)
	check(targeting.locked() == null, "no lock without enemies")
	# hidden: behind a wall. far: out of range.
	box(Vector3(0, 50, -30), Vector3(10, 10, 1), 0.0)
	var hidden: Node3D = box(Vector3(0, 50, -40), cube, 50.0)
	var far: Node3D = box(Vector3(0, 50, 200), cube, 50.0)
	await steps(20)
	check(targeting.locked() == null, "no lock through walls or beyond the range")
	hidden.free()
	far.free()

	# behind: an enemy behind the drone.
	var behind: Node3D = box(Vector3(5, 50, 30), cube, 50.0)
	await steps(60)
	check(targeting.locked() == behind and gun.aim.z > 0.9, "the gun turns to an enemy behind the drone")
	# ammo: rounds before firing.
	var ammo: int = gun.ammo
	Input.action_press("fire")
	# Turn the drone while it fires; the gun must not care.
	drone.yaw = 1.0
	await steps(90)
	Input.action_release("fire")
	check(gun.ammo < ammo and not is_instance_valid(behind), "it destroys that enemy while the drone turns")
	check(targeting.locked() == null, "the lock ends with the enemy")
	drone.yaw = 0.0
	await steps(60)
	check(gun.aim.z < -0.99, "without a lock the gun returns to the crosshair")

	# left, right: two enemies ahead, clear of the wall.
	var left: Node3D = box(Vector3(-18, 50, -25), cube, 5000.0)
	var right: Node3D = box(Vector3(22, 50, -25), cube, 5000.0)
	await steps(20)
	check(targeting.locked() == left, "the nearer to the crosshair is locked first")
	await tap(&"next_target")
	check(targeting.locked() == right, "next_target moves the lock")
	# yaw to left, straight at it.
	drone.yaw = atan2(18.0, 25.0)
	await steps(40)
	check(targeting.locked() == left, "looking at an enemy moves the lock")
	await tap(&"next_target")
	await steps(60)
	check(targeting.locked() == right, "next_target holds while still looking at the old one")

	# The missile is fired at left's direction but must curve round to right.
	await tap(&"missile")
	await steps(180)
	check(right.health < 5000.0 and left.health == 5000.0, "a missile curves to the locked enemy")
	left.free()
	right.free()
	await steps(400)
	check(missiles.left == missiles.capacity, "missiles come back")

	# Two in one place below, and one under a roof beside them.
	box(Vector3(0, 0, 0), Vector3(200, 1, 200), 0.0)
	drone.position = Vector3(60, 30, 60)
	drone.velocity = Vector3.ZERO
	await steps(2)
	# spot: where the sight says a bomb lands.
	var spot: Vector3 = bombs.impact_point()
	# struck, beside: enemies on that spot. shielded: behind a wall next to it.
	var struck: Node3D = box(Vector3(60, 1.5, 60), cube, 100.0)
	var beside: Node3D = box(Vector3(64, 1.5, 60), cube, 60.0)
	box(Vector3(56.5, 5, 60), Vector3(1, 10, 10), 0.0)
	var shielded: Node3D = box(Vector3(54, 1.5, 60), cube, 60.0)
	await tap(&"bomb")
	await steps(150)
	check(spot.distance_to(Vector3(60, 0.5, 60)) < 1.0, "the bomb sight shows the landing place")
	check(not is_instance_valid(struck) and not is_instance_valid(beside), "a bomb destroys everything beside it")
	check(is_instance_valid(shielded) and shielded.health == 60.0, "walls shield from the blast")
	check(drone.health == 100.0, "own explosions do not hurt")
	# _i: launch counter, unused.
	for _i in 5:
		await tap(&"bomb")
		await steps(20)
	check(bombs.left == 0, "bombs run out")
	get_tree().quit(1 if failures else 0)
