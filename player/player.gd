class_name Player
extends CharacterBody3D
## The player's drone: two flight modes, hull damage, crash damage and jamming.
##
## Assisted mode (default): the mouse aims, WASD moves, and the drone holds its
## height by itself. Acro mode: FPV rules. Thrust only pushes along the drone's own
## up direction and gravity is on. Neither mode can turn the drone upside down.
##
## The player can also leave the drone for the cannons of a gunship: player/gunship.gd.

## Sent once, when the hull reaches zero.
signal died

@export_group("Hull")
## Hull points when undamaged.
@export var max_health: float = 100.0
## Impact speed in m/s that the frame survives without damage.
@export var safe_impact_speed: float = 16.0
## Hull points lost per m/s above safe_impact_speed.
@export var impact_damage: float = 0.7
## Seconds without damage before the hull starts to repair itself.
@export var repair_delay: float = 4.0
## Hull points repaired per second after that.
@export var repair_rate: float = 8.0

@export_group("Assisted flight")
## Top speed in m/s without boost.
@export var cruise_speed: float = 40.0
## Top speed in m/s with boost held.
@export var boost_speed: float = 70.0
## How quickly velocity follows the stick, per second. Lower drifts more.
@export var response: float = 3.5
## Largest cosmetic lean in radians when turning or strafing.
@export var max_bank: float = 0.3

@export_group("Acro flight")
## Downward acceleration in m/s².
@export var gravity: float = 9.8
## Full-throttle acceleration in m/s², gravity included.
@export var acro_thrust: float = 50.0
## Extra acceleration in m/s² with boost held.
@export var acro_boost: float = 28.0
## Fraction of speed lost to air per second.
@export var acro_drag: float = 0.55
## Upward camera tilt in radians, so level sight means forward flight.
@export var acro_camera_tilt: float = 0.4
## Largest roll to either side in radians. Keep it well under PI / 2, or the drone flips.
@export var acro_max_roll: float = 0.9
## How quickly the roll returns to level by itself, per second.
@export var acro_leveling: float = 1.2

@export_group("Look")
## Radians turned per pixel of mouse movement.
@export var mouse_sensitivity: float = 0.0022
## Radians per second at full gamepad stick or with an arrow key held.
@export var stick_rate: float = 2.4
## Camera field of view in degrees at rest.
@export var base_fov: float = 95.0
## Degrees added to the field of view at boost_speed.
@export var speed_fov: float = 14.0

## Largest pitch up or down in both modes, in radians.
const MAX_PITCH: float = 1.05
## Browsers sometimes report one huge jump; longer mouse steps (pixels) are cut to this.
const MAX_MOUSE_STEP: float = 250.0
## How hard full jamming twists the drone, in radians per second.
const JAM_TWIST: float = 0.9

## Hull points left.
var health: float = max_health
## Seconds since the hull last took damage.
var unhurt_time: float = 0.0
## True in acro mode.
var acro: bool = false
## False once the mission is over: no input and no more damage.
var active: bool = true
## Heading in radians.
var yaw: float = 0.0
## Pitch in radians.
var pitch: float = 0.0
## Current lean to the side in radians: cosmetic in assisted mode, real roll in acro.
var bank: float = 0.0
## Mouse movement in pixels since the last physics step.
var mouse_step: Vector2 = Vector2.ZERO
## Jamming at the drone, 0 to 1.
var jamming: float = 0.0
## Seconds flown; drives the jamming wobble.
var flight_time: float = 0.0

## The pilot's view. The gun hangs under it.
@onready var camera: Camera3D = $Camera
## The gunship above the battlefield, and whether the player is at its cannons.
@onready var gunship: Gunship = $Gunship


func _ready() -> void:
	health = max_health
	_read_heading()
	Events.mission_started.connect(_on_mission_started)
	Events.mission_ended.connect(_on_mission_ended)


