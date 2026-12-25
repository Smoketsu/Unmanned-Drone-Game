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
    "UpperArm_L": (0.190,  0.000, 1.420),
    "ForeArm_L":  (0.104, -0.215, 1.263),
    "Hand_L":     (-0.050,-0.410, 1.340),
    "Thigh_R":    (-0.100, 0.000, 0.900),
    "Shin_R":     (-0.116,-0.035, 0.472),
    "Foot_R":     (-0.130, 0.140, 0.090),
    "Thigh_L":    (0.100,  0.000, 0.900),
    "Shin_L":     (0.110, -0.180, 0.509),
    "Foot_L":     (0.120, -0.160, 0.090),
    "Weapon":     (-0.130,-0.080, 1.430),
}
J = {k: Vector(v) for k, v in J.items()}

materials = []


# ------------------------------------------------------------
# Bake-compatible surfaces
# ------------------------------------------------------------

def material(name, colour, metal, rough, wear=0.0,
             textile=False, emission=None):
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

    out = node("ShaderNodeOutputMaterial", 1030, 80)
    bs = node("ShaderNodeBsdfPrincipled", 750, 80)
    links.new(bs.outputs["BSDF"], out.inputs["Surface"])

    bs.inputs["Base Color"].default_value = (*colour, 1.0)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Emission Strength"].default_value = 0.0

    if emission is not None:
        bs.inputs["Emission Color"].default_value = (*emission, 1.0)
        bs.inputs["Emission Strength"].default_value = 1.0

    elif wear > 0.0:
        coord = node("ShaderNodeTexCoord", -1510, 100)

        def noise(scale, detail, x, y, vector=None):
            n = node("ShaderNodeTexNoise", x, y)
            n.noise_dimensions = '3D'
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            n.inputs["Roughness"].default_value = 0.69
            links.new(vector if vector is not None
                      else coord.outputs["Object"], n.inputs["Vector"])
            return n

        def ramp(source, stops, x, y):
            n = node("ShaderNodeValToRGB", x, y)
            cr = n.color_ramp
            cr.interpolation = 'LINEAR'
            cr.elements[0].position = stops[0][0]
            cr.elements[0].color = (*stops[0][1], 1.0)
            cr.elements[1].position = stops[-1][0]
            cr.elements[1].color = (*stops[-1][1], 1.0)
            for pos, c in stops[1:-1]:
                e = cr.elements.new(pos)
                e.color = (*c, 1.0)
            links.new(source, n.inputs["Fac"])
            return n.outputs["Color"]

        def scaled(c, f):
            return tuple(min(1.0, v*f) for v in c)

        broad = noise(10.0, 4.0, -1260, 420)
        medium = noise(47.0, 3.0, -1260, 100)
        fine = noise(235.0 if textile else 165.0, 2.0, -1260, -180)

        base = ramp(broad.outputs["Fac"], [
            (0.19, scaled(colour, 0.32)),
            (0.35, scaled(colour, 0.61)),
            (0.49, scaled(colour, 0.96)),
            (0.63, scaled(colour, 1.17)),
            (0.81, scaled(colour, 1.37)),
        ], -985, 455)

        if textile:
            fabric = ramp(medium.outputs["Fac"], [
                (0.22, (0.58, 0.60, 0.62)),
                (0.49, (0.87, 0.89, 0.91)),
                (0.77, (1.0, 1.0, 1.0)),
            ], -950, 135)

            mix = node("ShaderNodeMixRGB", -420, 350)
            mix.blend_type = 'MULTIPLY'
            mix.inputs[0].default_value = 0.74
            links.new(base, mix.inputs[1])
            links.new(fabric, mix.inputs[2])
            links.new(mix.outputs[0], bs.inputs["Base Color"])

        else:
            stretch = node("ShaderNodeVectorMath", -1280, -520)
            stretch.operation = 'MULTIPLY'
            stretch.inputs[1].default_value = (1.0, 1.0, 0.22)
            links.new(coord.outputs["Object"], stretch.inputs[0])

            streak = noise(37.0, 3.5, -1030, -515,
                           stretch.outputs["Vector"])

            grime = ramp(streak.outputs["Fac"], [
                (0.44, (0.0, 0.0, 0.0)),
                (0.59, (0.0, 0.0, 0.0)),
                (0.70, (wear*0.34,)*3),
                (0.82, (wear*0.67,)*3),
            ], -760, -450)

            dirty = node("ShaderNodeMixRGB", -465, 410)
            links.new(grime, dirty.inputs[0])
            links.new(base, dirty.inputs[1])
            dirty.inputs[2].default_value = (0.105, 0.048, 0.021, 1.0)

            patch = node("ShaderNodeMath", -940, -80)
            patch.operation = 'MULTIPLY'
            links.new(medium.outputs["Fac"], patch.inputs[0])
            links.new(fine.outputs["Fac"], patch.inputs[1])

            chip = ramp(patch.outputs[0], [
                (0.32, (0.0, 0.0, 0.0)),
                (0.397, (0.0, 0.0, 0.0)),
                (0.433, (wear*0.60,)*3),
                (0.56, (wear*0.94,)*3),
            ], -670, 30)

            paint = node("ShaderNodeMixRGB", -115, 365)
            links.new(chip, paint.inputs[0])
            links.new(dirty.outputs[0], paint.inputs[1])
            paint.inputs[2].default_value = (0.285, 0.302, 0.312, 1.0)

            links.new(paint.outputs[0], bs.inputs["Base Color"])

        roughness = ramp(medium.outputs["Fac"], [
            (0.20, (max(0.10, rough-0.15),)*3),
            (0.52, (rough,)*3),
            (0.80, (min(1.0, rough+0.15),)*3),
        ], 45, -100)
        links.new(roughness, bs.inputs["Roughness"])

        bump = node("ShaderNodeBump", 405, -255)
        bump.inputs["Strength"].default_value = 0.19 if textile else 0.12
        bump.inputs["Distance"].default_value = (
            0.00085 if textile else 0.00055
        )
        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bs.inputs["Normal"])

    materials.append(mat)
    return len(materials)-1


