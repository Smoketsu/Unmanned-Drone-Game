import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

random.seed(2091)

PI = math.pi
TAU = 2.0 * PI
SCALE = 2.2 / 3.2

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

YAW_PIVOT = Vector((0.0, 0.0, 1.700))
PITCH_PIVOT = Vector((0.0, -0.570, 2.260))

# All dimensions are constructed in the original coordinate system.
# Uniform scaling is baked into mesh vertices and pivot translations.

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

materials = []


def material(name, color, metallic, roughness, weather=True,
             band=None, emission=None, coordinate_origin=(0, 0, 0)):

    mat = bpy.data.materials.new(name)

    if mat.node_tree is None:
        mat.use_nodes = True

    mat.diffuse_color = (*color, 1.0)

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    out = node('ShaderNodeOutputMaterial', 1200, 0)
    bs = node('ShaderNodeBsdfPrincipled', 920, 0)

    links.new(bs.outputs['BSDF'], out.inputs['Surface'])

    bs.inputs['Base Color'].default_value = (*color, 1.0)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Emission Strength'].default_value = 0.0

    if emission is not None:
        bs.inputs['Emission Color'].default_value = (*emission, 1.0)
        bs.inputs['Emission Strength'].default_value = 1.0

    def noise(coord, scale, detail, rough, x, y):
        n = node('ShaderNodeTexNoise', x, y)
        n.noise_dimensions = '3D'
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        links.new(coord, n.inputs['Vector'])
        return n.outputs['Fac']

    def ramp(source, stops, x, y):
        n = node('ShaderNodeValToRGB', x, y)
        cr = n.color_ramp
        cr.interpolation = 'EASE'

        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*stops[0][1], 1.0)
        cr.elements[1].position = stops[-1][0]
        cr.elements[1].color = (*stops[-1][1], 1.0)

        for pos, col in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = (*col, 1.0)

        links.new(source, n.inputs['Fac'])
        return n.outputs['Color']

    def mix(a, b, fac, x, y):
        n = node('ShaderNodeMixRGB', x, y)
        n.blend_type = 'MIX'

        for socket, value in (
            (n.inputs[1], a),
            (n.inputs[2], b),
            (n.inputs[0], fac)
        ):
            if isinstance(value, tuple):
                socket.default_value = (*value, 1.0)
            elif isinstance(value, (float, int)):
                socket.default_value = value
            else:
                links.new(value, socket)

        return n.outputs[0]

    def math_node(operation, a, b, x, y):
        n = node('ShaderNodeMath', x, y)
        n.operation = operation

        for i, value in enumerate((a, b)):
            if isinstance(value, (float, int)):
                n.inputs[i].default_value = value
            else:
                links.new(value, n.inputs[i])

        return n.outputs[0]

    if weather:
        tex = node('ShaderNodeTexCoord', -1750, 100)

        scale_coord = node('ShaderNodeVectorMath', -1550, 100)
        scale_coord.operation = 'MULTIPLY'
        scale_coord.inputs[1].default_value = (
            1.0 / SCALE,
            1.0 / SCALE,
            1.0 / SCALE
        )

        links.new(tex.outputs['Object'], scale_coord.inputs[0])

        offset_coord = node('ShaderNodeVectorMath', -1360, 100)
        offset_coord.operation = 'ADD'
        offset_coord.inputs[1].default_value = tuple(coordinate_origin)

        links.new(scale_coord.outputs[0], offset_coord.inputs[0])
        coord = offset_coord.outputs[0]

        broad = noise(coord, 3.8, 5.0, 0.70, -1130, 350)
        fine = noise(coord, 68.0, 3.0, 0.72, -1130, 50)
        grain = noise(coord, 285.0, 2.0, 0.60, -1130, -250)

        dark = tuple(c * 0.52 for c in color)
        light = tuple(min(1.0, c * 1.27 + 0.004) for c in color)

        surface = ramp(broad, [
            (0.20, dark),
            (0.51, color),
            (0.82, light)
        ], -850, 440)

        if band is not None:
            axis, low, high = band

            sep = node('ShaderNodeSeparateXYZ', -1120, 760)
            links.new(coord, sep.inputs[0])
            value = sep.outputs[axis]

            lower = math_node('GREATER_THAN', value, low, -900, 840)
            upper = math_node('LESS_THAN', value, high, -900, 690)
            mask = math_node('MULTIPLY', lower, upper, -700, 760)

            intact = ramp(fine, [
                (0.30, (0.0, 0.0, 0.0)),
                (0.43, (1.0, 1.0, 1.0))
            ], -680, 590)

            paint = math_node('MULTIPLY', mask, intact, -450, 740)

            orange = ramp(broad, [
                (0.22, (0.30, 0.055, 0.009)),
                (0.54, (0.65, 0.145, 0.018)),
                (0.80, (0.80, 0.235, 0.033))
            ], -430, 520)

            surface = mix(surface, orange, paint, -180, 470)

        chips = ramp(fine, [
            (0.635, (0.0, 0.0, 0.0)),
            (0.705, (0.80, 0.80, 0.80)),
            (0.790, (1.0, 1.0, 1.0))
        ], -800, 100)

        surface = mix(
            surface, (0.145, 0.159, 0.165), chips, 40, 310
        )

        stretch = node('ShaderNodeVectorMath', -1130, -570)
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (22.0, 22.0, 2.1)
        links.new(coord, stretch.inputs[0])

        streak = noise(
            stretch.outputs[0], 1.0, 4.0, 0.65, -880, -550
        )

        rust = ramp(streak, [
            (0.59, (0.0, 0.0, 0.0)),
            (0.71, (0.18, 0.18, 0.18)),
            (0.82, (0.52, 0.52, 0.52))
        ], -630, -510)

        surface = mix(
            surface, (0.130, 0.046, 0.016), rust, 280, 210
        )

        soot = ramp(broad, [
            (0.17, (0.60, 0.60, 0.60)),
            (0.39, (0.0, 0.0, 0.0))
        ], -480, -170)

        surface = mix(
            surface, (0.009, 0.011, 0.012), soot, 510, 180
        )

        links.new(surface, bs.inputs['Base Color'])

        rough = ramp(fine, [
            (0.2, (max(0.08, roughness - 0.12),) * 3),
            (0.8, (min(0.95, roughness + 0.16),) * 3)
        ], 230, -140)

        links.new(rough, bs.inputs['Roughness'])

        bump = node('ShaderNodeBump', 510, -340)
        bump.inputs['Strength'].default_value = 0.20
        bump.inputs['Distance'].default_value = 0.00065 * SCALE

        links.new(grain, bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bs.inputs['Normal'])

    materials.append(mat)
    return len(materials) - 1


