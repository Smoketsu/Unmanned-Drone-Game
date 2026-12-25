import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

random.seed(2091)
rng = random.Random(2091)
PI = math.pi
LIMIT = 4900

vertices = []
polygons = []
material_indices = []
materials = []
triangles = 0


# --------------------------------------------------------------------
# Weathered, opaque, single-Principled materials
# --------------------------------------------------------------------

def rgba(c):
    return tuple(c) + (1.0,)


def surface(name, color, rough=0.85, metal=0.0, wear=0.8,
            rust=0.0, emission=None, corrugated=False, scorch=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = rgba(color)
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    def connect(source, target):
        links.new(source, target)

    def multiply_color(c, f):
        return tuple(min(1.0, v * f) for v in c)

    def mix(a, b, factor, x, y, mode='MIX'):
        n = node("ShaderNodeMixRGB", x, y)
        n.blend_type = mode
        for index, value in ((0, factor), (1, a), (2, b)):
            if isinstance(value, (int, float)):
                n.inputs[index].default_value = value
            elif isinstance(value, tuple):
                n.inputs[index].default_value = rgba(value)
            else:
                connect(value, n.inputs[index])
        return n.outputs[0]

    def noise(vector, scale, detail, x, y):
        n = node("ShaderNodeTexNoise", x, y)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.73
        connect(vector, n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(source, stops, x, y):
        n = node("ShaderNodeValToRGB", x, y)
        cr = n.color_ramp
        cr.interpolation = 'EASE'
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = rgba(stops[0][1])
        cr.elements[1].position = stops[-1][0]
        cr.elements[1].color = rgba(stops[-1][1])
        for pos, col in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = rgba(col)
        connect(source, n.inputs[0])
        return n.outputs["Color"]

    def math_node(operation, a, b, x, y):
        n = node("ShaderNodeMath", x, y)
        n.operation = operation
        for i, value in enumerate((a, b)):
            if isinstance(value, (float, int)):
                n.inputs[i].default_value = value
            else:
                connect(value, n.inputs[i])
        return n.outputs[0]

    out = node("ShaderNodeOutputMaterial", 1450, 100)
    bsdf = node("ShaderNodeBsdfPrincipled", 1180, 100)
    connect(bsdf.outputs[0], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = rgba(color)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Emission Strength"].default_value = 0.0

    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = rgba(emission)
        bsdf.inputs["Emission Strength"].default_value = 1.0

    if wear > 0.0:
        coords = node("ShaderNodeTexCoord", -1650, 80)
        co = coords.outputs["Object"]

        clouds = noise(co, 0.57, 5.0, -1420, 550)
        grain = noise(co, 28.0, 3.0, -1420, -500)
        flakes = noise(co, 7.4, 5.0, -1420, -190)

        base = ramp(clouds, [
            (0.22, multiply_color(color, 1.0 - 0.77 * wear)),
            (0.42, multiply_color(color, 0.76)),
            (0.61, multiply_color(color, 1.12)),
            (0.79, multiply_color(color, 1.33))
        ], -1160, 550)

        stretch = node("ShaderNodeVectorMath", -1420, 130)
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (4.8, 4.8, 0.32)
        connect(co, stretch.inputs[0])
        streak_noise = noise(stretch.outputs[0], 1.20, 5.0, -1190, 120)

        streaks = ramp(streak_noise, [
            (0.39, (0.0, 0.0, 0.0)),
            (0.55, (0.07, 0.07, 0.07)),
            (0.64, (0.48, 0.48, 0.48)),
            (0.77, (1.0, 1.0, 1.0))
        ], -950, 120)

        stain = (0.024 + rust * 0.14,
                 0.022 + rust * 0.026,
                 0.019 + rust * 0.004)
        stained = mix(base, stain, streaks, -710, 330)
        base = mix(base, stained, wear * 0.88, -480, 390)

        chips = ramp(flakes, [
            (0.57, (0.0, 0.0, 0.0)),
            (0.65, (0.035, 0.035, 0.035)),
            (0.707, (0.83, 0.83, 0.83)),
            (0.77, (1.0, 1.0, 1.0))
        ], -940, -180)

        chip_color = (0.245 + rust * 0.035,
                      0.218 - rust * 0.129,
                      0.172 - rust * 0.135)
        chipped = mix(base, chip_color, chips, -245, 300)
        base = mix(base, chipped, wear * 0.85, -30, 350)

        grain_color = ramp(grain, [
            (0.19, (0.47, 0.45, 0.42)),
            (0.82, (1.0, 1.0, 1.0))
        ], -900, -470)
        base = mix(base, grain_color, 0.38 * wear, 170, 320, 'MULTIPLY')

        if scorch:
            # Elliptical smoke and blast staining around both mouths.
            separate = node("ShaderNodeSeparateXYZ", -1150, -830)
            connect(co, separate.inputs[0])
            x = math_node('ADD', separate.outputs["X"], 0.23, -940, -790)
            z = math_node('SUBTRACT', separate.outputs["Z"], 2.18, -940, -930)
            x = math_node('MULTIPLY', x, 0.217, -750, -790)
            z = math_node('MULTIPLY', z, 0.265, -750, -930)
            xx = math_node('MULTIPLY', x, x, -560, -790)
            zz = math_node('MULTIPLY', z, z, -560, -930)
            radius = math_node('ADD', xx, zz, -370, -830)
            radius = math_node('SQRT', radius, 0.0, -175, -830)
            irregular = math_node('MULTIPLY', clouds, 0.42, -190, -660)
            radius = math_node('ADD', radius, irregular, 15, -740)
            soot = ramp(radius, [
                (0.72, (0.96, 0.96, 0.96)),
                (0.95, (0.79, 0.79, 0.79)),
                (1.10, (0.36, 0.36, 0.36)),
                (1.31, (0.0, 0.0, 0.0))
            ], 220, -670)
            base = mix(base, (0.019, 0.017, 0.015), soot, 450, 280)

        bump_source = grain

        if corrugated:
            sep = node("ShaderNodeSeparateXYZ", -700, -1120)
            connect(co, sep.inputs[0])
            phase = math_node('MULTIPLY', sep.outputs["Z"], 51.0, -500, -1120)
            wave = math_node('SINE', phase, 0.0, -300, -1120)
            wave = math_node('MULTIPLY', wave, 0.5, -100, -1120)
            wave = math_node('ADD', wave, 0.5, 100, -1120)
            ribs = ramp(wave, [
                (0.02, (0.19, 0.19, 0.19)),
                (0.17, (0.64, 0.64, 0.64)),
                (0.34, (0.94, 0.94, 0.94)),
                (0.87, (1.0, 1.0, 1.0))
            ], 315, -1080)
            base = mix(base, ribs, 0.95, 700, 220, 'MULTIPLY')
            bump_source = ribs

        connect(base, bsdf.inputs["Base Color"])

        bump = node("ShaderNodeBump", 870, -160)
        bump.inputs["Strength"].default_value = 0.52 if corrugated else 0.26
        bump.inputs["Distance"].default_value = 0.030 if corrugated else 0.018
        connect(bump_source, bump.inputs["Height"])
        connect(bump.outputs["Normal"], bsdf.inputs["Normal"])

        rough_map = ramp(grain, [
            (0.20, (max(0.0, rough - 0.16),) * 3),
            (0.82, (min(1.0, rough + 0.09),) * 3)
        ], 580, -420)
        connect(rough_map, bsdf.inputs["Roughness"])

    materials.append(mat)
    return len(materials) - 1


WALL = surface("Smoke stained apartment render", (0.337, 0.325, 0.284),
               0.90, 0.0, 0.97, 0.21, scorch=True)
CEMENT = surface("Structural concrete", (0.265, 0.251, 0.218),
                 0.94, 0.0, 0.96, 0.28, scorch=True)
SLAB = surface("Exposed slab aggregate", (0.348, 0.320, 0.271),
               0.95, 0.0, 1.0, 0.20, scorch=True)
CORE = surface("Fractured mineral core", (0.215, 0.193, 0.158),
               0.97, 0.0, 1.0, 0.31)
CHAR = surface("Carbonised masonry", (0.060, 0.053, 0.045),
               0.98, 0.0, 0.82, 0.16)
DUST = surface("Pale demolition dust", (0.335, 0.294, 0.237),
               0.96, 0.0, 0.94, 0.21)
BLACK = surface("Deep interior shadow", (0.009, 0.011, 0.013),
                0.96, 0.0, 0.20)
METAL = surface("Chipped gunmetal", (0.070, 0.084, 0.092),
                0.60, 0.72, 0.87, 0.74)
PIPE = surface("Weathered galvanised steel", (0.206, 0.219, 0.208),
               0.55, 0.71, 0.84, 0.64)
RUST = surface("Corroded reinforcing bar", (0.215, 0.075, 0.027),
               0.85, 0.53, 0.82, 0.99)
OCHRE = surface("Worn ochre enamel", (0.390, 0.192, 0.039),
                0.71, 0.38, 0.92, 0.66)
SHUTTER = surface("Steel roller shutter", (0.137, 0.155, 0.159),
                  0.69, 0.63, 0.83, 0.78, corrugated=True)
GLASS = surface("Smoked architectural glazing", (0.020, 0.037, 0.046),
                0.31, 0.36, 0.19)
AMBER = surface("Dim amber interior", (0.185, 0.075, 0.019),
                0.38, 0.10, 0.12, emission=(0.55, 0.164, 0.032))
PINK = surface("Failing magenta interior", (0.125, 0.016, 0.057),
               0.42, 0.08, 0.10, emission=(0.39, 0.016, 0.121))
CABLE = surface("Black cable sheath", (0.014, 0.017, 0.018),
                0.83, 0.04, 0.35)
ROOF = surface("Aged roof membrane", (0.072, 0.080, 0.074),
               0.96, 0.0, 0.86, 0.15)
TANK = surface("Deteriorated tank enamel", (0.149, 0.179, 0.177),
               0.61, 0.59, 0.93, 0.85)


# --------------------------------------------------------------------
# Closed-shell geometry
# --------------------------------------------------------------------

def solid(points, faces, mat, overrides=None):
    global triangles
    offset = len(vertices)
    vertices.extend(tuple(p) for p in points)
    for i, face in enumerate(faces):
        polygons.append(tuple(offset + j for j in face))
        material_indices.append(
            overrides.get(i, mat) if overrides is not None else mat)
        triangles += len(face) - 2


def rot(rx=0.0, ry=0.0, rz=0.0):
    return (Matrix.Rotation(rz, 3, 'Z') @
            Matrix.Rotation(ry, 3, 'Y') @
            Matrix.Rotation(rx, 3, 'X'))


def box(center, size, mat, rotation=None):
    x, y, z = [s * 0.5 for s in size]
    points = [
        (-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
        (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)
    ]
    c = Vector(center)
    if rotation is None:
        points = [c + Vector(p) for p in points]
    else:
        points = [c + rotation @ Vector(p) for p in points]
    solid(points, [
        (3, 2, 1, 0), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5),
        (2, 3, 7, 6), (3, 0, 4, 7)
    ], mat)


def bounds(x0, x1, y0, y1, z0, z1, mat):
    box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
        (x1 - x0, y1 - y0, z1 - z0), mat)


def prism(loop, delta, mat, edge=None, top=None):
    n = len(loop)
    d = Vector(delta)
    pp = [Vector(p) for p in loop]
    pp += [p + d for p in pp]
    ff = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    overrides = {}
    if top is not None:
        overrides[1] = top
    for i in range(n):
        j = (i + 1) % n
        ff.append((i, j, j + n, i + n))
        if edge is not None:
            overrides[i + 2] = edge
    solid(pp, ff, mat, overrides)


def profile(loop, y0, y1, mat, edge=None):
    prism([(x, y0, z) for x, z in loop], (0, y1 - y0, 0), mat, edge)


def plan(loop, z0, z1, mat, edge=None, top=None):
    prism([(x, y, z0) for x, y in loop], (0, 0, z1 - z0), mat, edge, top)


def rod(a, b, r, mat, sides=5, end_radius=None):
    a, b = Vector(a), Vector(b)
    axis = b - a
    if axis.length < 0.00001:
        return
    axis.normalize()
    reference = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(reference).normalized()
    v = axis.cross(u).normalized()
    pp = []
    for p, radius in ((a, r), (b, r if end_radius is None else end_radius)):
        for i in range(sides):
            angle = 2 * PI * i / sides
            pp.append(p + radius * (math.cos(angle) * u + math.sin(angle) * v))
    ff = [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))]
    for i in range(sides):
        j = (i + 1) % sides
        ff.append((i, j, j + sides, i + sides))
    solid(pp, ff, mat)


