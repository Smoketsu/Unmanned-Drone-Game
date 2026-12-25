import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)

MODEL = "soldier_rifleman"

J = {
    "Hips":       (0.000,  0.000, 0.930),
    "Spine":      (0.000,  0.000, 1.060),
    "Chest":      (0.000,  0.000, 1.220),
    "Head":       (0.000, -0.010, 1.500),
    "UpperArm_R": (-0.190, 0.000, 1.420),
    "ForeArm_R":  (-0.282,-0.098, 1.174),
    "Hand_R":     (-0.130,-0.240, 1.330),
    "UpperArm_L": (0.190, 0.000, 1.420),
    "ForeArm_L":  (0.104,-0.215, 1.263),
    "Hand_L":     (-0.050,-0.410, 1.340),
    "Thigh_R":    (-0.100, 0.000, 0.900),
    "Shin_R":     (-0.116,-0.035, 0.472),
    "Foot_R":     (-0.130, 0.140, 0.090),
    "Thigh_L":    (0.100, 0.000, 0.900),
    "Shin_L":     (0.110,-0.180, 0.509),
    "Foot_L":     (0.120,-0.160, 0.090),
    "Weapon":     (-0.130,-0.080, 1.430),
}

J = {k: Vector(v) for k, v in J.items()}
materials = []


# ============================================================
# Bake-compatible materials
# ============================================================

def material(name, colour, metal, rough, wear=0.0,
             textile=False, emission=None, orange=False):

    mat = bpy.data.materials.new(MODEL + "_" + name)
    mat.use_nodes = True
    mat.diffuse_color = (*colour, 1.0)

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    output = node("ShaderNodeOutputMaterial", 1120, 100)
    bs = node("ShaderNodeBsdfPrincipled", 830, 100)
    links.new(bs.outputs["BSDF"], output.inputs["Surface"])

    bs.inputs["Base Color"].default_value = (*colour, 1.0)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Emission Strength"].default_value = 0.0

    if emission is not None:
        bs.inputs["Emission Color"].default_value = (*emission, 1.0)
        bs.inputs["Emission Strength"].default_value = 1.0

    elif wear > 0.0:
        coord = node("ShaderNodeTexCoord", -1680, 120)

        def noise(scale, detail, x, y, vector=None):
            n = node("ShaderNodeTexNoise", x, y)
            n.noise_dimensions = '3D'
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            n.inputs["Roughness"].default_value = 0.68
            source = (
                vector if vector is not None
                else coord.outputs["Object"]
            )
            links.new(source, n.inputs["Vector"])
            return n

        def ramp(source, stops, x, y):
            n = node("ShaderNodeValToRGB", x, y)
            cr = n.color_ramp
            cr.interpolation = 'LINEAR'

            cr.elements[0].position = stops[0][0]
            cr.elements[0].color = (*stops[0][1], 1.0)
            cr.elements[1].position = stops[-1][0]
            cr.elements[1].color = (*stops[-1][1], 1.0)

            for pos, col in stops[1:-1]:
                e = cr.elements.new(pos)
                e.color = (*col, 1.0)

            links.new(source, n.inputs["Fac"])
            return n.outputs["Color"]

        def scaled(c, f):
            return tuple(min(1.0, v*f) for v in c)

        def mix_colour(a, b, factor, x, y, mode='MIX'):
            n = node("ShaderNodeMixRGB", x, y)
            n.blend_type = mode

            if isinstance(factor, (int, float)):
                n.inputs[0].default_value = factor
            else:
                links.new(factor, n.inputs[0])

            if isinstance(a, tuple):
                n.inputs[1].default_value = (*a, 1.0)
            else:
                links.new(a, n.inputs[1])

            if isinstance(b, tuple):
                n.inputs[2].default_value = (*b, 1.0)
            else:
                links.new(b, n.inputs[2])

            return n.outputs[0]

        broad = noise(8.5, 4.0, -1450, 520)
        medium = noise(45.0, 3.5, -1450, 180)
        fine = noise(
            285.0 if textile else 185.0,
            2.0, -1450, -120
        )

        base = ramp(broad.outputs["Fac"], [
            (0.17, scaled(colour, 0.29)),
            (0.33, scaled(colour, 0.56)),
            (0.47, scaled(colour, 0.91)),
            (0.61, scaled(colour, 1.11)),
            (0.82, scaled(colour, 1.28)),
        ], -1130, 540)

        if textile:
            fabric = ramp(medium.outputs["Fac"], [
                (0.20, (0.43, 0.46, 0.49)),
                (0.48, (0.81, 0.83, 0.86)),
                (0.78, (1.00, 1.00, 1.00)),
            ], -1080, 220)

            final_colour = mix_colour(
                base, fabric, 0.72, -390, 410, 'MULTIPLY'
            )

        else:
            stretch = node("ShaderNodeVectorMath", -1460, -500)
            stretch.operation = 'MULTIPLY'
            stretch.inputs[1].default_value = (1.0, 1.0, 0.19)
            links.new(coord.outputs["Object"], stretch.inputs[0])

            streak = noise(
                34.0, 3.5, -1190, -500,
                stretch.outputs["Vector"]
            )

            grime = ramp(streak.outputs["Fac"], [
                (0.32, (0.0,)*3),
                (0.54, (0.0,)*3),
                (0.66, (wear*0.25,)*3),
                (0.77, (wear*0.58,)*3),
                (0.88, (wear*0.77,)*3),
            ], -910, -490)

            dirty = mix_colour(
                base, (0.075, 0.037, 0.018),
                grime, -590, 485
            )

            soot = ramp(broad.outputs["Fac"], [
                (0.17, (wear*0.82,)*3),
                (0.28, (wear*0.43,)*3),
                (0.40, (0.0,)*3),
                (0.72, (0.0,)*3),
            ], -840, 700)

            dirty = mix_colour(
                dirty, (0.019, 0.022, 0.024),
                soot, -345, 510
            )

            patch = node("ShaderNodeMath", -1100, -45)
            patch.operation = 'MULTIPLY'
            links.new(medium.outputs["Fac"], patch.inputs[0])
            links.new(fine.outputs["Fac"], patch.inputs[1])

            if orange:
                chip_stops = [
                    (0.20, (0.0,)*3),
                    (0.331, (0.0,)*3),
                    (0.365, (0.55,)*3),
                    (0.405, (0.94,)*3),
                    (0.53, (1.0,)*3),
                ]
            else:
                chip_stops = [
                    (0.24, (0.0,)*3),
                    (0.371, (0.0,)*3),
                    (0.409, (wear*0.56,)*3),
                    (0.493, (wear*0.96,)*3),
                ]

            chip = ramp(
                patch.outputs[0], chip_stops, -805, -65
            )

            exposed = ramp(fine.outputs["Fac"], [
                (0.24, (0.063, 0.073, 0.083)),
                (0.48, (0.155, 0.177, 0.190)),
                (0.72, (0.365, 0.390, 0.400)),
            ], -550, 80)

            final_colour = mix_colour(
                dirty, exposed, chip, 45, 410
            )

            metallic = node("ShaderNodeMixRGB", 125, 125)
            metallic.inputs[1].default_value = (
                metal, metal, metal, 1.0
            )
            metallic.inputs[2].default_value = (
                0.78, 0.78, 0.78, 1.0
            )
            links.new(chip, metallic.inputs[0])
            links.new(
                metallic.outputs[0], bs.inputs["Metallic"]
            )

        links.new(final_colour, bs.inputs["Base Color"])

        roughness = ramp(medium.outputs["Fac"], [
            (0.18, (max(0.12, rough-0.14),)*3),
            (0.49, (rough,)*3),
            (0.82, (min(1.0, rough+0.15),)*3),
        ], 160, -155)

        links.new(roughness, bs.inputs["Roughness"])

        bump = node("ShaderNodeBump", 480, -315)
        bump.inputs["Strength"].default_value = (
            0.20 if textile else 0.14
        )
        bump.inputs["Distance"].default_value = (
            0.00070 if textile else 0.00048
        )

        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])

    materials.append(mat)
    return len(materials)-1


