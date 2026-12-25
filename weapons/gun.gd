class_name Gun
extends Node3D
## Automatic gun on its own mount under the drone. With a lock it turns by itself
## to follow the enemy, whichever way the drone flies or looks; the player only
## pulls the trigger. Without a lock it points at the crosshair.

## Rounds per second.
@export var fire_rate: float = 10.0
## Rounds in a full magazine.
@export var magazine_size: int = 40
## Seconds a reload takes.
@export var reload_time: float = 1.4
## Speed of a round in metres per second.
@export var round_speed: float = 320.0
## Turning speed of the mount in radians per second.
@export var turn_speed: float = 3.5
## Largest error in degrees of a round fired on lock alone. Near targets are hit nearly always, far ones less.
@export var lock_spread: float = 2.0
## The same when the pilot also keeps the target near the crosshair.
@export var aimed_spread: float = 0.4
## Degrees from the crosshair within which aimed_spread applies.
@export var aimed_angle: float = 10.0

## Physics layers the crosshair rests on: world (1) and enemies (4).
const HIT_MASK: int = 1 | 4
## What it fires.
const ROUND: PackedScene = preload("res://weapons/round.tscn")
## Largest angle in radians still to turn at which it may fire.
const FIRE_TOLERANCE: float = 0.12
## Nearest and furthest distance in metres at which rounds cross the crosshair without a lock.
const MIN_REACH: float = 8.0
const MAX_REACH: float = 400.0

## Rounds left.
var ammo: int = magazine_size
## Seconds until the next round may fire.
var cooldown: float = 0.0
## Seconds left in the current reload; 0 when not reloading.
var reload_left: float = 0.0
## Where the barrel points: a direction of length 1 in world space, so the drone's turning does not move it.
var aim: Vector3 = Vector3.FORWARD
## True once the barrel has reached the current target; it then follows without lag.
var settled: bool = true
## The target at the last step, or null, to notice a change.
var last_target: Node3D = null

## Where rounds start.
@onready var muzzle: Marker3D = $Muzzle
## Flash of light while firing.
@onready var muzzle_light: OmniLight3D = $Muzzle/Light
## The drone carrying this gun.
@onready var player: Player = owner
## Chooses the target.
@onready var targeting: Targeting = player.get_node("Targeting")
## The gun's resting place, for recoil.
@onready var rest_position: Vector3 = position


func _ready() -> void:
	ammo = magazine_size
	# _title: the mission's name, not needed here.
	Events.mission_started.connect(func(_title: String) -> void: _report_ammo())


## delta: seconds of game time since the last physics step.
func _physics_process(delta: float) -> void:
	# Going up to one step below zero carries the remainder over, or 10 rounds a second would become 8.6.
	cooldown = maxf(cooldown - delta, -delta)
	muzzle_light.visible = cooldown > 0.5 / fire_rate
	position = position.lerp(rest_position, 1.0 - exp(-14.0 * delta))
	# target: the locked enemy, or null.
	var target: Node3D = targeting.locked()
	# Aiming keeps real speed in bullet time.
	# off: radians still to turn.
	var off: float = _track(target, delta / Engine.time_scale)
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
	elif Input.is_action_pressed("fire") and cooldown <= 0.0 and off < FIRE_TOLERANCE:
		_fire(target)


## Turns the barrel towards the target or the crosshair. Returns the radians still to turn.
## target: the locked enemy, or null. delta: real seconds since the last physics step.
func _track(target: Node3D, delta: float) -> float:
	if not is_same(target, last_target):
		last_target = target
		settled = false
	# goal: the direction to point in.
	var goal: Vector3 = global_position.direction_to(
		Targeting.lead_point(target, global_position, round_speed) if target else _crosshair_point())
	aim = goal if settled else Projectile.turn(aim, goal, turn_speed * delta)
	# off: radians still to turn.
	var off: float = aim.angle_to(goal)
	settled = settled or off < 0.01
	# view: the camera's axes; its up keeps the gun upright in the picture.
	var view: Basis = player.camera.global_basis
	global_basis = Basis.looking_at(aim, view.z if absf(aim.dot(view.y)) > 0.99 else view.y)
	return off


## What the crosshair rests on, in world space.
func _crosshair_point() -> Vector3:
	# start, ahead: the pilot's eye and where it looks.
	var start: Vector3 = player.camera.global_position
	var ahead: Vector3 = -player.camera.global_basis.z
	# hit: the first thing under the crosshair, or empty.
	var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(
		PhysicsRayQueryParameters3D.create(start, start + ahead * MAX_REACH, HIT_MASK))
	return start + ahead * (maxf(start.distance_to(hit["position"]), MIN_REACH) if hit else MAX_REACH)


## Fires one round along the barrel. target: the locked enemy, or null.
func _fire(target: Node3D) -> void:
	cooldown += 1.0 / fire_rate
	ammo -= 1
	# direction: the barrel's, plus the mount's error when it aims by itself.
	var direction: Vector3 = aim
	if target:
		# view_angle: radians between the crosshair and the target.
		var view_angle: float = (-player.camera.global_basis.z).angle_to(
			Targeting.aim_point(target) - player.camera.global_position)
		# spread: largest error in degrees for this round.
		var spread: float = aimed_spread if view_angle < deg_to_rad(aimed_angle) else lock_spread
		direction = aim.rotated(global_basis.x.rotated(aim, randf() * TAU), deg_to_rad(spread) * sqrt(randf()))
	Projectile.launch(ROUND, player, muzzle.global_position, direction * round_speed, null)
	position.z += 0.05
	_report_ammo()
	Events.player_fired.emit()


func _report_ammo() -> void:
	Events.ammo_changed.emit(ammo, magazine_size, reload_left > 0.0)
