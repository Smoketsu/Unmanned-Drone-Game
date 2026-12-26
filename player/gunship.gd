class_name Gunship
extends Node
## The gunship station. While it is on, the player is no longer in the drone but at
## the cannons of a gunship that circles high above the battlefield, looking down
## through a thermal camera. player.gd hands its flying over to fly() below.
##
## The crosshair is pinned to a spot on the ground, so it stays put while the
## gunship circles. The stick, or aiming past the edge, moves the whole circle.

## The three cannons, smallest first. name: shown on the HUD. shell: what it fires.
## speed: of a shell in metres per second. interval: seconds between shots.
## clip: shots before it reloads by itself. reload: seconds that takes, also while
## another cannon is in use. fov: how far the camera zooms, in degrees from top to
## bottom. spread: largest error in degrees. kick: camera shake of a shot, 0 to 1.
const GUNS: Array[Dictionary] = [
	{"name": "25 MM", "shell": preload("res://weapons/shell_25.tscn"), "speed": 420.0, "interval": 0.07,
		"clip": 60, "reload": 3.5, "fov": 14.0, "spread": 0.25, "kick": 0.12},
	{"name": "40 MM", "shell": preload("res://weapons/shell_40.tscn"), "speed": 280.0, "interval": 0.4,
		"clip": 8, "reload": 4.0, "fov": 23.0, "spread": 0.1, "kick": 0.4},
	{"name": "105 MM", "shell": preload("res://weapons/shell_105.tscn"), "speed": 200.0, "interval": 0.5,
		"clip": 1, "reload": 4.5, "fov": 38.0, "spread": 0.0, "kick": 1.0},
]
## Height of the circle above the ground, in metres. High enough to look into streets.
const ALTITUDE: float = 190.0
## Radius of the circle in metres.
const RADIUS: float = 110.0
## How fast it goes round, in radians per second: once in 70 seconds.
const ORBIT_RATE: float = 0.09
## How quickly the aircraft follows when the circle moves, per second.
const FOLLOW: float = 1.2
## Furthest the crosshair may be from the middle of the circle, in metres; aiming
## further pulls the circle along. Must stay below RADIUS, or it could look straight down.
const LEASH: float = 85.0
## Lowest and highest camera angle in radians; 0 is level.
const MIN_PITCH: float = -1.45
const MAX_PITCH: float = -0.5
## How far the camera looks for the ground, in metres.
const SIGHT: float = 900.0
## Turning speed compared with the drone's at the same zoom.
const LOOK_GAIN: float = 1.5
## Height in metres at which missions take the gunship to be: that of their flying zones.
const POST_HEIGHT: float = 15.0
## Height above the ground or roof at which the drone is handed back, in metres.
const RETURN_HEIGHT: float = 12.0
## Where shells leave the aircraft, seen from the camera: right, down and ahead, in metres.
const MUZZLE: Vector3 = Vector3(4.0, -3.0, -6.0)
## Share of the picture's height around the crosshair in which the gunner leads a
## moving enemy for the player.
const ASSIST: float = 0.07
## Seconds between two looks at which enemies are in sight. Each costs a ray.
const SCAN_INTERVAL: float = 0.25
## Enemies this many times the explosion's radius away run for cover.
const STARTLE: float = 4.0
## Share of enemy damage that gets through; missiles cannot be dodged up here.
const ARMOUR: float = 0.5
## Metres around a destroyed enemy within which others run for cover.
const STARTLE_KILL: float = 25.0
## Render layer of the light columns over objectives, which the thermal camera skips.
const BEACON_LAYER: int = 2
## Dust, sparks and a hot crater where a shell lands.
const BURST: PackedScene = preload("res://weapons/shell_burst.tscn")
## Parts of the drone that rest while the player is up here.
const DRONE_PARTS: Array[String] = ["Targeting", "Camera/Gun", "BulletTime", "Missiles", "Bombs"]

## True to start every mission up here. The menu button sets it, and so does
## switching during a mission, so a restart keeps the last choice.
static var preferred: bool = false

