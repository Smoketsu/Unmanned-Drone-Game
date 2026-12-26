class_name Objective
extends Node3D
## One step of a mission. The Mission runs its Objective children from top to
## bottom. EnemySpawn children appear when the step begins.

## DESTROY: kill every target spawned under this node.
## REACH: fly within radius of this node.
## HOLD: stay within radius for hold_seconds; progress pauses outside.
enum Kind { DESTROY, REACH, HOLD }

## What the player has to do.
@export var kind: Kind = Kind.DESTROY
## The order shown to the player. Counts and timers are added after it.
@export var text: String = ""
## Size of the zone in metres, for REACH and HOLD.
@export var radius: float = 15.0
## Seconds to stay in the zone, for HOLD.
@export var hold_seconds: float = 20.0
## Seconds allowed for this step; 0 means no limit.
@export var time_limit: float = 0.0
## End-screen sentence when the time runs out.
@export var timeout_reason: String = "Out of time."

## Seconds since this step began.
var elapsed: float = 0.0
## Seconds spent in the zone so far, for HOLD.
var held: float = 0.0
## Spawns that have not appeared yet, because of their delay.
var waiting: Array[EnemySpawn] = []
## Targets still alive.
var targets: Array[Node3D] = []
## Number of targets in this step.
var total: int = 0
## Marker on the zone, for REACH and HOLD; freed when the step ends.
var beacon: Beacon = null


## Begins the step.
func start() -> void:
	# child: each spawn under this step.
	for child in get_children():
		if child is EnemySpawn:
			waiting.append(child)
			if child.is_target:
				total += child.members.size()
	if kind != Kind.DESTROY:
		beacon = Beacon.new(150.0, radius)
		add_child(beacon)
	_spawn_due()


## Advances the step.
## delta: seconds since the last call. player: the drone, or null if it is gone.
## Returns true when the step is complete.
func advance(delta: float, player: Node3D) -> bool:
	elapsed += delta
	_spawn_due()
	# inside: true while the drone is in the zone.
	# A gunship counts by where it looks, not by where it is.
	var inside: bool = player != null and (player.is_near(global_position, radius) if player is Player
		else player.global_position.distance_to(global_position) <= radius)
	match kind:
		Kind.DESTROY:
			# Also drop targets that vanished without a died signal, or the step could never end.
			targets = targets.filter(is_instance_valid)
			return waiting.is_empty() and targets.is_empty()
		Kind.REACH:
			return inside
		_:
			if inside:
				held += delta
			return held >= hold_seconds


## Ends the step and removes its marker.
func finish() -> void:
	if beacon:
		beacon.queue_free()


func timed_out() -> bool:
	return time_limit > 0.0 and elapsed >= time_limit


## Returns the text for the HUD, with progress and time left.
func label() -> String:
	# line: the text built so far.
	var line: String = text
	if kind == Kind.DESTROY and total > 1:
		line += " (%d/%d)" % [total - targets.size() - _waiting_targets(), total]
	elif kind == Kind.HOLD:
		line += " (%d%%)" % int(100.0 * held / hold_seconds)
	if time_limit > 0.0:
		# left: whole seconds remaining.
		var left: int = ceili(maxf(time_limit - elapsed, 0.0))
		@warning_ignore("integer_division")
		line += " (%d:%02d)" % [left / 60, left % 60]
	return line


## Returns how many targets have not appeared yet.
func _waiting_targets() -> int:
	# sum: targets in spawns that are still waiting.
	var sum: int = 0
	# group: one waiting spawn.
	for group in waiting:
		if group.is_target:
			sum += group.members.size()
	return sum


## Places every spawn whose delay has passed.
func _spawn_due() -> void:
	# group: one waiting spawn. A copy is walked because the list shrinks.
	for group: EnemySpawn in waiting.duplicate():
		if elapsed < group.delay:
			continue
		waiting.erase(group)
		# enemy: each enemy the spawn placed.
		for enemy in group.spawn(get_parent()):
			if kind == Kind.DESTROY and group.is_target:
				_track(enemy)


## Counts an enemy as a target and marks it. enemy: the enemy just placed.
func _track(enemy: Node3D) -> void:
	targets.append(enemy)
	# mark: light over the target. A squad gets short ones.
	var mark: Beacon = Beacon.new(30.0 if total > 6 else 90.0, 0.0)
	enemy.add_child(mark)
	enemy.connect("died", func() -> void:
		targets.erase(enemy)
		mark.queue_free())
