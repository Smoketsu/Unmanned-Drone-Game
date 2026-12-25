class_name Targeting
extends Node
## Picks the enemy that the gun and the missiles lock on to. It needs no button:
## the lock goes to the enemy nearest the crosshair, in any direction, and stays
## until that enemy dies or gets away. Looking straight at another enemy, or
## pressing next_target, moves it.

## Furthest lock in metres on a clean radio link.
@export var lock_range: float = 130.0
## Share of lock_range that full jamming takes away.
@export var jam_loss: float = 0.6
## Seconds a target may stay behind cover before the lock drops.
@export var lose_time: float = 0.8
## Degrees from the crosshair within which an enemy counts as looked at.
@export var look_angle: float = 4.0
## Seconds an enemy must be looked at to take the lock.
@export var look_time: float = 0.25

## Seconds between two searches. Each enemy in range costs a ray, so not every step.
const SEARCH_INTERVAL: float = 0.1

## The locked enemy, or null. It can be freed at any time, so read it through locked().
var target: Node3D = null
## Seconds until the next search.
var search_left: float = 0.0
## Seconds the target has been out of sight.
var hidden_time: float = 0.0
## The enemy under the crosshair at the last search, or null.
var looked_at: Node3D = null
## Seconds looked_at has been under the crosshair.
var looked_time: float = 0.0
## The enemy under the crosshair when next_target was pressed. Looking at it does
## not take the lock back until the crosshair has left it.
var passed_over: Node3D = null

## The drone carrying the weapons.
@onready var player: Player = owner


## The locked enemy, or null when there is none or it has just died.
func locked() -> Node3D:
	return target if _is_alive(target) else null


## The middle of an enemy, in world space. Origins are at the feet, so use its hitbox.
## enemy: the enemy to aim at.
static func aim_point(enemy: Node3D) -> Vector3:
	# shape: the enemy's hitbox, or null for one built differently.
	var shape: Node3D = enemy.get_node_or_null("Shape")
	return shape.global_position if shape else enemy.global_position


## Where to aim so that a shot meets a moving enemy, in world space.
## enemy: the enemy to hit. from: where the shot starts. speed: of the shot, in metres per second.
static func lead_point(enemy: Node3D, from: Vector3, speed: float) -> Vector3:
	# at: the enemy's middle now.
	var at: Vector3 = aim_point(enemy)
	if enemy is not CharacterBody3D:
		return at
	# meeting: the best guess of where the two meet; each pass corrects the flight time.
	var meeting: Vector3 = at
	# _pass: pass counter, unused.
	for _pass in 2:
		meeting = at + enemy.velocity * (from.distance_to(meeting) / speed)
	return meeting


## delta: seconds of game time since the last physics step.
func _physics_process(delta: float) -> void:
	if not player.active:
		_set_target(null)
		return
	# Picking targets is aiming, so it keeps real speed in bullet time.
	search_left -= delta / Engine.time_scale
	# next: true when the player asks for another target.
	var next: bool = Input.is_action_just_pressed("next_target")
	if search_left > 0.0 and not next and (target == null or _is_alive(target)):
		return
	# elapsed: real seconds since the last search.
	var elapsed: float = SEARCH_INTERVAL - maxf(search_left, 0.0)
	search_left = SEARCH_INTERVAL
	_search(elapsed, next)


## Looks at every enemy in range and decides who has the lock.
## elapsed: real seconds since the last search. next: true to move on to another target.
func _search(elapsed: float, next: bool) -> void:
	# reach: lock range right now.
	var reach: float = lock_range * (1.0 - jam_loss * player.jamming)
	# seen: enemies that could be locked.
	var seen: Array[Node3D] = []
	# enemy: one enemy in the mission.
	for enemy: Node3D in get_tree().get_nodes_in_group("enemies"):
		if player.global_position.distance_to(enemy.global_position) < reach and _is_clear(enemy):
			seen.append(enemy)

	# best: the easiest one to lock. best_score: its score, lower is better.
	var best: Node3D = null
	var best_score: float = INF
	# centred: the one nearest the crosshair. centred_angle: how far off it is, in radians.
	var centred: Node3D = null
	var centred_angle: float = deg_to_rad(look_angle)
	for enemy in seen:
		# angle: radians between the crosshair and this enemy.
		var angle: float = _angle_to(enemy)
		# score: mostly the angle; distance only decides between neighbours.
		var score: float = angle + player.global_position.distance_to(enemy.global_position) / lock_range
		if score < best_score:
			best = enemy
			best_score = score
		if angle < centred_angle:
			centred = enemy
			centred_angle = angle

	looked_time = looked_time + elapsed if is_same(centred, looked_at) else 0.0
	looked_at = centred
	if not is_same(centred, passed_over):
		passed_over = null

	if not _is_alive(target):
		_set_target(best)
	elif next and not seen.is_empty():
		passed_over = centred
		_set_target(_next_right(seen))
	elif centred and centred != target and centred != passed_over and looked_time >= look_time \
			and _angle_to(target) > centred_angle + deg_to_rad(look_angle):
		_set_target(centred)
	elif target in seen:
		hidden_time = 0.0
	else:
		hidden_time += elapsed
		if hidden_time > lose_time:
			_set_target(best)


## The next enemy to the right of the target, going all the way round.
## seen: the enemies to choose from; at least one.
func _next_right(seen: Array[Node3D]) -> Node3D:
	# from: direction of the current target.
	var from: float = _bearing(target)
	# others: everyone else, or the target itself when it is alone.
	var others: Array[Node3D] = seen.filter(func(enemy: Node3D) -> bool: return enemy != target)
	if others.is_empty():
		return target
	# a, b: two enemies to put in order, by how far to the right of the target they are.
	others.sort_custom(func(a: Node3D, b: Node3D) -> bool:
		return fposmod(_bearing(a) - from, TAU) < fposmod(_bearing(b) - from, TAU))
	return others[0]


## Direction of an enemy in the view, in radians: 0 is ahead, more is to the right.
## enemy: the enemy to find.
func _bearing(enemy: Node3D) -> float:
	# local: the enemy seen from the camera.
	var local: Vector3 = player.camera.to_local(aim_point(enemy))
	return atan2(local.x, -local.z)


## Radians between the crosshair and an enemy. enemy: the enemy to measure.
func _angle_to(enemy: Node3D) -> float:
	return (-player.camera.global_basis.z).angle_to(aim_point(enemy) - player.camera.global_position)


## True when nothing solid is between the drone and an enemy. enemy: the enemy to check.
func _is_clear(enemy: Node3D) -> bool:
	return player.get_world_3d().direct_space_state.intersect_ray(
		PhysicsRayQueryParameters3D.create(player.camera.global_position, aim_point(enemy), 1)).is_empty()


## True while an enemy exists and has not been destroyed; the dead leave the group.
## enemy: the enemy to check. Untyped, because a freed one cannot be passed as a Node3D.
func _is_alive(enemy: Variant) -> bool:
	return is_instance_valid(enemy) and enemy.is_in_group("enemies")


## enemy: the new target, or null.
func _set_target(enemy: Node3D) -> void:
	hidden_time = 0.0
	if is_same(enemy, target):
		return
	target = enemy
	Events.target_locked.emit(enemy)