SUIT = material(
    "Near_Black_Combat_Weave",
    (0.014, 0.018, 0.023), 0.025, 0.83, 0.48, True
)

JOINT = material(
    "Flexible_Seals",
    (0.008, 0.011, 0.014), 0.025, 0.77, 0.38, True
)

ARMOR = material(
    "Worn_Light_Grey_Armour",
    (0.374, 0.405, 0.419), 0.34, 0.51, 0.97
)

EDGE = material(
    "Exposed_Alloy",
    (0.229, 0.252, 0.263), 0.76, 0.43, 0.77
)

DARK = material(
    "Blackened_Gunmetal",
    (0.035, 0.045, 0.052), 0.65, 0.55, 0.83
)

WEB = material(
    "Load_Bearing_Fabric",
    (0.042, 0.048, 0.050), 0.025, 0.87, 0.53, True
)

RUBBER = material(
    "Sole_Compound",
    (0.011, 0.014, 0.017), 0.01, 0.89, 0.37, True
)

GUN = material(
    "Rifle_Ceramic",
    (0.080, 0.095, 0.105), 0.49, 0.51, 0.86
)

ORANGE = material(
    "Scuffed_Safety_Orange",
    (0.735, 0.142, 0.017), 0.22, 0.56, 0.98,
    orange=True
)

BORE = material(
    "Optical_Recess",
    (0.003, 0.004, 0.005), 0.09, 0.90
)

VISOR = material(
    "Orange_Visor",
    (1.0, 0.176, 0.005), 0.12, 0.22,
    emission=(1.0, 0.143, 0.002)
)

LAMP = material(
    "Orange_Indicator",
    (1.0, 0.095, 0.003), 0.12, 0.26,
    emission=(1.0, 0.080, 0.002)
)


# ============================================================
# Geometry helpers
# ============================================================

parts = {
    k: {"v": [], "f": [], "m": [], "s": []}
    for k in J
}


def solid(bone, verts, faces, mats, smooth=None):
    data = parts[bone]
    offset = len(data["v"])
    data["v"].extend(Vector(p) for p in verts)

    for i, face in enumerate(faces):
        data["f"].append(tuple(offset+j for j in face))
        data["m"].append(
            mats if isinstance(mats, int) else mats[i]
        )
        data["s"].append(
            False if smooth is None else smooth[i]
        )


def loft(bone, rings, mat, sides=None, caps=None, smooth=False):
    n = len(rings[0])
    count = len(rings)

    assert n >= 3 and count >= 2
    assert all(len(r) == n for r in rings)

    verts = [p for ring in rings for p in ring]
    faces = [tuple(reversed(range(n)))]
    mats = [mat if caps is None else caps[0]]
    shading = [False]

    for i in range(count-1):
        for j in range(n):
            k = (j+1) % n

            faces.append((
                i*n+j,
                i*n+k,
                (i+1)*n+k,
                (i+1)*n+j,
            ))

            if callable(sides):
                mats.append(sides(i, j))
            elif sides is not None:
                mats.append(sides[i])
            else:
                mats.append(mat)

            shading.append(smooth)

    faces.append(tuple(range((count-1)*n, count*n)))
    mats.append(mat if caps is None else caps[1])
    shading.append(False)

    solid(bone, verts, faces, mats, shading)