ARMOR = material(
    'Carbon gunmetal',
    (0.048, 0.063, 0.074), 0.78, 0.43
)

OLIVE = material(
    'Weathered olive ceramic',
    (0.113, 0.137, 0.073), 0.49, 0.59
)

EDGE = material(
    'Worn manganese steel',
    (0.151, 0.171, 0.182), 0.86, 0.37
)

DARK = material(
    'Blackened steel',
    (0.019, 0.025, 0.031), 0.75, 0.52
)

RECESS = material(
    'Deep oxide recess',
    (0.006, 0.008, 0.010), 0.35, 0.78, False
)

RUBBER = material(
    'Armoured cable jacket',
    (0.014, 0.018, 0.020), 0.10, 0.72, False
)

PISTON = material(
    'Hydraulic chrome',
    (0.280, 0.305, 0.309), 0.93, 0.25
)

BRONZE = material(
    'Oxidized fittings',
    (0.141, 0.085, 0.039), 0.78, 0.48
)

BAND = material(
    'Pedestal hazard enamel',
    (0.094, 0.115, 0.064), 0.55, 0.55,
    band=('Z', 1.105, 1.220)
)

GUNBAND = material(
    'Barrel identification enamel',
    (0.043, 0.053, 0.059), 0.78, 0.44,
    band=('Y', -2.350, -2.276),
    coordinate_origin=PITCH_PIVOT
)

RADAR = material(
    'Radar dielectric',
    (0.069, 0.085, 0.073), 0.24, 0.65
)

RED = material(
    'Red tracking optics',
    (0.85, 0.003, 0.002), 0.12, 0.21,
    False, emission=(4.0, 0.008, 0.003)
)

REDCORE = material(
    'Red optical core',
    (1.0, 0.025, 0.008), 0.08, 0.18,
    False, emission=(8.0, 0.055, 0.012)
)


# ---------------------------------------------------------------------------
# Closed-solid mesh construction
# ---------------------------------------------------------------------------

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

    def triangle_count(self):
        return sum(len(face) - 2 for face in self.faces)

    def finish(self, name, origin, parent=None,
               parent_origin=(0.0, 0.0, 0.0)):

        mesh = bpy.data.meshes.new(name + '_Mesh')
        offset = Vector(origin)

        mesh.from_pydata(
            [tuple((Vector(v) - offset) * SCALE) for v in self.verts],
            [],
            self.faces
        )

        for mat in materials:
            mesh.materials.append(mat)

        for poly, index in zip(mesh.polygons, self.mats):
            poly.material_index = index
            poly.use_smooth = False

        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

        remaining = set(bm.faces)

        while remaining:
            start = remaining.pop()
            component = [start]
            stack = [start]

            while stack:
                face = stack.pop()

                for edge in face.edges:
                    for adjacent in edge.link_faces:
                        if adjacent in remaining:
                            remaining.remove(adjacent)
                            component.append(adjacent)
                            stack.append(adjacent)

            reference = component[0].verts[0].co.copy()
            volume6 = 0.0

            for face in component:
                verts = list(face.verts)
                a = verts[0].co - reference

                for k in range(1, len(verts) - 1):
                    b = verts[k].co - reference
                    c = verts[k + 1].co - reference
                    volume6 += a.dot(b.cross(c))

            if volume6 < 0.0:
                bmesh.ops.reverse_faces(bm, faces=component)

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        if parent is not None:
            obj.parent = parent
            obj.matrix_parent_inverse = Matrix.Identity(4)

        obj.location = (offset - Vector(parent_origin)) * SCALE
        obj.rotation_mode = 'XYZ'
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)

        return obj


base = Assembly()
yaw = Assembly()
pitch = Assembly()

A = base


def basis(axis):
    w = Vector(axis).normalized()

    if abs(w.z) > 0.999:
        u = X.copy()
    else:
        u = Z.cross(w).normalized()

    v = w.cross(u).normalized()

    return u, v, w


