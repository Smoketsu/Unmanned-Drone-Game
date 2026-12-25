import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

random.seed(2091)

# All dimensions are in metres.
# Longitudinal axis Y, muzzle at -0.500, bore at Z = 0.140.
PI = math.pi
TAU = 2.0 * PI
BORE = 0.140

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

materials = []
mat_index = {}


def material(name, color, metallic, roughness,
             wear=0.0, stripe=False, braid=False, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x, y)
        return n

    def connect(a, output, b, input_name):
        links.new(a.outputs[output], b.inputs[input_name])

    def math_node(operation, a, b, x, y):
        n = node('ShaderNodeMath', x, y)
        n.operation = operation
        if isinstance(a, (float, int)):
            n.inputs[0].default_value = a
        else:
            links.new(a, n.inputs[0])
        if isinstance(b, (float, int)):
            n.inputs[1].default_value = b
        else:
            links.new(b, n.inputs[1])
        return n.outputs[0]

    def ramp(source, stops, x, y):
        n = node('ShaderNodeValToRGB', x, y)
        r = n.color_ramp
        r.interpolation = 'EASE'
        while len(r.elements) > 1:
            r.elements.remove(r.elements[-1])
        for i, (position, rgb) in enumerate(stops):
            e = r.elements[0] if i == 0 else r.elements.new(position)
            e.position = position
            e.color = (*rgb, 1.0)
        links.new(source, n.inputs[0])
        return n.outputs[0]

    def mix_color(factor, first, second, x, y):
        n = node('ShaderNodeMixRGB', x, y)
        n.blend_type = 'MIX'
        links.new(factor, n.inputs[0])
        for i, value in ((1, first), (2, second)):
            if isinstance(value, tuple):
                n.inputs[i].default_value = (*value, 1.0)
            else:
                links.new(value, n.inputs[i])
        return n.outputs[0]

    out = node('ShaderNodeOutputMaterial', 1150, 100)
    bsdf = node('ShaderNodeBsdfPrincipled', 850, 100)
    connect(bsdf, 'BSDF', out, 'Surface')
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Emission Strength'].default_value = 0.0

    if emission is not None:
        bsdf.inputs['Emission Color'].default_value = (*emission, 1.0)
        bsdf.inputs['Emission Strength'].default_value = 1.0
    else:
        geo = node('ShaderNodeNewGeometry', -1500, 200)
        pos = geo.outputs['Position']

        broad = node('ShaderNodeTexNoise', -1250, 500)
        broad.noise_dimensions = '3D'
        broad.inputs['Scale'].default_value = 22.0
        broad.inputs['Detail'].default_value = 5.0
        broad.inputs['Roughness'].default_value = 0.73
        links.new(pos, broad.inputs['Vector'])

        grain = node('ShaderNodeTexNoise', -1250, 170)
        grain.noise_dimensions = '3D'
        grain.inputs['Scale'].default_value = 490.0
        grain.inputs['Detail'].default_value = 3.0
        grain.inputs['Roughness'].default_value = 0.68
        links.new(pos, grain.inputs['Vector'])

        dark = tuple(c * 0.47 for c in color)
        light = tuple(min(1.0, c * 1.34 + 0.002) for c in color)

        surface = ramp(broad.outputs['Fac'], [
            (0.18, dark),
            (0.43, tuple(c * 0.86 for c in color)),
            (0.68, light),
            (0.87, color),
        ], -950, 540)

        if stripe:
            sep = node('ShaderNodeSeparateXYZ', -1250, -180)
            links.new(pos, sep.inputs[0])
            # A single transverse painted amber recognition band.
            offset = math_node('SUBTRACT', sep.outputs['Y'], 0.156,
                               -1030, -150)
            absolute = node('ShaderNodeMath', -850, -150)
            absolute.operation = 'ABSOLUTE'
            links.new(offset, absolute.inputs[0])

            disturbance = math_node('MULTIPLY', grain.outputs['Fac'],
                                    0.0011, -850, -300)
            boundary = math_node('ADD', absolute.outputs[0], disturbance,
                                 -640, -150)
            band = math_node('LESS_THAN', boundary, 0.0126, -450, -150)
            intact = math_node('GREATER_THAN', grain.outputs['Fac'],
                               0.335, -640, -320)
            mask = math_node('MULTIPLY', band, intact, -230, -170)
            amber = ramp(broad.outputs['Fac'], [
                (0.18, (0.205, 0.065, 0.009)),
                (0.53, (0.685, 0.265, 0.023)),
                (0.85, (0.900, 0.440, 0.058)),
            ], -420, 50)
            surface = mix_color(mask, surface, amber, 0, 440)

        if wear > 0.0:
            # Narrow, irregular islands of exposed alloy and oxidised steel.
            chips = ramp(grain.outputs['Fac'], [
                (0.575, (0.0, 0.0, 0.0)),
                (0.685, (wear * 0.17,) * 3),
                (0.785, (wear,) * 3),
            ], -700, 260)
            surface = mix_color(chips, surface,
                                (0.285, 0.310, 0.325), 220, 400)

            mapping = node('ShaderNodeVectorMath', -1260, -600)
            mapping.operation = 'MULTIPLY'
            mapping.inputs[1].default_value = (125.0, 145.0, 17.0)
            links.new(pos, mapping.inputs[0])

            streak = node('ShaderNodeTexNoise', -1030, -600)
            streak.inputs['Scale'].default_value = 1.0
            streak.inputs['Detail'].default_value = 3.0
            streak.inputs['Roughness'].default_value = 0.7
            connect(mapping, 'Vector', streak, 'Vector')

            rust = ramp(streak.outputs['Fac'], [
                (0.62, (0.0, 0.0, 0.0)),
                (0.735, (0.08 * wear,) * 3),
                (0.82, (0.60 * wear,) * 3),
            ], -760, -570)
            surface = mix_color(rust, surface,
                                (0.125, 0.039, 0.012), 440, 370)

        if braid:
            sep = node('ShaderNodeSeparateXYZ', -1000, -900)
            links.new(pos, sep.inputs[0])
            a = math_node('ADD', sep.outputs['X'], sep.outputs['Z'],
                          -790, -850)
            b = math_node('ADD', a, sep.outputs['Y'], -600, -850)
            c = math_node('SUBTRACT', a, sep.outputs['Y'], -600, -1030)
            p = math_node('MULTIPLY', b, 2850.0, -410, -850)
            q = math_node('MULTIPLY', c, 2850.0, -410, -1030)

            sine_a = node('ShaderNodeMath', -230, -850)
            sine_b = node('ShaderNodeMath', -230, -1030)
            sine_a.operation = 'SINE'
            sine_b.operation = 'SINE'
            links.new(p, sine_a.inputs[0])
            links.new(q, sine_b.inputs[0])
            weave = math_node('MULTIPLY', sine_a.outputs[0],
                              sine_b.outputs[0], -30, -900)
            weave = math_node('MULTIPLY_ADD', weave, 0.5, 160, -900)
            weave.node.inputs[2].default_value = 0.5
            surface = mix_color(weave, surface,
                                (0.063, 0.071, 0.075), 430, 120)
            height = weave
        else:
            height = grain.outputs['Fac']

        links.new(surface, bsdf.inputs['Base Color'])

        rough = node('ShaderNodeMapRange', 190, -280)
        rough.inputs['From Min'].default_value = 0.18
        rough.inputs['From Max'].default_value = 0.82
        rough.inputs['To Min'].default_value = max(0.08, roughness - 0.1)
        rough.inputs['To Max'].default_value = min(0.98, roughness + 0.13)
        links.new(grain.outputs['Fac'], rough.inputs['Value'])
        connect(rough, 'Result', bsdf, 'Roughness')

        bump = node('ShaderNodeBump', 580, -220)
        bump.inputs['Strength'].default_value = 0.42 if braid else 0.19
        bump.inputs['Distance'].default_value = 0.00023 if braid else 0.00010
        links.new(height, bump.inputs['Height'])
        connect(bump, 'Normal', bsdf, 'Normal')

    mat_index[name] = len(materials)
    materials.append(mat)
    return len(materials) - 1


