class_name Launcher
extends Node3D
## Fires missiles or drops bombs, one per press. They come back one at a time,
## so there is nothing to pick up. player.tscn has one launcher for each kind.

## The name in signals and on the HUD: &"missile" or &"bomb".
@export var kind: StringName = &"missile"
## Input action that fires.
@export var action: StringName = &"missile"
## What it fires.
@export var projectile: PackedScene
## Most it can carry.
@export var capacity: int = 4
## Seconds until one more is ready, while not full.
@export var refill_time: float = 7.0
## Shortest time in seconds between two launches.
@export var interval: float = 0.35
## Launch speed in metres per second.
@export var launch_speed: float = 30.0
## True to let it fall with the drone's own speed, false to fire where the pilot looks.
@export var drops: bool = false

## Steps in the bomb sight's prediction, and the seconds each covers.
const SIGHT_STEPS: int = 40
const SIGHT_STEP: float = 0.1

## Number ready to fire.
var left: int = 0
## Seconds since the last one came back.
var refill: float = 0.0
## Seconds until the next launch is possible.
var cooldown: float = 0.0
## Downward acceleration of what it drops, for the bomb sight.
var fall: float = 0.0

## The drone carrying it.
@onready var player: Player = owner
## Chooses what missiles follow.
@onready var targeting: Targeting = player.get_node("Targeting")


func _ready() -> void:
	left = capacity
	if drops:
		add_to_group("bomb_sights")
		# sample: a bomb made only to read its gravity.
		var sample: Projectile = projectile.instantiate()
		fall = sample.gravity
		sample.free()
	# _title: the mission's name, not needed here.
	Events.mission_started.connect(func(_title: String) -> void: _report())


## delta: seconds of game time since the last physics step.
func _physics_process(delta: float) -> void:
	cooldown = maxf(cooldown - delta, 0.0)
	if left < capacity:
		refill += delta
		if refill >= refill_time:
			refill = 0.0
			left += 1
			_report()
	if player.active and left > 0 and cooldown == 0.0 and Input.is_action_just_pressed(action):
		_launch()


func _launch() -> void:
	left -= 1
	cooldown = interval
	Projectile.launch(projectile, player, global_position, _start_velocity(),
		null if drops else targeting.locked())
	Events.ordnance_fired.emit(kind)
	_report()


## Metres per second at launch, in world space.
func _start_velocity() -> Vector3:
	if drops:
		return player.velocity + Vector3.DOWN * launch_speed
	# ahead: where the pilot looks.
	var ahead: Vector3 = -player.camera.global_basis.z
	# The drone's own forward speed is added, or it would fly into its own missile.
	return ahead * (launch_speed + maxf(player.velocity.dot(ahead), 0.0))


## Where a bomb dropped now would land, in world space, or Vector3.INF if nowhere near.
## The HUD draws it, and calls it only while there is a bomb to drop.
func impact_point() -> Vector3:
	# at, speed: position and velocity of the imagined bomb.
	var at: Vector3 = global_position
	var speed: Vector3 = _start_velocity()
	# _step: step counter, unused.
	for _step in SIGHT_STEPS:
		speed.y -= fall * SIGHT_STEP
		# next: where it is one step later.
		var next: Vector3 = at + speed * SIGHT_STEP
		# hit: the ground or building in between, or empty.
		var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(
			PhysicsRayQueryParameters3D.create(at, next, 1))
		if hit:
			return hit["position"]
		at = next
	return Vector3.INF


func _report() -> void:
	Events.ordnance_changed.emit(kind, left, capacity)
