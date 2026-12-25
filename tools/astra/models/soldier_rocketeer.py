import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)

MODEL = "soldier_rocketeer"
PI = math.pi
V = Vector

joint = {
    "Hips":       (0.000,  0.000, 0.930),
    "Spine":      (0.000,  0.000, 1.060),
    "Chest":      (0.000,  0.000, 1.220),
    "Head":       (0.000, -0.010, 1.500),
    "UpperArm_R": (-0.190, 0.000, 1.420),
    "ForeArm_R":  (-0.282,-0.098, 1.174),
    "Hand_R":     (-0.130,-0.240, 1.330),
    "UpperArm_L": (0.190,  0.000, 1.420),
    "ForeArm_L":  (0.104, -0.215, 1.263),
    "Hand_L":     (-0.050,-0.410, 1.340),
    "Thigh_R":    (-0.100, 0.000, 0.900),
    "Shin_R":     (-0.116,-0.035, 0.472),
    "Foot_R":     (-0.130, 0.140, 0.090),
    "Thigh_L":    (0.100,  0.000, 0.900),
    "Shin_L":     (0.110,-0.180, 0.509),
    "Foot_L":     (0.120,-0.160, 0.090),
    "Weapon":     (-0.130,-0.080, 1.430),
}
joint = {k: V(p) for k, p in joint.items()}

materials = []


def socket(node, name, value):
    node.inputs[name].default_value = value


def material(name, color, metal, rough, wear=0.0, emission=None):
    mat = bpy.data.materials.new(MODEL + "_" + name)

    if mat.node_tree is None:
        mat.use_nodes = True

    mat.diffuse_color = (*color, 1.0)
    tree = mat.node_tree
    tree.nodes.clear()
    nodes = tree.nodes
    links = tree.links

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (740, 0)

    bs = nodes.new("ShaderNodeBsdfPrincipled")
    bs.location = (440, 0)
    links.new(bs.outputs["BSDF"], out.inputs["Surface"])

    socket(bs, "Base Color", (*color, 1.0))
    socket(bs, "Metallic", metal)
    socket(bs, "Roughness", rough)
    socket(bs, "Emission Strength", 0.0)

    if emission is not None:
        socket(bs, "Emission Color", (*emission, 1.0))
        socket(bs, "Emission Strength", 1.0)

    if wear > 0.0:
        coord = nodes.new("ShaderNodeTexCoord")
        coord.location = (-1120, 30)

        broad = nodes.new("ShaderNodeTexNoise")
        broad.location = (-910, 180)
        socket(broad, "Scale", 14.0)
        socket(broad, "Detail", 4.0)
        socket(broad, "Roughness", 0.72)
        links.new(coord.outputs["Object"], broad.inputs["Vector"])

        fine = nodes.new("ShaderNodeTexNoise")
        fine.location = (-910, -120)
        socket(fine, "Scale", 155.0)
        socket(fine, "Detail", 2.5)
        socket(fine, "Roughness", 0.65)
        links.new(coord.outputs["Object"], fine.inputs["Vector"])

        grime = nodes.new("ShaderNodeValToRGB")
        grime.location = (-660, 220)
        ramp = grime.color_ramp

        ramp.elements[0].position = 0.22
        ramp.elements[0].color = (
            color[0] * 0.28,
            color[1] * 0.27,
            color[2] * 0.25,
            1.0
        )

        ramp.elements[1].position = 0.78
        ramp.elements[1].color = (
            min(1.0, color[0] * 1.22),
            min(1.0, color[1] * 1.19),
            min(1.0, color[2] * 1.14),
            1.0
        )

        mid = ramp.elements.new(0.48)
        mid.color = (*color, 1.0)
        links.new(broad.outputs["Fac"], grime.inputs["Fac"])

        chipped = nodes.new("ShaderNodeValToRGB")
        chipped.location = (-650, -65)
        chip = chipped.color_ramp

        chip.elements[0].position = 0.66
        chip.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        chip.elements[1].position = 0.735
        chip.elements[1].color = (wear, wear, wear, 1.0)
        links.new(fine.outputs["Fac"], chipped.inputs["Fac"])

        mix = nodes.new("ShaderNodeMixRGB")
        mix.location = (100, 160)
        mix.blend_type = 'MIX'
        links.new(chipped.outputs["Color"], mix.inputs[0])
        links.new(grime.outputs["Color"], mix.inputs[1])

        mix.inputs[2].default_value = (
            (0.235, 0.220, 0.177, 1.0)
            if metal > 0.25
            else (0.093, 0.080, 0.056, 1.0)
        )

        links.new(mix.outputs["Color"], bs.inputs["Base Color"])

        roughmap = nodes.new("ShaderNodeMapRange")
        roughmap.location = (-130, -95)
        socket(roughmap, "From Min", 0.15)
        socket(roughmap, "From Max", 0.85)
        socket(roughmap, "To Min", max(0.05, rough - 0.11))
        socket(roughmap, "To Max", min(1.0, rough + 0.13))
        links.new(broad.outputs["Fac"], roughmap.inputs["Value"])
        links.new(roughmap.outputs["Result"], bs.inputs["Roughness"])

        bump = nodes.new("ShaderNodeBump")
        bump.location = (170, -290)
        socket(bump, "Strength", 0.16 if metal > 0.25 else 0.24)
        socket(bump, "Distance", 0.00042)
        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])

    materials.append(mat)
    return len(materials) - 1


