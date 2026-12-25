import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

random.seed(2091)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
V = Vector
Z = V((0, 0, 1))
X = V((1, 0, 0))
Y = V((0, 1, 0))

# ------------------------------------------------------------
# Materials
# ------------------------------------------------------------

materials = []


def material(name, color, metallic, roughness, weather=0.0,
             emission=None):
    mat = bpy.data.materials.new(name)

    if mat.node_tree is None:
        mat.use_nodes = True

    mat.diffuse_color = (*color, 1.0)

    nt = mat.node_tree
    nt.nodes.clear()
    nodes = nt.nodes
    links = nt.links

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (760, 60)

    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (460, 60)
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Emission Strength"].default_value = 0.0

    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    if emission is not None:
        shader.inputs["Emission Color"].default_value = (*emission, 1.0)
        shader.inputs["Emission Strength"].default_value = 1.0

    if weather > 0.0:
        geo = nodes.new("ShaderNodeNewGeometry")
        geo.location = (-1150, 100)

        mapping = nodes.new("ShaderNodeVectorMath")
        mapping.operation = 'MULTIPLY'
        mapping.location = (-960, 230)
        mapping.inputs[1].default_value = (3.8, 3.8, 0.78)
        links.new(geo.outputs["Position"], mapping.inputs[0])

        streak = nodes.new("ShaderNodeTexNoise")
        streak.location = (-750, 260)
        streak.noise_dimensions = '3D'
        streak.inputs["Scale"].default_value = 3.2
        streak.inputs["Detail"].default_value = 4.0
        streak.inputs["Roughness"].default_value = 0.72
        links.new(mapping.outputs[0], streak.inputs["Vector"])

        grain = nodes.new("ShaderNodeTexNoise")
        grain.location = (-750, -100)
        grain.noise_dimensions = '3D'
        grain.inputs["Scale"].default_value = 48.0
        grain.inputs["Detail"].default_value = 3.5
        grain.inputs["Roughness"].default_value = 0.76
        links.new(geo.outputs["Position"], grain.inputs["Vector"])

        combine = nodes.new("ShaderNodeMixRGB")
        combine.location = (-500, 220)
        combine.blend_type = 'MIX'
        combine.inputs[0].default_value = 0.23
        links.new(streak.outputs["Fac"], combine.inputs[1])
        links.new(grain.outputs["Fac"], combine.inputs[2])

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-270, 250)
        cr = ramp.color_ramp
        cr.interpolation = 'EASE'

        def tint(factor):
            return tuple(min(1.0, c * factor) for c in color) + (1.0,)

        def rust_mix(rgb, amount):
            return tuple(
                color[i] * (1.0 - amount) + rgb[i] * amount
                for i in range(3)
            ) + (1.0,)

        cr.elements[0].position = 0.24
        cr.elements[0].color = tint(0.24)
        cr.elements[1].position = 0.79
        cr.elements[1].color = tint(1.65)

        for pos, col in (
            (0.39, tint(0.61)),
            (0.50, tint(1.0)),
            (0.575, tint(1.13)),
            (0.625, rust_mix((0.130, 0.045, 0.019), weather)),
            (0.675, rust_mix((0.245, 0.086, 0.029), weather)),
            (0.705, tint(1.46)),
        ):
            e = cr.elements.new(pos)
            e.color = col

        links.new(combine.outputs[0], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])

        rough_ramp = nodes.new("ShaderNodeValToRGB")
        rough_ramp.location = (-60, -60)
        rough_ramp.color_ramp.elements[0].position = 0.30
        rough_ramp.color_ramp.elements[1].position = 0.73

        lo = max(0.10, roughness - 0.13)
        hi = min(0.96, roughness + 0.24)

        rough_ramp.color_ramp.elements[0].color = (lo, lo, lo, 1)
        rough_ramp.color_ramp.elements[1].color = (hi, hi, hi, 1)

        links.new(combine.outputs[0], rough_ramp.inputs["Fac"])
        links.new(rough_ramp.outputs[0], shader.inputs["Roughness"])

        bump = nodes.new("ShaderNodeBump")
        bump.location = (190, -220)
        bump.inputs["Strength"].default_value = 0.19
        bump.inputs["Distance"].default_value = 0.0035

        links.new(grain.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])

    materials.append(mat)
    return len(materials) - 1