SUIT = material("Graphite_Weave", (0.055, 0.065, 0.073),
                0.025, 0.81, 0.46, True)
JOINT = material("Flexible_Seals", (0.019, 0.024, 0.029),
                 0.035, 0.75, 0.36, True)
ARMOR = material("Weathered_Gunmetal", (0.139, 0.161, 0.175),
                 0.54, 0.48, 0.91)
EDGE = material("Exposed_Alloy", (0.205, 0.223, 0.231),
                0.74, 0.42, 0.68)
DARK = material("Blackened_Steel", (0.038, 0.048, 0.056),
                0.64, 0.55, 0.75)
WEB = material("Load_Bearing_Fabric", (0.074, 0.080, 0.074),
               0.025, 0.86, 0.5, True)
RUBBER = material("Sole_Compound", (0.014, 0.017, 0.020),
                  0.01, 0.87, 0.34, True)
GUN = material("Rifle_Ceramic", (0.082, 0.095, 0.103),
               0.48, 0.52, 0.84)
BORE = material("Optical_Recess", (0.003, 0.004, 0.005),
                0.09, 0.90)
VISOR = material("Orange_Visor", (1.0, 0.145, 0.004),
                 0.14, 0.23, emission=(1.0, 0.125, 0.002))
LAMP = material("Orange_Indicator", (1.0, 0.085, 0.003),
                0.12, 0.26, emission=(1.0, 0.070, 0.002))


# ------------------------------------------------------------
# Mesh construction
# ------------------------------------------------------------

parts = {k: {"v": [], "f": [], "m": [], "s": []} for k in J}


def solid(bone, verts, faces, mats, smooth=None):
    data = parts[bone]
    offset = len(data["v"])
    data["v"].extend(Vector(p) for p in verts)

    for i, face in enumerate(faces):
        data["f"].append(tuple(offset+j for j in face))
        data["m"].append(mats if isinstance(mats, int) else mats[i])
        data["s"].append(False if smooth is None else smooth[i])


def loft(bone, rings, mat, sides=None, caps=None, smooth=False):
    n = len(rings[0])
    count = len(rings)

    assert all(len(r) == n for r in rings)

    verts = [p for ring in rings for p in ring]
    faces = [tuple(reversed(range(n)))]
    mats = [mat if caps is None else caps[0]]
    shading = [False]

    for i in range(count-1):
        for j in range(n):
            k = (j+1) % n
            faces.append((i*n+j, i*n+k, (i+1)*n+k, (i+1)*n+j))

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


