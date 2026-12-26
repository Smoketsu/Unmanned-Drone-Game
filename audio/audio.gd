extends Node
## All game sound, driven by the Events signals. Browsers stay silent until the
## first click, which is always a menu button, so nothing extra is needed here.
## Every file is made by generate_sounds.py; radio.gd plays the gunship crew's voices.

## Played where an enemy is destroyed, and for the player's own drone.
const EXPLOSION: AudioStream = preload("res://audio/explosion.wav")
## Enemy gunfire, played where the enemy is.
const GUN: AudioStream = preload("res://audio/gun.wav")

## Pitch of the game's sounds in bullet time; 1 is unchanged, lower is deeper.
const SLOW_PITCH: float = 0.55

## Hull points at the last health signal, to tell damage from repair.
var last_health: float = 0.0
## Whether the last ammo signal was during a reload, so its sound plays once.
var was_reloading: bool = false
## True from mission start until it ends; the loops only run then.
var flying: bool = false
## Jamming at the drone, 0 to 1.
var jamming: float = 0.0
## True while the player is in the gunship rather than the drone.
var in_gunship: bool = false
## Current pitch factor for the game's sounds: 1, or SLOW_PITCH in bullet time.
var time_pitch: float = 1.0


func _ready() -> void:
	# _title: the mission's name, not needed for sound.
	Events.mission_started.connect(func(_title: String) -> void: _set_flying(true))
	Events.menu_requested.connect(_set_flying.bind(false))
	Events.mission_ended.connect(func(_success: bool, _reason: String) -> void: _set_flying(false))
	# _paused: the new pause state, which _refresh_loops reads from the tree.
	Events.pause_changed.connect(func(_paused: bool) -> void: _refresh_loops())
	Events.player_fired.connect($Gun.play)
	Events.ordnance_fired.connect(_on_ordnance_fired)
	Events.player_blast.connect(_on_player_blast)
	# on: true when the player takes the gunship's cannons.
	Events.gunship_changed.connect(func(on: bool) -> void:
		in_gunship = on
		_refresh_loops())
	# gun: which cannon fired, 0 for the smallest.
	Events.gunship_fired.connect(func(gun: int) -> void:
		# speaker: that cannon's sound. No two shots are quite alike.
		var speaker: AudioStreamPlayer = [$Cannon25, $Cannon40, $Cannon105][gun]
		speaker.pitch_scale = randf_range(0.95, 1.05)
		speaker.play())
	# _gun: which cannon finished reloading, not needed here.
	Events.gunship_loaded.connect(func(_gun: int) -> void: $Breech.play())
	# target: the enemy now locked, or null when the lock is lost, which is silent.
	Events.target_locked.connect(func(target: Node3D) -> void:
		if target:
			$Lock.play())
	Events.hit_confirmed.connect(_on_hit)
	Events.player_health_changed.connect(_on_health)
	Events.ammo_changed.connect(_on_ammo)
	Events.jamming_changed.connect(_on_jamming)
	Events.bullet_time_changed.connect(_on_bullet_time)
	Events.enemy_killed.connect(_on_enemy_killed)
	Events.enemy_fired.connect(_on_enemy_fired)


## Raises the motor's pitch and volume with speed.
func _process(_delta: float) -> void:
	# player: the drone, or null between missions.
	var player: CharacterBody3D = get_tree().get_first_node_in_group("player")
	if player and $Motor.playing:
		# effort: 0 when hovering, 1 at full boost, 70 metres per second.
		var effort: float = clampf(player.velocity.length() / 70.0, 0.0, 1.0)
		$Motor.pitch_scale = lerpf(0.8, 1.7, effort) * time_pitch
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
	_set_loop($Motor, running and not in_gunship)
	_set_loop($Engines, running and in_gunship)
	_set_loop($Static, running and jamming > 0.01)


## speaker: a looping sound. on: whether it should be playing.
func _set_loop(speaker: AudioStreamPlayer, on: bool) -> void:
	if on and not speaker.playing:
		speaker.play()
	elif not on:
		speaker.stop()


## kind: &"missile" or &"bomb".
func _on_ordnance_fired(kind: StringName) -> void:
	# speaker: the launch sound of that kind.
	var speaker: AudioStreamPlayer = $Missile if kind == &"missile" else $Bomb
	speaker.play()


## at: where one of the player's missiles, bombs or shells exploded. radius: its size in metres.
func _on_player_blast(at: Vector3, radius: float) -> void:
	if not in_gunship:
		_play_at(EXPLOSION, at, randf_range(0.65, 0.75))
		return
	# From high above only the bass arrives; a bigger explosion is louder and deeper.
	$Rumble.volume_db = -9.0 if radius < 10.0 else 1.0
	$Rumble.pitch_scale = randf_range(1.35, 1.6) if radius < 10.0 else randf_range(0.85, 0.95)
	$Rumble.play()


## killed: true when the shot destroyed its target; that hit sounds deeper.
func _on_hit(killed: bool) -> void:
	$Hit.pitch_scale = (0.6 if killed else 1.0) * time_pitch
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


## _charge: bullet time left. active: true while time is slowed.
## _ready_now: whether it can start.
func _on_bullet_time(_charge: float, active: bool, _ready_now: bool) -> void:
	# pitch: the factor for the new state. The signal also comes for every charge change.
	var pitch: float = SLOW_PITCH if active else 1.0
	if pitch == time_pitch:
		return
	time_pitch = pitch
	# speaker: a sound whose pitch nothing else sets.
	for speaker: AudioStreamPlayer in [$Gun, $Static, $Hurt, $Reload, $Missile, $Bomb]:
		speaker.pitch_scale = pitch
	if active:
		$SlowIn.play()
	elif flying:
		$SlowOut.play()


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
	speaker.pitch_scale = pitch * time_pitch
	add_child(speaker)
	speaker.global_position = at
	speaker.finished.connect(speaker.queue_free)
	speaker.play()
