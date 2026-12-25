import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)

# soldier_sniper
# Metres, Z up, forward -Y. One rigid mesh per skeleton bone.

V = Vector
PI = math.pi
TAU = 2.0 * PI

J = {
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
    "Thigh_L":    (0.100, 0.000, 0.900),
    "Shin_L":     (0.110,-0.180, 0.509),
    "Foot_L":     (0.120,-0.160, 0.090),
    "Weapon":     (-0.130,-0.080, 1.430),
}

J = {name: V(co) for name, co in J.items()}

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

materials = []


def material(name, color, metal, rough, wear=None,
             scale=15.0, grain=180.0, bump=0.10,
             emission=None, streak=False, oxide=False):

    m = bpy.data.materials.new(name)

    if m.node_tree is None:
        m.use_nodes = True

    m.diffuse_color = (*color, 1.0)

    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (780, 40)

    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (470, 40)

    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Emission Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Emission Strength"].default_value = 0.0

    if emission is not None:
        shader.inputs["Emission Color"].default_value = (*emission, 1.0)
        shader.inputs["Emission Strength"].default_value = 1.0

    if wear is not None:
        tex = nodes.new("ShaderNodeTexCoord")
        tex.location = (-1120, 30)
        coords = tex.outputs["Object"]

        if streak:
            stretch = nodes.new("ShaderNodeVectorMath")
            stretch.operation = 'MULTIPLY'
            stretch.location = (-910, 240)
            stretch.inputs[1].default_value = (2.4, 2.4, 0.68)
            links.new(coords, stretch.inputs[0])
            coords = stretch.outputs[0]

        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-670, 240)
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.64
        links.new(coords, noise.inputs["Vector"])

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-350, 245)
        cr = ramp.color_ramp

        cr.elements[0].position = 0.235
        cr.elements[0].color = (
            color[0] * 0.53,
            color[1] * 0.55,
            color[2] * 0.57,
            1.0
        )

        cr.elements[1].position = 0.765
        cr.elements[1].color = (*wear, 1.0)

        e = cr.elements.new(0.49)
        e.color = (*color, 1.0)

        e = cr.elements.new(0.655)
        e.color = (
            color[0] * 1.20,
            color[1] * 1.20,
            color[2] * 1.18,
            1.0
        )

        if oxide:
            e = cr.elements.new(0.715)
            e.color = (0.100, 0.051, 0.028, 1.0)

        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])

        fine = nodes.new("ShaderNodeTexNoise")
        fine.location = (-620, -180)
        fine.inputs["Scale"].default_value = grain
        fine.inputs["Detail"].default_value = 2.0
        fine.inputs["Roughness"].default_value = 0.63
        links.new(tex.outputs["Object"], fine.inputs["Vector"])

        normal = nodes.new("ShaderNodeBump")
        normal.location = (140, -120)
        normal.inputs["Strength"].default_value = bump
        normal.inputs["Distance"].default_value = 0.00045

        links.new(fine.outputs["Fac"], normal.inputs["Height"])
        links.new(normal.outputs["Normal"], shader.inputs["Normal"])

        roughmap = nodes.new("ShaderNodeMapRange")
        roughmap.location = (-130, -300)
        roughmap.inputs["To Min"].default_value = max(0.0, rough - 0.10)
        roughmap.inputs["To Max"].default_value = min(1.0, rough + 0.10)

        links.new(fine.outputs["Fac"], roughmap.inputs["Value"])
        links.new(roughmap.outputs["Result"], shader.inputs["Roughness"])

    materials.append(m)
    return len(materials) - 1


SUIT = material(
    "Carbon tactical weave",
    (0.036, 0.044, 0.050), 0.035, 0.83,
    (0.084, 0.093, 0.091), 15, 230, 0.13
)

FLEX = material(
    "Black joint fabric",
    (0.015, 0.020, 0.024), 0.02, 0.90,
    (0.042, 0.048, 0.048), 24, 260, 0.13
)

CLOTH = material(
    "Dusty petrol teal cloth",
    (0.042, 0.112, 0.113), 0.01, 0.87,
    (0.139, 0.178, 0.158), 8, 215, 0.15,
    streak=True
)

FOLD = material(
    "Weathered charcoal mantle",
    (0.028, 0.064, 0.067), 0.01, 0.91,
    (0.086, 0.119, 0.110), 9, 220, 0.14,
    streak=True
)

LINING = material(
    "Deep hood lining",
    (0.005, 0.008, 0.011), 0.0, 0.97,
    (0.019, 0.025, 0.028), 18, 205, 0.08
)

PLATE = material(
    "Chipped graphite ceramic",
    (0.100, 0.124, 0.131), 0.43, 0.52,
    (0.265, 0.276, 0.245), 23, 150, 0.10,
    streak=True
)

GUN = material(
    "Dark phosphate gunmetal",
    (0.041, 0.056, 0.066), 0.78, 0.43,
    (0.174, 0.185, 0.174), 26, 185, 0.08
)

STEEL = material(
    "Abraded steel",
    (0.128, 0.150, 0.154), 0.82, 0.39,
    (0.290, 0.290, 0.255), 34, 210, 0.07
)

