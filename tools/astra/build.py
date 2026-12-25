"""Turn one Astra script into a game model. Started by astra.py, needs `pip install bpy`.

    python build.py script.py output-folder Name triangle-budget texture-size canary-file kind

astra.py starts this inside Codex's sandbox. It stops if it finds that it is not isolated.
Writes Name.glb with its textures inside, preview.png and stats.json to the output folder.
Adapted from the fishing game (Tools/Astra/build.py), which writes FBX and HDRP maps for Unity.
kind is prop, flyer or soldier, see --kind in astra.py.
"""
import ast
import json
import math
import os
import socket
import sys
from pathlib import Path

ALLOWED = {"bpy", "bmesh", "mathutils", "math", "random"}    # modules an Astra script may import
MOVING = "Move_"                                             # an object named Move_Tail stays a separate child, Tail
BLOCKED = {"open", "exec", "eval", "compile", "__import__"}  # built-ins an Astra script may not name


def check(source):
    """Reject scripts that reach outside modelling. This catches mistakes; the sandbox is the real barrier."""
    for node in ast.walk(ast.parse(source)):
        names = []                                           # modules this statement imports
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or "."]
        for name in names:
            if name.split(".")[0] not in ALLOWED:
                raise ValueError(f"import of {name} is not allowed")
        if isinstance(node, ast.Name) and node.id in BLOCKED:
            raise ValueError(f"{node.id} is not allowed")


def require_isolation(canary):
    """Stop unless personal files and the network are out of reach. canary: file that must not open."""
    for mode in ("r", "a"):
        try:
            open(canary, mode).close()
        except OSError:
            continue
        sys.exit("not isolated: files in the home folder can be opened")
    try:
        socket.create_connection(("api.openai.com", 443), 3).close()
    except OSError:
        print("ISOLATED", flush=True)
        return
    sys.exit("not isolated: the network can be reached")


def principled(material):
    """Return (Principled node, output node) of a material, or raise when it breaks the rules."""
    nodes = material.node_tree.nodes if material.node_tree else []
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    links = output.inputs["Surface"].links if output else ()
    if not links or links[0].from_node.type != "BSDF_PRINCIPLED":
        raise ValueError(f"material {material.name}: the surface must be one Principled BSDF")
    return links[0].from_node, output