## Sends the starting values once the HUD knows a mission is running.
func _on_mission_started(_title: String) -> void:
	# A restart sends this while the old drone, already out of the game, still waits to be freed.
	if not is_inside_tree():
		return
	Events.player_health_changed.emit(health, max_health)
	Events.flight_mode_changed.emit(acro)
	Events.jamming_changed.emit(jamming)
	gunship.switch(Gunship.preferred)


func _on_mission_ended(_success: bool, _reason: String) -> void:
	active = false


## amount: hull points to remove.
func take_damage(amount: float) -> void:
	if not active or amount <= 0.0:
		return
	if gunship.on:
		amount *= Gunship.ARMOUR
	health = maxf(health - amount, 0.0)
	unhurt_time = 0.0
	Events.player_health_changed.emit(health, max_health)
	if health == 0.0:
		died.emit()
		Events.mission_ended.emit(false, "Gunship shot down." if gunship.on else "Drone destroyed.")


## event: any input not used by the UI.
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		mouse_step += event.relative.limit_length(MAX_MOUSE_STEP)
	elif event.is_action_pressed("gunship") and active:
		Gunship.preferred = not gunship.on
		gunship.switch(Gunship.preferred)
	elif event.is_action_pressed("toggle_acro") and active and not gunship.on:
		acro = not acro
		Events.flight_mode_changed.emit(acro)


## delta: seconds since the last physics step.
func _physics_process(delta: float) -> void:
	flight_time += delta
	# look_delta: real seconds since the last step, so bullet time does not slow aiming.
	var look_delta: float = delta / Engine.time_scale
	_repair(delta)
	_update_jamming()
	# look: radians to turn this step, x right and y up.
	var look: Vector2 = Vector2(mouse_step.x, -mouse_step.y) * mouse_sensitivity
	mouse_step = Vector2.ZERO
	look += Vector2(
		Input.get_axis("look_left", "look_right"),
		Input.get_axis("look_down", "look_up")) * stick_rate * look_delta
	# stick: x right, y up, z back, each -1 to 1.
	var stick: Vector3 = Vector3(
		Input.get_axis("move_left", "move_right"),
		Input.get_axis("move_down", "move_up"),
		Input.get_axis("move_forward", "move_back"))
	# boosting: true while the boost control is held.
	var boosting: bool = Input.is_action_pressed("boost")
	if not active:
		look = Vector2.ZERO
		stick = Vector3.ZERO
		boosting = false
	# Jamming weakens the pilot's input and adds a slow wobble.
	stick *= 1.0 - 0.5 * jamming
	look *= 1.0 - 0.4 * jamming
	look += Vector2(sin(flight_time * 2.3), sin(flight_time * 3.1)) * JAM_TWIST * jamming * delta

	if gunship.on:
		gunship.fly(look, stick, boosting, delta)
		return
	if acro and active:
		_fly_acro(look, stick, boosting, delta)
	else:
		_fly_assisted(look, stick, boosting, delta)
	_move_and_crash()

	# blend: share of the remaining camera change to apply this step.
	var blend: float = 1.0 - exp(-6.0 * delta)
	camera.rotation.x = lerpf(camera.rotation.x, acro_camera_tilt if acro else 0.0, blend)
	camera.fov = lerpf(camera.fov, base_fov + speed_fov * minf(velocity.length() / boost_speed, 1.0), blend)


## look: radians to turn. stick: movement input. boosting: boost held.
## delta: step length in seconds.
func _fly_assisted(look: Vector2, stick: Vector3, boosting: bool, delta: float) -> void:
	yaw = wrapf(yaw - look.x, -PI, PI)
	pitch = clampf(pitch + look.y, -MAX_PITCH, MAX_PITCH)
	# bank_target: lean into strafes and into turns.
	var bank_target: float = clampf(-stick.x * 0.3 - look.x / delta * Engine.time_scale * 0.12, -max_bank, max_bank)
	bank = lerpf(bank, bank_target, 1.0 - exp(-7.0 * delta))
	basis = Basis.from_euler(Vector3(pitch, yaw, bank))
	# aim: the view direction without the lean, so banking never pushes sideways.
	var aim: Basis = Basis.from_euler(Vector3(pitch, yaw, 0.0))
	# wish: requested direction in world space. Up and down ignore where you look.
	var wish: Vector3 = aim * Vector3(stick.x, 0.0, stick.z) + Vector3.UP * stick.y
	# speed: top speed right now in m/s.
	var speed: float = boost_speed if boosting else cruise_speed
	velocity = velocity.lerp(wish.limit_length() * speed, 1.0 - exp(-response * delta))