def tube(path, radius, mat, sides=5):
    # A continuous capped polygonal tube with shared joint rings.
    path = [Vector(p) for p in path]
    tangent = (path[1] - path[0]).normalized()
    reference = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
    u = tangent.cross(reference).normalized()
    points = []
    for i, p in enumerate(path):
        if i == 0:
            t = (path[1] - path[0]).normalized()
        elif i == len(path) - 1:
            t = (path[-1] - path[-2]).normalized()
        else:
            t = ((path[i] - path[i - 1]).normalized() +
                 (path[i + 1] - path[i]).normalized()).normalized()
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u).normalized()
        for j in range(sides):
            a = j * 2 * PI / sides
            points.append(p + radius * (u * math.cos(a) + v * math.sin(a)))
    ff = [tuple(reversed(range(sides)))]
    for i in range(len(path) - 1):
        k = i * sides
        for j in range(sides):
            h = (j + 1) % sides
            ff.append((k + j, k + h, k + sides + h, k + sides + j))
    ff.append(tuple(range(len(points) - sides, len(points))))
    solid(points, ff, mat)


def sag(a, b, drop, segments=5, radius=0.027):
    a, b = Vector(a), Vector(b)
    points = []
    for i in range(segments + 1):
        t = i / segments
        p = a.lerp(b, t)
        p.z -= 4.0 * drop * t * (1.0 - t)
        points.append(p)
    tube(points, radius, CABLE, 4)


