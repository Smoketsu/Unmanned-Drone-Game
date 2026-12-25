import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

random.seed(2091)

# enemy_drone
# Uniformly scaled hunter quadcopter.
# Dimensions: 1.250 x 1.13636 x 0.34091 metres.
# Forward is -Y. The landing pads rest on Z = 0.
# All components are static and assembled into a single mesh.

PI = math.pi
TAU = math.tau
V = Vector

SCALE = 1.25 / 2.20
EYE_SCALE = 1.14
SENSOR_SCALE = 1.20

vertices = []
faces = []
face_materials = []
smooth_faces = []
materials = []


# ---------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------

def material(name, color, metallic, roughness, wear=0.0,
             exposed=(0.19, 0.205, 0.215), emission=None,
             streaks=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (930, 80)

    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (660, 80)
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Emission Strength"].default_value = 0.0

    if emission is not None:
        shader.inputs["Emission Color"].default_value = (*emission, 1.0)
        shader.inputs["Emission Strength"].default_value = 1.0

    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    if wear > 0.0:
        coord = nodes.new("ShaderNodeTexCoord")
        coord.location = (-1150, 100)

        def noise_at(scale, detail, location, source=None):
            n = nodes.new("ShaderNodeTexNoise")
            n.location = location
            n.noise_dimensions = '3D'
            n.inputs["Scale"].default_value = scale / SCALE
            n.inputs["Detail"].default_value = detail
            n.inputs["Roughness"].default_value = 0.69
            links.new(
                source if source is not None else coord.outputs["Object"],
                n.inputs["Vector"]
            )
            return n

        def ramp_at(source, low, high, c0, c1, location):
            r = nodes.new("ShaderNodeValToRGB")
            r.location = location
            r.color_ramp.elements[0].position = low
            r.color_ramp.elements[0].color = (*c0, 1.0)
            r.color_ramp.elements[1].position = high
            r.color_ramp.elements[1].color = (*c1, 1.0)
            links.new(source, r.inputs["Fac"])
            return r

        grime = noise_at(6.7, 4.0, (-920, 330))
        fine = noise_at(105.0, 3.0, (-920, -170))

        dirty = ramp_at(
            grime.outputs["Fac"], 0.22, 0.78,
            tuple(c * 0.43 for c in color),
            tuple(min(1.0, c * 1.28 + 0.003) for c in color),
            (-650, 340)
        )

        chips = ramp_at(
            fine.outputs["Fac"],
            0.685 - wear * 0.025,
            0.755 - wear * 0.025,
            (0.0, 0.0, 0.0),
            (wear, wear, wear),
            (-640, 20)
        )

        chipped = nodes.new("ShaderNodeMixRGB")
        chipped.location = (-310, 280)
        chipped.blend_type = 'MIX'
        links.new(chips.outputs["Color"], chipped.inputs[0])
        links.new(dirty.outputs["Color"], chipped.inputs[1])
        chipped.inputs[2].default_value = (*exposed, 1.0)
        surface_color = chipped.outputs["Color"]

        if streaks:
            stretch = nodes.new("ShaderNodeVectorMath")
            stretch.operation = 'MULTIPLY'
            stretch.location = (-920, -520)
            stretch.inputs[1].default_value = (2.8, 2.8, 0.32)
            links.new(coord.outputs["Object"], stretch.inputs[0])

            runoff = noise_at(
                17.0, 3.0, (-670, -500),
                stretch.outputs["Vector"]
            )

            rustmask = ramp_at(
                runoff.outputs["Fac"], 0.64, 0.78,
                (0.0, 0.0, 0.0),
                (0.34, 0.34, 0.34),
                (-400, -490)
            )

            rust = nodes.new("ShaderNodeMixRGB")
            rust.blend_type = 'MIX'
            rust.location = (50, 280)
            links.new(rustmask.outputs["Color"], rust.inputs[0])
            links.new(surface_color, rust.inputs[1])
            rust.inputs[2].default_value = (0.115, 0.036, 0.014, 1.0)
            surface_color = rust.outputs["Color"]

        links.new(surface_color, shader.inputs["Base Color"])

        rough = ramp_at(
            grime.outputs["Fac"], 0.2, 0.8,
            (max(0.0, roughness - 0.13),) * 3,
            (min(1.0, roughness + 0.15),) * 3,
            (50, -30)
        )

        links.new(
            rough.outputs["Color"],
            shader.inputs["Roughness"]
        )

        bump = nodes.new("ShaderNodeBump")
        bump.location = (355, -210)
        bump.inputs["Strength"].default_value = 0.19 * wear
        bump.inputs["Distance"].default_value = 0.00065 * SCALE
        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])

    materials.append(mat)
    return len(materials) - 1


ARMOR = material(
    "01 Carbon black ceramic armour",
    (0.026, 0.031, 0.037), 0.58, 0.61, 0.78,
    (0.185, 0.195, 0.205), streaks=True
)