ARMOR = material('Ceramic gunmetal | worn', (0.068, 0.084, 0.096),
                 0.78, 0.40, 0.72)
PAINT = material('Receiver | amber field band', (0.078, 0.096, 0.107),
                 0.74, 0.41, 0.74, stripe=True)
DARK = material('Black oxide | mechanism', (0.019, 0.026, 0.032),
                0.78, 0.34, 0.38)
STEEL = material('Exposed machined steel', (0.235, 0.265, 0.280),
                 0.93, 0.30, 0.43)
EDGE = material('Scuffed bevel steel', (0.145, 0.169, 0.180),
                0.89, 0.35, 0.63)
HEAT = material('Heat blackened barrel', (0.034, 0.034, 0.038),
                0.86, 0.48, 0.45)
SOOT = material('Carbon deposits', (0.006, 0.008, 0.010),
                0.26, 0.87, 0.08)
RUBBER = material('Cable insulation', (0.012, 0.016, 0.019),
                  0.08, 0.69, 0.06)
BRAID = material('Braided conductive sleeve', (0.020, 0.025, 0.027),
                 0.42, 0.54, 0.0, braid=True)
PISTON = material('Hardened piston rod', (0.355, 0.390, 0.405),
                  0.96, 0.21, 0.13)
FEED = material('Phosphated feed links', (0.092, 0.105, 0.109),
                0.88, 0.39, 0.56)
CYAN = material('Cyan diagnostic emitters', (0.008, 0.210, 0.255),
                0.18, 0.22, emission=(0.015, 2.6, 3.7))

# ---------------------------------------------------------------------------
# Mesh construction. Every component is a closed solid or a closed hollow
# shell. All components are accumulated directly into a single mesh.
# ---------------------------------------------------------------------------

verts = []
faces = []
face_mats = []
smooth_faces = []
triangles = 0


def vertex(co):
    verts.append(tuple(co))
    return len(verts) - 1


def face(indices, mat, smooth=False):
    global triangles
    indices = tuple(indices)
    faces.append(indices)
    face_mats.append(mat)
    smooth_faces.append(smooth)
    triangles += len(indices) - 2