# --------------------------------------------------------------------
# Ground floor and continuous fly-through
# Guaranteed clear portal: x -2.85 to 2.40, z 0 to 4.06.
# --------------------------------------------------------------------

# The jagged sides continue into the passage instead of forming a
# rectangular cutout through an otherwise pristine ground floor.
profile([
    (-8.94, 0), (-3.58, 0), (-3.31, 0.38),
    (-3.46, 0.91), (-3.24, 1.44), (-3.54, 1.92),
    (-3.40, 2.47), (-3.59, 2.88), (-3.27, 3.27),
    (-3.36, 3.65), (-3.03, 3.99), (-2.81, 4.19),
    (-2.40, 4.31), (-8.94, 4.31)
], -4.48, 5.83, CEMENT, CHAR)

# Restore a weathered exterior on the intact west wall.
bounds(-8.99, -8.90, -4.49, 5.84, 0.0, 4.33, CEMENT)

profile([
    (3.17, 0), (5.18, 0), (5.47, 0.77),
    (5.13, 1.36), (5.40, 1.98), (4.91, 2.48),
    (5.01, 3.01), (4.48, 3.53), (4.71, 4.31),
    (2.16, 4.31), (2.47, 4.13), (2.75, 3.97),
    (2.64, 3.72), (3.04, 3.39), (2.81, 2.91),
    (3.13, 2.21), (2.94, 1.74), (3.22, 1.27),
    (3.06, 0.58)
], -4.87, 5.73, CHAR, CORE)

# Spalled portal lips at both ends.
for y0, y1 in ((-5.13, -4.40), (5.46, 5.96)):
    profile([
        (-3.91, 0), (-3.42, 0), (-3.06, 0.32),
        (-3.24, 0.71), (-3.08, 1.17), (-3.31, 1.64),
        (-3.13, 2.08), (-3.36, 2.58), (-3.09, 2.93),
        (-3.18, 3.34), (-2.94, 3.66), (-3.06, 3.88),
        (-2.72, 4.12), (-2.21, 4.23), (-1.92, 4.42),
        (-3.91, 4.42)
    ], y0, y1, CHAR, CORE)

    profile([
        (2.93, 0), (3.49, 0), (3.49, 4.40),
        (1.74, 4.40), (2.04, 4.23), (2.48, 4.12),
        (2.57, 3.81), (2.86, 3.60), (2.68, 3.29),
        (2.96, 2.86), (2.72, 2.30), (2.96, 1.85),
        (2.79, 1.36), (3.03, 0.85)
    ], y0, y1, CHAR, CORE)

# Charred overhead beams and exposed interior conduit.
for y in (-4.17, 0.52, 5.38):
    bounds(-3.58, 3.26, y - 0.16, y + 0.16, 4.15, 4.36, CHAR)

tube([(-3.32, -4.75, 3.21), (-3.14, -4.15, 3.72),
      (-3.14, 4.84, 3.72), (-3.24, 5.43, 3.15)],
     0.083, RUST, 5)

# Recessed street arcade.
for x in (-8.70, -6.21, -3.83):
    bounds(x - 0.19, x + 0.19, -5.77, -4.38, 0, 4.30, CEMENT)
    bounds(x - 0.23, x + 0.23, -5.82, -4.36, 0, 0.44, CHAR)
    bounds(x - 0.24, x + 0.24, -5.82, -4.35, 3.74, 4.29, SLAB)