RUBBER = material(
    "Vulcanised rubber",
    (0.013, 0.017, 0.020), 0.03, 0.81,
    (0.054, 0.049, 0.041), 21, 165, 0.12
)

MASK = material(
    "Respirator graphite",
    (0.022, 0.031, 0.036), 0.38, 0.57,
    (0.084, 0.095, 0.088), 30, 180, 0.08
)

OXIDE = material(
    "Heat oxidised muzzle steel",
    (0.050, 0.042, 0.036), 0.68, 0.59,
    (0.174, 0.084, 0.043), 18, 170, 0.11,
    streak=True, oxide=True
)

LENS = material(
    "Smoked optical glass",
    (0.005, 0.041, 0.050), 0.54, 0.14
)

CYAN = material(
    "Active cyan visor",
    (0.008, 0.72, 0.95), 0.08, 0.22,
    emission=(0.025, 6.5, 9.0)
)

RAIL = material(
    "Cyan rail conductors",
    (0.004, 0.36, 0.50), 0.20, 0.30,
    emission=(0.008, 2.0, 3.1)
)

# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

parts = {
    name: {
        "verts": [],
        "faces": [],
        "mats": [],
        "smooth": []
    }
    for name in J
}


def component(bone, vertices, faces, mats, smooth=False):
    data = parts[bone]
    offset = len(data["verts"])

    data["verts"].extend(
        tuple(V(point) - J[bone]) for point in vertices
    )

    data["faces"].extend(
        tuple(i + offset for i in face) for face in faces
    )

    if isinstance(mats, int):
        data["mats"].extend([mats] * len(faces))
    else:
        data["mats"].extend(mats)

    if isinstance(smooth, bool):
        data["smooth"].extend([smooth] * len(faces))
    else:
        data["smooth"].extend(smooth)


def loft(bone, rings, mat, smooth=False, side_material=None,
         caps=None, closed=False):

    n = len(rings[0])
    assert n >= 3
    assert all(len(ring) == n for ring in rings)

    verts = [point for ring in rings for point in ring]

    faces = []
    mats = []
    shading = []

    count = len(rings) if closed else len(rings) - 1

    for i in range(count):
        a = i * n
        b = ((i + 1) % len(rings)) * n

        for j in range(n):
            k = (j + 1) % n

            faces.append((a + j, a + k, b + k, b + j))
            mats.append(side_material(i, j) if side_material else mat)
            shading.append(smooth)

    if not closed:
        faces.append(tuple(reversed(range(n))))
        start = (len(rings) - 1) * n
        faces.append(tuple(start + j for j in range(n)))

        mats.extend(caps if caps is not None else (mat, mat))
        shading.extend((False, False))

    component(bone, verts, faces, mats, shading)


def z_ring(x, y, z, rx, ry, n=8, phase=0.0):
    return [
        (
            x + rx * math.cos(phase + TAU * i / n),
            y + ry * math.sin(phase + TAU * i / n),
            z
        )
        for i in range(n)
    ]


def torso(bone, profiles, mat, n=8, smooth=False,
          side_material=None):

    rings = [
        z_ring(x, y, z, rx, ry, n, PI / n)
        for z, x, y, rx, ry in profiles
    ]

    loft(bone, rings, mat, smooth, side_material)


def frame(a, b, reference=(1, 0, 0)):
    d = (V(b) - V(a)).normalized()

    u = V(reference)
    u -= d * u.dot(d)

    if u.length < 0.00001:
        u = V((0, 1, 0))
        u -= d * u.dot(d)

    u.normalize()
    v = d.cross(u).normalized()

    return d, u, v


def tube(bone, a, b, profiles, mat, n=6, smooth=False,
         side_material=None, phase=0.0,
         reference=(1, 0, 0), caps=None):

    a = V(a)
    b = V(b)

    d, u, v = frame(a, b, reference)
    rings = []

    for t, ru, rv in profiles:
        c = a.lerp(b, t)

        rings.append([
            c
            + u * (ru * math.cos(phase + TAU * j / n))
            + v * (rv * math.sin(phase + TAU * j / n))
            for j in range(n)
        ])

    loft(bone, rings, mat, smooth, side_material, caps)


def cylinder(bone, a, b, radius, mat, n=8,
             smooth=False, radius2=None):

    if radius2 is None:
        radius2 = radius

    tube(
        bone, a, b,
        [(0, radius, radius), (1, radius2, radius2)],
        mat, n, smooth
    )


def box(bone, center, size, mat):
    c = V(center)
    sx, sy, sz = (q * 0.5 for q in size)

    rings = [
        [
            c + V((-sx, -sy, z)),
            c + V(( sx, -sy, z)),
            c + V(( sx,  sy, z)),
            c + V((-sx,  sy, z))
        ]
        for z in (-sz, sz)
    ]

    loft(bone, rings, mat)


def prism_x(bone, x, width, yz, mat):
    rings = [
        [(x + dx, y, z) for y, z in yz]
        for dx in (-width * 0.5, width * 0.5)
    ]

    loft(bone, rings, mat)


