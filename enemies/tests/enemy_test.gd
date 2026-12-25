extends Node3D
## Self-check for every enemy. Exits with 0 when all checks pass, 1 otherwise.
## Run: godot --headless res://enemies/tests/enemy_test.tscn

## Checks that failed.
var failures: int = 0
## Enemies reported through Events.enemy_killed.
var kills: int = 0


## Stand-in for the player: counts the damage it takes.
class FakePlayer:
	extends CharacterBody3D
	## Hull points removed so far.
	var taken: float = 0.0

	## amount: hull points to remove.
	func take_damage(amount: float) -> void:
		taken += amount


## The stand-in player.
var player := FakePlayer.new()


func _ready() -> void:
	seed(1)
	Events.enemy_killed.connect(func(_enemy: Node3D) -> void: kills += 1)
	_add_box(Vector3(0, -0.5, 0), Vector3(400, 1, 400))
	# shape: the player's hitbox.
	var shape := CollisionShape3D.new()
	shape.shape = SphereShape3D.new()
	shape.shape.radius = 0.4
	player.add_child(shape)
	player.collision_layer = 2
	player.add_to_group("player")
	player.position = Vector3(0, 8, 0)
	add_child(player)

	# kind: scene name of an armed enemy; each must hurt a hovering player.
	for kind in ["enemy_drone", "turret", "soldier_rifleman", "soldier_gunner", "soldier_rocketeer", "soldier_sniper"]:
		player.taken = 0.0
		# enemy: placed facing away and turned, so it must turn to aim.
		var enemy: Enemy = _spawn(kind, Vector3(0, 6 if kind == "enemy_drone" else 1, 40), 2.0)
		await _wait(12.0)
		_check(player.taken > 0.0, kind + " hurts the player (%.1f)" % player.taken)
		await _kill(enemy, kind)

	# A wall hides the player.
	# wall: blocks the line of sight.
	var wall: Node3D = _add_box(Vector3(0, 10, 20), Vector3(60, 20, 1))
	player.taken = 0.0
	# blind: a soldier behind the wall.
	var blind: Enemy = _spawn("soldier_rifleman", Vector3(0, 1, 40))
	await _wait(3.0)
	_check(not blind.sees_player and player.taken == 0.0, "walls block sight")
	# Standing guard must not drift.
	_check(blind.global_position.distance_to(Vector3(0, 0, 40)) < 0.2, "a guard stands still on the ground")
	blind.free()

	# Patrol while the wall hides the player.
	# walker: a soldier with a two-point route.
	var walker: Enemy = _spawn("soldier_rifleman", Vector3(0, 0, 40), 0.0, [Vector3(6, 0, 40), Vector3(0, 0, 40)])
	# far, back: whether it reached the far point, and then returned.
	var far: bool = false
	var back: bool = false
	# step: a tenth of a second of the walk.
	for step in 130:
		await _wait(0.1)
		far = far or walker.global_position.x > 5.5
		back = back or (far and walker.global_position.x < 0.5)
	_check(far and back, "a soldier walks its patrol in a loop")
	walker.free()
	wall.free()

	# Cover: two soldiers, one spot; exactly one takes it.
	# spot: the cover marker.
	var spot := Marker3D.new()
	spot.position = Vector3(8, 0, 40)
	spot.add_to_group("cover")
	add_child(spot)
	# pair: the two soldiers.
	var pair: Array[Enemy] = [_spawn("soldier_rifleman", Vector3(0, 0, 40)), _spawn("soldier_rifleman", Vector3(0, 0, 42))]
	await _wait(4.0)
	# at_spot: soldiers standing at the marker.
	var at_spot: int = pair.filter(func(soldier: Enemy) -> bool:
		return soldier.global_position.distance_to(spot.global_position) < 1.0).size()
	_check(at_spot == 1, "one soldier takes the cover (%d)" % at_spot)
	# soldier: one of the pair, killed to release the spot.
	for soldier in pair:
		await _kill(soldier, "soldier in cover")
	_check(not spot.has_meta("taken_by"), "death frees the cover")

	# Jamming.
	# jammer: the tower under test.
	var jammer: Enemy = _spawn("jammer_tower", Vector3(100, 0, 0))
	_check(jammer.jam_strength_at(Vector3(100, 8, 5)) == 1.0, "jamming is complete up close")
	_check(jammer.jam_strength_at(Vector3(100, 8, 200)) == 0.0, "jamming ends with distance")
	# middle: strength halfway out.
	var middle: float = jammer.jam_strength_at(Vector3(100, 8, 41))
	_check(middle > 0.4 and middle < 0.6, "jamming fades in between")
	await _kill(jammer, "jammer_tower")
	_check(get_tree().get_nodes_in_group("jammers").is_empty(), "a dead jammer leaves its group")

	# Falling out of the world counts as a kill.
	# before: kills so far.
	var before: int = kills
	_spawn("soldier_rifleman", Vector3(300, 5, 0))
	await _wait(6.0)
	_check(kills == before + 1, "a soldier who falls off the map dies")
	_check(get_tree().get_nodes_in_group("enemies").is_empty(), "no enemy is left in the group")
	print("FAILED: %d" % failures if failures else "ALL PASSED")
	get_tree().quit(1 if failures else 0)


## Adds an enemy. kind: scene name. at: position. yaw: rotation about Y in radians.
## route: patrol points.
func _spawn(kind: String, at: Vector3, yaw: float = 0.0, route: PackedVector3Array = []) -> Enemy:
	# enemy: the new enemy.
	var enemy: Enemy = load("res://enemies/%s.tscn" % kind).instantiate()
	enemy.position = at
	enemy.rotation.y = yaw
	enemy.patrol_points = route
	add_child(enemy)
	return enemy


## Kills an enemy with two hits and checks it reports its death once.
## enemy: the enemy. kind: name for the report.
func _kill(enemy: Enemy, kind: String) -> void:
	# before: kills so far.
	var before: int = kills
	# deaths: how often died was sent; an array so the lambda can change it.
	var deaths: Array[int] = [0]
	enemy.died.connect(func() -> void: deaths[0] += 1)
	enemy.take_damage(enemy.max_health)
	enemy.take_damage(enemy.max_health)
	_check(kills == before + 1 and deaths[0] == 1 and not enemy.is_in_group("enemies"), kind + " dies once")
	await _wait(6.0)
	_check(not is_instance_valid(enemy), kind + " is cleaned up")


## Adds a solid box to the world layer. at: centre. size: edge lengths in metres.
func _add_box(at: Vector3, size: Vector3) -> Node3D:
	# body: the solid. shape: its box.
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	shape.shape.size = size
	body.add_child(shape)
	body.position = at
	add_child(body)
	return body


## seconds: game time to let pass.
func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds, true, true).timeout


## ok: whether the check passed. what: the check in words.
func _check(ok: bool, what: String) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	if not ok:
		failures += 1
