extends Enemy
## Soldier on foot. Calm: walks its patrol or stands guard. Alert: runs to cover,
## or sidesteps between bursts, and stands still to shoot.
## The scenes soldier_*.tscn are this script with different weapons.

## Running speed in metres per second. 0 means it never leaves its post.
@export var speed: float = 5.0
## How far it will run for cover, in metres.
@export var cover_range: float = 20.0

## Distance to the player in metres beyond which a calm soldier stops moving, to save work.
const SLEEP_DISTANCE: float = 160.0
## Metres fallen below its post after which it counts as dead, so a mission can still end.
const FALL_LIMIT: float = 60.0
## Seconds a body stays on the ground.
const BODY_TIME: float = 5.0
## Ground speed in metres per second at which the "run" animation's feet do not slide.
const RUN_ANIMATION_SPEED: float = 3.1

## Where it was placed.
@onready var home: Vector3 = global_position
## Holds the character model.
@onready var model: Node3D = $Model
## Aiming beam shown while taking aim, or null for soldiers without one.
@onready var laser: Node3D = get_node_or_null("Laser")

## The model's animations, or null while it is a stand-in.
var animations: AnimationPlayer = null
## Where it is walking to, in world space.
var goal: Vector3 = Vector3.ZERO
## True while walking to goal.
var moving: bool = false
## The cover spot it has taken, or null.
var cover: Node3D = null
## True once it has looked for cover during this alert.
var sought_cover: bool = false


func _ready() -> void:
	super()
	animations = shown_model(model).find_child("AnimationPlayer", true, false) as AnimationPlayer
	if animations:
		# looped: an animation that repeats; shoot plays once per round, death once.
		for looped in ["idle", "run"]:
			if animations.has_animation(looped):
				animations.get_animation(looped).loop_mode = Animation.LOOP_LINEAR


## delta: seconds since the last physics step.
func _move(delta: float) -> void:
	# From the gunship everyone is far away but in plain view, so nobody sleeps then.
	if player_distance > SLEEP_DISTANCE and not player_is_high() and not is_alert() and is_on_floor():
		if animations:
			animations.pause()
		return
	if is_alert():
		_fight(delta)
	else:
		_patrol(delta)
	_walk(delta)
	if laser:
		laser.visible = rounds_left > 0
		if laser.visible:
			laser.look_at_from_position(eye(), player.global_position)
			laser.scale.z = eye().distance_to(player.global_position)
	if moving:
		_animate("run")
	else:
		_animate("shoot" if is_alert() else "idle")


## Chooses where to stand while the player is about, and faces it.
## delta: seconds since the last physics step.
func _fight(delta: float) -> void:
	if not sought_cover:
		sought_cover = true
		moving = false
		_take_cover()
	if moving:
		return
	turn_towards(self, last_seen, delta)
	# After a burst, sidestep now and then, unless behind cover.
	if speed > 0.0 and cover == null and rounds_left == 0 and cooldown > 0.5 and randf() < delta:
		# step: 3 to 6 metres to the left or right.
		var step: Vector3 = global_basis.x * randf_range(3.0, 6.0) * (1.0 if randf() < 0.5 else -1.0)
		if _can_walk_to(global_position + step):
			_go_to(global_position + step)


## Runs to the nearest free cover spot in range.
func _take_cover() -> void:
	if speed == 0.0:
		return
	# best: distance in metres to the nearest spot so far.
	var best: float = cover_range
	# spot: a Marker3D standing behind a low wall, placed by the mission.
	for spot: Node3D in get_tree().get_nodes_in_group("cover"):
		# distance: metres to this spot.
		var distance: float = global_position.distance_to(spot.global_position)
		# holder: the soldier already there; a freed one no longer counts.
		var holder: Variant = spot.get_meta("taken_by") if spot.has_meta("taken_by") else null
		if distance < best and not is_instance_valid(holder) and is_clear(eye(), spot.global_position + Vector3.UP * muzzle_height):
			best = distance
			cover = spot
	if cover:
		cover.set_meta("taken_by", self)
		_go_to(cover.global_position)


func _leave_cover() -> void:
	if is_instance_valid(cover):
		cover.remove_meta("taken_by")
	cover = null


## Calm behaviour: walk the patrol, or go back to the post.
## delta: seconds since the last physics step.
func _patrol(delta: float) -> void:
	if sought_cover:
		sought_cover = false
		_leave_cover()
	if moving or speed == 0.0:
		return
	if patrol_points.is_empty():
		if _level_distance(home) > 1.0:
			_go_to(home)
		return
	turn_towards(self, patrol_points[patrol_index], delta)
	if aim_error < AIM_TOLERANCE:
		_go_to(patrol_points[patrol_index])
		patrol_index = (patrol_index + 1) % patrol_points.size()


## target: world position to walk to.
func _go_to(target: Vector3) -> void:
	goal = target
	moving = true


## True when the way is open at chest height and there is ground at the end.
## target: world position to test.
func _can_walk_to(target: Vector3) -> bool:
	return is_clear(global_position + Vector3.UP, target + Vector3.UP) \
		and not is_clear(target + Vector3.UP, target + Vector3.DOWN)


## Distance to a place ignoring height, in metres. target: world position.
func _level_distance(target: Vector3) -> float:
	return Vector2(target.x - global_position.x, target.z - global_position.z).length()


## Moves towards goal and falls to the ground.
## delta: seconds since the last physics step.
func _walk(delta: float) -> void:
	if not moving and is_on_floor():
		return
	velocity.x = 0.0
	velocity.z = 0.0
	if moving:
		# pace: runs when alert, walks on patrol.
		var pace: float = speed if is_alert() else speed * 0.4
		# way: level direction to the goal.
		var way: Vector3 = ((goal - global_position) * Vector3(1, 0, 1)).normalized()
		velocity.x = way.x * pace
		velocity.z = way.z * pace
		turn_towards(self, goal, delta)
	velocity.y -= 9.8 * delta
	move_and_slide()
	if is_on_floor():
		velocity.y = 0.0
	# Arrived, or stopped by a wall: stay here.
	if moving and (_level_distance(goal) < 0.3 or is_on_wall()):
		moving = false
	if global_position.y < home.y - FALL_LIMIT:
		take_damage(health)


## Shoots only when standing still.
func can_shoot() -> bool:
	return super() and not moving


## Fires, and plays the recoil from its start, fast enough to end before the next round.
func _fire_round() -> void:
	super()
	if animations and animations.has_animation("shoot"):
		animations.play("shoot", -1.0, maxf(1.0, animations.get_animation("shoot").length / burst_interval))
		animations.seek(0.0)


## Plays an animation if the model has it.
## title: "idle", "run", "shoot" or "death".
func _animate(title: String) -> void:
	if animations and animations.has_animation(title) and (animations.current_animation != title or not animations.is_playing()):
		# "shoot" starts frozen on its first frame, the aiming pose; _fire_round plays it.
		animations.play(title, 0.15, 0.0 if title == "shoot" else 1.0)
	if animations:
		# Step faster or slower with the ground speed.
		animations.speed_scale = Vector2(velocity.x, velocity.z).length() / RUN_ANIMATION_SPEED if title == "run" else 1.0


## Falls over and lies there for a while.
func _die() -> void:
	_leave_cover()
	if laser:
		laser.hide()
	# fall: the timeline of the body.
	var fall: Tween = create_tween()
	if animations and animations.has_animation("death"):
		_animate("death")
	else:
		fall.tween_property(model, "rotation:x", PI / 2.0, 0.4).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	fall.tween_interval(BODY_TIME)
	fall.tween_callback(queue_free)