def rectangle(cut=0.26):
    a = 1.0-cut
    return [
        (-a,-1), (a,-1), (1,-a), (1,a),
        (a,1), (-a,1), (-1,a), (-1,-a)
    ]


def ellipse(n, phase=0.0):
    return [
        (
            math.cos(phase+2.0*math.pi*i/n),
            math.sin(phase+2.0*math.pi*i/n)
        )
        for i in range(n)
    ]


def vertical(bone, rows, mat, shape=None, sides=None,
             caps=None, smooth=False):

    shape = rectangle() if shape is None else shape
    rings = []

    for z, x, y, w, d in rows:
        rings.append([
            (x+u*w, y+v*d, z) for u, v in shape
        ])

    loft(bone, rings, mat, sides, caps, smooth)


def box(bone, center, size, mat):
    x, y, z = center
    w, d, h = (a*0.5 for a in size)

    vertical(bone, [
        (z-h, x, y, w, d),
        (z+h, x, y, w, d),
    ], mat, [(-1,-1), (1,-1), (1,1), (-1,1)])


def frame(a, b, outward):
    a, b = Vector(a), Vector(b)
    axis = (b-a).normalized()

    normal = Vector(outward)
    normal -= axis*normal.dot(axis)

    if normal.length < 0.00001:
        normal = axis.orthogonal()

    normal.normalize()
    across = normal.cross(axis).normalized()

    return a, b, axis, across, normal


def cylinder(bone, a, b, radius, mat, n=6,
             radius_end=None, cap_end=None):

    a, b = Vector(a), Vector(b)
    axis = (b-a).normalized()
    across = axis.orthogonal().normalized()
    normal = axis.cross(across).normalized()

    r2 = radius if radius_end is None else radius_end
    rings = []

    for p, r in ((a, radius), (b, r2)):
        rings.append([
            p+across*(u*r)+normal*(v*r)
            for u, v in ellipse(n)
        ])

    loft(
        bone, rings, mat,
        caps=(mat, mat if cap_end is None else cap_end)
    )


def limb(bone, end, outward, profile, mat=SUIT, segments=8):
    a, b, axis, across, normal = frame(
        J[bone], J[end], outward
    )

    length = (b-a).length
    rings = []

    for row in profile:
        t, w, d = row[:3]
        offset = row[3] if len(row) > 3 else 0.0

        if t == -1:
            p = a-axis*0.030
        elif t == 2:
            p = b+axis*0.030
        else:
            p = a+axis*(length*t)

        p += normal*offset

        rings.append([
            p+across*(u*w)+normal*(v*d)
            for u, v in ellipse(segments)
        ])

    def clothes(i, j):
        if i == 0 or i == len(profile)-2:
            return JOINT
        return mat

    loft(bone, rings, mat, sides=clothes, smooth=True)


def shell(bone, end, outward, rows, mat=ARMOR,
          edge=DARK, finish=None):

    a, b, axis, across, normal = frame(
        J[bone], J[end], outward
    )

    length = (b-a).length
    rings = []

    for t, width, inner, outer in rows:
        c = a+axis*(length*t)
        bevel = (outer-inner)*0.46

        section = [
            (-width, inner),
            (width, inner),
            (width, outer-bevel),
            (width*0.67, outer),
            (-width*0.67, outer),
            (-width, outer-bevel),
        ]

        rings.append([
            c+across*u+normal*v for u, v in section
        ])

    def surface(i, j):
        if finish is not None:
            return finish(i, j)
        if j in (0, 1, 5):
            return edge
        return mat

    loft(
        bone, rings, mat, sides=surface,
        caps=(edge, edge)
    )


def side_profile(bone, x, half_width, yz, mat, edge=None):
    rings = [
        [(x+dx, y, z) for y, z in yz]
        for dx in (-half_width, half_width)
    ]

    loft(
        bone, rings, mat,
        sides=None if edge is None else [edge],
        caps=(mat, mat)
    )


# ============================================================
# Pelvis and abdomen
# ============================================================

vertical("Hips", [
    (0.840, 0.000, 0.002, 0.112, 0.077),
    (0.900, 0.000, 0.004, 0.167, 0.113),
    (0.982, 0.000, 0.001, 0.165, 0.108),
    (1.046, 0.000,-0.004, 0.145, 0.099),
    (1.082, 0.000,-0.004, 0.128, 0.085),
], SUIT, rectangle(0.42),
    sides=[JOINT, SUIT, SUIT, JOINT])

vertical("Spine", [
    (1.025, 0.000,-0.004, 0.134, 0.090),
    (1.084, 0.000,-0.006, 0.148, 0.100),
    (1.158,-0.004,-0.009, 0.156, 0.105),
    (1.250,-0.007,-0.007, 0.182, 0.110),
], SUIT, rectangle(0.42),
    sides=[JOINT, SUIT, SUIT])

vertical("Hips", [
    (0.984, 0.000, 0.000, 0.167, 0.112),
    (1.046, 0.000,-0.003, 0.160, 0.113),
], DARK, rectangle(0.34))

# Exactly two low-profile utility pouches.
for sign in (-1, 1):
    x = sign*0.111

    vertical("Hips", [
        (0.929, x,-0.094, 0.043, 0.033),
        (1.035, x,-0.098, 0.048, 0.039),
    ], WEB, rectangle(0.23))

    box(
        "Hips", (x,-0.133,1.012),
        (0.091,0.018,0.042), DARK
    )

vertical("Spine", [
    (1.083,-0.003,-0.098, 0.095, 0.019),
    (1.189,-0.006,-0.108, 0.130, 0.025),
], GUN, rectangle(0.30))


