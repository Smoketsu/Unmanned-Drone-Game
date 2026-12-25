extends Battlefield
## Donbas Dead Zone, 2091: a cratered no man's land and trench line to the south,
## a half-dead neon city to the north. Streets run every 60 m and stay clear.

## Distance between street centres in metres. Buildings sit between them.
const BLOCK: float = 60.0
## Mud and wet asphalt colours.
const MUD: Color = Color(0.3, 0.22, 0.17)
const ASPHALT: Color = Color(0.13, 0.13, 0.17)

## Craters as x, z, radius. They avoid the trench line and the patrol routes.
var craters: Array[Vector3] = []


func _build() -> void:
	sky(Color(0.03, 0.01, 0.08), Color(0.3, 0.1, 0.24), 0.0022, Color(0.65, 0.6, 1.0), 0.9, Vector3(-40, 35, 0))
	# i: crater number.
	for i in 40:
		craters.append(Vector3(rng.randf_range(-230, 230), rng.randf_range(122, 215), rng.randf_range(6, 14)))
	terrain(Vector2(640, 640), 5.0, height, ground_color)
	_city()
	_trenches()
	_landmarks()


## x, z: ground position. Returns the ground height: flat, craters, hills at the edge.
func height(x: float, z: float) -> float:
	# edge: metres past the playable area.
	var edge: float = maxf(maxf(absf(x), absf(z)) - 245.0, 0.0)
	# y: the height so far.
	var y: float = edge * 0.5 + sin(x * 0.11) * cos(z * 0.13) * minf(edge * 0.2, 6.0)
	# crater: one hole; a smooth bowl.
	for crater in craters:
		# reach: 0 in the middle of the crater, 1 at its rim.
		var reach: float = Vector2(x - crater.x, z - crater.y).length() / crater.z
		if reach < 1.0:
			y -= (1.0 - reach * reach) * crater.z * 0.35
	return y


## x, z: ground position. y: height there. Returns mud outside the city, asphalt inside.
func ground_color(x: float, z: float, y: float) -> Color:
	# base: colour of this area; craters are burnt darker.
	var base: Color = (ASPHALT if z < 40.0 else MUD).darkened(clampf(-y * 0.12, 0.0, 0.6))
	return base.lightened(0.14 * absf(sin(x * 12.9 + z * 78.2)))


## Fills the blocks between streets with ruined towers, leaving the plaza open.
func _city() -> void:
	# column, row: the city block being built.
	for column in range(-4, 4):
		for row in range(-4, 1):
			# middle: centre of the block.
			var middle: Vector3 = Vector3((column + 0.5) * BLOCK, 0, (row + 0.5) * BLOCK)
			# The plaza with the main jammer, and the substation yard, stay open.
			if (absf(middle.x) < 40.0 and row == -3) or (column == 2 and row == -1):
				continue
			# tall: tower height; higher towards the centre of the city.
			var tall: float = rng.randf_range(14, 40) + maxf(0.0, 60.0 - absf(middle.x) * 0.4) * rng.randf()
			# wide: footprint, leaving at least 20 m of street.
			var wide: Vector3 = Vector3(rng.randf_range(24, 38), tall, rng.randf_range(24, 38))
			if rng.randf() < 0.25:
				# quarter: rotation in degrees, in steps of 90.
				var quarter: float = rng.randi_range(0, 3) * 90.0
				if rng.randf() < 0.5:
					model("ruin_tower", middle, quarter, Vector3(14, 40, 14))
				else:
					model("ruin_block", middle, quarter, Vector3(18, 10, 12))
				continue
			# shade: concrete colour.
			var shade: Color = Color(0.13, 0.13, 0.17).lightened(rng.randf() * 0.08)
			box(middle + Vector3.UP * tall * 0.5, wide, shade, rng.randf_range(0.03, 0.22))
			# A broken upper part, set back and leaning.
			box(middle + Vector3(rng.randf_range(-4, 4), tall + 3.0, rng.randf_range(-4, 4)), wide * Vector3(0.6, 0, 0.6) + Vector3.UP * 12.0,
				shade, 0.05, 0.0, Vector3(rng.randf_range(-9, 9), 0, rng.randf_range(-9, 9)))
			# neon: colour of this building's sign.
			var neon: Color = [CYAN, MAGENTA, AMBER][rng.randi() % 3]
			box(middle + Vector3(wide.x * 0.3, tall * 0.55, wide.z * 0.5 + 0.6), Vector3(2.2, tall * 0.4, 0.5), neon, 0.0, 2.2, Vector3.ZERO, false)
			box(middle + Vector3.UP * (tall + 0.2), Vector3(wide.x + 0.6, 0.35, wide.z + 0.6), neon, 0.0, 1.2, Vector3.ZERO, false)
	# x: street edges marked with broken light strips.
	for x in range(-180, 181, 60):
		box(Vector3(x, 0.08, -90), Vector3(0.35, 0.1, 290), Color(0.1, 0.5, 0.7), 0.0, 0.8, Vector3.ZERO, false)


