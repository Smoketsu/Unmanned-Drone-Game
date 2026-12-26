class_name TouchControls
extends Control
## On-screen controls for phones, drawn over the HUD. The left half of the screen
## is a movement stick that appears under the thumb; dragging anywhere else aims.
## Everything goes through the normal input actions and Player.mouse_step, so the
## drone does not know it is being flown by touch.

## Main colour of the controls.
const CYAN: Color = Color(0.3, 0.95, 1.0)
## Pixels from the stick's centre that count as full speed.
const STICK_RADIUS: float = 70.0
## Pixels from the stick's centre beyond which boost comes on.
const BOOST_RADIUS: float = 105.0
## Mouse pixels per pixel of finger movement.
const LOOK_GAIN: float = 2.2
## How much larger than its drawing a button's touch area is.
const TOUCH_SLACK: float = 1.2
## Where the stick rests, in pixels from the bottom left corner.
const STICK_HOME: Vector2 = Vector2(150, -140)
## The stick's actions, all let go together.
const STICK_ACTIONS: Array[StringName] = [
	&"move_left", &"move_right", &"move_forward", &"move_back", &"boost"]
## Values of a button's "in".
const DRONE: int = 1
const GUNSHIP: int = 2
const BOTH: int = 3
## The buttons. action: input action. label: text on it. corner: screen corner it is
## measured from, 0 or 1 per axis. at: offset of its centre from there in pixels.
## radius: size in pixels. tap: true to send one event instead of holding the action.
## in: where it shows, in the DRONE, in the GUNSHIP or in BOTH.
const BUTTONS: Array[Dictionary] = [
	{"action": &"fire", "label": "FIRE", "corner": Vector2(1, 1), "at": Vector2(-150, -110), "radius": 60.0, "tap": false, "in": BOTH},
	{"action": &"move_up", "label": "UP", "corner": Vector2(1, 1), "at": Vector2(-50, -240), "radius": 36.0, "tap": false, "in": DRONE},
	{"action": &"move_down", "label": "DOWN", "corner": Vector2(1, 1), "at": Vector2(-50, -152), "radius": 36.0, "tap": false, "in": DRONE},
	{"action": &"reload", "label": "LOAD", "corner": Vector2(1, 1), "at": Vector2(-260, -60), "radius": 34.0, "tap": false, "in": BOTH},
	{"action": &"bullet_time", "label": "SLOW", "corner": Vector2(1, 1), "at": Vector2(-262, -148), "radius": 34.0, "tap": false, "in": DRONE},
	{"action": &"missile", "label": "MSL", "corner": Vector2(1, 1), "at": Vector2(-238, -230), "radius": 34.0, "tap": false, "in": DRONE},
	{"action": &"bomb", "label": "BOMB", "corner": Vector2(1, 1), "at": Vector2(-142, -238), "radius": 34.0, "tap": false, "in": DRONE},
	{"action": &"next_target", "label": "NEXT", "corner": Vector2(1, 1), "at": Vector2(-346, -104), "radius": 32.0, "tap": false, "in": DRONE},
	{"action": &"gun_1", "label": "25 MM", "corner": Vector2(1, 1), "at": Vector2(-262, -148), "radius": 38.0, "tap": false, "in": GUNSHIP},
	{"action": &"gun_2", "label": "40 MM", "corner": Vector2(1, 1), "at": Vector2(-190, -222), "radius": 38.0, "tap": false, "in": GUNSHIP},
	{"action": &"gun_3", "label": "105 MM", "corner": Vector2(1, 1), "at": Vector2(-90, -236), "radius": 38.0, "tap": false, "in": GUNSHIP},
	{"action": &"gunship", "label": "GUNSHIP", "corner": Vector2(0, 0), "at": Vector2(66, 184), "radius": 38.0, "tap": true, "in": BOTH},
	# Kept away from the pause button, so a hurried thumb does not change the flight mode.
	{"action": &"toggle_acro", "label": "MODE", "corner": Vector2(1, 0), "at": Vector2(-210, 42), "radius": 30.0, "tap": true, "in": DRONE},
	{"action": &"pause", "label": "II", "corner": Vector2(1, 0), "at": Vector2(-46, 42), "radius": 30.0, "tap": true, "in": BOTH},
]

