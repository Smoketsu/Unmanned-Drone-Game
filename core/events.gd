extends Node
## Global signal bus (autoload name: Events).
## Threads talk to each other through these signals, so no folder needs a
## direct reference into another folder's scenes.

# The signals are emitted from other scripts, so silence "unused signal" here.
@warning_ignore_start("unused_signal")

# --- Mission flow -----------------------------------------------------------

## UI -> Main. Load and start a mission (also used to restart one).
## scene_path: res:// path of the mission scene, from MissionList.MISSIONS.
signal mission_requested(scene_path: String)
## UI -> Main. Drop the current mission and go back to the menu.
signal menu_requested
## UI -> Main. Leave the pause screen.
signal resume_requested
## Main -> everyone. The mission and the player now exist in the tree.
## title: the mission's display name.
signal mission_started(title: String)
## Mission -> UI. text: the current objective, ready to show.
signal objective_changed(text: String)
## Mission -> Main and UI. The mission is over (the player dying also sends it).
## success: true for a win. reason: one short sentence for the end screen.
signal mission_ended(success: bool, reason: String)
## Main -> UI. paused: true while the game is paused.
signal pause_changed(paused: bool)

# --- Player -----------------------------------------------------------------

## current: hull points left. maximum: hull points when undamaged.
signal player_health_changed(current: float, maximum: float)
## in_magazine: rounds left. magazine_size: rounds when full.
## reloading: true while a reload is running.
signal ammo_changed(in_magazine: int, magazine_size: int, reloading: bool)
## The gun fired one round (sound, HUD recoil).
signal player_fired
## The player's round, missile or bomb hit something damageable.
## killed: true when it destroyed at least one.
signal hit_confirmed(killed: bool)
## acro: true in full-manual FPV mode, false in assisted mode.
signal flight_mode_changed(acro: bool)
## strength: radio jamming at the player, 0.0 (clean) to 1.0 (signal lost).
signal jamming_changed(strength: float)
## charge: bullet time left, 0.0 to 1.0. active: true while time is slowed.
## ready: true when there is enough charge to start it.
signal bullet_time_changed(charge: float, active: bool, ready: bool)
## The gun and missiles have a new target. target: the enemy, or null when the lock is lost.
signal target_locked(target: Node3D)
## kind: &"missile" or &"bomb". left: number ready to fire. capacity: number when full.
signal ordnance_changed(kind: StringName, left: int, capacity: int)
## The player launched one (sound). kind: &"missile" or &"bomb".
signal ordnance_fired(kind: StringName)
## One of the player's missiles, bombs or shells exploded (sound, dust). at: world position.
## radius: size of the explosion in metres.
signal player_blast(at: Vector3, radius: float)

# --- Gunship ----------------------------------------------------------------

## on: true when the player takes the gunship's cannons, false when back in the drone.
signal gunship_changed(on: bool)
## A cannon fired one shell (sound). gun: its place in Gunship.GUNS.
signal gunship_fired(gun: int)
## A cannon finished reloading (sound). gun: its place in Gunship.GUNS.
signal gunship_loaded(gun: int)
## Radio -> HUD. The gunship's crew says something. text: the words, for the subtitle.
signal radio_said(text: String)

# --- Enemies ----------------------------------------------------------------

## enemy: the enemy that was destroyed, still valid during the signal.
signal enemy_killed(enemy: Node3D)
## An enemy fired one round (sound). enemy: the shooter.
signal enemy_fired(enemy: Node3D)