def bridge(a, b, mat, smooth=False, edge_materials=None):
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        m = edge_materials[i] if edge_materials else mat
        face((a[i], a[j], b[j], b[i]), m, smooth)


def box(center, size, mat, rotation=None):
    x, y, z = center
    sx, sy, sz = (s * 0.5 for s in size)
    rotation = rotation if rotation is not None else Matrix.Identity(3)
    v = []
    for zz in (-sz, sz):
        for xx, yy in ((-sx, -sy), (sx, -sy),
                       (sx, sy), (-sx, sy)):
            v.append(vertex(Vector((x, y, z)) +
                            rotation @ Vector((xx, yy, zz))))
    face(v[:4][::-1], mat)
    face(v[4:], mat)
    bridge(v[:4], v[4:], mat)


def basis(axis):
    w = Vector(axis).normalized()
    ref = Vector((0, 0, 1)) if abs(w.z) < 0.9 else Vector((0, 1, 0))
    u = w.cross(ref).normalized()
    v = w.cross(u).normalized()
    return u, v, w


def cylinder(a, b, radius, mat, sides=10, radius_end=None,
             smooth=True, phase=0.0, cap_mat=None):
    a, b = Vector(a), Vector(b)
    u, v, w = basis(b - a)
    if radius_end is None:
        radius_end = radius
    if cap_mat is None:
        cap_mat = mat
    rings = []
    for center, r in ((a, radius), (b, radius_end)):
        rings.append([
            vertex(center + r * (math.cos(phase + TAU * i / sides) * u +
                                 math.sin(phase + TAU * i / sides) * v))
            for i in range(sides)
        ])
    bridge(rings[0], rings[1], mat, smooth)
    face(rings[0][::-1], cap_mat)
    face(rings[1], cap_mat)


def cy(y1, y2, z, radius, mat, sides=12, x=0.0,
       radius_end=None, smooth=True, phase=0.0, cap_mat=None):
    cylinder((x, y1, z), (x, y2, z), radius, mat, sides,
             radius_end, smooth, phase, cap_mat)


def cx(x1, x2, y, z, radius, mat, sides=10,
       smooth=True, cap_mat=None):
    cylinder((x1, y, z), (x2, y, z), radius, mat, sides,
             smooth=smooth, cap_mat=cap_mat)


def cz(z1, z2, x, y, radius, mat, sides=10,
       smooth=True, cap_mat=None):
    cylinder((x, y, z1), (x, y, z2), radius, mat, sides,
             smooth=smooth, cap_mat=cap_mat)


def section_xz(width, bottom, top, cut, x=0.0):
    h = width * 0.5
    return [
        (x - h + cut, bottom),
        (x + h - cut, bottom),
        (x + h, bottom + cut),
        (x + h, top - cut),
        (x + h - cut, top),
        (x - h + cut, top),
        (x - h, top - cut),
        (x - h, bottom + cut),
    ]


def loft_y(stations, mat, end_mat=None, bevel_mat=None):
    rings = []
    for station in stations:
        y, width, bottom, top, cut = station[:5]
        offset = station[5] if len(station) > 5 else 0.0
        rings.append([vertex((x, y, z))
                      for x, z in section_xz(width, bottom, top, cut, offset)])
    face(rings[0], end_mat if end_mat is not None else mat)
    face(rings[-1][::-1], end_mat if end_mat is not None else mat)
    for i in range(len(rings) - 1):
        side_mats = None
        if bevel_mat is not None:
            side_mats = [mat, bevel_mat, mat, bevel_mat,
                         mat, bevel_mat, mat, bevel_mat]
        bridge(rings[i], rings[i + 1], mat, False, side_mats)


def prism_x(x1, x2, yz, mat, side_mat=None):
    a = [vertex((x1, y, z)) for y, z in yz]
    b = [vertex((x2, y, z)) for y, z in yz]
    face(a[::-1], mat)
    face(b, mat)
    bridge(a, b, mat if side_mat is None else side_mat)


def prism_z(z1, z2, xy, mat, side_mat=None):
    a = [vertex((x, y, z1)) for x, y in xy]
    b = [vertex((x, y, z2)) for x, y in xy]
    face(a[::-1], mat)
    face(b, mat)
    bridge(a, b, mat if side_mat is None else side_mat)


def chamfered_plate_z(x, y, z1, z2, width, length, cut, mat, side_mat=None):
    a, b = width * 0.5, length * 0.5
    xy = [(x - a + cut, y - b), (x + a - cut, y - b),
          (x + a, y - b + cut), (x + a, y + b - cut),
          (x + a - cut, y + b), (x - a + cut, y + b),
          (x - a, y + b - cut), (x - a, y - b + cut)]
    prism_z(z1, z2, xy, mat, side_mat)


