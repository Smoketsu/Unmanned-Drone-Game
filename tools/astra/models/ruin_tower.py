import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)

# ============================================================
# RUIN TOWER
# 14 m x 14 m x 40 m
# Local coordinates are metres. Street frontage faces -Y.
# ============================================================

materials = []


def material(name, color, metal=0.0, rough=0.8, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Emission Strength"].default_value = 0.0
    if emission is not None:
        shader.inputs["Emission Color"].default_value = (*emission, 1.0)
        shader.inputs["Emission Strength"].default_value = 1.0
    tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    materials.append(m)
    return len(materials) - 1


def shader_for(index):
    tree = materials[index].node_tree
    bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    return tree, bs


def color_ramp(tree, source, stops):
    n = tree.nodes.new("ShaderNodeValToRGB")
    r = n.color_ramp
    r.interpolation = 'EASE'
    r.elements[0].position = stops[0][0]
    r.elements[0].color = (*stops[0][1], 1.0)
    r.elements[1].position = stops[-1][0]
    r.elements[1].color = (*stops[-1][1], 1.0)
    for position, color in stops[1:-1]:
        e = r.elements.new(position)
        e.color = (*color, 1.0)
    tree.links.new(source, n.inputs[0])
    return n.outputs[0]


def gray_ramp(tree, source, stops):
    return color_ramp(tree, source, [
        (p, (v, v, v)) for p, v in stops
    ])


def mix_color(tree, a, b, factor, mode='MIX'):
    n = tree.nodes.new("ShaderNodeMixRGB")
    n.blend_type = mode
    for socket, value in (
        (n.inputs[0], factor),
        (n.inputs[1], a),
        (n.inputs[2], b)
    ):
        if isinstance(value, (float, int)):
            socket.default_value = value
        elif isinstance(value, tuple):
            socket.default_value = (*value, 1.0)
        else:
            tree.links.new(value, socket)
    return n.outputs[0]


def scalar_math(tree, operation, a, b):
    n = tree.nodes.new("ShaderNodeMath")
    n.operation = operation
    for i, value in enumerate((a, b)):
        if isinstance(value, (float, int)):
            n.inputs[i].default_value = value
        else:
            tree.links.new(value, n.inputs[i])
    return n.outputs[0]


def scale_vector(tree, vector, scale):
    n = tree.nodes.new("ShaderNodeVectorMath")
    n.operation = 'MULTIPLY'
    n.inputs[1].default_value = scale
    tree.links.new(vector, n.inputs[0])
    return n.outputs[0]


def noise(tree, vector, scale, detail=3.0, roughness=0.6):
    n = tree.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = '3D'
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    tree.links.new(vector, n.inputs["Vector"])
    return n.outputs["Fac"]


def weathered(name, base, light, dark, metal, rough,
              scale=1.4, streak=0.7, rust=0.15,
              grain_strength=0.12, soot=0.6, chips=0.0):
    idx = material(name, base, metal, rough)
    tree, bs = shader_for(idx)
    tc = tree.nodes.new("ShaderNodeTexCoord")
    coord = tc.outputs["Object"]

    broad = noise(tree, coord, 0.235, 3.5, 0.63)
    middle = noise(tree, coord, scale, 3.2, 0.59)
    fine = noise(tree, coord, 16.0, 2.5, 0.65)

    surface = color_ramp(tree, middle, [
        (0.22, dark), (0.44, base),
        (0.64, light), (0.81, base)
    ])

    smoke = gray_ramp(tree, broad, [
        (0.25, 0.12), (0.37, 0.30),
        (0.49, 0.82), (0.63, 1.0)
    ])
    surface = mix_color(tree, surface, smoke, soot, 'MULTIPLY')

    long_coord = scale_vector(tree, coord, (2.15, 2.15, 0.105))
    tracks = noise(tree, long_coord, 1.0, 3.8, 0.67)
    runoff = color_ramp(tree, tracks, [
        (0.24, (0.105, 0.095, 0.080)),
        (0.365, (0.28, 0.255, 0.215)),
        (0.445, (0.79, 0.78, 0.73)),
        (0.535, (1.0, 1.0, 1.0))
    ])
    surface = mix_color(tree, surface, runoff, streak, 'MULTIPLY')

    if rust > 0.0:
        rust_tracks = gray_ramp(tree, tracks, [
            (0.25, 1.0), (0.37, 0.74), (0.44, 0.0)
        ])
        rust_mask = scalar_math(tree, 'MULTIPLY', rust_tracks, rust)
        rust_color = color_ramp(tree, middle, [
            (0.27, (0.059, 0.026, 0.012)),
            (0.49, (0.19, 0.075, 0.028)),
            (0.70, (0.32, 0.135, 0.049))
        ])
        surface = mix_color(tree, surface, rust_color, rust_mask)

    if chips > 0.0:
        chip_mask = gray_ramp(tree, fine, [
            (0.62, 0.0), (0.70, 0.18), (0.77, 1.0)
        ])
        chip_mask = scalar_math(tree, 'MULTIPLY', chip_mask, chips)
        surface = mix_color(
            tree, surface, (0.23, 0.245, 0.24), chip_mask
        )

    dust = gray_ramp(tree, fine, [
        (0.24, 0.64), (0.43, 0.88), (0.65, 1.0)
    ])
    surface = mix_color(tree, surface, dust, 0.34, 'MULTIPLY')
    tree.links.new(surface, bs.inputs["Base Color"])

    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = grain_strength
    bump.inputs["Distance"].default_value = 0.022
    tree.links.new(fine, bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bs.inputs["Normal"])

    r = tree.nodes.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value = 0.22
    r.inputs["From Max"].default_value = 0.78
    r.inputs["To Min"].default_value = max(0.12, rough-0.10)
    r.inputs["To Max"].default_value = min(1.0, rough+0.10)
    tree.links.new(middle, r.inputs["Value"])
    tree.links.new(r.outputs["Result"], bs.inputs["Roughness"])
    return idx


concrete = weathered(
    "Cast concrete | rain washed",
    (0.275, 0.292, 0.293), (0.373, 0.382, 0.373),
    (0.145, 0.151, 0.151), 0.025, 0.88,
    1.15, 0.89, 0.105, 0.19, 0.67
)

dark_concrete = weathered(
    "Carbon stained structural concrete",
    (0.155, 0.169, 0.175), (0.235, 0.246, 0.247),
    (0.065, 0.073, 0.077), 0.035, 0.91,
    1.32, 0.90, 0.16, 0.18, 0.72
)

fracture = weathered(
    "Broken concrete and exposed aggregate",
    (0.34, 0.311, 0.264), (0.47, 0.432, 0.363),
    (0.16, 0.136, 0.105), 0.02, 0.94,
    4.0, 0.40, 0.10, 0.32, 0.54
)

char = weathered(
    "Blast blackened interior",
    (0.071, 0.067, 0.061), (0.135, 0.125, 0.106),
    (0.015, 0.017, 0.019), 0.055, 0.96,
    1.55, 0.73, 0.12, 0.24, 0.90
)

steel = weathered(
    "Structural gunmetal",
    (0.082, 0.105, 0.121), (0.155, 0.178, 0.193),
    (0.026, 0.035, 0.042), 0.74, 0.61,
    2.7, 0.60, 0.39, 0.10, 0.52, 0.33
)

steel_light = weathered(
    "Galvanized mechanical housings",
    (0.23, 0.254, 0.254), (0.342, 0.361, 0.347),
    (0.078, 0.088, 0.089), 0.65, 0.58,
    3.2, 0.58, 0.33, 0.10, 0.49, 0.33
)

oxide = weathered(
    "Corroded reinforcement",
    (0.18, 0.079, 0.032), (0.31, 0.141, 0.053),
    (0.063, 0.032, 0.018), 0.57, 0.78,
    5.6, 0.38, 0.68, 0.15, 0.38
)

ochre = weathered(
    "Chipped ochre mechanical enamel",
    (0.48, 0.225, 0.042), (0.625, 0.34, 0.079),
    (0.115, 0.078, 0.041), 0.41, 0.67,
    4.2, 0.53, 0.22, 0.11, 0.48, 0.74
)

panel = weathered(
    "Unmarked anthracite decal substrate",
    (0.105, 0.13, 0.147), (0.135, 0.157, 0.171),
    (0.071, 0.087, 0.097), 0.47, 0.65,
    0.85, 0.22, 0.025, 0.035, 0.24
)

roof = weathered(
    "Weathered roof membrane",
    (0.084, 0.097, 0.101), (0.135, 0.145, 0.146),
    (0.037, 0.044, 0.048), 0.08, 0.86,
    1.4, 0.12, 0.04, 0.095, 0.50
)

reveal = material("Deep steel window returns", (0.025, 0.035, 0.043), 0.38, 0.73)
void = material("Gutted rooms", (0.004, 0.006, 0.008), 0.02, 0.98)
glass = material("Smoked glazing", (0.015, 0.033, 0.043), 0.40, 0.30)
glass_dust = material("Dust covered glazing", (0.044, 0.063, 0.071), 0.27, 0.48)
rubber = material("Black cable sheathing", (0.012, 0.016, 0.019), 0.025, 0.80)
vent = material("Cooling fins", (0.017, 0.023, 0.028), 0.46, 0.65)
shutter = material("Armoured service shutter", (0.052, 0.068, 0.078), 0.53, 0.69)

cyan = material(
    "Dim surviving cyan rooms",
    (0.024, 0.087, 0.095), 0.15, 0.48,
    (0.045, 0.31, 0.365)
)

amber = material(
    "Dim surviving amber rooms",
    (0.115, 0.054, 0.019), 0.12, 0.50,
    (0.35, 0.133, 0.032)
)

indicator = material(
    "Cyan equipment status light",
    (0.025, 0.145, 0.17), 0.13, 0.37,
    (0.075, 0.84, 0.96)
)

# Fractured glazing with missing dark patches.
broken = material("Shattered laminated glazing", (0.019, 0.03, 0.037), 0.24, 0.48)
tree, bs = shader_for(broken)
coord = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
vor = tree.nodes.new("ShaderNodeTexVoronoi")
vor.voronoi_dimensions = '3D'
vor.feature = 'DISTANCE_TO_EDGE'
vor.inputs["Scale"].default_value = 2.25
tree.links.new(coord, vor.inputs["Vector"])

cracks = color_ramp(tree, vor.outputs["Distance"], [
    (0.001, (0.19, 0.22, 0.22)),
    (0.009, (0.049, 0.068, 0.075)),
    (0.020, (0.017, 0.030, 0.038))
])
damage = gray_ramp(tree, noise(tree, coord, 1.65, 3.0), [
    (0.38, 0.035), (0.48, 0.16), (0.53, 1.0)
])
tree.links.new(
    mix_color(tree, cracks, damage, 1.0, 'MULTIPLY'),
    bs.inputs["Base Color"]
)

# Repeating fins and shutter slats are material details.
def slatted(index, frequency, dark, light, thickness):
    tree, bs = shader_for(index)
    tc = tree.nodes.new("ShaderNodeTexCoord")
    wave = tree.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.inputs["Scale"].default_value = frequency
    wave.inputs["Distortion"].default_value = 0.018
    tree.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    slats = color_ramp(tree, wave.outputs["Fac"], [
        (0.40, dark), (0.63, dark), (0.73, light), (0.95, light)
    ])
    tree.links.new(slats, bs.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.43
    bump.inputs["Distance"].default_value = thickness
    tree.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bs.inputs["Normal"])


slatted(vent, 4.9, (0.007, 0.011, 0.014), (0.105, 0.127, 0.13), 0.017)
slatted(shutter, 1.48, (0.032, 0.043, 0.051), (0.103, 0.12, 0.128), 0.031)

# Break up illuminated surfaces with subtle dirt and light falloff.
for index, tint, glow in (
    (cyan, (0.021, 0.075, 0.087), (0.045, 0.31, 0.365)),
    (amber, (0.104, 0.046, 0.014), (0.35, 0.133, 0.032))
):
    tree, bs = shader_for(index)
    coord = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    dirt = gray_ramp(tree, noise(tree, coord, 2.3, 3.0), [
        (0.24, 0.29), (0.44, 0.74), (0.64, 1.0)
    ])
    tree.links.new(
        mix_color(tree, tint, dirt, 0.67, 'MULTIPLY'),
        bs.inputs["Base Color"]
    )
    tree.links.new(
        mix_color(tree, glow, dirt, 0.77, 'MULTIPLY'),
        bs.inputs["Emission Color"]
    )

# ============================================================
# Geometry construction
# ============================================================

bm = bmesh.new()


def solid():
    cache = {}

    def vert(p):
        key = tuple(round(float(c), 6) for c in p)
        if key not in cache:
            cache[key] = bm.verts.new(key)
        return cache[key]

    def face(points, mat):
        f = bm.faces.new([vert(p) for p in points])
        f.material_index = mat
        return f

    return face


def box(center, size, mat, top=None, bottom=None):
    x, y, z = center
    a, b, c = [s*0.5 for s in size]
    low = [
        (x-a, y-b, z-c), (x+a, y-b, z-c),
        (x+a, y+b, z-c), (x-a, y+b, z-c)
    ]
    high = [(px, py, z+c) for px, py, pz in low]
    f = solid()
    f(low[::-1], mat if bottom is None else bottom)
    f(high, mat if top is None else top)
    for i in range(4):
        j = (i+1) % 4
        f([low[i], low[j], high[j], high[i]], mat)


def prism(points, z0, z1, mat, top=None, bottom=None, edge_mats=None):
    f = solid()
    low = [(x, y, z0) for x, y in points]
    high = [(x, y, z1) for x, y in points]
    f(low[::-1], mat if bottom is None else bottom)
    f(high, mat if top is None else top)
    for i in range(len(points)):
        j = (i+1) % len(points)
        m = edge_mats.get(i, mat) if edge_mats else mat
        f([low[i], low[j], high[j], high[i]], m)


def tube(points, radius, mat, sides=6):
    path = [Vector(p) for p in points]
    rings = []
    f = solid()
    previous = None

    for i, p in enumerate(path):
        if i == 0:
            t = (path[1]-p).normalized()
        elif i == len(path)-1:
            t = (p-path[i-1]).normalized()
        else:
            t = (
                (p-path[i-1]).normalized() +
                (path[i+1]-p).normalized()
            ).normalized()

        if previous is None:
            ref = Vector((1.0, 0.0, 0.0))
            if abs(t.dot(ref)) > 0.88:
                ref = Vector((0.0, 1.0, 0.0))
            u = t.cross(ref).normalized()
        else:
            u = previous-t*previous.dot(t)
            if u.length < 0.00001:
                u = t.orthogonal()
            u.normalize()

        v = t.cross(u).normalized()
        previous = u
        ring = []
        for j in range(sides):
            angle = (2.0*j+1.0)*math.pi/sides
            q = p+radius*(math.cos(angle)*u+math.sin(angle)*v)
            ring.append(tuple(q))
        rings.append(ring)

    f(rings[0][::-1], mat)
    f(rings[-1], mat)
    for i in range(len(rings)-1):
        for j in range(sides):
            k = (j+1) % sides
            f([rings[i][j], rings[i][k],
               rings[i+1][k], rings[i+1][j]], mat)


def wall_point(side, s, d, z):
    if side == 0:
        return (s, -d, z)
    if side == 1:
        return (d, s, z)
    if side == 2:
        return (-s, d, z)
    return (-d, -s, z)


def wall_box(side, s, d, z, width, depth, height, mat, top=None):
    dims = (width, depth, height) if side % 2 == 0 else (depth, width, height)
    box(wall_point(side, s, d, z), dims, mat, top)


def wall_tube(side, points, radius, mat, sides=6):
    tube([wall_point(side, *p) for p in points], radius, mat, sides)


# ============================================================
# Integral recessed windows
# ============================================================

window_count = 0
light_count = 0

schedule = list(range(141))
random.shuffle(schedule)
lit_windows = set(schedule[:18])


def next_glazing():
    global window_count, light_count
    n = window_count
    window_count += 1
    if n in lit_windows:
        light_count += 1
        return cyan if random.random() < 0.68 else amber
    return random.choices(
        [glass, glass_dust, broken, void],
        weights=[31, 15, 32, 22], k=1
    )[0]


def facade(f, side, distance, left, right, z0, z1, windows,
           wall_mat, sill=0.88, head=0.66, depth=0.35,
           opening_materials=None):

    def point(s, z, inset=0.0):
        return wall_point(side, s, distance-inset, z)

    lo = z0+sill
    hi = z1-head
    spans = [(s-w*0.5, s+w*0.5) for s, w in windows]

    sill_line = []
    header_line = []
    for a, b in spans:
        sill_line += [point(a, lo), point(b, lo)]
        header_line += [point(a, hi), point(b, hi)]

    f([point(left, z0), point(right, z0)] + sill_line[::-1], wall_mat)
    f(header_line + [point(right, z1), point(left, z1)], wall_mat)

    a = spans[0][0]
    b = spans[-1][1]
    f([point(left, z0), point(a, lo),
       point(a, hi), point(left, z1)], wall_mat)
    f([point(b, lo), point(right, z0),
       point(right, z1), point(b, hi)], wall_mat)

    for i in range(len(spans)-1):
        a, b = spans[i][1], spans[i+1][0]
        f([point(a, lo), point(b, lo),
           point(b, hi), point(a, hi)], wall_mat)

    for n, (a, b) in enumerate(spans):
        if opening_materials and n in opening_materials:
            m = opening_materials[n]
        else:
            m = next_glazing()

        inset = depth
        if m == void:
            inset += 0.12
        if m == shutter:
            inset = 0.48

        outer = [
            point(a, lo), point(b, lo),
            point(b, hi), point(a, hi)
        ]
        inner = [
            point(a, lo, inset), point(b, lo, inset),
            point(b, hi, inset), point(a, hi, inset)
        ]

        f(inner, m)
        for i in range(4):
            j = (i+1) % 4
            lining = steel if i == 0 else reveal
            if m == void and i == 2:
                lining = char
            f([outer[i], outer[j], inner[j], inner[i]], lining)


def square_tier(half, levels, layouts, mats, sill, head, depth,
                street=False):
    f = solid()
    corners = [
        (-half, -half), (half, -half),
        (half, half), (-half, half)
    ]
    f([(x, y, levels[0]) for x, y in corners[::-1]], dark_concrete)
    f([(x, y, levels[-1]) for x, y in corners], roof)

    for floor in range(len(levels)-1):
        for side in range(4):
            if street and floor == 0 and side == 0:
                facade(
                    f, side, half, -half, half,
                    levels[floor], levels[floor+1],
                    [(-4.94, 2.05), (0.0, 5.10), (4.94, 2.05)],
                    dark_concrete, 0.12, 0.64, 0.39,
                    {1: shutter}
                )
            else:
                facade(
                    f, side, half, -half, half,
                    levels[floor], levels[floor+1],
                    layouts[side], mats[side],
                    sill, head, depth
                )


base_layout = [
    (-4.95, 2.19), (-1.65, 2.19),
    (1.65, 2.19), (4.95, 2.19)
]

square_tier(
    6.80, [0.0, 3.80, 7.60],
    [base_layout]*4,
    [dark_concrete]*4,
    1.15, 0.76, 0.39, street=True
)

middle_layouts = [
    [(-4.75, 1.83), (-2.45, 1.83), (-0.15, 1.83), (2.15, 1.83)],
    [(-2.10, 2.15), (1.10, 2.15), (4.30, 2.15)],
    [(-4.55, 2.00), (-1.52, 2.00), (1.52, 2.00), (4.55, 2.00)],
    [(-4.35, 2.05), (-1.25, 2.05), (1.85, 2.05)]
]

square_tier(
    6.20, [7.60, 11.20, 14.80, 18.40, 22.00, 25.60],
    middle_layouts,
    [concrete, concrete, dark_concrete, concrete],
    0.94, 0.68, 0.38
)

# Deep horizontal transfer beams emphasize the setbacks.
box((0, 0, 7.47), (13.93, 13.93, 0.38), steel, roof)
box((0, 0, 25.46), (12.83, 12.83, 0.38), steel, roof)

# Recessed loading access and protective steel jambs.
for s in (-2.68, 2.68):
    wall_box(0, s, 6.858, 1.68, 0.26, 0.275, 3.36, steel)
wall_box(0, 0.0, 6.865, 3.32, 5.64, 0.27, 0.30, steel)
wall_box(0, 0.0, 6.825, 3.52, 5.83, 0.29, 0.10, steel_light)

# ============================================================
# Graduated corner collapse
# ============================================================

# The fracture penetrates farther into the structure at each level.
# Upper floors lose an entire extra bay on both exposed elevations.

slab_z = [25.60, 28.80, 32.00, 35.20, 38.04]
slab_t = 0.36

profiles = [
    [
        (0.00, -5.40), (0.00, -3.20),
        (-0.27, -1.55), (1.11, -0.43),
        (3.14, -0.40), (5.40, 0.00)
    ],
    [
        (-0.42, -5.40), (-0.42, -3.28),
        (-0.65, -1.06), (0.92, 0.23),
        (3.04, 0.02), (5.40, 0.38)
    ],
    [
        (-2.40, -5.40), (-2.40, -2.80),
        (-2.55, -0.15), (-1.03, 1.67),
        (1.84, 1.89), (5.40, 2.38)
    ],
    [
        (-2.76, -5.40), (-2.76, -2.52),
        (-2.97, 0.21), (-1.67, 2.06),
        (0.90, 2.58), (5.40, 2.80)
    ]
]

for floor, cut in enumerate(profiles):
    z0 = slab_z[floor]+slab_t
    z1 = slab_z[floor+1]
    outline = [(-5.40, -5.40)] + cut + [
        (5.40, 5.40), (-5.40, 5.40)
    ]

    f = solid()
    f([(x, y, z0) for x, y in outline[::-1]], char)
    f([(x, y, z1) for x, y in outline], char)

    front = (
        [(-4.09, 1.78), (-1.64, 1.71)]
        if floor < 2 else [(-4.10, 1.79)]
    )
    right = (
        [(1.59, 1.71), (4.02, 1.79)]
        if floor < 2 else [(4.10, 1.78)]
    )

    facade(
        f, 0, 5.40, -5.40, cut[0][0], z0, z1,
        front, dark_concrete, 0.59, 0.48, 0.37
    )
    facade(
        f, 1, 5.40, cut[-1][1], 5.40, z0, z1,
        right, concrete, 0.59, 0.48, 0.37
    )
    facade(
        f, 2, 5.40, -5.40, 5.40, z0, z1,
        [(-4.0, 1.80), (-1.33, 1.80), (1.33, 1.80), (4.0, 1.80)],
        concrete, 0.59, 0.48, 0.37
    )
    facade(
        f, 3, 5.40, -5.40, 5.40, z0, z1,
        [(-3.95, 1.95), (-1.05, 1.95), (1.85, 1.95)],
        dark_concrete, 0.59, 0.48, 0.37
    )

    for i in range(len(cut)-1):
        a, b = cut[i], cut[i+1]
        m = [char, fracture, char, char, dark_concrete][i]
        f([
            (a[0], a[1], z0), (b[0], b[1], z0),
            (b[0], b[1], z1), (a[0], a[1], z1)
        ], m)

# Every exposed slab has its own non-repeating fracture boundary.
breaks = [
    [
        (2.25, -5.49), (2.48, -4.79), (3.58, -4.65),
        (3.21, -3.72), (4.30, -3.56), (4.65, -2.49),
        (5.03, -2.71), (5.49, -1.48)
    ],
    [
        (1.12, -5.49), (1.45, -4.43), (2.59, -4.14),
        (2.19, -3.42), (3.47, -2.77), (3.86, -1.80),
        (4.86, -2.08), (5.49, -0.70)
    ],
    [
        (0.16, -5.49), (0.53, -4.44), (0.05, -3.20),
        (1.71, -3.54), (1.49, -1.89), (2.74, -1.22),
        (3.58, -0.35), (5.49, -0.26)
    ],
    [
        (-1.73, -5.49), (-1.16, -4.08), (-1.57, -2.70),
        (-0.04, -2.11), (-0.33, -0.63), (1.21, 0.51),
        (3.25, 0.38), (5.49, 1.42)
    ],
    [
        (-2.23, -5.49), (-1.75, -3.62), (-1.99, -1.58),
        (-0.68, -1.24), (-0.94, 0.55), (0.86, 1.55),
        (2.65, 1.23), (5.49, 1.99)
    ]
]

for i, z in enumerate(slab_z):
    outline = [(-5.49, -5.49)] + breaks[i] + [
        (5.49, 5.49), (-5.49, 5.49)
    ]
    prism(
        outline, z, z+slab_t, dark_concrete,
        top=roof if i == 4 else char,
        bottom=char,
        edge_mats={j: fracture for j in range(1, 8)}
    )

# ============================================================
# External skeleton and decal accommodation
# ============================================================

for side in range(4):
    for s in (-6.37, 6.37):
        wall_box(side, s, 6.875, 3.78, 0.49, 0.25, 7.56, steel)

for side, positions in enumerate([
    [-5.94, -1.30, 5.94],
    [-5.94, 5.94],
    [-5.94, 0.0, 5.94],
    [-5.94, 5.94]
]):
    for s in positions:
        wall_box(
            side, s, 6.31, 16.58,
            0.32 if abs(s) < 5.0 else 0.40,
            0.38, 17.94, steel
        )

for side, positions in enumerate([
    [-5.13], [5.13], [-5.13, 5.13], [-5.13, 5.13]
]):
    for s in positions:
        wall_box(side, s, 5.50, 31.89, 0.31, 0.29, 12.56, steel)

# Two uninterrupted, flat surfaces for engine-applied decals.
for side, s, h, w, z in [
    (0, 4.53, 12.48, 2.42, 16.83),
    (1, -4.55, 10.24, 2.34, 16.42)
]:
    wall_box(side, s, 6.295, z, w, 0.24, h, panel)
    wall_box(side, s, 6.395, z+h*0.5+0.075,
             w+0.12, 0.35, 0.15, steel)
    wall_box(side, s, 6.365, z-h*0.5-0.075,
             w+0.12, 0.30, 0.15, steel)

# ============================================================
# Balconies
# ============================================================

def balcony(side, s, d, z, width, projection):
    wall_box(
        side, s, d+projection*0.5-0.045, z,
        width, projection+0.10, 0.21, steel, dark_concrete
    )
    wall_box(
        side, s, d+projection-0.070, z+0.50,
        width, 0.14, 0.91, dark_concrete, steel_light
    )
    for sign in (-1, 1):
        wall_box(
            side, s+sign*(width*0.5-0.071),
            d+projection*0.515, z+0.50,
            0.142, projection*0.97, 0.91, steel
        )


balcony(0, -3.60, 6.20, 11.26, 4.36, 0.78)
balcony(0, -3.60, 6.20, 18.46, 4.36, 0.78)
balcony(1, 2.71, 6.20, 14.86, 5.57, 0.78)
balcony(2, -2.98, 6.20, 22.06, 5.48, 0.78)
balcony(2, 2.63, 5.40, 32.10, 4.90, 1.26)
balcony(3, -2.58, 5.40, 28.90, 4.81, 1.19)

# ============================================================
# Mechanical equipment
# ============================================================

def condenser(side, s, d, z, width=1.72, housing=steel_light):
    wall_box(
        side, s, d+0.25, z,
        width, 0.59, 0.97, housing, steel
    )
    wall_box(
        side, s-0.085, d+0.553, z,
        width-0.35, 0.072, 0.71, vent
    )


condenser(1, 1.21, 6.20, 10.77)
condenser(1, 3.32, 6.20, 10.77, 1.91)
condenser(1, 3.99, 6.20, 21.58, 1.92, ochre)
condenser(3, 1.28, 6.20, 14.36, 1.84)
condenser(3, -1.37, 6.20, 21.57, 1.82)
condenser(2, -2.32, 5.40, 28.43, 1.91)
condenser(3, 1.30, 5.40, 34.84, 1.76)

# Vertical service risers, with elbows and external mounting saddles.
for i, (s, radius, m) in enumerate([
    (3.86, 0.168, steel_light),
    (4.31, 0.127, steel),
    (4.71, 0.104, oxide)
]):
    d = 6.49+0.035*i
    high_d = 5.76+0.03*i
    wall_tube(3, [
        (s, 6.10, 8.03+0.23*i),
        (s, d, 8.49+0.23*i),
        (s, d, 25.93+0.13*i),
        (s, high_d, 26.68+0.13*i),
        (s, high_d, 36.19-0.26*i),
        (s, 5.28, 36.72-0.26*i)
    ], radius, m, 6)

for z, d in [
    (9.25, 6.44), (16.52, 6.44), (23.74, 6.44),
    (27.80, 5.68), (34.65, 5.68)
]:
    wall_box(3, 4.29, d, z, 1.28, 0.55, 0.15, steel)

# A grouped cable trunk changes direction around the destroyed bays.
for i in range(3):
    s = -1.46+0.155*i
    o = 0.035*i
    wall_tube(0, [
        (s, 6.12, 7.92),
        (s, 6.61+o, 8.54),
        (s+0.035, 6.65+o, 15.45),
        (s-0.045, 6.64+o, 25.86+0.11*i),
        (s-1.22, 5.96+o, 26.80+0.11*i),
        (s-1.87, 5.78+o, 27.83),
        (s-1.87, 5.76+o, 35.71),
        (s-1.87, 5.30, 36.24+0.12*i)
    ], 0.056 if i != 1 else 0.069, rubber, 4)

for z in (9.18, 16.43, 24.87):
    wall_box(0, -1.305, 6.59, z, 0.60, 0.43, 0.15, steel_light)
for z in (28.59, 34.32):
    wall_box(0, -3.175, 5.66, z, 0.65, 0.47, 0.15, steel)

# ============================================================
# Roof plant and broken parapets
# ============================================================

# The roof remains below the highest mechanical housing.
box((-3.93, 2.39, 39.12), (2.42, 4.80, 1.49), dark_concrete, roof)
box((-3.93, 2.39, 39.91), (2.60, 4.98, 0.18), steel, steel_light)

# Louvered mechanical room.
box((-3.93, -0.035, 39.17), (1.93, 0.12, 0.82), vent)
box((-2.68, 2.36, 39.17), (0.13, 3.66, 0.84), vent)

# A second lower rooftop air handling block.
box((0.14, 3.91, 38.82), (3.44, 1.74, 0.91), steel_light, steel)
box((0.14, 3.012, 38.82), (2.96, 0.095, 0.58), vent)

# Squat exhaust cowls with raised metal caps.
for x in (-0.65, 0.92):
    tube([(x, 3.91, 39.19), (x, 3.91, 39.52)], 0.53, steel, 6)
    tube([(x, 3.91, 39.49), (x, 3.91, 39.61)], 0.62, steel_light, 6)

# Surviving parapet sections end at the blast boundary.
box((-5.35, 0.05, 38.60), (0.24, 10.70, 0.48), dark_concrete)
box((0.0, 5.35, 38.60), (10.70, 0.24, 0.48), dark_concrete)
box((-3.94, -5.35, 38.59), (2.88, 0.24, 0.46), dark_concrete)
box((5.35, 4.02, 38.58), (0.24, 2.68, 0.44), dark_concrete)

# ============================================================
# Torn reinforcement and remaining frame
# ============================================================

# Each bar is embedded into its corresponding fracture edge.
def exposed_bar(level, edge, along, length, rise, sideways, radius):
    boundary = breaks[level]
    a = Vector((*boundary[edge], 0.0))
    b = Vector((*boundary[edge+1], 0.0))
    p = a.lerp(b, along)
    tangent = (b-a).normalized()
    outward = Vector((tangent.y, -tangent.x, 0.0))
    z = slab_z[level]+slab_t*0.5
    p.z = z
    vertical = Vector((0.0, 0.0, 1.0))

    path = [
        p-outward*0.27,
        p+outward*(length*0.33),
        p+outward*(length*0.76)+tangent*(sideways*0.46)
        +vertical*(rise*0.38),
        p+outward*length+tangent*sideways+vertical*rise
    ]
    tube(path, radius, oxide, 4)


bar_specs = [
    (0, 1, 0.44, 0.89, 1.11, 0.19, 0.066),
    (0, 4, 0.52, 1.03, 0.92, -0.20, 0.057),
    (1, 0, 0.64, 0.99, -0.92, 0.32, 0.063),
    (1, 3, 0.48, 1.09, 0.98, -0.34, 0.056),
    (1, 5, 0.58, 0.94, -0.79, 0.34, 0.052),
    (2, 1, 0.37, 0.94, 1.17, -0.22, 0.063),
    (2, 2, 0.62, 1.13, -0.82, 0.36, 0.055),
    (2, 5, 0.46, 1.08, -1.04, 0.24, 0.067),
    (3, 0, 0.62, 0.96, 0.83, -0.19, 0.054),
    (3, 3, 0.44, 1.06, -1.14, 0.18, 0.063),
    (3, 5, 0.58, 1.18, 0.81, -0.33, 0.054),
    (4, 1, 0.58, 1.08, -1.02, 0.19, 0.055),
    (4, 4, 0.46, 1.08, -1.13, 0.33, 0.065)
]

for spec in bar_specs:
    exposed_bar(*spec)

# Partially buckled interior columns provide scale in the open floors.
tube([
    (0.92, -4.08, 25.72),
    (0.84, -4.00, 27.24),
    (0.96, -3.89, 28.98)
], 0.22, steel, 4)

tube([
    (4.17, -1.28, 25.74),
    (4.16, -1.30, 27.63),
    (4.03, -1.10, 28.97)
], 0.19, steel, 4)

tube([
    (0.40, -3.63, 28.93),
    (0.29, -3.42, 30.58),
    (-0.37, -3.24, 32.17)
], 0.195, steel, 4)

tube([
    (-1.75, -3.16, 32.13),
    (-1.80, -3.21, 33.85),
    (-1.97, -3.02, 35.36)
], 0.19, steel, 4)

tube([
    (-1.89, -2.06, 35.35),
    (-1.94, -2.03, 36.64),
    (-1.19, -2.37, 37.37)
], 0.18, steel, 4)

# Dangling cable anchored inside the underside of the roof slab.
tube([
    (-2.37, -1.55, 38.19),
    (-1.88, -1.96, 37.69),
    (-1.54, -2.18, 36.68),
    (-1.63, -2.12, 35.48),
    (-1.35, -2.33, 34.55),
    (-1.18, -2.50, 34.17)
], 0.065, rubber, 4)

# Small service lights sit on metal housings outside decal areas.
wall_box(0, 4.53, 6.505, 10.515, 0.54, 0.065, 0.086, indicator)
wall_box(1, -4.55, 6.505, 11.225, 0.48, 0.065, 0.086, indicator)
wall_box(0, -1.73, 6.996, 3.32, 0.53, 0.008, 0.085, indicator)

# ============================================================
# Final static mesh
# ============================================================

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

bmesh.ops.triangulate(
    bm,
    faces=[f for f in bm.faces if len(f.verts) > 3],
    quad_method='BEAUTY',
    ngon_method='EAR_CLIP'
)

bm.normal_update()
bm.faces.ensure_lookup_table()

triangle_count = len(bm.faces)

assert triangle_count <= 4900, "Triangle count: %d" % triangle_count
assert all(e.is_manifold for e in bm.edges), "Open solid detected"

mesh = bpy.data.meshes.new("ruin_tower")
for m in materials:
    mesh.materials.append(m)

bm.to_mesh(mesh)
bm.free()
mesh.update()

tower = bpy.data.objects.new("ruin_tower", mesh)
bpy.context.scene.collection.objects.link(tower)

tower.location = (0.0, 0.0, 0.0)
tower.rotation_euler = (0.0, 0.0, 0.0)
tower.scale = (1.0, 1.0, 1.0)

for poly in mesh.polygons:
    poly.use_smooth = False

tower["triangles"] = triangle_count
tower["recessed_windows"] = window_count
tower["illuminated_windows"] = light_count