BLACK = material(
    "02 Scorched graphite",
    (0.012, 0.015, 0.019), 0.42, 0.72, 0.45
)

GUN = material(
    "03 Phosphated gunmetal",
    (0.056, 0.066, 0.075), 0.82, 0.45, 0.68,
    (0.235, 0.25, 0.265), streaks=True
)

EDGE = material(
    "04 Abraded titanium",
    (0.135, 0.149, 0.158), 0.87, 0.39, 0.53,
    (0.31, 0.32, 0.33)
)

RED = material(
    "05 Worn oxblood paint",
    (0.195, 0.012, 0.017), 0.48, 0.56, 0.87,
    (0.15, 0.16, 0.17), streaks=True
)

RED_DARK = material(
    "06 Burnt crimson paint",
    (0.087, 0.006, 0.009), 0.45, 0.64, 0.70,
    (0.13, 0.14, 0.15)
)

RUBBER = material(
    "07 Cable insulation and landing pads",
    (0.009, 0.011, 0.014), 0.05, 0.83, 0.20,
    (0.045, 0.05, 0.052)
)

CAVITY = material(
    "08 Deep mechanical recess",
    (0.0035, 0.0045, 0.006), 0.19, 0.86
)

BLADE = material(
    "09 Carbon rotor laminate",
    (0.035, 0.043, 0.048), 0.31, 0.51, 0.35,
    (0.104, 0.116, 0.121)
)

STEEL = material(
    "10 Hydraulic steel",
    (0.235, 0.25, 0.26), 0.91, 0.31, 0.28
)

LENS = material(
    "11 Optical red glass",
    (0.32, 0.002, 0.004), 0.28, 0.18,
    emission=(2.8, 0.004, 0.009)
)

CORE = material(
    "12 High intensity retinal emitter",
    (0.82, 0.008, 0.009), 0.14, 0.20,
    emission=(7.0, 0.022, 0.032)
)

SENSOR = material(
    "13 Auxiliary red optics",
    (0.55, 0.002, 0.003), 0.17, 0.24,
    emission=(4.4, 0.008, 0.012)
)

DUCT_LIGHT = material(
    "14 Recessed red duct emitter",
    (0.38, 0.002, 0.004), 0.18, 0.27,
    emission=(2.6, 0.004, 0.009)
)


# ---------------------------------------------------------------------
# Closed-solid construction helpers
# ---------------------------------------------------------------------

def add_vertex(p):
    # Apply the uniform scale directly to mesh coordinates.
    # Object transforms remain at identity.
    vertices.append(tuple(float(c) * SCALE for c in p))
    return len(vertices) - 1


def add_face(indices, mat, smooth=False):
    if len(indices) >= 3:
        faces.append(tuple(indices))
        face_materials.append(mat)
        smooth_faces.append(smooth)


def loft(sections, mat, side_mats=None, cap_mats=None, smooth=False):
    """Build a closed solid through polygonal cross-sections."""
    loops = [[add_vertex(p) for p in section] for section in sections]
    count = len(loops[0])

    assert count >= 3
    assert all(len(loop) == count for loop in loops)

    for k in range(len(loops) - 1):
        a = loops[k]
        b = loops[k + 1]

        for j in range(count):
            n = (j + 1) % count
            m = mat

            if callable(side_mats):
                m = side_mats(k, j)
            elif side_mats is not None:
                m = side_mats[j % len(side_mats)]

            add_face((a[j], a[n], b[n], b[j]), m, smooth)

    caps = cap_mats if cap_mats is not None else (mat, mat)
    add_face(tuple(reversed(loops[0])), caps[0])
    add_face(loops[-1], caps[1])


def frame(axis):
    w = V(axis).normalized()
    ref = V((0, 0, 1)) if abs(w.z) < 0.92 else V((0, 1, 0))
    u = ref.cross(w).normalized()
    v = w.cross(u).normalized()
    return u, v, w


def cylinder(a, b, radius, mat, sides=8, radius2=None,
             cap_mats=None, smooth=False, phase=0.0):
    a, b = V(a), V(b)
    u, v, w = frame(b - a)
    radius2 = radius if radius2 is None else radius2

    sections = []

    for c, r in ((a, radius), (b, radius2)):
        sections.append([
            c + r * (
                u * math.cos(TAU * j / sides + phase)
                + v * math.sin(TAU * j / sides + phase)
            )
            for j in range(sides)
        ])

    loft(sections, mat, cap_mats=cap_mats, smooth=smooth)