for x0, x1 in ((-8.49, -6.42), (-6.00, -4.04)):
    bounds(x0, x1, -4.58, -4.44, 0.06, 3.29, BLACK)
    bounds(x0 + 0.07, x1 - 0.07, -4.64, -4.56, 0.12, 3.19, SHUTTER)
    bounds(x0 + 0.03, x1 - 0.03, -4.70, -4.55, 0.07, 0.20, METAL)
    bounds(x0 - 0.03, x1 + 0.03, -4.80, -4.42, 3.16, 3.49, METAL)

# Unmarked, flat shop fascia for later decal placement.
bounds(-8.96, -3.58, -5.86, -5.48, 3.43, 4.23, METAL)
bounds(-8.83, -3.70, -5.895, -5.83, 3.54, 4.13, OCHRE)

bounds(3.35, 4.62, -4.99, -4.82, 0.08, 3.29, BLACK)
bounds(3.43, 4.55, -5.05, -4.96, 0.14, 3.20, SHUTTER)
bounds(3.25, 4.73, -5.14, -4.81, 3.19, 3.51, METAL)

for x in (-7.57, -5.04):
    bounds(x - 0.89, x + 0.89, 5.78, 5.90, 0.06, 3.01, BLACK)
    bounds(x - 0.81, x + 0.81, 5.87, 5.94, 0.12, 2.91, SHUTTER)


# --------------------------------------------------------------------
# Broken suspended slabs and surviving upper floors
# --------------------------------------------------------------------

floor1 = [
    (-9.0, -5.95), (-3.51, -5.95), (-3.26, -5.37),
    (-2.51, -5.12), (-1.79, -5.34), (-0.96, -5.06),
    (0.19, -5.24), (1.42, -5.08), (2.27, -5.46),
    (4.79, -5.46), (5.12, -4.83), (4.68, -3.93),
    (5.39, -2.73), (4.76, -1.81), (5.26, -0.23),
    (4.64, 0.68), (5.06, 2.01), (4.52, 2.88),
    (4.83, 4.03), (4.37, 4.77), (4.59, 5.96), (-9.0, 5.96)
]
floor2 = [
    (-9.0, -5.15), (-3.14, -5.15), (-2.53, -5.30),
    (-1.34, -5.04), (-0.30, -5.25), (1.80, -5.25),
    (2.19, -4.83), (3.48, -4.94), (3.03, -3.71),
    (3.93, -2.50), (3.14, -1.34), (3.62, -0.14),
    (2.95, 1.12), (3.46, 1.94), (2.78, 2.96),
    (3.34, 4.03), (2.60, 4.86), (2.75, 5.97), (-9.0, 5.97)
]
roof_outline = [
    (-9.0, -5.23), (0.77, -5.23), (1.50, -4.89),
    (1.19, -4.28), (2.08, -3.16), (1.54, -2.29),
    (2.15, -1.12), (1.53, -0.16), (2.03, 0.95),
    (1.39, 2.33), (1.84, 3.68), (1.10, 4.38),
    (1.35, 6.0), (-9.0, 6.0)
]

plan(floor1, 4.29, 4.53, CHAR, SLAB, CORE)
plan(floor2, 6.35, 6.58, CEMENT, SLAB, CORE)
plan(roof_outline, 8.36, 8.60, CEMENT, SLAB, ROOF)

bounds(-8.90, 1.89, -4.95, 5.73, 4.50, 6.38, WALL)
bounds(-8.90, 0.64, -4.95, 5.73, 6.55, 8.39, WALL)

# Interrupted street and rear facades at the collapsed end.
profile([
    (1.82, 4.50), (4.27, 4.50), (4.01, 4.88),
    (3.47, 5.02), (3.71, 5.35), (3.04, 5.52),
    (3.18, 5.91), (2.68, 6.38), (1.82, 6.38)
], -4.96, -4.64, CORE, CHAR)

profile([
    (1.82, 4.50), (4.04, 4.50), (3.84, 4.95),
    (3.34, 5.22), (3.57, 5.67), (2.70, 5.91),
    (2.48, 6.38), (1.82, 6.38)
], 5.39, 5.73, CEMENT, CORE)

profile([
    (0.55, 6.54), (2.48, 6.54), (2.16, 6.94),
    (2.24, 7.16), (1.59, 7.38), (1.75, 7.84),
    (1.20, 7.94), (1.04, 8.39), (0.55, 8.39)
], -4.95, -4.65, CHAR, CORE)

profile([
    (0.55, 6.54), (2.08, 6.54), (1.85, 7.15),
    (1.29, 7.37), (1.55, 7.88), (1.02, 8.39), (0.55, 8.39)
], 5.45, 5.73, CORE, CHAR)

# Severed apartment partitions.
for y, end in ((-2.33, 3.15), (1.02, 2.99), (3.86, 2.88)):
    profile([
        (1.84, 4.50), (end + 0.43, 4.50),
        (end + 0.16, 4.88), (end - 0.12, 5.25),
        (end + 0.09, 5.69), (end - 0.35, 6.38),
        (1.84, 6.38)
    ], y - 0.095, y + 0.095, CEMENT, CORE)

for y in (-1.52, 2.83):
    profile([
        (0.59, 6.54), (1.90, 6.54), (1.80, 7.04),
        (1.30, 7.38), (1.46, 7.83), (1.08, 8.39),
        (0.59, 8.39)
    ], y - 0.10, y + 0.10, WALL, CORE)

for y in (-3.62, -0.54, 2.42, 4.65):
    bounds(1.87, 1.95, y - 0.46, y + 0.46, 4.54, 6.10, BLACK)
for y in (-3.36, 0.57, 4.11):
    bounds(0.62, 0.70, y - 0.50, y + 0.50, 6.59, 8.10, BLACK)


