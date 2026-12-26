extends Control
## The drone's camera-feed HUD. Text and bars are child nodes; the crosshair,
## horizon line, objective markers, target lock and bomb sight are drawn in _draw because they move
## every frame. All values come from Events and the node in group "player".

## Main HUD colour.
const CYAN: Color = Color(0.3, 0.95, 1.0)
## Warnings: low health, empty magazine, jamming.
const RED: Color = Color(1.0, 0.25, 0.35)
## Objective markers.
const AMBER: Color = Color(1.0, 0.8, 0.25)
## Where a bomb would land.
const ORANGE: Color = Color(1.0, 0.55, 0.2)
## Bullet time while it runs.
const VIOLET: Color = Color(0.7, 0.5, 1.0)
## Gap in pixels between an off-screen marker's arrow and the screen edge.
const MARKER_MARGIN: float = 110.0
## Seconds the brackets take to close in on a new target.
const LOCK_TIME: float = 0.25
## Seconds the hit marker stays visible.
const HIT_TIME: float = 0.18

## Hull points at the last health signal, to tell damage from repair.
var last_health: float = 0.0
## Red edge glow, 1 right after damage and fading to 0.
var damage_glow: float = 0.0
## Seconds left on the hit marker.
var hit_left: float = 0.0
## Whether the current hit marker is for a kill.
var hit_killed: bool = false
## How far the crosshair is spread by firing, 1 right after a shot, fading to 0.
var recoil: float = 0.0
## The enemy the gun is locked on to, or null.
var lock: Node3D = null
## Seconds since the lock moved to this enemy.
var lock_age: float = 0.0
## Text for each launcher, such as "MISSILES 4/4". Key: its kind.
var ordnance: Dictionary[StringName, String] = {}
## Whether there is a bomb to drop; only then the bomb sight shows.
var bomb_ready: bool = false
## Whether bullet time is running.
var slowed: bool = false
## Violet edge glow, fading to 1 in bullet time and back to 0 after it.
var slow_glow: float = 0.0

## Scanlines, damage glow and bullet time glow.
@onready var overlay: ShaderMaterial = $Overlay.material
## Jamming effect; hidden while the link is clean.
@onready var interference: ColorRect = $Interference


func _ready() -> void:
	Events.player_health_changed.connect(_on_health)
	Events.ammo_changed.connect(_on_ammo)
	Events.jamming_changed.connect(_on_jamming)
	Events.bullet_time_changed.connect(_on_bullet_time)
	Events.ordnance_changed.connect(_on_ordnance)
	# target: the enemy the gun now follows, or null.
	Events.target_locked.connect(func(target: Node3D) -> void:
		lock = target
		lock_age = 0.0)
	# acro: true in full-manual flight.
	Events.flight_mode_changed.connect(func(acro: bool) -> void:
		$Mode.text = "ACRO" if acro else "ASSIST")
	# text: the current objective.
	Events.objective_changed.connect(func(text: String) -> void:
		$Objective.text = text)
	Events.player_fired.connect(func() -> void: recoil = 1.0)
	# killed: true when the shot destroyed its target.
	Events.hit_confirmed.connect(func(killed: bool) -> void:
		# A second round on the same frame must not hide the kill marker.
		hit_killed = killed or (hit_killed and hit_left > 0.0)
		hit_left = HIT_TIME)
	reset()


## Puts every readout back to its start value. Call before a mission loads, so
## that values the new player sends while spawning are kept.
func reset() -> void:
	last_health = 0.0
	_on_health(100.0, 100.0)
	$Ammo.text = "-- / --"
	_warn($Ammo, false)
	ordnance.clear()
	$Ordnance.text = ""
	bomb_ready = false
	lock = null
	$Mode.text = "ASSIST"
	$Objective.text = ""
	_on_jamming(0.0)
	_on_bullet_time(1.0, false, true)
	slow_glow = 0.0
	damage_glow = 0.0
	hit_left = 0.0
	recoil = 0.0


## current: hull points left. maximum: hull points when undamaged.
func _on_health(current: float, maximum: float) -> void:
	if current < last_health:
		damage_glow = 1.0
	last_health = current
	$HealthBar.max_value = maximum
	$HealthBar.value = current
	# Round up, so a drone that still flies never reads 0.
	$Health.text = "HULL %d" % ceili(current)
	# low: at or below a quarter health.
	var low: bool = current <= maximum * 0.25
	_warn($Health, low)
	$HealthBar.modulate = RED if low else CYAN


## in_magazine: rounds left. magazine_size: rounds when full.
## reloading: true while a reload is running.
func _on_ammo(in_magazine: int, magazine_size: int, reloading: bool) -> void:
	$Ammo.text = "RELOADING" if reloading else "%02d / %02d" % [in_magazine, magazine_size]
	_warn($Ammo, in_magazine == 0 and not reloading)


