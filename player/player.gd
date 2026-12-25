class_name Player
extends CharacterBody3D
## The player's drone. Minimal hover version so other folders have something to
## fly while the full flight model is written.

## Sent once, when the hull reaches zero.
signal died

## Hull points when undamaged.
@export var max_health: float = 100.0
## Top speed in metres per second.
@export var max_speed: float = 25.0

## Hull points left.
var health: float = max_health


## amount: hull points to remove.
func take_damage(amount: float) -> void:
	if health <= 0.0:
		return
	health = maxf(health - amount, 0.0)
	Events.player_health_changed.emit(health, max_health)
	if health == 0.0:
		died.emit()
		Events.mission_ended.emit(false, "Drone destroyed.")


## event: mouse motion turns the drone.
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		rotation.y -= event.relative.x * 0.003
		rotation.x = clampf(rotation.x - event.relative.y * 0.003, -1.4, 1.4)


## delta: seconds since the last physics step.
func _physics_process(delta: float) -> void:
	# wish: the direction the pilot is asking for, in world space.
	var wish: Vector3 = basis * Vector3(
		Input.get_axis("move_left", "move_right"),
		Input.get_axis("move_down", "move_up"),
		Input.get_axis("move_forward", "move_back"))
	velocity = velocity.lerp(wish.limit_length() * max_speed, 1.0 - exp(-3.0 * delta))
	move_and_slide()
