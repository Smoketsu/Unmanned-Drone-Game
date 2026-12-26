class_name Battlefield
extends Node3D
## Base for every battlefield. A battlefield script overrides _build() and calls
## the helpers here to place ground, boxes, cover and models. All boxes end up
## in one MultiMesh (one draw call) and one collision body, to stay light on the web.

## Look shared by all boxes: grime, windows and neon.
const BLOCK_SHADER: Shader = preload("res://levels/blocks.gdshader")
## Physics layer bit for the world (layer 1).
const WORLD_LAYER: int = 1

## Neon colours used across the battlefields.
const CYAN: Color = Color(0.05, 0.75, 1.0)
const MAGENTA: Color = Color(1.0, 0.08, 0.5)
const AMBER: Color = Color(1.0, 0.45, 0.08)
const RED: Color = Color(1.0, 0.06, 0.04)

## Repeatable random numbers, so a battlefield is the same on every load.
var rng: RandomNumberGenerator = RandomNumberGenerator.new()
## One transform per box; the scale part is the box size.
var box_transforms: Array[Transform3D] = []
## One colour per box, matching box_transforms.
var box_colors: Array[Color] = []
## One shader setting per box: r = share of lit windows, g = neon strength.
var box_looks: Array[Color] = []
## The single body that holds every box and terrain collision shape.
var solid_body: StaticBody3D = StaticBody3D.new()


func _ready() -> void:
	rng.seed = 2091
	solid_body.collision_layer = WORLD_LAYER
	solid_body.collision_mask = 0
	_build()
	add_child(solid_body)
	_add_box_mesh()


## Overridden by each battlefield to place everything in it.
func _build() -> void:
	pass


## Sets the sky, fog, glow and the one shadowless light.
## top: sky colour overhead. horizon: sky and fog colour at the horizon.
## fog: fog density; higher hides more. light: colour of the moon or sun.
## energy: its brightness. angle: its rotation in degrees.
func sky(top: Color, horizon: Color, fog: float, light: Color, energy: float, angle: Vector3) -> void:
	# material: gradient sky, cheap enough for the web.
	var material: ProceduralSkyMaterial = ProceduralSkyMaterial.new()
	material.sky_top_color = top
	material.sky_horizon_color = horizon
	material.ground_horizon_color = horizon
	material.ground_bottom_color = horizon.darkened(0.5)
	material.sky_curve = 0.2
	# environment: background, ambient light, fog and glow for the whole mission.
	var environment: Environment = Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = Sky.new()
	environment.sky.sky_material = material
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = horizon.lerp(light, 0.5)
	environment.ambient_light_energy = 0.6
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	environment.fog_enabled = true
	environment.fog_light_color = horizon
	environment.fog_density = fog
	environment.fog_sky_affect = 0.0
	environment.glow_enabled = true
	environment.glow_intensity = 0.6
	environment.glow_hdr_threshold = 1.0
	# world: node that applies the environment.
	var world: WorldEnvironment = WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	# sun: the only light, without shadows.
	var sun: DirectionalLight3D = DirectionalLight3D.new()
	sun.light_color = light
	sun.light_energy = energy
	sun.rotation_degrees = angle
	add_child(sun)


## Adds one box.
## center: middle of the box. size: width, height, depth in metres.
## color: surface colour. windows: share of lit windows, 0 to 1.
## neon: 0 for a normal surface, about 2 for a glowing one.
## turn: rotation in degrees. solid: false for decoration you can fly through.
func box(center: Vector3, size: Vector3, color: Color, windows: float = 0.0, neon: float = 0.0,
		turn: Vector3 = Vector3.ZERO, solid: bool = true) -> void:
	# rotated: the box's direction without its size.
	var rotated: Basis = Basis.from_euler(turn * PI / 180.0)
	box_transforms.append(Transform3D(rotated * Basis.from_scale(size), center))
	box_colors.append(color)
	box_looks.append(Color(windows, neon, 0.0, 0.0))
	if solid:
		# shape: collision box of the same size.
		var shape: BoxShape3D = BoxShape3D.new()
		shape.size = size
		# holder: places the shape inside the shared body.
		var holder: CollisionShape3D = CollisionShape3D.new()
		holder.shape = shape
		holder.transform = Transform3D(rotated, center)
		solid_body.add_child(holder)