def prism_y(bone, y, depth, xz, mat):
    rings = [
        [(x, y + dy, z) for x, z in xz]
        for dy in (-depth * 0.5, depth * 0.5)
    ]

    loft(bone, rings, mat)


def chamfer_y(bone, x, y0, y1, z, w, h, cut, mat,
              side_material=None):

    hw = w * 0.5
    hh = h * 0.5
    c = min(cut, hw * 0.8, hh * 0.8)

    outline = [
        (-hw + c, -hh),
        ( hw - c, -hh),
        ( hw, -hh + c),
        ( hw,  hh - c),
        ( hw - c, hh),
        (-hw + c, hh),
        (-hw, hh - c),
        (-hw, -hh + c)
    ]

    rings = [
        [(x + dx, y, z + dz) for dx, dz in outline]
        for y in (y0, y1)
    ]

    loft(bone, rings, mat, False, side_material)


def elbow_clearance(point, bone):
    if bone in ("UpperArm_R", "ForeArm_R") and point.x < -0.321:
        point.x = -0.321 - (
            0.0085 * math.tanh((-0.321 - point.x) / 0.0085)
        )
    return point


def limb(bone, end, start_radius, belly_radius,
         end_radius, flatten=0.96):

    a = J[bone]
    b = J[end]
    d, u, v = frame(a, b)

    p = 0.030 / (b - a).length

    profiles = [
        (-p,       start_radius * 0.49),
        (-p * .40, start_radius * 0.91),
        (0.105,    start_radius),
        (0.365,    belly_radius),
        (0.790,    end_radius * 1.14),
        (1.000,    end_radius),
        (1.0 + p,  end_radius * 0.48),
    ]

    rings = []

    for t, radius in profiles:
        c = a.lerp(b, t)
        ring = []

        for j in range(6):
            angle = PI / 6 + TAU * j / 6

            point = (
                c
                + u * (radius * math.cos(angle))
                + v * (radius * flatten * math.sin(angle))
            )

            ring.append(elbow_clearance(point, bone))

        rings.append(ring)

    def fabric(i, j):
        return FLEX if i in (0, 1, 5) else SUIT

    loft(bone, rings, SUIT, True, fabric)


def band(bone, end, t0, t1, r0, r1,
         mat, n=6, flatten=0.94):

    tube(
        bone, J[bone], J[end],
        [
            (t0, r0, r0 * flatten),
            (t1, r1, r1 * flatten)
        ],
        mat, n, False, phase=PI / n
    )


def guard(bone, end, profiles, mat, forward=(0, -1, 0)):
    a = J[bone]
    b = J[end]

    d = (b - a).normalized()

    f = V(forward)
    f -= d * f.dot(d)
    f.normalize()

    u = d.cross(f).normalized()

    rings = []

    for t, width, depth, thickness in profiles:
        c = a.lerp(b, t)

        ring = [
            c - u * width + f * (depth - thickness),
            c - u * width + f * depth,
            c - u * (width * 0.47) + f * (depth + thickness * 0.55),
            c + u * (width * 0.47) + f * (depth + thickness * 0.55),
            c + u * width + f * depth,
            c + u * width + f * (depth - thickness),
        ]

        rings.append([elbow_clearance(p, bone) for p in ring])

    def panel_material(i, j):
        if j == 5:
            return RUBBER
        if j in (0, 4):
            return GUN
        return mat

    loft(bone, rings, mat, False, panel_material)


# ---------------------------------------------------------------------------
# Pelvis, abdomen and slim plate carrier
# ---------------------------------------------------------------------------

torso("Hips", [
    (0.842, 0.000, 0.006, 0.139, 0.097),
    (0.910, 0.000, 0.003, 0.198, 0.128),
    (0.973, 0.000, 0.003, 0.189, 0.122),
    (1.083, 0.000, 0.000, 0.166, 0.109),
], SUIT, 8, True)

torso("Spine", [
    (1.026, 0.000, 0.000, 0.167, 0.110),
    (1.088, 0.000, 0.001, 0.168, 0.114),
    (1.158,-0.004, 0.000, 0.182, 0.121),
    (1.252,-0.008,-0.005, 0.195, 0.129),
], SUIT, 8, True)

torso("Hips", [
    (0.984, 0.000, 0.002, 0.190, 0.131),
    (1.045, 0.000, 0.001, 0.181, 0.123),
], RUBBER, 8)

for s in (-1, 1):
    prism_x("Hips", s * 0.166, 0.055, [
        (-0.073, 0.944),
        ( 0.025, 0.944),
        ( 0.053, 0.966),
        ( 0.049, 1.033),
        (-0.074, 1.033),
        (-0.084, 0.974)
    ], GUN)

torso("Chest", [
    (1.184,-0.006,-0.002, 0.185, 0.121),
    (1.275,-0.009,-0.006, 0.210, 0.139),
    (1.368,-0.008,-0.003, 0.229, 0.142),
    (1.423,-0.006, 0.000, 0.238, 0.119),
    (1.470,-0.012,-0.002, 0.155, 0.098),
], SUIT, 8, True)