def turned(center, axis, profile, sides, mat,
           band_mats=None, cap_mats=None, smooth=False, phase=0.0):
    """Capped solid of revolution with axial position and radius."""
    c = V(center)
    u, v, w = frame(axis)
    sections = []

    for distance, radius in profile:
        sections.append([
            c + w * distance
            + radius * (
                u * math.cos(TAU * j / sides + phase)
                + v * math.sin(TAU * j / sides + phase)
            )
            for j in range(sides)
        ])

    def bands(k, j):
        return band_mats[k] if band_mats is not None else mat

    loft(sections, mat, bands, cap_mats, smooth)


def annulus(center, axis, profile, sides, mat, selector=None, phase=0.0):
    """Closed annular solid with an unobstructed central bore."""
    c = V(center)
    u, v, w = frame(axis)
    rings = []

    for radius, distance in profile:
        ring = []

        for j in range(sides):
            angle = TAU * j / sides + phase

            p = c + w * distance + radius * (
                u * math.cos(angle) + v * math.sin(angle)
            )

            ring.append(add_vertex(p))

        rings.append(ring)

    for k in range(len(rings)):
        a = rings[k]
        b = rings[(k + 1) % len(rings)]

        for j in range(sides):
            n = (j + 1) % sides
            m = selector(k, j) if selector else mat
            add_face((a[j], a[n], b[n], b[j]), m)


def clipped_rect(hw, hh, cut):
    cut = min(cut, hw * 0.85, hh * 0.85)

    return [
        (-hw + cut, -hh),
        (hw - cut, -hh),
        (hw, -hh + cut),
        (hw, hh - cut),
        (hw - cut, hh),
        (-hw + cut, hh),
        (-hw, hh - cut),
        (-hw, -hh + cut)
    ]


def box(center, size, mat, rotation=None):
    c = V(center)
    hx, hy, hz = (d * 0.5 for d in size)
    rot = rotation if rotation is not None else Matrix.Identity(3)
    sections = []

    for z in (-hz, hz):
        sections.append([
            c + rot @ V((x, y, z))
            for x, y in (
                (-hx, -hy),
                (hx, -hy),
                (hx, hy),
                (-hx, hy)
            )
        ])

    loft(sections, mat)


def plate(center, size, mat, cut=0.015, rotation=None, side_mat=None):
    c = V(center)
    hx, hy, hz = (d * 0.5 for d in size)
    rot = rotation if rotation is not None else Matrix.Identity(3)
    outline = clipped_rect(hx, hy, cut)

    sections = [
        [c + rot @ V((x, y, z)) for x, y in outline]
        for z in (-hz, hz)
    ]

    loft(
        sections,
        side_mat if side_mat is not None else mat,
        cap_mats=(mat, mat)
    )


def hull_y(stations, mat, side_mats=None, cap_mats=None):
    """Stations specify Y, centre X, centre Z, half width, half height, cut."""
    sections = []

    for y, x, z, hw, hh, cut in stations:
        sections.append([
            (x + dx, y, z + dz)
            for dx, dz in clipped_rect(hw, hh, cut)
        ])

    loft(sections, mat, side_mats, cap_mats)


def beam(a, b, width, height, mat, cut=0.0,
         width2=None, height2=None, side_mats=None):
    a, b = V(a), V(b)
    u, v, w = frame(b - a)

    width2 = width if width2 is None else width2
    height2 = height if height2 is None else height2

    sections = []

    for center, ww, hh in (
        (a, width, height),
        (b, width2, height2)
    ):
        if cut > 0.0:
            poly = clipped_rect(ww / 2, hh / 2, cut)
        else:
            poly = [
                (-ww / 2, -hh / 2),
                (ww / 2, -hh / 2),
                (ww / 2, hh / 2),
                (-ww / 2, hh / 2)
            ]

        sections.append([
            center + u * x + v * y
            for x, y in poly
        ])

    loft(sections, mat, side_mats)


def cable(points, radius, mat, sides=6):
    """Use parallel-transport frames along a solid insulated cable."""
    points = [V(p) for p in points]
    sections = []
    previous_u = None

    for i, p in enumerate(points):
        if i == 0:
            tangent = (points[1] - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - points[i - 1]).normalized()
        else:
            tangent = (
                (p - points[i - 1]).normalized()
                + (points[i + 1] - p).normalized()
            ).normalized()

        if previous_u is None:
            u, v, _ = frame(tangent)
        else:
            u = previous_u - tangent * previous_u.dot(tangent)

            if u.length < 0.00001:
                u, v, _ = frame(tangent)
            else:
                u.normalize()
                v = tangent.cross(u).normalized()

        previous_u = u

        sections.append([
            p + radius * (
                u * math.cos(TAU * j / sides)
                + v * math.sin(TAU * j / sides)
            )
            for j in range(sides)
        ])

    loft(sections, mat, smooth=True)


def bolt(p, axis, radius=0.011, length=0.008, mat=EDGE):
    p = V(p)
    d = V(axis).normalized()
    cylinder(p - d * 0.002, p + d * length, radius, mat, 6)


