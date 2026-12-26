class_name Enemy
extends CharacterBody3D
## Shared by every enemy: health, spotting the player, aiming and firing bursts.
## Subclasses override _move() to walk, fly or turn, and _die() to fall differently.

## Sent once, when health reaches zero.
signal died

## Seconds between two looks for the player. Looking costs a ray, so not every step.
const LOOK_INTERVAL: float = 0.2
## Seconds an enemy keeps hunting after it last saw the player.
const ALERT_TIME: float = 6.0
## Largest angle in radians between the facing and the player that still allows firing.
const AIM_TOLERANCE: float = 0.15
## How many times further than normal an anti-air weapon reaches when the player is in the gunship.
const ANTI_AIR_REACH: float = 3.0
## Explosion shown when a machine is destroyed or a rocket goes off.
const BLAST_SCENE: PackedScene = preload("res://enemies/blast.tscn")

## Hit points when undamaged.
@export var max_health: float = 40.0
## Distance in metres at which the player is noticed.
@export var sight_range: float = 90.0
## Distance in metres within which it opens fire.
@export var fire_range: float = 70.0
## Turning speed in radians per second.
@export var turn_speed: float = 4.0

@export_group("Weapon")
## Hull points one round removes. 0 means unarmed.
@export var damage: float = 3.0
## Speed of a round in metres per second. Slower rounds are easier to dodge.
@export var shot_speed: float = 110.0
## Rounds in one burst.
@export var burst_size: int = 4
## Seconds between rounds inside a burst.
@export var burst_interval: float = 0.12
## Seconds between bursts, on average.
@export var burst_pause: float = 1.6
## Seconds of taking aim before each burst: the player's warning.
@export var windup: float = 0.4
## Largest aiming error in degrees.
@export var spread_degrees: float = 2.0
## Homing turn rate in radians per second. 0 means the rounds fly straight.
@export var homing: float = 0.0
## Explosion radius in metres. 0 means only a direct hit does damage.
@export var blast_radius: float = 0.0
## True for weapons that can also reach the gunship. Everyone else can only run from it.
@export var anti_air: bool = false
## Colour of the rounds.
@export var shot_color: Color = Color(1.0, 0.45, 0.15)
## Height of the muzzle and eyes above the origin, in metres.
@export var muzzle_height: float = 1.5
## Distance from the turning axis to the muzzle, in metres.
@export var muzzle_reach: float = 0.7
## Sideways distance from the middle to each barrel, in metres; rounds alternate
## between the two. 0 means one barrel.
@export var muzzle_side: float = 0.0

@export_group("Patrol")
## Places to visit in a loop, in world space. Empty means stand guard.
@export var patrol_points: PackedVector3Array = []

## Hit points left.
var health: float = 0.0
## The player's drone, or null until it is found.
var player: Node3D = null
## True while there is a clear line to the player within sight_range.
var sees_player: bool = false
## Where the player was last seen, in world space.
var last_seen: Vector3 = Vector3.ZERO
## Distance to the player in metres, measured at the last look.
var player_distance: float = INF
## Seconds left before giving up the hunt; above zero means alert.
var alert_left: float = 0.0
## Seconds until the next look. Starts random so a crowd does not look all at once.
var look_left: float = randf() * LOOK_INTERVAL
## Radians still to turn before facing the target.
var aim_error: float = PI
## Rounds left in the current burst; above zero also means it is taking aim.
var rounds_left: int = 0
## Seconds until the weapon may act again.
var cooldown: float = randf()
## Index in patrol_points of the place it is heading for.
var patrol_index: int = 0


func _ready() -> void:
	health = max_health


## amount: hit points to remove. Being hit also gives the player's position away.
func take_damage(amount: float) -> void:
	if health <= 0.0:
		return
	health -= amount
	if health > 0.0:
		alarm()
		return
	died.emit()
	Events.enemy_killed.emit(self)
	# group: one group to leave, so nothing counts, targets or is jammed by a dead enemy.
	for group in get_groups():
		remove_from_group(group)
	collision_layer = 0
	set_physics_process(false)
	_die()


## Makes it hunt the player as if it had just seen them, for instance after an explosion nearby.
func alarm() -> void:
	if is_instance_valid(player):
		last_seen = player.global_position
		alert_left = ALERT_TIME


## True while the player is in the gunship, far above.
func player_is_high() -> bool:
	return player is Player and player.gunship.on


## distance: sight_range or fire_range. Returns how far that is against the player right now.
func reach(distance: float) -> float:
	if not player_is_high():
		return distance
	return distance * ANTI_AIR_REACH if anti_air else 0.0