torso("Chest", [
    (1.169,-0.006,-0.006, 0.189, 0.131),
    (1.300,-0.008,-0.009, 0.221, 0.149),
    (1.392,-0.009,-0.007, 0.219, 0.145),
], MASK, 8, False)

# Flat ceramic strike face for runtime decals.
prism_y("Chest", -0.143, 0.034, [
    (-0.148, 1.220),
    (-0.121, 1.183),
    ( 0.107, 1.183),
    ( 0.143, 1.220),
    ( 0.148, 1.345),
    ( 0.094, 1.407),
    (-0.103, 1.407),
    (-0.155, 1.347)
], PLATE)

# ---------------------------------------------------------------------------
# Legs and fitted knee and shin protection
# ---------------------------------------------------------------------------

for side in ("R", "L"):
    thigh = "Thigh_" + side
    shin = "Shin_" + side
    foot = "Foot_" + side

    limb(thigh, shin, 0.100, 0.103, 0.070, 0.98)
    limb(shin, foot, 0.070, 0.080, 0.049, 0.96)

    band(
        thigh, shin, 0.355, 0.433,
        0.106, 0.103, RUBBER, flatten=0.985
    )

    guard(shin, foot, [
        (-0.075, 0.045, 0.046, 0.034),
        ( 0.012, 0.066, 0.066, 0.039),
        ( 0.119, 0.057, 0.061, 0.034),
        ( 0.172, 0.040, 0.048, 0.027),
    ], PLATE)

    guard(shin, foot, [
        (0.148, 0.047, 0.056, 0.030),
        (0.282, 0.053, 0.066, 0.033),
        (0.655, 0.043, 0.052, 0.027),
        (0.818, 0.032, 0.042, 0.023),
    ], PLATE)

    band(
        shin, foot, 0.755, 0.833,
        0.061, 0.057, RUBBER, flatten=0.96
    )

    # -----------------------------------------------------------------------
    # Anatomical combat boot
    # -----------------------------------------------------------------------

    x, y, z = J[foot]
    mirror = -1.0 if side == "R" else 1.0

    # Outsole, vamp and instep are shaped independently.
    # Exact outer dimensions are 290 mm by 100 mm.
    outline = [
        (-0.031, 0.059),
        (-0.043, 0.034),
        (-0.043,-0.082),
        (-0.050,-0.160),
        (-0.037,-0.215),
        (-0.011,-0.231),
        ( 0.024,-0.226),
        ( 0.046,-0.198),
        ( 0.050,-0.140),
        ( 0.039, 0.043),
    ]

    outline = [(dx * mirror, dy) for dx, dy in outline]

    sole_bottom = []
    sole_top = []
    vamp = []
    instep = []
    ankle = []

    for dx, dy in outline:
        sole_bottom.append((
            x + dx * 0.948,
            y + dy,
            0.0
        ))

        sole_top.append((
            x + dx,
            y + dy,
            0.019 if dy > -0.195 else 0.023
        ))

        if dy < -0.210:
            height = 0.048
        elif dy < -0.155:
            height = 0.057
        elif dy < -0.080:
            height = 0.071
        else:
            height = 0.086

        vamp.append((
            x + dx * 0.948,
            y + dy * 0.970,
            height
        ))

        if dy < -0.140:
            upper_y = -0.101 + (dy + 0.140) * 0.29
            upper_z = 0.084
        elif dy < -0.035:
            upper_y = dy * 0.77
            upper_z = 0.104
        else:
            upper_y = dy * 0.93
            upper_z = 0.116

        instep.append((
            x + dx * 0.87,
            y + upper_y,
            upper_z
        ))

        ankle.append((
            x + dx * 0.91,
            y + 0.002 + (dy + 0.065) * 0.333,
            0.152 if dy > -0.100 else 0.140
        ))

    def boot_material(i, j):
        if i == 0:
            return RUBBER
        if i == 1 and j in (3, 4, 5, 6):
            return GUN
        if i == 1 and j in (0, 8, 9):
            return RUBBER
        if i == 3:
            return FLEX
        return SUIT

    loft(
        foot, [sole_bottom, sole_top, vamp, instep, ankle],
        SUIT, False, boot_material,
        caps=(RUBBER, FLEX)
    )

# ---------------------------------------------------------------------------
# Thigh-mounted sidearm holster
# ---------------------------------------------------------------------------

def thigh_holster():
    bone = "Thigh_L"
    a = J[bone]
    b = J["Shin_L"]

    d, u, v = frame(a, b)

    def point(t, lateral, forward):
        return a.lerp(b, t) + u * lateral + v * forward

    profile = [
        (0.170, -0.047),
        (0.154,  0.034),
        (0.221,  0.058),
        (0.536,  0.049),
        (0.602,  0.019),
        (0.587, -0.034),
        (0.493, -0.055),
        (0.265, -0.056),
    ]

    rings = [
        [point(t, lateral, forward) for t, forward in profile]
        for lateral in (0.069, 0.124)
    ]

    loft(
        bone, rings, GUN, False,
        lambda i, j: RUBBER if j in (0, 1, 2) else GUN,
        caps=(RUBBER, PLATE)
    )

    grip = [
        (0.080,-0.082),
        (0.074,-0.044),
        (0.205, 0.008),
        (0.253,-0.029),
        (0.169,-0.065),
    ]

    loft(
        bone,
        [
            [point(t, lateral, forward) for t, forward in grip]
            for lateral in (0.086, 0.119)
        ],
        RUBBER
    )