# ============================================================
# Broader upper torso and shoulder girdle
# ============================================================

vertical("Chest", [
    (1.180,-0.005,-0.007, 0.164, 0.103),
    (1.245,-0.007,-0.009, 0.194, 0.122),
    (1.347,-0.009,-0.012, 0.218, 0.129),
    (1.418,-0.007,-0.007, 0.239, 0.119),
    (1.470,-0.011,-0.006, 0.194, 0.100),
    (1.507,-0.021,-0.013, 0.116, 0.081),
], SUIT, rectangle(0.43),
    sides=[JOINT, SUIT, SUIT, SUIT, JOINT])

# Broad ballistic plate with a clear central decal surface.
vertical("Chest", [
    (1.197,-0.006,-0.099, 0.124, 0.035),
    (1.254,-0.007,-0.106, 0.172, 0.047),
    (1.373,-0.009,-0.106, 0.193, 0.052),
    (1.458,-0.013,-0.084, 0.144, 0.044),
], ARMOR, rectangle(0.28),
    sides=lambda i, j: (
        DARK if j in (3,4,5) else
        EDGE if j in (2,6) else
        GUN if i == 0 and j in (1,7) else ARMOR
    ),
    caps=(DARK, DARK))

# Load-bearing harnesses follow the upper chest.
for sign in (-1, 1):
    side_profile("Chest", sign*0.134, 0.024, [
        (-0.122,1.390),
        (-0.106,1.456),
        (-0.025,1.490),
        ( 0.070,1.478),
        ( 0.114,1.397),
        ( 0.076,1.386),
        ( 0.043,1.451),
        (-0.020,1.461),
        (-0.085,1.434),
    ], WEB, JOINT)

# Raised neck protection closes the gap below the jaw.
vertical("Chest", [
    (1.442,-0.019,-0.012, 0.132,0.098),
    (1.489,-0.032,-0.020, 0.121,0.094),
    (1.539,-0.047,-0.026, 0.105,0.089),
], DARK, rectangle(0.43),
    sides=lambda i, j: (
        GUN if i == 1 and j in (0,1,7) else DARK
    ),
    caps=(JOINT,JOINT))


# ============================================================
# Compact radio pack
# ============================================================

vertical("Chest", [
    (1.171, 0.012,0.125, 0.094,0.051),
    (1.215, 0.012,0.126, 0.113,0.065),
    (1.397, 0.012,0.125, 0.113,0.065),
    (1.435, 0.012,0.120, 0.090,0.053),
], DARK, rectangle(0.26),
    sides=lambda i,j: (
        ORANGE if i == 2 and j in (3,4,5) else
        ARMOR if i == 1 and j in (2,3,5,6) else
        GUN if i == 1 and j == 4 else DARK
    ),
    caps=(DARK,GUN))

# Flat rear service cover.
box(
    "Chest", (0.012,0.190,1.306),
    (0.154,0.016,0.146), GUN
)

box(
    "Chest", (0.068,0.155,1.449),
    (0.046,0.045,0.052), DARK
)

cylinder(
    "Chest", (0.068,0.155,1.466),
    (0.083,0.169,1.608),
    0.0065, DARK, 5, 0.004
)

box(
    "Chest", (-0.046,0.199,1.360),
    (0.032,0.002,0.008), LAMP
)

# Exposed radio cable routed into the rear harness.
cylinder(
    "Chest", (0.092,0.138,1.420),
    (0.120,0.072,1.478),
    0.009, JOINT, 5
)

cylinder(
    "Chest", (0.120,0.072,1.478),
    (0.073,-0.011,1.462),
    0.009, JOINT, 5
)


# ============================================================
# Legs and articulated armour
# ============================================================

for side, sign in (("R",-1), ("L",1)):
    thigh = "Thigh_" + side
    shin = "Shin_" + side
    foot = "Foot_" + side

    front_thigh = (sign*0.36,-1.0,0.0)
    front_shin = (sign*0.13,-1.0,0.0)

    limb(thigh, shin, front_thigh, [
        (-1,   0.051,0.052),
        (0.00, 0.085,0.090),
        (0.23, 0.094,0.100),
        (0.66, 0.079,0.083),
        (1.00, 0.061,0.064),
        (2,    0.036,0.037),
    ])

    def thigh_finish(i, j, current_side=side):
        if j in (0,1,5):
            return DARK
        if current_side == "L" and i == 0 and j in (2,3,4):
            return ORANGE
        return ARMOR

    shell(thigh, shin, front_thigh, [
        (0.14,0.064,0.046,0.102),
        (0.31,0.075,0.044,0.111),
        (0.76,0.051,0.040,0.084),
    ], ARMOR, DARK, thigh_finish)

    limb(shin, foot, front_shin, [
        (-1,   0.035,0.037),
        (0.00, 0.060,0.063),
        (0.30, 0.071,0.077,-0.009),
        (0.65, 0.054,0.057,-0.005),
        (1.00, 0.042,0.043),
        (2,    0.024,0.026),
    ])

    shell(shin, foot, front_shin, [
        (0.14,0.051,0.027,0.075),
        (0.30,0.055,0.026,0.080),
        (0.84,0.032,0.020,0.049),
    ], ARMOR, DARK)

    shell(shin, foot, front_shin, [
        (-0.115,0.043,0.024,0.070),
        ( 0.005,0.064,0.021,0.089),
        ( 0.151,0.048,0.024,0.073),
    ], GUN, DARK)


# ============================================================
# Slim anatomical combat boots
# Exact overall length 0.290 m and width 0.100 m
# ============================================================