def bridge(ring_a, ring_b, mat):
    n = len(ring_a)

    for i in range(n):
        j = (i + 1) % n
        A.face(
            (ring_a[i], ring_a[j], ring_b[j], ring_b[i]),
            mat
        )


def loft(rings, mat, sides=None, caps=None):
    ids = [[A.vertex(p) for p in ring] for ring in rings]

    for i in range(len(ids) - 1):
        m = mat if sides is None else sides[i]
        bridge(ids[i], ids[i + 1], m)

    a, b = (mat, mat) if caps is None else caps

    A.face(tuple(reversed(ids[0])), a)
    A.face(ids[-1], b)


def profile(center, axis, sections, mat, n=10, phase=0.0,
            sides=None, caps=None):

    c = Vector(center)
    u, v, w = basis(axis)

    ring = [
        u * math.cos(phase + TAU * i / n) +
        v * math.sin(phase + TAU * i / n)
        for i in range(n)
    ]

    rings = [
        [c + w * t + r * p for p in ring]
        for t, r in sections
    ]

    loft(rings, mat, sides, caps)


def rod(a, b, radius, mat, n=6, phase=0.0):
    a, b = Vector(a), Vector(b)
    d = b - a

    profile(
        a, d,
        [(0.0, radius), (d.length, radius)],
        mat, n, phase
    )


def cylinder(center, axis, length, radius, mat, n=8, phase=0.0):
    profile(
        center, axis,
        [(-length / 2, radius), (length / 2, radius)],
        mat, n, phase
    )


def rectangle(w, d, cut):
    x, y = w * 0.5, d * 0.5

    if cut <= 0.0:
        return [
            (-x, -y), (x, -y),
            (x, y), (-x, y)
        ]

    c = min(cut, x * 0.95, y * 0.95)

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


def block(center, size, mat, cut=0.0, bevel=0.0,
          rot=None, rim=None):

    c = Vector(center)
    w, d, h = size

    rot = Matrix.Identity(3) if rot is None else rot

    b = min(bevel, w * 0.23, d * 0.23, h * 0.40)

    if b > 0:
        secs = [
            (-h / 2, b),
            (-h / 2 + b, 0.0),
            (h / 2 - b, 0.0),
            (h / 2, b)
        ]

        sides = [
            mat if rim is None else rim,
            mat,
            mat if rim is None else rim
        ]

    else:
        secs = [(-h / 2, 0.0), (h / 2, 0.0)]
        sides = None

    rings = []

    for z, inset in secs:
        pts = rectangle(
            w - 2 * inset,
            d - 2 * inset,
            max(0.001, cut - inset * 0.4)
            if cut > 0 else 0.0
        )

        rings.append([
            c + rot @ Vector((x, y, z))
            for x, y in pts
        ])

    loft(rings, mat, sides)


def hull(sections, mat, sides=None, caps=None):
    rings = []

    for z, w, d, cut, cx, cy in sections:
        rings.append([
            (x + cx, y + cy, z)
            for x, y in rectangle(w, d, cut)
        ])

    loft(rings, mat, sides, caps)


def panel(center, width, height, thickness, mat,
          cut=0.0, rot=None):

    rotation = Matrix.Rotation(PI / 2, 3, 'X')

    if rot is not None:
        rotation = rot @ rotation

    block(
        center, (width, height, thickness),
        mat, cut, rot=rotation
    )


def cable(points, radius, mat=RUBBER, n=5):
    pts = [Vector(p) for p in points]
    rings = []
    last_u = None

    for i, p in enumerate(pts):
        if i == 0:
            tangent = (pts[1] - p).normalized()

        elif i == len(pts) - 1:
            tangent = (p - pts[i - 1]).normalized()

        else:
            tangent = (
                (p - pts[i - 1]).normalized() +
                (pts[i + 1] - p).normalized()
            ).normalized()

        if last_u is None:
            u, v, _ = basis(tangent)

        else:
            u = last_u - tangent * last_u.dot(tangent)

            if u.length_squared < 1.0e-10:
                u, v, _ = basis(tangent)
            else:
                u.normalize()
                v = tangent.cross(u).normalized()

        last_u = u

        rings.append([
            p + radius * (
                u * math.cos(TAU * j / n) +
                v * math.sin(TAU * j / n)
            )
            for j in range(n)
        ])

    loft(rings, mat)


def hexbolt(center, axis, radius=0.038, depth=0.027, mat=EDGE):
    cylinder(center, axis, depth, radius, mat, 6, PI / 6)


def wedge(points, width, angle, mat):
    radial = Vector((math.cos(angle), math.sin(angle), 0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0))

    rings = [
        [
            radial * r + Z * z + tangent * t
            for r, z in points
        ]
        for t in (-width / 2, width / 2)
    ]

    loft(rings, mat)


def ball_mount(center, radius, mat, segments=10, latitude_steps=6):
    c = Vector(center)

    left = A.vertex(c - X * radius)
    right = A.vertex(c + X * radius)

    rings = []

    for j in range(1, latitude_steps):
        angle = -PI / 2 + PI * j / latitude_steps

        axial = math.sin(angle) * radius
        radial = math.cos(angle) * radius

        ring = []

        for i in range(segments):
            a = TAU * i / segments + PI / segments

            p = c + X * axial + radial * (
                Y * math.cos(a) + Z * math.sin(a)
            )

            ring.append(A.vertex(p))

        rings.append(ring)

    for i in range(segments):
        j = (i + 1) % segments

        A.face((left, rings[0][j], rings[0][i]), mat)
        A.face((right, rings[-1][i], rings[-1][j]), mat)

    for i in range(len(rings) - 1):
        bridge(rings[i], rings[i + 1], mat)