STEEL = material(
    "Oxidised structural steel",
    (0.095, 0.118, 0.138), 0.83, 0.46, 0.87
)

ARMOR = material(
    "Scorched graphite armour",
    (0.060, 0.078, 0.095), 0.76, 0.47, 0.64
)

EDGE = material(
    "Exposed machined edges",
    (0.224, 0.250, 0.263), 0.91, 0.35, 0.55
)

DARK = material(
    "Blackened recesses",
    (0.014, 0.020, 0.027), 0.65, 0.61, 0.28
)

RUST = material(
    "Heat oxidised steel",
    (0.125, 0.065, 0.034), 0.72, 0.64, 0.95
)

RUBBER = material(
    "Armoured cable jacket",
    (0.012, 0.016, 0.021), 0.15, 0.72, 0.08
)

PANEL = material(
    "Ceramic antenna radomes",
    (0.148, 0.170, 0.184), 0.34, 0.48, 0.22
)

DISH = material(
    "Dull reflector alloy",
    (0.265, 0.289, 0.300), 0.82, 0.38, 0.32
)

ACCENT = material(
    "Deep aubergine enamel",
    (0.142, 0.025, 0.079), 0.58, 0.39, 0.34
)

GLOW = material(
    "Magenta signal conduits",
    (0.52, 0.003, 0.145), 0.18, 0.29,
    emission=(5.5, 0.012, 1.65)
)

CORE = material(
    "Ionised magenta core",
    (0.84, 0.008, 0.295), 0.10, 0.23,
    emission=(13.0, 0.035, 4.7)
)

HOT = material(
    "Core plasma highlights",
    (1.0, 0.075, 0.52), 0.07, 0.19,
    emission=(17.0, 0.45, 7.8)
)

# ------------------------------------------------------------
# Closed-solid geometry construction
# ------------------------------------------------------------


class Assembly:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.mats = []

    def vertex(self, p):
        self.verts.append(tuple(p))
        return len(self.verts) - 1

    def face(self, indices, mat):
        self.faces.append(tuple(indices))
        self.mats.append(mat)

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)

    def build(self, name, origin=(0, 0, 0)):
        origin = V(origin)
        mesh = bpy.data.meshes.new(name + "_mesh")

        mesh.from_pydata(
            [tuple(V(p) - origin) for p in self.verts],
            [],
            self.faces
        )

        for m in materials:
            mesh.materials.append(m)

        for poly, mi in zip(mesh.polygons, self.mats):
            poly.material_index = mi
            poly.use_smooth = False

        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()

        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin

        return obj


body_geo = Assembly()
spin_geo = Assembly()
g = body_geo


def radial(a):
    return V((cos(a), sin(a), 0.0))


def tangent(a):
    return V((-sin(a), cos(a), 0.0))


def point(a, radius, height):
    return radial(a) * radius + Z * height


def basis(axis):
    axis = V(axis).normalized()
    ref = Z if abs(axis.z) < 0.92 else X
    u = ref.cross(axis).normalized()
    v = axis.cross(u).normalized()
    return u, v, axis


def bridge(ring_a, ring_b, mat):
    n = len(ring_a)

    for i in range(n):
        j = (i + 1) % n
        g.face(
            (ring_a[i], ring_a[j], ring_b[j], ring_b[i]),
            mat
        )


def loft(rings, side_mat, cap_mat=None, end_mat=None):
    ids = [[g.vertex(p) for p in ring] for ring in rings]

    if isinstance(side_mat, int):
        side_mat = [side_mat] * (len(ids) - 1)

    for i in range(len(ids) - 1):
        bridge(ids[i], ids[i + 1], side_mat[i])

    g.face(
        reversed(ids[0]),
        side_mat[0] if cap_mat is None else cap_mat
    )

    g.face(
        ids[-1],
        side_mat[-1] if end_mat is None else end_mat
    )

    return ids