## delta: seconds since the last physics step.
func _physics_process(delta: float) -> void:
	look_left -= delta
	alert_left -= delta
	if look_left <= 0.0:
		look_left += LOOK_INTERVAL
		_look()
	_move(delta)
	if damage > 0.0:
		_shoot(delta)


func is_alert() -> bool:
	return alert_left > 0.0


## World position of the eyes.
func eye() -> Vector3:
	return global_position + Vector3.UP * muzzle_height


## Checks whether the player is in range and not behind something solid.
func _look() -> void:
	if not is_instance_valid(player):
		player = get_tree().get_first_node_in_group("player") as Node3D
		if player == null:
			sees_player = false
			return
	player_distance = global_position.distance_to(player.global_position)
	sees_player = player_distance < reach(sight_range) and is_clear(eye(), player.global_position)
	if sees_player:
		last_seen = player.global_position
		alert_left = ALERT_TIME


## True when nothing in the world layer lies between two points.
## from, to: the ends of the line, in world space.
func is_clear(from: Vector3, to: Vector3) -> bool:
	return get_world_3d().direct_space_state.intersect_ray(
		PhysicsRayQueryParameters3D.create(from, to, 1)).is_empty()


## Override: move and turn. _delta: seconds since the last physics step.
func _move(_delta: float) -> void:
	pass


## Override: what is left behind. The default is an explosion.
func _die() -> void:
	explode(get_parent(), global_position + Vector3.UP * muzzle_height * 0.5, 1.0)
	queue_free()


## Shows an explosion.
## parent: node to add it to. at: world position. size: 1 is about 3 metres across.
static func explode(parent: Node, at: Vector3, size: float) -> void:
	# blast: the particle burst; it frees itself when finished.
	var blast: Node3D = BLAST_SCENE.instantiate()
	# The sparks fly from where it enters the tree, so place it first. top_level
	# makes these world values.
	blast.top_level = true
	blast.position = at
	blast.scale = Vector3.ONE * size
	parent.add_child(blast)


## Turns a node about its vertical axis towards a world position and updates aim_error.
## node: this enemy, or a turret's head. target: world position to face.
## delta: seconds since the last physics step.
func turn_towards(node: Node3D, target: Vector3, delta: float) -> void:
	# local: the target seen from the node's parent, so rotated placements work.
	var local: Vector3 = node.get_parent_node_3d().to_local(target) - node.position
	# wanted: the rotation about Y that faces the target.
	var wanted: float = atan2(-local.x, -local.z)
	node.rotation.y = rotate_toward(node.rotation.y, wanted, turn_speed * delta)
	aim_error = absf(angle_difference(node.rotation.y, wanted))


## Override to add conditions, such as standing still.
func can_shoot() -> bool:
	return sees_player and player_distance < reach(fire_range) and aim_error < AIM_TOLERANCE


## Runs the weapon: take aim, fire the burst, pause.
## delta: seconds since the last physics step.
func _shoot(delta: float) -> void:
	cooldown -= delta
	if not can_shoot():
		rounds_left = 0
		return
	if cooldown > 0.0:
		return
	if rounds_left == 0:
		rounds_left = burst_size
		cooldown = windup
		return
	_fire_round()
	rounds_left -= 1
	cooldown = burst_interval if rounds_left > 0 else burst_pause * randf_range(0.7, 1.3)


## Fires one round at where the player will be when it arrives.
func _fire_round() -> void:
	# target: the player's position, led by its velocity over the flight time.
	var target: Vector3 = player.global_position
	if player is CharacterBody3D:
		target += player.velocity * (player_distance / shot_speed)
	# aim: direction of a perfect shot.
	var aim: Vector3 = eye().direction_to(target)
	# muzzle: where the round appears.
	var muzzle: Vector3 = eye() + aim * muzzle_reach \
		+ aim.cross(Vector3.UP).normalized() * muzzle_side * (1.0 if rounds_left % 2 == 0 else -1.0)
	# side: a random axis across the line of fire; turning about it gives the miss.
	var side: Vector3 = aim.cross(Vector3(randfn(0, 1), randfn(0, 1), randfn(0, 1))).normalized()
	if side.is_normalized():
		aim = aim.rotated(side, deg_to_rad(spread_degrees) * randf())
	EnemyShots.shared(player).add_shot(muzzle, aim * shot_speed, self)
	Events.enemy_fired.emit(self)


## The model shown in a ModelSlot: the finished one, or the slot with its stand-ins.
## slot: the ModelSlot to look in.
static func shown_model(slot: Node3D) -> Node3D:
	# last: the finished model is always added after the stand-ins.
	var last: Node = slot.get_child(-1)
	return slot if slot.get_child(0) == last or not slot.get_child(0).is_queued_for_deletion() else last