## Same parameters as _fly_assisted. The mouse rolls and pitches, A and D yaw,
## W and S are the throttle.
func _fly_acro(look: Vector2, stick: Vector3, boosting: bool, delta: float) -> void:
	yaw = wrapf(yaw - stick.x * stick_rate * delta / Engine.time_scale, -PI, PI)
	pitch = clampf(pitch + look.y, -MAX_PITCH, MAX_PITCH)
	bank = clampf(bank * exp(-acro_leveling * delta) - look.x, -acro_max_roll, acro_max_roll)
	basis = Basis.from_euler(Vector3(pitch, yaw, bank))
	# throttle: -1 cuts the motors, 0 hovers when level, 1 is full power.
	var throttle: float = clampf(stick.y - stick.z, -1.0, 1.0)
	# thrust: motor acceleration in m/s².
	var thrust: float = remap(throttle, 0.0, 1.0, gravity, acro_thrust) if throttle > 0.0 else gravity * (1.0 + throttle)
	if boosting:
		thrust += acro_boost
	velocity += (basis.y * thrust + Vector3.DOWN * gravity) * delta
	velocity *= exp(-acro_drag * delta)


## Where missions take the player to be, in world space.
func post() -> Vector3:
	return gunship.centre + Vector3.UP * Gunship.POST_HEIGHT if gunship.on else global_position


## True when the drone is within a distance of a place, or the gunship is over it.
## at: the place, in world space. radius: that distance in metres.
func is_near(at: Vector3, radius: float) -> bool:
	return gunship.is_over(at, radius) if gunship.on else global_position.distance_to(at) <= radius


## Moves the drone, then bounces and damages it on hard contact.
func _move_and_crash() -> void:
	# before: velocity going into the step; move_and_slide removes the part into the wall.
	var before: Vector3 = velocity
	move_and_slide()
	if get_slide_collision_count() == 0:
		return
	# normal: direction pointing away from the surface.
	var normal: Vector3 = get_slide_collision(0).get_normal()
	# impact: speed into the surface in m/s.
	var impact: float = -before.dot(normal)
	if impact > safe_impact_speed:
		velocity = before.bounce(normal) * 0.4
		take_damage((impact - safe_impact_speed) * impact_damage)


## Mends the hull once the drone has stayed out of trouble for a while.
## delta: seconds since the last physics step.
func _repair(delta: float) -> void:
	unhurt_time += delta
	if active and health < max_health and unhurt_time >= repair_delay:
		health = minf(health + repair_rate * delta, max_health)
		Events.player_health_changed.emit(health, max_health)


## Reads the strongest jammer and reports changes.
func _update_jamming() -> void:
	# strength: strongest jamming found this step.
	var strength: float = 0.0
	# jammer: one jammer in the level.
	for jammer in get_tree().get_nodes_in_group("jammers"):
		# Jammers point at low flyers; the gunship is out of their reach.
		if gunship.on:
			break
		strength = maxf(strength, jammer.jam_strength_at(global_position))
	strength = clampf(strength, 0.0, 1.0)
	if not is_equal_approx(strength, jamming):
		jamming = strength
		Events.jamming_changed.emit(jamming)


## Takes the heading from the attitude the mission spawned the drone with.
func _read_heading() -> void:
	# angles: pitch, yaw and roll in radians.
	var angles: Vector3 = basis.get_euler()
	pitch = angles.x
	yaw = angles.y
	bank = angles.z