def rect_coords(w, d, chamfer=0.0):
    x = w * 0.5
    y = d * 0.5
    c = min(chamfer, x * 0.8, y * 0.8)

    if c < 0.00001:
        return [
            (-x, -y),
            (x, -y),
            (x, y),
            (-x, y)
        ]

    return [
        (-x + c, -y),
        (x - c, -y),
        (x, -y + c),
        (x, y - c),
        (x - c, y),
        (-x + c, y),
        (-x, y - c),
        (-x, -y + c)
    ]


def rect_ring(center, u, v, w, d, chamfer=0.0):
    return [
        V(center) + u * x + v * y
        for x, y in rect_coords(w, d, chamfer)
    ]


def box(center, size, mat, axes=None, chamfer=0.0):
    u, v, w = axes if axes is not None else (X, Y, Z)
    sx, sy, sz = size
    c = V(center)

    loft([
        rect_ring(c - w * (sz / 2), u, v, sx, sy, chamfer),
        rect_ring(c + w * (sz / 2), u, v, sx, sy, chamfer)
    ], mat)


def radial_box(a, r, h, width, depth, height, mat, chamfer=0.0):
    box(
        point(a, r, h),
        (width, depth, height),
        mat,
        (tangent(a), -radial(a), Z),
        chamfer
    )


def beam(p1, p2, width, depth, mat, reference=None):
    a = V(p1)
    b = V(p2)
    w = (b - a).normalized()

    if reference is None:
        u, v, w = basis(w)
    else:
        ref = V(reference)
        projected = ref - w * ref.dot(w)

        if projected.length_squared < 1.0e-12:
            u, v, w = basis(w)
        else:
            u = projected.normalized()
            v = w.cross(u).normalized()

    box(
        (a + b) * 0.5,
        (width, depth, (b - a).length),
        mat,
        (u, v, w)
    )


def circle(center, radius, u, v, n, phase=0.0):
    c = V(center)

    return [
        c + radius * (
            u * cos(phase + TAU * i / n)
            + v * sin(phase + TAU * i / n)
        )
        for i in range(n)
    ]


def cylinder(p1, p2, radius, mat, n=8, radius2=None,
             phase=0.0, cap_mat=None):
    p1 = V(p1)
    p2 = V(p2)

    u, v, axis = basis(p2 - p1)

    if radius2 is None:
        radius2 = radius

    loft([
        circle(p1, radius, u, v, n, phase),
        circle(p2, radius2, u, v, n, phase)
    ], mat, cap_mat, cap_mat)


def vertical(z1, z2, r, mat, n=12, r2=None, phase=0.0):
    cylinder(
        (0, 0, z1),
        (0, 0, z2),
        r, mat, n, r2, phase
    )


def lathe(center, axis, profile, n, mats, start_mat=None,
          end_mat=None, phase=0.0):
    center = V(center)
    u, v, axis = basis(axis)

    rings = [
        circle(center + axis * distance, radius, u, v, n, phase)
        for radius, distance in profile
    ]

    return loft(rings, mats, start_mat, end_mat)


def annulus(z1, z2, inner, outer, mat, n=12,
            top_mat=None, inner_mat=None, phase=0.0):
    rings = []

    for radius, height in (
        (outer, z1),
        (outer, z2),
        (inner, z2),
        (inner, z1)
    ):
        rings.append([
            g.vertex(p)
            for p in circle(Z * height, radius, X, Y, n, phase)
        ])

    groups = [
        mat,
        top_mat if top_mat is not None else mat,
        inner_mat if inner_mat is not None else mat,
        mat
    ]

    for i in range(4):
        bridge(rings[i], rings[(i + 1) % 4], groups[i])


