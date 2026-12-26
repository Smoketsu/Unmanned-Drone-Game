class_name EnemyShots
extends MultiMeshInstance3D
## Every enemy round in the air, moved here and drawn in one draw call, so a
## crowd can fire at once in a browser.

## Most rounds in the air at once; further ones are not fired.
const MAX_SHOTS: int = 256
## Share of each enemy's damage that reaches the player: the game's difficulty knob. 1 is hard.
const DAMAGE_SCALE: float = 0.6
## How far a round flies before it disappears, as a multiple of the shooter's fire_range.
const REACH: float = 1.5
## Physics layers a round can hit: world (1) and player (2).
const HIT_MASK: int = 3


## One round in the air.
class Shot:
	## World position in metres.
	var position: Vector3
	## Metres per second.
	var velocity: Vector3
	## Hull points removed by a direct hit.
	var damage: float
	## Homing turn rate in radians per second, 0 for a straight flight.
	var homing: float
	## Explosion radius in metres, 0 for a plain bullet.
	var blast_radius: float
	## Seconds left to live.
	var life: float


## Rounds in the air. The first ones here are the first instances drawn.
var shots: Array[Shot] = []
## The player's drone, for homing and explosions.
var player: Node3D


## The mission's one EnemyShots, created on first use.
## for_player: the player's drone; the node is added beside it and freed with the mission.
static func shared(for_player: Node3D) -> EnemyShots:
	# existing: the one already made for this mission, if any.
	var existing: EnemyShots = for_player.get_tree().get_first_node_in_group("enemy_shots")
	if existing:
		return existing
	# created: the new one.
	var created := EnemyShots.new()
	created.player = for_player
	created.add_to_group("enemy_shots")
	for_player.get_parent().add_child(created)
	return created


func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# The rounds spread over the whole map, so never cull them.
	custom_aabb = AABB(Vector3.ONE * -5000.0, Vector3.ONE * 10000.0)
	# material: glows in the colour given to each round.
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.vertex_color_use_as_albedo = true
	# mesh: a streak along Z, 2 metres long.
	var mesh := BoxMesh.new()
	mesh.size = Vector3(0.1, 0.1, 2.0)
	mesh.material = material
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = mesh
	multimesh.instance_count = MAX_SHOTS
	multimesh.visible_instance_count = 0


## Puts a round in the air.
## from: world position of the muzzle. shot_velocity: metres per second.
## shooter: the enemy firing; its weapon settings are copied to the round.
func add_shot(from: Vector3, shot_velocity: Vector3, shooter: Enemy) -> void:
	if shots.size() >= MAX_SHOTS:
		return
	# shot: the new round.
	var shot := Shot.new()
	shot.position = from
	shot.velocity = shot_velocity
	shot.damage = shooter.damage * DAMAGE_SCALE
	shot.homing = shooter.homing
	shot.blast_radius = shooter.blast_radius
	shot.life = shooter.reach(shooter.fire_range) * REACH / shooter.shot_speed
	multimesh.set_instance_color(shots.size(), shooter.shot_color)
	shots.append(shot)


## delta: seconds since the last physics step.
func _physics_process(delta: float) -> void:
	# space: the physics world, for the hit rays.
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	# index: the round being moved; backwards, so removing one skips none.
	for index in range(shots.size() - 1, -1, -1):
		if _advance(shots[index], space, delta):
			_remove(index)
			continue
		# shot: the moved round, drawn below as a streak along its flight.
		var shot: Shot = shots[index]
		# up: any direction not along the flight, needed by looking_at.
		var up: Vector3 = Vector3.RIGHT if absf(shot.velocity.normalized().y) > 0.99 else Vector3.UP
		# facing: rockets are drawn three times as thick as bullets.
		var facing := Basis.looking_at(shot.velocity, up)
		if shot.blast_radius > 0.0:
			facing = facing * Basis.from_scale(Vector3(3.0, 3.0, 0.7))
		multimesh.set_instance_transform(index, Transform3D(facing, shot.position))
	multimesh.visible_instance_count = shots.size()


## Moves one round and deals its damage. Returns true when it is used up.
## shot: the round. space: the physics world. delta: seconds since the last step.
func _advance(shot: Shot, space: PhysicsDirectSpaceState3D, delta: float) -> bool:
	shot.life -= delta
	if shot.homing > 0.0 and is_instance_valid(player):
		# heading: current flight direction. wanted: direction to the player.
		var heading: Vector3 = shot.velocity.normalized()
		var wanted: Vector3 = shot.position.direction_to(player.global_position)
		# angle: how far off course it is.
		var angle: float = heading.angle_to(wanted)
		if angle > 0.001 and angle < PI - 0.001:
			shot.velocity = heading.slerp(wanted, minf(shot.homing * delta / angle, 1.0)) * shot.velocity.length()
	# next: where the round ends this step if nothing is in the way.
	var next: Vector3 = shot.position + shot.velocity * delta
	# hit: what the round ran into; empty when nothing.
	var hit: Dictionary = space.intersect_ray(
		PhysicsRayQueryParameters3D.create(shot.position, next, HIT_MASK))
	shot.position = hit.get("position", next)
	if shot.blast_radius > 0.0:
		return _advance_rocket(shot, not hit.is_empty())
	if not hit.is_empty() and hit.collider.has_method("take_damage"):
		hit.collider.take_damage(shot.damage)
	return not hit.is_empty() or shot.life <= 0.0


## Explodes a rocket on impact, near the player, or when its time is up.
## Returns true when it exploded. shot: the rocket. impact: true when it hit something.
func _advance_rocket(shot: Shot, impact: bool) -> bool:
	# distance: metres from the rocket to the player.
	var distance: float = INF
	if is_instance_valid(player):
		distance = shot.position.distance_to(player.global_position)
	if not impact and shot.life > 0.0 and distance > shot.blast_radius * 0.4:
		return false
	Enemy.explode(get_parent(), shot.position, 1.0)
	if distance < shot.blast_radius:
		player.take_damage(shot.damage * (1.0 - distance / shot.blast_radius))
	return true


## Removes a round by moving the last one into its place.
## index: position in shots of the round to remove.
func _remove(index: int) -> void:
	# last: index of the final round, which fills the gap.
	var last: int = shots.size() - 1
	shots[index] = shots[last]
	multimesh.set_instance_color(index, multimesh.get_instance_color(last))
	multimesh.set_instance_transform(index, multimesh.get_instance_transform(last))
	shots.resize(last)
