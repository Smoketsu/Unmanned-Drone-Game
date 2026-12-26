extends AudioStreamPlayer
## The gunship crew on the radio: reacts to the fight with short spoken lines and
## sends each one's words to the HUD as a subtitle. generate_radio.py makes the
## voices; its LINES and the ones here must have the same names and words.

## What the crew can say. Key: name of the file in audio/radio. Value: the words.
const LINES: Dictionary[StringName, String] = {
	&"on_station": "Gunship on station. Cleared to engage.",
	&"drone": "Copy. Drone is yours.",
	&"kill_1": "Good kill.",
	&"kill_2": "Target down.",
	&"kill_3": "Good hit. Good hit.",
	&"kill_4": "That's a hit. Keep it coming.",
	&"many_1": "Multiple targets down. Nice shooting.",
	&"many_2": "Good effect on target.",
	&"loaded": "One oh five is up.",
	&"missile": "Missile launch! Take out that launcher.",
	&"hurt": "We're taking hits up here.",
}
## Seconds to collect kills before commenting on them.
const KILL_WAIT: float = 0.7
## Shortest time in seconds between two comments on kills.
const KILL_PAUSE: float = 5.0
## Shortest time in seconds between two warnings.
const WARN_PAUSE: float = 12.0
## Share of the hull below which the crew worries.
const LOW_HULL: float = 0.4

## True while the player is at the cannons.
var on: bool = false
## Kills not yet commented on, and seconds until they are.
var kills: int = 0
var kill_left: float = 0.0
## Seconds until the next comment on kills, and until the next warning, may come.
var kill_pause: float = 0.0
var warn_pause: float = 0.0


func _ready() -> void:
	Events.gunship_changed.connect(_on_changed)
	Events.enemy_killed.connect(_on_enemy_killed)
	Events.enemy_fired.connect(_on_enemy_fired)
	Events.player_health_changed.connect(_on_health)
	# gun: the cannon that finished reloading; only the biggest is worth a word.
	Events.gunship_loaded.connect(func(gun: int) -> void:
		if gun == 2 and not playing:
			_say(&"loaded"))
	Events.menu_requested.connect(_silence)
	# _success, _reason: the result, not needed here.
	Events.mission_ended.connect(func(_success: bool, _reason: String) -> void: _silence())
	# paused: the new pause state.
	Events.pause_changed.connect(func(paused: bool) -> void:
		if paused:
			stop())


## delta: seconds since the last frame.
func _process(delta: float) -> void:
	if get_tree().paused:
		return
	kill_pause -= delta
	warn_pause -= delta
	if kills == 0:
		return
	kill_left -= delta
	if kill_left > 0.0:
		return
	if kill_pause <= 0.0 and not playing:
		kill_pause = KILL_PAUSE
		_say(StringName("many_%d" % randi_range(1, 2) if kills >= 3 else "kill_%d" % randi_range(1, 4)))
	kills = 0


## line: a key of LINES. Interrupts whatever is being said.
func _say(line: StringName) -> void:
	stream = load("res://audio/radio/%s.ogg" % line)
	play()
	Events.radio_said.emit(LINES[line])


func _silence() -> void:
	on = false
	kills = 0
	stop()


## now_on: true when the player takes the cannons.
func _on_changed(now_on: bool) -> void:
	_silence()
	on = now_on
	_say(&"on_station" if on else &"drone")


## _enemy: the enemy just destroyed.
func _on_enemy_killed(_enemy: Node3D) -> void:
	if on:
		kills += 1
		kill_left = KILL_WAIT


## enemy: the enemy that fired.
func _on_enemy_fired(enemy: Node3D) -> void:
	if on and warn_pause <= 0.0 and enemy is Enemy and enemy.homing > 0.0:
		warn_pause = WARN_PAUSE
		_say(&"missile")


## current: hull points left. maximum: hull points when undamaged.
func _on_health(current: float, maximum: float) -> void:
	if on and warn_pause <= 0.0 and current > 0.0 and current < maximum * LOW_HULL:
		warn_pause = WARN_PAUSE
		_say(&"hurt")