## Adds a chest-high wall and, behind it, a marker in group "cover" for soldiers.
## foot: ground point under the middle of the wall. yaw: degrees; the marker's -Z
## looks over the wall in this direction. width: wall length in metres.
func cover(foot: Vector3, yaw: float, width: float = 5.0) -> void:
	box(foot + Vector3.UP * 0.4, Vector3(width, 1.6, 0.7), Color(0.16, 0.16, 0.18), 0.0, 0.0, Vector3(0, yaw, 0))
	# spot: where a soldier stands.
	var spot: Marker3D = Marker3D.new()
	spot.rotation_degrees.y = yaw
	spot.position = foot + spot.basis.z * 1.3
	spot.add_to_group("cover")
	add_child(spot)


## Adds a finished model with a simple collision box, or a plain box until the file exists.
## file: name in assets/models without .glb. foot: ground point under it.
## yaw: rotation in degrees. size: collision and stand-in size in metres.
func model(file: String, foot: Vector3, yaw: float, size: Vector3) -> void:
	# path: full path of the model file.
	var path: String = "res://assets/models/%s.glb" % file
	if not ResourceLoader.exists(path):
		box(foot + Vector3.UP * size.y * 0.5, size, Color(0.12, 0.12, 0.15), 0.15, 0.0, Vector3(0, yaw, 0))
		return
	# visual: the loaded model.
	var visual: Node3D = (load(path) as PackedScene).instantiate()
	visual.position = foot
	visual.rotation_degrees.y = yaw
	add_child(visual)
	# mesh_node: each mesh in the model; its own triangles become the collision,
	# so shots and drones pass through real gaps in a ruin.
	for mesh_node: MeshInstance3D in visual.find_children("*", "MeshInstance3D", true, false):
		mesh_node.create_trimesh_collision()


## Adds bumpy ground as one mesh with matching collision.
## size: width (x) and depth (z) in metres, centred on the origin.
## cell: metres between height samples; smaller is smoother but heavier.
## height: func(x: float, z: float) -> float giving the ground height.
## color: func(x: float, z: float, y: float) -> Color giving the ground colour.
func terrain(size: Vector2, cell: float, height: Callable, color: Callable) -> void:
	# tool: collects the triangles.
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	# -1 means flat shading: hard, low-poly facets.
	tool.set_smooth_group(-1)
	# columns, rows: number of cells in x and z.
	var columns: int = int(size.x / cell)
	var rows: int = int(size.y / cell)
	# corners: the two triangles of a cell, as steps in x and z.
	var corners: Array[Vector2] = [Vector2(0, 0), Vector2(1, 0), Vector2(0, 1), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]
	# column, row: the cell being built.
	for column in columns:
		for row in rows:
			# corner: one triangle corner of this cell.
			for corner in corners:
				# x, z: ground position. y: its height.
				var x: float = (column + corner.x) * cell - size.x * 0.5
				var z: float = (row + corner.y) * cell - size.y * 0.5
				var y: float = height.call(x, z)
				tool.set_color(color.call(x, z, y))
				tool.add_vertex(Vector3(x, y, z))
	tool.generate_normals()
	# material: matte, coloured by the vertices.
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.vertex_color_is_srgb = true
	material.roughness = 1.0
	tool.set_material(material)
	# ground: shows the finished mesh.
	var ground: MeshInstance3D = MeshInstance3D.new()
	ground.mesh = tool.commit()
	add_child(ground)
	# holder: collision made from the same triangles.
	var holder: CollisionShape3D = CollisionShape3D.new()
	holder.shape = ground.mesh.create_trimesh_shape()
	solid_body.add_child(holder)


## Turns the collected boxes into one MultiMesh.
func _add_box_mesh() -> void:
	# material: the shared shader.
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = BLOCK_SHADER
	# cube: 1 m box that every instance stretches.
	var cube: BoxMesh = BoxMesh.new()
	cube.material = material
	# boxes: all instances with their colours and settings.
	var boxes: MultiMesh = MultiMesh.new()
	boxes.transform_format = MultiMesh.TRANSFORM_3D
	boxes.use_colors = true
	boxes.use_custom_data = true
	boxes.mesh = cube
	boxes.instance_count = box_transforms.size()
	# i: index of the box.
	for i in box_transforms.size():
		boxes.set_instance_transform(i, box_transforms[i])
		boxes.set_instance_color(i, box_colors[i])
		boxes.set_instance_custom_data(i, box_looks[i])
	# view: draws the MultiMesh.
	var view: MultiMeshInstance3D = MultiMeshInstance3D.new()
	view.multimesh = boxes
	# The gunship finds the material through this group, to dim the lamps.
	view.add_to_group("battlefield_boxes")
	add_child(view)
