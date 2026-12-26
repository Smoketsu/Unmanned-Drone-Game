class_name Projectile
extends Node3D
## Anything the player shoots: gun rounds, homing missiles and falling bombs.
## The scenes round.tscn, missile.tscn, bomb.tscn and the gunship's shell_*.tscn
## differ only in these numbers and in what they look like.

## Hit points removed by a direct hit.
@export var damage: float = 10.0
## How near it may pass an enemy and still hit, in metres.
@export var hit_radius: float = 0.8
## Seconds until it disappears, or explodes if it carries explosive.
@export var life: float = 1.2
## Speed in metres per second it builds up to. 0 keeps the launch speed.
@export var top_speed: float = 0.0
## How fast it gains speed, in metres per second squared.
@export var acceleration: float = 0.0
## Downward acceleration in metres per second squared.
@export var gravity: float = 0.0
## Homing turn rate in radians per second. 0 flies straight.
@export var homing: float = 0.0
## Explosion radius in metres. 0 means only a direct hit does damage.
@export var blast_radius: float = 0.0
## Metres it flies before it can be seen, so one fired past the camera does not fill the view.
@export var hide_distance: float = 2.0

## Physics layers it stops at: world (1) and enemies (4).
const HIT_MASK: int = 1 | 4
## Physics layer of enemies alone, for near misses and explosions.
const ENEMY_MASK: int = 4
## Share of the damage left at the edge of an explosion.
const EDGE_DAMAGE: float = 0.3
## Seconds the flash of a gun round's impact stays visible.
const FLASH_TIME: float = 0.09
## Seconds the fireball of an explosion takes to grow and fade.
const FIREBALL_TIME: float = 0.35
## Metres a missile flies before it smokes, for the same reason.
const SMOKE_DISTANCE: float = 8.0

## Metres per second in world space.
var velocity: Vector3 = Vector3.ZERO
## The enemy a homing one follows, or null. It may be freed while this is flying.
var target: Node3D = null
## Metres flown so far.
var flown: float = 0.0
## Set when an enemy hit by this one reports that it died.
var killed: bool = false

## The smoke behind a missile, or null for those without any.
@onready var trail: CPUParticles3D = get_node_or_null("Trail")


## Puts a new one in the air. Returns it.
## scene: round.tscn, missile.tscn or bomb.tscn. player: the drone firing; it is added beside it.
## at: world position. start_velocity: metres per second. to_follow: enemy to home in on, or null.
static func launch(scene: PackedScene, player: Player, at: Vector3, start_velocity: Vector3, to_follow: Node3D) -> Projectile:
	# shot: the new projectile.
	var shot: Projectile = scene.instantiate()
	shot.velocity = start_velocity
	shot.target = to_follow
	# The nose may poke through a wall the drone is touching; then start on this side of it.
	# blocked: what is between the pilot's eye and the starting place, or empty.
	var blocked: Dictionary = player.get_world_3d().direct_space_state.intersect_ray(
		PhysicsRayQueryParameters3D.create(player.camera.global_position, at, 1))
	player.get_parent().add_child(shot)
	shot.global_position = player.camera.global_position if blocked else at
	shot._face()
	return shot


func _ready() -> void:
	visible = false


## delta: seconds of game time since the last physics step.
func _physics_process(delta: float) -> void:
	_steer(delta)
	# space: the physics world to search.
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	# start, end: this step's path in world space.
	var start: Vector3 = global_position
	var end: Vector3 = start + velocity * delta
	# hit: what the exact path meets, or empty.
	var hit: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(start, end, HIT_MASK))
	# body: the object struck, or null.
	var body: Object = null
	if hit:
		end = hit["position"]
		body = hit["collider"]
	if body == null or not body.has_method("take_damage"):
		# near: an enemy passed closely before reaching end, or empty.
		var near: Dictionary = _near_miss(space, start, end)
		if near:
			end = near["point"]
			body = instance_from_id(near["collider_id"])
	flown += start.distance_to(end)
	life -= delta
	global_position = end
	if body or life <= 0.0:
		_finish(space, body)
		return
	visible = flown > hide_distance
	if trail and flown > SMOKE_DISTANCE:
		trail.emitting = true
	_face()


## Applies homing, thrust and gravity. delta: seconds since the last physics step.
func _steer(delta: float) -> void:
	if homing > 0.0 and is_instance_valid(target) and target.is_in_group("enemies"):
		# heading: current direction of flight.
		var heading: Vector3 = velocity.normalized()
		# wanted: direction to where the enemy will be.
		var wanted: Vector3 = global_position.direction_to(
			Targeting.lead_point(target, global_position, maxf(velocity.length(), 1.0)))
		velocity = turn(heading, wanted, homing * delta) * velocity.length()
	if top_speed > 0.0:
		velocity = velocity.normalized() * move_toward(velocity.length(), top_speed, acceleration * delta)
	velocity.y -= gravity * delta