# --------------------------------------------------------------------
# Glazing and frames
# --------------------------------------------------------------------

def window(x, y, z, width, height, direction, pane, mullion=False):
    def layer(cx, offset, depth, width, lo, hi, mat):
        box((cx, y + direction * offset, (lo + hi) * 0.5),
            (width, depth, hi - lo), mat)

    layer(x, 0.026, 0.092, width, z, z + height, BLACK)
    if pane != BLACK:
        layer(x, 0.078, 0.047, width - 0.15,
              z + 0.085, z + height - 0.095, pane)
    layer(x, 0.095, 0.219, width + 0.13,
          z - 0.075, z + 0.045, SLAB)
    if mullion:
        layer(x + width * 0.065, 0.119, 0.074, 0.052,
              z + 0.045, z + height - 0.045, METAL)


bays = [(-7.63, 1.72), (-5.40, 1.74), (-3.20, 1.60),
        (-1.06, 1.68), (1.01, 1.39)]

for level, z in enumerate((4.92, 6.96)):
    for i, (x, width) in enumerate(bays):
        if level == 1 and i == 4:
            continue
        pane = GLASS
        if (level, i) == (0, 1):
            pane = AMBER
        elif (level, i) == (1, 3):
            pane = PINK
        elif (level, i) in ((0, 3), (1, 0), (0, 4)):
            pane = BLACK
        window(x, -4.95, z, width, 1.19, -1, pane,
               mullion=(pane != BLACK))

for level, z in enumerate((4.93, 6.98)):
    for i, (x, width) in enumerate(bays):
        if level == 1 and i == 4:
            continue
        pane = AMBER if (level, i) == (1, 1) else GLASS
        if (level, i) in ((0, 0), (1, 3), (0, 4)):
            pane = BLACK
        window(x, 5.73, z, width - 0.12, 1.12, 1, pane,
               mullion=(i == 1))

for level, z in enumerate((4.91, 6.96)):
    for i, y in enumerate((-3.50, -0.91, 1.73, 4.28)):
        bounds(-8.975, -8.87, y - 0.76, y + 0.76, z, z + 1.19, BLACK)
        if (level, i) != (1, 0):
            pane = AMBER if (level, i) == (0, 2) else GLASS
            bounds(-8.998, -8.95, y - 0.68, y + 0.68,
                   z + 0.09, z + 1.09, pane)

for x in (-8.78, -6.50, -4.30, -2.13, 0.015):
    bounds(x - 0.069, x + 0.069, -5.055, -4.89, 4.51, 8.38, CEMENT)

# West wall service equipment breaks up the blank ground-floor mass.
bounds(-9.0, -8.91, -4.29, 5.56, 3.60, 4.08, METAL)
bounds(-9.0, -8.93, -2.57, 0.13, 0.60, 2.97, SHUTTER)
bounds(-9.0, -8.93, 2.13, 4.17, 1.48, 2.73, METAL)


# --------------------------------------------------------------------
# Broken balconies
# --------------------------------------------------------------------

plan([
    (-8.73, -4.91), (-8.73, -5.98), (-5.23, -5.98),
    (-4.89, -5.74), (-4.56, -5.87), (-4.30, -5.43),
    (-4.02, -5.26), (-4.11, -4.91)
], 4.48, 4.64, SLAB, CORE)

profile([
    (-8.71, 4.60), (-5.22, 4.60), (-5.41, 4.90),
    (-5.17, 5.03), (-5.68, 5.14), (-5.93, 5.42),
    (-8.71, 5.42)
], -6.0, -5.85, CEMENT, CORE)
bounds(-8.72, -8.57, -5.97, -4.91, 4.60, 5.43, CEMENT)
bounds(-8.73, -5.89, -5.998, -5.82, 5.38, 5.47, METAL)

plan([
    (-5.98, -4.91), (-5.98, -5.80), (-5.66, -5.98),
    (-2.15, -5.98), (-1.78, -5.73), (-1.44, -5.85),
    (-1.08, -5.39), (-0.74, -5.25), (-0.85, -4.91)
], 6.42, 6.61, SLAB, CORE)

profile([
    (-5.92, 6.57), (-3.54, 6.57), (-3.27, 6.79),
    (-3.59, 7.02), (-3.20, 7.25), (-3.63, 7.42),
    (-5.92, 7.42)
], -5.99, -5.84, WALL, CORE)
bounds(-5.98, -5.83, -5.89, -4.90, 6.57, 7.42, CEMENT)
bounds(-5.98, -3.50, -5.995, -5.82, 7.38, 7.48, METAL)

for x, top in ((-3.19, 7.40), (-2.43, 7.31), (-1.96, 7.08)):
    rod((x, -5.87, 6.55), (x + 0.056, -5.92, top), 0.035, RUST, 4)

tube([(-3.64, -5.91, 7.43), (-3.12, -5.93, 7.39),
      (-2.37, -5.94, 7.31), (-1.89, -5.93, 7.06)], 0.039, METAL, 4)

plan([
    (-2.33, -4.91), (-2.24, -5.68), (-1.76, -5.85),
    (-1.38, -5.60), (-0.91, -5.75), (-0.51, -5.41),
    (0.13, -5.50), (0.61, -5.09), (0.52, -4.91)
], 4.48, 4.64, CORE, CHAR)

profile([
    (-2.21, 4.61), (-1.55, 4.61), (-1.37, 4.89),
    (-1.68, 5.03), (-1.80, 5.34), (-2.21, 5.34)
], -5.71, -5.57, CHAR, CORE)


# --------------------------------------------------------------------
# Rooftop water storage, ventilation and services
# --------------------------------------------------------------------