def scaled_profile(profile, factor):
    return [(a * factor, b * factor) for a, b in profile]


# ---------------------------------------------------------------------
# Central chassis and faceted insect carapace
# ---------------------------------------------------------------------

hull_y([
    (-0.540, 0, 0.318, 0.151, 0.101, 0.044),
    (-0.419, 0, 0.327, 0.251, 0.149, 0.062),
    (-0.155, 0, 0.330, 0.306, 0.170, 0.072),
    ( 0.165, 0, 0.329, 0.277, 0.161, 0.066),
    ( 0.425, 0, 0.326, 0.204, 0.129, 0.047),
    ( 0.565, 0, 0.319, 0.139, 0.091, 0.036)
], BLACK, [
    BLACK, GUN, ARMOR, ARMOR, GUN, ARMOR, ARMOR, GUN
])

# Low belly keel and cannon mounting spine.

hull_y([
    (-0.485, 0, 0.203, 0.092, 0.047, 0.018),
    (-0.275, 0, 0.179, 0.153, 0.063, 0.027),
    ( 0.105, 0, 0.175, 0.167, 0.052, 0.026),
    ( 0.395, 0, 0.220, 0.107, 0.050, 0.022)
], GUN, [
    BLACK, GUN, GUN, ARMOR, ARMOR, ARMOR, GUN, GUN
])

# Broad upper shell with an uninterrupted dorsal decal area.

hull_y([
    (-0.503, 0, 0.431, 0.120, 0.032, 0.016),
    (-0.355, 0, 0.461, 0.209, 0.061, 0.036),
    (-0.078, 0, 0.483, 0.229, 0.071, 0.042),
    ( 0.139, 0, 0.474, 0.192, 0.058, 0.031),
    ( 0.226, 0, 0.445, 0.145, 0.036, 0.021)
], ARMOR, [
    BLACK, GUN, ARMOR, ARMOR, ARMOR, ARMOR, ARMOR, GUN
])

# Central angular dorsal access cover.

hull_y([
    (-0.365, 0, 0.514, 0.057, 0.012, 0.006),
    (-0.156, 0, 0.551, 0.103, 0.017, 0.009),
    ( 0.066, 0, 0.551, 0.091, 0.016, 0.008)
], GUN, [
    BLACK, GUN, GUN, GUN, ARMOR, GUN, GUN, GUN
])

for s in (-1, 1):
    # Angular cheek armour sweeps away from the optical assembly.

    hull_y([
        (-0.521, s * 0.151, 0.336, 0.055, 0.068, 0.024),
        (-0.392, s * 0.213, 0.349, 0.078, 0.119, 0.037),
        (-0.149, s * 0.253, 0.343, 0.073, 0.134, 0.039),
        ( 0.066, s * 0.240, 0.330, 0.054, 0.103, 0.032)
    ], ARMOR, [
        BLACK, GUN, ARMOR, RED_DARK,
        ARMOR, RED_DARK, ARMOR, GUN
    ])

    # Oxblood brow plates above the optical cluster.

    hull_y([
        (-0.558, s * 0.111, 0.423, 0.060, 0.023, 0.012),
        (-0.441, s * 0.163, 0.459, 0.085, 0.036, 0.019),
        (-0.239, s * 0.195, 0.493, 0.060, 0.033, 0.018),
        (-0.100, s * 0.190, 0.493, 0.035, 0.020, 0.012)
    ], RED, [
        RED_DARK, RED_DARK, RED, RED,
        RED, RED, RED, RED_DARK
    ])

    # Recessed lateral cooling banks.

    side = s * 0.317

    box(
        (side, -0.124, 0.349),
        (0.017, 0.172, 0.088),
        CAVITY
    )

    for k in range(4):
        y = -0.186 + k * 0.041

        beam(
            (s * 0.328, y - 0.010, 0.311),
            (s * 0.328, y + 0.010, 0.381),
            0.014, 0.012, GUN
        )

    # Rear haunches brace the battery deck.

    hull_y([
        (0.046, s * 0.221, 0.345, 0.064, 0.095, 0.028),
        (0.245, s * 0.215, 0.346, 0.075, 0.104, 0.030),
        (0.462, s * 0.160, 0.334, 0.053, 0.076, 0.023)
    ], GUN, [
        BLACK, GUN, ARMOR, ARMOR,
        RED_DARK, ARMOR, ARMOR, GUN
    ])


# ---------------------------------------------------------------------
# Four open duct assemblies with integrated red emitters
# ---------------------------------------------------------------------

DUCT_SIDES = 24