def cable(path, radius, mat, n=6):
    pts = [V(p) for p in path]
    rings = []
    old_u = None

    for i, p in enumerate(pts):
        if i == 0:
            direction = pts[1] - p
        elif i == len(pts) - 1:
            direction = p - pts[i - 1]
        else:
            direction = (
                (p - pts[i - 1]).normalized()
                + (pts[i + 1] - p).normalized()
            )

        direction.normalize()

        if old_u is None:
            u, v, _ = basis(direction)
        else:
            u = (
                old_u - direction * old_u.dot(direction)
            ).normalized()
            v = direction.cross(u).normalized()

        rings.append(circle(p, radius, u, v, n, PI / n))
        old_u = u

    loft(rings, mat)


def socket(p, direction, length, radius, mat=EDGE, n=6):
    p = V(p)
    d = V(direction).normalized()

    cylinder(
        p - d * length * 0.5,
        p + d * length * 0.5,
        radius, mat, n
    )


# ------------------------------------------------------------
# Armoured generator chassis
# ------------------------------------------------------------

base_profile = [
    (0.075, 2.68, 2.58, 0.39),
    (0.185, 2.98, 2.80, 0.43),
    (0.315, 2.98, 2.80, 0.43),
    (0.395, 2.87, 2.72, 0.40),
    (0.975, 2.87, 2.72, 0.40),
    (1.145, 2.66, 2.51, 0.37),
    (1.235, 2.44, 2.32, 0.34)
]

loft([
    rect_ring(Z * h, X, Y, w, d, c)
    for h, w, d, c in base_profile
], [DARK, STEEL, EDGE, ARMOR, STEEL, ARMOR], DARK, STEEL)

# Three broad bearing shoes and their load-transfer webs.

leg_angles = [-PI / 2, PI / 6, 5 * PI / 6]

for i, a in enumerate(leg_angles):
    u = tangent(a)
    r = radial(a)

    if i == 0:
        foot_center = V((0, -1.445, 0))
        fw, fd = 0.93, 0.71
    else:
        foot_center = V((
            1.405 if i == 1 else -1.405,
            0.86,
            0
        ))
        fw, fd = 0.79, 0.86

    foot_rings = [
        rect_ring(foot_center + Z * z, X, Y, w, d, 0.115)
        for z, w, d in (
            (0.0, fw, fd),
            (0.145, fw, fd),
            (0.265, fw - 0.12, fd - 0.12)
        )
    ]

    loft(foot_rings, [DARK, STEEL], DARK, EDGE)

    foot_top = foot_center + Z * 0.245
    shoulder = point(a, 1.19, 1.24)

    beam(foot_top, shoulder, 0.47, 0.31, ARMOR, u)

    for side in (-1, 1):
        lower = foot_center + u * (0.245 * side) + Z * 0.205
        upper = point(a, 1.21, 1.075) + u * (0.245 * side)
        beam(lower, upper, 0.085, 0.175, STEEL, u)

    radial_box(
        a, 1.205, 1.215,
        0.58, 0.40, 0.205,
        EDGE, 0.055
    )

    radial_box(
        a, 1.205, 1.315,
        0.47, 0.345, 0.105,
        ARMOR
    )

    for side in (-1, 1):
        p = foot_center + u * (side * 0.235) + Z * 0.247
        cylinder(p, p + Z * 0.050, 0.055, EDGE, 6)

# Side-mounted radiator packs.

for side in (-1, 1):
    sx = float(side)

    box(
        (sx * 1.445, -0.125, 0.715),
        (0.15, 1.53, 0.72),
        STEEL, chamfer=0.045
    )

    box(
        (sx * 1.535, -0.125, 0.715),
        (0.07, 1.38, 0.58),
        DARK
    )

    for j in range(9):
        yy = -0.725 + j * 0.15

        box(
            (sx * 1.625, yy, 0.715),
            (0.205, 0.055, 0.535),
            STEEL if j % 3 else EDGE
        )

    for zz in (0.402, 1.026):
        box(
            (sx * 1.595, -0.125, zz),
            (0.19, 1.49, 0.064),
            ARMOR
        )

