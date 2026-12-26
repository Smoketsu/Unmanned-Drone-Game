extends Control
## The gunship's own HUD: the reticle of the cannon in use, boxes around enemies,
## how the three cannons are loaded, and what the crew says. The parent hud.gd
## still shows the hull, the objective and its markers.

## Colour of everything here, a pale green like an old sight.
const PALE: Color = Color(0.85, 1.0, 0.88)
## Colour of a cannon that is reloading.
const EMPTY: Color = Color(1.0, 0.45, 0.4)
## Seconds the static lasts when the camera link switches over.
const LINK_TIME: float = 0.5
## Seconds a subtitle stays.
const SAID_TIME: float = 3.0
## Half the width and height of the frame around the centre, for each cannon, in pixels.
const FRAMES: Array[Vector2] = [Vector2(70, 50), Vector2(130, 85), Vector2(220, 130)]
## Length of a corner of that frame, in pixels.
const CORNER: float = 34.0
## Drone readouts that hide while this is shown.
const DRONE_READOUTS: Array[String] = ["Ammo", "Ordnance", "BulletTime", "BulletTimeBar", "Mode", "Speed", "Altitude"]

## The crew's last words, and seconds they still show.
var said: String = ""
var said_left: float = 0.0
## Static on the picture and overexposure, both 1 at first and fading to 0.
var noise: float = 0.0
var flash: float = 0.0
## Enemies destroyed since the player took the cannons.
var kills: int = 0

## Turns the 3D view into a thermal picture; shown and hidden with this node.
@onready var thermal: ColorRect = get_node("../Thermal")


func _ready() -> void:
	Events.gunship_changed.connect(_on_changed)
	# text: the words to show.
	Events.radio_said.connect(func(text: String) -> void:
		said = text
		said_left = SAID_TIME)
	# _at: where a shell exploded. radius: its size in metres; only the biggest dazzle the camera.
	Events.player_blast.connect(func(_at: Vector3, radius: float) -> void:
		if radius > 10.0:
			flash = 1.0)
	# _enemy: the enemy just destroyed.
	Events.enemy_killed.connect(func(_enemy: Node3D) -> void: kills += 1)


## on: true when the player takes the cannons.
func _on_changed(on: bool) -> void:
	visible = on
	thermal.visible = on
	# path: one readout of the drone.
	for path in DRONE_READOUTS:
		get_node("../" + path).visible = not on
	noise = 1.0 if on else 0.0
	flash = 0.0
	kills = 0
	if not on:
		said_left = 0.0


## delta: seconds since the last frame.
func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	said_left -= delta
	noise = move_toward(noise, 0.0, delta / LINK_TIME)
	flash = move_toward(flash, 0.0, delta * 3.0)
	# look: the thermal picture's settings.
	var look: ShaderMaterial = thermal.material
	look.set_shader_parameter("noise", noise)
	look.set_shader_parameter("flash", flash)
	queue_redraw()


func _draw() -> void:
	# player: the player at the cannons, or null between missions.
	var player: Player = get_tree().get_first_node_in_group("player") as Player
	if player == null:
		return
	# ship: the gunship. camera: its thermal camera.
	var ship: Gunship = player.gunship
	var camera: Camera3D = player.camera
	# enemy: one enemy in sight. Untyped, because it may have been freed since the last look.
	for enemy: Variant in ship.seen:
		if is_instance_valid(enemy) and enemy.is_in_group("enemies"):
			# at: its place on the screen.
			var at: Vector2 = camera.unproject_position(Targeting.aim_point(enemy))
			draw_rect(Rect2(at - Vector2(9, 9), Vector2(18, 18)), Color(PALE, 0.55), false, 1.5)
	_draw_reticle(ship.gun)
	# phone: true for the thumb layout, which needs the lower corners.
	var phone: bool = TouchControls.in_use
	# i: index of a cannon; the biggest is on top.
	for i in Gunship.GUNS.size():
		_draw_gun(ship, i, Vector2(size.x - 24.0, 92.0 + (2 - i) * 24.0) if phone else Vector2(size.x - 32.0, size.y - 36.0 - i * 32.0), 18 if phone else 22)
	# line: heading, camera angle, distance to the ground and kills.
	var line: String = "WHOT  AZ %03d  EL %02d  RNG %03d M  KILLS %d" % [
		roundi(fposmod(-rad_to_deg(player.yaw), 360.0)), roundi(rad_to_deg(player.pitch)),
		roundi(player.global_position.distance_to(ship.spot)), kills]
	_write(line, Vector2(size.x * 0.5 - 300.0, size.y - 14.0), 600.0, 16, HORIZONTAL_ALIGNMENT_CENTER, PALE)
	if said_left > 0.0:
		_write("\"%s\"" % said, Vector2(size.x * 0.5 - 300.0, size.y - (40.0 if phone else 110.0)), 600.0, 16 if phone else 22, HORIZONTAL_ALIGNMENT_CENTER, PALE)


## Draws the frame and cross. The bigger the cannon, the wider they are.
## gun: index of the cannon in use.
func _draw_reticle(gun: int) -> void:
	# centre: the middle of the screen. frame: half the frame's size.
	var centre: Vector2 = size / 2.0
	var frame: Vector2 = FRAMES[gun]
	# corner: one of the four diagonals.
	for corner: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
		# tip: that corner of the frame.
		var tip: Vector2 = centre + corner * frame
		draw_line(tip, tip - Vector2(corner.x * CORNER, 0), PALE, 2.5)
		draw_line(tip, tip - Vector2(0, corner.y * CORNER * 0.7), PALE, 2.5)
	# side: one of the four directions of the cross, which leaves the centre open.
	for side: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
		draw_line(centre + side * 12.0, centre + side * (side.abs().dot(frame) - 14.0), PALE, 1.5)
	draw_rect(Rect2(centre - Vector2(1.5, 1.5), Vector2(3, 3)), PALE)


## Writes one cannon's name and load. ship: the gunship. i: index of the cannon.
## at: right end of the text's line. font_size: in pixels.
func _draw_gun(ship: Gunship, i: int, at: Vector2, font_size: int) -> void:
	# reloading: true while it cannot fire.
	var reloading: bool = ship.reload_left[i] > 0.0
	# load_text: shots left, or seconds to wait.
	var load_text: String = "%.1f S" % ship.reload_left[i] if reloading else "%02d" % ship.loaded[i]
	# text: the whole line; the cannon in use has an arrow.
	var text: String = "%s%s  %5s" % ["> " if i == ship.gun else "", Gunship.GUNS[i]["name"], load_text]
	_write(text, at - Vector2(300, 0), 300.0, font_size, HORIZONTAL_ALIGNMENT_RIGHT,
		Color(EMPTY if reloading else PALE, 1.0 if i == ship.gun else 0.6))


## Writes a line with a dark edge, readable over white heat.
## text: the words. at: left end of the line. width: room for it. font_size: in pixels.
## side: how it is aligned in that room. colour: of the letters.
func _write(text: String, at: Vector2, width: float, font_size: int, side: HorizontalAlignment, colour: Color) -> void:
	draw_string_outline(get_theme_default_font(), at, text, side, width, font_size, 5, Color(0, 0, 0, colour.a))
	draw_string(get_theme_default_font(), at, text, side, width, font_size, colour)