def build_boot(bone):
    p = J[bone]
    x, y = p.x, p.y

    # The outsole runs from 232 mm ahead of the ankle
    # to 58 mm behind it. The forefoot is wider than the heel.
    sole_outline = [
        (-0.027,-0.232),
        ( 0.027,-0.232),
        ( 0.047,-0.205),
        ( 0.050,-0.141),
        ( 0.043,-0.055),
        ( 0.042, 0.035),
        ( 0.030, 0.058),
        (-0.030, 0.058),
        (-0.042, 0.035),
        (-0.043,-0.055),
        (-0.050,-0.141),
        (-0.047,-0.205),
    ]

    sole_rings = [
        [(x+dx,y+dy,z) for dx,dy in sole_outline]
        for z in (0.000,0.021)
    ]

    loft(
        bone, sole_rings, RUBBER,
        sides=[RUBBER], caps=(RUBBER,DARK)
    )

    # The upper follows the toe, ball, instep and ankle.
    # Each ring is a closed cross-section across the foot.
    stations = [
        (-0.229,0.026,0.039,0.033),
        (-0.203,0.045,0.058,0.044),
        (-0.143,0.048,0.068,0.049),
        (-0.079,0.043,0.092,0.059),
        (-0.018,0.042,0.137,0.087),
        ( 0.032,0.040,0.136,0.089),
        ( 0.055,0.030,0.097,0.065),
    ]

    rings = []

    for dy, w, top, shoulder in stations:
        rings.append([
            (x-w*0.84,y+dy,0.016),
            (x+w*0.84,y+dy,0.016),
            (x+w,     y+dy,shoulder),
            (x+w*0.60,y+dy,top),
            (x-w*0.60,y+dy,top),
            (x-w,     y+dy,shoulder),
        ])

    def boot_finish(i, j):
        if j == 0:
            return RUBBER
        if i in (0,1):
            return DARK
        if i == 5:
            return GUN
        if i in (3,4) and j == 3:
            return JOINT
        if j in (1,5):
            return JOINT
        return WEB

    loft(
        bone, rings, WEB,
        sides=boot_finish,
        caps=(DARK,DARK)
    )


build_boot("Foot_R")
build_boot("Foot_L")


# ============================================================
# Arms and broad segmented shoulder protection
# ============================================================

for side, sign in (("R",-1), ("L",1)):
    upper = "UpperArm_" + side
    fore = "ForeArm_" + side
    hand = "Hand_" + side

    outward = (sign,-0.19,0.20)

    limb(upper, fore, outward, [
        (-1,   0.040,0.040),
        (0.00, 0.076,0.076),
        (0.23, 0.075,0.074),
        (0.68, 0.054,0.053),
        (1.00, 0.044,0.043),
        (2,    0.023,0.023),
    ], SUIT, 7)

    # Raised pauldron with a broad, swept outer silhouette.
    # Orange is assigned directly to existing armour faces.
    shoulder_center = J[upper]

    shoulder_rows = [
        (1.322, sign*0.237, -0.018, 0.051,0.070),
        (1.392, sign*0.240, -0.010, 0.071,0.098),
        (1.459, sign*0.225, -0.003, 0.079,0.101),
        (1.494, sign*0.207,  0.000, 0.057,0.076),
    ]

    def shoulder_finish(i, j, current_sign=sign):
        outer = (1,2,3) if current_sign > 0 else (5,6,7)
        hidden = (5,6,7) if current_sign > 0 else (1,2,3)

        if i == 0 and j in hidden:
            return DARK

        if i == 1 and j in outer:
            return ORANGE

        if i == 2 and j in outer:
            return ARMOR

        if j in hidden:
            return GUN

        return ARMOR

    vertical(
        upper, shoulder_rows, ARMOR,
        rectangle(0.34),
        sides=shoulder_finish,
        caps=(DARK, ARMOR)
    )

    fore_out = (
        (-1.0,-0.13,0.30) if side == "R"
        else (0.85,-0.38,0.34)
    )

    limb(fore, hand, fore_out, [
        (-1,   0.023,0.023),
        (0.00, 0.044,0.043),
        (0.25, 0.055,0.052),
        (0.66, 0.046,0.044),
        (1.00, 0.035,0.035),
        (2,    0.021,0.021),
    ], SUIT, 7)

    shell(fore, hand, fore_out, [
        (0.145,0.038,0.020,0.055),
        (0.30, 0.047,0.018,0.066),
        (0.86, 0.030,0.015,0.044),
    ], ARMOR, DARK)

    a, b = J[fore], J[hand]

    cylinder(
        fore, a.lerp(b,0.82), a.lerp(b,0.99),
        0.044, DARK, 6, 0.038
    )


# ============================================================
# Closed gripping gloves
# ============================================================

vertical("Hand_R", [
    (1.291,-0.130,-0.297,0.029,0.037),
    (1.311,-0.130,-0.291,0.043,0.055),
    (1.354,-0.130,-0.291,0.045,0.059),
    (1.378,-0.130,-0.308,0.033,0.040),
], JOINT, rectangle(0.40),
    sides=[JOINT, WEB, JOINT])

vertical("Hand_L", [
    (1.303,-0.076,-0.446,0.033,0.043),
    (1.326,-0.082,-0.452,0.047,0.060),
    (1.360,-0.097,-0.467,0.052,0.055),
    (1.390,-0.107,-0.481,0.041,0.042),
], JOINT, rectangle(0.38),
    sides=[JOINT, WEB, JOINT])


# ============================================================
# Close-fitting sealed helmet
# Overall envelope 0.270 m high and 0.240 m wide
# ============================================================

HX = -0.093

