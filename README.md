# Unmanned Drone Game

A cyberpunk FPV drone shooter in Godot 4.8 that runs in the browser.

Run it: open the folder in Godot 4.8 and press F5, or `godot --path .`.

## Controls

| Keys | Assisted mode | Acro mode |
| --- | --- | --- |
| Mouse | Aim | Roll and pitch |
| W / S | Forward / back | Throttle up / cut |
| A / D | Left / right | Yaw |
| Space / C or Q | Up / down | Throttle up / cut |
| Shift | Boost | Extra thrust |
| Left click / R | Fire / reload | Fire / reload |
| G or middle click | Homing missile | Homing missile |
| V | Drop a bomb | Drop a bomb |
| T | Next target | Next target |
| E or right click | Bullet time on / off | Bullet time on / off |
| F | Switch to acro | Switch to assisted |
| X | Go up to the gunship | Go up to the gunship |
| Esc or P | Pause | Pause |

A gamepad works too.

At the gunship's cannons:

| Keys | Touch | What it does |
| --- | --- | --- |
| Mouse | Drag | Move the crosshair. Past the edge it pulls the whole circle along |
| W A S D, Shift | Left thumb | Move the circle, faster |
| Left click | FIRE | Fire the cannon in use |
| 1 / 2 / 3, or T for the next | 25 MM / 40 MM / 105 MM | Pick a cannon |
| R | LOAD | Reload early |
| X (d-pad up on a gamepad) | DRONE | Back to the drone, under the gunship |

The menu button FLY chooses where missions start.

On a phone, held sideways:

| Touch | What it does |
| --- | --- |
| Left thumb | Move. Push past the outer ring to boost. In acro: throttle and yaw |
| Right thumb | Drag to aim. In acro: roll and pitch |
| FIRE | Hold to fire, drag to look round at the same time |
| MSL / BOMB / NEXT | Homing missile, drop a bomb, next target |
| UP / DOWN, LOAD, SLOW, MODE, II | Climb / descend, reload, bullet time, switch flight mode, pause |
| TILT AIM (menu and pause screen) | Turns on gyro aiming, then changes its strength. Turning the phone turns the view |

- The browser gives gyro data only over HTTPS, and iPhones ask for permission first. `ui/tilt_aim.gd` explains how.
- iPhone Safari has no full screen for games. Share > Add to Home Screen opens the game without the browser bars.
- Neither flight mode can flip the drone. `MAX_PITCH`, `acro_max_roll` and `acro_leveling` in `player/player.gd` set how far it leans and how fast acro rolls back to level.
- To add a touch button, add a line to `BUTTONS` in `ui/touch_controls.gd`. A button stays hidden until its input action exists.

No action may use Ctrl: Ctrl+W closes the browser tab.

## Build and test

- Tests: run any scene named `*_test.tscn`, such as `godot --headless --fixed-fps 60 --path . res://tests/flight_test.tscn`. It exits 0 when everything passes.
- Radio voices: `audio/generate_radio.py` makes `audio/radio/` with Kokoro, a voice model under the Apache 2.0 licence. The file says how to run it.
- Sounds: `python3 audio/generate_sounds.py` makes every `.wav` in `audio/` from maths (needs numpy), so no outside sound licence applies. The font is Share Tech Mono, under the SIL Open Font License in `ui/share_tech_mono_LICENSE.txt`.
- Web build: `mkdir -p build/web && godot --headless --path . --export-release Web`, then serve `build/web` over HTTP.
- `.github/workflows/web.yml` does both for every pull request, and publishes `main` to GitHub Pages.

## Shared conventions

**World**
- 1 unit is 1 metre. -Z is forward.
- Ask `TouchControls.in_use` before relying on a mouse: phones cannot capture one.
- The renderer is Compatibility, single-threaded web export. No compute shaders, no C#, no volumetric fog, no SDFGI.
- Physics layers: 1 `world`, 2 `player`, 3 `enemies` (bit values 1, 2, 4).

**Things that can be shot**
- Have `take_damage(amount: float)` and a `died` signal, sent once. See `core/target_dummy.gd`.
- The player is in group `player`. Enemies are in group `enemies`, and also emit `Events.enemy_killed(self)`.
- Jammers are also in group `jammers` and have `jam_strength_at(position: Vector3) -> float`, from 0 to 1. The player polls it and emits `Events.jamming_changed`.

**Talking between folders**
- Use the signals in `core/events.gd`. Each one says who sends it.
- The HUD can also read `velocity`, `global_position` and `global_basis` from the node in group `player`.

**Bullet time**
- `player/bullet_time.gd` sets `Engine.time_scale`, so anything that moves by `delta` slows down by itself, mission timers included.
- Code that must keep real speed, such as aiming and HUD fades, divides `delta` by `Engine.time_scale`.
- Numbers to tune (slowdown, drain, refill, charge needed) are at the top of that file.