def shell_y(stations, z, sides, outer_mat, inner_mat, edge_mat,
            holes=None, phase=0.0, smooth=False, x=0.0,
            angular_positions=None, section_mats=None):
    # Closed perforated tube. Omitted cells receive actual radial walls.
    holes = set() if holes is None else set(holes)
    if angular_positions is None:
        angular_positions = [phase + TAU * i / sides for i in range(sides)]
    n = len(angular_positions)
    rings = []
    for y, outer, inner in stations:
        pair = []
        for r in (outer, inner):
            pair.append([vertex((x + r * math.cos(t), y, z + r * math.sin(t)))
                         for t in angular_positions])
        rings.append(pair)

    last = len(stations) - 2
    for k in range(last + 1):
        for i in range(n):
            if (k, i) in holes:
                continue
            j = (i + 1) % n
            a, ai = rings[k]
            b, bi = rings[k + 1]
            exterior = section_mats[k] if section_mats else outer_mat
            face((a[i], b[i], b[j], a[j]), exterior, smooth)
            face((ai[j], bi[j], bi[i], ai[i]), inner_mat, smooth)
            if k == 0 or (k - 1, i) in holes:
                face((a[i], a[j], ai[j], ai[i]), edge_mat)
            if k == last or (k + 1, i) in holes:
                face((b[j], b[i], bi[i], bi[j]), edge_mat)
            if (k, (i - 1) % n) in holes:
                face((a[i], ai[i], bi[i], b[i]), edge_mat)
            if (k, j) in holes:
                face((a[j], b[j], bi[j], ai[j]), edge_mat)


def cable(points, radius, mat, sides=6):
    points = [Vector(p) for p in points]
    rings = []
    previous_u = None
    for i, p in enumerate(points):
        if i == 0:
            tangent = (points[1] - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - points[i - 1]).normalized()
        else:
            tangent = (points[i + 1] - points[i - 1]).normalized()

        if previous_u is None:
            u, v, w = basis(tangent)
        else:
            u = previous_u - tangent * previous_u.dot(tangent)
            if u.length < 0.001:
                u, v, w = basis(tangent)
            else:
                u.normalize()
                v = tangent.cross(u).normalized()
        previous_u = u.copy()

        ring = [vertex(p + radius *
                       (math.cos(TAU * j / sides) * u +
                        math.sin(TAU * j / sides) * v))
                for j in range(sides)]
        if rings:
            bridge(rings[-1], ring, mat, True)
        rings.append(ring)
    face(rings[0][::-1], mat)
    face(rings[-1], mat)


def bezier_path(control, steps):
    a, b, c, d = [Vector(p) for p in control]
    result = []
    for i in range(steps + 1):
        t = i / steps
        s = 1.0 - t
        result.append(a * s**3 + b * 3.0 * s * s * t +
                      c * 3.0 * s * t * t + d * t**3)
    return result


def hex_x(x1, x2, y, z, radius=0.004, mat=STEEL):
    cx(x1, x2, y, z, radius, mat, 6, False)


def hex_y(y1, y2, x, z, radius=0.004, mat=STEEL):
    cy(y1, y2, z, radius, mat, 6, x=x, smooth=False, phase=PI / 6)


def hex_z(z1, z2, x, y, radius=0.004, mat=STEEL):
    cz(z1, z2, x, y, radius, mat, 6, False)


# ---------------------------------------------------------------------------
# Barrel and muzzle brake
# ---------------------------------------------------------------------------

# The bore continues into a dark recessed chamber, well behind the muzzle.
shell_y([
    (-0.493, 0.0220, 0.0125),
    (-0.482, 0.0220, 0.0125),
    (-0.398, 0.0205, 0.0125),
    (-0.355, 0.0210, 0.0125),
    (-0.070, 0.0220, 0.0125),
    (-0.025, 0.0260, 0.0125),
], BORE, 16, HEAT, SOOT, STEEL, smooth=True,
    section_mats=[STEEL, HEAT, HEAT, HEAT, DARK])

cy(-0.028, -0.023, BORE, 0.0130, SOOT, 16)

# Faceted multi-chamber brake. Wide lateral openings on both flanks.
brake_holes = set()
for k in (2, 4, 6):
    for i in (11, 0, 5, 6):
        brake_holes.add((k, i))

shell_y([
    (-0.500, 0.0390, 0.0180),
    (-0.496, 0.0440, 0.0180),
    (-0.487, 0.0440, 0.0280),
    (-0.466, 0.0440, 0.0280),
    (-0.458, 0.0440, 0.0280),
    (-0.437, 0.0440, 0.0280),
    (-0.429, 0.0440, 0.0280),
    (-0.408, 0.0440, 0.0280),
    (-0.400, 0.0440, 0.0280),
    (-0.393, 0.0350, 0.0260),
], BORE, 12, DARK, SOOT, EDGE, holes=brake_holes,
    phase=0.0, section_mats=[
        EDGE, ARMOR, DARK, ARMOR, DARK, ARMOR, DARK, ARMOR, EDGE
    ])

# Brake locknut and heat-discoloured coupling.
shell_y([
    (-0.399, 0.0310, 0.0200),
    (-0.393, 0.0350, 0.0200),
    (-0.380, 0.0350, 0.0200),
    (-0.376, 0.0290, 0.0200),
], BORE, 8, HEAT, SOOT, EDGE, phase=PI / 8,
    section_mats=[EDGE, DARK, EDGE])

# ---------------------------------------------------------------------------
# Perforated cooling jacket
# ---------------------------------------------------------------------------

# Alternating wide windows and narrow longitudinal structural webs.
angles = []
for i in range(8):
    center = TAU * i / 8.0
    angles.extend([center - 0.245, center + 0.245])

