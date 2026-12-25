extends Node
## Root of the game: swaps between the menu and a mission, spawns the player,
## and owns pausing and mouse capture.

## The player drone scene, spawned at the mission's PlayerSpawn marker.
const PLAYER_SCENE: PackedScene = preload("res://player/player.tscn")
## Scenes owned by other folders. Each is added at startup when it exists, and
## stays loaded for the whole game, reacting to the Events signals.
const OPTIONAL_SCENES: Array[String] = [
	"res://ui/ui.tscn",
	"res://audio/audio.tscn",
]

## The running mission scene, or null in the menu.
var mission: Node3D = null
## True from mission start until mission_ended; pausing only works then.
var playing: bool = false
## True after a resume request, until the browser really grants mouse capture.
var waiting_for_mouse: bool = false


func _ready() -> void:
	# Main must keep running while the tree is paused, or it could not unpause.
	process_mode = Node.PROCESS_MODE_ALWAYS
	Events.mission_requested.connect(start_mission)
	Events.menu_requested.connect(return_to_menu)
	Events.resume_requested.connect(request_resume)
	Events.mission_ended.connect(_on_mission_ended)
	# path: one optional scene to load.
	for path in OPTIONAL_SCENES:
		if ResourceLoader.exists(path):
			add_child((load(path) as PackedScene).instantiate())
	# Without a menu there is nothing to click, so go straight into a mission.
	if not ResourceLoader.exists(OPTIONAL_SCENES[0]):
		start_mission(MissionList.MISSIONS[0]["scene"])


## Loads a mission, replacing any current one.
## scene_path: res:// path of the mission scene.
func start_mission(scene_path: String) -> void:
	_clear_mission()
	mission = (load(scene_path) as PackedScene).instantiate()
	mission.process_mode = Node.PROCESS_MODE_PAUSABLE
	# player: the new drone. It is added inside the mission, so it is freed with it.
	var player: Node3D = PLAYER_SCENE.instantiate()
	Campaign.fit(player)
	# spawn: where the drone starts; the mission's origin when there is no marker.
	var spawn: Node3D = mission.get_node_or_null("PlayerSpawn")
	if spawn:
		player.transform = spawn.transform
	mission.add_child(player)
	add_child(mission)
	playing = true
	_set_paused(false)
	if not TouchControls.in_use:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	# title: the mission's name from the list, or the scene name if unlisted.
	var title: String = mission.name
	# entry: one mission in the list.
	for entry in MissionList.MISSIONS:
		if entry["scene"] == scene_path:
			title = entry["title"]
	Events.mission_started.emit(title)


func return_to_menu() -> void:
	_clear_mission()
	_set_paused(false)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


## Asks for the mouse back; _process unpauses once it is captured.
## Phones have no mouse to capture, so there it unpauses at once.
func request_resume() -> void:
	if TouchControls.in_use:
		_set_paused(false)
		return
	waiting_for_mouse = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _process(_delta: float) -> void:
	# Browsers refuse capture for about a second after Esc, so wait for it to be real.
	if waiting_for_mouse and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_set_paused(false)


## event: any input not used by the UI.
func _unhandled_input(event: InputEvent) -> void:
	if not playing:
		return
	if event.is_action_pressed("pause"):
		if not get_tree().paused:
			_pause()
		elif event is InputEventJoypadButton:
			_set_paused(false)
		else:
			request_resume()
	elif event is InputEventMouseButton and event.pressed \
			and not TouchControls.in_use and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		request_resume()


## what: engine notification id. Losing focus must not leave the drone flying.
func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and playing and not get_tree().paused:
		_pause()


func _pause() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_set_paused(true)


## paused: the new pause state.
func _set_paused(paused: bool) -> void:
	waiting_for_mouse = false
	get_tree().paused = paused
	Events.pause_changed.emit(paused)


func _on_mission_ended(_success: bool, _reason: String) -> void:
	playing = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _clear_mission() -> void:
	playing = false
	if mission:
		# Leave the tree now, so the old player is out of its group before the new one spawns.
		remove_child(mission)
		mission.queue_free()
		mission = null
