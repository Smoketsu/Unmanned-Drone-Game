# Astra model pipeline

Makes the game's 3D models. Adapted from the fishing game's Astra pipeline.

Astra cannot output a mesh. It writes a Blender script, `build.py` runs that script and takes pictures, and Astra looks
at the pictures and corrects its own work. The result is one `.glb` in `assets/models/`.

## Use

```bash
python tools/astra/astra.py jammer_tower "Cyberpunk jamming mast, 9 m tall" --tris 6000
python tools/astra/astra.py jammer_tower --change "Make the dishes larger"
python tools/astra/astra.py soldier_sniper "Sniper in a hooded cloak" --kind soldier --tris 2900 --size 512
```

| Setting | Meaning | Default |
| --- | --- | --- |
| `name` | File name in `assets/models/`: small letters, digits and `_` | |
| `request` | What to make, with real sizes in metres | |
| `--change TEXT` | Change an existing model instead of starting again | |
| `--picture FILE` | Reference picture, may be repeated | |
| `--kind` | `prop`: origin at the base. `flyer`: origin in the middle, for drones and guns. `soldier`: a person with skeleton and animations | `prop` |
| `--tris N` | Most triangles the model may have | 8000 |
| `--size N` | Texture width in pixels | 1024 |
| `--rounds N` | How often Astra may review its own pictures | 2 |
| `--effort` | How long Astra thinks: `low` to `max` | `medium` |
| `--model` | Astra version | see `MODEL` in `astra.py` |
| `--via` | `plan`: the ChatGPT plan signed in to Codex. `api`: a billed OpenAI key in `OPENAI_API_KEY` | `plan` |

`--change` keeps the saved `--kind`, `--tris` and `--size` unless you give new ones.

## Setup

Python with `pip install bpy` (Blender 5.3), and Codex: `npm install -g @openai/codex`, then `codex login`.
On Nate's computer both are in the WSL distribution `Astra` (`~/astra-venv/bin/python`).

Astra's script runs in Codex's sandbox, without network or personal files. `build.py` stops when it is not isolated.

## Files

| File | What |
| --- | --- |
| `astra.py` | Talks to Astra and saves the result. `RULES` and `SOLDIER` hold the art direction |
| `build.py` | Script to `.glb`: joins, unwraps, bakes textures, turns the front to -Z, exports, takes pictures |
| `soldier.py` | The skeleton all soldiers share (`JOINTS`, `PARENT`) and the four animations (`CLIPS`) |
| `test_astra.py` | Self-check. Contacts nobody. Run it after changing any of the above |
| `models/<name>.py` | The Blender script Astra wrote. The model can be rebuilt from it |
| `models/<name>.json` | Requests so far, settings and measurements |
| `models/<name>.png` | Preview |

## What is in a .glb

- Metres, front along -Z, no rotation or scale on any node.
- One material. Textures: colour, normal, glow, and one with occlusion, roughness and metal.
- Moving parts are separate nodes with their origin on the pivot:
  - `turret`: `Yaw` turns about its Y axis, its child `Pitch` about its X axis.
  - `jammer_tower`: `Spin` turns about its Y axis.
- Soldiers: 17 bones and the animations below, all on the spot. The game sets looping.

| Animation | Seconds | Notes |
| --- | --- | --- |
| `idle` | 4.0 | Loops. Weapon lowered |
| `run` | 0.625 | Loops. Feet match the ground at about 3.1 m/s |
| `shoot` | 0.375 | One shot. Starts and ends in the aim pose |
| `death` | 1.25 | Falls on the back and stays there. The weapon lands beside the body |

To change a move, edit its function in `soldier.py`, then rebuild every soldier with `--change`.