for sy in (-1, 1):
    for sx in (-1, 1):
        center = V((
            sx * 0.707,
            sy * 0.607,
            0.351 if sy < 0 else 0.390
        ))

        cx, cy, cz = center
        handed = sx * sy

        # The outer rim defines the overall footprint.
        # Two coplanar edge loops isolate the emissive material on
        # the outer wall without projecting beyond the duct silhouette.
        # The finished light strip is approximately 6.8 mm high.
        # The central bore remains completely open.

        duct_profile = [
            (0.350, -0.062),
            (0.384, -0.062),
            (0.393, -0.046),
            (0.393, -0.008),
            (0.393,  0.004),
            (0.393,  0.038),
            (0.383,  0.060),
            (0.359,  0.060),
            (0.350,  0.043)
        ]

        def duct_material(k, j):
            angle = TAU * (j + 0.5) / DUCT_SIDES
            xdir = math.cos(angle)
            ydir = math.sin(angle)

            accent = (
                ydir * sy > 0.48
                and xdir * sx > 0.22
            )

            if k == 0:
                return BLACK

            if k == 1:
                return GUN

            if k == 2:
                return RED_DARK if accent else ARMOR

            if k == 3:
                return DUCT_LIGHT

            if k == 4:
                return RED_DARK if accent else ARMOR

            if k == 5:
                return RED if accent else GUN

            if k == 6:
                return RED if accent else ARMOR

            if k == 7:
                return GUN

            return BLACK

        annulus(
            center,
            (0, 0, 1),
            duct_profile,
            DUCT_SIDES,
            ARMOR,
            duct_material
        )

        # Swept box-section arm with an inset lower load path.

        root = V((sx * 0.176, sy * 0.131, 0.322))

        direction = center - root
        direction.z = 0.0
        direction.normalize()

        outer = center - direction * 0.370
        outer.z = cz - 0.006

        beam(
            root, outer,
            0.208, 0.127, ARMOR,
            cut=0.025,
            width2=0.125,
            height2=0.098,
            side_mats=[
                BLACK, GUN, ARMOR, GUN,
                ARMOR, GUN, ARMOR, GUN
            ]
        )

        beam(
            root + V((0, 0, 0.064)),
            outer + V((0, 0, 0.047)),
            0.127, 0.028, GUN,
            cut=0.009,
            width2=0.086,
            height2=0.025
        )

        # Structural cuff where the spar meets the shroud.

        cuff_a = center - direction * 0.421
        cuff_b = center - direction * 0.366
        cuff_a.z = cz
        cuff_b.z = cz

        beam(
            cuff_a, cuff_b,
            0.151, 0.125, RED_DARK,
            cut=0.018,
            width2=0.156,
            height2=0.125
        )

        # Exposed piston and protective cylinder beneath the arm.

        lateral = V((-direction.y, direction.x, 0))

        p0 = (
            root + lateral * 0.077
            + V((0, 0, -0.053))
        )

        p1 = (
            outer + lateral * 0.048
            + V((0, 0, -0.040))
        )

        pm = p0.lerp(p1, 0.55)

        cylinder(p0, pm, 0.022, GUN, 6)
        cylinder(pm - direction * 0.013, p1, 0.012, STEEL, 6)

        # Three stationary motor support vanes beneath the propeller.

        mount_angle = math.atan2(-direction.y, -direction.x)

        for j in range(3):
            a = mount_angle + j * TAU / 3

            d = V((math.cos(a), math.sin(a), 0))
            t = V((-math.sin(a), math.cos(a), 0))

            start = (
                center + d * 0.037
                + V((0, 0, -0.042))
            )

            end = (
                center + d * 0.358
                + t * 0.012
                + V((0, 0, -0.045))
            )

            beam(
                start, end,
                0.038, 0.022, GUN,
                width2=0.024,
                height2=0.018
            )

        # Brushless motor housing and raised spindle.

        turned(
            center, (0, 0, 1),
            [
                (-0.060, 0.049),
                (-0.049, 0.063),
                ( 0.012, 0.063),
                ( 0.030, 0.050)
            ],
            10, GUN,
            [GUN, BLACK, GUN],
            (BLACK, GUN)
        )

        turned(
            center, (0, 0, 1),
            [
                (0.025, 0.041),
                (0.044, 0.036),
                (0.052, 0.024)
            ],
            8, EDGE,
            [GUN, EDGE],
            (GUN, ARMOR)
        )

        # Five independently solid, swept and pitched rotor blades.
        # Diagonal pairs share the same rotation handedness.

        phase = random.uniform(0, TAU)

        for j in range(5):
            a = phase + j * TAU / 5

            radial = V((math.cos(a), math.sin(a), 0))
            tangent = V((-math.sin(a), math.cos(a), 0))

            blade_sections = []

            blade_profile = [
                (0.045,  0.000, 0.043, 0.34, 0.009, 0.0080),
                (0.188, -0.013, 0.070, 0.22, 0.012, 0.0060),
                (0.330, -0.050, 0.043, 0.11, 0.014, 0.0045)
            ]

            for r, sweep, chord, pitch, zoff, thickness in blade_profile:
                section = []

                for f, h in [
                    (-0.5, -0.5),
                    ( 0.5, -0.5),
                    ( 0.5,  0.5),
                    (-0.5,  0.5)
                ]:
                    along = chord * f

                    section.append(
                        center
                        + radial * r
                        + tangent * (handed * sweep + along)
                        + V((
                            0, 0,
                            zoff
                            + handed * along * pitch
                            + h * thickness
                        ))
                    )

                blade_sections.append(section)

            loft(
                blade_sections,
                BLADE,
                [BLACK, GUN, BLADE, BLADE],
                (GUN, GUN)
            )

        # Flush service fasteners on the arm.

        for offset in (-0.037, 0.037):
            p = root.lerp(outer, 0.34) + lateral * offset
            p.z += 0.075

            bolt(p, (0, 0, 1), 0.009, 0.005, EDGE)