jacket_stations = [
    (-0.381, 0.0350, 0.0300),
    (-0.372, 0.0410, 0.0350),
    (-0.361, 0.0410, 0.0350),
    (-0.305, 0.0410, 0.0350),
    (-0.294, 0.0410, 0.0350),
    (-0.238, 0.0410, 0.0350),
    (-0.227, 0.0410, 0.0350),
    (-0.171, 0.0410, 0.0350),
    (-0.160, 0.0410, 0.0350),
    (-0.104, 0.0410, 0.0350),
    (-0.093, 0.0410, 0.0350),
    (-0.040, 0.0410, 0.0350),
    (-0.025, 0.0440, 0.0350),
]

jacket_holes = {(k, i) for k in (2, 4, 6, 8, 10)
                for i in range(0, 16, 2)}
shell_y(jacket_stations, BORE, 16, ARMOR, HEAT, EDGE,
        holes=jacket_holes, angular_positions=angles,
        section_mats=[EDGE, ARMOR, ARMOR, ARMOR, ARMOR, ARMOR,
                      ARMOR, ARMOR, ARMOR, ARMOR, ARMOR, EDGE])

# Narrow reinforcing collars around the jacket.
for y in (-0.373, -0.232, -0.030):
    shell_y([
        (y - 0.004, 0.0425, 0.0390),
        (y + 0.004, 0.0425, 0.0390),
    ], BORE, 12, DARK, DARK, EDGE, phase=PI / 12)

# Barrel trunnion at the receiver nose.
cy(-0.036, -0.013, BORE, 0.049, DARK, 12,
   radius_end=0.054, smooth=False, phase=PI / 12)
cy(-0.020, 0.009, BORE, 0.054, EDGE, 12,
   smooth=False, phase=PI / 12)

# ---------------------------------------------------------------------------
# Recoil assembly below the barrel
# ---------------------------------------------------------------------------

RECOIL_Z = 0.068

cy(-0.302, -0.280, RECOIL_Z, 0.014, DARK, 10,
   radius_end=0.019)
cy(-0.282, -0.156, RECOIL_Z, 0.0115, PISTON, 10)
cy(-0.170, -0.153, RECOIL_Z, 0.0205, EDGE, 10)
cy(-0.156, -0.023, RECOIL_Z, 0.0230, ARMOR, 12)
cy(-0.151, -0.138, RECOIL_Z, 0.0245, DARK, 12)
cy(-0.047, -0.032, RECOIL_Z, 0.0255, EDGE, 12)
cy(-0.030, 0.027, RECOIL_Z, 0.0270, DARK, 10,
   smooth=False)

# Front guide clevis joining both axes.
prism_x(-0.014, 0.014, [
    (-0.303, 0.060), (-0.298, 0.050),
    (-0.282, 0.050), (-0.273, 0.062),
    (-0.273, 0.104), (-0.283, 0.114),
    (-0.298, 0.111), (-0.303, 0.103),
], DARK, EDGE)
cx(-0.019, 0.019, -0.289, RECOIL_Z, 0.007, STEEL, 8, False)

# Hydraulic return line and unions.
cable([
    (0.016, -0.134, 0.075),
    (0.026, -0.125, 0.072),
    (0.029, -0.104, 0.065),
    (0.030, -0.073, 0.061),
    (0.034, -0.044, 0.062),
    (0.043, -0.020, 0.074),
    (0.044, 0.004, 0.086),
], 0.0034, RUBBER, 6)
cx(0.014, 0.025, -0.133, 0.075, 0.0055, STEEL, 6, False)

# ---------------------------------------------------------------------------
# Receiver core and overlapping armour
# ---------------------------------------------------------------------------

loft_y([
    (-0.017, 0.095, 0.058, 0.194, 0.016),
    (0.008, 0.115, 0.048, 0.210, 0.017),
    (0.065, 0.120, 0.047, 0.214, 0.017),
    (0.348, 0.120, 0.047, 0.214, 0.017),
    (0.421, 0.115, 0.052, 0.208, 0.015),
    (0.472, 0.100, 0.067, 0.195, 0.013),
], DARK, end_mat=HEAT, bevel_mat=ARMOR)

# Top clamshell with large clean fields for game decals.
loft_y([
    (0.007, 0.100, 0.151, 0.205, 0.012),
    (0.039, 0.127, 0.148, 0.224, 0.015),
    (0.072, 0.130, 0.148, 0.226, 0.015),
    (0.318, 0.130, 0.148, 0.226, 0.015),
    (0.351, 0.125, 0.148, 0.219, 0.014),
    (0.358, 0.119, 0.150, 0.212, 0.012),
], PAINT, end_mat=EDGE, bevel_mat=PAINT)

# Independent rear service housing.
loft_y([
    (0.361, 0.119, 0.104, 0.210, 0.013),
    (0.369, 0.127, 0.101, 0.221, 0.014),
    (0.414, 0.127, 0.102, 0.221, 0.014),
    (0.452, 0.116, 0.107, 0.207, 0.013),
    (0.469, 0.101, 0.112, 0.199, 0.011),
], ARMOR, end_mat=DARK, bevel_mat=EDGE)