bounds(-8.98, -8.75, -5.19, 5.98, 8.56, 8.97, CEMENT)
bounds(-8.93, -1.08, -5.21, -5.00, 8.56, 8.94, CEMENT)
bounds(-8.95, 0.74, 5.73, 5.98, 8.56, 8.88, CEMENT)

profile([
    (-1.22, 8.55), (0.97, 8.55), (0.69, 8.74),
    (0.33, 8.67), (0.03, 8.92), (-0.35, 8.77),
    (-0.56, 8.95), (-1.22, 8.95)
], -5.21, -5.00, CORE)

tx, ty = -6.14, 1.90

for y in (1.22, 2.58):
    bounds(-7.49, -4.80, y - 0.12, y + 0.12, 8.57, 8.77, METAL)

rod((tx, ty, 8.72), (tx, ty, 9.77), 1.14, TANK, 12)
rod((tx, ty, 9.75), (tx, ty, 9.94), 1.16, PIPE, 12, 0.68)
rod((tx, ty, 9.92), (tx, ty, 10.0), 0.31, METAL, 8)

for z in (8.82, 9.60):
    rod((tx, ty, z), (tx, ty, z + 0.068), 1.174, METAL, 12)

tube([(-5.18, 1.68, 8.98), (-4.68, 1.68, 8.98),
      (-4.68, 1.68, 8.69), (-4.68, 4.76, 8.69),
      (-3.05, 4.76, 8.69), (-3.05, 4.76, 8.52)],
     0.076, PIPE, 6)


def ac_unit(x, y, w, d, h):
    z = 8.60
    bounds(x - w * 0.46, x + w * 0.46,
           y - d * 0.45, y + d * 0.45, z - 0.02, z + 0.14, METAL)
    bounds(x - w * 0.5, x + w * 0.5,
           y - d * 0.5, y + d * 0.5, z + 0.09, z + h, PIPE)
    bounds(x - w * 0.43, x + w * 0.43,
           y - d * 0.5 - 0.034, y - d * 0.5 + 0.02,
           z + 0.17, z + h - 0.085, SHUTTER)
    r = min(w, d) * 0.365
    rod((x, y, z + h - 0.02), (x, y, z + h + 0.04),
        r, BLACK, 8)
    rod((x, y, z + h + 0.023), (x, y, z + h + 0.075),
        r * 0.23, METAL, 5)
    for angle in (0, PI * 0.5):
        box((x, y, z + h + 0.044), (r * 1.91, 0.046, 0.043),
            METAL, rot(rz=angle))


ac_unit(-6.87, -2.73, 1.73, 1.37, 0.78)
ac_unit(-4.68, -2.73, 1.59, 1.37, 0.72)
ac_unit(-1.60, 3.59, 1.75, 1.48, 0.86)

# Both ducts terminate in the equipment or penetrate the roof.
bounds(-3.98, -1.61, -2.97, -2.49, 8.58, 8.98, METAL)
bounds(-1.91, -1.40, -2.88, -1.33, 8.58, 8.98, PIPE)


# --------------------------------------------------------------------
# Exposed pipes, reinforcement and hanging cables
# --------------------------------------------------------------------

tube([(-6.51, -5.14, 4.22), (-6.51, -5.14, 6.19),
      (-6.34, -5.14, 6.46), (-6.34, -5.14, 8.52),
      (-6.34, -4.75, 8.66)], 0.077, PIPE, 6)

for z in (4.79, 6.04, 7.75):
    x = -6.51 if z < 6.3 else -6.34
    bounds(x - 0.115, x + 0.115, -5.235, -4.92, z, z + 0.085, METAL)

tube([(-3.95, 5.80, 0.02), (-3.95, 5.80, 3.94),
      (-3.78, 5.83, 4.38), (-3.78, 5.83, 8.67)],
     0.090, PIPE, 6)

tube([(1.53, -1.84, 8.47), (2.05, -1.84, 8.16),
      (2.05, -1.84, 6.79), (2.44, -1.84, 6.47),
      (2.44, -1.84, 5.17)], 0.065, PIPE, 5)

sag((-8.67, -5.02, 8.38), (-6.34, -5.14, 7.83), 0.53, 4, 0.025)
sag((-5.85, -5.79, 6.54), (-3.62, -5.79, 6.54), 0.72, 5, 0.028)
sag((-3.46, -5.00, 8.36), (0.76, -4.96, 7.93), 0.59, 5, 0.025)
sag((1.87, -2.33, 6.38), (2.92, 1.02, 5.73), 0.92, 5, 0.034)

tube([(0.96, -4.98, 8.45), (1.30, -5.15, 8.02),
      (1.27, -5.22, 7.45), (1.56, -5.20, 7.02)],
     0.032, CABLE, 4)

for a, b in [
    ((1.15, -4.31, 8.49), (2.18, -4.53, 8.33)),
    ((1.48, -2.31, 8.47), (2.52, -2.14, 8.55)),
    ((1.50, -0.08, 8.46), (2.65, 0.18, 8.14)),
    ((1.33, 2.30, 8.48), (2.42, 2.48, 8.62)),
    ((2.98, -3.74, 6.47), (4.08, -3.88, 6.09)),
    ((3.08, -1.37, 6.46), (4.17, -1.22, 6.23)),
    ((2.88, 1.10, 6.46), (4.00, 1.31, 6.53)),
    ((2.52, 4.82, 6.46), (3.53, 4.99, 6.20)),
    ((4.58, -3.91, 4.40), (5.60, -3.53, 4.09)),
    ((4.58, 0.68, 4.41), (5.79, 0.74, 4.30)),
    ((4.40, 2.93, 4.42), (5.54, 3.21, 4.03)),
    ((-4.58, -5.60, 4.55), (-3.70, -5.68, 4.33)),
    ((-1.30, -5.44, 6.51), (-0.57, -5.72, 6.25)),
    ((-3.20, -5.02, 3.70), (-2.91, -5.31, 3.31)),
    ((2.76, -4.98, 3.82), (2.51, -5.32, 3.50))
]:
    rod(a, b, 0.031, RUST, 4)