**Weapons**
- `weapons/targeting.gd` picks the target and sends `Events.target_locked`. The gun and the missiles read `Targeting.locked()`.
- The lock takes the enemy nearest the crosshair, in any direction, within 130 m and in sight. Jamming shortens the range.
- Looking straight at another enemy for a quarter second moves the lock there. `next_target` moves it one to the right.
- The gun turns in world space, so flying does not disturb it. Rounds on a lock scatter; they scatter less when the target is also near the crosshair.
- Rounds, missiles and bombs are one script, `weapons/projectile.gd`. Their numbers are in `round.tscn`, `missile.tscn` and `bomb.tscn`. Magazine, capacity and refill times are in `gun.gd` and `player/player.tscn`.
- The player's own explosions do not hurt the player.
- An enemy is aimed at through its child named `Shape`; without one, at its origin.

**Gunship**
- `player/gunship.gd` flies the player around a circle 190 m up while it is on, and rests the drone's own weapons. The cannons (shell speed, clip, reload, zoom, spread, shake) are in `GUNS` there; damage and explosion sizes are in `weapons/shell_25.tscn`, `shell_40.tscn` and `shell_105.tscn`.
- `player.gunship.on` tells whether the player is up there. `Events.gunship_changed` tells when that changes.
- Missions must ask `player.post()` and `player.is_near()` where the player is, because the gunship counts by the ground it circles and looks at.
- The picture is `ui/thermal.gdshader`. Enemies are drawn pure green and fire is orange, and it turns those two colours white. Neon boxes go grey through `cold` in `levels/blocks.gdshader`; anything else that glows orange will look hot.
- Only enemies with `anti_air` (turrets and rocketeers) can shoot at it. The others run when shells land near them.
- `audio/radio.gd` decides what the crew says. Its `LINES` must match those in `audio/generate_radio.py`.
- Upgrades change the drone only.

**Speed and difficulty**
- The drone flies at 40 m/s and boosts to 70 m/s (`player/player.gd`).
- `DAMAGE_SCALE` in `enemies/enemy_shots.gd` scales all enemy fire. The hull repairs itself after a few seconds without damage (`repair_delay`, `repair_rate` in `player/player.gd`).

**Missions**
- A mission is a scene with a `Node3D` root and a `Marker3D` child named `PlayerSpawn`, directly under the root. `core/main.gd` loads it and puts the player inside it.
- The mission emits `Events.objective_changed` and, once, `Events.mission_ended(success, reason)`. The player emits a failed `mission_ended` itself when destroyed, so do not send a second one.
- Emit the first objective after `Events.mission_started`, not in `_ready`.
- List it in `missions/mission_list.gd`. The menu reads that list.

**Campaign**
- `core/campaign.gd` (autoload `Campaign`) holds the missions won, the kills and the bought upgrades, and saves them in `user://campaign.cfg`, which browsers keep in IndexedDB.
- A mission unlocks when the one before it in `missions/mission_list.gd` is won.
- The first win of a mission earns 2 points, and every 20 kills earn 1, also in lost missions. An upgrade level costs 1 point.
- To add or tune an upgrade, edit `UPGRADES` in that file. It adds to exported numbers of `player/player.tscn`, so renaming one of those numbers means changing it there too. `tests/campaign_test.gd` checks that all of them exist.
- Every mission must be winnable without upgrades. Tune difficulty with none bought.
- A test that starts `core/main.tscn` must set `Campaign.save_path` first, or it changes your own save.

**Files other folders load by path**

| Path | What |
| --- | --- |
| `ui/ui.tscn` | All menus and the HUD. Added at startup if it exists. Must keep working while paused. |
| `audio/audio.tscn` | All sound. Added at startup if it exists. |
| `enemies/enemy_drone.tscn`, `enemies/turret.tscn`, `enemies/jammer_tower.tscn`, `enemies/soldier_{rifleman,gunner,rocketeer,sniper}.tscn` | Enemies that missions place. |
| `assets/models/{player_gun,enemy_drone,turret,jammer_tower,ruin_tower,ruin_block,wreck,soldier_*}.glb` | Finished models, in metres, facing -Z, origin at the base (at the centre for the gun and drone). |

Put stand-in shapes under a `ModelSlot` node (`core/model_slot.gd`) and set its `model_path`. The stand-ins disappear when the file exists.

**Code**
- Typed GDScript. Every script starts with a `##` description, and every variable, parameter and signal argument is explained.
- Commit the `.uid` and `.import` files Godot generates. `.godot/` is ignored.

## Who owns what

| Folder | Holds |
| --- | --- |
| `project.godot`, `core/`, `player/`, `weapons/`, `.github/` | Main scene, shared scripts, campaign, flight, guns, web export |
| `assets/models/`, `tools/astra/` | Models and the Astra pipeline |
| `levels/`, `missions/` | Battlefields and missions |
| `enemies/` | Enemies and their AI |
| `ui/`, `audio/` | HUD, menus, sound |