def unwrap(body, size):
    """Lay body's surface out flat on the texture. size: texture width in pixels.

    Blender's automatic layout alone used under 1% of the texture on a crab pot, because one ring-shaped
    piece can enclose a mostly empty square. Here such pieces are cut into strips, thin twine gets fewer
    pixels than bars and panels, and everything is packed one pixel apart.
    Returns the share of the texture used, 0 to 1.
    """
    import bpy
    import numpy as np
    mesh = body.data
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    mesh.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()                       # same pixels per metre everywhere, to start from
    bpy.ops.object.mode_set(mode="OBJECT")

    flat = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers[0].data.foreach_get("uv", flat)
    flat = flat.reshape(-1, 2)                               # texture position of each face corner
    solid = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", solid)
    solid = solid.reshape(-1, 3)                             # position of each vertex in metres
    corners = [np.array(p.loop_indices) for p in mesh.polygons]         # corner numbers of each face
    points = [np.array(p.vertices) for p in mesh.polygons]              # vertex numbers of each face
    metres = np.array([p.area for p in mesh.polygons])                  # real area of each face

    def groups(edges):
        """Group faces that share an edge. edges: function giving the edge names of face number f."""
        parent, first = list(range(len(corners))), {}        # face -> face it was joined to, edge -> first face seen

        def root(f):
            while parent[f] != f:
                parent[f] = parent[parent[f]]
                f = parent[f]
            return f
        for f in range(len(corners)):
            for edge in edges(f):
                parent[root(f)] = root(first.setdefault(edge, f))
        found = {}                                           # root face -> its group
        for f in range(len(corners)):
            found.setdefault(root(f), []).append(f)
        return [np.array(g) for g in found.values()]

    def solid_edges(f):
        return [frozenset((int(a), int(b))) for a, b in zip(points[f], np.roll(points[f], 1))]

    def flat_edges(f):
        ends = [(int(v), *xy) for v, xy in zip(points[f], np.round(flat[corners[f]], 6).tolist())]
        return [frozenset((a, b)) for a, b in zip(ends, ends[-1:] + ends[:-1])]

    share = np.ones(len(corners))                            # pixel density of each face, .35 to 1
    for part in groups(solid_edges):
        ends = solid[np.concatenate([points[f] for f in part])]
        length = np.linalg.norm(np.ptp(ends, axis=0))        # longest reach of this loose part in metres
        width = metres[part].sum() / (math.pi * max(length, 1e-6))      # diameter if the part were a rod
        share[part] = np.clip(width / .02, .35, 1)           # rods of 2 cm and more, and all panels, get full detail

    if "detail" in mesh.attributes:                          # a script may give faces that are hardly seen less, 0 to 1
        wish = np.empty(len(corners), np.float32)
        mesh.attributes["detail"].data.foreach_get("value", wish)
        share *= np.where(wish > 0, np.clip(wish, .1, 1), 1)  # 0: a part that said nothing

    area = np.empty(len(corners))                            # texture area of each face
    for f, c in enumerate(corners):
        a, b = flat[c], np.roll(flat[c], 1, 0)
        area[f] = abs((a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]).sum()) / 2
    middle = np.array([flat[c].mean(0) for c in corners])    # texture centre of each face
    todo, pieces = groups(flat_edges), []                    # pieces to test, pieces compact enough to pack
    longest = .5 * math.sqrt((area * share ** 2).sum())      # a longer strip, such as a ship's rail, would shrink everything else
    while todo:
        piece = todo.pop()
        outline = flat[np.concatenate([corners[f] for f in piece])]
        axes = np.linalg.svd(outline - outline.mean(0), full_matrices=False)[2]        # its long and short directions
        along = middle[piece] @ axes[0]
        scale = np.average(share[piece], weights=metres[piece] + 1e-12)
        sparse = area[piece].sum() < .3 * np.prod(np.ptp(outline @ axes.T, axis=0))
        if (sparse or np.ptp(outline @ axes[0]) * scale > longest) and np.ptp(along) > 1e-6:
            half = along <= (along.max() + along.min()) / 2  # mostly empty or very long: cut it across the middle
            todo += [piece[half], piece[~half]]
        else:
            pieces.append(piece)
    row = math.ceil(math.sqrt(len(pieces)))                  # pieces per row while they are kept apart for packing
    for i, piece in enumerate(pieces):
        c = np.concatenate([corners[f] for f in piece])
        flat[c] = (flat[c] - flat[c].min(0)) * np.average(share[piece], weights=metres[piece] + 1e-12) + (i % row * 2, i // row * 2)
    mesh.uv_layers[0].data.foreach_set("uv", flat.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=1 / size, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh.uv_layers[0].data.foreach_get("uv", flat.reshape(-1))
    if flat.min() < -.001 or flat.max() > 1.001:
        raise ValueError("the texture layout does not fit")
    return float(sum(abs((flat[c][:, 0] * np.roll(flat[c][:, 1], 1) - np.roll(flat[c][:, 0], 1) * flat[c][:, 1]).sum())
                     for c in corners) / 2)


def apart(body, gap=.0015):
    """Lift one of two pieces that share a surface. Left alone, that surface bakes black and flickers in the game.

    body: the joined model. gap: how far the smaller piece is lifted, metres. Returns the number of lifted flat sides.
    """
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    mesh, lifted = body.data, 0
    spot = [tuple(round(c * 1e5) for c in v.co) for v in mesh.vertices]      # place of each point, so that split edges still join
    owners = {}                                              # edge as two places: the faces along it
    for face in mesh.polygons:
        ring = [spot[i] for i in face.vertices]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            owners.setdefault((min(a, b), max(a, b)), []).append(face.index)
    piece = list(range(len(mesh.polygons)))                  # face: a face that stands for its whole loose piece

    def root(i):
        while piece[i] != i:
            piece[i] = i = piece[piece[i]]
        return i
    for faces in owners.values():
        for other in faces[1:]:
            piece[root(other)] = root(faces[0])
    piece = [root(i) for i in range(len(piece))]
    area, members = {}, {}                                   # per loose piece: its surface, and its points
    for face in mesh.polygons:
        area[piece[face.index]] = area.get(piece[face.index], 0) + face.area
        members.setdefault(piece[face.index], set()).update(face.vertices)
    pick = np.random.default_rng(1)                          # same places every time
    for _ in range(3):                                       # three pieces on one surface need more than one round
        tree = BVHTree.FromPolygons([v.co for v in mesh.vertices], [f.vertices[:] for f in mesh.polygons])
        lift = {}                                            # (piece, direction, height of the plane): which way
        for face in mesh.polygons:
            corners, up, mine = [mesh.vertices[i].co for i in face.vertices], face.normal.copy(), piece[face.index]
            for share in pick.dirichlet([1] * len(corners), min(60, 3 + int(face.area / .0004))):  # one place per 4 cm2
                at = sum((c * float(s) for c, s in zip(corners, share)), Vector())
                theirs = [piece[g] for _, n, g, _ in tree.find_nearest_range(at, .0005) if piece[g] != mine and n.dot(up) > .99]
                # Only the smaller piece moves, and only where the surface can be seen.
                if any((area[mine], mine) < (area[g], g) for g in theirs) and not tree.ray_cast(at + up * .0008, up, .03)[0]:
                    lift[mine, tuple(round(c, 2) for c in up), round(at.dot(up), 3)] = up
                    break
        if not lift:
            break
        moved = set()                                        # (point, direction) already lifted in this round
        for (mine, way, height), up in lift.items():
            for i in members[mine]:
                if (i, way) not in moved and abs(mesh.vertices[i].co.dot(up) - height) < .0011:
                    moved.add((i, way))
                    mesh.vertices[i].co += up * gap
        lifted += len(lift)
        mesh.update()
    return lifted


def seen(body, eyes, tree=None):
    """How well each face of body can be seen from where people look at it, 0 (never) to 1.

    A ship section has more hidden plating than visible, and it takes the same share of the texture.
    eyes: boxes (low corner, high corner, value) in metres in which an eye can be. value: 1 for a normal
    look, less for a side that is hardly looked at, such as the bottom of a hull.
    tree: everything that can stand in the way, when that is more than body itself.
    """
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    mesh = body.data
    tree = tree or BVHTree.FromPolygons([v.co for v in mesh.vertices], [f.vertices[:] for f in mesh.polygons])
    pick, spots = np.random.default_rng(2), []               # same places every time; (eye, value), best value first
    for low, high, value in sorted(eyes, key=lambda e: -e[2]):
        spots += [(Vector(at), value) for at in pick.uniform(low, high, (220, 3)).tolist()]
    result = np.zeros(len(mesh.polygons), np.float32)
    for face in mesh.polygons:
        corners, up = [mesh.vertices[i].co for i in face.vertices], face.normal
        places = [sum((c * s for c, s in zip(corners, w)), Vector()) + up * .0005
                  for w in pick.dirichlet([1] * len(corners), min(12, 3 + int(face.area / .05))).tolist()]
        shift = int(pick.integers(len(places)))              # each eye tries one place, each place gets its turn
        for n, (eye, value) in enumerate(spots):
            at = places[(n + shift) % len(places)]
            way = eye - at
            if way.dot(up) > 0 and not tree.ray_cast(at, way, way.length)[0]:
                result[face.index] = value
                break
    # The other way round: many looks around from every box. They also find narrow faces that the few places above missed.
    ends = np.array([v.co for v in mesh.vertices])
    for low, high, value in eyes:
        for eye, aim in zip(pick.uniform(low, high, (60000, 3)), pick.uniform(ends.min(0), ends.max(0), (60000, 3))):
            eye, way = Vector(eye.tolist()), Vector((aim - eye).tolist())
            _, up, index, _ = tree.ray_cast(eye, way)
            if index is not None and index < len(result) and up.dot(way) < 0 and result[index] < value:
                result[index] = value
    return result


def bounds(body):
    """The lowest and the highest corner of body, in metres."""
    import numpy as np
    from mathutils import Vector
    points = np.empty(len(body.data.vertices) * 3, dtype=np.float32)
    body.data.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3)
    return Vector(points.min(0).tolist()), Vector(points.max(0).tolist())


def drop_hidden(body, eyes):
    """Delete the faces nobody can see, and give the ones that are hardly seen less of the texture. eyes: see seen().

    A hidden face that touches a visible one stays, with little texture, so no gap opens at an edge.
    Returns the hidden surface that was taken away, in square metres.
    """
    import bmesh
    import numpy as np
    mesh, value = body.data, seen(body, eyes)
    spot = [tuple(round(c * 1e4) for c in v.co) for v in mesh.vertices]      # place of each point, so that split edges still join
    shown = {spot[i] for f in mesh.polygons if value[f.index] for i in f.vertices}
    keep = np.array([value[f.index] > 0 or any(spot[i] in shown for i in f.vertices) for f in mesh.polygons])
    wish = np.zeros(len(mesh.polygons), np.float32)
    if "detail" in mesh.attributes:
        mesh.attributes["detail"].data.foreach_get("value", wish)
    else:
        mesh.attributes.new("detail", "FLOAT", "FACE")
    wish = np.maximum(np.where(wish > 0, wish, 1) * value, .1)
    mesh.attributes["detail"].data.foreach_set("value", wish)
    gone = float(sum(f.area for f in mesh.polygons if not keep[f.index]))
    work = bmesh.new()
    work.from_mesh(mesh)
    work.faces.ensure_lookup_table()
    bmesh.ops.delete(work, geom=[work.faces[i] for i in np.flatnonzero(~keep)], context="FACES")
    work.to_mesh(mesh)
    work.free()
    return gone


def bake(body, size):
    """Bake the materials of body to pixel arrays of shape (size, size, 4), keyed by map name."""
    import bpy
    import numpy as np
    scene = bpy.context.scene
    materials = [s.material for s in body.material_slots]    # every material on the joined mesh
    maps = {}
    # Each entry: map name -> Principled input to read, or None for Blender's own bake pass.
    for name, socket in {"Colour": "Base Color", "Metal": "Metallic", "Rough": "Roughness", "Glow": "Emission Color",
                         "Normal": None, "AO": None}.items():
        side = size // 2 if name == "AO" else size           # soft shading needs half the detail, at a quarter of the time
        image = bpy.data.images.new(name, side, side, alpha=False)
        image.colorspace_settings.name = "sRGB" if name in ("Colour", "Glow") else "Non-Color"
        undo = []                                            # (tree, temporary node, original link ends)
        for material in materials:
            tree = material.node_tree
            shader, output = principled(material)
            target = tree.nodes.new("ShaderNodeTexImage")    # Blender bakes into the active image node
            target.image = image
            tree.nodes.active = target
            glow = None                                      # shows one input as plain light, so metal keeps its colour
            if socket:
                glow = tree.nodes.new("ShaderNodeEmission")
                source = shader.inputs[socket]
                strength = shader.inputs["Emission Strength"]    # 0 on every part that does not glow
                if name == "Glow" and not strength.links and strength.default_value == 0:
                    glow.inputs["Color"].default_value = (0, 0, 0, 1)
                elif source.links:
                    tree.links.new(source.links[0].from_socket, glow.inputs["Color"])
                else:
                    value = source.default_value
                    glow.inputs["Color"].default_value = tuple(value) if name in ("Colour", "Glow") else (value,) * 3 + (1,)
                tree.links.new(glow.outputs[0], output.inputs["Surface"])
            elif name == "AO":                               # shade depends on the shape alone: a plain material is many times faster
                glow = tree.nodes.new("ShaderNodeBsdfDiffuse")
                tree.links.new(glow.outputs[0], output.inputs["Surface"])
            undo.append((tree, shader, output, target, glow))
        # Four samples keep thin lines, such as rust runs, from breaking into dashes. On a full 4096 texture they take over 15 minutes.
        scene.cycles.samples = 64 if name == "AO" else 4 if size <= 2048 else 1
        bpy.ops.object.bake(type="EMIT" if socket else name.upper(), margin=8)
        pixels = np.empty(side * side * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        maps[name] = pixels.reshape(side, side, 4).repeat(size // side, 0).repeat(size // side, 1)
        for tree, shader, output, target, glow in undo:
            tree.links.new(shader.outputs[0], output.inputs["Surface"])
            tree.nodes.remove(target)
            if glow:
                tree.nodes.remove(glow)
    return maps


def save(pixels, path, data):
    """Save a pixel array as PNG. data: True for non-colour maps. Returns the Blender image."""
    import bpy
    height, width = pixels.shape[:2]
    image = bpy.data.images.new(path.stem, width, height, alpha=True)
    image.colorspace_settings.name = "Non-Color" if data else "sRGB"
    image.alpha_mode = "CHANNEL_PACKED"                      # alpha is smoothness, not transparency
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()
    return image


def finish(body, colour, normal, mask, glow):
    """Replace all materials on body with one that uses the baked images, wired the way glTF stores them.

    mask: glTF layout, red occlusion, green roughness, blue metallic. glow: light the surface gives off.
    """
    import bpy
    material = bpy.data.materials.new(body.name)
    material.use_nodes = True
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    pictures = {}                                            # image node per map
    for key, image in (("colour", colour), ("normal", normal), ("mask", mask), ("glow", glow)):
        pictures[key] = tree.nodes.new("ShaderNodeTexImage")
        pictures[key].image = image
    split = tree.nodes.new("ShaderNodeSeparateColor")        # green = roughness, blue = metallic
    bump = tree.nodes.new("ShaderNodeNormalMap")
    shader.inputs["Emission Strength"].default_value = 1
    for start, end in ((pictures["colour"].outputs["Color"], shader.inputs["Base Color"]),
                       (pictures["mask"].outputs["Color"], split.inputs[0]),
                       (split.outputs[2], shader.inputs["Metallic"]),
                       (split.outputs[1], shader.inputs["Roughness"]),
                       (pictures["glow"].outputs["Color"], shader.inputs["Emission Color"]),
                       (pictures["normal"].outputs["Color"], bump.inputs["Color"]),
                       (bump.outputs[0], shader.inputs["Normal"])):
        tree.links.new(start, end)
    body.data.materials.clear()
    body.data.materials.append(material)
    body.data.polygons.foreach_set("material_index", [0] * len(body.data.polygons))


def detach(body, pivots, carriers):
    """Cut the moving parts back out of the joined model, so each can turn on its own in the game.

    body: the joined, textured model. pivots: part name -> its turning point in metres.
    carriers: part name -> the moving part it rides on. Other parts become children of body.
    Each part keeps the shared texture and has its origin on its pivot.
    """
    import bpy
    import numpy as np
    from mathutils import Matrix
    parts = {}                                               # part name -> its new object
    for name, pivot in pivots.items():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        mine = np.empty(len(body.data.polygons), bool)       # which faces belong to this part
        body.data.attributes[MOVING + name].data.foreach_get("value", mine)
        body.data.polygons.foreach_set("select", mine)
        before = set(bpy.data.objects)                       # to recognise the new object
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        part, = set(bpy.data.objects) - before
        part.name = part.data.name = name
        part.data.transform(Matrix.Translation(-pivot))
        parts[name] = part
    for name, part in parts.items():                         # a part may ride on another one, such as barrels on a turret head
        above = carriers.get(name)                           # name of the part that carries this one, or None
        part.parent = parts[above] if above else body
        part.location = pivots[name] - (pivots[above] if above else pivots[name] * 0)
    bpy.context.view_layer.update()


def photograph(low, high, folder, turn, strike=None):
    """Render four views into one 2 x 2 preview.png, or six in 2 x 3 for a soldier.

    low, high: corners of the model's bounds before it was turned; turn: matrix that turned it for the game
    strike: soldier only, puts the skeleton in a pose, see soldier.animate()
    """
    import bpy
    import numpy as np
    from mathutils import Vector
    scene = bpy.context.scene
    centre, reach = turn @ ((low + high) / 2), (high - low).length    # aim point and overall diagonal in metres
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .7, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = .7
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3, .1, (.8, .15, -.6 + math.pi)
    scene.collection.objects.link(sun)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.lens, camera.data.clip_start = 60, reach / 100
    camera.data.clip_end = reach * 20
    scene.collection.objects.link(camera)
    scene.camera, scene.cycles.samples, scene.cycles.use_denoising = camera, 48, False
    side = 640                                               # pixels per view
    scene.render.resolution_x = scene.render.resolution_y = side
    scene.view_settings.view_transform = "Standard"
    views = []
    shots = [(toward, None) for toward in ((-1, -1.3, .7), (1, 1.3, .6), (1, 0, .12), (0, -.25, 1))]
    if strike:                                               # (camera direction, (clip, moment) or None)
        shots += [((1, -.6, .2), ("run", .15)), ((-1, -.6, .9), ("death", 1))]
    for toward, moment in shots:
        if moment:
            strike(*moment)
        direction = (turn.to_3x3() @ Vector(toward)).normalized()     # from the model to the camera
        camera.location = centre + direction * reach * (2.2 if moment else 1.75)
        camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        shot = folder / "view.png"                           # reused for each view
        scene.render.filepath = str(shot)
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(str(shot), check_existing=False)
        pixels = np.empty(side * side * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        views.append(pixels.reshape(side, side, 4).copy())
        shot.unlink()
    # Blender stores rows bottom first, so the first pair goes last.
    save(np.vstack([np.hstack(views[i:i + 2]) for i in range(len(views) - 2, -1, -2)]), folder / "preview.png", False)


def main(script, folder, name, budget, size, kind):
    """script: Astra's file; folder: output; name: model name; budget: triangles; size: texture pixels; kind: see above."""
    import bpy
    import numpy as np
    from mathutils import Matrix
    source = script.read_text(encoding="utf-8")
    check(source)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    told = {"__name__": "__main__"}                           # the script's own names; EYES is read below
    exec(compile(source, script.name, "exec"), told)

    scene = bpy.context.scene
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()            # scene with modifiers applied
    parts = []                                               # plain mesh copies in world space
    pivots = {}                                              # moving part's name -> its origin in metres
    carriers = {}                                            # moving part's name -> the moving part it rides on
    bones = set()                                            # soldier only: bones that got a body part
    for item in list(scene.objects):
        if item.type not in {"MESH", "CURVE", "SURFACE", "FONT"} or item.hide_render:
            continue
        mesh = bpy.data.meshes.new_from_object(item.evaluated_get(graph), depsgraph=graph)
        if not mesh.polygons:
            continue
        mesh.transform(item.matrix_world)
        if item.matrix_world.determinant() < 0:
            mesh.flip_normals()                              # mirrored objects turn inside out
        if not mesh.materials or not all(mesh.materials):
            raise ValueError(f"object {item.name} has no material")
        parts.append(bpy.data.objects.new(item.name, mesh))
        if item.name.startswith(MOVING):
            pivots[item.name[len(MOVING):]] = item.matrix_world.translation.copy()
            if item.parent and item.parent.name.startswith(MOVING):
                carriers[item.name[len(MOVING):]] = item.parent.name[len(MOVING):]
            mark = mesh.attributes.new(item.name, "BOOLEAN", "FACE")     # survives joining, for detach()
            mark.data.foreach_set("value", [True] * len(mesh.polygons))
        elif kind == "soldier":
            import soldier                                   # joining keeps the weights
            bones.add(soldier.weigh(parts[-1]))
    if len(parts) == len(pivots):
        raise ValueError("the script made no visible geometry that stays still" if parts
                         else "the script made no visible geometry")
    for item in list(scene.objects):
        bpy.data.objects.remove(item)
    for part in parts:
        scene.collection.objects.link(part)
        part.select_set(True)
    body = bpy.context.view_layer.objects.active = parts[0]  # the joined model
    if len(parts) > 1:
        bpy.ops.object.join()
    body.name = body.data.name = name

    body.data.calc_loop_triangles()
    tris = len(body.data.loop_triangles)
    if tris > budget:
        raise ValueError(f"{tris} triangles is over the budget of {budget}")
    low, high = bounds(body)
    if not all(map(math.isfinite, (*low, *high))) or (high - low).length < .001:
        raise ValueError("the geometry has no usable size")

    print("Pieces lifted off a shared surface:", apart(body))
    if told.get("EYES"):                                     # a script may say from where its model is looked at
        print("Hidden surface taken away: %.0f m2" % drop_hidden(body, told["EYES"]))
        body.data.calc_loop_triangles()
        tris = len(body.data.loop_triangles)
        low, high = bounds(body)
    used = unwrap(body, size)

    scene.render.engine, scene.cycles.device = "CYCLES", "CPU"
    maps = bake(body, size)
    # glTF mask layout: red ambient occlusion, green roughness, blue metallic.
    mask = np.dstack([maps["AO"][..., 0], maps["Rough"][..., 0], maps["Metal"][..., 0],
                      np.ones((size, size), np.float32)])
    finish(body, save(maps["Colour"], folder / f"{name}-Colour.png", False),
           save(maps["Normal"], folder / f"{name}-Normal.png", True),
           save(mask, folder / f"{name}-Mask.png", True),
           save(maps["Glow"], folder / f"{name}-Glow.png", False))
    # Blender's glTF export turns -Y, Astra's front, into +Z. The game wants -Z, so everything is turned round first.
    middle = (low.z + high.z) / 2 if kind == "flyer" else 0  # height that becomes the origin
    turn = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((0, 0, -middle))
    body.data.transform(turn)
    rig = strike = None                                      # soldier only: skeleton, and the function that poses it
    if kind == "soldier":
        missing = set(soldier.JOINTS) - bones
        if missing:
            raise ValueError(f"no object for these bones: {', '.join(sorted(missing))}")
        rig, strike = soldier.animate(body, turn)
        rig.select_set(True)
    elif pivots:
        detach(body, {part: turn @ pivot for part, pivot in pivots.items()}, carriers)
        for part in body.children_recursive:
            part.select_set(True)
    body.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(folder / f"{name}.glb"), export_format="GLB", use_selection=True,
                              export_yup=True, export_image_format="JPEG", export_image_quality=80,
                              export_animations=bool(rig), export_animation_mode="NLA_TRACKS",
                              export_optimize_animation_size=True)
    if rig:
        rig.animation_data_clear()                           # the pictures pose the skeleton directly
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
    photograph(low, high, folder, turn, strike)
    size_m = high - low                                      # width, depth and height in metres
    (folder / "stats.json").write_text(json.dumps({
        "triangles": tris, "width_m": round(size_m.x, 3), "depth_m": round(size_m.y, 3),
        "height_m": round(size_m.z, 3), "base_z_m": round(low.z, 3), "texture_used": round(used, 3)}))


if __name__ == "__main__":
    require_isolation(sys.argv[6])
    # Blender keeps its settings and scratch files in the output folder, the only place it may write.
    os.environ.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "BLENDER_USER_RESOURCES"), sys.argv[2]))
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[7])