# ---------------------------------------------------------------------
# Enlarged front optical cluster
# ---------------------------------------------------------------------

eye = V((0, -0.518, 0.339))
forward = V((0, -1, 0))

# Reinforced faceted socket enlarged around its optical axis.

turned(
    eye, forward,
    scaled_profile([
        (-0.049, 0.128),
        ( 0.014, 0.146),
        ( 0.061, 0.130)
    ], EYE_SCALE),
    16, BLACK,
    [ARMOR, GUN],
    (BLACK, CAVITY)
)

# Protective metal retaining ring.

annulus(
    eye, forward,
    scaled_profile([
        (0.099, 0.051),
        (0.130, 0.049),
        (0.137, 0.059),
        (0.124, 0.080),
        (0.105, 0.081),
        (0.096, 0.068)
    ], EYE_SCALE),
    16, GUN,
    lambda k, j: [
        BLACK, GUN, ARMOR, EDGE, GUN, BLACK
    ][k],
    phase=PI / 16
)

# Enlarged convex red optical surface with a broader luminous core.
# The exposed lens is approximately 124 mm in diameter.

turned(
    eye, forward,
    scaled_profile([
        (0.052, 0.096),
        (0.069, 0.095),
        (0.080, 0.080),
        (0.089, 0.057)
    ], EYE_SCALE),
    16, LENS,
    [RED_DARK, LENS, LENS],
    (RED_DARK, CORE)
)

# Four mechanical retainers around the enlarged optical rim.

for j in range(4):
    angle = PI / 4 + j * PI / 2

    p = eye + V((
        math.cos(angle) * 0.115 * EYE_SCALE,
        -0.080 * EYE_SCALE,
        math.sin(angle) * 0.115 * EYE_SCALE
    ))

    bolt(
        p, forward,
        0.0075 * EYE_SCALE,
        0.004 * EYE_SCALE,
        EDGE
    )

# Enlarged auxiliary sensors flank the main camera.
# Increased spacing retains three distinct points of red light.

for s in (-1, 1):
    sensor_center = V((s * 0.207, -0.508, 0.346))
    sensor_axis = V((s * 0.13, -1.0, -0.035)).normalized()

    turned(
        sensor_center, sensor_axis,
        scaled_profile([
            (-0.047, 0.045),
            ( 0.011, 0.049),
            ( 0.026, 0.039)
        ], SENSOR_SCALE),
        10, GUN,
        [ARMOR, GUN],
        (BLACK, CAVITY)
    )

    turned(
        sensor_center, sensor_axis,
        scaled_profile([
            (0.023, 0.029),
            (0.032, 0.028),
            (0.037, 0.023)
        ], SENSOR_SCALE),
        10, SENSOR,
        [RED_DARK, SENSOR],
        (RED_DARK, SENSOR)
    )


# ---------------------------------------------------------------------
# Under-chin cannon
# ---------------------------------------------------------------------

# Armoured receiver and recoil cradle.

hull_y([
    (-0.624, 0, 0.132, 0.069, 0.056, 0.017),
    (-0.469, 0, 0.146, 0.095, 0.073, 0.024),
    (-0.252, 0, 0.161, 0.085, 0.056, 0.021)
], GUN, [
    BLACK, GUN, GUN, ARMOR, ARMOR, ARMOR, GUN, GUN
])

for s in (-1, 1):
    beam(
        (s * 0.071, -0.296, 0.213),
        (s * 0.071, -0.532, 0.157),
        0.031, 0.044, ARMOR,
        cut=0.008
    )

    cylinder(
        (s * 0.077, -0.469, 0.152),
        (s * 0.104, -0.469, 0.152),
        0.032, GUN, 8,
        cap_mats=(GUN, EDGE)
    )

barrel = V((0, -0.570, 0.128))

