extends CanvasLayer
## All menus and the HUD. Shows one screen at a time and turns button clicks
## into the Events signals that core/main.gd acts on.

## Seconds the result buttons stay off, so a player still firing or climbing
## does not press one by accident.
const RESULT_LOCK: float = 0.8

## res:// path of the last mission started, for the restart buttons.
var last_mission: String = ""

## The four screens; exactly one is visible.
@onready var hud: Control = $Root/Hud
@onready var menu: Control = $Root/Menu
@onready var pause: Control = $Root/Pause
@onready var result: Control = $Root/Result
## Holds one button per mission.
@onready var mission_buttons: VBoxContainer = $Root/Menu/Columns/Missions/List
## Shows the briefing of the mission under the mouse or keyboard focus.
@onready var briefing: Label = $Root/Menu/Columns/Info/Briefing
## Resume button; its text changes while the browser hands back the mouse.
@onready var resume: Button = $Root/Pause/Box/Resume


func _ready() -> void:
	# mission: one entry of the mission list.
	for mission in MissionList.MISSIONS:
		# button: starts this mission.
		var button := Button.new()
		button.text = mission["title"]
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.pressed.connect(_start.bind(mission["scene"]))
		button.mouse_entered.connect(briefing.set_text.bind(mission["briefing"]))
		button.focus_entered.connect(briefing.set_text.bind(mission["briefing"]))
		mission_buttons.add_child(button)

	resume.pressed.connect(func() -> void:
		resume.text = "Reconnecting... click again if stuck"
		Events.resume_requested.emit())
	# screen: the two screens that share a restart and a menu button.
	for screen in [pause, result]:
		screen.get_node("Box/Restart").pressed.connect(func() -> void: _start(last_mission))
		screen.get_node("Box/Menu").pressed.connect(_open_menu)
	# button: every button in the game, for the click sound.
	for button in find_children("*", "Button", true, false):
		button.pressed.connect($Click.play)

	# _title: the mission's name, which the HUD does not show.
	Events.mission_started.connect(func(_title: String) -> void: _show(hud))
	Events.pause_changed.connect(_on_pause_changed)
	Events.mission_ended.connect(_on_mission_ended)
	_show(menu)


## Runs straight from the click, because browsers only capture the mouse then.
## scene_path: res:// path of the mission scene.
func _start(scene_path: String) -> void:
	last_mission = scene_path
	hud.reset()
	Events.mission_requested.emit(scene_path)


func _open_menu() -> void:
	Events.menu_requested.emit()
	_show(menu)


## paused: the new pause state.
func _on_pause_changed(paused: bool) -> void:
	if paused:
		resume.text = "Resume"
		_show(pause)
	elif pause.visible:
		_show(hud)


## success: true for a win. reason: one sentence saying why it ended.
func _on_mission_ended(success: bool, reason: String) -> void:
	# The drone can still be shot down behind the result screen; the first result counts.
	if result.visible:
		return
	$Root/Result/Box/Title.text = "MISSION COMPLETE" if success else "SIGNAL LOST"
	$Root/Result/Box/Title.add_theme_color_override("font_color",
		Color(0.3, 1.0, 0.7) if success else Color(1.0, 0.25, 0.4))
	$Root/Result/Box/Reason.text = reason
	_lock_result(true)
	_show(result)
	await get_tree().create_timer(RESULT_LOCK).timeout
	_lock_result(false)
	if result.visible:
		$Root/Result/Box/Restart.grab_focus()


## locked: true to switch the result buttons off.
func _lock_result(locked: bool) -> void:
	$Root/Result/Box/Restart.disabled = locked
	$Root/Result/Box/Menu.disabled = locked


## screen: the screen to show; the other three are hidden.
func _show(screen: Control) -> void:
	# other: each of the four screens.
	for other: Control in [hud, menu, pause, result]:
		other.visible = other == screen
	# Focus the first button so keyboard and gamepad work without the mouse.
	# button: a button on the new screen.
	for button: Button in screen.find_children("*", "Button", true, false):
		if not button.disabled:
			button.grab_focus()
			break