## True while the player uses a touchscreen rather than a mouse. ui.gd sets it;
## core/main.gd reads it, because phones cannot capture a mouse.
static var in_use: bool = false

## What each finger on the glass does. Key: finger number. Value: index into
## BUTTONS, or STICK or LOOK.
var fingers: Dictionary[int, int] = {}
## Values in fingers for the stick and for aiming.
const STICK: int = -1
const LOOK: int = -2
## Where the player is: DRONE or GUNSHIP.
var place: int = DRONE
## Centre of the stick while a thumb is on it.
var stick_centre: Vector2 = Vector2.ZERO
## Thumb position relative to stick_centre, in pixels.
var stick_offset: Vector2 = Vector2.ZERO


func _ready() -> void:
	visibility_changed.connect(_on_visibility_changed)
	_on_visibility_changed()
	# on: true when the player takes the gunship's cannons.
	Events.gunship_changed.connect(func(on: bool) -> void:
		# A held button may be gone in the new layout.
		_release_all()
		place = GUNSHIP if on else DRONE)


## button: an entry of BUTTONS. Returns whether it can be used now.
func _shows(button: Dictionary) -> bool:
	# The ability behind a button may not be in the game yet.
	return button["in"] & place != 0 and InputMap.has_action(button["action"])


## Only flying uses raw touches; the menus need touches turned into mouse clicks.
func _on_visibility_changed() -> void:
	# Without this every tap would also be a left click, which fires the gun.
	Input.emulate_mouse_from_touch = not is_visible_in_tree()
	_release_all()
	# Throw away how the phone moved while the game was paused.
	TiltAim.take()


## what: engine notification id. The browser never reports fingers lifted in another app.
func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_release_all()
	elif what == NOTIFICATION_EXIT_TREE:
		Input.emulate_mouse_from_touch = true
		_release_all()


## event: any input, before the menus see it.
func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event is InputEventScreenTouch:
		if event.pressed:
			_press(event.index, event.position)
		else:
			_release(event.index)
		accept_event()
	elif event is InputEventScreenDrag and fingers.has(event.index):
		# role: what this finger does.
		var role: int = fingers[event.index]
		if role == STICK:
			_move_stick(event.position)
		elif role == LOOK or BUTTONS[role]["action"] == &"fire":
			# Dragging on the fire button aims too, so one thumb can do both.
			_look(event.relative * LOOK_GAIN)
		accept_event()


## finger: its number. at: where it touched.
func _press(finger: int, at: Vector2) -> void:
	# A lift the browser forgot to report must not leave the old action held.
	_release(finger)
	# i: button number.
	for i in BUTTONS.size():
		if not _shows(BUTTONS[i]):
			continue
		if at.distance_to(_spot(BUTTONS[i])) <= BUTTONS[i]["radius"] * TOUCH_SLACK:
			fingers[finger] = i
			if BUTTONS[i]["tap"]:
				_tap(BUTTONS[i]["action"])
			else:
				Input.action_press(BUTTONS[i]["action"])
			return
	if at.x < size.x * 0.45 and not fingers.values().has(STICK):
		fingers[finger] = STICK
		stick_centre = at
		_move_stick(at)
	else:
		fingers[finger] = LOOK


## finger: the number of the finger that lifted.
func _release(finger: int) -> void:
	if not fingers.has(finger):
		return
	# role: what this finger did.
	var role: int = fingers[finger]
	fingers.erase(finger)
	if role == STICK:
		stick_offset = Vector2.ZERO
		# action: one direction of the stick, or boost.
		for action in STICK_ACTIONS:
			Input.action_release(action)
	# Another finger may still hold the same button.
	elif role != LOOK and not BUTTONS[role]["tap"] and not fingers.values().has(role):
		Input.action_release(BUTTONS[role]["action"])


func _release_all() -> void:
	# finger: each finger still down.
	for finger: int in fingers.keys():
		_release(finger)