## True while the player is at the cannons.
var on: bool = false
## Middle of the circle that the player has asked for, at ground level.
var centre: Vector3 = Vector3.ZERO
## Middle of the circle being flown; it follows centre.
var orbit: Vector3 = Vector3.ZERO
## Place on the circle, in radians.
var angle: float = 0.0
## What the crosshair rests on, in world space.
var spot: Vector3 = Vector3.ZERO
## Index into GUNS of the cannon in use.
var gun: int = 1
## Shots left in each cannon, in the order of GUNS.
var loaded: Array[int] = []
## Seconds until each cannon is reloaded; 0 when it is not reloading.
var reload_left: Array[float] = [0.0, 0.0, 0.0]
## Seconds until the cannon in use may fire again.
var cooldown: float = 0.0
## Camera shake, 1 right after a big shot and fading to 0.
var shake: float = 0.0
## Seconds until the next look at the enemies.
var scan_left: float = 0.0
## Enemies in sight at the last look; the HUD puts a box around each.
var seen: Array[Node3D] = []
## Enemies drawn as hot, to undo when leaving.
var heated: Array[Node3D] = []
## What makes them show as hot: ui/thermal.gdshader turns this green into white.
var hot: StandardMaterial3D = StandardMaterial3D.new()
## The thermal camera's surroundings: no fog, no glow, a cold sky.
var night: Environment = Environment.new()

## The player this station belongs to.
@onready var player: Player = owner
## The drone's camera settings, restored when leaving.
@onready var drone_near: float = player.get_node("Camera").near
@onready var drone_mask: int = player.get_node("Camera").cull_mask


func _ready() -> void:
	# entry: one cannon.
	for entry in GUNS:
		loaded.append(entry["clip"])
	hot.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hot.albedo_color = Color(0.0, 1.0, 0.0)
	night.background_mode = Environment.BG_COLOR
	night.background_color = Color(0.03, 0.03, 0.03)
	night.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	night.ambient_light_color = Color.WHITE
	night.ambient_light_energy = 0.7
	Events.player_blast.connect(_on_blast)
	# enemy: the enemy just destroyed.
	Events.enemy_killed.connect(func(enemy: Node3D) -> void:
		if on:
			_startle(enemy.global_position, STARTLE_KILL))


## Tells the HUD and the sound that it is over when the mission is closed.
func _exit_tree() -> void:
	if on:
		on = false
		Events.gunship_changed.emit(false)


## Changes between the drone and the gunship. value: true for the gunship.
func switch(value: bool) -> void:
	if value == on:
		return
	if value:
		_enter()
	else:
		_leave()
	# path: one part of the drone.
	for path in DRONE_PARTS:
		player.get_node(path).process_mode = Node.PROCESS_MODE_DISABLED if on else Node.PROCESS_MODE_INHERIT
	player.get_node("Camera/Gun").visible = not on
	player.velocity = Vector3.ZERO
	player.camera.rotation = Vector3.ZERO
	Events.gunship_changed.emit(on)


func _enter() -> void:
	on = true
	# Time must not stay slowed, and nothing may stay locked, while those parts rest.
	_set_cold(1.0)
	(player.get_node("BulletTime") as BulletTime)._set_active(false)
	(player.get_node("Targeting") as Targeting)._set_target(null)
	# ahead: level direction the drone was looking in.
	var ahead: Vector3 = Vector3.FORWARD.rotated(Vector3.UP, player.yaw)
	centre = player.global_position * Vector3(1, 0, 1) + ahead * 40.0
	orbit = centre
	spot = centre
	# Start behind the drone, so the player keeps looking the same way.
	angle = atan2(-ahead.z, -ahead.x)
	player.global_position = _place()
	player.camera.environment = night
	# Wide depth ranges flicker at this distance; nothing up here is nearer than this.
	player.camera.near = 2.0
	player.camera.cull_mask = drone_mask & ~BEACON_LAYER
	player.camera.fov = GUNS[gun]["fov"]
	shake = 0.0
	scan_left = 0.0


func _leave() -> void:
	on = false
	_set_cold(0.0)
	# enemy: one drawn as hot. Untyped, because it may have been freed.
	for enemy: Variant in heated:
		if is_instance_valid(enemy):
			_paint(enemy, null)
	heated.clear()
	seen.clear()
	# above: straight over the middle of the circle, clear of every building.
	var above: Vector3 = centre + Vector3.UP * ALTITUDE
	# ground: the first thing below that, or empty.
	var ground: Dictionary = _ray(above, centre + Vector3.DOWN * 50.0)
	player.global_position = (ground["position"] if ground else centre) + Vector3.UP * RETURN_HEIGHT
	player.pitch = 0.0
	player.bank = 0.0
	player.camera.environment = null
	player.camera.near = drone_near
	player.camera.cull_mask = drone_mask
	player.camera.fov = player.base_fov


