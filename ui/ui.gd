extends CanvasLayer
## All menus and the HUD. Shows one screen at a time and turns button clicks
## into the Events signals that core/main.gd acts on.

## Seconds the result buttons stay off, so a player still firing or climbing
## does not press one by accident.
const RESULT_LOCK: float = 0.8
## How much larger text and buttons are on a phone.
const TOUCH_SCALE: float = 1.5
## Most pixels the 3D view has from top to bottom on a phone. Phone screens have far
## more than a phone's graphics chip can fill smoothly.
const TOUCH_3D_HEIGHT: float = 720.0
## Replaces the keyboard help on the menu.
const TOUCH_HELP: String = "LEFT THUMB   move, push far to boost
RIGHT THUMB  drag to aim
FIRE         hold, the gun aims itself
MSL / BOMB   missile, bomb
NEXT         next target
SLOW         bullet time
MODE         assisted or acro
GUNSHIP      take the cannons high above
TILT AIM     turn the phone to aim"
## Asks Android for full screen and a sideways picture. iPhones support neither and skip it.
const GO_LANDSCAPE: String = """
if (document.documentElement.requestFullscreen && !document.fullscreenElement)
	document.documentElement.requestFullscreen()
		.then(() => screen.orientation.lock('landscape')).catch(() => {});
"""

## res:// path of the last mission started, for the restart buttons.
var last_mission: String = ""
## True once the phone layout has been applied.
var touch_layout: bool = false
## The screen that the upgrades screen goes back to.
var before_upgrades: Control = null

## The five screens; exactly one is visible.
@onready var hud: Control = $Root/Hud
@onready var menu: Control = $Root/Menu
@onready var pause: Control = $Root/Pause
@onready var result: Control = $Root/Result
@onready var upgrades: Control = $Root/Upgrades
## Holds one button per mission, then the upgrades button.
@onready var mission_buttons: VBoxContainer = $Root/Menu/Columns/Missions/List
## Holds one button per upgrade, in the order of Campaign.UPGRADES.
@onready var upgrade_buttons: GridContainer = $Root/Upgrades/Box/Grid
## Open the upgrades; one on the menu and one on the result screen.
@onready var shop_buttons: Array[Button] = [$Root/Menu/Columns/Missions/List/Shop, $Root/Result/Box/Shop]
## Starts the mission after the one just won.
@onready var next: Button = $Root/Result/Box/Next
## Shows the briefing of the mission under the mouse or keyboard focus.
@onready var briefing: Label = $Root/Menu/Columns/Info/Briefing
## Resume button; its text changes while the browser hands back the mouse.
@onready var resume: Button = $Root/Pause/Box/Resume
## Switches gyro aiming; one on the menu and one on the pause screen.
@onready var tilt_buttons: Array[Button] = [$Root/Menu/Columns/Info/Tilt, $Root/Pause/Box/Tilt]
## Chooses whether missions start in the drone or at the gunship's cannons.
@onready var craft: Button = $Root/Menu/Columns/Info/Craft
## Covers everything while a phone is held upright.
@onready var rotate: Button = $Root/Rotate


func _ready() -> void:
	# mission: one entry of the mission list.
	for mission in MissionList.MISSIONS:
		# button: starts this mission.
		var button := Button.new()
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.pressed.connect(_start.bind(mission["scene"]))
		button.mouse_entered.connect(briefing.set_text.bind(mission["briefing"]))
		button.focus_entered.connect(briefing.set_text.bind(mission["briefing"]))
		mission_buttons.add_child(button)
	mission_buttons.move_child(shop_buttons[0], -1)
	# upgrade: one entry of the upgrade list.
	for upgrade in Campaign.UPGRADES:
		# button: buys one level of this upgrade.
		var button := Button.new()
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.pressed.connect(func() -> void:
			Campaign.buy(upgrade["id"])
			_refresh_campaign())
		upgrade_buttons.add_child(button)
	# button: one of the two upgrades buttons.
	for button in shop_buttons:
		button.pressed.connect(_open_upgrades)
	$Root/Upgrades/Box/Back.pressed.connect(func() -> void: _show(before_upgrades))
	next.pressed.connect(func() -> void: _start(MissionList.MISSIONS[_mission_index() + 1]["scene"]))

	craft.pressed.connect(func() -> void:
		Gunship.preferred = not Gunship.preferred
		_refresh_campaign())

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

	TiltAim.setup()
	# button: one of the two tilt buttons. See TiltAim.press for why it acts on touch down.
	for button in tilt_buttons:
		button.button_down.connect(TiltAim.press)
	rotate.pressed.connect(_go_landscape)
	get_window().size_changed.connect(_check_upright)
	# Other touchscreens, such as laptops, switch over at the first touch instead.
	if OS.has_feature("web_ios") or OS.has_feature("web_android"):
		_set_touch(true)


