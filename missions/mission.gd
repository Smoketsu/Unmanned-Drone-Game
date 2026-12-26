class_name Mission
extends Node3D
## Runs a mission: works through its Objective children in order, reports each one
## through Events.objective_changed, and sends Events.mission_ended once.
## The player sends the failed mission_ended itself when it is destroyed.

## Seconds the player may stay outside the combat zone before the signal is lost.
const OUTSIDE_LIMIT: float = 8.0

## Box the player has to stay inside, in world space.
@export var zone: AABB = AABB(Vector3(-250, -20, -250), Vector3(500, 170, 500))
## End-screen sentence for a win.
@export var win_reason: String = "Mission complete."

## Steps still to do; the first is the current one.
var steps: Array[Objective] = []
## Seconds spent outside the zone; resets on return.
var outside: float = 0.0
## True between mission_started and mission_ended.
var running: bool = false
## Last text sent, so the HUD is only told about changes.
var shown: String = ""


func _ready() -> void:
	# One shot: a mission being replaced must not react to the next one starting.
	Events.mission_started.connect(_begin, CONNECT_ONE_SHOT)
	Events.mission_ended.connect(_on_mission_ended)


## _title: the mission's display name, not needed here.
func _begin(_title: String) -> void:
	# child: each spawn or step directly under the mission.
	for child in get_children():
		if child is EnemySpawn:
			child.spawn(self)
		elif child is Objective:
			steps.append(child)
	running = true
	steps[0].start()
	_show(steps[0].label())


## delta: seconds since the last physics step.
func _physics_process(delta: float) -> void:
	if not running:
		return
	# player: the drone, or null once it is gone.
	var player: Node3D = get_tree().get_first_node_in_group("player")
	# step: the current objective.
	var step: Objective = steps[0]
	if step.advance(delta, player):
		step.finish()
		steps.pop_front()
		if steps.is_empty():
			Events.mission_ended.emit(true, win_reason)
			return
		step = steps[0]
		step.start()
	elif step.timed_out():
		Events.mission_ended.emit(false, step.timeout_reason)
		return
	# place: where the player counts as being; for a gunship, the ground it circles.
	var place: Vector3 = Vector3.ZERO
	if player:
		place = player.post() if player is Player else player.global_position
	if player and not zone.has_point(place):
		outside += delta
		if outside >= OUTSIDE_LIMIT:
			Events.mission_ended.emit(false, "Signal lost outside the combat zone.")
			return
		_show("Return to the combat zone (%d)" % ceili(OUTSIDE_LIMIT - outside))
	else:
		outside = 0.0
		_show(step.label())


## text: objective line for the HUD; sent only when it differs from the last one.
func _show(text: String) -> void:
	if text != shown:
		shown = text
		Events.objective_changed.emit(text)


## _success, _reason: the result, not needed here. Also covers the player dying.
func _on_mission_ended(_success: bool, _reason: String) -> void:
	running = false