def side_prism(x0, x1, points, mat,
               edge_materials=None, caps=None):

    rings = [
        [(x, y, z) for y, z in points]
        for x in (x0, x1)
    ]

    ids = [[A.vertex(p) for p in ring] for ring in rings]
    count = len(points)

    for i in range(count):
        j = (i + 1) % count

        m = mat if edge_materials is None else edge_materials[i]

        A.face(
            (ids[0][i], ids[0][j], ids[1][j], ids[1][i]),
            m
        )

    a, b = (mat, mat) if caps is None else caps

    A.face(tuple(reversed(ids[0])), a)
    A.face(ids[1], b)


# ---------------------------------------------------------------------------
# Static octagonal pedestal
# ---------------------------------------------------------------------------

oct_phase = PI / 8

profile((0, 0, 0), Z, [
    (0.075, 0.790),
    (0.115, 0.865),
    (0.285, 0.865),
    (0.340, 0.813)
], DARK, 8, oct_phase, [EDGE, ARMOR, DARK])

profile((0, 0, 0), Z, [
    (0.265, 0.791),
    (0.360, 0.856),
    (0.790, 0.773),
    (0.875, 0.715),
    (1.300, 0.715),
    (1.395, 0.653)
], BAND, 8, oct_phase, [
    ARMOR, OLIVE, EDGE, BAND, ARMOR
])

profile((0, 0, 0), Z, [
    (1.345, 0.648),
    (1.400, 0.720),
    (1.482, 0.720),
    (1.517, 0.675)
], ARMOR, 10, PI / 10, [DARK, ARMOR, EDGE])

profile((0, 0, 0), Z, [
    (1.460, 0.610),
    (1.535, 0.635),
    (1.635, 0.635),
    (1.665, 0.600)
], DARK, 12, PI / 12, [DARK, DARK, EDGE])

cylinder(
    (0, 0, 1.632), Z,
    0.045, 0.649, EDGE, 12, PI / 12
)

cylinder(
    (0, 0, 1.690), Z,
    0.125, 0.553, DARK, 12, PI / 12
)


# ---------------------------------------------------------------------------
# Four splayed armoured ground anchors
# ---------------------------------------------------------------------------

for i in range(4):
    angle = PI / 4 + i * PI / 2

    rot = Matrix.Rotation(angle, 3, 'Z')
    radial = rot @ X
    tangent = rot @ Y

    def foot_point(r, t, z):
        return radial * r + tangent * t + Z * z

    foot_end = 1.2 * math.sqrt(2.0) - 0.320 + 0.065
    foot_start = 0.735
    foot_length = foot_end - foot_start
    foot_center = (foot_end + foot_start) / 2

    # The main shoe retains its bevel and chamfered silhouette.
    block(
        foot_point(foot_center, 0, 0.0875),
        (foot_length, 0.640, 0.175),
        ARMOR,
        cut=0.065,
        bevel=0.020,
        rot=rot,
        rim=EDGE
    )

    block(
        foot_point(1.084, 0, 0.181),
        (0.570, 0.490, 0.068),
        DARK, rot=rot
    )

    wedge([
        (0.566, 0.180),
        (1.323, 0.180),
        (1.323, 0.252),
        (1.185, 0.349),
        (0.790, 0.750),
        (0.610, 0.750)
    ], 0.295, angle, OLIVE)

    wedge([
        (0.754, 0.599),
        (1.164, 0.245),
        (1.285, 0.245),
        (0.819, 0.707)
    ], 0.316, angle, ARMOR)

    for s in (-1, 1):
        pos = foot_point(1.304, s * 0.213, 0.225)

        cylinder(pos, Z, 0.025, 0.070, DARK, 6, PI / 6)

        hexbolt(
            pos + Z * 0.025,
            Z, 0.047, 0.043
        )

    # Exposed hydraulic stabilizer.
    s = 1 if i % 2 == 0 else -1

    low = foot_point(1.178, s * 0.209, 0.265)
    high = foot_point(0.671, s * 0.209, 0.799)
    travel = high - low

    rod(
        low,
        low + travel * 0.60,
        0.062, DARK, 6
    )

    rod(
        low + travel * 0.49,
        high,
        0.034, PISTON, 6
    )

    rod(
        low + travel * 0.53,
        low + travel * 0.63,
        0.071, EDGE, 6
    )

    for p in (low, high):
        cylinder(
            p, tangent,
            0.130, 0.074, ARMOR, 6
        )

        hexbolt(
            p + tangent * s * 0.068,
            tangent, 0.039, 0.022
        )


# ---------------------------------------------------------------------------
# Pedestal service doors and cable trunks
# ---------------------------------------------------------------------------

