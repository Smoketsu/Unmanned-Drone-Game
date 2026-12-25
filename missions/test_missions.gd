extends Node
## Self-check for every mission. Run it from the project folder with:
##   godot --headless --path . res://missions/test_missions.tscn
## It checks that spawns and patrol routes are on solid, clear ground, that every
## mission can be won, and that running out of time or leaving the zone loses it.
## Exits with code 1 if anything fails.

## Number of checks that failed.
var failures: int = 0
## Every mission_ended result seen since the last mission started.
var results: Array[bool] = []
## Last objective text received.
var objective: String = ""


func _ready() -> void:
	Events.mission_ended.connect(func(success: bool, _reason: String) -> void: results.append(success))
	Events.objective_changed.connect(func(text: String) -> void: objective = text)
	# entry: one mission from the menu list.
	for entry in MissionList.MISSIONS:
		await _check_placement(entry["scene"])
		await _check_win(entry["scene"])
		await _check_losses(entry["scene"])
	print("Mission checks finished, failures: ", failures)
	get_tree().quit(mini(failures, 1))


## ok: the condition that must hold. what: message printed when it does not.
func _expect(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
		printerr("FAILED: ", what)


## Loads a mission with an unmoving stand-in for the player.
## scene: res:// path of the mission. begin: true to start it as well.
## Returns the mission.
func _open(scene: String, begin: bool) -> Mission:
	results.clear()
	# mission: the mission under test.
	var mission: Mission = (load(scene) as PackedScene).instantiate()
	# pilot: marks where the player is, without any health to lose.
	var pilot: Node3D = Node3D.new()
	pilot.name = "Pilot"
	pilot.add_to_group("player")
	pilot.position = (mission.get_node("PlayerSpawn") as Node3D).position
	mission.add_child(pilot)
	add_child(mission)
	if begin:
		Events.mission_started.emit("Test")
	# Two physics steps let the collision shapes register.
	await get_tree().physics_frame
	await get_tree().physics_frame
	return mission


## mission: the mission to remove.
func _close(mission: Mission) -> void:
	remove_child(mission)
	mission.free()


## scene: mission to check for buried, floating or blocked enemies and cover.
func _check_placement(scene: String) -> void:
	var mission: Mission = await _open(scene, false)
	# space: used for the ray tests.
	var space: PhysicsDirectSpaceState3D = mission.get_world_3d().direct_space_state
	# start: where the player appears; it needs room on all sides.
	var start: Vector3 = (mission.get_node("PlayerSpawn") as Node3D).position
	_expect(_is_clear(space, start, 3.0), "%s: player spawn is blocked" % scene)
	# step: each objective; flying zones must be inside the combat zone and open.
	for step: Objective in mission.find_children("*", "Objective", false, false):
		if step.kind != Objective.Kind.DESTROY:
			_expect(mission.zone.has_point(step.position), "%s: %s is outside the zone" % [scene, step.name])
	# group: each enemy spawn in the mission.
	for group: EnemySpawn in mission.find_children("*", "EnemySpawn", true, false):
		# i: squad member.
		for i in group.members.size():
			# label: name used in failure messages. at: where this member appears.
			var label: String = "%s %s #%d" % [scene.get_file(), group.name, i]
			var at: Vector3 = group.global_position + group.offset(i)
			_expect(mission.zone.has_point(at), label + " is outside the zone")
			# path: spawn, then the patrol loop back to its first point.
			var path: PackedVector3Array = [at]
			path.append_array(group.route(i))
			if path.size() > 1:
				path.append(path[1])
			if group.members[i] == EnemySpawn.Kind.DRONE:
				_expect(_is_clear(space, at, 1.0), label + " starts inside something")
				_check_path(space, path, label, 0.0, false)
			else:
				_check_path(space, path, label, 1.0, true)
	# spot: each cover marker.
	for spot: Node3D in get_tree().get_nodes_in_group("cover"):
		_check_path(space, [spot.global_position], "%s cover %s" % [scene.get_file(), spot.global_position], 1.0, true)
	_close(mission)


## space: physics space. at: point to test. radius: free space needed in metres.
func _is_clear(space: PhysicsDirectSpaceState3D, at: Vector3, radius: float) -> bool:
	# query: a sphere at the point.
	var query: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	query.shape = SphereShape3D.new()
	(query.shape as SphereShape3D).radius = radius
	query.transform.origin = at
	query.collision_mask = Battlefield.WORLD_LAYER
	return space.intersect_shape(query, 1).is_empty()


## Walks a path in 1 m steps and reports the first blocked or floating point.
## space: physics space. path: points to visit. label: name for messages.
## lift: metres above the path to test at. grounded: true if feet must touch ground.
func _check_path(space: PhysicsDirectSpaceState3D, path: PackedVector3Array, label: String, lift: float, grounded: bool) -> void:
	# leg: index of the path's current stretch.
	for leg in maxi(path.size() - 1, 1):
		# from, to: ends of the stretch.
		var from: Vector3 = path[leg]
		var to: Vector3 = path[mini(leg + 1, path.size() - 1)]
		# steps: metres in the stretch.
		var steps: int = maxi(int(from.distance_to(to)), 1)
		# i: current step.
		for i in steps + 1:
			# at: point being tested.
			var at: Vector3 = from.lerp(to, float(i) / steps)
			if not _is_clear(space, at + Vector3.UP * lift, 0.45):
				_expect(false, "%s is blocked at %s" % [label, at])
				return
			if grounded and space.intersect_ray(PhysicsRayQueryParameters3D.create(
					at + Vector3.UP * 0.3, at + Vector3.DOWN * 0.3, Battlefield.WORLD_LAYER)).is_empty():
				_expect(false, "%s has no ground at %s" % [label, at])
				return


## scene: mission to play through by killing targets and visiting zones.
func _check_win(scene: String) -> void:
	var mission: Mission = await _open(scene, true)
	_expect(objective != "", scene + ": no first objective")
	# pilot: the stand-in player.
	var pilot: Node3D = mission.get_node("Pilot")
	# guard: stops a mission that never ends.
	var guard: int = 0
	while results.is_empty() and guard < 200:
		guard += 1
		# step: current objective.
		var step: Objective = mission.steps[0]
		if step.kind == Objective.Kind.DESTROY:
			# target: each living target; a huge hit kills any of them.
			for target in step.targets.duplicate():
				target.take_damage(100000.0)
		else:
			pilot.global_position = step.global_position
		mission._physics_process(1.0)
	_expect(results == [true], "%s: expected one win, got %s" % [scene, results])
	await get_tree().physics_frame
	_expect(results.size() <= 1, scene + ": mission_ended was sent twice")
	_close(mission)


## scene: mission to lose by leaving the zone, and by the clock where there is one.
func _check_losses(scene: String) -> void:
	var mission: Mission = await _open(scene, true)
	(mission.get_node("Pilot") as Node3D).global_position = Vector3(0, 5000, 0)
	# i: simulated second.
	for i in 10:
		mission._physics_process(1.0)
	_expect(results == [false], "%s: leaving the zone gave %s" % [scene, results])
	_close(mission)
	# number: position of the objective in the mission.
	var number: int = 0
	mission = await _open(scene, true)
	# step: each objective with a clock, made current directly.
	for step: Objective in mission.find_children("*", "Objective", false, false):
		if step.time_limit > 0.0:
			results.clear()
			mission.running = true
			mission.steps.assign([step])
			if step.total == 0:
				step.start()
			for i in int(step.time_limit) + 1:
				mission._physics_process(1.0)
			_expect(results == [false], "%s: timeout of objective %d gave %s" % [scene, number, results])
		number += 1
	_close(mission)
