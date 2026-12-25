# Models

Made by Astra with `tools/astra`: `player_drone`, `player_gun`, `enemy_drone`, `turret`, `jammer_tower`, `soldier_rifleman`, `soldier_gunner`.
The others are still **stand-ins**: simple models that Astra's versions will replace under the same file names.
Every `.glb` faces -Z, in metres. The two drones and the gun have their middle at the origin, everything else stands on it.

| Model | Size (wide x tall x long, m) | What the game can use |
| --- | --- | --- |
| `player_drone` | 0.90 x 0.28 x 0.85 | |
| `player_gun` | 0.17 x 0.24 x 1.00 | One muzzle at x = 0, y = 0.02, z = -0.5 |
| `enemy_drone` | 1.25 x 0.34 x 1.14 | |
| `turret` | 1.79 x 2.20 x 2.63 | `Yaw` turns about Y. Its child `Pitch`, 1.55 m up, turns about X. Muzzles, measured from `Pitch`: x = ±0.298, y = 0, z = -1.41 |
| `jammer_tower` | 3.80 x 9.00 x 3.97 | `Spin` turns about Y |
| `ruin_tower` | 14 x 40 x 14, plus rubble | A drone can fly through the open floors. |
| `ruin_block` | 18 x 11 x 12, plus rubble | Doors at the front and the back. |
| `wreck` | 2.7 x 2.7 x 6.7, plus a loose wheel | |
| `soldier_rifleman`, `soldier_gunner` | about 1.8 tall | 17 bones. Animations `idle`, `run`, `shoot` 0.375 s (one round), `death`. The feet match about 3.1 m/s |
| `soldier_rocketeer`, `soldier_sniper` | about 1.8 tall | 14 bones. Animations `idle` 2 s, `run` 0.6 s, `shoot` 0.4 s (two rounds), `death` 1.2 s. The feet match about 3.3 m/s |

`ruin_tower`, `ruin_block` and `wreck` have no collision shapes in the file. `levels/battlefield.gd` builds them from the
model's own triangles, so keep each of these three under 5,000 triangles.

## After adding or replacing a model

1. Delete the old model's `<name>_*.jpg` but keep the `.jpg.import` files, which hold the settings of step 2. Then let Godot import: `godot --headless --path . --import`
2. Godot stores textures without loss, about seven times too big for a web download. Set them to lossy, then import again:
   `sed -i 's/compress\/mode=0/compress\/mode=1/;s/compress\/lossy_quality=.*/compress\/lossy_quality=0.8/;s/detect_3d\/compress_to=1/detect_3d\/compress_to=0/' assets/models/*.jpg.import`
3. Check sizes, triangles, textures, moving parts and animations: `godot --headless --path . -s res://assets/models/check_models.gd`