# --------------------------------------------------------------------
# Collapsed end
# An irregular, low-edged mound with no rectangular plinth.
# --------------------------------------------------------------------

# Each cross-section has independent ground contacts. The outer rows
# collapse almost to ground level, removing the former vertical end caps.
rows = [
    [(4.11, -5.83, 0.07), (5.23, -5.90, 0.10),
     (6.13, -5.62, 0.045), (7.13, -5.31, 0.035),
     (7.79, -4.91, 0.025)],

    [(4.13, -4.93, 2.91), (5.43, -4.80, 2.42),
     (6.41, -4.56, 1.24), (7.53, -4.10, 0.46),
     (8.43, -3.83, 0.035)],

    [(4.26, -3.46, 3.78), (5.42, -3.12, 3.32),
     (6.65, -3.03, 2.39), (7.76, -2.64, 0.96),
     (8.85, -2.85, 0.04)],

    [(4.02, -1.84, 3.61), (5.44, -1.66, 3.75),
     (6.49, -1.47, 2.17), (7.81, -1.13, 1.19),
     (8.68, -1.36, 0.035)],

    [(4.12, -0.18, 3.94), (5.20, -0.15, 3.39),
     (6.70, 0.11, 2.54), (8.10, 0.42, 0.83),
     (9.00, 0.14, 0.02)],

    [(4.28, 1.53, 3.39), (5.65, 1.32, 3.15),
     (6.56, 1.69, 1.83), (7.52, 1.80, 1.05),
     (8.63, 1.98, 0.03)],

    [(4.05, 3.02, 3.83), (5.33, 3.26, 3.02),
     (6.90, 3.12, 2.13), (7.84, 3.42, 0.68),
     (8.81, 3.20, 0.025)],

    [(4.13, 4.73, 3.12), (5.42, 4.65, 2.14),
     (6.45, 4.33, 1.40), (7.39, 4.42, 0.51),
     (8.30, 4.47, 0.03)],

    [(4.08, 5.88, 0.08), (5.27, 5.77, 0.075),
     (6.35, 5.57, 0.05), (7.18, 5.20, 0.035),
     (7.67, 5.03, 0.025)]
]

cols = 5
nr = len(rows)
points = [Vector(p) for row in rows for p in row]
ff = []
surface_triangles = []
face_mats = {}

for i in range(nr - 1):
    for j in range(cols - 1):
        a = i * cols + j
        b = a + 1
        c = a + cols + 1
        d = a + cols
        pair = ((a, b, d), (b, c, d)) if (i + j) % 2 else (
            (a, b, c), (a, c, d))
        for face in pair:
            face_mats[len(ff)] = rng.choice((CORE, CORE, CORE, DUST, CHAR))
            ff.append(face)
            surface_triangles.append(tuple(points[k].copy() for k in face))

boundary = list(range(cols))
boundary += [i * cols + cols - 1 for i in range(1, nr)]
boundary += [(nr - 1) * cols + j for j in range(cols - 2, -1, -1)]
boundary += [i * cols for i in range(nr - 2, 0, -1)]

base_index = len(points)
for idx in boundary:
    p = points[idx]
    points.append(Vector((p.x, p.y, 0.0)))

for i, idx in enumerate(boundary):
    j = (i + 1) % len(boundary)
    ff.append((idx, base_index + i, base_index + j, boundary[j]))

ff.append(tuple(reversed(range(base_index, len(points)))))
solid(points, ff, CORE, face_mats)


def height_at(x, y):
    for a, b, c in surface_triangles:
        u = b - a
        v = c - a
        dx, dy = x - a.x, y - a.y
        det = u.x * v.y - u.y * v.x
        if abs(det) < 1.0e-9:
            continue
        s = (dx * v.y - dy * v.x) / det
        t = (u.x * dy - u.y * dx) / det
        if s >= -0.00001 and t >= -0.00001 and s + t <= 1.00001:
            return a.z + s * u.z + t * v.z
    return None


def fragment(x, y, length, width, thickness, pitch, yaw, mat, roll=0.0):
    z = height_at(x, y)
    if z is None:
        return
    rotation = rot(roll, pitch, yaw)
    a, b = length * 0.5, width * 0.5
    outline = [
        (-a, -b * 0.79), (-a * 0.38, -b),
        (a * 0.63, -b * 0.94), (a, -b * 0.32),
        (a * 0.79, b * 0.28), (a * 0.91, b * 0.76),
        (a * 0.12, b), (-a, b * 0.72)
    ]
    center = Vector((x, y, z))
    loop = [center + rotation @ Vector((u, v, -thickness * 0.5))
            for u, v in outline]
    delta = rotation @ Vector((0, 0, thickness))

    # Seat the centre of each fallen plate in the underlying debris.
    all_points = loop + [p + delta for p in loop]
    if min(p.z for p in all_points) < 0.01:
        raise_by = 0.01 - min(p.z for p in all_points)
        loop = [p + Vector((0, 0, raise_by)) for p in loop]
    prism(loop, delta, mat, CORE)


fragment(5.92, -3.71, 3.12, 1.79, 0.32, 0.65, -0.24, SLAB, -0.09)
fragment(6.53, -1.62, 3.63, 1.52, 0.29, 0.73, 0.29, CEMENT, 0.13)
fragment(6.11, 0.71, 3.16, 1.68, 0.35, 0.57, -0.27, SLAB, -0.13)
fragment(6.67, 3.15, 3.17, 1.48, 0.28, 0.71, 0.21, CHAR, 0.16)
fragment(7.50, -2.41, 1.93, 1.12, 0.22, 0.62, -0.52, WALL, -0.12)
fragment(5.53, 4.38, 2.49, 1.23, 0.25, 0.57, -0.36, DUST, 0.18)