## Notices whether the player uses a touchscreen or a mouse.
## event: any input.
func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		_set_touch(true)
	# Touches turned into clicks by the engine are not a mouse.
	elif event is InputEventMouseButton and event.device != InputEvent.DEVICE_ID_EMULATION:
		_set_touch(false)


## _delta: seconds since the last frame, unused.
func _process(_delta: float) -> void:
	if TouchControls.in_use:
		# button: one of the two tilt buttons. Its state can change at any time.
		for button in tilt_buttons:
			button.text = TiltAim.label()


## on: true for a touchscreen, false for a mouse.
func _set_touch(on: bool) -> void:
	if on == TouchControls.in_use and on == $Root/Hud/Touch.visible:
		return
	TouchControls.in_use = on
	$Root/Hud/Touch.visible = on
	# button: one of the two tilt buttons.
	for button in tilt_buttons:
		button.visible = on
	if on and not touch_layout:
		_use_touch_layout()
	_check_upright()


## Makes room for thumbs and enlarges the text.
## shortcut: stays until the page reloads, even if a mouse is used later; only
## matters on touchscreen laptops, where it still works.
func _use_touch_layout() -> void:
	touch_layout = true
	get_window().content_scale_factor = TOUCH_SCALE
	_place($Root/Menu/Title, 40, 8, 600, 64)
	$Root/Menu/Title.add_theme_font_size_override("font_size", 48)
	_place($Root/Menu/Subtitle, 42, 66, 700, 94)
	_place($Root/Menu/Columns, 40, 108, -40, -12)
	$Root/Menu/Columns/Info.add_theme_constant_override("separation", 8)
	_place($Root/Upgrades/Box, 40, 12, -40, -12)
	briefing.custom_minimum_size.y = 0.0
	briefing.add_theme_font_size_override("font_size", 16)
	$Root/Menu/Columns/Info/Controls.text = TOUCH_HELP
	$Root/Menu/Columns/Info/Controls.add_theme_font_size_override("font_size", 14)
	# The bottom corners belong to the thumbs, so hull and ammo move to the top.
	# readout: a HUD node that hangs from the bottom of the screen.
	for readout: Control in [hud.get_node("Health"), hud.get_node("HealthBar"), hud.get_node("Ammo"), hud.get_node("Ordnance"),
			hud.get_node("BulletTime"), hud.get_node("BulletTimeBar")]:
		readout.anchor_top = 0.0
		readout.anchor_bottom = 0.0
	_place(hud.get_node("Signal"), 32, 16, 212, 44)
	_place(hud.get_node("Health"), 32, 44, 212, 72)
	_place(hud.get_node("HealthBar"), 32, 78, 212, 90)
	_place(hud.get_node("BulletTime"), 32, 96, 212, 124)
	_place(hud.get_node("BulletTimeBar"), 32, 128, 212, 138)
	_place(hud.get_node("Mode"), -174, 26, -88, 54)
	_place(hud.get_node("Ammo"), -260, 80, -20, 116)
	hud.get_node("Ammo").add_theme_font_size_override("font_size", 28)
	_place(hud.get_node("Ordnance"), -260, 116, -20, 142)
	_place(hud.get_node("Objective"), -180, 16, 180, 76)
	hud.get_node("Objective").add_theme_font_size_override("font_size", 20)


## control: what to move. left, top, right, bottom: its edges in pixels from its anchors.
func _place(control: Control, left: float, top: float, right: float, bottom: float) -> void:
	control.offset_left = left
	control.offset_top = top
	control.offset_right = right
	control.offset_bottom = bottom


## Reacts to the phone being turned: covers the game while it is upright, and
## fits the 3D resolution to the new screen.
func _check_upright() -> void:
	if not TouchControls.in_use:
		rotate.hide()
		return
	# screen: the page's size in real pixels.
	var screen: Vector2 = get_window().size
	get_viewport().scaling_3d_scale = clampf(TOUCH_3D_HEIGHT / minf(screen.x, screen.y), 0.4, 1.0)
	rotate.visible = screen.y > screen.x
	if rotate.visible and hud.visible:
		# press: the same as the player pressing pause.
		var press: InputEventAction = InputEventAction.new()
		press.action = &"pause"
		press.pressed = true
		Input.parse_input_event(press)