# Lower receiver keel.
loft_y([
    (0.006, 0.080, 0.043, 0.108, 0.009),
    (0.057, 0.107, 0.034, 0.111, 0.012),
    (0.308, 0.106, 0.034, 0.110, 0.011),
    (0.397, 0.093, 0.047, 0.106, 0.011),
    (0.449, 0.080, 0.063, 0.105, 0.009),
], ARMOR, end_mat=DARK, bevel_mat=EDGE)

# Pilot-facing side armour. Three layers leave a recessed mechanical channel.
prism_x(0.0565, 0.0665, [
    (0.020, 0.100), (0.020, 0.153),
    (0.045, 0.180), (0.282, 0.180),
    (0.311, 0.164), (0.311, 0.114),
    (0.291, 0.097), (0.053, 0.097),
], PAINT, EDGE)

prism_x(0.0655, 0.0700, [
    (0.054, 0.119), (0.054, 0.155),
    (0.069, 0.168), (0.267, 0.168),
    (0.292, 0.155), (0.292, 0.121),
    (0.278, 0.111), (0.066, 0.111),
], PAINT, DARK)

prism_x(0.055, 0.065, [
    (0.320, 0.087), (0.320, 0.163),
    (0.342, 0.182), (0.410, 0.182),
    (0.439, 0.160), (0.439, 0.109),
    (0.415, 0.087),
], ARMOR, EDGE)

# Lower slide, exposed guide rail and latch.
prism_x(0.054, 0.063, [
    (0.040, 0.063), (0.060, 0.054),
    (0.276, 0.054), (0.299, 0.065),
    (0.299, 0.083), (0.040, 0.083),
], DARK, EDGE)
box((0.064, 0.166, 0.074), (0.006, 0.211, 0.006), STEEL)

prism_x(0.062, 0.075, [
    (0.239, 0.063), (0.239, 0.084),
    (0.246, 0.093), (0.272, 0.093),
    (0.281, 0.084), (0.281, 0.063),
], ARMOR, EDGE)

# Right-side armour behind feed mechanism.
prism_x(-0.065, -0.055, [
    (0.031, 0.094), (0.031, 0.161),
    (0.052, 0.180), (0.145, 0.180),
    (0.164, 0.164), (0.164, 0.101),
    (0.151, 0.090), (0.049, 0.090),
], PAINT, EDGE)
prism_x(-0.064, -0.055, [
    (0.322, 0.087), (0.322, 0.175),
    (0.404, 0.175), (0.437, 0.152),
    (0.437, 0.107), (0.413, 0.087),
], ARMOR, EDGE)

# ---------------------------------------------------------------------------
# Right-side ammunition feed chute
# ---------------------------------------------------------------------------

# Rigid feed throat, flared outer lips, and overlapping articulated links.
prism_x(-0.079, -0.051, [
    (0.171, 0.090), (0.171, 0.168),
    (0.186, 0.182), (0.301, 0.182),
    (0.316, 0.167), (0.316, 0.086),
    (0.299, 0.070), (0.193, 0.070),
], DARK, EDGE)

prism_x(-0.082, -0.074, [
    (0.180, 0.130), (0.180, 0.164),
    (0.191, 0.174), (0.295, 0.174),
    (0.307, 0.162), (0.307, 0.129),
], ARMOR, EDGE)

for i in range(6):
    y = 0.192 + 0.0202 * i
    z = 0.109 - 0.003 * math.sin(i * PI / 5)
    prism_x(-0.085, -0.076, [
        (y - 0.0083, z - 0.024),
        (y - 0.0083, z + 0.022),
        (y - 0.0050, z + 0.026),
        (y + 0.0060, z + 0.026),
        (y + 0.0083, z + 0.022),
        (y + 0.0083, z - 0.024),
    ], FEED, DARK)

box((-0.079, 0.243, 0.080), (0.011, 0.130, 0.008), EDGE)
box((-0.080, 0.243, 0.141), (0.009, 0.124, 0.006), STEEL)

for y in (0.183, 0.302):
    cx(-0.085, -0.074, y, 0.155, 0.006, EDGE, 8, False)

# ---------------------------------------------------------------------------
# Gimbal mounting fork
# ---------------------------------------------------------------------------

# Twin structural cheeks and a transverse bearing. Lowest faces at Z = 0.
for sign in (-1, 1):
    x1, x2 = sorted((sign * 0.032, sign * 0.045))
    prism_x(x1, x2, [
        (0.094, 0.050), (0.110, 0.023),
        (0.140, 0.000), (0.187, 0.000),
        (0.212, 0.019), (0.230, 0.048),
        (0.218, 0.064), (0.109, 0.064),
    ], ARMOR, EDGE)

    x1, x2 = sorted((sign * 0.044, sign * 0.052))
    cx(x1, x2, 0.164, 0.024, 0.020, DARK, 12, False)

    x1, x2 = sorted((sign * 0.051, sign * 0.055))
    cx(x1, x2, 0.164, 0.024, 0.013, EDGE, 10, False)

    x1, x2 = sorted((sign * 0.054, sign * 0.057))
    hex_x(x1, x2, 0.164, 0.024, 0.008, STEEL)

cx(-0.036, 0.036, 0.164, 0.024, 0.015, DARK, 12)
box((0.0, 0.211, 0.042), (0.074, 0.022, 0.020), DARK)

