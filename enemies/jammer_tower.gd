extends Enemy
## Unarmed tower that jams the player's drone nearby. The player polls
## jam_strength_at() on everything in group "jammers".

## Distance in metres where the jamming starts.
@export var jam_radius: float = 70.0
## Distance in metres inside which the jamming is complete.
@export var full_radius: float = 12.0

## The turning dish, or null when a finished model lacks a node named Spin.
var spin: Node3D = null


func _ready() -> void:
	super()
	spin = shown_model($Model).find_child("Spin", true, false) as Node3D


## Jamming at a place: 0.0 is clean, 1.0 is signal lost.
## at: world position to test.
func jam_strength_at(at: Vector3) -> float:
	if health <= 0.0:
		return 0.0
	return 1.0 - clampf(inverse_lerp(full_radius, jam_radius, eye().distance_to(at)), 0.0, 1.0)


## delta: seconds since the last physics step.
func _move(delta: float) -> void:
	if spin:
		spin.rotate_y(1.5 * delta)