## at: where the thumb is now.
func _move_stick(at: Vector2) -> void:
	stick_offset = at - stick_centre
	# push: stick position, each axis -1 to 1.
	var push: Vector2 = (stick_offset / STICK_RADIUS).limit_length()
	# Small wobbles of a resting thumb are not movement.
	if push.length() < 0.15:
		push = Vector2.ZERO
	_hold(&"move_left", -push.x)
	_hold(&"move_right", push.x)
	_hold(&"move_forward", -push.y)
	_hold(&"move_back", push.y)
	_hold(&"boost", 1.0 if stick_offset.length() > BOOST_RADIUS else 0.0)


## action: input action. strength: 0 to 1; zero or less lets go.
func _hold(action: StringName, strength: float) -> void:
	if strength > 0.0:
		Input.action_press(action, strength)
	else:
		Input.action_release(action)


## Sends a full press and release, for actions that are read as events.
## action: input action.
func _tap(action: StringName) -> void:
	# down: true for the press, then false for the release.
	for down: bool in [true, false]:
		# event: the made-up key press.
		var event: InputEventAction = InputEventAction.new()
		event.action = action
		event.pressed = down
		Input.parse_input_event(event)


## step: how far to turn the view, in mouse pixels.
func _look(step: Vector2) -> void:
	# player: the drone, or null between missions.
	var player: Player = get_tree().get_first_node_in_group("player")
	if player:
		player.mouse_step += step


## button: an entry of BUTTONS. Returns its centre on the screen.
func _spot(button: Dictionary) -> Vector2:
	return size * button["corner"] + button["at"]


## _delta: seconds since the last frame, unused.
func _process(_delta: float) -> void:
	if not is_visible_in_tree():
		return
	# turn: radians the phone asks the view to turn, x right and y up.
	var turn: Vector2 = TiltAim.take()
	# player: the drone, or null between missions.
	var player: Player = get_tree().get_first_node_in_group("player")
	if player and turn != Vector2.ZERO:
		_look(Vector2(turn.x, -turn.y) / player.mouse_sensitivity)
	queue_redraw()


func _draw() -> void:
	# held: true while a thumb is on the stick.
	var held: bool = fingers.values().has(STICK)
	# centre: middle of the stick.
	var centre: Vector2 = stick_centre if held else Vector2(0, size.y) + STICK_HOME
	# boosting: true while the thumb is past the outer ring.
	var boosting: bool = stick_offset.length() > BOOST_RADIUS
	draw_circle(centre, STICK_RADIUS, Color(CYAN, 0.08))
	draw_arc(centre, STICK_RADIUS, 0.0, TAU, 40, Color(CYAN, 0.5), 2.0, true)
	draw_arc(centre, BOOST_RADIUS, 0.0, TAU, 48, Color(CYAN, 0.9 if boosting else 0.2), 2.0, true)
	draw_circle(centre + stick_offset.limit_length(BOOST_RADIUS), 30.0, Color(CYAN, 0.5 if held else 0.25))
	_text(centre + Vector2(0, -STICK_RADIUS - 12), "BOOST", 0.9 if boosting else 0.5)
	# i: button number.
	for i in BUTTONS.size():
		if not _shows(BUTTONS[i]):
			continue
		# at: the button's centre.
		var at: Vector2 = _spot(BUTTONS[i])
		# down: true while a finger is on it.
		var down: bool = fingers.values().has(i)
		draw_circle(at, BUTTONS[i]["radius"], Color(CYAN, 0.45 if down else 0.12))
		draw_arc(at, BUTTONS[i]["radius"], 0.0, TAU, 40, Color(CYAN, 0.7), 2.0, true)
		_text(at, "DRONE" if BUTTONS[i]["action"] == &"gunship" and place == GUNSHIP else BUTTONS[i]["label"], 1.0)


## at: middle of the text. text: what to write. alpha: opacity, 0 to 1.
func _text(at: Vector2, text: String, alpha: float) -> void:
	draw_string(get_theme_default_font(), at + Vector2(-60, 6), text,
		HORIZONTAL_ALIGNMENT_CENTER, 120, 17, Color(1, 1, 1, alpha))
