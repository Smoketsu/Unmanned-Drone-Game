class_name ModelSlot
extends Node3D
## Shows a finished model when its file exists, and its own children (simple
## stand-in shapes) when it does not. Dropping a .glb at model_path is all it
## takes to replace a stand-in.

## res:// path of the finished model.
@export_file("*.glb") var model_path: String = ""


func _ready() -> void:
	if not ResourceLoader.exists(model_path):
		return
	# child: one stand-in shape to remove.
	for child in get_children():
		child.queue_free()
	add_child((load(model_path) as PackedScene).instantiate())