for i in range(4):
    angle = i * PI / 2

    rot = Matrix.Rotation(angle, 3, 'Z')
    outward = rot @ Vector((0, -1, 0))

    panel(
        outward * 0.748 + Z * 0.575,
        0.510, 0.336, 0.080,
        DARK, 0.044, rot
    )

    panel(
        outward * 0.793 + Z * 0.582,
        0.436, 0.266, 0.025,
        OLIVE, 0.033, rot
    )

    # Broad clean service-door surface for the game's flat decals.
    block(
        outward * 0.812 + Z * 0.477,
        (0.183, 0.032, 0.028),
        EDGE, rot=rot
    )


for s in (-1, 1):
    cable([
        (s * 0.465, 0.490, 0.465),
        (s * 0.600, 0.535, 0.590),
        (s * 0.632, 0.510, 0.835),
        (s * 0.600, 0.475, 1.130),
        (s * 0.521, 0.445, 1.338),
        (s * 0.460, 0.372, 1.447)
    ], 0.035, RUBBER, 5)

    rod(
        (s * 0.603, 0.518, 0.763),
        (s * 0.629, 0.507, 0.855),
        0.047, BRONZE, 6
    )


for i in range(4):
    ang = TAU * i / 4 + PI / 4
    p = Vector((math.cos(ang), math.sin(ang), 0)) * 0.650

    hexbolt(
        p + Z * 1.501,
        Z, 0.033, 0.025
    )


# ---------------------------------------------------------------------------
# Move_Yaw
# Slew bearing and low continuous elevation cradle
# ---------------------------------------------------------------------------

A = yaw

profile((0, 0, 0), Z, [
    (1.648, 0.565),
    (1.677, 0.683),
    (1.753, 0.683),
    (1.810, 0.625)
], ARMOR, 12, PI / 12, [DARK, ARMOR, EDGE])

hull([
    (1.740, 1.260, 1.100, 0.175, 0, 0.030),
    (1.810, 1.485, 1.280, 0.170, 0, 0.030),
    (1.868, 1.565, 1.380, 0.185, 0, 0.010),
    (1.904, 1.530, 1.320, 0.180, 0, 0.025)
], ARMOR, [
    DARK, ARMOR, EDGE
], (DARK, DARK))

# The rear hull ends behind the transverse elevation mantlet.
hull([
    (1.835, 1.440, 0.922, 0.120, 0, 0.205),
    (1.985, 1.565, 0.965, 0.130, 0, 0.210),
    (2.385, 1.570, 0.965, 0.135, 0, 0.210),
    (2.490, 1.435, 0.920, 0.130, 0, 0.225)
], ARMOR, [DARK, ARMOR, EDGE])

panel(
    (0, -0.276, 2.230),
    1.365, 0.604, 0.035,
    RECESS, 0.055
)

# Rear glacis leaves an open elevation slot across the front.
hull([
    (2.370, 1.585, 0.985, 0.125, 0, 0.222),
    (2.437, 1.646, 1.010, 0.145, 0, 0.238),
    (2.633, 1.458, 0.902, 0.125, 0, 0.254),
    (2.684, 1.335, 0.830, 0.110, 0, 0.264)
], OLIVE, [
    DARK, OLIVE, ARMOR
], (DARK, OLIVE))

# Flat dorsal hatch.
block(
    (0, 0.165, 2.692),
    (0.840, 0.555, 0.040),
    ARMOR, cut=0.071
)

block(
    (0, 0.165, 2.711),
    (0.732, 0.465, 0.024),
    OLIVE, cut=0.056
)


# ---------------------------------------------------------------------------
# Move_Yaw outboard armoured trunnion cheeks
# ---------------------------------------------------------------------------

for s in (-1, 1):
    cheek_contour = [
        (-0.754, 1.914),
        (-0.826, 2.015),
        (-0.826, 2.373),
        (-0.713, 2.524),
        (-0.410, 2.615),
        (0.155, 2.584),
        (0.345, 2.415),
        (0.345, 1.969),
        (0.165, 1.857),
        (-0.532, 1.857)
    ]

    side_prism(
        s * 0.704,
        s * 0.837,
        cheek_contour,
        OLIVE,
        [
            ARMOR, ARMOR, EDGE, OLIVE, OLIVE,
            ARMOR, ARMOR, DARK, DARK, ARMOR
        ]
    )

    side_prism(
        s * 0.695,
        s * 0.713,
        [
            (-0.734, 1.963),
            (-0.793, 2.045),
            (-0.793, 2.343),
            (-0.683, 2.481),
            (-0.361, 2.558),
            (-0.196, 2.484),
            (-0.196, 1.963)
        ],
        DARK
    )

    bearing = Vector((s * 0.822, -0.570, 2.260))
    axis = X * s

    profile(bearing, axis, [
        (-0.018, 0.199),
        (0.033, 0.217),
        (0.078, 0.217),
        (0.100, 0.174)
    ], ARMOR, 8, PI / 8, [DARK, ARMOR, EDGE])

    cylinder(
        bearing + axis * 0.108,
        axis, 0.036, 0.142,
        DARK, 8, PI / 8
    )

    cylinder(
        bearing + axis * 0.127,
        axis, 0.025, 0.091,
        ARMOR, 8, PI / 8
    )

    hexbolt(
        bearing + axis * 0.147,
        axis, 0.051, 0.030
    )

    for a in (PI / 4, 5 * PI / 4):
        p = bearing + axis * 0.109
        p += Vector((0, math.cos(a), math.sin(a))) * 0.171

        hexbolt(p, axis, 0.021, 0.018)

    block(
        (s * 0.587, 0.034, 2.604),
        (0.142, 0.360, 0.114),
        ARMOR, cut=0.025
    )

    for y in (-0.008, 0.335):
        hexbolt(
            (s * 0.305, y, 2.730),
            Z, 0.024, 0.017
        )