# ---------------------------------------------------------------------------
# Top surfaces nearest the pilot
# ---------------------------------------------------------------------------

# Low armoured spine with flush fasteners and a clean decal area.
chamfered_plate_z(0.0, 0.190, 0.224, 0.231,
                  0.076, 0.272, 0.009, PAINT, EDGE)

# Two interrupted slide guides. Maximum height exactly 0.240 m.
for x in (-0.045, 0.045):
    for y, length in ((0.098, 0.085), (0.236, 0.136)):
        chamfered_plate_z(x, y, 0.222, 0.235,
                          0.008, length, 0.0025, DARK, EDGE)
        box((x, y, 0.2375), (0.0055, length - 0.009, 0.005), EDGE)

# Recessed vent bed with solid transverse louvers.
chamfered_plate_z(0.0, 0.096, 0.2305, 0.2325,
                  0.052, 0.064, 0.005, SOOT, DARK)
for i in range(5):
    y = 0.073 + 0.0115 * i
    box((0.0, y, 0.234), (0.045, 0.0055, 0.004),
        ARMOR, Matrix.Rotation(math.radians(-13.0), 3, 'X'))

# Rear diagnostic module, turned slightly towards the pilot by its placement.
chamfered_plate_z(0.010, 0.287, 0.230, 0.235,
                  0.049, 0.050, 0.005, DARK, EDGE)
chamfered_plate_z(0.010, 0.289, 0.2345, 0.236,
                  0.039, 0.016, 0.0025, SOOT, DARK)

for i in range(5):
    x = -0.004 + i * 0.007
    box((x, 0.289, 0.237), (0.0042, 0.009, 0.0024), CYAN)

# Rear cover hinges and access bridge.
for x in (-0.036, 0.036):
    cy(0.343, 0.375, 0.218, 0.007, DARK, 8, x=x)
    cy(0.351, 0.363, 0.218, 0.0076, EDGE, 8, x=x)

chamfered_plate_z(0.0, 0.395, 0.219, 0.225,
                  0.078, 0.047, 0.007, DARK, EDGE)
chamfered_plate_z(0.0, 0.394, 0.224, 0.229,
                  0.064, 0.032, 0.004, ARMOR, EDGE)

# ---------------------------------------------------------------------------
# Rear breech, buffer assembly, sockets, and exposed wiring
# ---------------------------------------------------------------------------

loft_y([
    (0.458, 0.101, 0.067, 0.198, 0.012),
    (0.472, 0.106, 0.066, 0.198, 0.013),
    (0.481, 0.098, 0.071, 0.193, 0.012),
], ARMOR, end_mat=EDGE, bevel_mat=EDGE)

loft_y([
    (0.480, 0.088, 0.078, 0.185, 0.009),
    (0.486, 0.087, 0.079, 0.184, 0.009),
], DARK, end_mat=DARK, bevel_mat=ARMOR)

# Large polygonal breech plug with concentric machined details.
cy(0.483, 0.490, BORE, 0.0340, EDGE, 12, smooth=False,
   phase=PI / 12)
cy(0.489, 0.495, BORE, 0.0290, ARMOR, 12, smooth=False,
   phase=PI / 12)
cy(0.494, 0.498, BORE, 0.0215, DARK, 12, smooth=False)
cy(0.497, 0.500, BORE, 0.0130, STEEL, 8, smooth=False,
   phase=PI / 8)

# Lower buffer port.
cy(0.484, 0.491, 0.092, 0.0110, EDGE, 10, smooth=False)
cy(0.490, 0.495, 0.092, 0.0070, SOOT, 8, smooth=False)

# Braided power harness across the visible flank.
cable(bezier_path([
    (0.063, 0.303, 0.137),
    (0.089, 0.320, 0.130),
    (0.082, 0.387, 0.052),
    (0.054, 0.433, 0.086),
], 12), 0.0046, BRAID, 7)

cable(bezier_path([
    (0.064, 0.308, 0.148),
    (0.087, 0.340, 0.149),
    (0.081, 0.402, 0.071),
    (0.053, 0.447, 0.099),
], 12), 0.0033, RUBBER, 6)

# A short loop returns from the rear bulkhead to the upper service housing.
cable(bezier_path([
    (0.033, 0.480, 0.174),
    (0.058, 0.499, 0.190),
    (0.078, 0.458, 0.205),
    (0.058, 0.411, 0.188),
], 10), 0.0037, BRAID, 6)

# Cable glands and strain relief collars.
for y, z, r in ((0.303, 0.137, 0.007),
                (0.308, 0.148, 0.0055),
                (0.433, 0.086, 0.0065),
                (0.447, 0.099, 0.0055),
                (0.411, 0.188, 0.006)):
    cx(0.052, 0.065, y, z, r, EDGE, 8, False)
    cx(0.064, 0.068, y, z, r * 0.79, RUBBER, 8, False)

cy(0.479, 0.487, 0.174, 0.0065, EDGE, 8, x=0.033, smooth=False)

# ---------------------------------------------------------------------------
# Close-range mechanical detailing, within the remaining triangle allowance
# ---------------------------------------------------------------------------

def room(cost):
    return triangles + cost <= 6980