# Broad, inclined neck is concealed inside the raised collar
# and overlapping armoured jaw enclosure.
vertical("Head", [
    (1.461,-0.020,-0.012,0.075,0.068),
    (1.507,-0.049,-0.022,0.082,0.073),
    (1.568,-0.079,-0.032,0.081,0.080),
], JOINT, ellipse(8), smooth=True)

# Anatomical head envelope, exactly 230 mm high.
vertical("Head", [
    (1.548,HX,-0.064,0.054,0.061),
    (1.577,HX,-0.055,0.078,0.086),
    (1.665,HX,-0.041,0.087,0.098),
    (1.743,HX,-0.032,0.076,0.085),
    (1.778,HX,-0.028,0.044,0.051),
], JOINT, ellipse(6), smooth=True)

helmet_start = len(parts["Head"]["v"])

helmet_outline = [
    (-0.62,-1.00),
    ( 0.62,-1.00),
    ( 1.00,-0.57),
    ( 1.00, 0.54),
    ( 0.61, 1.00),
    (-0.61, 1.00),
    (-1.00, 0.54),
    (-1.00,-0.57),
]

# Contoured shell with a lower rear skirt, a compact crown
# and a forward brow aligned with the rifle sights.
crown_rows = [
    (1.552,HX,-0.019,0.098,0.096),
    (1.634,HX,-0.036,0.108,0.112),
    (1.688,HX,-0.039,0.109,0.115),
    (1.750,HX,-0.032,0.101,0.108),
    (1.784,HX,-0.028,0.076,0.084),
    (1.800,HX,-0.026,0.043,0.051),
]

crown_rings = []

for i, (z, x, y, w, d) in enumerate(crown_rows):
    ring = []

    for u, v in helmet_outline:
        zz = z

        if i == 0:
            zz -= max(v,0.0)*0.022
            zz += max(-v,0.0)*0.054
        elif i == 1:
            zz += max(-v,0.0)*0.010
        elif i in (2,3):
            zz += max(v,0.0)*0.005

        ring.append((x+u*w,y+v*d,zz))

    crown_rings.append(ring)

loft(
    "Head", crown_rings, ARMOR,
    sides=lambda i,j: (
        DARK if i == 0 else
        GUN if i == 1 and j in (2,3,4,5,6) else
        EDGE if i == 4 and j in (1,7) else ARMOR
    ),
    caps=(DARK,ARMOR)
)

# Continuous jaw guard wraps beneath the cheeks and slopes
# rearward into the neck seal. Its lower rim meets the collar.
jaw_outline = [
    (-0.58,-1.00),
    ( 0.58,-1.00),
    ( 1.00,-0.49),
    ( 1.00, 0.55),
    ( 0.62, 1.00),
    (-0.62, 1.00),
    (-1.00, 0.55),
    (-1.00,-0.49),
]

jaw_rows = [
    (1.530,-0.074,-0.056,0.078,0.082),
    (1.550,-0.085,-0.068,0.091,0.090),
    (1.578,HX,-0.073,0.100,0.095),
    (1.606,HX,-0.064,0.102,0.093),
]

jaw_rings = []

for i, (z,x,y,w,d) in enumerate(jaw_rows):
    ring = []

    for u,v in jaw_outline:
        zz = z

        if i == 1:
            zz += max(v,0.0)*0.008
        elif i == 2:
            zz += max(v,0.0)*0.013
        elif i == 3:
            zz += max(v,0.0)*0.022

        ring.append((x+u*w,y+v*d,zz))

    jaw_rings.append(ring)

loft(
    "Head", jaw_rings, DARK,
    sides=lambda i,j: (
        DARK if i == 0 else
        GUN if j == 0 else
        ARMOR if j in (1,2,6,7) else DARK
    ),
    caps=(DARK,DARK)
)

visor_shape = [
    (-0.70,-1.00),
    ( 0.70,-1.00),
    ( 1.00,-0.50),
    ( 1.00, 0.45),
    ( 0.70, 1.00),
    (-0.70, 1.00),
    (-1.00, 0.45),
    (-1.00,-0.50),
]

# Deep optical recess around the luminous face shield.
vertical("Head", [
    (1.568,HX,-0.109,0.098,0.063),
    (1.648,HX,-0.106,0.106,0.071),
], BORE, visor_shape)

# High-contrast uninterrupted horizontal visor.
vertical("Head", [
    (1.578,HX,-0.115,0.099,0.065),
    (1.631,HX,-0.112,0.104,0.071),
], VISOR, visor_shape,
    sides=lambda i,j: VISOR if j in (0,1,7) else DARK,
    caps=(DARK,DARK))

# Armoured brow.
vertical("Head", [
    (1.633,HX,-0.099,0.106,0.088),
    (1.655,HX,-0.085,0.110,0.090),
], ARMOR, rectangle(0.34),
    sides=lambda i,j: (
        ARMOR if j in (0,1,7) else GUN
    ),
    caps=(DARK,ARMOR))

# Integrated ear protection establishes the exact 240 mm width.
for sign in (-1,1):
    cylinder(
        "Head",
        (HX+sign*0.087,-0.027,1.621),
        (HX+sign*0.120,-0.027,1.621),
        0.049,DARK,6,0.041,
        cap_end=GUN
    )

helmet_points = parts["Head"]["v"][helmet_start:]


# ============================================================
# Compact bullpup assault rifle
# ============================================================

W = "Weapon"
X = -0.130

# Shoulder pad. Its rear surface is exactly at y = -0.080.
side_profile(W, X, 0.036, [
    (-0.080,1.358),
    (-0.080,1.470),
    (-0.105,1.483),
    (-0.138,1.473),
    (-0.138,1.365),
    (-0.110,1.349),
], JOINT, RUBBER)

