class_name BulletTime
extends Node
## The drone's bullet time ability. While it runs, the whole world, this drone
## included, moves at slow_scale speed, but player.gd keeps aiming at full speed.
## A charge drains in real seconds while it runs and refills while it is off.

## Speed of the game while active; 1 is normal.
@export var slow_scale: float = 0.3
## Real seconds a full charge lasts.
@export var drain_time: float = 4.0
## Seconds an empty charge takes to refill.
@export var refill_time: float = 14.0
## Share of a full charge needed to start, so an empty meter cannot flicker on and off.
@export var min_charge: float = 0.25

## Charge left, 0 to 1.
var charge: float = 1.0
## True while time is slowed.
var active: bool = false

## The drone this ability belongs to.
@onready var player: Player = owner


func _ready() -> void:
	# _title: the mission's name, not needed here.
	Events.mission_started.connect(func(_title: String) -> void: _report())
	# _success, _reason: the result, not needed here.
	Events.mission_ended.connect(func(_success: bool, _reason: String) -> void: _set_active(false))


## The slowdown is global, so it must not outlive the drone on a restart or quit.
func _exit_tree() -> void:
	_set_active(false)


## delta: seconds of game time since the last physics step.
func _physics_process(delta: float) -> void:
	if Input.is_action_just_pressed("bullet_time") and player.active:
		_set_active(not active and charge >= min_charge)
	# before: charge at the start of this step, to report only changes.
	var before: float = charge
	if active:
		# Dividing by the time scale turns game seconds back into real ones.
		charge = maxf(charge - delta / Engine.time_scale / drain_time, 0.0)
		if charge == 0.0:
			_set_active(false)
	else:
		charge = minf(charge + delta / refill_time, 1.0)
	if charge != before:
		_report()


## on: whether time should be slowed.
func _set_active(on: bool) -> void:
	if on == active:
		return
	active = on
	Engine.time_scale = slow_scale if on else 1.0
	_report()


func _report() -> void:
	Events.bullet_time_changed.emit(charge, active, charge >= min_charge)