def ellipse(n):
    return [
        (math.cos(2.0*math.pi*i/n),
         math.sin(2.0*math.pi*i/n))
        for i in range(n)
    ]


def vertical(bone, rows, mat, shape=None, sides=None,
             caps=None, smooth=False):
    shape = rectangle() if shape is None else shape
    rings = []

    for z, x, y, w, d in rows:
        rings.append([(x+u*w, y+v*d, z) for u, v in shape])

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

    loft(bone, rings, mat,
         caps=(mat, mat if cap_end is None else cap_end))


def limb(bone, end, outward, profile, mat=SUIT):
    a, b, axis, across, normal = frame(J[bone], J[end], outward)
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
            for u, v in ellipse(8)
        ])

    def clothes(i, j):
        if i == 0 or i == len(profile)-2:
            return JOINT
        return mat

    loft(bone, rings, mat, sides=clothes, smooth=True)


def shell(bone, end, outward, rows, mat=ARMOR, edge=DARK):
    a, b, axis, across, normal = frame(J[bone], J[end], outward)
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

    def finish(i, j):
        if j in (0, 1, 5):
            return edge
        return mat

    loft(bone, rings, mat, sides=finish, caps=(edge, edge))


def side_profile(bone, x, half_width, yz, mat, edge=None):
    rings = [
        [(x+dx, y, z) for y, z in yz]
        for dx in (-half_width, half_width)
    ]
    loft(bone, rings, mat,
         sides=None if edge is None else [edge],
         caps=(mat, mat))


def cross_profile(bone, y, half_depth, xz, mat, edge=None):
    rings = [
        [(x, y+dy, z) for x, z in xz]
        for dy in (-half_depth, half_depth)
    ]
    loft(bone, rings, mat,
         sides=None if edge is None else [edge],
         caps=(mat, mat))


# ------------------------------------------------------------
# Pelvis, abdomen, thorax
# ------------------------------------------------------------

vertical("Hips", [
    (0.840, 0.000, 0.002, 0.112, 0.077),
    (0.900, 0.000, 0.004, 0.166, 0.113),
    (0.982, 0.000, 0.001, 0.163, 0.108),
    (1.046, 0.000,-0.004, 0.142, 0.099),
    (1.082, 0.000,-0.004, 0.125, 0.085),
], SUIT, rectangle(0.42),
    sides=[JOINT, SUIT, SUIT, JOINT])

vertical("Spine", [
    (1.025, 0.000,-0.004, 0.130, 0.090),
    (1.084, 0.000,-0.006, 0.143, 0.100),
    (1.158,-0.004,-0.009, 0.147, 0.103),
    (1.244,-0.007,-0.007, 0.165, 0.105),
], SUIT, rectangle(0.42),
    sides=[JOINT, SUIT, SUIT])

vertical("Hips", [
    (0.984, 0.000, 0.000, 0.164, 0.111),
    (1.046, 0.000,-0.003, 0.157, 0.112),
], DARK, rectangle(0.34))

for sign in (-1, 1):
    x = sign*0.109

    vertical("Hips", [
        (0.929, x,-0.094, 0.043, 0.033),
        (1.035, x,-0.098, 0.048, 0.039),
    ], WEB, rectangle(0.23))

    box("Hips", (x,-0.133,1.012),
        (0.091,0.018,0.042), DARK)

vertical("Chest", [
    (1.180,-0.005,-0.007, 0.151, 0.098),
    (1.244,-0.007,-0.009, 0.176, 0.117),
    (1.347,-0.009,-0.012, 0.193, 0.121),
    (1.414,-0.007,-0.007, 0.207, 0.110),
    (1.462,-0.011,-0.006, 0.158, 0.089),
    (1.488,-0.018,-0.013, 0.105, 0.074),
], SUIT, rectangle(0.45),
    sides=[JOINT, SUIT, SUIT, SUIT, JOINT])