olive = material(
    "Olive_scorched", (0.112, 0.137, 0.063), 0.43, 0.62, 0.86)
sage = material(
    "Olive_faded", (0.174, 0.192, 0.099), 0.38, 0.59, 0.70)
deep = material(
    "Olive_shadow", (0.059, 0.075, 0.038), 0.37, 0.69, 0.62)
cloth = material(
    "Ballistic_weave", (0.035, 0.045, 0.031), 0.02, 0.89, 0.35)
web = material(
    "Webbing", (0.075, 0.083, 0.047), 0.04, 0.82, 0.40)
rubber = material(
    "Carbon_rubber", (0.012, 0.016, 0.015), 0.02, 0.79, 0.25)
steel = material(
    "Gunmetal", (0.055, 0.065, 0.065), 0.76, 0.46, 0.93)
edge = material(
    "Abraded_steel", (0.149, 0.158, 0.143), 0.79, 0.43, 0.60)
black = material(
    "Bore_soot", (0.005, 0.007, 0.006), 0.27, 0.90, 0.12)
yellow = material(
    "Hazard_ochre", (0.74, 0.475, 0.019), 0.35, 0.54, 0.85)
skin = material(
    "Weathered_skin", (0.295, 0.143, 0.078), 0.0, 0.68)
glass = material(
    "Smoked_optics", (0.014, 0.023, 0.018), 0.34, 0.21)
glow = material(
    "Yellow_eye", (1.0, 0.69, 0.032), 0.13, 0.22,
    emission=(5.0, 3.05, 0.055))
amber = material(
    "Sight_emitter", (0.86, 0.43, 0.01), 0.18, 0.28,
    emission=(2.1, 1.05, 0.012))
rust = material(
    "Oxidized_exhaust", (0.115, 0.059, 0.031), 0.65, 0.74, 0.58)


