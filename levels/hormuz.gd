extends Battlefield
## Strait of Hormuz, 2088: armed oil rigs and a grounded tanker on a black sea
## under a burning sunset. All fighting on foot happens on the decks.

## Rig centres as x and z. Decks are all at DECK_HEIGHT.
const RIGS: Array[Vector2] = [Vector2(-120, 20), Vector2(110, -40), Vector2(-90, -190), Vector2(120, -220)]
## Height of a rig deck above the sea.
const DECK_HEIGHT: float = 16.0
## Height of the tanker deck above the sea.
const TANKER_DECK: float = 11.0
## Painted steel colours.
const STEEL: Color = Color(0.17, 0.17, 0.2)
const RUST: Color = Color(0.28, 0.13, 0.08)


func _build() -> void:
	sky(Color(0.07, 0.03, 0.13), Color(0.55, 0.24, 0.24), 0.0012, Color(1.0, 0.66, 0.42), 1.3, Vector3(-14, 160, 0))
	_sea()
	# rig: centre of the rig being built.
	for rig in RIGS:
		_rig(Vector3(rig.x, DECK_HEIGHT, rig.y))
	_tanker()
	_convoy()


## A flat sheet of water with a solid surface: hitting it is hitting a wall.
func _sea() -> void:
	# material: dark and shiny, so it picks up the sunset.
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.albedo_color = Color(0.02, 0.07, 0.12)
	material.roughness = 0.25
	material.metallic = 0.3
	# ripples: noise turned into a normal map for waves.
	var ripples: NoiseTexture2D = NoiseTexture2D.new()
	ripples.noise = FastNoiseLite.new()
	ripples.seamless = true
	ripples.as_normal_map = true
	material.normal_enabled = true
	material.normal_texture = ripples
	material.uv1_scale = Vector3(60, 60, 1)
	# plane: the visible water, reaching into the fog.
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = Vector2(3000, 3000)
	plane.material = material
	# water: shows the plane.
	var water: MeshInstance3D = MeshInstance3D.new()
	water.mesh = plane
	add_child(water)
	# holder: the solid surface, 2 m thick.
	var holder: CollisionShape3D = CollisionShape3D.new()
	holder.shape = BoxShape3D.new()
	(holder.shape as BoxShape3D).size = Vector3(3000, 2, 3000)
	holder.position.y = -1.0
	solid_body.add_child(holder)


## One rig: legs, a 56 x 44 m deck with a 7 m wide lane for patrols, a module, a crane and a flare.
## c: centre of the deck's top surface.
func _rig(c: Vector3) -> void:
	box(c + Vector3.DOWN, Vector3(56, 2, 44), STEEL)
	# x, z: sides of the rig, -1 or 1.
	for x in [-1, 1]:
		for z in [-1, 1]:
			box(c + Vector3(x * 22, -9, z * 16), Vector3(4, 16, 4), RUST)
			box(c + Vector3(x * 22, -8, 0), Vector3(1, 1, 38), RUST, 0.0, 0.0, Vector3(z * 22, 0, 0))
		# Solid railings keep soldiers on deck and double as cover.
		box(c + Vector3(x * 27.7, 0.6, 0), Vector3(0.5, 1.2, 44), RUST)
		box(c + Vector3(0, 0.6, x * 21.7), Vector3(56, 1.2, 0.5), RUST)
		box(c + Vector3(0, -1.0, x * 22.1), Vector3(56, 0.4, 0.3), CYAN, 0.0, 1.8, Vector3.ZERO, false)
		cover(c + Vector3(x * 15.5, 0, 0), -90.0 * x, 6.0)
	# The module: living quarters with the missile turret on its flat roof, 8 m up.
	box(c + Vector3(0, 4, 0), Vector3(24, 8, 16), Color(0.2, 0.2, 0.23), 0.35)
	box(c + Vector3(0, 7.6, 0), Vector3(24.4, 0.4, 16.4), MAGENTA, 0.0, 1.8, Vector3.ZERO, false)
	# The crane stands on the module's edge so the lane stays clear.
	box(c + Vector3(-10, 16, -6), Vector3(2, 18, 2), AMBER.darkened(0.5))
	box(c + Vector3(-18, 26, -14), Vector3(1.5, 1.5, 34), AMBER.darkened(0.5), 0.0, 0.0, Vector3(12, 45, 0))
	# The flare stack leans out over the sea with a burning tip.
	box(c + Vector3(34, 12, 24), Vector3(1.2, 34, 1.2), RUST, 0.0, 0.0, Vector3(20, 0, -20))
	box(c + Vector3(40.5, 30, 30), Vector3(3, 6, 3), AMBER, 0.0, 4.0, Vector3(20, 30, -20), false)


## The grounded tanker lies across the middle of the strait, with containers on deck.
func _tanker() -> void:
	# c: centre of the deck's top surface.
	var c: Vector3 = Vector3(0, TANKER_DECK, -110)
	box(c + Vector3.DOWN * 6.5, Vector3(150, 13, 26), RUST.darkened(0.3))
	box(c + Vector3(82, -5, 0), Vector3(19, 10, 19), RUST.darkened(0.3), 0.0, 0.0, Vector3(0, 45, 0))
	# The bridge tower at the stern.
	box(c + Vector3(-62, 9, 0), Vector3(16, 18, 22), Color(0.24, 0.24, 0.27), 0.5)
	box(c + Vector3(-62, 18.4, 0), Vector3(17, 0.8, 24), RED, 0.0, 1.5)
	# side: port or starboard, -1 or 1.
	for side in [-1, 1]:
		box(c + Vector3(0, 0.6, side * 12.7), Vector3(150, 1.2, 0.5), RUST)
		box(c + Vector3(0, -1.5, side * 13.1), Vector3(150, 0.4, 0.3), MAGENTA, 0.0, 1.8, Vector3.ZERO, false)
	# Container stacks down the middle; lanes stay free on both sides.
	# i: stack number. level: container height in the stack.
	for i in 6:
		for level in rng.randi_range(1, 3):
			box(c + Vector3(-38 + i * 15, 1.4 + level * 2.8, 0), Vector3(12, 2.7, 6),
				[CYAN, MAGENTA, AMBER, STEEL][rng.randi() % 4].darkened(0.65))
	cover(c + Vector3(56, 0, 5), -90.0, 5.0)
	cover(c + Vector3(56, 0, -5), -90.0, 5.0)


## The friendly convoy waiting behind the spawn: scenery that explains the timer.
func _convoy() -> void:
	# x: position of each ship.
	for x in [-90, 0, 90]:
		box(Vector3(x, 3, 330), Vector3(16, 8, 70), STEEL)
		box(Vector3(x, 12, 345), Vector3(14, 12, 14), Color(0.25, 0.25, 0.28), 0.6)
		box(Vector3(x, 7.2, 330), Vector3(16.4, 0.4, 70.4), CYAN, 0.0, 2.0, Vector3.ZERO, false)
