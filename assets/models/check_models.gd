extends SceneTree
## Checks every model in assets/models against the limits and names the game
## relies on. Prints one line per model and fails when something is wrong.
##
##     godot --headless --path . --import
##     godot --headless --path . -s res://assets/models/check_models.gd

## Folder that holds the models.
const FOLDER: String = "res://assets/models/"
## Model name -> [smallest, largest] accepted size in metres (x wide, y tall, z long).
const SIZES: Dictionary = {
	"player_drone": [Vector3(0.7, 0.1, 0.7), Vector3(1.0, 0.4, 1.1)],
	"player_gun": [Vector3(0.1, 0.1, 0.8), Vector3(0.45, 0.5, 1.1)],
	"enemy_drone": [Vector3(1.0, 0.2, 0.8), Vector3(1.4, 0.8, 1.5)],
	"turret": [Vector3(1.0, 1.8, 1.0), Vector3(1.8, 2.5, 2.7)],
	"jammer_tower": [Vector3(2.0, 8.0, 2.0), Vector3(4.5, 10.0, 4.5)],
	"ruin_tower": [Vector3(13.0, 36.0, 13.0), Vector3(20.0, 42.0, 20.0)],
	"ruin_block": [Vector3(17.0, 8.0, 11.0), Vector3(22.0, 12.0, 16.0)],
	"wreck": [Vector3(2.4, 1.8, 6.0), Vector3(4.5, 3.2, 7.5)],
	"soldier_rifleman": [Vector3(0.5, 1.6, 0.4), Vector3(1.4, 2.1, 2.0)],
	"soldier_gunner": [Vector3(0.5, 1.6, 0.4), Vector3(1.4, 2.1, 2.0)],
	"soldier_rocketeer": [Vector3(0.5, 1.6, 0.4), Vector3(1.4, 2.1, 2.0)],
	"soldier_sniper": [Vector3(0.5, 1.6, 0.4), Vector3(1.4, 2.1, 2.2)],
}
## Models whose middle is at the origin. All others stand on it.
const CENTRED: Array[String] = ["player_drone", "player_gun", "enemy_drone"]
## Models that levels/battlefield.gd gives collision made from their triangles.
const SOLID: Array[String] = ["ruin_tower", "ruin_block", "wreck"]
## Model name -> nodes that the game turns.
const MOVING: Dictionary = {"turret": ["Yaw", "Yaw/Pitch"], "jammer_tower": ["Spin"]}
## Animations every soldier must have.
const ANIMATIONS: Array[String] = ["idle", "run", "shoot", "death"]

## Everything found wrong so far.
var problems: Array[String] = []


func _initialize() -> void:
	await process_frame  # nodes only have a place in the world after the first frame
	# model: file name without .glb.
	for model: String in SIZES:
		check(model)
	# problem: one line of the list.
	for problem: String in problems:
		printerr("WRONG: ", problem)
	print("All models are fine." if problems.is_empty() else "%d problems." % problems.size())
	quit(mini(problems.size(), 1))


## Notes a problem unless a condition holds. model: which model. fine: the
## condition. words: what is wrong when it does not hold.
func expect(model: String, fine: bool, words: String) -> void:
	if not fine:
		problems.append("%s: %s" % [model, words])


