# Models

These are **stand-ins**: simple models made by our own script. Astra's versions will replace them under the same file names.
Every `.glb` faces -Z, in metres. The two drones and the gun have their middle at the origin, everything else stands on it.

| Model | Size (wide x tall x long, m) | What the game can use |
| --- | --- | --- |
| `player_drone` | 0.90 x 0.16 x 0.84 | |
| `player_gun` | 0.25 x 0.32 x 1.00 | Muzzles at x = -0.056 and 0.036, y = 0.02, z = -0.5 |
| `enemy_drone` | 1.20 x 0.42 x 1.00 | Muzzle at y = -0.115, z = -0.5 |
| `turret` | 1.40 x 2.00 x 1.92 | `Yaw` turns about Y. Its child `Pitch` turns about X. Muzzles, measured from `Pitch`: x = ±0.085, z = -1.1 |
| `jammer_tower` | 2.60 x 9.00 x 2.60 | `Spin` turns about Y |
| `ruin_tower` | 14 x 40 x 14, plus rubble | A drone can fly through the open floors. |
| `ruin_block` | 18 x 11 x 12, plus rubble | Doors at the front and the back. |
| `wreck` | 2.7 x 2.7 x 6.7, plus a loose wheel | |
| `soldier_rifleman`, `soldier_gunner`, `soldier_rocketeer`, `soldier_sniper` | about 1.8 tall | One shared 14-bone skeleton. Animations `idle` 2 s, `run` 0.6 s, `shoot` 0.4 s (two rounds), `death` 1.2 s. The feet match a running speed of about 3.3 m/s |

`ruin_tower`, `ruin_block` and `wreck` have no collision shapes in the file. `levels/battlefield.gd` builds them from the
model's own triangles, so keep each of these three under 5,000 triangles.

## After adding or replacing a model

1. Delete the old model's `<name>_*.jpg` and `.jpg.import`, then let Godot import: `godot --headless --path . --import`
2. Godot stores textures without loss, about seven times too big for a web download. Set them to lossy, then import again:
   `sed -i 's/compress\/mode=0/compress\/mode=1/;s/compress\/lossy_quality=.*/compress\/lossy_quality=0.8/;s/detect_3d\/compress_to=1/detect_3d\/compress_to=0/' assets/models/*.jpg.import`
3. Check sizes, triangles, textures, moving parts and animations: `godot --headless --path . -s res://assets/models/check_models.gd`
