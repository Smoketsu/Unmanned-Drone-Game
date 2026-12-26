class_name Beacon
extends MeshInstance3D
## A column of light over something the current objective points at, visible from
## across the map. It is in group "objective_markers" so the HUD can point at it.

## tall: height of the column in metres. zone: radius of the bubble showing where
## the player must be; 0 for a target that only has to be destroyed.
func _init(tall: float, zone: float) -> void:
	add_to_group("objective_markers")
	# column: thin cylinder, a few sides are enough.
	var column: CylinderMesh = CylinderMesh.new()
	column.height = tall
	column.top_radius = 0.0
	column.bottom_radius = 0.5
	column.radial_segments = 6
	column.rings = 1
	column.material = _light(0.5)
	# rod: the column, standing on this node's position.
	var rod: MeshInstance3D = MeshInstance3D.new()
	rod.mesh = column
	rod.position.y = tall * 0.5
	# The gunship's thermal camera leaves this layer out; the HUD still marks the place.
	rod.layers = Gunship.BEACON_LAYER
	layers = Gunship.BEACON_LAYER
	add_child(rod)
	if zone > 0.0:
		# bubble: see-through sphere around the zone.
		var bubble: SphereMesh = SphereMesh.new()
		bubble.radius = zone
		bubble.height = zone * 2.0
		bubble.radial_segments = 24
		bubble.rings = 12
		bubble.material = _light(0.08)
		mesh = bubble


## alpha: how bright the light is, 0 to 1. Returns a glowing material seen from both sides.
func _light(alpha: float) -> StandardMaterial3D:
	# material: added on top of the picture, ignoring light and fog.
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.disable_fog = true
	material.albedo_color = Color(1.0, 0.75, 0.1, alpha)
	return material