# Rear receiver and cheek support.
side_profile(W, X, 0.033, [
    (-0.105,1.374),
    (-0.107,1.469),
    (-0.165,1.495),
    (-0.322,1.495),
    (-0.354,1.474),
    (-0.354,1.402),
    (-0.287,1.384),
    (-0.227,1.376),
], GUN, DARK)

# Main receiver.
side_profile(W, X, 0.036, [
    (-0.276,1.395),
    (-0.276,1.477),
    (-0.307,1.505),
    (-0.555,1.505),
    (-0.613,1.482),
    (-0.635,1.459),
    (-0.635,1.409),
    (-0.598,1.389),
    (-0.412,1.389),
    (-0.377,1.405),
], GUN, DARK)

# Lower handguard.
side_profile(W, X, 0.039, [
    (-0.406,1.399),
    (-0.420,1.442),
    (-0.613,1.442),
    (-0.644,1.427),
    (-0.620,1.375),
    (-0.551,1.369),
    (-0.464,1.369),
], DARK, GUN)

# Rear-mounted magazine.
side_profile(W, X, 0.024, [
    (-0.166,1.393),
    (-0.238,1.393),
    (-0.238,1.352),
    (-0.223,1.306),
    (-0.210,1.283),
    (-0.148,1.296),
    (-0.163,1.344),
], DARK, GUN)

side_profile(W, X, 0.027, [
    (-0.150,1.309),
    (-0.213,1.296),
    (-0.211,1.281),
    (-0.145,1.293),
], JOINT)

# Primary grip.
side_profile(W, X, 0.022, [
    (-0.301,1.412),
    (-0.348,1.402),
    (-0.330,1.347),
    (-0.327,1.290),
    (-0.279,1.290),
    (-0.278,1.320),
], JOINT, DARK)

box(W, (X,-0.379,1.377), (0.025,0.014,0.055), DARK)
box(W, (X,-0.354,1.352), (0.025,0.059,0.012), DARK)

# Support grip inside the left glove.
side_profile(W, -0.111, 0.025, [
    (-0.452,1.396),
    (-0.512,1.396),
    (-0.501,1.345),
    (-0.486,1.332),
    (-0.454,1.339),
], JOINT)

# Flush, dark action covers.
for sign in (-1,1):
    side_profile(W, X+sign*0.036, 0.003, [
        (-0.302,1.427),
        (-0.310,1.474),
        (-0.462,1.474),
        (-0.478,1.455),
        (-0.462,1.417),
        (-0.323,1.417),
    ], GUN, DARK)

# Upper rail.
side_profile(W, X, 0.018, [
    (-0.230,1.492),
    (-0.245,1.515),
    (-0.573,1.515),
    (-0.586,1.499),
], DARK, EDGE)

# Open rear sight with an unobstructed aiming line.
side_profile(W, X, 0.017, [
    (-0.252,1.509),
    (-0.264,1.557),
    (-0.303,1.557),
    (-0.317,1.509),
], DARK)

for sign in (-1,1):
    box(
        W, (X+sign*0.017,-0.284,1.573),
        (0.009,0.032,0.039), DARK
    )

box(W, (X,-0.284,1.555), (0.043,0.032,0.012), DARK)

side_profile(W, X, 0.010, [
    (-0.554,1.509),
    (-0.568,1.580),
    (-0.580,1.580),
    (-0.595,1.509),
], DARK)

box(W, (X,-0.568,1.576), (0.006,0.006,0.008), LAMP)

# Barrel axis is parallel to Y at x = -0.130 and z = 1.430.
cylinder(
    W, (X,-0.609,1.430), (X,-0.687,1.430),
    0.033,DARK,8,0.030
)

cylinder(
    W, (X,-0.680,1.430), (X,-0.797,1.430),
    0.016,EDGE,8
)

cylinder(
    W, (X,-0.703,1.430), (X,-0.732,1.430),
    0.022,DARK,6
)

cylinder(
    W, (X,-0.780,1.430), (X,-0.843,1.430),
    0.022,DARK,8,0.025
)

cylinder(
    W, (X,-0.842,1.430), (X,-0.850,1.430),
    0.025,EDGE,8,0.023,BORE
)


# ============================================================
# Geometry validation
# ============================================================

def triangle_count(data):
    return sum(len(face)-2 for face in data["f"])


def total_triangles():
    return sum(
        triangle_count(data) for data in parts.values()
    )


def bounds(points):
    return (
        Vector((
            min(p.x for p in points),
            min(p.y for p in points),
            min(p.z for p in points),
        )),
        Vector((
            max(p.x for p in points),
            max(p.y for p in points),
            max(p.z for p in points),
        )),
    )


helmet_min, helmet_max = bounds(helmet_points)

assert abs(
    helmet_max.z-helmet_min.z-0.270
) < 0.00001

assert abs(
    helmet_max.x-helmet_min.x-0.240
) < 0.00001

assert abs(helmet_max.z-1.800) < 0.00001
assert abs(helmet_min.z-1.530) < 0.00001

for bone in ("Foot_R", "Foot_L"):
    low, high = bounds(parts[bone]["v"])

    assert abs(high.y-low.y-0.290) < 0.00001
    assert abs(high.x-low.x-0.100) < 0.00001
    assert abs(low.z) < 0.00001

for bone, data in parts.items():
    assert data["f"], bone
    assert len(data["f"]) == len(data["m"])
    assert len(data["f"]) == len(data["s"])

    if bone != "Weapon":
        assert max(
            abs(p.x) for p in data["v"]
        ) <= 0.33001, bone


# ============================================================
# Outward normals and topology
# ============================================================

