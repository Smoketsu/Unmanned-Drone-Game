extends Node3D
## What a gunship shell leaves behind: thrown-up dirt, a cloud of dust, a ring
## racing over the ground and a crater that stays hot for a while. It is drawn for a
## 7 metre explosion; gunship.gd scales it. Removes itself.

## Seconds the ring takes to run out.
const RING_TIME: float = 0.45
## How many times its first size the ring grows to.
const RING_GROWTH: float = 14.0
## Seconds the crater takes to cool.
const COOL_TIME: float = 7.0

## The ring's material and the crater's, one per explosion because they fade.
@onready var ring_look: StandardMaterial3D = $Ring.material_override
@onready var crater_look: StandardMaterial3D = $Crater.material_override


func _ready() -> void:
	$Dirt.emitting = true
	$Dust.emitting = true
	# fade: all changes at once, then the end.
	var fade: Tween = create_tween().set_parallel()
	fade.tween_property($Ring, "scale", Vector3(RING_GROWTH, 1.0, RING_GROWTH), RING_TIME).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	fade.tween_property(ring_look, "albedo_color:a", 0.0, RING_TIME)
	fade.tween_property(crater_look, "albedo_color:a", 0.0, COOL_TIME)
	fade.chain().tween_callback(queue_free)