# Front service doors with uninterrupted decal surfaces.

for side in (-1, 1):
    xx = 0.805 * side

    box(
        (xx, -1.347, 0.725),
        (0.775, 0.135, 0.715),
        STEEL, chamfer=0.045
    )

    box(
        (xx, -1.429, 0.752),
        (0.685, 0.052, 0.565),
        ARMOR
    )

    for zz in (0.521, 0.982):
        box(
            (xx + side * 0.235, -1.471, zz),
            (0.115, 0.047, 0.065),
            EDGE
        )

    box(
        (xx - side * 0.208, -1.467, 0.756),
        (0.055, 0.035, 0.191),
        DARK
    )

    box(
        (xx - side * 0.208, -1.488, 0.790),
        (0.025, 0.012, 0.065),
        GLOW
    )

# Rear heat exchanger and exhaust manifold.

box(
    (0, 1.405, 0.689),
    (1.73, 0.38, 0.805),
    ARMOR, chamfer=0.09
)

box(
    (0, 1.606, 0.705),
    (1.50, 0.095, 0.596),
    DARK
)

for j in range(6):
    box(
        (0, 1.691, 0.464 + j * 0.096),
        (1.455, 0.218, 0.042),
        STEEL
    )

for sx in (-1, 1):
    x = sx * 0.90

    cylinder(
        (x, 1.095, 0.975),
        (x, 1.095, 1.38),
        0.155, RUST, 8
    )

    cylinder(
        (x, 1.095, 1.35),
        (x, 1.095, 1.44),
        0.185, STEEL, 8,
        cap_mat=DARK
    )

# Generator crown.

lathe(
    (0, 0, 0), Z,
    [
        (0.91, 1.18),
        (0.91, 1.29),
        (0.74, 1.405),
        (0.65, 1.405)
    ],
    12,
    [STEEL, ARMOR, EDGE],
    DARK, DARK
)

vertical(1.39, 1.48, 0.55, DARK, 12)
vertical(1.475, 1.515, 0.52, STEEL, 12)

# ------------------------------------------------------------
# Tapered triangular lattice
# ------------------------------------------------------------

mast_bottom = 1.245
mast_top = 7.455


def mast_radius(z):
    return 1.205 - (z - mast_bottom) * 0.128


def mast_point(a, h, offset=0.0):
    return point(a, mast_radius(h) + offset, h)


levels = [
    1.27,
    2.205,
    3.320,
    4.610,
    5.605,
    6.595,
    7.435
]

for a in leg_angles:
    u = tangent(a)
    r = radial(a)

    bottom = mast_point(a, mast_bottom)
    top = mast_point(a, mast_top)

    # Main box-section chords and reinforcing flanges.

    beam(
        bottom, top,
        0.275, 0.235,
        STEEL, u
    )

    beam(
        bottom + r * 0.111,
        top + r * 0.111,
        0.222, 0.060,
        ARMOR, u
    )

    # Continuous magenta power conduits.

    beam(
        bottom + r * 0.145,
        top + r * 0.145,
        0.106, 0.032,
        DARK, u
    )

    beam(
        bottom + r * 0.165,
        top + r * 0.165,
        0.050, 0.016,
        GLOW, u
    )

    for j, h in enumerate(levels):
        radial_box(
            a, mast_radius(h), h,
            0.332, 0.294, 0.135,
            EDGE if j in (0, 6) else ARMOR
        )

    # Exposed heavy power feeds.

    for side in (-1, 1):
        path = [
            point(a, 0.66, 1.395) + u * (0.185 * side),
            point(a, 0.755, 1.585) + u * (0.295 * side),
            point(a, 0.96, 1.675) + u * (0.345 * side),
            point(a, 1.227, 1.62) + u * (0.335 * side),
            point(a, 1.37, 1.695) + u * (0.265 * side),
            point(a, 1.348, 1.985) + u * (0.205 * side),
            mast_point(a, 2.175, 0.085) + u * (0.121 * side)
        ]

        cable(
            path,
            0.068 if side == 1 else 0.055,
            RUBBER, 6
        )

        socket(
            path[0],
            path[1] - path[0],
            0.115, 0.091, EDGE
        )

        socket(
            path[-1],
            path[-1] - path[-2],
            0.115, 0.078, STEEL
        )