# ---------------------------------------------------------------------------
# Move_Yaw ammunition drums and feed enclosures
# ---------------------------------------------------------------------------

for s in (-1, 1):
    axis = Vector((s, 0, 0))
    drum = Vector((s * 0.702, 0.118, 2.167))

    block(
        (s * 0.780, 0.145, 2.134),
        (0.297, 0.645, 0.554),
        DARK, cut=0.080
    )

    profile(drum, axis, [
        (0.000, 0.325),
        (0.068, 0.385),
        (0.128, 0.407),
        (0.402, 0.407),
        (0.461, 0.370),
        (0.485, 0.347)
    ], OLIVE, 10, PI / 10, [
        DARK, EDGE, OLIVE, ARMOR, DARK
    ])

    for t in (0.136, 0.377):
        cylinder(
            drum + axis * t,
            axis, 0.048, 0.419,
            ARMOR, 10, PI / 10
        )

    profile(drum, axis, [
        (0.475, 0.314),
        (0.502, 0.314),
        (0.521, 0.272)
    ], ARMOR, 10, PI / 10, [DARK, EDGE])

    cylinder(
        drum + axis * 0.527,
        axis, 0.026, 0.244,
        OLIVE, 10, PI / 10
    )

    profile(drum, axis, [
        (0.530, 0.133),
        (0.560, 0.133),
        (0.580, 0.110)
    ], DARK, 8, PI / 8, [ARMOR, EDGE])

    cylinder(
        drum + axis * 0.588,
        axis, 0.028, 0.076,
        ARMOR, 6, PI / 6
    )

    for j in range(4):
        a = TAU * j / 4 + PI / 4

        offset = Vector((
            0,
            math.cos(a),
            math.sin(a)
        )) * 0.204

        hexbolt(
            drum + axis * 0.548 + offset,
            axis, 0.025, 0.023
        )

    # Axial protection ribs follow the drum flats.
    for j in (0, 2, 4, 6, 8):
        a = TAU * j / 10

        out = Vector((0, math.cos(a), math.sin(a)))
        rot = Matrix.Rotation(a, 3, 'X')

        block(
            drum + axis * 0.260 + out * 0.393,
            (0.215, 0.040, 0.068),
            ARMOR, rot=rot
        )

    block(
        (s * 0.880, 0.493, 2.377),
        (0.292, 0.231, 0.244),
        ARMOR, cut=0.046
    )

    cable([
        (s * 0.948, 0.457, 2.360),
        (s * 0.958, 0.603, 2.463),
        (s * 0.865, 0.716, 2.525),
        (s * 0.711, 0.745, 2.503),
        (s * 0.590, 0.689, 2.416),
        (s * 0.540, 0.604, 2.292)
    ], 0.037, RUBBER, 5)

    cable([
        (s * 1.000, 0.380, 1.966),
        (s * 1.001, 0.539, 1.928),
        (s * 0.901, 0.661, 1.904),
        (s * 0.703, 0.723, 1.940),
        (s * 0.591, 0.682, 2.034),
        (s * 0.549, 0.591, 2.118)
    ], 0.026, RUBBER, 5)

    rod(
        (s * 0.948, 0.450, 2.355),
        (s * 0.955, 0.528, 2.409),
        0.050, BRONZE, 6
    )

    # Rear cooling housings.
    block(
        (s * 0.379, 0.663, 2.206),
        (0.419, 0.177, 0.421),
        ARMOR, cut=0.039
    )

    panel(
        (s * 0.379, 0.756, 2.208),
        0.323, 0.307, 0.026,
        RECESS
    )

    for j in range(4):
        block(
            (s * 0.379, 0.777, 2.097 + j * 0.073),
            (0.305, 0.045, 0.026),
            DARK
        )


# ---------------------------------------------------------------------------
# Move_Yaw rear radar mast and planar array
# ---------------------------------------------------------------------------

block(
    (0, 0.463, 2.717),
    (0.565, 0.344, 0.084),
    ARMOR, cut=0.052
)

for s in (-1, 1):
    block(
        (s * 0.176, 0.473, 2.826),
        (0.085, 0.156, 0.227),
        DARK
    )

    cylinder(
        (s * 0.183, 0.472, 2.916),
        X, 0.122, 0.078,
        EDGE, 6, PI / 6
    )

    hexbolt(
        (s * 0.251, 0.472, 2.916),
        X, 0.037, 0.022
    )

# The upper edge establishes the neutral 2.2 m overall height.
panel(
    (0, 0.477, 3.0275),
    1.034, 0.345, 0.146,
    ARMOR, 0.062
)

panel(
    (0, 0.396, 3.0275),
    0.948, 0.275, 0.031,
    DARK, 0.038
)

panel(
    (0, 0.377, 3.0275),
    0.893, 0.231, 0.018,
    RADAR, 0.025
)

panel(
    (0, 0.557, 3.025),
    0.846, 0.233, 0.030,
    OLIVE, 0.032
)