## Loads one model and checks it. model: file name without .glb.
func check(model: String) -> void:
	# path: the model's file.
	var path: String = FOLDER + model + ".glb"
	if not ResourceLoader.exists(path):
		expect(model, false, "file is missing")
		return
	# scene: the model as the game gets it.
	var scene: Node3D = (load(path) as PackedScene).instantiate()
	# soldier: whether it needs a skeleton, animations and the tighter limits.
	var soldier: bool = model.begins_with("soldier_")
	# box: space the whole model takes up, in metres.
	var box := AABB()
	# triangles: number of triangles in all meshes. materials: every material used.
	var triangles: int = 0
	var materials: Dictionary = {}
	# node: one mesh of the model.
	for node: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		# place: from the mesh to the model's root. above: node on the way up.
		var place: Transform3D = node.transform
		var above: Node = node.get_parent()
		while above != null:
			if above is Node3D:
				place = (above as Node3D).transform * place
			above = above.get_parent()
		# part: this mesh's share of the space.
		var part: AABB = place * node.mesh.get_aabb()
		box = part if triangles == 0 else box.merge(part)
		triangles += node.mesh.get_faces().size() / 3
		# surface: number of a material slot.
		for surface: int in node.mesh.get_surface_count():
			materials[node.mesh.surface_get_material(surface)] = true
	# bytes: size of the .glb.
	var bytes: int = FileAccess.get_file_as_bytes(path).size()
	print("%-18s %5d triangles  %.2f MB  %.2f x %.2f x %.2f m" % [model, triangles, bytes / 1e6, box.size.x, box.size.y, box.size.z])

	# most: triangles allowed. Physics uses those of the solid models too.
	var most: int = 3000 if soldier else 5000 if model in SOLID else 10000
	# low, high: accepted sizes.
	var low: Vector3 = SIZES[model][0]
	var high: Vector3 = SIZES[model][1]
	expect(model, box.size.clamp(low, high) == box.size, "size %s is outside %s to %s" % [box.size, low, high])
	expect(model, bytes < 1.3e6, "file is over 1.3 MB")
	expect(model, triangles > 0 and triangles <= most, "%d triangles" % triangles)
	expect(model, materials.size() == 1 and not materials.has(null), "%d materials, should be 1" % materials.size())
	if model in CENTRED:
		expect(model, box.get_center().length() < 0.15, "middle is at %s, not at the origin" % box.get_center())
	else:
		expect(model, absf(box.position.y) < 0.5, "base is at height %.2f" % box.position.y)
	# material: the only one, in its usual form.
	for material: BaseMaterial3D in materials:
		# width: texture width allowed. texture: one of its pictures.
		var width: int = 512 if soldier else 1024
		for texture: Texture2D in [material.albedo_texture, material.normal_texture, material.roughness_texture, material.emission_texture]:
			expect(model, texture == null or texture.get_width() <= width, "a texture is wider than %d" % width)
			if texture != null:
				# settings: how Godot stores this picture. Mode 1 is lossy.
				var settings := ConfigFile.new()
				settings.load(texture.resource_path + ".import")
				expect(model, settings.get_value("params", "compress/mode", 0) == 1, "%s is not stored as lossy, see README.md" % texture.resource_path.get_file())
		expect(model, material.albedo_texture != null, "no colour texture")

	# part_path: a node the game turns.
	for part_path: String in MOVING.get(model, []):
		# last: the node's own name; Godot may put the parts below the mesh.
		var last: String = part_path.get_file()
		var moving: Node3D = scene.find_child(last, true, false) as Node3D
		expect(model, moving != null, "no node named %s" % last)
		if moving != null:
			expect(model, moving.basis.is_equal_approx(Basis.IDENTITY), "%s is turned at rest" % last)
			if part_path.contains("/"):
				expect(model, String(moving.get_parent().name) == part_path.get_base_dir(), "%s is not a child of %s" % [last, part_path.get_base_dir()])
	if soldier:
		check_soldier(model, scene)
	scene.free()


## Checks skeleton and animations. model: its name. scene: the loaded model.
func check_soldier(model: String, scene: Node3D) -> void:
	# skeletons, players: what the file holds of each.
	var skeletons: Array[Node] = scene.find_children("*", "Skeleton3D", true, false)
	var players: Array[Node] = scene.find_children("*", "AnimationPlayer", true, false)
	expect(model, skeletons.size() == 1, "%d skeletons" % skeletons.size())
	expect(model, players.size() == 1, "%d animation players" % players.size())
	if skeletons.size() != 1 or players.size() != 1:
		return
	# bones: the skeleton. player: plays the animations.
	var bones: Skeleton3D = skeletons[0]
	var player: AnimationPlayer = players[0]
	expect(model, bones.get_bone_count() <= 25, "%d bones" % bones.get_bone_count())
	# title: name of an animation.
	for title: String in ANIMATIONS:
		expect(model, player.has_animation(title), "no animation %s" % title)
	if not player.has_animation("death") or not player.has_animation("shoot"):
		return
	# head: number of the head bone.
	var head: int = bones.find_bone("Head")
	expect(model, head >= 0, "no bone named Head")
	if head < 0:
		return
	root.add_child(scene)
	player.play("shoot")
	player.seek(0.0, true)
	expect(model, head_height(bones, head) > 1.2, "does not stand while shooting")
	player.play("death")
	player.seek(player.get_animation("death").length, true)
	expect(model, head_height(bones, head) < 0.6, "does not lie down at the end of death")
	root.remove_child(scene)


## Height of the head bone above the ground, in metres. bones: the skeleton.
## head: number of the bone.
func head_height(bones: Skeleton3D, head: int) -> float:
	return (bones.global_transform * bones.get_bone_global_pose(head)).origin.y
