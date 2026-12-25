class_name Gun
extends Node3D
## Automatic gun on the drone's camera. Rounds land instantly, and a round that
## only just misses an enemy still counts, because both sides move fast.

## Hit points removed per round.
@export var damage: float = 10.0
## Rounds per second.
@export var fire_rate: float = 10.0
## Rounds in a full magazine.
@export var magazine_size: int = 40
## Seconds a reload takes.
@export var reload_time: float = 1.4
## Reach in metres.
@export var max_range: float = 400.0
## How near a miss may pass an enemy and still hit, in metres.
@export var assist_radius: float = 0.8

## Physics layers a round stops at: world (1) and enemies (4).
const HIT_MASK: int = 1 | 4
## Physics layer of enemies alone, for the near-miss check.
const ENEMY_MASK: int = 4
## Seconds a tracer and an impact flash stay visible.
const EFFECT_TIME: float = 0.07

## Rounds left.
var ammo: int = magazine_size
## Seconds until the next round may fire.
var cooldown: float = 0.0
## Seconds left in the current reload; 0 when not reloading.
var reload_left: float = 0.0
## Set while a round lands, when an enemy reports that it died.
var round_killed: bool = false
## Glowing material shared by tracers and impact flashes.
var glow: StandardMaterial3D = StandardMaterial3D.new()
## One-metre bar, stretched to each tracer's length.
var tracer_mesh: BoxMesh = BoxMesh.new()
## Impact flash shape.
var impact_mesh: SphereMesh = SphereMesh.new()

## Where tracers start.
@onready var muzzle: Marker3D = $Muzzle
## Flash of light while firing.
@onready var muzzle_light: OmniLight3D = $Muzzle/Light
## The drone carrying this gun.
@onready var player: Player = owner
## The gun's resting place, for recoil.
@onready var rest_position: Vector3 = position


func _ready() -> void:
	ammo = magazine_size
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.albedo_color = Color(0.4, 1.0, 1.0)
	tracer_mesh.size = Vector3(0.04, 0.04, 1.0)
	tracer_mesh.material = glow
	impact_mesh.radius = 0.25
	impact_mesh.height = 0.5
	impact_mesh.radial_segments = 8
	impact_mesh.rings = 4
	impact_mesh.material = glow
	Events.mission_started.connect(func(_title: String) -> void: _report_ammo())
	Events.enemy_killed.connect(func(_enemy: Node3D) -> void: round_killed = true)


## delta: seconds since the last physics step.
func _physics_process(delta: float) -> void:
	# Going up to one step below zero carries the remainder over, or 10 rounds a second would become 8.6.
	cooldown = maxf(cooldown - delta, -delta)
	muzzle_light.visible = cooldown > 0.5 / fire_rate
	position = position.lerp(rest_position, 1.0 - exp(-14.0 * delta))
	if reload_left > 0.0:
		reload_left -= delta
		if reload_left <= 0.0:
			reload_left = 0.0
			ammo = magazine_size
			_report_ammo()
		return
	if not player.active:
		return
	if ammo == 0 or (Input.is_action_just_pressed("reload") and ammo < magazine_size):
		reload_left = reload_time
		_report_ammo()
	elif Input.is_action_pressed("fire") and cooldown <= 0.0:
		_fire()


## Fires one round straight ahead of the camera.
func _fire() -> void:
	cooldown += 1.0 / fire_rate
	ammo -= 1
	position.z += 0.05
	_report_ammo()
	Events.player_fired.emit()

	# view: the camera's transform; rounds go where the crosshair points.
	var view: Transform3D = player.camera.global_transform
	# start and end: the round's path in world space.
	var start: Vector3 = view.origin
	var end: Vector3 = start - view.basis.z * max_range
	# space: the physics world to search.
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	# hit: what the exact line of fire meets, or empty.
	var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(start, end, HIT_MASK))
	# target: the object struck, or null.
	var target: Object = null
	if hit:
		end = hit["position"]
		target = hit["collider"]
	if target == null or not target.has_method("take_damage"):
		# near: an enemy the round passed closely before reaching end, or empty.
		var near: Dictionary = _near_miss(space, start, end)
		if near:
			end = near["point"]
			target = instance_from_id(near["collider_id"])
	if target and target.has_method("take_damage"):
		round_killed = false
		target.take_damage(damage)
		Events.hit_confirmed.emit(round_killed)
	_show_tracer(muzzle.global_position, end)


## Sweeps a sphere along the round's path, looking only for enemies.
## space: physics world. start, end: the path in world space.
## Returns the contact (point, collider_id), or an empty dictionary.
func _near_miss(space: PhysicsDirectSpaceState3D, start: Vector3, end: Vector3) -> Dictionary:
	# ball: the swept sphere.
	var ball: SphereShape3D = SphereShape3D.new()
	ball.radius = assist_radius
	# query: the sweep's settings.
	var query: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	query.shape = ball
	query.collision_mask = ENEMY_MASK
	query.transform.origin = start
	query.motion = end - start
	# reach: fractions of the path that are clear, and where contact begins.
	var reach: PackedFloat32Array = space.cast_motion(query)
	if reach[1] >= 1.0:
		return {}
	query.transform.origin = start + query.motion * reach[1]
	query.motion = Vector3.ZERO
	return space.get_rest_info(query)


## from, to: the tracer's ends in world space.
func _show_tracer(from: Vector3, to: Vector3) -> void:
	# length: tracer length in metres; too short to aim below a few centimetres.
	var length: float = from.distance_to(to)
	if length < 0.1:
		return
	# direction: the way the tracer points.
	var direction: Vector3 = (to - from) / length
	# gap: metres left empty at the near end, so a fast drone never flies through its own tracer.
	var gap: float = minf(1.0 + player.velocity.length() * EFFECT_TIME * 1.5, length * 0.5)
	from += direction * gap
	length -= gap
	# tracer: the streak of light. It lives in the mission, so it does not follow the gun.
	var tracer: MeshInstance3D = _add_effect(tracer_mesh, (from + to) / 2.0)
	tracer.look_at(to, Vector3.RIGHT if absf(direction.y) > 0.99 else Vector3.UP)
	tracer.scale.z = length
	_add_effect(impact_mesh, to)


## Adds a glowing mesh that removes itself after EFFECT_TIME.
## mesh: what to show. at: its world position. Returns the new node.
func _add_effect(mesh: Mesh, at: Vector3) -> MeshInstance3D:
	# effect: the temporary node.
	var effect: MeshInstance3D = MeshInstance3D.new()
	effect.mesh = mesh
	effect.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	player.get_parent().add_child(effect)
	effect.global_position = at
	effect.create_tween().tween_callback(effect.queue_free).set_delay(EFFECT_TIME)
	return effect


func _report_ammo() -> void:
	Events.ammo_changed.emit(ammo, magazine_size, reload_left > 0.0)