for s in (-1, 1):
    block(
        (s * 0.356, 0.580, 3.023),
        (0.044, 0.048, 0.203),
        DARK
    )

cable([
    (-0.143, 0.560, 2.952),
    (-0.136, 0.639, 2.910),
    (-0.104, 0.667, 2.809),
    (-0.058, 0.644, 2.744),
    (0.000, 0.575, 2.680)
], 0.019, RUBBER, 5)


# ---------------------------------------------------------------------------
# Move_Pitch
# Horizontal trunnion, spherical mounts and rotating mantlet
# ---------------------------------------------------------------------------

A = pitch

forward = Vector((0.0, -1.0, 0.0))
gun_x = 0.433
gun_z = PITCH_PIVOT.z

# Local X rotation drives elevation.
# A positive elevation is a negative Blender X rotation.
# Intended range is -70 degrees to +15 degrees around local X.

cylinder(
    PITCH_PIVOT, X,
    1.550, 0.116,
    DARK, 8, PI / 8
)

# The rounded mantlet overlaps the recessed rear wall visually throughout
# the elevation range while the captive shaft runs into the fixed cheeks.
profile(PITCH_PIVOT, X, [
    (-0.636, 0.222),
    (-0.565, 0.261),
    (-0.219, 0.272),
    (0.219, 0.272),
    (0.565, 0.261),
    (0.636, 0.222)
], ARMOR, 12, PI / 12, [
    DARK, ARMOR, OLIVE, ARMOR, DARK
])

for s in (-1, 1):
    axis = X * s

    ball_center = Vector((
        s * gun_x,
        PITCH_PIVOT.y,
        gun_z
    ))

    ball_mount(
        ball_center,
        0.259,
        ARMOR,
        segments=10,
        latitude_steps=6
    )

    profile(PITCH_PIVOT, axis, [
        (0.607, 0.171),
        (0.646, 0.186),
        (0.681, 0.186),
        (0.700, 0.153),
        (0.739, 0.153)
    ], DARK, 8, PI / 8, [
        ARMOR, EDGE, DARK, DARK
    ])

    block(
        (s * 0.291, -0.749, 2.261),
        (0.102, 0.165, 0.328),
        DARK
    )


# ---------------------------------------------------------------------------
# Move_Pitch enlarged emissive tracking aperture
# ---------------------------------------------------------------------------

hull([
    (2.079, 0.425, 0.245, 0.041, 0, -0.790),
    (2.113, 0.536, 0.338, 0.049, 0, -0.824),
    (2.400, 0.536, 0.338, 0.049, 0, -0.824),
    (2.437, 0.448, 0.276, 0.041, 0, -0.805)
], ARMOR, [
    DARK, ARMOR, OLIVE
], (DARK, OLIVE))

panel(
    (0, -0.995, 2.260),
    0.528, 0.260, 0.060,
    DARK, 0.039
)

panel(
    (0, -1.032, 2.260),
    0.496, 0.208, 0.023,
    RECESS, 0.031
)

# The large red surface occupies approximately 318 by 111 mm at scale.
panel(
    (0, -1.049, 2.260),
    0.462, 0.162, 0.023,
    RED, 0.022
)

panel(
    (0, -1.064, 2.260),
    0.420, 0.088, 0.011,
    REDCORE, 0.014
)

block(
    (0, -0.959, 2.404),
    (0.540, 0.197, 0.047),
    ARMOR, cut=0.021
)

block(
    (0, -0.957, 2.111),
    (0.500, 0.154, 0.032),
    DARK
)


# ---------------------------------------------------------------------------
# Move_Pitch twin barrels, recoil mechanisms and recessed muzzle bores
# ---------------------------------------------------------------------------

for s in (-1, 1):
    gx = s * gun_x
    gz = gun_z

    gun_root = Vector((gx, -0.820, gz))

    # Reinforced breech emerging through the spherical mount.
    profile((gx, -0.616, gz), forward, [
        (0.000, 0.209),
        (0.095, 0.222),
        (0.167, 0.218),
        (0.216, 0.184),
        (0.244, 0.170)
    ], ARMOR, 8, PI / 8, [
        DARK, OLIVE, ARMOR, EDGE
    ])

    profile((gx, -0.792, gz), forward, [
        (0.000, 0.167),
        (0.085, 0.170),
        (0.124, 0.153)
    ], DARK, 8, PI / 8, [ARMOR, EDGE])

    # The long barrels retain ten-sided sections for their silhouette.
    profile(gun_root, forward, [
        (0.000, 0.153),
        (0.115, 0.153),
        (0.182, 0.139),
        (0.655, 0.139),
        (0.723, 0.104),
        (1.405, 0.104),
        (1.475, 0.120),
        (1.627, 0.120)
    ], GUNBAND, 10, PI / 10, [
        DARK,
        EDGE,
        ARMOR,
        DARK,
        GUNBAND,
        EDGE,
        GUNBAND
    ])

    # Exposed return pistons and longitudinal recoil guides.
    for q in (-1, 1):
        rx = gx + q * 0.121

        block(
            (rx, -1.200, gz + 0.067),
            (0.043, 0.465, 0.066),
            DARK
        )

        rod(
            (rx, -1.319, gz + 0.067),
            (rx, -1.585, gz + 0.067),
            0.021, PISTON, 5
        )

    for t, rad, length in (
        (0.225, 0.160, 0.090),
        (0.653, 0.158, 0.082)
    ):
        cylinder(
            gun_root + forward * t,
            forward, length, rad,
            DARK, 8, PI / 8
        )

    cylinder(
        gun_root + forward * 0.702,
        forward, 0.029, 0.141,
        EDGE, 8, PI / 8
    )

    # Annular muzzle lip with an actual blind bore.
    profile(gun_root, forward, [
        (1.578, 0.111),
        (1.616, 0.147),
        (1.744, 0.147),
        (1.800, 0.127),
        (1.800, 0.074),
        (1.766, 0.066),
        (1.650, 0.066)
    ], DARK, 10, PI / 10, [
        EDGE,
        ARMOR,
        DARK,
        EDGE,
        RECESS,
        RECESS
    ], (DARK, RECESS))

    for q in (-1, 1):
        block(
            (gx + q * 0.141, -2.500, gz),
            (0.027, 0.108, 0.092),
            DARK
        )

    for q in (-1, 1):
        hexbolt(
            (gx + q * 0.116, -0.807, gz + 0.145),
            forward, 0.022, 0.025
        )