# Horizontal ties and crossed structural diagonals.

for i, a in enumerate(leg_angles):
    b = leg_angles[(i + 1) % 3]
    side_normal = (radial(a) + radial(b)).normalized()

    for h in levels:
        beam(
            mast_point(a, h),
            mast_point(b, h),
            0.110, 0.100,
            STEEL, side_normal
        )

    for j in range(len(levels) - 1):
        h1, h2 = levels[j], levels[j + 1]

        p1 = mast_point(a, h1 + 0.025)
        p2 = mast_point(b, h2 - 0.025)
        q1 = mast_point(b, h1 + 0.025)
        q2 = mast_point(a, h2 - 0.025)

        beam(
            p1 + side_normal * 0.022,
            p2 + side_normal * 0.022,
            0.070, 0.085,
            STEEL, side_normal
        )

        beam(
            q1 - side_normal * 0.022,
            q2 - side_normal * 0.022,
            0.065, 0.075,
            ARMOR, side_normal
        )

# Protected central power bus.

vertical(1.45, 7.575, 0.145, DARK, 8)

for h in (2.205, 3.320, 4.610, 5.605, 6.595, 7.435):
    vertical(h - 0.075, h + 0.075, 0.205, STEEL, 6)

# ------------------------------------------------------------
# Two stacked hexagonal broadband antenna arrays
# ------------------------------------------------------------


def antenna_panel(a, r, z, width, height):
    outward = radial(a)
    u = tangent(a)
    v = Z
    c = point(a, r, z)

    def panel_ring(offset, w, h, bevel):
        return rect_ring(
            c + outward * offset,
            u, v, w, h, bevel
        )

    # Three-section housing retains the chamfered silhouette.
    # The planar front cap provides the ceramic radome directly.

    loft([
        panel_ring(
            -0.135,
            width - 0.115,
            height - 0.115,
            0.065
        ),
        panel_ring(
            0.031,
            width,
            height,
            0.078
        ),
        panel_ring(
            0.073,
            width - 0.095,
            height - 0.095,
            0.055
        )
    ], [ARMOR, EDGE], DARK, PANEL)

    # Structural edge stiffener.

    box(
        c + outward * 0.083 - u * (width * 0.365),
        (0.038, height - 0.204, 0.026),
        ARMOR,
        (u, v, outward)
    )

    # Small recessed signal emitter.

    box(
        c + outward * 0.081
        + u * (width * 0.31)
        - Z * (height * 0.36),
        (0.099, 0.026, 0.018),
        GLOW,
        (u, v, outward)
    )


for tier, (h, radius, width, height) in enumerate((
    (3.295, 1.280, 1.145, 0.965),
    (4.595, 1.140, 1.010, 0.935)
)):
    frame_r = radius - 0.205

    annulus(
        h - 0.09,
        h + 0.09,
        frame_r - 0.125,
        frame_r + 0.075,
        STEEL, 12,
        EDGE, DARK,
        PI / 12
    )

    for a in leg_angles:
        beam(
            mast_point(a, h, -0.045),
            point(a, frame_r + 0.025, h),
            0.198, 0.155,
            ARMOR, tangent(a)
        )

    for k in range(6):
        a = -PI / 2 + k * PI / 3 + tier * PI / 6

        radial_box(
            a, radius - 0.17, h,
            0.345, 0.265, 0.485,
            ARMOR
        )

        antenna_panel(a, radius, h, width, height)

# ------------------------------------------------------------
# Stationary bearing cradle
# ------------------------------------------------------------

spin_height = 6.055

# The moving sleeve has a minimum swept inner radius of
# approximately 0.892 m. All lattice chords remain inside it.