func _go_landscape() -> void:
	if OS.has_feature("web_android"):
		JavaScriptBridge.eval(GO_LANDSCAPE, true)


## Runs straight from the click, because browsers only capture the mouse then.
## scene_path: res:// path of the mission scene.
func _start(scene_path: String) -> void:
	last_mission = scene_path
	hud.reset()
	_go_landscape()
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
	if result.visible or upgrades.visible:
		return
	$Root/Result/Box/Title.text = "MISSION COMPLETE" if success else "SIGNAL LOST"
	$Root/Result/Box/Title.add_theme_color_override("font_color",
		Color(0.3, 1.0, 0.7) if success else Color(1.0, 0.25, 0.4))
	# earned: upgrade points this flight brought in.
	var earned: int = Campaign.earned()
	$Root/Result/Box/Reason.text = reason + ("\n+%d upgrade point%s" % [earned, "" if earned == 1 else "s"] if earned else "")
	next.visible = success and _mission_index() + 1 < MissionList.MISSIONS.size()
	_lock_result(true)
	_show(result)
	await get_tree().create_timer(RESULT_LOCK).timeout
	_lock_result(false)
	if result.visible:
		(next if next.visible else $Root/Result/Box/Restart as Button).grab_focus()


## locked: true to switch the result buttons off.
func _lock_result(locked: bool) -> void:
	# button: each button on the result screen.
	for button: Button in result.find_children("*", "Button", true, false):
		button.disabled = locked


## Place in MissionList.MISSIONS of the last mission started, or -1.
func _mission_index() -> int:
	# entry: one mission of the list.
	return MissionList.MISSIONS.find_custom(func(entry: Dictionary) -> bool: return entry["scene"] == last_mission)


func _open_upgrades() -> void:
	before_upgrades = menu if menu.visible else result
	_show(upgrades)


## Writes the current progress on every button and label that shows it.
func _refresh_campaign() -> void:
	# i: place in the mission list, which is also the place of its button.
	for i in MissionList.MISSIONS.size():
		# button: starts this mission.
		var button: Button = mission_buttons.get_child(i)
		button.disabled = not Campaign.is_unlocked(i)
		button.text = MissionList.MISSIONS[i]["title"]
		if button.disabled:
			button.text += "\nLOCKED: win %s first" % MissionList.MISSIONS[i - 1]["title"]
		elif Campaign.is_won(i):
			button.text += "  [WON]"
	craft.text = "FLY: GUNSHIP (tap for drone)" if Gunship.preferred else "FLY: DRONE (tap for gunship)"
	# points: upgrade points ready to spend.
	var points: int = Campaign.points()
	# button: one of the two upgrades buttons.
	for button in shop_buttons:
		button.text = "Upgrades (%d to spend)" % points if points else "Upgrades"
	$Root/Upgrades/Box/Points.text = "POINTS TO SPEND: %d" % points
	$Root/Upgrades/Box/Rules.text = "First win of a mission: +%d. Every %d enemies destroyed: +1, even if you lose." % [
		Campaign.WIN_POINTS, Campaign.KILLS_PER_POINT]
	# i: place in the upgrade list, which is also the place of its button.
	for i in Campaign.UPGRADES.size():
		# upgrade: one entry of the list. level: how often it is bought.
		var upgrade: Dictionary = Campaign.UPGRADES[i]
		var level: int = Campaign.level(upgrade["id"])
		# button: buys one level of it.
		var button: Button = upgrade_buttons.get_child(i)
		button.text = "%s  %d/%d\n%s" % [upgrade["title"], level, Campaign.MAX_LEVEL, upgrade["effect"]]
		button.disabled = points == 0 or level == Campaign.MAX_LEVEL


## screen: the screen to show; the other four are hidden.
func _show(screen: Control) -> void:
	_refresh_campaign()
	# other: each of the five screens.
	for other: Control in [hud, menu, pause, result, upgrades]:
		other.visible = other == screen
	# Focus the first button so keyboard and gamepad work without the mouse.
	# button: a button on the new screen.
	for button: Button in screen.find_children("*", "Button", true, false):
		if not button.disabled:
			button.grab_focus()
			break