## kind: &"missile" or &"bomb". left: number ready to fire. capacity: number when full.
func _on_ordnance(kind: StringName, left: int, capacity: int) -> void:
	# missile: true for missiles, false for bombs.
	var missile: bool = kind == &"missile"
	# text: this launcher's readout; phones have no keys and less room.
	var text: String = ("MSL" if missile else "BOMB") if TouchControls.in_use \
		else ("MISSILES [G]" if missile else "BOMBS [V]")
	ordnance[kind] = "%s %d/%d" % [text, left, capacity]
	$Ordnance.text = ("  " if TouchControls.in_use else "\n").join(ordnance.values())
	if not missile:
		bomb_ready = left > 0


## strength: jamming from 0 (clean) to 1 (signal lost).
func _on_jamming(strength: float) -> void:
	$Signal.text = "SIGNAL %d%%" % roundi((1.0 - strength) * 100.0)
	_warn($Signal, strength > 0.3)
	$Jammed.visible = strength > 0.3
	interference.visible = strength > 0.01
	(interference.material as ShaderMaterial).set_shader_parameter("strength", strength)


## charge: bullet time left, 0 to 1. active: true while time is slowed.
## ready: true when there is enough charge to start it.
func _on_bullet_time(charge: float, active: bool, ready: bool) -> void:
	slowed = active
	$BulletTimeBar.value = charge
	# offer: what to show when it can be used; phones have no E key.
	var offer: String = "BULLET TIME" if TouchControls.in_use else "BULLET TIME [E]"
	$BulletTime.text = "TIME SLOWED" if active else (offer if ready else "RECHARGING")
	# colour: violet while running, cyan when it can start, faded cyan when it cannot.
	var colour: Color = VIOLET if active else (CYAN if ready else Color(CYAN, 0.45))
	$BulletTime.add_theme_color_override("font_color", colour)
	$BulletTimeBar.modulate = colour


## label: the readout to colour. on: true for warning red.
func _warn(label: Label, on: bool) -> void:
	label.add_theme_color_override("font_color", RED if on else CYAN)


## delta: seconds of game time since the last frame.
func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	# Hit marks and glows fade in real time, also while bullet time slows the game.
	delta /= Engine.time_scale
	slow_glow = move_toward(slow_glow, 1.0 if slowed else 0.0, delta * 5.0)
	overlay.set_shader_parameter("slow", slow_glow)
	damage_glow = move_toward(damage_glow, 0.0, delta * 2.0)
	overlay.set_shader_parameter("damage", damage_glow)
	hit_left -= delta
	lock_age += delta
	recoil = move_toward(recoil, 0.0, delta * 8.0)
	# player: the drone, or null between missions.
	var player: CharacterBody3D = get_tree().get_first_node_in_group("player")
	if player:
		# 3.6 turns metres per second into kilometres per hour.
		$Speed.text = "SPD %03d KM/H" % roundi(player.velocity.length() * 3.6)
		$Altitude.text = "ALT %03d M" % roundi(player.global_position.y)
	queue_redraw()


func _draw() -> void:
	# centre: the middle of the screen, where the pilot looks. Shots go there only without a lock.
	var centre: Vector2 = size / 2.0
	# gunship: true at the gunship's cannons, which have their own sight in gunship_hud.gd.
	var gunship: bool = $Gunship.visible
	if not gunship:
		# gap: distance from the centre to the crosshair ticks.
		var gap: float = 8.0 + recoil * 8.0
		draw_circle(centre, 2.0, CYAN)
		# side: one of the four crosshair directions.
		for side: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
			draw_line(centre + side * gap, centre + side * (gap + 10.0), CYAN, 2.0)
	if hit_left > 0.0:
		# corner: one of the four diagonals of the hit marker.
		for corner: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
			draw_line(centre + corner * 10.0, centre + corner * (22.0 if hit_killed else 16.0),
				RED if hit_killed else Color.WHITE, 3.0)
	# camera: the drone's camera, or null between missions.
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	if not gunship:
		_draw_horizon(camera)
	# marker: one place the current objective points at.
	for marker: Node3D in get_tree().get_nodes_in_group("objective_markers"):
		_draw_marker(camera, marker.global_position, AMBER, _draw_diamond)
	if is_instance_valid(lock) and lock.is_in_group("enemies"):
		_draw_marker(camera, Targeting.aim_point(lock), RED, _draw_brackets)
	if bomb_ready and not gunship:
		# launcher: the drone's bomb rack.
		for launcher: Launcher in get_tree().get_nodes_in_group("bomb_sights"):
			_draw_bomb_sight(camera, launcher.impact_point())