## Turns one direction towards another, also when they are exactly opposite.
## from, to: directions of length 1. most: largest turn in radians. Returns the new direction.
static func turn(from: Vector3, to: Vector3, most: float) -> Vector3:
	# axis: what to turn about.
	var axis: Vector3 = from.cross(to)
	if axis.length() < 0.0001:
		if from.dot(to) > 0.0:
			return to
		axis = from.cross(Vector3.RIGHT if absf(from.y) > 0.9 else Vector3.UP)
	return from.rotated(axis.normalized(), minf(from.angle_to(to), most)).normalized()


## Points the nose along the flight.
func _face() -> void:
	if velocity.length() > 0.01:
		look_at(global_position + velocity,
			Vector3.RIGHT if absf(velocity.normalized().y) > 0.99 else Vector3.UP)


## Sweeps a sphere along the path, looking only for enemies.
## space: physics world. start, end: the path in world space.
## Returns the contact (point, collider_id), or an empty dictionary.
func _near_miss(space: PhysicsDirectSpaceState3D, start: Vector3, end: Vector3) -> Dictionary:
	# query: the sweep's settings.
	var query: PhysicsShapeQueryParameters3D = _ball(start, hit_radius)
	query.motion = end - start
	# reach: fractions of the path that are clear, and where contact begins.
	var reach: PackedFloat32Array = space.cast_motion(query)
	if reach[1] >= 1.0:
		return {}
	query.transform.origin = start + query.motion * reach[1]
	query.motion = Vector3.ZERO
	return space.get_rest_info(query)


## A search for enemies touching a sphere. at: its centre. radius: in metres.
func _ball(at: Vector3, radius: float) -> PhysicsShapeQueryParameters3D:
	# query: the search to return.
	var query: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	query.shape = SphereShape3D.new()
	query.shape.radius = radius
	query.collision_mask = ENEMY_MASK
	query.transform.origin = at
	return query


## Deals the damage, shows the impact and removes this node.
## space: the physics world. body: what was struck, or null when its time ran out.
func _finish(space: PhysicsDirectSpaceState3D, body: Object) -> void:
	# hurt: true when anything lost hit points.
	var hurt: bool = false
	if body and body.has_method("take_damage"):
		_damage(body, damage)
		hurt = true
	if blast_radius > 0.0:
		# centre: a little back along the flight, so the ground does not shield everyone.
		var centre: Vector3 = global_position - velocity.normalized() * 0.4
		# found: one enemy touching the explosion.
		for found: Dictionary in space.intersect_shape(_ball(centre, blast_radius)):
			# enemy: that enemy; the one struck directly has already paid in full.
			var enemy: Node3D = found["collider"]
			if enemy == body or not enemy.has_method("take_damage"):
				continue
			# at: its middle.
			var at: Vector3 = Targeting.aim_point(enemy)
			if space.intersect_ray(PhysicsRayQueryParameters3D.create(centre, at, 1)):
				continue
			_damage(enemy, damage * lerpf(1.0, EDGE_DAMAGE, minf(centre.distance_to(at) / blast_radius, 1.0)))
			hurt = true
		Enemy.explode(get_parent(), centre, blast_radius / 3.0)
		_fireball(centre)
		Events.player_blast.emit(centre, blast_radius)
		_leave_trail()
	elif body:
		_flash()
	if hurt:
		Events.hit_confirmed.emit(killed)
	queue_free()


## body: what to hurt. amount: hit points to remove.
func _damage(body: Object, amount: float) -> void:
	if body.has_signal("died"):
		body.connect("died", func() -> void: killed = true, CONNECT_ONE_SHOT)
	body.take_damage(amount)


## Shows a ball of fire that swells to the size of the explosion and fades.
## centre: its middle, in world space.
func _fireball(centre: Vector3) -> void:
	# fire: glowing see-through material, one per ball because it fades.
	var fire: StandardMaterial3D = StandardMaterial3D.new()
	fire.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fire.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fire.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	fire.albedo_color = Color(1.0, 0.55, 0.2, 0.8)
	# ball: the visible sphere, 1 metre in radius before it grows.
	var ball: MeshInstance3D = MeshInstance3D.new()
	ball.mesh = SphereMesh.new()
	ball.mesh.radius = 1.0
	ball.mesh.height = 2.0
	ball.material_override = fire
	ball.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	get_parent().add_child(ball)
	ball.global_position = centre
	# grow: runs both changes at once, then removes the ball.
	var grow: Tween = ball.create_tween().set_parallel().set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	grow.tween_property(ball, "scale", Vector3.ONE * blast_radius * 0.7, FIREBALL_TIME)
	grow.tween_property(fire, "albedo_color:a", 0.0, FIREBALL_TIME)
	grow.chain().tween_callback(ball.queue_free)


## Lets the smoke hang in the air after the missile is gone.
func _leave_trail() -> void:
	if trail == null:
		return
	trail.reparent(get_parent())
	trail.emitting = false
	trail.create_tween().tween_callback(trail.queue_free).set_delay(trail.lifetime)


## Leaves the bright spot of a gun round's impact.
func _flash() -> void:
	# flash: the spot, hidden inside the round until now.
	var flash: Node3D = $Impact
	flash.reparent(get_parent())
	flash.visible = true
	flash.create_tween().tween_callback(flash.queue_free).set_delay(FLASH_TIME)