# Contoured chest plate with a flat central decal surface.
vertical("Chest", [
    (1.196,-0.006,-0.094, 0.111, 0.033),
    (1.252,-0.007,-0.101, 0.151, 0.044),
    (1.370,-0.009,-0.100, 0.173, 0.048),
    (1.441,-0.012,-0.081, 0.121, 0.039),
], ARMOR, rectangle(0.28),
    sides=lambda i, j: (
        DARK if j in (3,4,5) else
        EDGE if i == 0 and j in (1,7) else ARMOR
    ),
    caps=(DARK, DARK))

vertical("Spine", [
    (1.083,-0.003,-0.098, 0.091, 0.019),
    (1.182,-0.006,-0.105, 0.119, 0.024),
], GUN, rectangle(0.30))

# Shoulder harnesses bridge the upper plate and rear radio.
for sign in (-1, 1):
    side_profile("Chest", sign*0.117, 0.023, [
        (-0.113,1.385),
        (-0.098,1.445),
        (-0.025,1.478),
        ( 0.067,1.467),
        ( 0.110,1.397),
        ( 0.076,1.386),
        ( 0.041,1.441),
        (-0.020,1.450),
        (-0.078,1.423),
    ], WEB, JOINT)

# Rear radio housing.
vertical("Chest", [
    (1.171, 0.012,0.125, 0.094,0.051),
    (1.215, 0.012,0.126, 0.113,0.065),
    (1.397, 0.012,0.125, 0.113,0.065),
    (1.435, 0.012,0.120, 0.090,0.053),
], DARK, rectangle(0.26),
    sides=[DARK, ARMOR, DARK])

box("Chest", (0.012,0.190,1.306),
    (0.154,0.016,0.146), GUN)

box("Chest", (0.068,0.155,1.449),
    (0.046,0.045,0.052), DARK)

cylinder("Chest", (0.068,0.155,1.466),
         (0.083,0.169,1.608), 0.0065, DARK, 5, 0.004)

box("Chest", (-0.046,0.199,1.360),
    (0.032,0.002,0.008), LAMP)

vertical("Chest", [
    (1.441,-0.017,-0.010, 0.110,0.085),
    (1.490,-0.024,-0.014, 0.100,0.080),
], DARK, rectangle(0.46))

cylinder("Chest", (0.092,0.138,1.420),
         (0.120,0.072,1.470), 0.009, JOINT, 5)

cylinder("Chest", (0.120,0.072,1.470),
         (0.073,-0.011,1.457), 0.009, JOINT, 5)


# ------------------------------------------------------------
# Legs with fuller anatomical transitions
# ------------------------------------------------------------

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

    shell(thigh, shin, front_thigh, [
        (0.14,0.064,0.046,0.102),
        (0.31,0.075,0.044,0.111),
        (0.76,0.051,0.040,0.084),
    ], ARMOR, DARK)

    limb(shin, foot, front_shin, [
        (-1,   0.035,0.037),
        (0.00, 0.060,0.063),
        (0.30, 0.071,0.077,-0.009),
        (0.65, 0.054,0.057,-0.005),
        (1.00, 0.044,0.046),
        (2,    0.025,0.027),
    ])

    shell(shin, foot, front_shin, [
        (0.14,0.051,0.027,0.075),
        (0.30,0.055,0.026,0.080),
        (0.84,0.034,0.021,0.052),
    ], ARMOR, DARK)

    shell(shin, foot, front_shin, [
        (-0.115,0.043,0.024,0.070),
        ( 0.005,0.064,0.021,0.089),
        ( 0.151,0.048,0.024,0.073),
    ], GUN, DARK)

    p = J[foot]
    x, y = p.x, p.y

    outline = [
        (-0.72,-1.0), (0.72,-1.0), (1.0,-0.72),
        (0.93,0.68), (0.70,1.0), (-0.70,1.0),
        (-0.93,0.68), (-1.0,-0.72)
    ]

    vertical(foot, [
        (0.000,x,y-0.068,0.058,0.124),
        (0.026,x,y-0.068,0.061,0.126),
        (0.065,x,y-0.066,0.059,0.123),
        (0.104,x,y-0.030,0.055,0.086),
        (0.150,x,y-0.004,0.052,0.055),
    ], RUBBER, outline,
        sides=[RUBBER, DARK, WEB, JOINT],
        caps=(RUBBER, JOINT))

    side_profile(foot, x, 0.052, [
        (y-0.188,0.029),
        (y-0.183,0.066),
        (y-0.151,0.083),
        (y-0.104,0.078),
        (y-0.095,0.034),
    ], DARK)