# Captive side armour bolts.
for y, z in (
    (0.066, 0.124), (0.066, 0.154),
    (0.278, 0.124), (0.271, 0.154),
    (0.337, 0.103), (0.337, 0.163),
    (0.410, 0.109), (0.410, 0.157),
):
    if room(20):
        x = 0.0695 if y < 0.300 else 0.0645
        hex_x(x, x + 0.0026, y, z, 0.0038, STEEL)

# Top cover hardware.
for x, y in (
    (-0.030, 0.061), (0.030, 0.061),
    (-0.030, 0.135), (0.030, 0.135),
    (-0.030, 0.248), (0.030, 0.248),
    (-0.030, 0.316), (0.030, 0.316),
    (-0.025, 0.393), (0.025, 0.393),
):
    if room(20):
        z = 0.2285 if y > 0.350 else 0.2305
        hex_z(z, z + 0.0022, x, y, 0.0033, STEEL)

# Fasteners around the rear plate.
for x, z in ((-0.035, 0.174), (-0.035, 0.092),
             (0.035, 0.092), (0.035, 0.158)):
    if room(20):
        hex_y(0.485, 0.489, x, z, 0.0036, STEEL)

# Rear flank heat-extraction vanes.
for i in range(4):
    if room(12):
        box((0.066, 0.350 + 0.012 * i, 0.145),
            (0.005, 0.005, 0.023), DARK,
            Matrix.Rotation(math.radians(-20.0), 3, 'X'))

# Two small steel capture straps across the side harness.
for y, z in ((0.341, 0.113), (0.395, 0.084)):
    if room(12):
        box((0.077, y, z), (0.008, 0.006, 0.019), EDGE,
            Matrix.Rotation(math.radians(28.0), 3, 'X'))

# Retaining pins on the lower guide.
for y in (0.066, 0.270):
    if room(20):
        hex_x(0.064, 0.069, y, 0.074, 0.0035, DARK)

# ---------------------------------------------------------------------------
# Final mesh, consistent outward normals, and objective dimension checks
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new('player_gun')
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for poly, material_id, smooth in zip(mesh.polygons, face_mats, smooth_faces):
    poly.material_index = material_id
    poly.use_smooth = smooth

bm = bmesh.new()
bm.from_mesh(mesh)

# Remove any vertices unused by the perforation grids.
unused = [v for v in bm.verts if not v.link_faces]
if unused:
    bmesh.ops.delete(bm, geom=unused, context='VERTS')

bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Check signed volume separately for each closed, disconnected component.
# This also handles the hollow jacket, brake, and annular collars.
visited = set()
for seed in list(bm.faces):
    if seed in visited:
        continue
    stack = [seed]
    visited.add(seed)
    component = []
    while stack:
        f = stack.pop()
        component.append(f)
        for e in f.edges:
            for adjacent in e.link_faces:
                if adjacent not in visited:
                    visited.add(adjacent)
                    stack.append(adjacent)

    origin = component[0].verts[0].co.copy()
    volume6 = 0.0
    for f in component:
        coords = [v.co - origin for v in f.verts]
        a = coords[0]
        for i in range(1, len(coords) - 1):
            volume6 += a.dot(coords[i].cross(coords[i + 1]))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

# Preserve crisp transitions between cylindrical surfaces and flat caps.
for edge in bm.edges:
    if len(edge.link_faces) == 2:
        f0, f1 = edge.link_faces
        if (not f0.smooth or not f1.smooth or
                f0.normal.dot(f1.normal) < 0.55):
            edge.smooth = False

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

obj = bpy.data.objects.new('player_gun', mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# Verify the full asset, including all surface and mechanical details.
tri_count = len(mesh.loop_triangles)
assert tri_count <= 7000, "Triangle budget exceeded: %d" % tri_count

coordinates = [v.co for v in mesh.vertices]
xmin = min(p.x for p in coordinates)
xmax = max(p.x for p in coordinates)
ymin = min(p.y for p in coordinates)
ymax = max(p.y for p in coordinates)
zmin = min(p.z for p in coordinates)
zmax = max(p.z for p in coordinates)

assert xmin >= -0.08501 and xmax <= 0.08501
assert abs(ymin + 0.500) < 0.00001
assert abs(ymax - 0.500) < 0.00001
assert abs(zmin) < 0.00001
assert abs(zmax - 0.240) < 0.00001

# A small protective outer rib fixes the positive-X envelope at +0.085 m.
# It is integrated into the same mesh and sits over the harness route.
if xmax < 0.08499 and tri_count + 12 <= 7000:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    result = bmesh.ops.create_cube(bm, size=1.0)
    new_verts = result['verts']
    rib_faces = set()
    for v in new_verts:
        v.co.x = v.co.x * 0.012 + 0.079
        v.co.y = v.co.y * 0.007 + 0.354
        v.co.z = v.co.z * 0.020 + 0.107
        rib_faces.update(v.link_faces)
    for f in rib_faces:
        f.material_index = EDGE
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=list(rib_faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 7000
assert abs(max(v.co.x for v in mesh.vertices) - 0.085) < 0.00001
assert abs(min(v.co.x for v in mesh.vertices) + 0.085) < 0.00001