annulus(
    5.815, 6.295,
    0.790, 0.880,
    DARK, 16,
    EDGE, STEEL,
    PI / 16
)

annulus(
    5.805, 5.900,
    0.790, 0.970,
    STEEL, 16,
    EDGE, DARK,
    PI / 16
)

annulus(
    6.210, 6.305,
    0.790, 0.970,
    STEEL, 16,
    EDGE, DARK,
    PI / 16
)

for a in leg_angles:
    radial_box(
        a, 0.722, spin_height,
        0.177, 0.285, 0.375,
        STEEL
    )

# ------------------------------------------------------------
# Moving three-dish assembly
# ------------------------------------------------------------

g = spin_geo

annulus(
    5.885, 6.225,
    0.910, 1.105,
    ARMOR, 16,
    EDGE, DARK,
    PI / 16
)

annulus(
    5.995, 6.115,
    1.085, 1.153,
    STEEL, 16,
    EDGE, DARK,
    PI / 16
)


def reflector(a):
    outward = radial(a)
    tang = tangent(a)

    elevation = math.radians(16.0)

    direction = (
        outward * cos(elevation)
        + Z * sin(elevation)
    ).normalized()

    up = direction.cross(tang).normalized()
    c = point(a, 1.610, spin_height + 0.010)

    # Cast mounting arms.

    for side in (-1, 1):
        start = (
            point(a, 1.058, spin_height)
            + tang * (side * 0.13)
        )

        end = (
            c - direction * 0.115
            + tang * (side * 0.205)
        )

        beam(start, end, 0.125, 0.150, STEEL, tang)

    cylinder(
        c - direction * 0.285,
        c - direction * 0.028,
        0.232, ARMOR, 8, 0.278
    )

    cylinder(
        c - tang * 0.335 - direction * 0.090,
        c + tang * 0.335 - direction * 0.090,
        0.088, EDGE, 8
    )

    # Closed concave reflector with a rolled perimeter.
    # The profile returns from the outer shell to the inner bowl.

    profile = [
        (0.090, -0.105),
        (0.285, -0.063),
        (0.472, 0.021),
        (0.625, 0.143),
        (0.625, 0.186),
        (0.589, 0.186),
        (0.449, 0.081),
        (0.265, 0.001),
        (0.085, -0.034)
    ]

    dish_segments = 12

    rings = [
        circle(
            c + direction * d,
            radius,
            tang, up,
            dish_segments,
            PI / dish_segments
        )
        for radius, d in profile
    ]

    loft(
        rings,
        [ARMOR, STEEL, STEEL, EDGE, EDGE, DISH, DISH, DISH],
        ARMOR, DISH
    )

    # Rear radial reinforcement ribs.

    for k in range(3):
        angle = TAU * k / 3 + PI / 2
        spoke = tang * cos(angle) + up * sin(angle)

        beam(
            c + spoke * 0.125 - direction * 0.114,
            c + spoke * 0.539 + direction * 0.065,
            0.052, 0.055,
            ARMOR, direction
        )

    # Tripod-supported feed horn.

    focus = c + direction * 0.475

    for k in range(3):
        angle = TAU * k / 3 + PI / 2
        spoke = tang * cos(angle) + up * sin(angle)

        p = c + spoke * 0.548 + direction * 0.150
        q = focus + spoke * 0.053

        beam(p, q, 0.031, 0.031, STEEL)

    cylinder(
        focus - direction * 0.115,
        focus + direction * 0.072,
        0.086, DARK, 6, 0.071
    )

    cylinder(
        focus + direction * 0.065,
        focus + direction * 0.095,
        0.060, GLOW, 6
    )


for i in range(3):
    reflector(-PI / 2 + i * TAU / 3)

# ------------------------------------------------------------
# Fixed upper mast and core containment cage
# ------------------------------------------------------------

g = body_geo

for a in leg_angles:
    beam(
        mast_point(a, 6.635),
        point(a, 0.655, 7.505),
        0.130, 0.145,
        ARMOR, tangent(a)
    )