thigh_holster()

# ---------------------------------------------------------------------------
# Arms and closed gripping hands
# ---------------------------------------------------------------------------

for side in ("R", "L"):
    upper = "UpperArm_" + side
    fore = "ForeArm_" + side
    hand = "Hand_" + side

    limb(upper, fore, 0.081, 0.075, 0.053, 0.95)
    limb(fore, hand, 0.054, 0.065, 0.043, 0.94)

    band(
        fore, hand, 0.778, 0.935,
        0.053, 0.048, RUBBER, flatten=0.95
    )

    facing = (
        (-0.70, -0.10, 0.75)
        if side == "R"
        else (0.45, -0.25, 0.90)
    )

    guard(fore, hand, [
        (0.179, 0.035, 0.042, 0.022),
        (0.345, 0.043, 0.052, 0.024),
        (0.732, 0.031, 0.041, 0.019),
    ], GUN, facing)

tube(
    "Hand_R",
    J["Hand_R"],
    (-0.130, -0.347, 1.343),
    [
        (-0.23, 0.032, 0.032),
        ( 0.08, 0.042, 0.039),
        ( 0.54, 0.048, 0.049),
        ( 0.89, 0.044, 0.046),
        ( 1.00, 0.030, 0.036),
    ],
    RUBBER, 6, True, phase=PI / 6
)

tube(
    "Hand_L",
    J["Hand_L"],
    (-0.116, -0.516, 1.371),
    [
        (-0.22, 0.032, 0.031),
        ( 0.10, 0.041, 0.038),
        ( 0.55, 0.049, 0.042),
        ( 0.87, 0.045, 0.042),
        ( 1.00, 0.032, 0.031),
    ],
    RUBBER, 6, True, phase=PI / 6
)

# ---------------------------------------------------------------------------
# Neck, anatomical head and recessed respirator
# ---------------------------------------------------------------------------

tube(
    "Head",
    (-0.012, 0.000, 1.417),
    (-0.064,-0.031, 1.607),
    [
        (0.0, 0.083, 0.079),
        (0.5, 0.078, 0.075),
        (1.0, 0.070, 0.067),
    ],
    FLEX, 6, True
)

# Anatomical head height is exactly 230 mm.
torso("Head", [
    (1.540,-0.074,-0.071, 0.053, 0.056),
    (1.650,-0.076,-0.043, 0.089, 0.100),
    (1.770,-0.065,-0.019, 0.046, 0.053),
], LINING, 7, True)

mask_rings = []

for z, cx, cy, w, d in [
    (1.509,-0.075,-0.121, 0.044, 0.025),
    (1.541,-0.077,-0.135, 0.069, 0.034),
    (1.590,-0.078,-0.137, 0.082, 0.035),
    (1.644,-0.077,-0.126, 0.076, 0.035),
]:
    mask_rings.append([
        (cx - w,       cy + d * 0.35, z),
        (cx - w * .81, cy - d * 0.68, z),
        (cx - w * .25, cy - d,        z),
        (cx + w * .25, cy - d,        z),
        (cx + w * .81, cy - d * 0.68, z),
        (cx + w,       cy + d * 0.35, z),
        (cx,           cy + d,        z),
    ])

loft(
    "Head", mask_rings, MASK, False,
    lambda i, j: GUN if i == 0 and j in (1, 2, 3) else MASK
)

# The visor socket is embedded into the respirator.
prism_y("Head", -0.166, 0.020, [
    (-0.155, 1.602),
    (-0.145, 1.568),
    (-0.076, 1.563),
    (-0.007, 1.569),
    (-0.001, 1.601),
    (-0.076, 1.609)
], RUBBER)

# A single bright slit sits flush against the dark socket.
prism_y("Head", -0.176, 0.005, [
    (-0.151, 1.592),
    (-0.143, 1.576),
    (-0.077, 1.573),
    (-0.014, 1.577),
    (-0.006, 1.592),
    (-0.077, 1.590)
], CYAN)

# ---------------------------------------------------------------------------
# Rounded close-fitting hood
# ---------------------------------------------------------------------------

hood_profile = [
    ( 0.000,-0.130),
    ( 0.070,-0.111),
    ( 0.099,-0.049),
    ( 0.108, 0.035),
    ( 0.079, 0.108),
    ( 0.000, 0.133),
    (-0.079, 0.108),
    (-0.108, 0.035),
    (-0.099,-0.049),
    (-0.070,-0.111),
]