turned(
    barrel, forward,
    [
        (-0.038, 0.056),
        ( 0.048, 0.059),
        ( 0.066, 0.047),
        ( 0.207, 0.043),
        ( 0.236, 0.050)
    ],
    10, GUN,
    [BLACK, EDGE, GUN, BLACK],
    (BLACK, GUN)
)

# Heat shield collars.

for distance in (0.083, 0.148):
    cylinder(
        barrel + forward * distance,
        barrel + forward * (distance + 0.022),
        0.052, ARMOR, 10,
        cap_mats=(GUN, GUN)
    )

# Thick muzzle with a recessed bore.

annulus(
    barrel, forward,
    [
        (0.027, 0.222),
        (0.055, 0.222),
        (0.065, 0.239),
        (0.065, 0.306),
        (0.056, 0.320),
        (0.032, 0.320),
        (0.027, 0.311)
    ],
    12, GUN,
    lambda k, j: [
        BLACK, GUN, ARMOR, GUN, EDGE, BLACK, CAVITY
    ][k]
)

cylinder(
    barrel + forward * 0.231,
    barrel + forward * 0.239,
    0.0275, CAVITY, 10
)


# ---------------------------------------------------------------------
# Rear power pack, protective frame and wiring
# ---------------------------------------------------------------------

# Stepped battery tray.

plate(
    (0, 0.349, 0.446),
    (0.390, 0.475, 0.061),
    GUN, 0.045,
    side_mat=BLACK
)

hull_y([
    (0.127, 0, 0.505, 0.137, 0.061, 0.022),
    (0.181, 0, 0.518, 0.173, 0.074, 0.026),
    (0.498, 0, 0.514, 0.173, 0.070, 0.026),
    (0.568, 0, 0.490, 0.141, 0.055, 0.020)
], ARMOR, [
    BLACK, GUN, ARMOR, GUN, ARMOR, GUN, ARMOR, GUN
])

# Flat battery lid defines the highest point of the drone.

plate(
    (0, 0.325, 0.588),
    (0.261, 0.292, 0.024),
    ARMOR, 0.025,
    side_mat=GUN
)

# Structural retaining rails along the battery edges.

for s in (-1, 1):
    beam(
        (s * 0.148, 0.169, 0.565),
        (s * 0.148, 0.502, 0.562),
        0.032, 0.044, RED_DARK,
        cut=0.009
    )

    for y in (0.200, 0.469):
        bolt(
            (s * 0.148, y, 0.585),
            (0, 0, 1),
            0.009, 0.006, EDGE
        )

    # Rear connector blocks.

    plate(
        (s * 0.102, 0.568, 0.470),
        (0.085, 0.077, 0.074),
        GUN, 0.013,
        side_mat=BLACK
    )

    cylinder(
        (s * 0.102, 0.582, 0.469),
        (s * 0.102, 0.624, 0.469),
        0.025, EDGE, 8,
        cap_mats=(GUN, BLACK)
    )

    # Heavy insulated power lead returning to the chassis.

    cable([
        (s * 0.102, 0.611, 0.469),
        (s * 0.107, 0.654, 0.466),
        (s * 0.139, 0.686, 0.443),
        (s * 0.181, 0.689, 0.392),
        (s * 0.207, 0.650, 0.354),
        (s * 0.209, 0.581, 0.339),
        (s * 0.181, 0.511, 0.342),
        (s * 0.156, 0.460, 0.353)
    ], 0.015, RUBBER, 6)

    # Smaller parallel feed with weathered red insulation.

    cable([
        (s * 0.068, 0.558, 0.442),
        (s * 0.072, 0.621, 0.428),
        (s * 0.098, 0.653, 0.389),
        (s * 0.142, 0.649, 0.346),
        (s * 0.169, 0.599, 0.314),
        (s * 0.154, 0.520, 0.308),
        (s * 0.126, 0.472, 0.322)
    ], 0.009, RED_DARK, 5)

    cylinder(
        (s * 0.168, 0.480, 0.345),
        (s * 0.188, 0.526, 0.342),
        0.024, GUN, 7
    )

# Rear heat exchanger beneath the battery.

box(
    (0, 0.553, 0.340),
    (0.217, 0.058, 0.107),
    CAVITY
)

for i in range(5):
    box(
        ((i - 2) * 0.040, 0.584, 0.340),
        (0.015, 0.028, 0.092),
        GUN
    )


# ---------------------------------------------------------------------
# Four compact landing legs and shock-absorbing feet
# ---------------------------------------------------------------------