lathe(
    (0, 0, 0), Z,
    [
        (0.465, 7.285),
        (0.655, 7.405),
        (0.775, 7.465),
        (0.775, 7.575),
        (0.680, 7.650)
    ],
    12,
    [DARK, STEEL, ARMOR, EDGE],
    DARK, DARK,
    PI / 12
)

vertical(7.58, 7.705, 0.465, STEEL, 12)
vertical(7.685, 7.735, 0.395, GLOW, 12)
vertical(7.705, 7.790, 0.310, DARK, 12)

# Large luminous plasma core, exactly 1.1 m across.

lathe(
    (0, 0, 0), Z,
    [
        (0.235, 7.680),
        (0.390, 7.750),
        (0.506, 7.890),
        (0.550, 8.065),
        (0.550, 8.365),
        (0.505, 8.540),
        (0.385, 8.665),
        (0.225, 8.730)
    ],
    16,
    [GLOW, CORE, CORE, HOT, CORE, CORE, GLOW],
    CORE, CORE,
    0.0
)

# Four widely separated cranked cage posts.

for k in range(4):
    a = PI / 4 + k * PI / 2
    u = tangent(a)
    r = radial(a)

    p0 = point(a, 0.640, 7.480)
    p1 = point(a, 0.765, 7.810)
    p2 = point(a, 0.765, 8.580)
    p3 = point(a, 0.605, 8.855)

    beam(
        p0, p1,
        0.121, 0.139,
        STEEL, u
    )

    beam(
        p1 - Z * 0.035,
        p2 + Z * 0.035,
        0.117, 0.133,
        ARMOR, u
    )

    beam(
        p2, p3,
        0.121, 0.139,
        STEEL, u
    )

    radial_box(
        a, 0.763, 7.815,
        0.179, 0.169, 0.125,
        EDGE
    )

    radial_box(
        a, 0.763, 8.570,
        0.179, 0.169, 0.125,
        EDGE
    )

    beam(
        p1 + r * 0.073 + Z * 0.075,
        p2 + r * 0.073 - Z * 0.075,
        0.046, 0.021,
        ACCENT, u
    )

# Top electrode and armoured crown.

vertical(8.635, 8.750, 0.290, DARK, 12)
vertical(8.695, 8.745, 0.385, GLOW, 12)

lathe(
    (0, 0, 0), Z,
    [
        (0.440, 8.725),
        (0.670, 8.780),
        (0.735, 8.835),
        (0.735, 8.915),
        (0.580, 8.975),
        (0.360, 9.000)
    ],
    12,
    [STEEL, EDGE, ARMOR, STEEL, ARMOR],
    DARK, EDGE,
    PI / 12
)

# ------------------------------------------------------------
# Final meshes and moving-part hierarchy
# ------------------------------------------------------------

total_triangles = body_geo.triangles() + spin_geo.triangles()

assert total_triangles <= 8000, (
    "Triangle budget exceeded: {}".format(total_triangles)
)

body = body_geo.build("jammer_tower")

spin = spin_geo.build(
    "Move_Spin",
    (0.0, 0.0, spin_height)
)

body.location = (0.0, 0.0, 0.0)
body.rotation_euler = (0.0, 0.0, 0.0)

spin.parent = body
spin.matrix_parent_inverse = Matrix.Identity(4)
spin.location = (0.0, 0.0, spin_height)
spin.rotation_euler = (0.0, 0.0, 0.0)

body.data.calc_loop_triangles()
spin.data.calc_loop_triangles()

actual_triangles = (
    len(body.data.loop_triangles)
    + len(spin.data.loop_triangles)
)

assert actual_triangles <= 8000, (
    "Final triangle budget exceeded: {}".format(actual_triangles)
)

assert abs(min(v.co.z for v in body.data.vertices)) < 0.00001

assert abs(
    max(v.co.z for v in body.data.vertices) - 9.0
) < 0.00001

bpy.context.view_layer.objects.active = body
body.select_set(True)
spin.select_set(False)
bpy.context.view_layer.update()