def hood_section(cx, cy, cz, sx, sz, brow, tilt=0.0):
    result = []

    overhang = (
        0.0, 0.08, 0.24, 0.64, 0.93,
        1.0, 0.93, 0.64, 0.24, 0.08
    )

    for i, (dx, dz) in enumerate(hood_profile):
        result.append((
            cx + dx * sx,
            cy - brow * overhang[i] + tilt * dx,
            cz + dz * sz
        ))

    return result


hood = [
    hood_section(
        -0.076,-0.117, 1.618,
        0.810, 0.765, 0.000
    ),
    hood_section(
        -0.077,-0.158, 1.620,
        0.915, 0.810, 0.034, 0.025
    ),
    hood_section(
        -0.076,-0.158, 1.626,
        1.000, 0.899, 0.043, 0.025
    ),
    hood_section(
        -0.073,-0.082, 1.643,
        1.070, 1.035, 0.015, 0.016
    ),
    hood_section(
        -0.067,-0.018, 1.659,
        1.080, 0.141 / 0.133, 0.004
    ),
    hood_section(
        -0.058, 0.038, 1.653,
        0.978, 0.992, 0.000
    ),
    hood_section(
        -0.047, 0.079, 1.653,
        0.665, 0.700, 0.000
    ),
    hood_section(
        -0.039, 0.103, 1.668,
        0.280, 0.285, 0.000
    ),
]

for ring_index, drop in (
    (2, 0.028),
    (3, 0.057),
    (4, 0.075),
    (5, 0.080),
    (6, 0.052),
):
    ring = hood[ring_index]

    for idx, factor in ((0, 1.0), (1, 0.77), (9, 0.77)):
        x, y, z = ring[idx]
        ring[idx] = (x, y, z - drop * factor)


def hood_mat(i, j):
    if i == 0:
        return LINING
    if i == 1:
        return FOLD
    if j in (0, 9):
        return FOLD
    if i >= 4 and j in (2, 7):
        return FOLD
    return CLOTH


loft(
    "Head", hood, CLOTH, False,
    hood_mat, (LINING, CLOTH)
)

# ---------------------------------------------------------------------------
# Overlapping neck drape
# ---------------------------------------------------------------------------

def collar_height(angle):
    ca = math.cos(angle)
    sa = math.sin(angle)

    return (
        1.524
        + 0.018 * ca * ca
        + 0.006 * sa
    )


def hood_skirt_ring(level):
    ring = []

    for i in range(10):
        a = -PI / 2 + TAU * i / 10
        ca = math.cos(a)
        sa = math.sin(a)

        if level == 0:
            x = -0.057 + 0.109 * ca
            y = -0.033 + 0.114 * sa
            z = 1.574 + 0.013 * sa

        elif level == 1:
            x = -0.033 + 0.146 * ca
            y = -0.017 + 0.134 * sa
            z = collar_height(a) + 0.011

        elif level == 2:
            x = -0.014 + 0.226 * ca
            y = -0.007 + 0.162 * sa
            z = collar_height(a) - 0.050

        else:
            # The underside buries into the mantle and neck.
            x = -0.014 + 0.188 * ca
            y = -0.007 + 0.128 * sa
            z = collar_height(a) - 0.067

        ring.append((x, y, z))

    return ring


skirt = [hood_skirt_ring(i) for i in range(4)]

loft(
    "Head", skirt, CLOTH, False,
    lambda i, j: (
        FOLD if i == 2 or j in (1, 4, 6, 9)
        else CLOTH
    ),
    caps=(LINING, FOLD)
)

# ---------------------------------------------------------------------------
# Shoulder mantle
# ---------------------------------------------------------------------------

# The raised lateral shoulder profile encloses the upper-arm joint caps.
# The front cut follows the rifle stock and the supporting arm.
# The rear hem retains an irregular torn silhouette down to 1.020 m.

mantle_edge = [
    ( 0.000,-0.176, 1.330),
    ( 0.076,-0.174, 1.293),
    ( 0.151,-0.161, 1.327),
    ( 0.209,-0.146, 1.270),
    ( 0.276,-0.103, 1.302),
    ( 0.294,-0.009, 1.238),
    ( 0.277, 0.070, 1.269),
    ( 0.235, 0.132, 1.167),
    ( 0.196, 0.158, 1.201),
    ( 0.146, 0.181, 1.086),
    ( 0.096, 0.188, 1.144),
    ( 0.048, 0.197, 1.020),
    ( 0.004, 0.190, 1.103),
    (-0.042, 0.198, 1.047),
    (-0.087, 0.187, 1.128),
    (-0.137, 0.179, 1.066),
    (-0.181, 0.159, 1.165),
    (-0.231, 0.130, 1.133),
    (-0.270, 0.071, 1.240),
    (-0.302, 0.008, 1.224),
    (-0.294,-0.074, 1.303),
    (-0.253,-0.129, 1.347),
    (-0.175,-0.139, 1.397),
    (-0.089,-0.158, 1.363),
]

collar = []
shoulders = []
hem = []