## Marks an objective. at: its place on screen. _distance: metres to it, unused.
func _draw_diamond(at: Vector2, _distance: float) -> void:
	draw_polyline([at + Vector2(0, -12), at + Vector2(12, 0), at + Vector2(0, 12),
		at + Vector2(-12, 0), at + Vector2(0, -12)], AMBER, 2.0)


## Marks the locked enemy with four corners that close in on it.
## at: its place on screen. distance: metres to it.
func _draw_brackets(at: Vector2, distance: float) -> void:
	# reach: half the width of the square, larger for a near enemy and for a fresh lock.
	var reach: float = clampf(700.0 / maxf(distance, 1.0), 16.0, 60.0) \
		+ 50.0 * (1.0 - minf(lock_age / LOCK_TIME, 1.0))
	# corner: one of the four diagonals.
	for corner: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
		# tip: the corner itself.
		var tip: Vector2 = at + corner * reach
		draw_line(tip, tip - Vector2(corner.x * reach * 0.5, 0), RED, 3.0)
		draw_line(tip, tip - Vector2(0, corner.y * reach * 0.5), RED, 3.0)


## Draws a ring where a bomb dropped now would land.
## camera: the camera the player sees through. point: that place, or Vector3.INF for none.
func _draw_bomb_sight(camera: Camera3D, point: Vector3) -> void:
	if point == Vector3.INF or camera.is_position_behind(point):
		return
	# at: the place on screen.
	var at: Vector2 = camera.unproject_position(point)
	draw_arc(at, 14.0, 0.0, TAU, 24, Color(ORANGE, 0.85), 2.0, true)
	draw_circle(at, 2.5, ORANGE)


## Draws the artificial horizon: two bars that stay level with the world.
## camera: the camera the player sees through.
func _draw_horizon(camera: Camera3D) -> void:
	# ahead: the view direction flattened onto the ground plane.
	var ahead: Vector3 = -camera.global_basis.z * Vector3(1, 0, 1)
	# Looking almost straight up or down there is no horizon to draw.
	if ahead.length() < 0.2:
		return
	ahead = ahead.normalized()
	# right: level direction to the right of ahead.
	var right: Vector3 = ahead.cross(Vector3.UP)
	# bar: -1 for the left bar, 1 for the right one.
	for bar: float in [-1.0, 1.0]:
		# inner, outer: directions to the two ends of this bar.
		var inner: Vector3 = ahead + right * bar * 0.18
		var outer: Vector3 = ahead + right * bar * 0.4
		if camera.is_position_behind(camera.global_position + inner) \
				or camera.is_position_behind(camera.global_position + outer):
			continue
		draw_line(camera.unproject_position(camera.global_position + inner),
			camera.unproject_position(camera.global_position + outer), Color(CYAN, 0.6), 2.0)


## Marks a place in the world, or draws an arrow at the screen edge toward it.
## camera: the camera the player sees through. target: the place, in world space.
## colour: of the arrow and the distance. symbol: draws the mark, given its place on
## screen and the distance in metres.
func _draw_marker(camera: Camera3D, target: Vector3, colour: Color, symbol: Callable) -> void:
	# distance: metres from the camera to the target.
	var distance: float = camera.global_position.distance_to(target)
	# behind: true when the target is behind the camera, where projecting it flips it.
	var behind: bool = camera.is_position_behind(target)
	# at: where the marker is drawn on screen.
	var at: Vector2 = camera.unproject_position(target)
	# area: the part of the screen markers may use.
	var area: Rect2 = Rect2(Vector2.ZERO, size).grow(-MARKER_MARGIN)
	if not behind and area.has_point(at):
		symbol.call(at, distance)
	else:
		# local: the target seen from the camera; x is right and y is up.
		var local: Vector3 = camera.to_local(target)
		# way: screen direction toward the target; down when it is exactly behind.
		var way: Vector2 = Vector2(local.x, -local.y).normalized()
		if way == Vector2.ZERO:
			way = Vector2.DOWN
		# half: half the size of the usable area.
		var half: Vector2 = area.size / 2.0
		# Stretch the direction until it touches the nearest side of the area.
		at = size / 2.0 + way * minf(half.x / maxf(absf(way.x), 0.001), half.y / maxf(absf(way.y), 0.001))
		# across: the arrow's sideways direction.
		var across: Vector2 = way.orthogonal() * 9.0
		draw_colored_polygon([at + way * 16.0, at + across, at - across], colour)
	# label: the distance as text.
	var label: String = "%d M" % roundi(distance)
	draw_string_outline(get_theme_default_font(), at + Vector2(-60, 34), label,
		HORIZONTAL_ALIGNMENT_CENTER, 120, 18, 4, Color.BLACK)
	draw_string(get_theme_default_font(), at + Vector2(-60, 34), label,
		HORIZONTAL_ALIGNMENT_CENTER, 120, 18, colour)