## Dims the battlefield's lamps for the thermal camera. amount: 1 for cold, 0 for normal.
func _set_cold(amount: float) -> void:
	# boxes: draws every box of the battlefield.
	for boxes: MultiMeshInstance3D in get_tree().get_nodes_in_group("battlefield_boxes"):
		(boxes.multimesh.mesh.surface_get_material(0) as ShaderMaterial).set_shader_parameter("cold", amount)


## Flies the circle, aims and fires. player.gd calls it instead of flying the drone.
## look: radians to turn, x right and y up. stick: movement, x right and z back.
## boosting: true while boost is held. delta: seconds since the last physics step.
func fly(look: Vector2, stick: Vector3, boosting: bool, delta: float) -> void:
	# push: how far the circle moves this step, seen from the player's view.
	var push: Vector3 = Vector3(stick.x, 0.0, stick.z).limit_length().rotated(Vector3.UP, player.yaw) \
		* (player.boost_speed if boosting else player.cruise_speed) * delta
	centre += push
	spot += push
	angle += ORBIT_RATE * delta
	orbit = orbit.lerp(centre, 1.0 - exp(-FOLLOW * delta))
	# place: where the aircraft is now.
	var place: Vector3 = _place()
	player.velocity = (place - player.global_position) / delta
	player.global_position = place
	_aim(look)
	shake = move_toward(shake, 0.0, delta * 2.5)
	# jolt: size of the shake in radians; a zoomed picture needs less.
	var jolt: float = shake * shake * player.camera.fov * 0.0006
	player.camera.rotation = Vector3(randf_range(-jolt, jolt), randf_range(-jolt, jolt), 0.0)
	player.camera.fov = lerpf(player.camera.fov, GUNS[gun]["fov"], 1.0 - exp(-12.0 * delta))
	scan_left -= delta
	if scan_left <= 0.0:
		scan_left = SCAN_INTERVAL
		_scan()
	_work_guns(delta)


## Where the aircraft is on its circle, in world space.
func _place() -> Vector3:
	return orbit + Vector3(cos(angle) * RADIUS, ALTITUDE, sin(angle) * RADIUS)


## Turns the camera and finds the new spot under the crosshair. look: see fly().
func _aim(look: Vector2) -> void:
	# ahead: direction to the spot, before turning.
	var ahead: Vector3 = player.global_position.direction_to(spot)
	# turn: radians to turn; less when zoomed in, so the picture moves at one speed.
	var turn: Vector2 = look * LOOK_GAIN * tan(deg_to_rad(player.camera.fov) * 0.5) / tan(deg_to_rad(player.base_fov) * 0.5)
	# rise: camera angle above level, in radians.
	var rise: float = asin(clampf(ahead.y, -1.0, 1.0))
	player.pitch = clampf(rise + turn.y, MIN_PITCH, MAX_PITCH)
	# Looking down steeply, the same turn moves the picture less, so it is made larger.
	player.yaw = wrapf(atan2(-ahead.x, -ahead.z) - turn.x / cos(player.pitch), -PI, PI)
	player.basis = Basis.from_euler(Vector3(player.pitch, player.yaw, 0.0))
	# end: a point far along the new view.
	var end: Vector3 = player.global_position - player.basis.z * SIGHT
	# hit: the ground or roof under the crosshair, or empty.
	var hit: Dictionary = _ray(player.global_position, end)
	spot = hit["position"] if hit else player.global_position - player.basis.z * (ALTITUDE / -sin(player.pitch))
	# away: level way from the middle of the circle to the spot.
	var away: Vector3 = (spot - centre) * Vector3(1, 0, 1)
	centre += away - away.limit_length(LEASH)


## from, to: ends of a line in world space. Returns what the world has on it, or empty.
func _ray(from: Vector3, to: Vector3) -> Dictionary:
	return player.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, 1))


## Finds the enemies in sight, and shows new ones as hot.
func _scan() -> void:
	seen.clear()
	# enemy: one enemy in the mission.
	for enemy: Node3D in get_tree().get_nodes_in_group("enemies"):
		if enemy not in heated:
			heated.append(enemy)
			_paint(enemy, hot)
		if player.camera.is_position_in_frustum(enemy.global_position) \
				and _ray(player.global_position, Targeting.aim_point(enemy)).is_empty():
			seen.append(enemy)
	heated = heated.filter(is_instance_valid)


