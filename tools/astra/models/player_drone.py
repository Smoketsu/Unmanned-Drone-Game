import bpy
import bmesh
import mathutils
import math
import random

random.seed(2091)

V = mathutils.Vector
pi = math.pi
sin = math.sin
cos = math.cos
tau = 2.0 * pi

# All geometry is authored in metres, in a single shared object space.
verts = []
faces = []
face_materials = []
materials = []
triangle_count = 0


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def material(name, color, metallic, roughness, wear=0.0, rust=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (610, 0)
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Emission Strength"].default_value = 0.0
    links.new(shader.outputs["BSDF"], out.inputs["Surface"])

    if wear > 0:
        coords = nodes.new("ShaderNodeTexCoord")
        coords.location = (-1050, 0)

        def noise(scale, detail, location, vector=None):
            n = nodes.new("ShaderNodeTexNoise")
            n.location = location
            n.noise_dimensions = '3D'
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            n.inputs["Roughness"].default_value = 0.72
            links.new(vector if vector is not None else coords.outputs["Object"],
                      n.inputs["Vector"])
            return n

        def ramp(source, stops, location):
            n = nodes.new("ShaderNodeValToRGB")
            n.location = location
            cr = n.color_ramp
            cr.interpolation = 'EASE'
            cr.elements.remove(cr.elements[1])
            for i, (position, rgb) in enumerate(stops):
                e = cr.elements[0] if i == 0 else cr.elements.new(position)
                e.position = position
                e.color = (*rgb, 1.0)
            links.new(source, n.inputs["Fac"])
            return n.outputs["Color"]

        broad = noise(8.5, 4.0, (-830, 320))
        fine = noise(185.0, 2.5, (-830, -190))
        flakes = noise(73.0, 4.0, (-830, 70))

        base = ramp(
            broad.outputs["Fac"],
            [
                (0.21, tuple(c * 0.33 for c in color)),
                (0.45, tuple(c * 0.73 for c in color)),
                (0.66, color),
                (0.81, tuple(min(1.0, c * 1.18) for c in color)),
            ],
            (-580, 340)
        )

        chip = ramp(
            flakes.outputs["Fac"],
            [
                (0.665, (0.0, 0.0, 0.0)),
                (0.720, (wear, wear, wear)),
                (0.805, (wear, wear, wear)),
            ],
            (-570, 90)
        )

        mix = nodes.new("ShaderNodeMixRGB")
        mix.location = (-290, 270)
        mix.blend_type = 'MIX'
        links.new(chip, mix.inputs[0])
        links.new(base, mix.inputs[1])
        mix.inputs[2].default_value = (0.235, 0.265, 0.275, 1.0)
        surface = mix.outputs[0]

        if rust > 0:
            stretch = nodes.new("ShaderNodeVectorMath")
            stretch.operation = 'MULTIPLY'
            stretch.location = (-1040, -520)
            stretch.inputs[1].default_value = (1.0, 0.64, 0.15)
            links.new(coords.outputs["Object"], stretch.inputs[0])

            corrosion = noise(108.0, 3.0, (-810, -520), stretch.outputs[0])
            mask = ramp(
                corrosion.outputs["Fac"],
                [
                    (0.650, (0.0, 0.0, 0.0)),
                    (0.730, (rust, rust, rust)),
                ],
                (-550, -490)
            )
            oxidize = nodes.new("ShaderNodeMixRGB")
            oxidize.location = (0, 270)
            links.new(mask, oxidize.inputs[0])
            links.new(surface, oxidize.inputs[1])
            oxidize.inputs[2].default_value = (0.155, 0.049, 0.014, 1.0)
            surface = oxidize.outputs[0]

        links.new(surface, shader.inputs["Base Color"])

        rough = ramp(
            fine.outputs["Fac"],
            [
                (0.22, (max(0.0, roughness - 0.13),) * 3),
                (0.75, (min(1.0, roughness + 0.15),) * 3),
            ],
            (-280, -160)
        )
        links.new(rough, shader.inputs["Roughness"])

        bump = nodes.new("ShaderNodeBump")
        bump.location = (340, -180)
        bump.inputs["Strength"].default_value = 0.19
        bump.inputs["Distance"].default_value = 0.00024
        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])

    materials.append(mat)
    return len(materials) - 1