def orient_components(bm):
    bm.normal_update()

    bmesh.ops.recalc_face_normals(
        bm, faces=list(bm.faces)
    )

    bm.normal_update()
    remaining = set(bm.faces)

    while remaining:
        first = remaining.pop()
        component = [first]
        stack = [first]

        while stack:
            face = stack.pop()

            for edge in face.edges:
                for other in edge.link_faces:
                    if other in remaining:
                        remaining.remove(other)
                        component.append(other)
                        stack.append(other)

        reference = component[0].verts[0].co.copy()
        signed_volume = 0.0

        for face in component:
            points = [
                v.co-reference for v in face.verts
            ]

            a = points[0]

            for i in range(1,len(points)-1):
                signed_volume += a.dot(
                    points[i].cross(points[i+1])
                ) / 6.0

        assert abs(signed_volume) > 1.0e-12

        if signed_volume < 0.0:
            bmesh.ops.reverse_faces(
                bm, faces=component
            )

    bm.normal_update()


def simplify_bone(bone, angle):
    data = parts[bone]
    bm = bmesh.new()

    verts = [bm.verts.new(p) for p in data["v"]]
    bm.verts.ensure_lookup_table()

    for face, mi, sm in zip(
            data["f"], data["m"], data["s"]):

        f = bm.faces.new([verts[i] for i in face])
        f.material_index = mi
        f.smooth = sm

    orient_components(bm)

    bmesh.ops.dissolve_limit(
        bm,
        angle_limit=math.radians(angle),
        use_dissolve_boundaries=False,
        verts=list(bm.verts),
        edges=list(bm.edges),
        delimit={'MATERIAL'},
    )

    bm.normal_update()
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    if all(e.is_manifold for e in bm.edges):
        new_data = {
            "v": [v.co.copy() for v in bm.verts],
            "f": [
                tuple(v.index for v in f.verts)
                for f in bm.faces
            ],
            "m": [
                f.material_index for f in bm.faces
            ],
            "s": [
                f.smooth for f in bm.faces
            ],
        }

        if triangle_count(new_data) < triangle_count(data):
            parts[bone] = new_data

    bm.free()


# Preserve helmet and boot dimensions while removing any
# unnecessary coplanar subdivisions if the budget requires it.
if total_triangles() > 2900:
    for angle in (0.05, 1.0, 3.0, 5.0, 7.0, 9.0, 12.0):
        for bone in (
            "Weapon",
            "Chest",
            "Hips",
            "Spine",
            "Thigh_R",
            "Thigh_L",
            "Shin_R",
            "Shin_L",
            "UpperArm_R",
            "UpperArm_L",
            "ForeArm_R",
            "ForeArm_L",
            "Hand_R",
            "Hand_L",
        ):
            if total_triangles() <= 2900:
                break

            simplify_bone(bone, angle)

        if total_triangles() <= 2900:
            break

assert total_triangles() <= 2900, total_triangles()


# ============================================================
# One mesh per fixed skeleton bone
# ============================================================

objects = []

for bone, data in parts.items():
    origin = J[bone]
    mesh = bpy.data.meshes.new(MODEL + "_" + bone)

    mesh.from_pydata(
        [tuple(p-origin) for p in data["v"]],
        [],
        data["f"]
    )

    mesh.update()

    used = sorted(set(data["m"]))
    remap = {
        mi:index for index,mi in enumerate(used)
    }

    for mi in used:
        mesh.materials.append(materials[mi])

    for polygon, mi, sm in zip(
            mesh.polygons, data["m"], data["s"]):

        polygon.material_index = remap[mi]
        polygon.use_smooth = sm

    bm = bmesh.new()
    bm.from_mesh(mesh)

    orient_components(bm)

    assert all(
        e.is_manifold for e in bm.edges
    ), bone

    assert all(
        f.calc_area() > 1.0e-12 for f in bm.faces
    ), bone

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()
    mesh.calc_loop_triangles()

    obj = bpy.data.objects.new(
        "Bone_" + bone, mesh
    )

    bpy.context.scene.collection.objects.link(obj)

    obj.location = origin
    obj.rotation_euler = (0.0,0.0,0.0)
    obj.scale = (1.0,1.0,1.0)

    obj["asset"] = MODEL
    obj["bone"] = bone

    objects.append(obj)


# ============================================================
# Final asset checks
# ============================================================

actual_triangles = sum(
    len(obj.data.loop_triangles) for obj in objects
)

assert actual_triangles <= 2900, actual_triangles
assert len(objects) == len(J)

assert {obj.name for obj in objects} == {
    "Bone_" + bone for bone in J
}

all_points = [
    p for data in parts.values()
    for p in data["v"]
]

overall_min, overall_max = bounds(all_points)

assert abs(overall_min.z) < 0.00001
assert abs(overall_max.z-1.800) < 0.00001
assert overall_max.y <= 0.20001

assert abs(
    min(p.y for p in parts["Weapon"]["v"])+0.850
) < 0.00001

assert abs(
    max(p.y for p in parts["Weapon"]["v"])+0.080
) < 0.00001

for bone, data in parts.items():
    if bone != "Weapon":
        assert max(
            abs(p.x) for p in data["v"]
        ) <= 0.33001, bone

for bone in ("Foot_R", "Foot_L"):
    low, high = bounds(parts[bone]["v"])

    assert abs(high.y-low.y-0.290) < 0.00001
    assert abs(high.x-low.x-0.100) < 0.00001
    assert abs(low.z) < 0.00001

for obj in objects:
    assert len(obj.data.materials) > 0
    assert len(obj.data.uv_layers) == 0
    assert len(obj.modifiers) == 0
