class_name EnemySpawn
extends Marker3D
## Places one enemy, or a mixed squad, where this marker stands.
## Directly under a Mission it spawns at the start. Under an Objective it spawns
## when that objective begins. Marker3D children are the patrol route, in order.

## Which enemy to place.
enum Kind { RIFLEMAN, GUNNER, ROCKETEER, SNIPER, DRONE, TURRET, JAMMER }

## Enemy scene for each Kind, in the same order.
const SCENES: Array[String] = [
	"res://enemies/soldier_rifleman.tscn",
	"res://enemies/soldier_gunner.tscn",
	"res://enemies/soldier_rocketeer.tscn",
	"res://enemies/soldier_sniper.tscn",
	"res://enemies/enemy_drone.tscn",
	"res://enemies/turret.tscn",
	"res://enemies/jammer_tower.tscn",
]
## Plain box used while an enemy scene does not exist yet.
const STAND_IN: String = "res://missions/stand_in_enemy.tscn"
## Metres between members of a squad.
const SPACING: float = 3.0

## Enemies to place, one entry each. More than one stand two abreast.
@export var members: Array[Kind] = [Kind.RIFLEMAN]
## Seconds after the objective begins before this group appears.
@export var delay: float = 0.0
## True if a "destroy" objective needs these dead; false for guards.
@export var is_target: bool = true


## i: squad member, from 0. Returns that member's offset from the marker, in world space.
func offset(i: int) -> Vector3:
	if members.size() == 1:
		return Vector3.ZERO
	# column, row: place in the formation.
	var column: int = i % 2
	@warning_ignore("integer_division")
	var row: int = i / 2
	return global_basis * Vector3((column - 0.5) * SPACING, 0, row * SPACING)


## i: squad member, from 0. Returns that member's patrol route in world space.
func route(i: int) -> PackedVector3Array:
	# points: the route markers, shifted so the squad walks side by side.
	var points: PackedVector3Array = []
	# point: one route marker.
	for point: Node3D in get_children():
		points.append(point.global_position + offset(i))
	return points


## parent: node that will hold the enemies. Returns the enemies it added.
func spawn(parent: Node) -> Array[Node3D]:
	# enemies: everything placed here.
	var enemies: Array[Node3D] = []
	# i: squad member.
	for i in members.size():
		# path: the enemy scene, or the stand-in.
		var path: String = SCENES[members[i]]
		if not ResourceLoader.exists(path):
			path = STAND_IN
		# enemy: the new enemy. It gets its place and route before it enters the tree.
		var enemy: Node3D = (load(path) as PackedScene).instantiate()
		enemy.transform = Transform3D(global_basis, global_position + offset(i))
		if "patrol_points" in enemy:
			enemy.set("patrol_points", route(i))
		parent.add_child(enemy)
		enemies.append(enemy)
	return enemies