def luminous(name, color):
    idx = material(name, tuple(c * 0.28 for c in color), 0.28, 0.22)
    bsdf = next(n for n in materials[idx].node_tree.nodes
                if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.0
    return idx


armor = material("Scorched tungsten armour", (0.063, 0.083, 0.097),
                 0.79, 0.42, 0.78, 0.36)
edge = material("Exposed machined edges", (0.154, 0.180, 0.192),
                0.88, 0.34, 0.42, 0.26)
black = material("Blackened drivetrain", (0.018, 0.025, 0.032),
                 0.73, 0.48, 0.35, 0.20)
carbon = material("Carbon composite", (0.024, 0.035, 0.042),
                  0.29, 0.51, 0.15)
teal = material("Chipped deep teal ceramic", (0.013, 0.206, 0.212),
                0.58, 0.39, 0.92, 0.19)
rubber = material("Oil stained elastomer", (0.011, 0.016, 0.019),
                  0.08, 0.68, 0.08)
steel = material("Hardened barrel steel", (0.096, 0.113, 0.123),
                 0.93, 0.30, 0.54, 0.34)
copper = material("Heat oxidised motor windings", (0.176, 0.068, 0.028),
                  0.81, 0.43, 0.26, 0.31)
glass = material("Smoked optical ceramic", (0.004, 0.024, 0.032),
                 0.54, 0.13)
void = material("Deep recesses", (0.003, 0.005, 0.007), 0.13, 0.79)
cyan = luminous("Cyan navigation emitters", (0.008, 0.82, 1.0))
eye = luminous("Intense cyan FPV optic", (0.018, 2.65, 3.45))


# ---------------------------------------------------------------------------
# Closed-solid construction helpers
# ---------------------------------------------------------------------------

def solid(points, polygons, mats):
    global triangle_count
    offset = len(verts)
    verts.extend(tuple(p) for p in points)
    for i, poly in enumerate(polygons):
        faces.append(tuple(offset + j for j in poly))
        face_materials.append(mats if isinstance(mats, int) else mats[i])
        triangle_count += len(poly) - 2


def loft(rings, mat, side_mats=None, caps=None, closed=False):
    n = len(rings[0])
    count = len(rings)
    points = [p for ring in rings for p in ring]
    polys = []
    ids = []

    for j in range(count if closed else count - 1):
        nxt = (j + 1) % count
        for i in range(n):
            k = (i + 1) % n
            polys.append((j*n+i, j*n+k, nxt*n+k, nxt*n+i))
            if side_mats is None:
                ids.append(mat)
            else:
                entry = side_mats[j]
                ids.append(entry[i] if isinstance(entry, (tuple, list)) else entry)

    if not closed:
        polys.append(tuple(reversed(range(n))))
        polys.append(tuple((count - 1)*n + i for i in range(n)))
        ids.extend(caps if caps is not None else (mat, mat))

    solid(points, polys, ids)


def box(center, size, mat, rotation=None):
    c = V(center)
    x, y, z = (v * 0.5 for v in size)
    rings = []
    for h in (-z, z):
        ring = []
        for a, b in ((-x, -y), (x, -y), (x, y), (-x, y)):
            p = V((a, b, h))
            ring.append(c + (rotation @ p if rotation is not None else p))
        rings.append(ring)
    loft(rings, mat)


def chamfer_rect(cx, cy, z, width, length, corner):
    x = width / 2
    y = length / 2
    k = min(corner, x * 0.88, y * 0.88)
    return [
        (cx + a, cy + b, z)
        for a, b in (
            (-x+k, -y), (x-k, -y), (x, -y+k), (x, y-k),
            (x-k, y), (-x+k, y), (-x, y-k), (-x, -y+k)
        )
    ]


def slab(center, size, corner, mat, bevel=0.0, bevel_mat=None):
    x, y, z = center
    w, l, h = size
    bottom = z - h/2
    top = z + h/2
    if bevel <= 0:
        loft([chamfer_rect(x, y, bottom, w, l, corner),
              chamfer_rect(x, y, top, w, l, corner)], mat)
    else:
        b = min(bevel, h * 0.43, w * 0.2, l * 0.2)
        loft([
            chamfer_rect(x, y, bottom, w, l, corner),
            chamfer_rect(x, y, top-b, w, l, corner),
            chamfer_rect(x, y, top, w-2*b, l-2*b, max(0.001, corner-b*0.5))
        ], mat, [mat, bevel_mat if bevel_mat is not None else mat])


def beam(a, b, width, height, mat, end_width=None, end_height=None):
    a, b = V(a), V(b)
    direction = (b - a).normalized()
    u = direction.cross(V((0, 0, 1)))
    if u.length < 0.001:
        u = V((1, 0, 0))
    u.normalize()
    v = direction.cross(u).normalized()
    ew = width if end_width is None else end_width
    eh = height if end_height is None else end_height

    def section(c, w, h):
        return [c + u*(i*w/2) + v*(j*h/2)
                for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    loft([section(a, width, height), section(b, ew, eh)], mat)


def axis_basis(axis):
    d = V(axis).normalized()
    ref = V((0, 0, 1)) if abs(d.z) < 0.95 else V((0, 1, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    return d, u, v


def lathe(origin, axis, profile, n, mat, sides=None, caps=None,
          phase=0.0, closed=False):
    c = V(origin)
    d, u, v = axis_basis(axis)
    rings = []
    for dist, r in profile:
        rings.append([
            c + d*dist + (u*cos(phase + tau*i/n) +
                          v*sin(phase + tau*i/n))*r
            for i in range(n)
        ])
    loft(rings, mat, sides, caps, closed)


def rod(a, b, radius, mat, n=8, end_radius=None):
    a, b = V(a), V(b)
    length = (b - a).length
    lathe(a, b-a, [(0, radius),
                   (length, radius if end_radius is None else end_radius)],
          n, mat)


def hose(path, radius, mat, n=5):
    path = [V(p) for p in path]
    rings = []
    prev = None
    for i, p in enumerate(path):
        tangent = (path[min(i+1, len(path)-1)] -
                   path[max(0, i-1)]).normalized()
        if prev is None:
            _, u, v = axis_basis(tangent)
        else:
            u = prev - tangent * tangent.dot(prev)
            if u.length < 0.001:
                _, u, v = axis_basis(tangent)
            else:
                u.normalize()
                v = tangent.cross(u).normalized()
        prev = u.copy()
        rings.append([p + radius*(u*cos(tau*j/n) + v*sin(tau*j/n))
                      for j in range(n)])
    loft(rings, mat)


def planform(outline, bottom, top, mat, top_mat=None):
    lo = [(x, y, bottom) for x, y in outline]
    hi = [(x, y, top) for x, y in outline]
    loft([lo, hi], mat, caps=(mat, mat if top_mat is None else top_mat))


def arc_armor(cx, cy, start, end, ri, ro, z0, z1, mat, segments):
    rings = []
    for j in range(segments + 1):
        a = start + (end-start)*j/segments
        rings.append([
            (cx + r*cos(a), cy + r*sin(a), z)
            for r, z in ((ri, z0), (ro, z0), (ro, z1), (ri, z1))
        ])
    loft(rings, mat)


# ---------------------------------------------------------------------------
# Central monocoque and layered belly armour
# ---------------------------------------------------------------------------

# Cross sections run from the nose toward the tail.
def hull_section(y, half_width, bottom, top, cut):
    w = half_width
    k = cut
    return [
        (-w+k, y, bottom), (w-k, y, bottom),
        (w, y, bottom+k), (w, y, top-k),
        (w-k, y, top), (-w+k, y, top),
        (-w, y, top-k), (-w, y, bottom+k)
    ]


loft([
    hull_section(-0.232, 0.059, 0.085, 0.153, 0.013),
    hull_section(-0.172, 0.091, 0.061, 0.178, 0.021),
    hull_section(-0.069, 0.111, 0.050, 0.184, 0.022),
    hull_section( 0.089, 0.103, 0.054, 0.181, 0.021),
    hull_section( 0.174, 0.080, 0.073, 0.170, 0.018),
    hull_section( 0.222, 0.055, 0.093, 0.149, 0.012)
], armor, [
    [black, black, armor, edge, armor, edge, armor, black],
    [black, black, armor, armor, armor, armor, armor, black],
    [black, black, black, armor, armor, armor, black, black],
    [black, black, armor, armor, armor, armor, armor, black],
    [black, black, armor, edge, armor, edge, armor, black]
], (black, black))

slab((0, -0.008, 0.061), (0.151, 0.282, 0.045),
     0.029, black, 0.006, steel)

slab((0.009, -0.006, 0.041), (0.113, 0.226, 0.021),
     0.021, armor, 0.005, edge)

# A broad uninterrupted dorsal armour plate provides decal space.
loft([
    chamfer_rect(0, -0.012, 0.164, 0.185, 0.337, 0.038),
    chamfer_rect(0, -0.012, 0.183, 0.178, 0.328, 0.035),
    chamfer_rect(0, -0.012, 0.193, 0.149, 0.306, 0.030)
], armor, [black, armor], (black, armor))

# Split angular nose cheeks, with a recessed optical bay between them.
for s in (-1, 1):
    outline = [
        (s*0.041, -0.238), (s*0.063, -0.231),
        (s*0.096, -0.170), (s*0.101, -0.103),
        (s*0.072, -0.114), (s*0.043, -0.183)
    ]
    planform(outline, 0.131, 0.158, armor, teal)

    beam((s*0.056, -0.225, 0.164),
         (s*0.082, -0.165, 0.181),
         0.014, 0.009, teal, 0.024, 0.010)

    beam((s*0.068, -0.208, 0.139),
         (s*0.085, -0.177, 0.145),
         0.005, 0.006, cyan)

    # Flank armour, with a flat outer face for unit decals.
    beam((s*0.104, -0.100, 0.117),
         (s*0.103, 0.105, 0.119),
         0.019, 0.064, armor, 0.016, 0.059)

    beam((s*0.110, -0.092, 0.151),
         (s*0.109, 0.056, 0.154),
         0.010, 0.011, teal, 0.008, 0.010)

    # Rear exhaust recess and cooling vanes.
    box((s*0.081, 0.145, 0.126), (0.012, 0.068, 0.044), black)
    for j in range(4):
        y = 0.120 + j*0.015
        beam((s*0.089, y, 0.108), (s*0.089, y+0.009, 0.143),
             0.006, 0.006, edge)

# Rear equipment spine.
slab((0, 0.174, 0.166), (0.109, 0.089, 0.039),
     0.015, black, 0.005, armor)
box((0, 0.219, 0.138), (0.075, 0.009, 0.022), void)
for x in (-0.027, -0.009, 0.009, 0.027):
    box((x, 0.225, 0.138), (0.006, 0.006, 0.023), steel)


# ---------------------------------------------------------------------------
# Four tapered load-bearing arms, exposed wiring and guarded rotors
# ---------------------------------------------------------------------------

rotor_x = 0.278
rotor_y = 0.253
guard_radius = 0.172

for sx in (-1, 1):
    for sy in (-1, 1):
        cx, cy = sx*rotor_x, sy*rotor_y
        center = V((cx, cy, 0))
        root = V((sx*0.067, sy*0.078, 0.126))
        end = V((cx, cy, 0.125))
        direction = (end-root).normalized()
        lateral = V((-direction.y, direction.x, 0)).normalized()

        # Tapered boxed carbon spar, with a raised armoured backbone.
        beam(root, end, 0.071, 0.040, carbon, 0.032, 0.025)
        beam(root + V((0, 0, 0.018)),
             root.lerp(end, 0.79) + V((0, 0, 0.012)),
             0.049, 0.016, armor, 0.023, 0.010)

        beam(root.lerp(end, 0.08) + V((0, 0, 0.026)),
             root.lerp(end, 0.35) + V((0, 0, 0.024)),
             0.043, 0.008, teal, 0.028, 0.008)

        # Separate lower tension link.
        beam(root + lateral*0.029 - V((0, 0, 0.022)),
             end + lateral*0.008 - V((0, 0, 0.009)),
             0.012, 0.013, steel, 0.008, 0.010)

        # Power cable protected by the side of the spar.
        hose([
            root + lateral*0.036 + V((0, 0, 0.010)),
            root.lerp(end, 0.26) + lateral*0.032 + V((0, 0, 0.008)),
            root.lerp(end, 0.57) + lateral*0.025 + V((0, 0, 0.003)),
            root.lerp(end, 0.89) + lateral*0.018,
            end + lateral*0.014 + V((0, 0, 0.008))
        ], 0.0043, rubber, 5)

        # Open annular impact cage with chamfered upper outside edge.
        # The cardinal polygon vertices establish the exact overall envelope.
        lathe((cx, cy, 0), (0, 0, 1), [
            (0.147, 0.160),
            (0.147, guard_radius),
            (0.195, guard_radius),
            (0.203, 0.167),
            (0.203, 0.160)
        ], 32, armor, [black, armor, edge, armor, black],
              phase=0.0, closed=True)

        angle = math.atan2(cy, cx)

        # Replaceable armoured impact shoes integrated into the guard.
        # They lie inside its nominal outside radius.
        for offset in (-0.46, 0.46):
            a = angle + offset
            arc_armor(cx, cy, a-0.205, a+0.205,
                      0.1565, 0.1718, 0.150, 0.207, teal, 3)

        # Inner structural webbing remains below the blade plane.
        inward = angle + pi
        for k in (-1, 1):
            a = inward + k*2.04
            radial = V((cos(a), sin(a), 0))
            beam(center + radial*0.023 + V((0, 0, 0.130)),
                 center + radial*0.165 + V((0, 0, 0.151)),
                 0.014, 0.012, carbon, 0.010, 0.013)

        # Motor stator, thermal sleeve, exposed winding gap and rotor bell.
        lathe((cx, cy, 0), (0, 0, 1), [
            (0.105, 0.019),
            (0.111, 0.029),
            (0.132, 0.029),
            (0.136, 0.034),
            (0.148, 0.034),
            (0.151, 0.029),
            (0.163, 0.029),
            (0.166, 0.033),
            (0.179, 0.033),
            (0.184, 0.025)
        ], 12, black,
              [steel, black, edge, black, steel, copper, black, armor, edge],
              (black, black), phase=pi/12)

        # Three individually pitched, swept, solid propeller blades.
        spin = sx*sy
        rotor_phase = random.uniform(0.0, tau)
        for blade in range(3):
            a = rotor_phase + blade*tau/3
            radial = V((cos(a), sin(a), 0))
            tangent = V((-sin(a), cos(a), 0))*spin
            rings = []
            stations = (
                (0.015,  0.000, 0.014, 0.0060, 0.31),
                (0.045, -0.003, 0.033, 0.0050, 0.25),
                (0.091, -0.012, 0.031, 0.0040, 0.17),
                (0.134, -0.025, 0.022, 0.0033, 0.12),
                (0.148, -0.030, 0.011, 0.0028, 0.10)
            )
            for radius, sweep, chord, thickness, pitch in stations:
                c = center + radial*radius + tangent*sweep + V((0, 0, 0.185))
                chord_axis = tangent*cos(pitch) + V((0, 0, sin(pitch)))
                normal = V((0, 0, cos(pitch))) - tangent*sin(pitch)
                rings.append([
                    c + chord_axis*(x*chord) + normal*(z*thickness)
                    for x, z in ((-0.50, -0.35), (0.50, -0.35),
                                 (0.38, 0.55), (-0.34, 0.55))
                ])
            loft(rings, carbon, [black, carbon, carbon, carbon],
                 (black, carbon))

        # Propeller clamp and spindle.
        lathe((cx, cy, 0), (0, 0, 1), [
            (0.180, 0.020),
            (0.191, 0.020),
            (0.197, 0.013),
            (0.200, 0.009)
        ], 10, steel, [black, steel, edge], (black, steel))

        rod((cx, cy, 0.198), (cx, cy, 0.205), 0.0075, black, 6)

        # Small forward and aft position lamps on the guard lip.
        a = sy*pi/2
        arc_armor(cx, cy, a-0.108, a+0.108,
                  0.162, 0.167, 0.202, 0.205, cyan, 2)


# ---------------------------------------------------------------------------
# Recessed forward FPV camera
# ---------------------------------------------------------------------------

# Side pivots seat the optic between the two nose cheeks.
rod((-0.064, -0.221, 0.116), (0.064, -0.221, 0.116),
    0.020, steel, 10)

for s in (-1, 1):
    rod((s*0.047, -0.221, 0.116), (s*0.061, -0.221, 0.116),
        0.027, black, 10)
    rod((s*0.060, -0.221, 0.116), (s*0.066, -0.221, 0.116),
        0.013, edge, 8)

optic_origin = (0, -0.210, 0.118)
forward = (0, -1, 0)

lathe(optic_origin, forward, [
    (0.000, 0.041),
    (0.020, 0.047),
    (0.038, 0.047),
    (0.045, 0.040),
    (0.050, 0.040),
    (0.053, 0.035)
], 16, armor, [black, armor, edge, black, steel], (black, black))

lathe(optic_origin, forward, [
    (0.052, 0.0325),
    (0.056, 0.0325),
    (0.059, 0.0280)
], 16, glass, [steel, teal], (black, glass))

lathe(optic_origin, forward, [
    (0.0585, 0.024),
    (0.0610, 0.024),
    (0.0640, 0.020),
    (0.0650, 0.013)
], 16, eye, [black, cyan, eye], (glass, eye))

# Protective brow leaves the luminous aperture unobstructed.
beam((0, -0.202, 0.166), (0, -0.261, 0.166),
     0.108, 0.014, armor, 0.082, 0.009)


# ---------------------------------------------------------------------------
# Removable top battery cartridge, mounting cradle and connectors
# ---------------------------------------------------------------------------

slab((0, 0.020, 0.192), (0.149, 0.232, 0.019),
     0.016, rubber, 0.004, black)

slab((0, 0.020, 0.219), (0.131, 0.211, 0.058),
     0.015, black, 0.008, armor)

slab((0, 0.020, 0.247), (0.111, 0.181, 0.012),
     0.012, armor, 0.003, edge)

# The top surface between these retaining clamps is deliberately clean.
for y in (-0.047, 0.088):
    box((0, y, 0.255), (0.125, 0.016, 0.008), rubber)
    for s in (-1, 1):
        box((s*0.065, y, 0.227), (0.009, 0.016, 0.058), rubber)
        box((s*0.069, y, 0.208), (0.013, 0.023, 0.016), steel)

for s in (-1, 1):
    beam((s*0.063, -0.071, 0.232),
         (s*0.063, 0.112, 0.232),
         0.008, 0.020, teal)

# Front connector block and thin luminous charge-state window.
slab((0, -0.092, 0.216), (0.087, 0.026, 0.034),
     0.005, black, 0.003, steel)
box((0, -0.1055, 0.219), (0.060, 0.003, 0.010), glass)
box((0, -0.1075, 0.219), (0.047, 0.002, 0.004), cyan)

# Rear battery leads are routed around the service panel.
for s in (-1, 1):
    hose([
        (s*0.030, 0.119, 0.225),
        (s*0.035, 0.143, 0.224),
        (s*0.049, 0.153, 0.212),
        (s*0.051, 0.157, 0.190),
        (s*0.041, 0.148, 0.177)
    ], 0.0054, rubber if s == -1 else teal, 6)
    rod((s*0.030, 0.117, 0.225),
        (s*0.030, 0.131, 0.225), 0.009, steel, 8)


# ---------------------------------------------------------------------------
# Twin rear aerial stubs
# ---------------------------------------------------------------------------

for s in (-1, 1):
    a = V((s*0.046, 0.172, 0.177))
    b = V((s*0.070, 0.237, 0.273))
    d = (b-a).normalized()

    lathe(a, d, [
        (0.000, 0.014),
        (0.017, 0.014),
        (0.023, 0.010),
        (0.032, 0.010)
    ], 8, black, [steel, black, rubber])

    rod(a+d*0.026, b, 0.0056, rubber, 7, 0.0045)
    rod(b-d*0.021, b, 0.0070, black, 8)

    # Horizontal cap keeps the height envelope exactly at 280 mm.
    rod((b.x, b.y, 0.270), (b.x, b.y, 0.280),
        0.0055, rubber, 8)


# ---------------------------------------------------------------------------
# Starboard belly autocannon, on the vehicle's -X side
# ---------------------------------------------------------------------------

gun_x = -0.121
gun_z = 0.054

# Reinforced attachment and recoil cradle.
for y in (-0.117, 0.046):
    beam((-0.058, y, 0.082), (-0.122, y, 0.070),
         0.035, 0.033, steel, 0.029, 0.034)
    rod((-0.139, y, 0.068), (-0.096, y, 0.068),
        0.013, black, 8)

slab((gun_x, -0.062, 0.055), (0.064, 0.203, 0.067),
     0.012, armor, 0.006, edge)

# External feed cassette with a blank flat side.
slab((-0.156, -0.035, 0.055), (0.033, 0.111, 0.058),
     0.007, black, 0.004, armor)
box((-0.173, -0.035, 0.056), (0.004, 0.086, 0.038), armor)

# Longitudinal breech cover and locking rails.
beam((-0.121, 0.039, 0.090), (-0.121, -0.159, 0.090),
     0.043, 0.011, steel, 0.032, 0.011)
for s in (-1, 1):
    rod((gun_x+s*0.024, 0.025, 0.073),
        (gun_x+s*0.024, -0.186, 0.073),
        0.005, edge, 6)

# Stepped concentric barrel and heat shroud.
gun_origin = (gun_x, -0.145, gun_z)
lathe(gun_origin, forward, [
    (0.000, 0.026),
    (0.023, 0.026),
    (0.030, 0.021),
    (0.056, 0.021),
    (0.064, 0.017),
    (0.142, 0.017),
    (0.150, 0.013),
    (0.217, 0.013),
    (0.222, 0.016),
    (0.244, 0.016)
], 12, steel,
      [black, edge, armor, steel, black, edge, steel, black, steel],
      (black, black))

# Three heat-dissipation collars.
for dist in (0.074, 0.095, 0.116):
    rod((gun_x, -0.145-dist, gun_z),
        (gun_x, -0.145-dist-0.007, gun_z),
        0.0195, steel, 10)

# Hollow muzzle brake with a recessed dark bore.
lathe(gun_origin, forward, [
    (0.237, 0.016),
    (0.240, 0.020),
    (0.252, 0.020),
    (0.258, 0.017),
    (0.258, 0.009),
    (0.237, 0.009)
], 12, steel, [black, armor, edge, steel, void, black], closed=True)

rod((gun_x, -0.381, gun_z), (gun_x, -0.384, gun_z),
    0.0091, void, 12)

# Recoil cylinder and bright piston beneath the receiver.
rod((-0.109, -0.092, 0.032), (-0.109, -0.197, 0.032),
    0.010, black, 8)
rod((-0.109, -0.192, 0.032), (-0.109, -0.240, 0.032),
    0.0055, edge, 8)
beam((-0.109, -0.236, 0.032), (gun_x, -0.236, 0.053),
     0.012, 0.012, steel)

# Flexible actuator conduit.
hose([
    (-0.081, 0.064, 0.079),
    (-0.113, 0.081, 0.074),
    (-0.146, 0.069, 0.063),
    (-0.149, 0.043, 0.052),
    (-0.143, 0.024, 0.051)
], 0.005, rubber, 5)


# ---------------------------------------------------------------------------
# Landing skids and lower reinforcement
# ---------------------------------------------------------------------------

for s in (-1, 1):
    x = s*0.065

    # Flat soles establish the ground plane at exactly z = 0.
    slab((x, -0.002, 0.007), (0.021, 0.208, 0.014),
         0.008, rubber)

    beam((x, -0.100, 0.010), (x, -0.129, 0.026),
         0.021, 0.012, rubber, 0.016, 0.010)
    beam((x, 0.096, 0.010), (x, 0.122, 0.024),
         0.021, 0.012, rubber, 0.016, 0.010)

    for sy in (-1, 1):
        beam((x, sy*0.087, 0.011),
             (s*0.047, sy*0.063, 0.051),
             0.019, 0.014, steel, 0.024, 0.016)

# Small recessed air intake in the lower nose.
slab((0, -0.169, 0.076), (0.081, 0.072, 0.021),
     0.011, black)
box((0, -0.206, 0.075), (0.055, 0.004, 0.011), void)


# ---------------------------------------------------------------------------
# Remaining budget goes to service fasteners and mechanical detail.
# ---------------------------------------------------------------------------

def fastener(x, y, z, radius=0.005):
    if triangle_count + 20 <= 7000:
        rod((x, y, z-0.002), (x, y, z+0.002),
            radius, edge, 6)


for s in (-1, 1):
    for y in (-0.143, -0.093, 0.134):
        fastener(s*0.063, y, 0.193, 0.0045)

    for y in (-0.047, 0.088):
        fastener(s*0.053, y, 0.259, 0.004)

    for sy in (-1, 1):
        root = V((s*0.067, sy*0.078, 0.126))
        end = V((s*rotor_x, sy*rotor_y, 0.125))
        p = root.lerp(end, 0.22)
        fastener(p.x, p.y, 0.156, 0.0055)

for y in (-0.134, -0.076, -0.018, 0.021):
    if triangle_count + 20 <= 7000:
        rod((-0.153, y, 0.065), (-0.157, y, 0.065),
            0.004, edge, 6)


# ---------------------------------------------------------------------------
# Assemble the static asset, orient every disconnected solid consistently,
# and verify the final evaluated triangle count.
# ---------------------------------------------------------------------------

assert triangle_count <= 7000, "Triangle budget exceeded: %d" % triangle_count

mesh = bpy.data.meshes.new("player_drone")
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in materials:
    mesh.materials.append(mat)

for poly, mat_index in zip(mesh.polygons, face_materials):
    poly.material_index = mat_index
    poly.use_smooth = False

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Signed volume is checked separately for each closed component.
pending = set(bm.faces)
while pending:
    seed = pending.pop()
    component = [seed]
    stack = [seed]
    while stack:
        f = stack.pop()
        for e in f.edges:
            for other in e.link_faces:
                if other in pending:
                    pending.remove(other)
                    component.append(other)
                    stack.append(other)

    anchor = component[0].verts[0].co.copy()
    volume6 = 0.0
    for f in component:
        points = [v.co - anchor for v in f.verts]
        for i in range(1, len(points)-1):
            volume6 += points[0].dot(points[i].cross(points[i+1]))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 7000

obj = bpy.data.objects.new("player_drone", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.context.view_layer.update()
