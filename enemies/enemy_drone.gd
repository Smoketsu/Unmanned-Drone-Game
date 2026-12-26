extends Enemy
## Flying hunter: circles the player at gun range, and patrols or hovers when calm.

## Top speed in metres per second. Slower than the player, so it can be outrun.
@export var speed: float = 20.0
## How fast it changes velocity, in metres per second squared.
@export var acceleration: float = 25.0
## Distance in metres it keeps from the player.
@export var standoff: float = 22.0
## Closest it lets another enemy drone come, in metres.
@export var spacing: float = 6.0

## Where it was placed; it returns here when calm and without a patrol.
@onready var home: Vector3 = global_position
## The part that tilts with the flight, leaving the hitbox level.
@onready var model: Node3D = $Model

## Circling direction, 1 or -1, so a swarm comes from both sides.
var orbit_side: float = 1.0 if randf() < 0.5 else -1.0
## Push away from nearby drones, in metres per second; updated at each look.
var separation: Vector3 = Vector3.ZERO


func _look() -> void:
	super()
	separation = Vector3.ZERO
	# other: another enemy drone.
	for other: Node3D in get_tree().get_nodes_in_group("enemy_drones"):
		# away: from the other drone to this one.
		var away: Vector3 = global_position - other.global_position
		if other != self and away.length() < spacing:
			separation += away.normalized() * speed * 0.5


## delta: seconds since the last physics step.
func _move(delta: float) -> void:
	# goal: where to fly to.
	var goal: Vector3 = home
	# The gunship is far out of its reach, so there it keeps to its patrol.
	# hunting: whether it is after the player.
	var hunting: bool = is_alert() and not player_is_high()
	if hunting:
		# centre: what it circles, the player or the place it was last seen.
		var centre: Vector3 = player.global_position if sees_player else last_seen
		# bearing: level direction from the centre to this drone, moved on around the circle.
		var bearing: Vector3 = ((global_position - centre) * Vector3(1, 0, 1)).normalized()
		if bearing == Vector3.ZERO:
			bearing = Vector3.RIGHT
		bearing = bearing.rotated(Vector3.UP, 0.6 * orbit_side)
		# With no line of sight, close in from above instead of circling.
		goal = centre + (bearing * standoff + Vector3.UP * 3.0 if sees_player else Vector3.UP * 8.0)
		turn_towards(self, centre, delta)
	elif not patrol_points.is_empty():
		goal = patrol_points[patrol_index]
		if global_position.distance_to(goal) < 2.0:
			patrol_index = (patrol_index + 1) % patrol_points.size()
	# offset: the way still to go.
	var offset: Vector3 = goal - global_position
	if not hunting and offset.length() > 2.0:
		turn_towards(self, goal, delta)
	# wanted: velocity to reach; calm drones cruise at half speed.
	var wanted: Vector3 = offset.limit_length(speed if is_alert() else speed * 0.5) + separation
	if get_slide_collision_count() > 0:
		# Touching a wall: slide off it and climb over.
		wanted += (get_slide_collision(0).get_normal() + Vector3.UP) * speed * 0.5
		orbit_side = -orbit_side if randf() < delta else orbit_side
	velocity = velocity.move_toward(wanted.limit_length(speed), acceleration * delta)
	move_and_slide()
	# lean: velocity as seen from the drone; it tips towards where it is going.
	var lean: Vector3 = global_basis.inverse() * velocity / speed * 0.4
	model.rotation = Vector3(lean.z, 0.0, -lean.x)