class Geometry:
    def __init__(self, bone):
        self.bone = bone
        self.verts = []
        self.faces = []
        self.indices = []

    def vertex(self, point):
        p = V(point)

        if self.bone != "Weapon":
            p.x = max(-0.329, min(0.329, p.x))
            p.y = min(0.1995, p.y)

        self.verts.append(tuple(p))
        return len(self.verts) - 1

    def face(self, ids, mat):
        self.faces.append(tuple(ids))
        self.indices.append(mat)

    def rings(self, loops, mats, caps=True, closed=False,
              capmats=None):
        ids = [[self.vertex(p) for p in loop] for loop in loops]
        n = len(ids[0])
        steps = len(ids) if closed else len(ids) - 1

        for i in range(steps):
            a = ids[i]
            b = ids[(i + 1) % len(ids)]
            m = mats[i] if isinstance(mats, (list, tuple)) else mats

            for j in range(n):
                k = (j + 1) % n
                self.face((a[j], a[k], b[k], b[j]), m)

        if caps and not closed:
            if capmats is None:
                if isinstance(mats, (list, tuple)):
                    capmats = (mats[0], mats[-1])
                else:
                    capmats = (mats, mats)

            self.face(ids[0][::-1], capmats[0])
            self.face(ids[-1], capmats[1])

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)

    def finish(self):
        origin = joint[self.bone]
        mesh = bpy.data.meshes.new(MODEL + "_" + self.bone)

        local = [tuple(V(p) - origin) for p in self.verts]
        mesh.from_pydata(local, [], self.faces)
        mesh.update()

        used = sorted(set(self.indices))

        for m in used:
            mesh.materials.append(materials[m])

        remap = {m: i for i, m in enumerate(used)}

        for poly, m in zip(mesh.polygons, self.indices):
            poly.material_index = remap[m]
            poly.use_smooth = False

        bm = bmesh.new()
        bm.from_mesh(mesh)

        bmesh.ops.recalc_face_normals(
            bm, faces=list(bm.faces))

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new("Bone_" + self.bone, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin
        obj["model"] = MODEL

        return obj


G = {bone: Geometry(bone) for bone in joint}


OCT = [
    (0.67, -1.0),
    (1.0, -0.60),
    (1.0, 0.64),
    (0.67, 1.0),
    (-0.67, 1.0),
    (-1.0, 0.64),
    (-1.0, -0.60),
    (-0.67, -1.0)
]

HEX = [
    (0.62, -1.0),
    (1.0, 0.0),
    (0.62, 1.0),
    (-0.62, 1.0),
    (-1.0, 0.0),
    (-0.62, -1.0)
]

RECT = [
    (1.0, -1.0),
    (1.0, 1.0),
    (-1.0, 1.0),
    (-1.0, -1.0)
]


def circle(n, phase=0.0):
    return [
        (
            math.cos(2.0 * PI * i / n + phase),
            math.sin(2.0 * PI * i / n + phase)
        )
        for i in range(n)
    ]


def frame(axis, reference=(1, 0, 0)):
    w = V(axis).normalized()
    u = V(reference)
    u -= w * u.dot(w)

    if u.length < 0.001:
        u = V((0, 1, 0))
        u -= w * u.dot(w)

    u.normalize()
    v = w.cross(u).normalized()
    return u, v, w


def loft(g, rows, shape, mats, capmats=None):
    loops = []

    for x, y, z, rx, ry in rows:
        loops.append([
            (x + a * rx, y + b * ry, z)
            for a, b in shape
        ])

    g.rings(loops, mats, capmats=capmats)


def axial(g, start, axis, rows, shape, mats, capmats=None,
          closed=False, reference=(1, 0, 0)):
    u, v, w = frame(axis, reference)
    p = V(start)
    loops = []

    for row in rows:
        d, ru, rv = row[:3]
        offu = row[3] if len(row) > 3 else 0.0
        offv = row[4] if len(row) > 4 else 0.0

        c = p + w * d + u * offu + v * offv

        loops.append([
            c + u * (a * ru) + v * (b * rv)
            for a, b in shape
        ])

    g.rings(
        loops, mats,
        caps=not closed,
        closed=closed,
        capmats=capmats
    )


def box(g, center, size, mat, slope=0.0):
    x, y, z = center
    a, b, c = (s * 0.5 for s in size)

    loft(g, [
        (x, y, z-c, a, b),
        (x, y+slope, z+c, a, b)
    ], RECT, mat)


def rod(g, a, b, r, mat, sides=6, end_radius=None):
    delta = V(b) - V(a)
    r2 = r if end_radius is None else end_radius

    axial(g, a, delta, [
        (0, r, r),
        (delta.length, r2, r2)
    ], circle(sides, PI / sides), mat)


def beam(g, a, b, width, depth, mat):
    delta = V(b) - V(a)

    axial(g, a, delta, [
        (0, width/2, depth/2),
        (delta.length, width/2, depth/2)
    ], RECT, mat)


def limb(bone, endbone, start_r, end_r, mat, sides=6):
    g = G[bone]
    a = joint[bone]
    d = joint[endbone] - a
    length = d.length

    ax, ay = start_r
    bx, by = end_r

    axial(g, a, d, [
        (-0.030, ax*0.55, ay*0.55),
        (-0.009, ax*0.95, ay*0.95),
        (length*0.28, ax, ay),
        (length-0.002, bx, by),
        (length+0.030, bx*0.52, by*0.52)
    ], circle(sides, PI/2), mat)


def sleeve(bone, endbone, rows, shape, mats, capmats=None):
    a = joint[bone]
    d = joint[endbone] - a
    axial(G[bone], a, d, rows, shape, mats, capmats)


# Pelvis and load-bearing belt.

g = G["Hips"]

loft(g, [
    (0, 0.006, 0.855, 0.112, 0.077),
    (0, 0.001, 0.922, 0.166, 0.104),
    (0, 0.000, 1.009, 0.156, 0.106),
    (0, 0.000, 1.083, 0.129, 0.085)
], OCT, [cloth, cloth, web])

loft(g, [
    (0, -0.002, 0.975, 0.160, 0.109),
    (0, -0.002, 1.035, 0.157, 0.107)
], OCT, rubber)

for s in (-1, 1):
    loft(g, [
        (s*0.118, -0.078, 0.922, 0.043, 0.038),
        (s*0.120, -0.079, 1.004, 0.047, 0.041),
        (s*0.120, -0.074, 1.024, 0.045, 0.038)
    ], RECT, [deep, web])


# Flexible abdominal armour.

g = G["Spine"]

loft(g, [
    (0, 0.000, 1.022, 0.129, 0.087),
    (0, -0.003, 1.080, 0.138, 0.094),
    (0, -0.006, 1.185, 0.153, 0.103),
    (0, -0.003, 1.250, 0.165, 0.103)
], OCT, [cloth, deep, cloth])

loft(g, [
    (0, -0.086, 1.058, 0.101, 0.024),
    (0, -0.093, 1.147, 0.119, 0.026),
    (0, -0.094, 1.203, 0.123, 0.025)
], HEX, [olive, deep])


# Ribcage and ceramic breastplate.

g = G["Chest"]

loft(g, [
    (0, -0.004, 1.181, 0.145, 0.102),
    (0, -0.005, 1.262, 0.178, 0.120),
    (0, -0.003, 1.382, 0.196, 0.115),
    (0, 0.002, 1.435, 0.181, 0.095),
    (0, 0.002, 1.479, 0.087, 0.069)
], OCT, [deep, cloth, web, cloth])

loft(g, [
    (0, -0.103, 1.194, 0.112, 0.029),
    (0, -0.113, 1.258, 0.148, 0.034),
    (0, -0.109, 1.370, 0.150, 0.037),
    (0, -0.083, 1.435, 0.094, 0.025)
], OCT, [deep, olive, sage])

for s in (-1, 1):
    beam(
        g,
        (s*0.129, -0.119, 1.315),
        (s*0.143, -0.065, 1.451),
        0.036, 0.024, web
    )


# Reinforced launcher shoulder saddle.

loft(g, [
    (-0.163, -0.015, 1.413, 0.063, 0.071),
    (-0.163, -0.015, 1.462, 0.069, 0.079),
    (-0.163, -0.015, 1.488, 0.053, 0.067)
], HEX, [steel, rubber])


# Armoured backpack.

loft(g, [
    (0.035, 0.116, 1.105, 0.131, 0.052),
    (0.035, 0.119, 1.160, 0.151, 0.065),
    (0.035, 0.119, 1.397, 0.151, 0.063),
    (0.035, 0.112, 1.445, 0.129, 0.050)
], OCT, [steel, deep, olive])


# Three upright spare rocket canisters.
# The yellow bands are material assignments on cylindrical faces.

for i, (x, top) in enumerate([
    (-0.030, 1.592),
    (0.074, 1.570),
    (0.178, 1.548)
]):
    y = 0.149
    bottom = 1.104 + 0.012*i

    loft(g, [
        (x, y, bottom,       0.040, 0.040),
        (x, y, bottom+0.025, 0.048, 0.048),
        (x, y, top-0.077,    0.048, 0.048),
        (x, y, top-0.054,    0.048, 0.048),
        (x, y, top-0.017,    0.048, 0.048),
        (x, y, top,          0.039, 0.039)
    ], circle(7, PI/14),
       [steel, olive, yellow, deep, steel],
       capmats=(steel, black))

box(g, (0.073, 0.187, 1.246),
    (0.301, 0.022, 0.048), steel)

box(g, (0.074, 0.188, 1.411),
    (0.299, 0.020, 0.032), web)


# Anatomical limb cores.
# Six-sided sections retain the overlapping rounded joint profiles.

for side in ("R", "L"):
    limb(
        "Thigh_"+side, "Shin_"+side,
        (0.085, 0.087), (0.059, 0.061),
        cloth, 6
    )

    limb(
        "Shin_"+side, "Foot_"+side,
        (0.059, 0.062), (0.043, 0.046),
        cloth, 6
    )

    limb(
        "UpperArm_"+side, "ForeArm_"+side,
        (0.064, 0.066), (0.044, 0.046),
        cloth, 6
    )

    limb(
        "ForeArm_"+side, "Hand_"+side,
        (0.045, 0.047), (0.034, 0.035),
        rubber, 6
    )


# Thigh armour, kneecaps and shin guards.

for side in ("R", "L"):
    thigh = "Thigh_"+side
    shin = "Shin_"+side
    foot = "Foot_"+side

    length = (joint[shin] - joint[thigh]).length

    sleeve(thigh, shin, [
        (0.064, 0.081, 0.084),
        (0.102, 0.089, 0.091),
        (length-0.102, 0.071, 0.073),
        (length-0.079, 0.064, 0.067)
    ], HEX, [deep, olive, steel])

    x, y, z = joint[shin]

    loft(G[shin], [
        (x, y-0.042, z-0.075, 0.046, 0.033),
        (x, y-0.049, z-0.025, 0.066, 0.041),
        (x, y-0.051, z+0.043, 0.061, 0.039),
        (x, y-0.043, z+0.061, 0.045, 0.032)
    ], HEX, [steel, sage, olive])

    length = (joint[foot] - joint[shin]).length

    sleeve(shin, foot, [
        (0.062, 0.060, 0.067, 0, 0.006),
        (0.102, 0.068, 0.075, 0, 0.006),
        (length-0.091, 0.052, 0.058, 0, 0.008),
        (length-0.064, 0.047, 0.052, 0, 0.005)
    ], HEX, [deep, olive, steel])

    x, y, z = joint[foot]
    boot = G[foot]

    # Flat soles at ground level with a reinforced forward toe.

    loft(boot, [
        (x, y-0.073, 0.000, 0.060, 0.130),
        (x, y-0.073, 0.029, 0.062, 0.132),
        (x, y-0.074, 0.059, 0.060, 0.130),
        (x, y-0.038, 0.097, 0.055, 0.096),
        (x, y-0.004, 0.134, 0.049, 0.061)
    ], OCT, [rubber, steel, deep, rubber],
       capmats=(rubber, rubber))


# Shoulder pauldrons and forearm protection.

for side in ("R", "L"):
    upper = "UpperArm_"+side
    lower = "ForeArm_"+side
    hand = "Hand_"+side

    sleeve(upper, lower, [
        (-0.026, 0.052, 0.054),
        (0.018, 0.078, 0.078),
        (0.102, 0.072, 0.072),
        (0.124, 0.062, 0.064)
    ], HEX, [sage, olive, deep])

    length = (joint[hand] - joint[lower]).length

    sleeve(lower, hand, [
        (0.032, 0.046, 0.048),
        (0.063, 0.052, 0.055),
        (length-0.050, 0.043, 0.045),
        (length-0.028, 0.039, 0.041)
    ], HEX, [steel, olive, deep])


# Closed combat gloves around the launcher grips.

grips = {
    "R": V((-0.130, -0.310, 1.340)),
    "L": V((-0.100, -0.480, 1.360))
}

for side in ("R", "L"):
    name = "Hand_"+side
    a = joint[name]
    d = grips[side] - a
    length = d.length

    axial(G[name], a, d, [
        (-0.030, 0.024, 0.024),
        (0.003, 0.036, 0.034),
        (length-0.012, 0.043, 0.045),
        (length+0.026, 0.039, 0.041),
        (length+0.039, 0.026, 0.029)
    ], HEX, [rubber, deep, rubber, rubber])


# Neck and head leaning left to clear the launcher.

g = G["Head"]

loft(g, [
    (0.000, 0.000, 1.455, 0.059, 0.059),
    (0.012, 0.000, 1.517, 0.061, 0.060),
    (0.026,-0.004, 1.595, 0.057, 0.058)
], HEX, [rubber, cloth])


# The unhelmeted skull and jaw span 0.230 metres.

loft(g, [
    (0.030,-0.029, 1.550, 0.039, 0.051),
    (0.030,-0.022, 1.579, 0.060, 0.069),
    (0.030,-0.014, 1.642, 0.076, 0.084),
    (0.032,-0.011, 1.720, 0.077, 0.085),
    (0.032,-0.008, 1.780, 0.054, 0.062)
], OCT, [skin, skin, skin, skin])


# Armoured helmet with a forward brow and protective rear skirt.

loft(g, [
    (0.032, 0.021, 1.624, 0.085, 0.067),
    (0.032, 0.006, 1.679, 0.093, 0.094),
    (0.032,-0.006, 1.704, 0.096, 0.110),
    (0.034,-0.003, 1.765, 0.090, 0.096),
    (0.035, 0.001, 1.795, 0.065, 0.071),
    (0.035, 0.002, 1.800, 0.046, 0.054)
], OCT, [deep, steel, olive, sage, olive])


# Single prominent yellow right-eye lens.

axial(g, (-0.009, -0.082, 1.658), (0,-1,0), [
    (0.000, 0.048, 0.038),
    (0.027, 0.049, 0.037),
    (0.038, 0.041, 0.030)
], circle(8, PI/8), [rubber, steel],
   capmats=(rubber, steel))

axial(g, (-0.009, -0.118, 1.658), (0,-1,0), [
    (0.000, 0.036, 0.026),
    (0.008, 0.032, 0.023)
], circle(8, PI/8), glow)


# Recessed unlit left eye.

box(g, (0.069, -0.096, 1.657),
    (0.048, 0.015, 0.019), glass)


# Compact respirator exposing the jaw and cheekbones.

loft(g, [
    (0.029,-0.094, 1.557, 0.025, 0.019),
    (0.029,-0.107, 1.579, 0.043, 0.030),
    (0.029,-0.105, 1.610, 0.043, 0.028),
    (0.029,-0.098, 1.635, 0.021, 0.017)
], HEX, [rubber, steel, rubber])

axial(g, (0.029,-0.130,1.589), (0,-1,0), [
    (0.000, 0.025, 0.020),
    (0.014, 0.023, 0.018)
], circle(6), steel, capmats=(steel, black))


# Helmet communications housing and respirator hose.

axial(g, (0.105, 0.002, 1.662), (1,0,0), [
    (0.000, 0.035, 0.043),
    (0.024, 0.032, 0.038)
], HEX, deep, reference=(0,1,0))

rod(
    g,
    (0.064,-0.112,1.584),
    (0.098,-0.070,1.544),
    0.010, rubber, 5
)

rod(
    g,
    (0.098,-0.070,1.544),
    (0.085,-0.011,1.492),
    0.010, rubber, 5
)


# Shoulder launcher.
# The entire weapon belongs to its dedicated rigid bone.

g = G["Weapon"]

launcher_start = V((-0.160, 0.300, 1.560))
launcher_axis = V((0, -1, 0))

# Ten-sided cross section with full 0.160 m outside diameter.
# The continuous annular profile gives both ends real wall thickness.
# A single uninterrupted inner bore avoids redundant hidden rings.

tube_section = circle(10, 0.0)

tube_profile = [
    (0.000, 0.080, 0.080),
    (0.042, 0.080, 0.080),
    (0.062, 0.075, 0.075),
    (0.300, 0.075, 0.075),
    (0.340, 0.075, 0.075),
    (0.780, 0.075, 0.075),
    (0.814, 0.075, 0.075),
    (1.064, 0.075, 0.075),
    (1.080, 0.080, 0.080),
    (1.150, 0.080, 0.080),
    (1.150, 0.064, 0.064),
    (0.000, 0.064, 0.064)
]

axial(
    g,
    launcher_start,
    launcher_axis,
    tube_profile,
    tube_section,
    [
        steel,
        rust,
        deep,
        yellow,
        olive,
        yellow,
        olive,
        steel,
        steel,
        edge,
        black,
        rust
    ],
    closed=True
)


# Recessed rocket nose visible through the front opening.

axial(g, launcher_start, launcher_axis, [
    (0.928, 0.056, 0.056),
    (1.036, 0.056, 0.056),
    (1.083, 0.047, 0.047),
    (1.119, 0.027, 0.027),
    (1.137, 0.008, 0.008)
], circle(8, PI/8), [steel, deep, sage, yellow],
   capmats=(black, edge))


# Underslung receiver.

loft(g, [
    (-0.143, -0.373, 1.452, 0.040, 0.119),
    (-0.150, -0.375, 1.489, 0.046, 0.142),
    (-0.155, -0.375, 1.514, 0.051, 0.146)
], RECT, [steel, deep])


# Two swept grips passing through the closed fists.

for side, mount in [
    ("R", (-0.138,-0.285,1.477)),
    ("L", (-0.130,-0.461,1.477))
]:
    a = V(mount)
    target = grips[side]
    d = target - a
    length = d.length

    axial(g, a, d, [
        (0.000, 0.023, 0.023),
        (0.039, 0.020, 0.022),
        (length+0.035, 0.017, 0.020)
    ], RECT, [steel, rubber])


# Offset sight on the soldier's left side of the launcher.

beam(
    g,
    (-0.106,-0.292,1.548),
    (-0.017,-0.292,1.557),
    0.029, 0.028, steel
)

box(
    g,
    (-0.012,-0.292,1.565),
    (0.044,0.075,0.028),
    deep
)

axial(g, (-0.012,-0.242,1.580), (0,-1,0), [
    (0.000, 0.024, 0.023),
    (0.023, 0.024, 0.023),
    (0.102, 0.020, 0.020)
], circle(6, PI/6), [steel, deep],
   capmats=(glass, glass))

axial(g, (-0.012,-0.343,1.580), (0,-1,0), [
    (0.000, 0.011, 0.011),
    (0.004, 0.010, 0.010)
], circle(6), amber)


# Validate the explicit topology before creating scene objects.

triangle_count = sum(part.triangles() for part in G.values())

assert triangle_count <= 2900, (
    "Triangle budget exceeded: %d" % triangle_count
)

objects = []

for bone in joint:
    part = G[bone]

    assert part.faces, "Missing geometry for " + bone
    assert len(part.faces) == len(part.indices)

    objects.append(part.finish())


# Verify Blender's final tessellation.

actual_triangles = 0

for obj in objects:
    obj.data.calc_loop_triangles()
    actual_triangles += len(obj.data.loop_triangles)

assert actual_triangles <= 2900, (
    "Final triangle budget exceeded: %d" % actual_triangles
)

assert len(objects) == len(joint)