for i, (x, y, z) in enumerate(mantle_edge):
    a = math.atan2(y / 0.18, x / 0.25)
    ca = math.cos(a)
    sa = math.sin(a)

    fold = 0.004 if i % 2 == 0 else -0.003

    collar.append((
        -0.019 + 0.130 * ca,
        -0.006 + 0.115 * sa,
        collar_height(a)
    ))

    shoulders.append((
        -0.004 + (0.291 + fold) * ca,
        (0.177 + fold) * sa,
        1.459 + 0.032 * ca * ca + 0.003 * ca
    ))

    hem.append((x, y, z))


def inner_mantle(ring, inset, drop):
    result = []

    for x, y, z in ring:
        inward = V((x + 0.008, y, 0))

        if inward.length > 0:
            inward.normalize()

        result.append((
            x - inward.x * inset,
            y - inward.y * inset,
            z - drop
        ))

    return result


mantle_rings = [
    collar,
    shoulders,
    hem,
    inner_mantle(hem, 0.007, -0.003),
    inner_mantle(shoulders, 0.009, 0.009),
    inner_mantle(collar, 0.008, 0.008),
]


def mantle_mat(i, j):
    if i >= 3:
        return LINING
    if i == 2:
        return FOLD
    if j in (1, 5, 8, 11, 13, 16, 19, 22):
        return FOLD
    return CLOTH


loft(
    "Chest", mantle_rings,
    CLOTH, False, mantle_mat,
    closed=True
)

# ---------------------------------------------------------------------------
# Electromagnetic sniper rifle
# ---------------------------------------------------------------------------

W = "Weapon"
X = -0.130
Z = 1.430

# Shoulder stock.
prism_x(W, X, 0.062, [
    (-0.080, 1.381),
    (-0.080, 1.468),
    (-0.112, 1.480),
    (-0.221, 1.463),
    (-0.282, 1.458),
    (-0.282, 1.410),
    (-0.224, 1.404),
    (-0.148, 1.421),
    (-0.116, 1.382)
], GUN)

box(
    W, (X, -0.089, 1.429),
    (0.076, 0.018, 0.098), RUBBER
)

# Pistol grip enclosed by the firing hand.
prism_x(W, X, 0.046, [
    (-0.277, 1.302),
    (-0.318, 1.294),
    (-0.349, 1.392),
    (-0.338, 1.416),
    (-0.298, 1.408),
    (-0.294, 1.368)
], RUBBER)

# Receiver with unobstructed lateral decal surfaces.
chamfer_y(
    W, X, -0.226, -0.567, Z,
    0.088, 0.102, 0.014, GUN,
    lambda i, j: PLATE if j in (2, 6) else GUN
)

# Removable power cell.
prism_x(W, X, 0.064, [
    (-0.351, 1.401),
    (-0.352, 1.337),
    (-0.387, 1.316),
    (-0.438, 1.327),
    (-0.441, 1.390),
    (-0.421, 1.406)
], GUN)

# Support-hand cradle.
chamfer_y(
    W, X, -0.444, -0.566, 1.378,
    0.077, 0.047, 0.009, RUBBER
)

# Forward acceleration housing.
chamfer_y(
    W, X, -0.545, -0.740, Z,
    0.078, 0.080, 0.012, PLATE
)

# Central barrel.
cylinder(
    W,
    (X, -0.698, Z),
    (X, -1.327, Z),
    0.018, GUN, 8
)

# Paired electromagnetic rails and luminous conductors.
for s in (-1, 1):
    rx = X + s * 0.025

    box(
        W,
        (rx, -1.006, Z),
        (0.016, 0.628, 0.040),
        GUN
    )

    box(
        W,
        (X + s * 0.0335, -1.005, Z + 0.003),
        (0.0035, 0.565, 0.0065),
        RAIL
    )

# Muzzle collar and recessed bore.
chamfer_y(
    W, X, -1.287, -1.347, Z,
    0.080, 0.065, 0.011, OXIDE
)

cylinder(
    W,
    (X, -1.345, Z),
    (X, -1.350, Z),
    0.021, RUBBER, 8
)

# Machined optic base.
prism_x(W, X, 0.053, [
    (-0.260, 1.476),
    (-0.264, 1.502),
    (-0.293, 1.515),
    (-0.461, 1.515),
    (-0.493, 1.502),
    (-0.493, 1.476)
], GUN)

for mount_y in (-0.326, -0.439):
    prism_x(W, X, 0.057, [
        (mount_y - 0.023, 1.505),
        (mount_y - 0.021, 1.549),
        (mount_y - 0.015, 1.567),
        (mount_y + 0.015, 1.567),
        (mount_y + 0.021, 1.549),
        (mount_y + 0.023, 1.505)
    ], STEEL)

# The sight axis is exactly z=1.580.
tube(
    W,
    (X, -0.231, 1.580),
    (X, -0.645, 1.580),
    [
        (0.000, 0.044, 0.044),
        (0.100, 0.045, 0.045),
        (0.185, 0.034, 0.034),
        (0.580, 0.033, 0.033),
        (0.775, 0.053, 0.053),
        (1.000, 0.053, 0.053),
    ],
    GUN, 8, False,
    lambda i, j: RUBBER
    if i == 0
    else (STEEL if i == 3 else GUN),
    phase=PI / 8,
    caps=(LENS, GUN)
)