for sx in (-1, 1):
    for sy in (-1, 1):
        top = V((sx * 0.221, sy * 0.209, 0.248))
        knee = V((sx * 0.307, sy * 0.281, 0.149))
        foot = V((sx * 0.350, sy * 0.325, 0.041))

        beam(
            top, knee,
            0.075, 0.063, ARMOR,
            cut=0.014,
            width2=0.054,
            height2=0.050
        )

        cylinder(
            knee + (top - knee).normalized() * 0.014,
            foot,
            0.025, GUN, 7,
            radius2=0.019
        )

        # Exposed shock rod alongside the main strut.

        offset = V((-sx * 0.024, sy * 0.013, 0))

        cylinder(
            top + offset,
            knee.lerp(foot, 0.35) + offset,
            0.0125, STEEL, 6
        )

        cylinder(
            knee - V((0.023, 0, 0)),
            knee + V((0.023, 0, 0)),
            0.029, GUN, 8,
            cap_mats=(EDGE, EDGE)
        )

        plate(
            (foot.x, foot.y, 0.033),
            (0.081, 0.141, 0.040),
            GUN, 0.019,
            side_mat=ARMOR
        )

        plate(
            (foot.x, foot.y, 0.011),
            (0.087, 0.146, 0.022),
            RUBBER, 0.020
        )


# ---------------------------------------------------------------------
# Assemble, triangulate and validate
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("enemy_drone")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for poly, mat_id, smooth in zip(
    mesh.polygons,
    face_materials,
    smooth_faces
):
    poly.material_index = mat_id
    poly.use_smooth = smooth

bm = bmesh.new()
bm.from_mesh(mesh)

# Establish consistent winding on all closed mechanical components.

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

bmesh.ops.triangulate(
    bm,
    faces=list(bm.faces),
    quad_method='BEAUTY',
    ngon_method='BEAUTY'
)

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

bm.normal_update()

# Check signed volume independently for every disconnected shell.
# This preserves outward-facing surfaces on the annular ducts,
# the recessed muzzle and the optical retaining ring.

pending = set(bm.faces)

while pending:
    first = pending.pop()
    island = [first]
    stack = [first]

    while stack:
        face = stack.pop()

        for edge in face.edges:
            for adjacent in edge.link_faces:
                if adjacent in pending:
                    pending.remove(adjacent)
                    island.append(adjacent)
                    stack.append(adjacent)

    origin = island[0].verts[0].co.copy()
    volume6 = 0.0

    for face in island:
        a, b, c = [
            vert.co - origin
            for vert in face.verts
        ]

        volume6 += a.dot(b.cross(c))

    assert abs(volume6) > 1.0e-14, \
        "enemy_drone contains a zero-volume component"

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=island)

bm.normal_update()

assert all(edge.is_manifold for edge in bm.edges), \
    "enemy_drone contains a non-manifold surface"

assert all(edge.is_contiguous for edge in bm.edges), \
    "enemy_drone contains inconsistent face winding"

assert all(len(face.verts) == 3 for face in bm.faces), \
    "enemy_drone contains untriangulated faces"

assert all(face.calc_area() > 1.0e-12 for face in bm.faces), \
    "enemy_drone contains a degenerate triangle"

triangle_count = len(bm.faces)

assert triangle_count <= 7000, \
    f"enemy_drone exceeds the triangle budget with {triangle_count} triangles"

# Verify the true physical dimensions and grounded origin.

minimum = V((
    min(v.co.x for v in bm.verts),
    min(v.co.y for v in bm.verts),
    min(v.co.z for v in bm.verts)
))

maximum = V((
    max(v.co.x for v in bm.verts),
    max(v.co.y for v in bm.verts),
    max(v.co.z for v in bm.verts)
))

dimensions = maximum - minimum

assert abs(dimensions.x - 1.25) < 0.00001, \
    "enemy_drone width must be exactly 1.25 metres"

assert abs(dimensions.y - 2.00 * SCALE) < 0.00001, \
    "enemy_drone length is inconsistent with uniform scaling"

assert abs(dimensions.z - 0.60 * SCALE) < 0.00001, \
    "enemy_drone height is inconsistent with uniform scaling"

assert abs(minimum.z) < 0.000001, \
    "enemy_drone landing pads must rest on Z = 0"

assert abs(minimum.x + maximum.x) < 0.00001, \
    "enemy_drone must be centred on X"

assert abs(minimum.y + maximum.y) < 0.00001, \
    "enemy_drone must be centred on Y"

bm.to_mesh(mesh)
bm.free()
mesh.update()

drone = bpy.data.objects.new("enemy_drone", mesh)
bpy.context.scene.collection.objects.link(drone)

drone.location = (0.0, 0.0, 0.0)
drone.rotation_euler = (0.0, 0.0, 0.0)
drone.scale = (1.0, 1.0, 1.0)

drone["triangle_count"] = triangle_count
drone["forward_axis"] = "-Y"
drone["dimensions_metres"] = tuple(dimensions)
drone["uniform_scale_applied"] = SCALE
drone["main_optic_scale"] = EYE_SCALE
drone["auxiliary_optic_scale"] = SENSOR_SCALE
drone["duct_emitter_count"] = 4

bpy.context.view_layer.objects.active = drone
drone.select_set(True)
