extends Node
## All game sound, driven by the Events signals. Browsers stay silent until the
## first click, which is always a menu button, so nothing extra is needed here.
## Every file is made by generate_sounds.py.

## Played where an enemy is destroyed, and for the player's own drone.
const EXPLOSION: AudioStream = preload("res://audio/explosion.wav")
## Enemy gunfire, played where the enemy is.
const GUN: AudioStream = preload("res://audio/gun.wav")

## Hull points at the last health signal, to tell damage from repair.
var last_health: float = 0.0
## Whether the last ammo signal was during a reload, so its sound plays once.
var was_reloading: bool = false
## True from mission start until it ends; the loops only run then.
var flying: bool = false
## Jamming at the drone, 0 to 1.
var jamming: float = 0.0


func _ready() -> void:
	# _title: the mission's name, not needed for sound.
	Events.mission_started.connect(func(_title: String) -> void: _set_flying(true))
	Events.menu_requested.connect(_set_flying.bind(false))
	Events.mission_ended.connect(func(_success: bool, _reason: String) -> void: _set_flying(false))
	# _paused: the new pause state, which _refresh_loops reads from the tree.
	Events.pause_changed.connect(func(_paused: bool) -> void: _refresh_loops())
	Events.player_fired.connect($Gun.play)
	Events.hit_confirmed.connect(_on_hit)
	Events.player_health_changed.connect(_on_health)
	Events.ammo_changed.connect(_on_ammo)
	Events.jamming_changed.connect(_on_jamming)
	Events.enemy_killed.connect(_on_enemy_killed)
	Events.enemy_fired.connect(_on_enemy_fired)


## Raises the motor's pitch and volume with speed.
func _process(_delta: float) -> void:
	# player: the drone, or null between missions.
	var player: CharacterBody3D = get_tree().get_first_node_in_group("player")
	if player and $Motor.playing:
		# effort: 0 when hovering, 1 at 40 metres per second or more.
		var effort: float = clampf(player.velocity.length() / 40.0, 0.0, 1.0)
		$Motor.pitch_scale = lerpf(0.8, 1.7, effort)
		$Motor.volume_db = lerpf(-20.0, -12.0, effort)


## now_flying: whether a mission is running.
func _set_flying(now_flying: bool) -> void:
	flying = now_flying
	_refresh_loops()


## Starts or stops the motor and static to match the game. They stop when
## paused, because stream_paused leaves them audible in the web build.
func _refresh_loops() -> void:
	# running: whether the player is flying right now.
	var running: bool = flying and not get_tree().paused
	_set_loop($Motor, running)
	_set_loop($Static, running and jamming > 0.01)


## speaker: a looping sound. on: whether it should be playing.
func _set_loop(speaker: AudioStreamPlayer, on: bool) -> void:
	if on and not speaker.playing:
		speaker.play()
	elif not on:
		speaker.stop()


## killed: true when the shot destroyed its target; that hit sounds deeper.
func _on_hit(killed: bool) -> void:
	$Hit.pitch_scale = 0.6 if killed else 1.0
	$Hit.play()


## current: hull points left. _maximum: hull points when undamaged.
func _on_health(current: float, _maximum: float) -> void:
	if current <= 0.0:
		$Death.play()
	elif current < last_health:
		$Hurt.play()
	last_health = current


## _in_magazine: rounds left. _magazine_size: rounds when full.
## reloading: true while a reload is running.
func _on_ammo(_in_magazine: int, _magazine_size: int, reloading: bool) -> void:
	if reloading and not was_reloading:
		$Reload.play()
	was_reloading = reloading


## strength: jamming from 0 (clean) to 1 (signal lost), used as the volume.
func _on_jamming(strength: float) -> void:
	jamming = strength
	$Static.volume_db = linear_to_db(strength * 0.4)
	_refresh_loops()


## enemy: the destroyed enemy, still valid during the signal.
func _on_enemy_killed(enemy: Node3D) -> void:
	_play_at(EXPLOSION, enemy.global_position, randf_range(0.85, 1.15))


## enemy: the enemy that fired one round.
func _on_enemy_fired(enemy: Node3D) -> void:
	# Pitched down, so it is easy to tell from the player's own gun.
	_play_at(GUN, enemy.global_position, randf_range(0.6, 0.7))


## Plays a sound once from a place in the world.
## stream: the sound. at: world position. pitch: 1 is unchanged, lower is deeper.
func _play_at(stream: AudioStream, at: Vector3, pitch: float) -> void:
	# speaker: a one-off node that stays at that place until the sound ends.
	var speaker := AudioStreamPlayer3D.new()
	speaker.stream = stream
	speaker.unit_size = 40.0
	speaker.pitch_scale = pitch
	add_child(speaker)
	speaker.global_position = at
	speaker.finished.connect(speaker.queue_free)
	speaker.play()