cylinder(
    W,
    (X, -0.644, 1.580),
    (X, -0.649, 1.580),
    0.043, LENS, 8
)

cylinder(
    W,
    (X, -0.410, 1.602),
    (X, -0.410, 1.639),
    0.024, GUN, 6
)

# ---------------------------------------------------------------------------
# Geometry validation and assembly
# ---------------------------------------------------------------------------

triangle_budget = 2900

planned_triangles = sum(
    len(face) - 2
    for data in parts.values()
    for face in data["faces"]
)

assert planned_triangles <= triangle_budget, (
    "soldier_sniper planned triangle count: "
    + str(planned_triangles)
)

objects = []
total_triangles = 0

for bone, data in parts.items():
    assert data["verts"] and data["faces"], bone
    assert len(data["faces"]) == len(data["mats"]), bone
    assert len(data["faces"]) == len(data["smooth"]), bone

    mesh = bpy.data.meshes.new("soldier_sniper_" + bone)

    mesh.from_pydata(
        data["verts"],
        [],
        data["faces"]
    )

    mesh.update()

    for mat in materials:
        mesh.materials.append(mat)

    for poly, mi, smooth in zip(
        mesh.polygons,
        data["mats"],
        data["smooth"]
    ):
        poly.material_index = mi
        poly.use_smooth = smooth

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()

    bmesh.ops.recalc_face_normals(
        bm, faces=list(bm.faces)
    )

    bm.normal_update()

    unseen = set(bm.faces)

    while unseen:
        seed = unseen.pop()
        island = [seed]
        stack = [seed]

        while stack:
            face = stack.pop()

            for edge in face.edges:
                for neighbour in edge.link_faces:
                    if neighbour in unseen:
                        unseen.remove(neighbour)
                        island.append(neighbour)
                        stack.append(neighbour)

        origin = island[0].verts[0].co.copy()
        volume6 = 0.0

        for face in island:
            coords = [vert.co - origin for vert in face.verts]
            a = coords[0]

            for i in range(1, len(coords) - 1):
                volume6 += a.dot(
                    coords[i].cross(coords[i + 1])
                )

        assert abs(volume6) > 1.0e-12, (
            "Zero-volume geometry on " + bone
        )

        if volume6 < 0.0:
            bmesh.ops.reverse_faces(
                bm, faces=island
            )

    bm.normal_update()

    assert all(
        edge.is_manifold for edge in bm.edges
    ), "Non-manifold geometry on " + bone

    assert all(
        edge.is_contiguous for edge in bm.edges
    ), "Inconsistent surface winding on " + bone

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()
    mesh.calc_loop_triangles()

    obj = bpy.data.objects.new(
        "Bone_" + bone, mesh
    )

    bpy.context.scene.collection.objects.link(obj)

    obj.location = J[bone]
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)

    obj["asset"] = "soldier_sniper"
    obj["bone"] = bone
    obj["triangles"] = len(mesh.loop_triangles)

    objects.append(obj)
    total_triangles += len(mesh.loop_triangles)

# ---------------------------------------------------------------------------
# Final dimensional constraints
# ---------------------------------------------------------------------------

assert len(objects) == len(J)

assert total_triangles <= triangle_budget, (
    "soldier_sniper triangle budget exceeded: "
    + str(total_triangles)
)

assert total_triangles == planned_triangles

min_z = float("inf")
max_z = float("-inf")

for obj in objects:
    points = [
        vertex.co + obj.location
        for vertex in obj.data.vertices
    ]

    for p in points:
        min_z = min(min_z, p.z)
        max_z = max(max_z, p.z)

        assert p.z >= -0.00001, (
            obj.name, "below ground", tuple(p)
        )

        assert p.y <= 0.20001, (
            obj.name, "rear clearance", tuple(p)
        )

        if obj.name != "Bone_Weapon":
            assert abs(p.x) <= 0.33001, (
                obj.name, "lateral clearance", tuple(p)
            )

    if obj.name in ("Bone_Foot_R", "Bone_Foot_L"):
        boot_width = max(p.x for p in points) - min(p.x for p in points)
        boot_length = max(p.y for p in points) - min(p.y for p in points)

        assert abs(boot_width - 0.100) < 0.00001
        assert abs(boot_length - 0.290) < 0.00001
        assert abs(min(p.z for p in points)) < 0.00001

    if obj.name == "Bone_Weapon":
        assert abs(min(p.y for p in points) + 1.350) < 0.00001

assert abs(min_z) < 0.00001
assert abs(max_z - 1.800) < 0.0001
assert abs(min(p[2] for p in hem) - 1.020) < 0.00001

for i, point in enumerate(skirt[2]):
    angle = -PI / 2 + TAU * i / 10
    overlap = collar_height(angle) - point[2]
    assert abs(overlap - 0.050) < 0.00001

print(
    "soldier_sniper |",
    len(objects), "bone meshes |",
    total_triangles, "triangles |",
    triangle_budget - total_triangles,
    "triangles remaining |",
    round(max_z - min_z, 4), "m"
)