# ------------------------------------------------------------
# Arms and closed gripping gloves
# ------------------------------------------------------------

for side, sign in (("R",-1), ("L",1)):
    upper = "UpperArm_" + side
    fore = "ForeArm_" + side
    hand = "Hand_" + side

    outward = (sign,-0.19,0.20)

    limb(upper, fore, outward, [
        (-1,   0.039,0.039),
        (0.00, 0.068,0.068),
        (0.23, 0.070,0.070),
        (0.68, 0.053,0.052),
        (1.00, 0.045,0.044),
        (2,    0.025,0.024),
    ])

    shell(upper, fore, outward, [
        (-0.055,0.050,0.020,0.065),
        ( 0.130,0.076,0.019,0.086),
        ( 0.445,0.054,0.023,0.068),
    ], ARMOR, DARK)

    fore_out = (
        (-1.0,-0.13,0.30) if side == "R"
        else (0.85,-0.38,0.34)
    )

    limb(fore, hand, fore_out, [
        (-1,   0.025,0.024),
        (0.00, 0.044,0.043),
        (0.25, 0.055,0.052),
        (0.66, 0.046,0.044),
        (1.00, 0.035,0.035),
        (2,    0.021,0.021),
    ], SUIT)

    shell(fore, hand, fore_out, [
        (0.145,0.038,0.020,0.055),
        (0.30, 0.047,0.018,0.066),
        (0.86, 0.030,0.015,0.044),
    ], ARMOR, DARK)

    a, b = J[fore], J[hand]

    cylinder(fore, a.lerp(b,0.82), a.lerp(b,0.99),
             0.044, DARK, 6, 0.038)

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


# ------------------------------------------------------------
# Sealed helmet and integrated face protection
# ------------------------------------------------------------

# The broader inclined neck remains buried in both the collar
# and the rear lower helmet during the prescribed animations.
vertical("Head", [
    (1.461,-0.017,-0.011,0.068,0.061),
    (1.503,-0.040,-0.017,0.073,0.068),
    (1.557,-0.068,-0.029,0.078,0.079),
], JOINT, ellipse(8), smooth=True)

# The anatomical head envelope runs from 1.536 to 1.766 m.
# The helmet extends above the envelope to exactly 1.800 m.
vertical("Head", [
    (1.536,-0.091,-0.065,0.054,0.063),
    (1.566,-0.093,-0.060,0.078,0.089),
    (1.655,-0.093,-0.042,0.089,0.103),
    (1.735,-0.091,-0.032,0.077,0.088),
    (1.766,-0.089,-0.028,0.045,0.054),
], JOINT, rectangle(0.46), smooth=True)

# A lowered rear skirt and swept brow break up the dome silhouette.
helmet_outline = [
    (-0.63,-1.00), (0.63,-1.00),
    (1.00,-0.57), (1.00,0.54),
    (0.61,1.00), (-0.61,1.00),
    (-1.00,0.54), (-1.00,-0.57),
]

crown_rows = [
    (1.559,-0.093,-0.019,0.094,0.095),
    (1.637,-0.093,-0.042,0.107,0.119),
    (1.690,-0.093,-0.043,0.108,0.122),
    (1.752,-0.091,-0.032,0.099,0.114),
    (1.787,-0.089,-0.027,0.075,0.087),
    (1.800,-0.089,-0.025,0.046,0.055),
]

crown_rings = []

for i, (z, x, y, w, d) in enumerate(crown_rows):
    ring = []
    for u, v in helmet_outline:
        zz = z
        if i == 0:
            zz -= max(v,0.0)*0.022
            zz += max(-v,0.0)*0.047
        elif i == 1:
            zz += max(-v,0.0)*0.012
        elif i in (2,3):
            zz += max(v,0.0)*0.006

        ring.append((x+u*w,y+v*d,zz))
    crown_rings.append(ring)

