extends Enemy
## Fixed gun: the head turns, the barrels tilt. Sweeps slowly when calm.

## Lowest and highest barrel angle in radians; positive is up.
@export var min_pitch: float = -0.35
## See min_pitch.
@export var max_pitch: float = 1.4

## Turning head, or null when a finished model lacks a node named Yaw.
var yaw: Node3D = null
## Tilting barrels, or null when a finished model lacks a node named Pitch.
var pitch: Node3D = null


func _ready() -> void:
	super()
	# model: the finished model, or the stand-in shapes.
	var model: Node3D = shown_model($Model)
	yaw = model.find_child("Yaw", true, false) as Node3D
	pitch = model.find_child("Pitch", true, false) as Node3D
	if yaw == null:
		# Without a moving head, turn the whole model so it can still aim.
		yaw = $Model


## delta: seconds since the last physics step.
func _move(delta: float) -> void:
	if not is_alert():
		yaw.rotation.y += 0.4 * delta
		return
	turn_towards(yaw, last_seen, delta)
	if pitch:
		# to_target: from the muzzle height to the player.
		var to_target: Vector3 = last_seen - eye()
		# wanted: barrel angle that points at the player.
		var wanted: float = atan2(to_target.y, Vector2(to_target.x, to_target.z).length())
		pitch.rotation.x = rotate_toward(
			pitch.rotation.x, clampf(wanted, min_pitch, max_pitch), turn_speed * delta)


## Only fires where the barrels can point.
func can_shoot() -> bool:
	# rise: angle of the player above the muzzle, in radians.
	var rise: float = asin(clampf(eye().direction_to(last_seen).y, -1.0, 1.0))
	return super() and rise > min_pitch and rise < max_pitch