## enemy: whose model to change. material: what to draw it with, or null for its own.
func _paint(enemy: Node3D, material: Material) -> void:
	# part: one mesh of the model.
	for part: MeshInstance3D in enemy.find_children("*", "MeshInstance3D", true, false):
		part.material_override = material


## Chooses, reloads and fires the cannons. delta: seconds since the last physics step.
func _work_guns(delta: float) -> void:
	# As in gun.gd, going one step below zero keeps the rate of fire exact.
	cooldown = maxf(cooldown - delta, -delta)
	# i: index of a cannon.
	for i in GUNS.size():
		if reload_left[i] > 0.0:
			reload_left[i] = maxf(reload_left[i] - delta, 0.0)
			if reload_left[i] == 0.0:
				loaded[i] = GUNS[i]["clip"]
				Events.gunship_loaded.emit(i)
		if Input.is_action_just_pressed("gun_%d" % (i + 1)):
			gun = i
	if Input.is_action_just_pressed("next_target"):
		gun = (gun + 1) % GUNS.size()
	if not player.active or reload_left[gun] > 0.0:
		return
	if Input.is_action_pressed("fire") and cooldown <= 0.0:
		_fire()
	if loaded[gun] == 0 or (Input.is_action_just_pressed("reload") and loaded[gun] < GUNS[gun]["clip"]):
		reload_left[gun] = GUNS[gun]["reload"]


func _fire() -> void:
	# cannon: the entry of GUNS in use.
	var cannon: Dictionary = GUNS[gun]
	cooldown += cannon["interval"]
	loaded[gun] -= 1
	# from: where the shell starts.
	var from: Vector3 = player.global_position + player.basis * MUZZLE
	# aim: direction of the shell, with the cannon's error added.
	var aim: Vector3 = from.direction_to(_target_point(from, cannon["speed"]))
	aim = aim.rotated(player.basis.x.rotated(aim, randf() * TAU).normalized(), deg_to_rad(cannon["spread"]) * sqrt(randf()))
	Projectile.launch(cannon["shell"], player, from, aim * cannon["speed"], null)
	shake = maxf(shake, cannon["kick"])
	Events.gunship_fired.emit(gun)


## Where to aim: ahead of an enemy near the crosshair, or at the spot under it.
## from: where the shell starts. speed: of the shell, in metres per second.
func _target_point(from: Vector3, speed: float) -> Vector3:
	# best: the enemy nearest the crosshair. best_angle: how far off it is, in radians.
	var best: Node3D = null
	var best_angle: float = deg_to_rad(player.camera.fov) * ASSIST
	# enemy: one enemy in sight. Untyped, because it may have been freed since the last look.
	for enemy: Variant in seen:
		if not is_instance_valid(enemy) or not enemy.is_in_group("enemies"):
			continue
		# off: radians between the crosshair and this enemy.
		var off: float = (-player.basis.z).angle_to(Targeting.aim_point(enemy) - player.global_position)
		if off < best_angle:
			best = enemy
			best_angle = off
	return Targeting.lead_point(best, from, speed) if best else spot


## Makes a shell's explosion heavier. at: its middle. radius: its size in metres.
func _on_blast(at: Vector3, radius: float) -> void:
	if not on:
		return
	# burst: dust, sparks and the crater. top_level makes its place a world position.
	var burst: Node3D = BURST.instantiate()
	burst.top_level = true
	burst.position = at
	burst.scale = Vector3.ONE * radius / 7.0
	player.get_parent().add_child(burst)
	_startle(at, radius * STARTLE)


## Sends enemies running. at: what frightens them. reach: how near they must be, in metres.
func _startle(at: Vector3, reach: float) -> void:
	# enemy: one enemy in the mission.
	for enemy: Node3D in get_tree().get_nodes_in_group("enemies"):
		if enemy is Enemy and enemy.global_position.distance_to(at) < reach:
			enemy.alarm()


## True when the crosshair or the middle of the circle is over a place.
## at: the place, in world space. radius: how near it has to be, in metres.
func is_over(at: Vector3, radius: float) -> bool:
	# level: ignores height, since the gunship is always far above.
	var level: Vector3 = Vector3(1, 0, 1)
	return (centre * level).distance_to(at * level) <= radius or (spot * level).distance_to(at * level) <= radius