# ---------------------------------------------------------------------------
# Geometry budget before committing the meshes
# ---------------------------------------------------------------------------

construction_triangles = (
    base.triangle_count() +
    yaw.triangle_count() +
    pitch.triangle_count()
)

assert construction_triangles <= 8000, (
    'Construction triangle budget exceeded: %d'
    % construction_triangles
)


# ---------------------------------------------------------------------------
# Final assembly
# ---------------------------------------------------------------------------

body_obj = base.finish(
    'SentryTurret',
    (0.0, 0.0, 0.0)
)

yaw_obj = yaw.finish(
    'Move_Yaw',
    YAW_PIVOT,
    parent=body_obj,
    parent_origin=(0.0, 0.0, 0.0)
)

pitch_obj = pitch.finish(
    'Move_Pitch',
    PITCH_PIVOT,
    parent=yaw_obj,
    parent_origin=YAW_PIVOT
)

bpy.context.scene.unit_settings.system = 'METRIC'
bpy.context.scene.unit_settings.scale_length = 1.0

bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Geometry and hierarchy validation
# ---------------------------------------------------------------------------

objects = (body_obj, yaw_obj, pitch_obj)
total_triangles = 0

for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()

    total_triangles += len(mesh.loop_triangles)

    check = bmesh.new()
    check.from_mesh(mesh)
    check.normal_update()

    assert all(e.is_manifold for e in check.edges), (
        'Open or non-manifold component in ' + obj.name
    )

    assert all(e.is_contiguous for e in check.edges), (
        'Inconsistent winding in ' + obj.name
    )

    assert all(f.calc_area() > 1.0e-12 for f in check.faces), (
        'Degenerate face in ' + obj.name
    )

    check.free()

    assert all(
        0 <= p.material_index < len(materials)
        for p in mesh.polygons
    ), 'Invalid material assignment in ' + obj.name

    assert len(mesh.uv_layers) == 0, (
        'Unexpected UV layer in ' + obj.name
    )

    assert len(obj.modifiers) == 0, (
        'Unexpected modifier in ' + obj.name
    )

    assert all(
        abs(a) < 1.0e-8
        for a in obj.rotation_euler
    ), 'Nonzero rest rotation in ' + obj.name

    assert all(
        abs(a - 1.0) < 1.0e-8
        for a in obj.scale
    ), 'Unapplied scale in ' + obj.name

assert total_triangles == construction_triangles, (
    'Unexpected triangulation count'
)

assert total_triangles <= 8000, (
    'Triangle budget exceeded: %d' % total_triangles
)

assert yaw_obj.parent == body_obj
assert pitch_obj.parent == yaw_obj

assert (
    yaw_obj.matrix_world.translation -
    YAW_PIVOT * SCALE
).length < 1.0e-5

assert (
    pitch_obj.matrix_world.translation -
    PITCH_PIVOT * SCALE
).length < 1.0e-5

base_bottom = min(
    v.co.z for v in body_obj.data.vertices
)

neutral_top = max(
    (obj.matrix_world @ v.co).z
    for obj in objects
    for v in obj.data.vertices
)

assert abs(base_bottom) < 1.0e-5
assert abs(neutral_top - 2.2) < 1.0e-5

base_x = [v.co.x for v in body_obj.data.vertices]
base_y = [v.co.y for v in body_obj.data.vertices]

assert abs(max(base_x) + min(base_x)) < 1.0e-5
assert abs(max(base_y) + min(base_y)) < 1.0e-5

assert abs(
    max(base_x) - min(base_x) - 2.4 * SCALE
) < 1.0e-5

assert abs(
    max(base_y) - min(base_y) - 2.4 * SCALE
) < 1.0e-5

# Validate the elevation convention without changing rest transforms.
for elevation in (-15.0, 70.0):
    rotation = Matrix.Rotation(
        math.radians(-elevation), 3, 'X'
    )

    direction = rotation @ forward

    assert abs(
        direction.z - math.sin(math.radians(elevation))
    ) < 1.0e-5

    assert direction.y < 0.0
    assert abs(direction.x) < 1.0e-6