rod((4.73, -3.20, 3.54), (7.96, -3.74, 0.74), 0.115, RUST, 5)
rod((4.83, 2.56, 3.27), (7.73, 3.27, 0.84), 0.094, PIPE, 5)


# --------------------------------------------------------------------
# Scattered masonry
# --------------------------------------------------------------------

def chunk(x, y, z, sx, sy, sz, mat, on_floor=False):
    rotation = rot(rng.uniform(-0.32, 0.32),
                   rng.uniform(-0.32, 0.32),
                   rng.uniform(-PI, PI))
    center = Vector((x, y, z))
    pp = []
    for layer in range(2):
        for i in range(4):
            angle = PI * 0.5 * i + PI * 0.25
            radius = rng.uniform(0.77, 1.13)
            scale = 1.0 if layer == 0 else rng.uniform(0.56, 0.94)
            p = Vector((
                math.cos(angle) * sx * radius * scale,
                math.sin(angle) * sy * radius * scale,
                (-0.54 if layer == 0 else rng.uniform(0.47, 0.91)) * sz
            ))
            pp.append(center + rotation @ p)

    if on_floor:
        dz = z - min(p.z for p in pp)
    else:
        dz = max(0.0, -min(p.z for p in pp))
    for p in pp:
        p.z += dz

    if any(abs(p.x) > 9.0 or abs(p.y) > 6.0 for p in pp):
        return False
    if any(-2.86 < p.x < 2.41 and p.z < 4.07 for p in pp):
        return False

    solid(pp, [
        (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
        (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)
    ], mat)
    return True


# Debris at the shattered portal lips, outside the flight envelope.
for x, y, size in [
    (-3.50, -5.31, 0.40), (-3.16, -5.20, 0.23),
    (-3.34, 5.34, 0.27), (3.17, -5.23, 0.33),
    (3.55, -5.40, 0.40), (3.17, 5.18, 0.32),
    (4.69, -5.34, 0.55), (5.06, -5.41, 0.40)
]:
    if triangles + 12 <= LIMIT:
        chunk(x, y, 0, size, size * 0.77, size * 0.80,
              rng.choice((CORE, CHAR, DUST)), True)

# Broken masonry retained on exposed upper-storey ledges.
for x, y, z, size in [
    (2.54, -3.70, 4.53, 0.38), (3.43, -2.87, 4.53, 0.32),
    (2.73, 0.21, 4.53, 0.38), (3.38, 2.43, 4.53, 0.46),
    (1.44, -2.67, 6.58, 0.31), (1.93, 0.28, 6.58, 0.31),
    (1.35, 3.66, 6.58, 0.28), (0.72, -3.70, 8.60, 0.22)
]:
    if triangles + 12 <= LIMIT:
        chunk(x, y, z, size, size * 0.74, size * 0.62,
              rng.choice((CORE, DUST, CHAR)), True)

# Spend the remaining budget on the collapse, with large angular pieces
# first and smaller chips concentrated towards the foot of the mound.
for i in range(220):
    if triangles + 12 > LIMIT:
        break
    x = rng.uniform(4.65, 8.70)
    y = rng.uniform(-5.53, 5.51)
    z = height_at(x, y)
    if z is None or z < 0.045:
        continue
    if i < 20:
        s = rng.uniform(0.37, 0.71)
    elif i < 50:
        s = rng.uniform(0.21, 0.48)
    else:
        s = rng.uniform(0.105, 0.33)
    if x > 8.1:
        s *= 0.72
    chunk(x, y, z,
          s * rng.uniform(0.87, 1.43),
          s * rng.uniform(0.65, 1.10),
          s * rng.uniform(0.63, 1.22),
          rng.choice((DUST, CORE, CORE, SLAB, CHAR, CEMENT)))


# --------------------------------------------------------------------
# Final static game mesh
# --------------------------------------------------------------------

mesh = bpy.data.meshes.new("ruin_block")
mesh.from_pydata(vertices, [], polygons)
mesh.update()

for material in materials:
    mesh.materials.append(material)

for face, index in zip(mesh.polygons, material_indices):
    face.material_index = index
    face.use_smooth = False

bm = bmesh.new()
bm.from_mesh(mesh)

bmesh.ops.triangulate(
    bm,
    faces=[f for f in bm.faces if len(f.verts) > 3],
    quad_method='BEAUTY',
    ngon_method='BEAUTY'
)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

# Independently orient every disconnected closed shell.
remaining = set(bm.faces)
while remaining:
    start = remaining.pop()
    component = [start]
    pending = [start]
    while pending:
        face = pending.pop()
        for edge in face.edges:
            for adjacent in edge.link_faces:
                if adjacent in remaining:
                    remaining.remove(adjacent)
                    pending.append(adjacent)
                    component.append(adjacent)

    origin = component[0].verts[0].co.copy()
    signed_volume = 0.0
    for face in component:
        a, b, c = [v.co - origin for v in face.verts]
        signed_volume += a.dot(b.cross(c))
    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()
assert all(e.is_manifold for e in bm.edges), "Non-manifold shell"
assert len(bm.faces) <= LIMIT, "Triangle budget exceeded"

bm.to_mesh(mesh)
bm.free()
mesh.update()

obj = bpy.data.objects.new("ruin_block", mesh)
bpy.context.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= LIMIT
assert abs(min(v.co.x for v in mesh.vertices) + 9.0) < 0.0001
assert abs(max(v.co.x for v in mesh.vertices) - 9.0) < 0.0001
assert abs(min(v.co.y for v in mesh.vertices) + 6.0) < 0.0001
assert abs(max(v.co.y for v in mesh.vertices) - 6.0) < 0.0001
assert abs(min(v.co.z for v in mesh.vertices)) < 0.0001
assert abs(max(v.co.z for v in mesh.vertices) - 10.0) < 0.0001
