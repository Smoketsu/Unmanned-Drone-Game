import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)
rng = random.Random(2091)
V = Vector
pi = math.pi
sin = math.sin
cos = math.cos
LIMIT = 4900

# ------------------------------------------------------------
# Materials
# ------------------------------------------------------------

materials = []

def material(name, color, metallic, roughness, weather=0.0,
             kind='steel'):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True

    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    def link(a, b):
        links.new(a, b)

    def ramp(source, stops, x, y):
        n = node('ShaderNodeValToRGB', x, y)
        cr = n.color_ramp
        cr.elements.remove(cr.elements[1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*stops[0][1], 1)
        for pos, col in stops[1:]:
            e = cr.elements.new(pos)
            e.color = (*col, 1)
        link(source, n.inputs['Fac'])
        return n.outputs['Color']

    def noise(source, scale, detail, x, y):
        n = node('ShaderNodeTexNoise', x, y)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = 0.72
        link(source, n.inputs['Vector'])
        return n.outputs['Fac']

    def mix(a, b, fac, x, y, operation='MIX'):
        n = node('ShaderNodeMixRGB', x, y)
        n.blend_type = operation

        if isinstance(fac, (float, int)):
            n.inputs[0].default_value = fac
        else:
            link(fac, n.inputs[0])

        for i, value in ((1, a), (2, b)):
            if isinstance(value, tuple):
                n.inputs[i].default_value = (*value, 1)
            else:
                link(value, n.inputs[i])

        return n.outputs[0]

    def scalar(operation, a, b, x, y):
        n = node('ShaderNodeMath', x, y)
        n.operation = operation
        for i, value in enumerate((a, b)):
            if isinstance(value, (float, int)):
                n.inputs[i].default_value = value
            else:
                link(value, n.inputs[i])
        return n.outputs[0]

    def scaled(c, k):
        return tuple(min(1.0, v*k) for v in c)

    out = node('ShaderNodeOutputMaterial', 1510, 0)
    bs = node('ShaderNodeBsdfPrincipled', 1190, 0)
    link(bs.outputs['BSDF'], out.inputs['Surface'])

    bs.inputs['Base Color'].default_value = (*color, 1)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Emission Strength'].default_value = 0.0

    tc = node('ShaderNodeTexCoord', -2000, 0)
    xyz = tc.outputs['Object']

    if kind == 'coal':
        # A continuous bed of charcoal with irregular incandescent
        # fissures and cooler carbonised patches.
        large = noise(xyz, 4.2, 4.0, -1750, 500)
        small = noise(xyz, 23.0, 3.5, -1750, 190)

        distortion = node('ShaderNodeTexNoise', -1750, -180)
        distortion.inputs['Scale'].default_value = 5.5
        distortion.inputs['Detail'].default_value = 3.0
        link(xyz, distortion.inputs['Vector'])

        warp = node('ShaderNodeVectorMath', -1500, -180)
        warp.operation = 'SCALE'
        warp.inputs['Scale'].default_value = 0.085
        link(distortion.outputs['Color'], warp.inputs[0])

        add = node('ShaderNodeVectorMath', -1270, -180)
        add.operation = 'ADD'
        link(xyz, add.inputs[0])
        link(warp.outputs[0], add.inputs[1])

        cells = node('ShaderNodeTexVoronoi', -1030, -180)
        cells.voronoi_dimensions = '3D'
        cells.feature = 'DISTANCE_TO_EDGE'
        cells.inputs['Scale'].default_value = 7.5
        link(add.outputs[0], cells.inputs['Vector'])

        cracks = ramp(cells.outputs['Distance'], [
            (0.0, (1, 1, 1)),
            (0.043, (1, 1, 1)),
            (0.098, (0.45, 0.45, 0.45)),
            (0.145, (0, 0, 0)),
            (1.0, (0, 0, 0))
        ], -770, -160)

        field = mix(large, small, 0.28, -1350, 470)

        heat = ramp(field, [
            (0.21, (0, 0, 0)),
            (0.385, (0.04, 0.04, 0.04)),
            (0.465, (0.38, 0.38, 0.38)),
            (0.535, (0.85, 0.85, 0.85)),
            (0.63, (1, 1, 1)),
            (0.82, (1, 1, 1))
        ], -1040, 450)

        hot = mix(heat, cracks, 1.0, -500, 210, 'MULTIPLY')

        glow = ramp(hot, [
            (0.0, (0.0, 0.0, 0.0)),
            (0.075, (0.045, 0.0015, 0.0001)),
            (0.24, (0.34, 0.017, 0.001)),
            (0.53, (1.05, 0.085, 0.002)),
            (0.82, (2.00, 0.225, 0.005)),
            (1.0, (2.85, 0.425, 0.012))
        ], -220, 180)

        charcoal = ramp(small, [
            (0.18, (0.005, 0.004, 0.003)),
            (0.40, (0.013, 0.011, 0.009)),
            (0.57, (0.040, 0.031, 0.023)),
            (0.72, (0.110, 0.091, 0.068)),
            (0.88, (0.190, 0.165, 0.133))
        ], -510, 510)

        base = mix(charcoal, (0.39, 0.046, 0.002),
                   hot, 80, 490)

        link(base, bs.inputs['Base Color'])
        link(glow, bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = 1.0

        bump = node('ShaderNodeBump', 650, -180)
        bump.inputs['Strength'].default_value = 0.45
        bump.inputs['Distance'].default_value = 0.021
        link(cells.outputs['Distance'], bump.inputs['Height'])
        link(bump.outputs['Normal'], bs.inputs['Normal'])

    elif weather > 0:
        # Large contiguous soot fields and separate smaller patches
        # of oxidised metal, ash and crust.
        broad = noise(xyz, 1.02, 4.0, -1740, 780)
        crust = noise(xyz, 3.8, 4.5, -1740, 510)
        chips = noise(xyz, 16.5, 3.5, -1740, 205)
        grain = noise(xyz, 66.0, 3.0, -1740, -80)

        stretch = node('ShaderNodeVectorMath', -1750, -390)
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (5.6, 5.6, 0.68)
        link(xyz, stretch.inputs[0])

        streak = noise(stretch.outputs[0], 2.9, 3.5, -1500, -390)

        base = ramp(broad, [
            (0.18, scaled(color, 0.33)),
            (0.36, scaled(color, 0.58)),
            (0.51, color),
            (0.66, scaled(color, 1.52)),
            (0.83, scaled(color, 2.0))
        ], -1450, 810)

        rust_strength = weather
        if kind == 'rubber':
            rust_strength *= 0.085
        elif kind == 'ash':
            rust_strength *= 0.15
        elif kind == 'interior':
            rust_strength *= 0.34

        field = mix(broad, crust, 0.39, -1460, 525)
        field = mix(field, chips, 0.115, -1220, 525)

        rust_mask = ramp(field, [
            (0.20, (0, 0, 0)),
            (0.541, (0, 0, 0)),
            (0.564, (rust_strength*0.15,)*3),
            (0.589, (rust_strength*0.73,)*3),
            (0.627, (rust_strength,)*3),
            (0.80, (rust_strength,)*3)
        ], -975, 515)

        rust_color = ramp(crust, [
            (0.16, (0.040, 0.011, 0.003)),
            (0.34, (0.078, 0.020, 0.005)),
            (0.49, (0.155, 0.042, 0.010)),
            (0.62, (0.263, 0.087, 0.022)),
            (0.81, (0.345, 0.139, 0.045))
        ], -1160, 285)

        result = mix(base, rust_color, rust_mask, -715, 690)

        streak_mask = ramp(streak, [
            (0.25, (0, 0, 0)),
            (0.584, (0, 0, 0)),
            (0.651, (rust_strength*0.17,)*3),
            (0.718, (rust_strength*0.56,)*3),
            (0.81, (rust_strength*0.78,)*3)
        ], -1200, -360)

        result = mix(result, (0.128, 0.034, 0.008),
                     streak_mask, -490, 680)

        # Ash settles preferentially on the upward-facing plates.
        geo = node('ShaderNodeNewGeometry', -1480, -705)
        separate = node('ShaderNodeSeparateXYZ', -1230, -705)
        link(geo.outputs['Normal'], separate.inputs[0])

        upward = scalar('MAXIMUM', separate.outputs['Z'],
                        0.0, -1000, -705)
        upward = scalar('MULTIPLY', upward, 0.48, -810, -705)
        upward = scalar('ADD', upward, 0.52, -625, -705)

        ash_field = mix(crust, broad, 0.27, -1150, 45)
        ash_field = mix(ash_field, chips, 0.16, -920, 45)

        ash_amount = weather
        if kind == 'interior':
            ash_amount *= 0.28
        if kind == 'rubber':
            ash_amount *= 0.88

        ash_mask = ramp(ash_field, [
            (0.15, (ash_amount,)*3),
            (0.285, (ash_amount*0.96,)*3),
            (0.354, (ash_amount*0.79,)*3),
            (0.395, (ash_amount*0.46,)*3),
            (0.434, (ash_amount*0.055,)*3),
            (0.463, (0, 0, 0)),
            (0.9, (0, 0, 0))
        ], -690, 40)

        ash_mask = scalar('MULTIPLY', ash_mask, upward, -395, 25)

        ash_color = ramp(grain, [
            (0.19, (0.072, 0.069, 0.061)),
            (0.38, (0.146, 0.138, 0.121)),
            (0.55, (0.238, 0.225, 0.203)),
            (0.74, (0.335, 0.319, 0.290))
        ], -360, -225)

        result = mix(result, ash_color, ash_mask, -115, 560)

        grain_color = ramp(grain, [
            (0.15, (0.53, 0.51, 0.48)),
            (0.43, (0.83, 0.81, 0.78)),
            (0.61, (1.02, 1.0, 0.97)),
            (0.85, (1.27, 1.24, 1.21))
        ], -115, -235)

        result = mix(result, grain_color, 0.48,
                     180, 470, 'MULTIPLY')

        link(result, bs.inputs['Base Color'])

        rough = node('ShaderNodeMapRange', 300, 35)
        rough.inputs['From Min'].default_value = 0.2
        rough.inputs['From Max'].default_value = 0.8
        rough.inputs['To Min'].default_value = max(0.62, roughness-0.075)
        rough.inputs['To Max'].default_value = min(1.0, roughness+0.075)
        link(crust, rough.inputs['Value'])
        link(rough.outputs[0], bs.inputs['Roughness'])

        coarse = node('ShaderNodeBump', 335, -260)
        coarse.inputs['Strength'].default_value = 0.29
        coarse.inputs['Distance'].default_value = 0.013
        link(chips, coarse.inputs['Height'])

        fine = node('ShaderNodeBump', 650, -245)
        fine.inputs['Strength'].default_value = 0.25
        fine.inputs['Distance'].default_value = 0.005
        link(grain, fine.inputs['Height'])
        link(coarse.outputs['Normal'], fine.inputs['Normal'])
        link(fine.outputs['Normal'], bs.inputs['Normal'])

    materials.append(m)
    return len(materials)-1


armor = material("Matte fire-blackened armour",
                 (0.017, 0.017, 0.016), 0.23, 0.94, 1.0)
plate = material("Flaked burned armour steel",
                 (0.031, 0.030, 0.027), 0.32, 0.89, 1.0)
black = material("Thick carbon deposits",
                 (0.008, 0.0075, 0.0065), 0.10, 0.98, 0.54)
edge = material("Fractured heat-scaled steel",
                (0.103, 0.085, 0.065), 0.55, 0.79, 0.82)
rust = material("Bare orange-brown oxide",
                (0.190, 0.051, 0.012), 0.25, 0.92, 0.83)
oxide = material("Dark oxidised iron",
                 (0.069, 0.019, 0.005), 0.30, 0.91, 0.84)
rubber = material("Melted carbonised rubber",
                  (0.009, 0.008, 0.007), 0.015, 0.99, 0.89, 'rubber')
tread = material("Ash-coated tyre carcass",
                 (0.023, 0.021, 0.018), 0.015, 0.97, 1.0, 'rubber')
hub = material("Burned drive housing",
               (0.035, 0.032, 0.027), 0.41, 0.87, 0.96)
inside = material("Charred compartment",
                  (0.004, 0.0035, 0.003), 0.04, 0.99, 0.23, 'interior')
ash = material("Pale compacted fire ash",
               (0.176, 0.165, 0.146), 0.025, 0.99, 0.50, 'ash')
cable = material("Burned cable jackets",
                 (0.007, 0.007, 0.006), 0.035, 0.98, 0.30, 'rubber')
glass = material("Clouded dead sensor ceramic",
                 (0.012, 0.015, 0.015), 0.19, 0.65, 0.26, 'interior')
coal = material("Glowing charcoal fissures",
                (0.032, 0.012, 0.003), 0.0, 0.98, 0.0, 'coal')

# ------------------------------------------------------------
# Closed solid construction
# ------------------------------------------------------------

components = []
priority = 0

tilt = math.radians(6.0)
axis = V((0.60, -0.80, 0.0))
ct = cos(tilt)
st = sin(tilt)

def body(p):
    p = V(p)
    return p*ct + axis.cross(p)*st + axis*axis.dot(p)*(1.0-ct)


def solid(points, polygons, mats, transform=True):
    pts = [body(p) if transform else V(p) for p in points]
    fs = [tuple(f) for f in polygons]

    if isinstance(mats, int):
        ms = [mats]*len(fs)
    else:
        ms = list(mats)

    assert len(fs) == len(ms)
    assert all(len(f) >= 3 for f in fs)

    ref = pts[0]
    volume = 0.0

    for f in fs:
        a = pts[f[0]]-ref
        for i in range(1, len(f)-1):
            b = pts[f[i]]-ref
            c = pts[f[i+1]]-ref
            volume += a.dot(b.cross(c))

    if volume < 0.0:
        fs = [tuple(reversed(f)) for f in fs]

    cost = sum(len(f)-2 for f in fs)
    components.append((priority, cost, pts, fs, ms))


def loft(rings, mat, caps=None, transform=True):
    n = len(rings[0])
    assert all(len(r) == n for r in rings)

    pts = [p for ring in rings for p in ring]
    fs = [tuple(reversed(range(n)))]

    if caps is None:
        caps = (
            mat if isinstance(mat, int) else mat[0],
            mat if isinstance(mat, int) else mat[-1]
        )

    ms = [caps[0]]

    for j in range(len(rings)-1):
        for i in range(n):
            k = (i+1) % n
            fs.append((j*n+i, j*n+k, (j+1)*n+k, (j+1)*n+i))
            ms.append(mat if isinstance(mat, int) else mat[j])

    fs.append(tuple(range((len(rings)-1)*n, len(rings)*n)))
    ms.append(caps[1])

    solid(pts, fs, ms, transform)


def closed_frame(rings, mats, transform=True):
    n = len(rings[0])
    pts = [p for ring in rings for p in ring]
    fs = []
    ms = []

    for j in range(len(rings)):
        k = (j+1) % len(rings)
        for i in range(n):
            q = (i+1) % n
            fs.append((j*n+i, j*n+q, k*n+q, k*n+i))
            ms.append(mats[j])

    solid(pts, fs, ms, transform)


def box(center, size, mat, axes=None, transform=True):
    c = V(center)
    if axes is None:
        axes = (V((1,0,0)), V((0,1,0)), V((0,0,1)))

    a, b, d = [V(axes[i])*size[i]*0.5 for i in range(3)]

    loft([
        [c+a*x+b*y+d*z
         for x, y in ((-1,-1), (1,-1), (1,1), (-1,1))]
        for z in (-1, 1)
    ], mat, transform=transform)


def beam(a, b, w, h, mat, transform=True):
    a, b = V(a), V(b)
    t = (b-a).normalized()
    ref = V((0,0,1)) if abs(t.z) < 0.91 else V((0,1,0))
    u = t.cross(ref).normalized()
    v = t.cross(u).normalized()

    box((a+b)*0.5, (w, h, (b-a).length),
        mat, (u, v, t), transform)


def cylinder(a, b, r, mat, n=8, r2=None,
             transform=True, caps=None, phase=0.0):
    a, b = V(a), V(b)
    t = (b-a).normalized()
    ref = V((0,0,1)) if abs(t.z) < 0.9 else V((0,1,0))
    u = t.cross(ref).normalized()
    v = t.cross(u).normalized()

    if r2 is None:
        r2 = r

    rings = []
    for center, rad in ((a, r), (b, r2)):
        rings.append([
            center + rad*(u*cos(phase+2*pi*i/n) +
                          v*sin(phase+2*pi*i/n))
            for i in range(n)
        ])

    loft(rings, mat, caps, transform)


def pipe(path, radius, mat, n=4, transform=True):
    path = [V(p) for p in path]
    rings = []
    old = None

    for i, p in enumerate(path):
        t = (path[min(i+1, len(path)-1)] -
             path[max(0, i-1)]).normalized()

        if old is None:
            ref = V((0,0,1)) if abs(t.z) < 0.9 else V((0,1,0))
            u = t.cross(ref).normalized()
        else:
            u = old-t*old.dot(t)
            if u.length < 0.001:
                ref = V((1,0,0)) if abs(t.x) < 0.9 else V((0,1,0))
                u = t.cross(ref)
            u.normalize()

        v = t.cross(u).normalized()
        old = u

        rings.append([
            p+radius*(u*cos(2*pi*j/n)+v*sin(2*pi*j/n))
            for j in range(n)
        ])

    loft(rings, mat, transform=transform)


def plan(x0, x1, y0, y1, cut, z):
    return [
        (x0+cut, y0, z), (x1-cut, y0, z),
        (x1, y0+cut, z), (x1, y1-cut, z),
        (x1-cut, y1, z), (x0+cut, y1, z),
        (x0, y1-cut, z), (x0, y0+cut, z)
    ]


def slab(x0, x1, y0, y1, z0, z1, cut, mat):
    loft([plan(x0, x1, y0, y1, cut, z0),
          plan(x0, x1, y0, y1, cut, z1)], mat)


def side_panel(s, x, outline, thickness, mat,
               offsets=None, side_mat=None):
    if offsets is None:
        offsets = [0.0]*len(outline)
    if side_mat is None:
        side_mat = mat

    rings = []
    for depth in (0.0, thickness):
        rings.append([
            (s*(x+depth+offsets[i]), y, z)
            for i, (y, z) in enumerate(outline)
        ])

    loft(rings, side_mat, caps=(mat, mat))


def jagged_plate(points, delta, mat, side_mat):
    pts = [V(p) for p in points]
    loft([pts, [p+V(delta) for p in pts]],
         side_mat, caps=(mat, mat))


def folded_plate(root_a, root_b, tip_a, tip_b,
                 thickness, mat, side_mat):
    # A folded armoured sheet, closed along every edge.
    a, b, c, d = [V(p) for p in (root_a, root_b, tip_a, tip_b)]
    n = (b-a).cross(c-a).normalized()

    if n.x > 0:
        n = -n

    delta = n*thickness

    loft([[a, b, d, c],
          [a+delta, b+delta, d+delta, c+delta]],
         side_mat, caps=(mat, mat))


def rubble_bed(center, u, v, normal, outline, heights,
               depth, surface, side_mat):
    # The glowing surface is a connected, irregular relief over a
    # solid volume. Its underside is embedded in the compartment.
    c = V(center)
    u, v, normal = V(u), V(v), V(normal)
    n = len(outline)

    bottom = [c+u*x+v*y-normal*depth for x, y in outline]
    top = [c+u*x+v*y+normal*heights[i]
           for i, (x, y) in enumerate(outline)]

    points = bottom+top+[c+normal*max(heights)*0.87]
    center_index = 2*n

    fs = [tuple(reversed(range(n)))]
    ms = [side_mat]

    for i in range(n):
        k = (i+1) % n
        fs.append((i, k, n+k, n+i))
        ms.append(side_mat)
        fs.append((n+i, n+k, center_index))
        ms.append(surface)

    solid(points, fs, ms)


def shard(center, u, v, w, length, width, height, mat):
    c = V(center)
    u, v, w = V(u), V(v), V(w)

    pts = [
        c-u*length*0.56-v*width*0.42,
        c+u*length*0.47-v*width*0.48,
        c+u*length*0.54+v*width*0.28,
        c-u*length*0.40+v*width*0.51,
        c+u*length*0.07+w*height,
        c-w*height*0.85
    ]

    fs = [
        (0,1,4), (1,2,4), (2,3,4), (3,0,4),
        (1,0,5), (2,1,5), (3,2,5), (0,3,5)
    ]

    solid(pts, fs, mat)


# ------------------------------------------------------------
# Continuous hull with individual roof and flank apertures
# ------------------------------------------------------------

priority = 0

hull_pts = []
hull_faces = []
hull_mats = []

def hp(p):
    hull_pts.append(V(p))
    return len(hull_pts)-1

def hf(indices, mat):
    hull_faces.append(tuple(indices))
    hull_mats.append(mat)


stations = [
    (-3.43, 0.65, 1.015, 0.960, 1.445, 1.475, 1.300, 0.710),
    (-3.05, 0.83, 1.345, 1.055, 1.575, 1.645, 1.400, 0.470),
    (-2.34, 0.85, 1.385, 1.115, 1.795, 1.855, 1.490, 0.390),
    (-1.68, 0.83, 1.385, 1.055, 1.705, 1.856, 1.460, 0.380),
    (-1.02, 0.84, 1.377, 1.100, 1.990, 1.835, 1.550, 0.380),
    (-0.36, 0.85, 1.395, 1.115, 1.825, 1.855, 1.490, 0.390),
    ( 1.38, 0.85, 1.395, 1.115, 1.855, 1.855, 1.490, 0.390),
    ( 2.52, 0.84, 1.395, 1.115, 1.795, 1.845, 1.490, 0.390),
    ( 3.04, 0.81, 1.335, 1.095, 1.815, 1.835, 1.470, 0.430),
    ( 3.38, 0.69, 1.055, 0.905, 1.535, 1.555, 1.380, 0.630)
]

sections = []

for y, low, shoulder, roof, zl, zr, zh, bottom in stations:
    mid = min(1.035, shoulder-0.08)

    pts = [
        (-low, y, bottom),
        ( low, y, bottom),
        ( mid, y, max(bottom+0.17, 0.655)),
        ( mid, y, 1.075),
        ( shoulder, y, 1.295),
        ( shoulder-0.015, y, zh),
        ( roof, y, zr),
        (-roof, y, zl),
        (-shoulder+0.015, y, zh),
        (-shoulder, y, 1.295),
        (-mid, y, 1.075),
        (-mid, y, max(bottom+0.17, 0.655))
    ]

    sections.append([hp(p) for p in pts])

hf(tuple(reversed(sections[0])), black)
hf(sections[-1], armor)

section_mats = [
    black, oxide, black, black, armor, plate,
    armor, plate, armor, black, black, oxide
]

for j in range(len(sections)-1):
    a, b = sections[j], sections[j+1]

    for i in range(12):
        k = (i+1) % 12

        if 2 <= j <= 4 and i in (7, 8, 9, 10, 11):
            continue

        if j == 5 and i == 6:
            continue

        mat = section_mats[i]

        if j in (2, 3, 4) and i in (5, 6):
            mat = black if j == 2 else plate

        hf((a[i], a[k], b[k], b[i]), mat)


# The entire damaged side is connected to this aperture perimeter.
outer_side = [
    sections[2][0],
    sections[3][0],
    sections[4][0],
    sections[5][0],
    sections[5][11],
    sections[5][10],
    sections[5][9],
    sections[5][8],
    sections[5][7],
    sections[4][7],
    sections[3][7],
    sections[2][7],
    sections[2][8],
    sections[2][9],
    sections[2][10],
    sections[2][11]
]

# Actual torn opening approximately 1.2 m across.
# The upper lip retreats inward, exposing the cavity from above.
tear_shape = [
    (-1.815, 0.705, 1.165),
    (-1.555, 0.585, 1.230),
    (-1.265, 0.675, 1.300),
    (-1.015, 0.615, 1.215),
    (-0.860, 0.835, 1.310),
    (-0.730, 1.000, 1.325),
    (-0.820, 1.240, 1.400),
    (-0.710, 1.425, 1.345),
    (-0.915, 1.690, 1.135),
    (-1.150, 1.625, 1.060),
    (-1.425, 1.735, 0.990),
    (-1.640, 1.600, 1.025),
    (-1.880, 1.570, 1.165),
    (-1.795, 1.325, 1.350),
    (-1.990, 1.120, 1.300),
    (-1.860, 0.925, 1.245)
]

tear_outer = []
tear_inner = []
tear_deep = []

for i, (y, z, x) in enumerate(tear_shape):
    tear_outer.append(hp((-x, y, z)))

    tear_inner.append(hp((
        -x+0.093,
        -1.350+(y+1.350)*0.954,
        1.150+(z-1.150)*0.943
    )))

    tear_deep.append(hp((
        -0.385+0.027*sin(i*1.7),
        -1.350+(y+1.350)*0.91,
        1.150+(z-1.150)*0.87
    )))

for i in range(16):
    k = (i+1) % 16

    mat = (oxide if i in (0, 4, 8, 11, 14)
           else black if i in (2, 6, 9, 13)
           else armor)

    if i % 2:
        hf((outer_side[i], outer_side[k], tear_outer[i]), mat)
        hf((outer_side[k], tear_outer[k], tear_outer[i]),
           rust if i in (5, 11) else mat)
    else:
        hf((outer_side[i], outer_side[k], tear_outer[k]), mat)
        hf((outer_side[i], tear_outer[k], tear_outer[i]),
           oxide if i in (0, 8, 14) else mat)

    hf((tear_outer[i], tear_outer[k], tear_inner[k], tear_inner[i]),
       rust if i % 3 else edge)

    hf((tear_inner[i], tear_inner[k], tear_deep[k], tear_deep[i]),
       inside if i % 4 else black)

breach_back = hp((-0.295, -1.350, 1.150))

for i in range(16):
    hf((tear_deep[i], tear_deep[(i+1) % 16], breach_back), inside)


# Open roof hatch well.
roof_corners = [
    sections[5][7], sections[5][6],
    sections[6][6], sections[6][7]
]

roof_open = plan(-0.945, 0.505, -0.285, 1.145, 0.115, 1.855)
roof_loop = []

for i, (x, y, z) in enumerate(roof_open):
    z += [-0.025, 0, 0, 0, 0, 0, 0.012, -0.035][i]
    roof_loop.append(hp((x, y, z)))

for i in range(4):
    k = (i+1) % 4
    a = 2*i
    b = (a+1) % 8
    c = (a+2) % 8

    hf((roof_corners[i], roof_corners[k], roof_loop[b], roof_loop[a]),
       plate if i == 1 else black)
    hf((roof_corners[k], roof_loop[c], roof_loop[b]), armor)

roof_inner = [
    hp(p) for p in plan(-0.91, 0.47, -0.25, 1.11, 0.105, 1.755)
]
roof_floor = [
    hp(p) for p in plan(-0.91, 0.47, -0.25, 1.11, 0.105, 1.050)
]

for i in range(8):
    k = (i+1) % 8
    hf((roof_loop[i], roof_loop[k], roof_inner[k], roof_inner[i]),
       oxide if i % 3 else edge)
    hf((roof_inner[i], roof_inner[k], roof_floor[k], roof_floor[i]),
       inside)

hf(tuple(reversed(roof_floor)), inside)

solid(hull_pts, hull_faces, hull_mats)

# Structural suspension rails under the surviving hull.
beam((0.975, -3.00, 0.835),
     (0.975, 3.00, 0.835), 0.165, 0.235, black)
beam((-0.975, -0.305, 0.835),
     (-0.975, 3.00, 0.835), 0.165, 0.235, oxide)
beam((-0.966, -3.00, 0.855),
     (-0.966, -2.310, 0.855), 0.153, 0.214, black)

# ------------------------------------------------------------
# Six surviving wheel assemblies
# ------------------------------------------------------------

wheel_y = [-2.32, -0.805, 0.805, 2.32]

def road_wheel(s, station, cy):
    global priority
    priority = 0

    cx = s*1.205

    heights = {
        (1,0): 0.399,
        (1,1): 0.452,
        (1,2): 0.510,
        (1,3): 0.546,
        (-1,2): 0.383,
        (-1,3): 0.456
    }

    cz = heights[(s, station)]
    n = 12
    phase = pi/12

    radial = [rng.uniform(0.947, 1.018) for _ in range(n)]
    damage = (station*3+(1 if s < 0 else 6)) % n
    radial[damage] *= 0.82
    radial[(damage+1) % n] *= 0.91

    # A real annular tyre around a recessed drive hub.
    profile = [
        (-0.206, 0.283),
        (-0.220, 0.484),
        (-0.150, 0.612),
        ( 0.150, 0.612),
        ( 0.219, 0.487),
        ( 0.205, 0.283)
    ]

    rings = []
    lean = rng.uniform(-0.055, 0.055)
    drift = rng.uniform(-0.028, 0.028)

    for j, (off, rad) in enumerate(profile):
        ring = []

        for i in range(n):
            a = 2*pi*i/n+phase
            r = rad*(radial[i] if rad > 0.4 else 1.0)
            dy = r*cos(a)
            z = cz+r*sin(a)
            x = cx+s*off

            if rad > 0.4:
                compression = min(1.0, max(0.0, (0.205-z)/0.205))
                dy *= 1.0+0.19*compression
                dy += drift*compression

                if off > 0:
                    x += s*0.042*compression
                else:
                    x -= s*0.026*compression

                if z < 0.032:
                    z = 0.0 if j in (2, 3) else 0.017

                if i == damage:
                    x += s*(0.024 if j in (2, 3, 4) else -0.012)

            x += lean*(z-cz)
            ring.append((x, cy+dy, z))

        rings.append(ring)

    closed_frame(rings, [rubber, rubber, tread, tread, rubber, rubber],
                 False)

    rim = []
    for off, rad in [
        (-0.192, 0.302),
        ( 0.176, 0.302),
        ( 0.224, 0.249),
        ( 0.187, 0.130)
    ]:
        ring = []
        for i in range(8):
            a = 2*pi*i/8
            z = cz+rad*sin(a)
            ring.append((
                cx+s*off+lean*(z-cz),
                cy+rad*cos(a),
                z
            ))
        rim.append(ring)

    loft(rim, [hub, oxide, hub], caps=(black, hub), transform=False)

    cylinder((cx+s*0.182, cy, cz), (cx+s*0.253, cy, cz),
             0.125, oxide if station in (0, 2) else hub,
             6, 0.105, False, caps=(hub, rust))

    # Large axle and two linked suspension members visibly attach
    # every wheel to its corresponding structural rail.
    inboard = body((s*0.795, cy, 0.738))
    outboard = V((s*1.160, cy, cz))

    cylinder(inboard, outboard, 0.150, black, 6,
             0.134, False)

    a = body((s*0.905, cy-0.265, 0.950))
    b = V((s*1.133, cy-0.041, cz+0.075))

    beam(a, b, 0.145, 0.158, oxide, False)

    a = body((s*0.897, cy+0.274, 0.822))
    b = V((s*1.124, cy+0.045, cz+0.010))

    beam(a, b, 0.116, 0.130, black, False)

    # Attached pooling at the collapsed contact patch.
    priority = 1

    yy = cy+rng.uniform(-0.105, 0.065)

    lower = [
        (cx-s*0.130, yy-0.292, 0.002),
        (cx+s*0.165, yy-0.322, 0.002),
        (cx+s*0.253, yy-0.132, 0.002),
        (cx+s*0.233, yy+0.168, 0.002),
        (cx+s*0.121, yy+0.303, 0.002),
        (cx-s*0.148, yy+0.253, 0.002)
    ]

    upper = [
        (cx-s*0.115, yy-0.213, 0.071),
        (cx+s*0.145, yy-0.244, 0.088),
        (cx+s*0.215, yy-0.105, 0.068),
        (cx+s*0.191, yy+0.136, 0.083),
        (cx+s*0.103, yy+0.232, 0.066),
        (cx-s*0.097, yy+0.192, 0.102)
    ]

    loft([lower, upper], rubber, transform=False)

    for i in range(n):
        k = (i+1) % n
        p = (V(rings[2][i])+V(rings[3][i]))*0.5
        q = (V(rings[2][k])+V(rings[3][k]))*0.5

        if min(p.z, q.z) < 0.095:
            continue
        if i in (damage, (damage+1) % n):
            continue
        if (i+station) % 4 == 0:
            continue

        tangent = (q-p).normalized()
        axial = V((1,0,0))
        normal = axial.cross(tangent).normalized()
        center = (p+q)*0.5

        if normal.dot(V((0, center.y-cy, center.z-cz))) < 0:
            normal = -normal

        tangent = normal.cross(axial).normalized()
        skew = 0.17 if i % 2 else -0.17
        u = axial*cos(skew)+tangent*sin(skew)
        v = -axial*sin(skew)+tangent*cos(skew)

        priority = 3 if i % 2 == 0 else 5

        box(center+normal*0.010,
            (0.310, min(0.138, (q-p).length*0.55), 0.041),
            tread, (u, v, normal), False)

    priority = 6

    for i in range(4):
        a = i*pi/2+pi/4
        y = cy+0.176*cos(a)
        z = cz+0.176*sin(a)

        cylinder((cx+s*0.202, y, z),
                 (cx+s*0.235, y, z),
                 0.026, edge if i % 2 else rust, 4, transform=False)

    priority = 0


for s in (-1, 1):
    for station, cy in enumerate(wheel_y):
        if s == -1 and station in (0, 1):
            continue
        road_wheel(s, station, cy)

# ------------------------------------------------------------
# Destroyed front-left bogies and exposed axle ends
# ------------------------------------------------------------

priority = 0

for i in (0, 1):
    y = wheel_y[i]
    z = 0.222 if i == 0 else 0.296
    center = V((-1.155, y, z))

    inboard = body((-0.665, y, 0.545))
    cylinder(inboard, (-1.176, y, z),
             0.148, oxide, 7, transform=False)

    cylinder((-1.148, y, z), (-1.251, y, z),
             0.216, rust, 8, transform=False,
             caps=(oxide, oxide), phase=pi/8)

    cylinder((-1.224, y, z), (-1.320, y, z),
             0.111, edge, 6, 0.084, False, caps=(rust, black))

    for direction in (-1, 1):
        a = body((-0.725, y+direction*0.335, 0.638))
        b = center+V((0.078, direction*0.061, 0.029))
        beam(a, b, 0.103, 0.122, oxide, False)

    upper = body((-0.893, y+0.231, 0.945 if i == 0 else 0.725))
    joint = center+V((0.034, -0.079, 0.035))
    mid = upper.lerp(joint, 0.535)

    cylinder(upper, mid, 0.075, black, 6, transform=False)
    cylinder(mid, joint, 0.043, edge, 5, transform=False)

    priority = 3

    for j in range(5):
        a = j*2*pi/5+0.13
        yy = y+0.157*cos(a)
        zz = z+0.157*sin(a)

        cylinder((-1.239, yy, zz), (-1.279, yy, zz),
                 0.022, edge if j != 1 else rust, 4, transform=False)

    priority = 0

pipe([
    (-1.025, -2.875, 1.120),
    (-1.235, -2.755, 0.974),
    (-1.345, -2.570, 0.710),
    (-1.400, -2.315, 0.562),
    (-1.304, -2.145, 0.675)
], 0.031, cable, 4)

pipe([
    (-0.912, -0.510, 1.055),
    (-1.142, -0.610, 0.877),
    (-1.310, -0.718, 0.678),
    (-1.345, -0.917, 0.485),
    (-1.220, -1.120, 0.525)
], 0.025, oxide, 4)

# ------------------------------------------------------------
# Outward-folded blast petals
# ------------------------------------------------------------

priority = 0

# Each torn piece begins inside the surrounding hull skin.
# Its free end peels away from the aperture.
folded_plate(
    (-1.320, -2.255, 1.310),
    (-1.300, -2.155, 1.505),
    (-1.545, -2.120, 1.177),
    (-1.565, -1.975, 1.488),
    0.038, oxide, rust
)

folded_plate(
    (-1.140, -1.950, 1.552),
    (-1.070, -1.730, 1.657),
    (-1.400, -2.050, 1.733),
    (-1.392, -1.785, 1.843),
    0.034, black, edge
)

folded_plate(
    (-1.055, -1.548, 1.691),
    (-1.055, -1.330, 1.752),
    (-1.245, -1.623, 1.910),
    (-1.315, -1.360, 2.042),
    0.035, oxide, rust
)

folded_plate(
    (-1.075, -1.137, 1.660),
    (-1.120, -0.918, 1.690),
    (-1.244, -1.145, 1.966),
    (-1.370, -0.820, 1.874),
    0.037, black, edge
)

folded_plate(
    (-1.270, -0.671, 1.432),
    (-1.276, -0.614, 1.205),
    (-1.530, -0.522, 1.501),
    (-1.552, -0.430, 1.153),
    0.035, rust, oxide
)

folded_plate(
    (-1.085, -0.717, 0.951),
    (-1.061, -0.850, 0.781),
    (-1.360, -0.528, 0.842),
    (-1.405, -0.761, 0.548),
    0.037, plate, rust
)

folded_plate(
    (-1.050, -1.140, 0.609),
    (-1.050, -1.380, 0.621),
    (-1.303, -1.043, 0.417),
    (-1.350, -1.335, 0.383),
    0.037, oxide, edge
)

folded_plate(
    (-1.025, -1.675, 0.601),
    (-1.055, -1.850, 0.737),
    (-1.290, -1.750, 0.398),
    (-1.360, -1.982, 0.520),
    0.036, black, rust
)

# ------------------------------------------------------------
# Deep side compartment, charred machinery and glowing coal
# ------------------------------------------------------------

priority = 0

box((-0.545, -1.372, 0.879),
    (0.315, 0.840, 0.247), black)

box((-0.501, -1.326, 1.275),
    (0.228, 0.735, 0.310), oxide)

# Continuous support volume reaches back into the hull.
box((-0.760, -1.352, 0.791),
    (0.660, 0.862, 0.226), inside)

rubble_bed(
    (-0.988, -1.356, 1.067),
    (0,1,0), (0,0,1), (-1,0,0),
    [
        (-0.401, -0.203),
        (-0.233, -0.287),
        ( 0.013, -0.279),
        ( 0.252, -0.207),
        ( 0.384, -0.071),
        ( 0.341,  0.102),
        ( 0.181,  0.187),
        (-0.036,  0.145),
        (-0.211,  0.223),
        (-0.371,  0.108)
    ],
    [0.042, 0.088, 0.053, 0.119, 0.037,
     0.058, 0.033, 0.064, 0.071, 0.045],
    0.494, coal, black
)

# A second upward-facing coal bed is visible through the breach
# from the elevated angles encountered by a drone.
rubble_bed(
    (-0.893, -1.355, 0.891),
    (1,0,0), (0,1,0), (0,0,1),
    [
        (-0.252, -0.283),
        (-0.117, -0.385),
        ( 0.235, -0.325),
        ( 0.332, -0.127),
        ( 0.290,  0.261),
        ( 0.060,  0.391),
        (-0.165,  0.310),
        (-0.247,  0.093)
    ],
    [0.026, 0.056, 0.070, 0.113,
     0.064, 0.082, 0.048, 0.073],
    0.167, coal, black
)

beam((-0.747, -1.813, 1.397),
     (-0.735, -1.040, 1.495), 0.085, 0.088, black)

beam((-1.032, -1.739, 0.874),
     (-1.007, -1.518, 1.350), 0.070, 0.063, oxide)

pipe([
    (-1.030, -1.811, 1.405),
    (-1.066, -1.676, 1.299),
    (-1.082, -1.622, 1.115),
    (-1.040, -1.516, 0.944),
    (-0.980, -1.398, 0.851)
], 0.026, cable, 4)

priority = 2

pipe([
    (-1.161, -0.844, 1.367),
    (-1.113, -0.973, 1.242),
    (-1.058, -1.044, 1.107),
    (-0.951, -1.017, 0.909)
], 0.023, oxide, 4)

# ------------------------------------------------------------
# Modular armour and torn skirt edges
# ------------------------------------------------------------

priority = 0

for s in (-1, 1):
    for i, y in enumerate(wheel_y):
        if s == -1 and i in (0, 1):
            continue

        left = y-0.715
        right = y+0.715

        outline = [
            (left+0.095, 1.177),
            (right-0.093, 1.202),
            (right, 1.317),
            (right-0.058, 1.550),
            (left+0.082, 1.606),
            (left, 1.409)
        ]

        offsets = [0.0]*6

        if s == -1 and i == 2:
            outline[0] = (left+0.105, 1.025)
            outline[5] = (left+0.013, 1.582)
            offsets = [0.097, 0.012, 0.0, -0.035, -0.011, 0.069]

        elif s == 1 and i == 1:
            outline[1] = (right-0.138, 1.112)
            offsets = [0.0, 0.065, 0.084, -0.033, 0.0, 0.0]

        elif i == 3:
            offsets = [0.0, 0.032, 0.046, -0.04, -0.018, 0.0]

        side_panel(s, 1.344, outline, 0.069,
                   plate if (i+int(s > 0)) % 3 == 0 else armor,
                   offsets, oxide if i == 2 else black)

        priority = 5
        for dy in (-0.49, 0.49):
            box((s*1.427, y+dy, 1.467),
                (0.044, 0.097, 0.108),
                oxide if i % 2 else hub)
        priority = 0

side_panel(-1, 1.290, [
    (-3.005, 1.083),
    (-2.686, 1.032),
    (-2.450, 1.207),
    (-2.292, 1.133),
    (-2.176, 1.359),
    (-2.307, 1.513),
    (-2.633, 1.544),
    (-2.963, 1.433)
], 0.066, black,
    [-0.058, 0.082, -0.046, 0.092,
     0.042, -0.035, -0.027, -0.080], rust)

side_panel(-1, 1.326, [
    (-0.540, 1.082),
    (-0.291, 1.002),
    (-0.075, 1.197),
    (-0.061, 1.535),
    (-0.274, 1.635),
    (-0.503, 1.487)
], 0.061, oxide,
    [0.054, 0.048, 0.035, -0.033, -0.054, 0.047], rust)

for s in (-1, 1):
    spans = [
        (-2.470, -1.040),
        (-0.980, 0.420),
        (0.480, 1.860),
        (1.920, 2.980)
    ]

    for i, (ya, yb) in enumerate(spans):
        if s == -1 and i < 2:
            continue

        pts = []
        for depth in (0.0, 0.048):
            pts.extend([
                (s*(1.332+depth), ya, 1.503),
                (s*(1.332+depth), yb, 1.503),
                (s*(1.125+depth), yb-0.076, 1.786),
                (s*(1.125+depth), ya+0.076, 1.786)
            ])

        if s == 1 and i == 1:
            pts[5] = (1.443, yb-0.090, 1.414)
            pts[6] = (1.244, yb-0.151, 1.722)

        loft([pts[:4], pts[4:]], black, caps=(armor, plate))

# ------------------------------------------------------------
# Crumpled glacis and dead optics
# ------------------------------------------------------------

priority = 0

jagged_plate([
    (0.018, -3.391, 1.478),
    (0.914, -3.391, 1.478),
    (0.998, -3.015, 1.652),
    (0.948, -2.408, 1.845),
    (0.018, -2.408, 1.828)
], (0, -0.015, 0.033), armor, black)

jagged_plate([
    (-0.939, -3.391, 1.446),
    (-0.093, -3.385, 1.451),
    (-0.371, -2.990, 1.718),
    (-0.987, -2.725, 1.729)
], (0, -0.014, 0.038), plate, oxide)

jagged_plate([
    (-0.978, -2.723, 1.729),
    (-0.371, -2.990, 1.718),
    (-0.092, -3.384, 1.452),
    (-0.040, -3.373, 1.479),
    (-0.044, -2.417, 1.817),
    (-0.968, -2.417, 1.791)
], (0, -0.012, 0.031), black, rust)

beam((-1.114, -3.357, 0.887),
     (-0.322, -3.467, 1.140), 0.149, 0.191, oxide)
beam((-0.330, -3.467, 1.140),
     (1.119, -3.403, 1.170), 0.149, 0.193, black)

for s in (-1, 1):
    box((s*0.863, -3.387, 1.372),
        (0.347, 0.117, 0.153), black)

    box((s*0.863, -3.451, 1.377),
        (0.253, 0.028, 0.071), glass if s > 0 else oxide)

    box((s*0.863, -3.413, 1.458),
        (0.389, 0.135, 0.035), plate)

slab(-0.643, 0.643, -2.486, -2.081,
     1.751, 1.927, 0.074, black)

box((0.0, -2.491, 1.876),
    (1.048, 0.042, 0.079), glass)

box((-0.032, -2.464, 1.932),
    (1.225, 0.164, 0.042), armor)

priority = 5
for x in (-0.477, 0.057, 0.476):
    box((x, -2.518, 1.884), (0.037, 0.049, 0.106), hub)

# ------------------------------------------------------------
# Buckled roof and blown-open hatch
# ------------------------------------------------------------

priority = 0

outer = plan(-1.016, 0.576, -0.350, 1.212, 0.139, 1.806)
inner = plan(-0.943, 0.503, -0.283, 1.143, 0.110, 1.806)

roof_warp = [-0.043, 0.001, 0.0, 0.0,
             0.0, 0.018, 0.038, -0.037]

outer = [(x, y, z+roof_warp[i])
         for i, (x, y, z) in enumerate(outer)]
inner = [(x, y, z+roof_warp[i])
         for i, (x, y, z) in enumerate(inner)]

outer_top = [(x, y, z+0.130) for x, y, z in outer]
inner_top = [(x, y, z+0.130) for x, y, z in inner]

closed_frame([outer, outer_top, inner_top, inner],
             [black, edge, oxide, inside])

jagged_plate([
    (-1.099, -2.280, 1.773),
    (-0.665, -2.205, 1.802),
    (-0.529, -1.820, 1.782),
    (-0.714, -1.505, 1.833),
    (-0.933, -1.303, 1.925),
    (-1.120, -1.418, 1.886),
    (-1.170, -1.680, 1.690)
], (-0.009, -0.012, 0.042), plate, rust)

jagged_plate([
    (-1.089, -1.255, 1.922),
    (-0.935, -1.265, 1.953),
    (-0.702, -1.064, 1.932),
    (-0.594, -0.669, 1.864),
    (-0.754, -0.401, 1.826),
    (-1.074, -0.463, 1.802),
    (-1.182, -0.746, 1.928)
], (-0.009, 0.005, 0.039), black, oxide)

hinge = V((-0.220, 1.154, 1.929))
angle = math.radians(22.0)

lid_u = V((0.992, 0.043, -0.115)).normalized()
lid_v = V((-0.050, cos(angle), sin(angle)))
lid_v = (lid_v-lid_u*lid_u.dot(lid_v)).normalized()
lid_n = lid_u.cross(lid_v).normalized()

def lp(x, y, z):
    return hinge+lid_u*x+lid_v*y+lid_n*z

lid_outline = [
    (-0.655, -0.065),
    (0.622, -0.065),
    (0.735, 0.081),
    (0.733, 1.214),
    (0.608, 1.376),
    (0.155, 1.395),
    (-0.075, 1.314),
    (-0.285, 1.433),
    (-0.519, 1.395),
    (-0.733, 1.245),
    (-0.736, 0.109)
]

bend = [
    0.0, 0.0, 0.006, -0.058, -0.145, -0.089,
    -0.043, 0.055, 0.082, 0.069, 0.0
]

lid_rings = []

for height in (0.0, 0.086):
    lid_rings.append([
        lp(x, y, height+bend[i])
        for i, (x, y) in enumerate(lid_outline)
    ])

loft(lid_rings, oxide, caps=(black, plate))

box(lp(0.0, 0.659, 0.080),
    (1.083, 0.991, 0.056), black, (lid_u, lid_v, lid_n))

for x in (-0.478, 0.478):
    box(lp(x, 0.664, 0.123),
        (0.068, 1.061, 0.078), hub, (lid_u, lid_v, lid_n))

    cylinder(lp(x-0.145, 0.015, 0.018),
             lp(x+0.145, 0.015, 0.018),
             0.082, oxide, 6)

    # Heavy hinge knuckle anchored into the rear roof crossmember.
    box((hinge.x+x, 1.176, 1.883),
        (0.175, 0.195, 0.157), black)

beam(lp(-0.527, 0.230, 0.124),
     lp(0.492, 0.230, 0.124), 0.061, 0.063, edge)

beam(lp(-0.524, 1.075, 0.124),
     lp(0.493, 1.075, 0.124), 0.063, 0.063, oxide)

cylinder((-0.960, 0.789, 1.871),
         (-1.017, 1.361, 2.035), 0.039, black, 5)

cylinder((-1.017, 1.361, 2.035),
         lp(-0.671, 0.657, 0.057), 0.026, edge, 5)

jagged_plate([
    (-0.970, -0.265, 1.842),
    (-0.747, -0.342, 1.836),
    (-0.608, -0.310, 1.853),
    (-0.772, -0.455, 2.046),
    (-0.922, -0.416, 1.975)
], (0.012, -0.018, 0.016), oxide, edge)

jagged_plate([
    (0.428, 0.561, 1.863),
    (0.534, 0.403, 1.859),
    (0.666, 0.535, 2.016),
    (0.600, 0.697, 1.967),
    (0.507, 0.795, 1.865)
], (0.017, 0.005, 0.015), black, rust)

# ------------------------------------------------------------
# Burned hatch interior
# ------------------------------------------------------------

priority = 0

box((-0.763, 0.411, 1.294),
    (0.227, 1.140, 0.406), black)

box((0.278, 0.489, 1.274),
    (0.285, 0.863, 0.412), oxide)

box((-0.243, 0.409, 1.196),
    (1.015, 1.063, 0.300), inside)

# Connected charcoal bed with broad, irregular orange fissures.
rubble_bed(
    (-0.231, 0.393, 1.358),
    (1,0,0), (0,1,0), (0,0,1),
    [
        (-0.514, -0.398),
        (-0.381, -0.509),
        (-0.089, -0.536),
        ( 0.165, -0.465),
        ( 0.407, -0.466),
        ( 0.507, -0.222),
        ( 0.477,  0.030),
        ( 0.521,  0.289),
        ( 0.301,  0.468),
        ( 0.071,  0.517),
        (-0.151,  0.467),
        (-0.394,  0.508),
        (-0.527,  0.285),
        (-0.465,  0.043)
    ],
    [0.038, 0.064, 0.121, 0.032, 0.052, 0.116, 0.041,
     0.082, 0.049, 0.109, 0.062, 0.124, 0.045, 0.062],
    0.257, coal, black
)

# Burned structural members break up the glow.
beam((-0.805, -0.129, 1.446),
     (-0.120, 0.499, 1.422), 0.102, 0.089, black)

beam((-0.600, 0.982, 1.369),
     (0.378, 0.283, 1.443), 0.070, 0.067, oxide)

# Ash and angular charcoal fragments embedded in the relief.
for i, (x, y, z, length, width) in enumerate([
    (-0.593, 0.027, 1.421, 0.185, 0.107),
    (-0.312, 0.072, 1.439, 0.161, 0.082),
    ( 0.062, 0.087, 1.409, 0.216, 0.113),
    ( 0.137, 0.352, 1.443, 0.142, 0.086),
    (-0.477, 0.512, 1.447, 0.177, 0.110),
    (-0.299, 0.805, 1.431, 0.164, 0.075),
    ( 0.019, 0.725, 1.426, 0.142, 0.079),
    (-0.692, 0.709, 1.442, 0.138, 0.082)
]):
    a = rng.uniform(0, pi)
    u = V((cos(a), sin(a), 0))
    v = V((-sin(a), cos(a), 0))

    shard((x, y, z), u, v, (0,0,1),
          length, width, 0.042,
          ash if i in (0, 3, 6) else black)

priority = 2

pipe([
    (-0.831, 0.794, 1.803),
    (-0.751, 0.681, 1.593),
    (-0.554, 0.462, 1.505),
    (-0.334, 0.279, 1.493),
    (-0.155, 0.171, 1.438)
], 0.022, cable, 4)

# ------------------------------------------------------------
# Bent remote weapon station
# ------------------------------------------------------------

priority = 0

mx, my = 0.333, -1.304

cylinder((mx, my, 1.747), (mx, my, 1.935),
         0.487, black, 10, 0.452, caps=(black, plate))

cylinder((mx, my, 1.917), (mx, my, 2.002),
         0.352, hub, 8, 0.297, caps=(black, oxide))

pivot_bottom = V((mx, my, 1.950))
pivot_top = V((0.586, -1.166, 2.204))

cylinder(pivot_bottom, pivot_top, 0.177, oxide, 7, 0.137)

cylinder((0.289, -1.199, 2.176),
         (0.769, -1.151, 2.140),
         0.129, hub, 7, caps=(edge, black))

forward = V((-0.375, -0.907, -0.146)).normalized()
right = V((0.843, -0.206, -0.502)).normalized()
right = (right-forward*right.dot(forward)).normalized()
up = forward.cross(right).normalized()

receiver = V((0.512, -1.369, 2.248))
gun_axes = (right, -forward, up)

def gp(x, y, z):
    return receiver+right*x+forward*y+up*z

box(receiver, (0.384, 0.747, 0.278), armor, gun_axes)

box(gp(0.0, -0.161, 0.147),
    (0.323, 0.390, 0.089), black, gun_axes)

box(gp(0.224, -0.035, -0.015),
    (0.119, 0.480, 0.239), oxide, gun_axes)

box(gp(-0.229, -0.070, 0.026),
    (0.125, 0.324, 0.187), hub, gun_axes)

base = gp(0, 0.311, 0.024)
joint = gp(0, 0.890, 0.024)
tip = joint+V((-0.512, -0.532, -0.206))

cylinder(base, joint, 0.085, black, 7, 0.069)

cylinder(gp(0, 0.371, 0.024),
         gp(0, 0.501, 0.024), 0.107, hub, 7)

tip_dir = (tip-joint).normalized()

cylinder(joint-tip_dir*0.026, tip,
         0.069, edge, 6, 0.054)

cylinder(tip-tip_dir*0.072, tip+tip_dir*0.096,
         0.083, black, 7, 0.079, caps=(oxide, inside))

box(gp(-0.222, 0.153, 0.111),
    (0.185, 0.242, 0.142), plate, gun_axes)

box(gp(-0.222, 0.281, 0.111),
    (0.120, 0.027, 0.081), glass, gun_axes)

priority = 2

pipe([
    (0.663, -1.101, 2.212),
    (0.844, -0.929, 2.103),
    (0.858, -0.911, 1.951),
    (0.671, -1.108, 1.908),
    (0.493, -1.293, 1.925)
], 0.028, cable, 4)

# ------------------------------------------------------------
# Rear engine deck, exhausts and access door
# ------------------------------------------------------------

priority = 0

slab(-1.008, 1.008, 2.574, 2.980,
     1.760, 1.873, 0.055, black)

for i in range(7):
    x = -0.846+i*0.282
    box((x, 2.776, 1.889),
        (0.167, 0.334, 0.051), hub if i % 3 else oxide)

slab(0.651, 1.044, -0.241, 1.733,
     1.796, 1.894, 0.058, armor)

box((0, 3.359, 1.221),
    (1.610, 0.087, 0.483), black)

box((0, 3.414, 1.246),
    (1.382, 0.063, 0.374), plate)

box((0, 3.458, 1.164),
    (1.256, 0.042, 0.069), hub)

for s in (-1, 1):
    box((s*0.644, 3.469, 1.276),
        (0.078, 0.048, 0.267), oxide)

    box((s*1.027, 3.328, 1.429),
        (0.272, 0.108, 0.123), black)

    box((s*1.027, 3.392, 1.429),
        (0.174, 0.025, 0.060), glass)

    cylinder((s*0.907, 3.202, 1.528),
             (s*0.907, 3.454, 1.648),
             0.127, oxide, 7, 0.109, caps=(black, inside))

priority = 4

for i in range(5):
    box((0.847, 0.906+i*0.139, 1.907),
        (0.278, 0.061, 0.036), black)

# ------------------------------------------------------------
# Secondary silhouette and damage
# ------------------------------------------------------------

priority = 2

cylinder((0.935, 1.889, 1.786),
         (0.935, 1.889, 1.954), 0.066, hub, 6)

pipe([
    (0.935, 1.889, 1.942),
    (1.003, 1.965, 2.105),
    (1.193, 2.209, 2.207)
], 0.018, black, 4)

for d in (0.0, 0.071):
    pipe([
        (-1.012, 1.525+d, 1.793),
        (-1.161, 1.656+d, 1.779),
        (-1.256, 2.095+d, 1.675),
        (-1.250, 2.385+d, 1.672),
        (-1.106, 2.518+d, 1.754)
    ], 0.027, cable if d == 0 else oxide, 4)

priority = 4

for s in (-1, 1):
    pipe([
        (s*0.921, -3.107, 1.552),
        (s*0.921, -3.174, 1.703),
        (s*0.746, -3.174, 1.703),
        (s*0.746, -3.107, 1.552)
    ], 0.034, oxide, 4)

priority = 5

for s in (-1, 1):
    for y in (-2.72, -1.86, -1.22, -0.36,
              0.34, 1.27, 1.89, 2.72):
        if s == -1 and y < 0:
            continue

        cylinder((s*1.403, y, 1.465),
                 (s*1.446, y, 1.465),
                 0.027, edge, 4)

# ------------------------------------------------------------
# Triangle allocation
# ------------------------------------------------------------

verts = []
faces = []
face_mats = []
tri_count = 0

mandatory_cost = sum(c[1] for c in components if c[0] == 0)

assert mandatory_cost <= LIMIT, (
    "Mandatory geometry exceeds triangle ceiling: %d" % mandatory_cost
)

ordered = sorted(
    enumerate(components),
    key=lambda item: (item[1][0], item[0])
)

for original_index, component in ordered:
    part_priority, cost, points, polygons, mats = component

    if tri_count+cost > LIMIT:
        continue

    offset = len(verts)
    verts.extend(points)

    for f, m in zip(polygons, mats):
        faces.append(tuple(offset+i for i in f))
        face_mats.append(m)

    tri_count += cost

# ------------------------------------------------------------
# Exact real-world dimensions and ground contact
# ------------------------------------------------------------

minimum = V(tuple(min(p[i] for p in verts) for i in range(3)))
maximum = V(tuple(max(p[i] for p in verts) for i in range(3)))

center_x = (minimum.x+maximum.x)*0.5
center_y = (minimum.y+maximum.y)*0.5

sx = 3.0/(maximum.x-minimum.x)
sy = 7.0/(maximum.y-minimum.y)
sz = 2.6/(maximum.z-minimum.z)

coords = [
    (
        (p.x-center_x)*sx,
        (p.y-center_y)*sy,
        (p.z-minimum.z)*sz
    )
    for p in verts
]

# ------------------------------------------------------------
# Single static mesh with correctly oriented closed solids
# ------------------------------------------------------------

mesh = bpy.data.meshes.new("wreck")
mesh.from_pydata(coords, [], faces)

for m in materials:
    mesh.materials.append(m)

for polygon, index in zip(mesh.polygons, face_mats):
    polygon.material_index = index
    polygon.use_smooth = False

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

bmesh.ops.triangulate(
    bm,
    faces=list(bm.faces),
    quad_method='BEAUTY',
    ngon_method='BEAUTY'
)

bm.normal_update()

for f in bm.faces:
    f.tag = False

for initial in list(bm.faces):
    if initial.tag:
        continue

    initial.tag = True
    stack = [initial]
    island = []

    while stack:
        f = stack.pop()
        island.append(f)

        for e in f.edges:
            for adjacent in e.link_faces:
                if not adjacent.tag:
                    adjacent.tag = True
                    stack.append(adjacent)

    ref = island[0].verts[0].co.copy()
    volume = 0.0

    for f in island:
        a = f.verts[0].co-ref
        b = f.verts[1].co-ref
        c = f.verts[2].co-ref
        volume += a.dot(b.cross(c))

    if volume < 0:
        bmesh.ops.reverse_faces(bm, faces=island)

bm.normal_update()

assert all(len(e.link_faces) == 2 for e in bm.edges)
assert len(bm.faces) <= LIMIT

bm.to_mesh(mesh)
bm.free()

mesh.validate(verbose=False)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= LIMIT

wreck = bpy.data.objects.new("wreck", mesh)
bpy.context.scene.collection.objects.link(wreck)
wreck.location = (0.0, 0.0, 0.0)
