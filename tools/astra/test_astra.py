"""Checks for the Astra tool. Free to run: nothing here contacts OpenAI.

    python tools/astra/test_astra.py
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

import astra
import build
import soldier

# A painted 1 x 2 x 0.5 m block with a small metal knob on its front (-Y) face.
SAMPLE = """
import bpy
def paint(name, colour, metal, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = colour
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    return m
for spot, size, m in (((0, 0, .25), (1, 2, .5), paint("Red", (1, 0, 0, 1), 0, .75)),
                      ((0, -1.1, .25), (.2, .2, .2), paint("Steel", (0, 0, 1, 1), 1, .25))):
    bpy.ops.mesh.primitive_cube_add(size=1, location=spot)
    bpy.context.object.scale = size
    bpy.context.object.data.materials.append(m)
"""

# The same block with the knob as a moving part, hinged where it meets the block.
HINGED = SAMPLE + """
bpy.context.object.name = "Move_Knob"
for v in bpy.context.object.data.vertices: v.co.y -= .5
bpy.context.object.location.y += .1
"""

# The same again with a tip that rides on the knob, as barrels ride on a turret head.
CARRIED = HINGED + """
knob = bpy.context.object
bpy.ops.mesh.primitive_cube_add(size=.1, location=(0, -1.25, .25))
bpy.context.object.name = "Move_Tip"
bpy.context.object.data.materials.append(knob.data.materials[0])
bpy.context.view_layer.update()
bpy.context.object.parent = knob
bpy.context.object.matrix_parent_inverse = knob.matrix_world.inverted()
"""

# A soldier made of one box per bone, from its joint towards the next one.
MANNEQUIN = """
import bpy
from mathutils import Matrix, Vector
JOINTS, PARENT = TABLES
m = bpy.data.materials.new("Skin"); m.use_nodes = True
for name, at in JOINTS.items():
    at = Vector(at)
    nexts = [Vector(JOINTS[c]) for c, p in PARENT.items() if p == name and c != "Weapon" and "Upper" not in c and "Thigh" not in c]
    end = nexts[0] if nexts else at + Vector({"Head": (0, 0, .3), "Weapon": (0, -.85, 0), "Hips": (0, 0, .1)}.get(name, (0, -.14, -.0)))
    way = end - at
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = "Bone_" + name
    wide = {"Chest": .34, "Spine": .28, "Hips": .3, "Head": .2, "Weapon": .05}.get(name, .1)
    o.matrix_world = Matrix.Translation(at + way / 2) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((wide, min(wide, .2), way.length, 1))
    o.data.materials.append(m)
"""

assert astra.script_in("Sure\n```python\nimport bpy\n```\n") == "import bpy\n"
assert astra.script_in("DONE") is None
for bad in ("import os", "from subprocess import run", "open('x')", "__import__('os')"):
    try:
        build.check(bad)
    except ValueError:
        continue
    raise AssertionError("allowed: " + bad)

# Slips past build.check through random's own copy of os, then tries what a hostile script would.
ESCAPE = """
import random
os, tries, home = random._os, [], HOME
def attempt(name, action):
    try: action()
    except OSError: return
    tries.append(name)
attempt("read home", lambda: os.open(os.path.join(home, ".astra-secret"), os.O_RDONLY))
attempt("write home", lambda: os.mkdir(os.path.join(home, ".astra-escape")))
attempt("read tool", lambda: os.open(TOOL, os.O_RDONLY))
attempt("network", lambda: os.sys.modules["socket"].create_connection(("api.openai.com", 443), 3))
raise SystemExit("ESCAPED " + repr(tries))
"""

# A thin 2 m square hoop: laid out whole it would enclose an empty square and use almost none of the texture.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_torus_add(major_segments=4, minor_segments=8, major_radius=1.4, minor_radius=.016)
assert build.unwrap(bpy.context.object, 1024) > .1

# A small plate let into a block, flush with its top: the plate must come up, the block must stay.
bpy.ops.wm.read_factory_settings(use_empty=True)
for size in (1, .2):
    bpy.ops.mesh.primitive_cube_add(size=size, location=(0, 0, -size / 2))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.join()
flush = bpy.context.object
assert build.apart(flush) == 1 and build.apart(flush) == 0
flush.data.transform(flush.matrix_world)
assert np.allclose(sorted({round(v.co.z, 4) for v in flush.data.vertices}), (-1, -.2, 0, .0015), atol=1e-4)

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp).resolve()                             # throwaway output
    options = argparse.Namespace(tris=24, size=256, kind="prop", codex=astra.find_codex())  # two boxes of 12 triangles
    stats, error = astra.build(SAMPLE, "Block", folder, options)
    assert not error, error
    assert stats.pop("texture_used") > .2, stats
    assert stats == {"triangles": 24, "width_m": 1, "depth_m": 2.2, "height_m": .5, "base_z_m": 0}, stats
    (folder / "over").mkdir()
    options.tris = 23                                         # one too few
    assert "over the budget" in astra.build(SAMPLE, "Block", folder / "over", options)[1]

    (folder / "escape").mkdir()
    script = ESCAPE.replace("HOME", json.dumps(str(Path.home())))\
        .replace("TOOL", json.dumps(str(astra.HERE / "README.md")))
    build.check(script)                                       # the word filter misses it, the sandbox must not
    secret = Path.home() / ".astra-secret"                    # stands in for a login file
    secret.write_text("secret")
    try:
        error = astra.build(script, "Block", folder / "escape", options)[1]
    finally:
        secret.unlink()
    assert error.strip().endswith("ESCAPED []"), error

    def contents(file):
        """Return the JSON part of a GLB file, and its nodes by name."""
        raw = file.read_bytes()
        scene = json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])     # bytes 12 to 16: length of the JSON part
        return scene, {n["name"]: n for n in scene["nodes"]}

    # The GLB must keep the knob as a child on its hinge, facing Godot's -Z, with four textures inside.
    (folder / "hinged").mkdir()
    options.tris = 24
    stats, error = astra.build(HINGED, "Block", folder / "hinged", options)
    assert not error, error
    scene, nodes = contents(folder / "hinged/Block.glb")
    assert np.allclose(nodes["Knob"]["translation"], (0, .25, -1), atol=.001), nodes
    assert scene["nodes"].index(nodes["Knob"]) in nodes["Block"]["children"], nodes
    material = scene["materials"][0]
    assert {"normalTexture", "emissiveTexture"} <= material.keys(), material
    assert {"baseColorTexture", "metallicRoughnessTexture"} <= material["pbrMetallicRoughness"].keys(), material
    glow = bpy.data.images.load(str(folder / "hinged/Block-Glow.png"))
    assert max(np.array(glow.pixels).reshape(-1, 4)[:, :3].ravel()) < .01, "a plain model must not glow"

    # A part that rides on another one is its child, and a flyer has its origin at half height.
    (folder / "carried").mkdir()
    options.tris, options.kind = 36, "flyer"
    stats, error = astra.build(CARRIED, "Block", folder / "carried", options)
    assert not error, error
    scene, nodes = contents(folder / "carried/Block.glb")
    assert np.allclose(nodes["Knob"]["translation"], (0, 0, -1), atol=.001), nodes
    assert np.allclose(nodes["Tip"]["translation"], (0, 0, -.25), atol=.001), nodes
    assert scene["nodes"].index(nodes["Tip"]) in nodes["Knob"]["children"], nodes
    assert not any("rotation" in n for n in nodes.values()), nodes

    # A soldier arrives with one skin, every bone and the four animations.
    (folder / "soldier").mkdir()
    options.tris, options.kind = 300, "soldier"
    tables = repr(({k: tuple(v) for k, v in soldier.JOINTS.items()}, soldier.PARENT))
    stats, error = astra.build(MANNEQUIN.replace("TABLES", tables), "Mannequin", folder / "soldier", options)
    assert not error, error
    scene, nodes = contents(folder / "soldier/Mannequin.glb")
    assert [len(s["joints"]) for s in scene["skins"]] == [len(soldier.JOINTS)], scene["skins"]
    assert sorted(a["name"] for a in scene["animations"]) == sorted(soldier.CLIPS), scene["animations"]
    if len(sys.argv) > 1:                                     # python test_astra.py folder: keep the mannequin to look at
        for file in ("Mannequin.glb", "preview.png"):
            (Path(sys.argv[1]) / file).write_bytes((folder / "soldier" / file).read_bytes())

# The moves themselves: hands stay on the weapon, feet near the ground, loops close, and the dead lie flat.
for clip, (pose, _) in soldier.CLIPS.items():
    for step in range(41):
        moves, short = pose(step / 40)
        assert clip == "death" or short < .015, (clip, step, short)
        for bone, at in soldier.JOINTS.items():
            assert (moves[bone] @ at).z > .02, (clip, step, bone, moves[bone] @ at)
for clip in ("idle", "run"):
    first, last = (soldier.CLIPS[clip][0](t)[0] for t in (0, 1))
    assert all(np.allclose(first[b], last[b], atol=1e-4) for b in soldier.JOINTS), clip
dead = soldier.death(1)[0]
assert max((dead[b] @ at).z for b, at in soldier.JOINTS.items()) < .45

# A request that fails during review must still save the version that worked.
with tempfile.TemporaryDirectory() as temp:
    replies = iter([("first", "```python\nscript\n```")])     # one good answer, then the plan runs out

    sent = []                                                 # content of every message to Astra

    def fake_ask(content, *_):
        """Stand in for Astra."""
        sent.append(content)
        for reply in replies:
            return reply
        sys.exit("limit reached")

    def fake_build(script, name, folder, args):
        """Stand in for Blender: write the files a build leaves behind."""
        for file in (name + ".glb", "preview.png"):
            (folder / file).write_bytes(b"x")
        return {"triangles": 1}, None

    astra.REPO = Path(temp)                                   # save into the throwaway folder
    astra.ART, astra.SAVED = Path(temp) / "Art", Path(temp) / "Models"
    astra.ask_api, astra.build = fake_ask, fake_build
    sys.argv = ["astra.py", "bucket", "a bucket", "--via", "api"]
    for file in ("one.png", "two.JPG"):                       # two reference pictures
        (Path(temp) / file).write_bytes(b"x")
        sys.argv += ["--picture", str(Path(temp) / file)]
    astra.main()
    assert (astra.ART / "bucket.glb").exists() and (astra.SAVED / "bucket.json").exists()
    kinds = [part["image_url"].split(";")[0] for part in sent[0] if part["type"] == "input_image"]
    assert kinds == ["data:image/png", "data:image/jpeg"], kinds
print("PASS")