## Two lines of sandbag wall across the map with cover facing south.
func _trenches() -> void:
	# x: middle of one 30 m trench section; every section leaves a 10 m gap.
	for x in range(-200, 201, 40):
		# front, back: z of the two walls; the front is staggered.
		var front: float = 108.0 if (x / 40) % 2 == 0 else 104.0
		var back: float = 90.0
		cover(Vector3(x - 8, 0, front), 180.0, 14.0)
		cover(Vector3(x + 8, 0, front), 180.0, 14.0)
		box(Vector3(x, 0.8, back), Vector3(30, 1.6, 1.2), Color(0.18, 0.15, 0.13))
		box(Vector3(x, 1.65, back), Vector3(30, 0.12, 0.3), RED, 0.0, 1.5, Vector3.ZERO, false)
	# x: watchtowers at both ends of the trench, 12 m high, for snipers.
	for x in [-190, 190]:
		box(Vector3(x, 6, 80), Vector3(5, 12, 5), Color(0.17, 0.15, 0.15), 0.15)
		box(Vector3(x, 11.5, 80), Vector3(5.3, 0.4, 5.3), RED, 0.0, 1.8, Vector3.ZERO, false)
	# Tank traps in no man's land. i: trap number.
	for i in 36:
		# at: position of the trap.
		var at: Vector3 = Vector3(rng.randf_range(-220, 220), 0, rng.randf_range(125, 165))
		at.y = height(at.x, at.z) + 0.8
		# turn: rotation of one beam; three crossed beams make a trap.
		for turn in [Vector3(45, 0, 0), Vector3(-45, 60, 0), Vector3(0, 30, 45)]:
			box(at, Vector3(0.35, 0.35, 4.0), Color(0.2, 0.12, 0.1), 0.0, 0.0, turn)
	# x: burnt-out vehicles near the spawn.
	for x in [-60, 45, 130]:
		model("wreck", Vector3(x, height(x, 170), 170), x, Vector3(4, 2.5, 7))


## The substation, the plaza and the command bunker, where the objectives are.
func _landmarks() -> void:
	# Substation yard at (150, -30): transformers around the jammer.
	for x in [132, 168]:
		for z in [-44, -16]:
			box(Vector3(x, 3, z), Vector3(7, 6, 7), Color(0.2, 0.2, 0.23))
			box(Vector3(x, 6.6, z), Vector3(5, 0.6, 5), AMBER, 0.0, 2.0)
	cover(Vector3(150, 0, -12), 180.0, 8.0)
	cover(Vector3(136, 0, -30), 90.0, 6.0)
	# Plaza at (0, -150): low walls around the main jammer.
	# yaw: which way each wall faces, in degrees.
	for yaw in range(0, 360, 60):
		cover(Vector3(0, 0, -150) - Basis(Vector3.UP, deg_to_rad(yaw)) * Vector3.BACK * 16.0, yaw, 6.0)
	# Command bunker across the north end of the main street.
	box(Vector3(0, 5, -262), Vector3(70, 10, 20), Color(0.15, 0.15, 0.18), 0.1)
	box(Vector3(0, 10.3, -252), Vector3(70, 0.5, 0.5), RED, 0.0, 2.5, Vector3.ZERO, false)
	for x in [-14, 0, 14]:
		cover(Vector3(x, 0, -233), 180.0, 6.0)