loft("Head", crown_rings, ARMOR,
     sides=lambda i, j: (
         DARK if i == 0 else
         GUN if i == 1 and j in (2,3,4,5,6) else ARMOR
     ),
     caps=(DARK, ARMOR))

# Forward-projecting jaw and cheek enclosure.
vertical("Head", [
    (1.518,-0.093,-0.085,0.046,0.051),
    (1.543,-0.093,-0.094,0.070,0.066),
    (1.573,-0.093,-0.096,0.087,0.069),
    (1.597,-0.093,-0.085,0.093,0.072),
], DARK, rectangle(0.38),
    sides=[DARK, GUN, DARK])

visor_shape = [
    (-0.70,-1.00), (0.70,-1.00),
    (1.00,-0.50), (1.00,0.45),
    (0.70,1.00), (-0.70,1.00),
    (-1.00,0.45), (-1.00,-0.50),
]

vertical("Head", [
    (1.565,-0.093,-0.109,0.095,0.063),
    (1.651,-0.093,-0.108,0.104,0.071),
], BORE, visor_shape)

# One uninterrupted orange optical band wraps around the temples.
vertical("Head", [
    (1.577,-0.093,-0.115,0.096,0.065),
    (1.634,-0.093,-0.113,0.101,0.071),
], VISOR, visor_shape,
    sides=lambda i,j: VISOR if j in (0,1,7) else DARK,
    caps=(DARK,DARK))

vertical("Head", [
    (1.637,-0.093,-0.101,0.104,0.088),
    (1.661,-0.093,-0.087,0.108,0.090),
], ARMOR, rectangle(0.34), caps=(DARK, ARMOR))

# Communications ear protection.
for sign in (-1,1):
    cylinder("Head",
             (-0.093+sign*0.083,-0.030,1.614),
             (-0.093+sign*0.111,-0.030,1.614),
             0.047,DARK,6,0.039)


# ------------------------------------------------------------
# Compact bullpup assault rifle
# ------------------------------------------------------------

W = "Weapon"
X = -0.130

side_profile(W, X, 0.036, [
    (-0.080,1.358),
    (-0.080,1.470),
    (-0.105,1.483),
    (-0.138,1.473),
    (-0.138,1.365),
    (-0.110,1.349),
], JOINT, RUBBER)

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

# Trigger grip.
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

# Support grip.
side_profile(W, -0.111, 0.025, [
    (-0.452,1.396),
    (-0.512,1.396),
    (-0.501,1.345),
    (-0.486,1.332),
    (-0.454,1.339),
], JOINT)

# Flush action covers.
for sign in (-1,1):
    side_profile(W, X+sign*0.036, 0.003, [
        (-0.302,1.427),
        (-0.310,1.474),
        (-0.462,1.474),
        (-0.478,1.455),
        (-0.462,1.417),
        (-0.323,1.417),
    ], ARMOR, DARK)

side_profile(W, X, 0.018, [
    (-0.230,1.492),
    (-0.245,1.515),
    (-0.573,1.515),
    (-0.586,1.499),
], DARK, EDGE)

# Open rear sight.
side_profile(W, X, 0.017, [
    (-0.252,1.509),
    (-0.264,1.557),
    (-0.303,1.557),
    (-0.317,1.509),
], DARK)

for sign in (-1,1):
    box(W, (X+sign*0.017,-0.284,1.573),
        (0.009,0.032,0.039), DARK)

box(W, (X,-0.284,1.555), (0.043,0.032,0.012), DARK)

side_profile(W, X, 0.010, [
    (-0.554,1.509),
    (-0.568,1.580),
    (-0.580,1.580),
    (-0.595,1.509),
], DARK)

box(W, (X,-0.568,1.576), (0.006,0.006,0.008), LAMP)

# Barrel axis and muzzle.
cylinder(W, (X,-0.609,1.430), (X,-0.687,1.430),
         0.033,DARK,8,0.030)

cylinder(W, (X,-0.680,1.430), (X,-0.797,1.430),
         0.016,EDGE,8)

cylinder(W, (X,-0.703,1.430), (X,-0.732,1.430),
         0.022,DARK,6)

cylinder(W, (X,-0.780,1.430), (X,-0.843,1.430),
         0.022,DARK,8,0.025)

cylinder(W, (X,-0.842,1.430), (X,-0.850,1.430),
         0.025,EDGE,8,0.023,BORE)


# ------------------------------------------------------------
# Geometry validation and final bone meshes
# ------------------------------------------------------------

def triangle_count(data):
    return sum(len(face)-2 for face in data["f"])


def total_triangles():
    return sum(triangle_count(data) for data in parts.values())


def simplify_bone(bone, angle):
    data = parts[bone]
    bm = bmesh.new()

    verts = [bm.verts.new(p) for p in data["v"]]
    bm.verts.ensure_lookup_table()

    for face, mi, sm in zip(data["f"], data["m"], data["s"]):
        f = bm.faces.new([verts[i] for i in face])
        f.material_index = mi
        f.smooth = sm

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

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

    data["v"] = [v.co.copy() for v in bm.verts]
    data["f"] = [tuple(v.index for v in f.verts) for f in bm.faces]
    data["m"] = [f.material_index for f in bm.faces]
    data["s"] = [f.smooth for f in bm.faces]

    bm.free()


if total_triangles() > 2900:
    for angle in (0.05, 1.0, 3.0, 5.0, 7.0, 9.0, 12.0):
        for bone in (
            "Weapon", "Chest", "Hips", "Spine",
            "Thigh_R", "Thigh_L", "Shin_R", "Shin_L",
            "UpperArm_R", "UpperArm_L", "ForeArm_R", "ForeArm_L",
            "Foot_R", "Foot_L", "Hand_R", "Hand_L", "Head",
        ):
            if total_triangles() <= 2900:
                break
            simplify_bone(bone, angle)

        if total_triangles() <= 2900:
            break

assert total_triangles() <= 2900, total_triangles()

objects = []

for bone, data in parts.items():
    assert data["f"]

    origin = J[bone]
    mesh = bpy.data.meshes.new(MODEL + "_" + bone)

    mesh.from_pydata(
        [tuple(p-origin) for p in data["v"]],
        [],
        data["f"]
    )
    mesh.update()

    used = sorted(set(data["m"]))
    remap = {mi:index for index,mi in enumerate(used)}

    for mi in used:
        mesh.materials.append(materials[mi])

    for polygon, mi, sm in zip(mesh.polygons, data["m"], data["s"]):
        polygon.material_index = remap[mi]
        polygon.use_smooth = sm

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()

    # Each component is an independent closed volume.
    remaining = set(bm.faces)

    while remaining:
        first = remaining.pop()
        component = [first]
        stack = [first]

        while stack:
            f = stack.pop()

            for e in f.edges:
                for other in e.link_faces:
                    if other in remaining:
                        remaining.remove(other)
                        component.append(other)
                        stack.append(other)

        signed_volume = 0.0

        for f in component:
            points = [v.co for v in f.verts]
            a = points[0]

            for i in range(1,len(points)-1):
                signed_volume += a.dot(
                    points[i].cross(points[i+1])
                ) / 6.0

        if signed_volume < 0.0:
            bmesh.ops.reverse_faces(bm, faces=component)

    bm.normal_update()
    assert all(e.is_manifold for e in bm.edges), bone

    bm.to_mesh(mesh)
    bm.free()

    mesh.update()
    mesh.calc_loop_triangles()

    obj = bpy.data.objects.new("Bone_" + bone, mesh)
    bpy.context.scene.collection.objects.link(obj)

    obj.location = origin
    obj.rotation_euler = (0.0,0.0,0.0)
    obj.scale = (1.0,1.0,1.0)
    obj["asset"] = MODEL
    obj["bone"] = bone

    objects.append(obj)

actual_triangles = sum(len(obj.data.loop_triangles) for obj in objects)

assert actual_triangles <= 2900, actual_triangles
assert len(objects) == len(J)

all_points = [
    p for data in parts.values()
    for p in data["v"]
]

assert abs(min(p.z for p in all_points)) < 0.00001
assert abs(max(p.z for p in all_points)-1.800) < 0.00001
assert max(p.y for p in all_points) <= 0.20001
assert abs(min(p.y for p in parts["Weapon"]["v"])+0.850) < 0.00001

for bone, data in parts.items():
    if bone != "Weapon":
        assert max(abs(p.x) for p in data["v"]) <= 0.33001, bone
