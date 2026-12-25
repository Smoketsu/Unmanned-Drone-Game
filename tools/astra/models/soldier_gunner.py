import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)

PI = math.pi
TAU = 2.0 * PI
MAX_TRIS = 2900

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
    "Shin_L":     (0.110,-0.180, 0.509),
    "Foot_L":     (0.120,-0.160, 0.090),
    "Weapon":     (-0.130,-0.080, 1.430),
}

J = {name: Vector(point) for name, point in J.items()}


# ============================================================
# Materials
# ============================================================

def surface(name, base, shadow, exposed, metallic, roughness,
            scale=19.0, vertical=0.5, grain=0.08,
            armour=False, edge=False):

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metallic
    mat.roughness = roughness

    nt = mat.node_tree
    nt.nodes.clear()

    def node(kind, x, y):
        n = nt.nodes.new(kind)
        n.location = (x, y)
        return n

    def link(a, output, b, socket):
        nt.links.new(a.outputs[output], b.inputs[socket])

    def noise(source, socket, frequency, detail, rough, x, y):
        n = node("ShaderNodeTexNoise", x, y)
        n.noise_dimensions = '3D'
        n.inputs["Scale"].default_value = frequency
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        link(source, socket, n, "Vector")
        return n

    def ramp(source, socket, stops, x, y):
        n = node("ShaderNodeValToRGB", x, y)
        r = n.color_ramp
        r.interpolation = 'EASE'
        r.elements[0].position = stops[0][0]
        r.elements[0].color = (*stops[0][1], 1.0)
        r.elements[1].position = stops[-1][0]
        r.elements[1].color = (*stops[-1][1], 1.0)

        for position, color in stops[1:-1]:
            element = r.elements.new(position)
            element.color = (*color, 1.0)

        link(source, socket, n, "Fac")
        return n

    def mask(source, socket, low, high, x, y):
        return ramp(source, socket, [
            (low, (0.0, 0.0, 0.0)),
            (high, (1.0, 1.0, 1.0)),
        ], x, y)

    def mix(factor, factor_socket, first, first_socket,
            color, x, y):
        n = node("ShaderNodeMixRGB", x, y)
        n.blend_type = 'MIX'
        link(factor, factor_socket, n, 0)
        link(first, first_socket, n, 1)
        n.inputs[2].default_value = (*color, 1.0)
        return n

    def operation(kind, a, a_socket, b, b_socket, x, y):
        n = node("ShaderNodeMath", x, y)
        n.operation = kind
        link(a, a_socket, n, 0)
        link(b, b_socket, n, 1)
        return n

    def stretch(source, factors, x, y):
        n = node("ShaderNodeVectorMath", x, y)
        n.operation = 'MULTIPLY'
        n.inputs[1].default_value = factors
        link(source, "Position", n, 0)
        return n

    bsdf = node("ShaderNodeBsdfPrincipled", 1390, 180)
    output = node("ShaderNodeOutputMaterial", 1680, 180)
    link(bsdf, "BSDF", output, "Surface")

    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Emission Color"].default_value = (0, 0, 0, 1)
    bsdf.inputs["Emission Strength"].default_value = 0.0

    geo = node("ShaderNodeNewGeometry", -1650, 200)

    streak_vector = stretch(
        geo, (1.0, 1.0, vertical), -1450, 600
    )

    macro = noise(
        streak_vector, 0, scale, 3.0, 0.60, -1220, 600
    )

    fine = noise(
        geo, "Position", 118.0, 2.5, 0.60, -1220, 180
    )

    grain_noise = noise(
        geo, "Position", 330.0, 2.0, 0.55, -1220, -100
    )

    middle = tuple(
        base[i]*0.83 + shadow[i]*0.17
        for i in range(3)
    )

    highlight = tuple(
        min(1.0, value*1.13) for value in base
    )

    paint = ramp(macro, "Fac", [
        (0.235, shadow),
        (0.405, middle),
        (0.535, base),
        (0.750, highlight),
    ], -960, 610)

    finish = paint
    finish_socket = "Color"

    if armour:
        # Broad soot deposits with sparse irregular paint loss.
        soot_noise = noise(
            geo, "Position", 12.5, 3.5, 0.63, -1210, -400
        )

        soot_mask = mask(
            soot_noise, "Fac", 0.605, 0.760, -950, -390
        )

        finish = mix(
            soot_mask, "Color", finish, finish_socket,
            (0.012, 0.011, 0.010), -680, 570
        )
        finish_socket = 0

        damage_noise = noise(
            geo, "Position", 54.0, 2.5, 0.62, -1210, -670
        )

        damage_mask = mask(
            damage_noise, "Fac",
            0.545 if edge else 0.660,
            0.665 if edge else 0.750,
            -950, -660
        )

        finish = mix(
            damage_mask, "Color", finish, 0,
            (0.006, 0.008, 0.009), -430, 540
        )

        # Directional scratches are broken into isolated lengths.
        scratch_vector = stretch(
            geo, (0.095, 0.135, 1.0), -1450, -950
        )

        scratch_noise = noise(
            scratch_vector, 0, 370.0, 1.5, 0.54, -1210, -950
        )

        scratch_lines = mask(
            scratch_noise, "Fac", 0.683, 0.735,
            -950, -940
        )

        scratch_breakup = mask(
            fine, "Fac", 0.515, 0.655,
            -690, -730
        )

        scratches = operation(
            'MULTIPLY',
            scratch_lines, "Color", scratch_breakup, "Color",
            -430, -790
        )

        chips = operation(
            'MULTIPLY',
            fine, "Fac", grain_noise, "Fac",
            -910, 60
        )

        chip_mask = mask(
            chips, 0,
            0.410 if edge else 0.470,
            0.493 if edge else 0.550,
            -650, 70
        )

        bare = operation(
            'MAXIMUM',
            chip_mask, "Color", scratches, 0,
            -180, -120
        )

        finish = mix(
            bare, 0, finish, 0,
            exposed, 110, 445
        )

        metal_range = node("ShaderNodeMapRange", 560, 160)
        metal_range.inputs["From Min"].default_value = 0.0
        metal_range.inputs["From Max"].default_value = 1.0
        metal_range.inputs["To Min"].default_value = metallic
        metal_range.inputs["To Max"].default_value = 0.92
        link(bare, 0, metal_range, "Value")
        link(metal_range, "Result", bsdf, "Metallic")

    link(finish, finish_socket, bsdf, "Base Color")

    rough = node("ShaderNodeMapRange", 310, -230)
    rough.inputs["From Min"].default_value = 0.20
    rough.inputs["From Max"].default_value = 0.80
    rough.inputs["To Min"].default_value = max(
        0.16, roughness-0.085
    )
    rough.inputs["To Max"].default_value = min(
        0.96, roughness+0.085
    )
    link(fine, "Fac", rough, "Value")

    if armour:
        worn = node("ShaderNodeMixRGB", 770, -80)
        worn.blend_type = 'MIX'
        worn.inputs[2].default_value = (0.29, 0.29, 0.29, 1)
        link(bare, 0, worn, 0)
        link(rough, "Result", worn, 1)
        link(worn, 0, bsdf, "Roughness")
    else:
        link(rough, "Result", bsdf, "Roughness")

    bump = node("ShaderNodeBump", 970, -330)
    bump.inputs["Strength"].default_value = grain
    bump.inputs["Distance"].default_value = 0.00045
    link(grain_noise, "Fac", bump, "Height")
    link(bump, "Normal", bsdf, "Normal")

    return mat


def emitter():
    mat = bpy.data.materials.new("Gunner | Red combat optics")
    mat.use_nodes = True
    mat.diffuse_color = (1.0, 0.004, 0.002, 1.0)

    nt = mat.node_tree
    nt.nodes.clear()

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    output = nt.nodes.new("ShaderNodeOutputMaterial")
    output.location = (310, 0)

    bsdf.inputs["Base Color"].default_value = (
        0.78, 0.002, 0.001, 1
    )
    bsdf.inputs["Metallic"].default_value = 0.16
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Emission Color"].default_value = (
        8.0, 0.015, 0.004, 1
    )
    bsdf.inputs["Emission Strength"].default_value = 1.0

    nt.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


RUST = surface(
    "Gunner | Burnt iron armour",
    (0.150, 0.036, 0.013),
    (0.035, 0.011, 0.006),
    (0.320, 0.332, 0.328),
    0.57, 0.53, 16.0, 0.30, 0.085,
    armour=True
)

OXIDE = surface(
    "Gunner | Blackened burnt umber",
    (0.078, 0.020, 0.009),
    (0.017, 0.006, 0.004),
    (0.271, 0.285, 0.281),
    0.63, 0.57, 20.0, 0.34, 0.080,
    armour=True
)

EDGE = surface(
    "Gunner | Chipped black plate edges",
    (0.023, 0.026, 0.028),
    (0.007, 0.008, 0.009),
    (0.365, 0.376, 0.369),
    0.74, 0.46, 29.0, 0.48, 0.080,
    armour=True, edge=True
)

BLACK = surface(
    "Gunner | Carbon black armoured steel",
    (0.040, 0.047, 0.053),
    (0.012, 0.015, 0.017),
    (0.241, 0.254, 0.249),
    0.72, 0.46, 24.0, 0.44, 0.065,
    armour=True
)

STEEL = surface(
    "Gunner | Exposed gunmetal",
    (0.125, 0.141, 0.151),
    (0.038, 0.045, 0.051),
    (0.390, 0.398, 0.391),
    0.88, 0.37, 32.0, 0.65, 0.065
)

CLOTH = surface(
    "Gunner | Ballistic undersuit",
    (0.033, 0.038, 0.037),
    (0.014, 0.017, 0.016),
    (0.074, 0.072, 0.062),
    0.03, 0.85, 47.0, 0.95, 0.14
)

RUBBER = surface(
    "Gunner | Sealed black elastomer",
    (0.017, 0.020, 0.022),
    (0.006, 0.008, 0.009),
    (0.049, 0.047, 0.042),
    0.05, 0.76, 39.0, 0.90, 0.085
)

LINK = surface(
    "Gunner | Oiled ammunition links",
    (0.194, 0.113, 0.052),
    (0.051, 0.031, 0.017),
    (0.338, 0.272, 0.181),
    0.81, 0.43, 34.0, 0.65, 0.065
)

SOOT = surface(
    "Gunner | Carbon fouling",
    (0.007, 0.009, 0.011),
    (0.002, 0.002, 0.003),
    (0.027, 0.030, 0.032),
    0.32, 0.75, 38.0, 0.90, 0.045
)

RED = emitter()


# ============================================================
# Closed mesh construction
# ============================================================

class Part:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.materials = []
        self.indices = []
        self.smoothing = []

    def vertex(self, point):
        self.vertices.append(tuple(Vector(point)-J[self.name]))
        return len(self.vertices)-1

    def face(self, vertices, material, smooth=False):
        if material not in self.materials:
            self.materials.append(material)

        self.faces.append(tuple(vertices))
        self.indices.append(self.materials.index(material))
        self.smoothing.append(smooth)

    def solid(self, rings, material, sides=None, end=None,
              smooth=False, borders=None):

        n = len(rings[0])

        assert n >= 3
        assert len(rings) >= 2
        assert all(len(r) == n for r in rings)

        if sides is not None:
            assert len(sides) == len(rings)-1

        ids = [
            [self.vertex(point) for point in points]
            for points in rings
        ]

        self.face(reversed(ids[0]), material)

        for k in range(len(ids)-1):
            band_material = material if sides is None else sides[k]

            for i in range(n):
                j = (i+1) % n

                side_material = band_material

                if borders is not None and i in borders:
                    side_material = borders[i]

                self.face(
                    (ids[k][i], ids[k][j],
                     ids[k+1][j], ids[k+1][i]),
                    side_material, smooth
                )

        self.face(
            ids[-1], end if end is not None else material
        )

    def tris(self):
        return sum(len(face)-2 for face in self.faces)

    def finish(self):
        mesh = bpy.data.meshes.new("soldier_gunner_"+self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        for material in self.materials:
            mesh.materials.append(material)

        for poly, index, smooth in zip(
                mesh.polygons, self.indices, self.smoothing):
            poly.material_index = index
            poly.use_smooth = smooth

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.normal_update()

        bmesh.ops.recalc_face_normals(
            bm, faces=list(bm.faces)
        )

        bmesh.ops.triangulate(
            bm,
            faces=list(bm.faces),
            quad_method='BEAUTY',
            ngon_method='BEAUTY'
        )

        bm.normal_update()

        assert all(e.is_manifold for e in bm.edges), self.name
        assert all(f.calc_area() > 1.0e-11 for f in bm.faces), self.name

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new("Bone_"+self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = J[self.name]

        obj["asset"] = "soldier_gunner"
        obj["bone"] = self.name

        return obj


P = {name: Part(name) for name in J}


def tri_count():
    return sum(part.tris() for part in P.values())


def room(count):
    return tri_count()+count <= MAX_TRIS


def basis(direction, hint=(1, 0, 0)):
    w = Vector(direction).normalized()

    for candidate in (hint, (0, 1, 0), (0, 0, 1)):
        u = Vector(candidate)
        u -= w*u.dot(w)

        if u.length > 0.00001:
            u.normalize()
            v = w.cross(u).normalized()
            return u, v, w

    raise ValueError("Invalid axial direction")


def circle(n, phase=0.0):
    return [
        (math.cos(phase+i*TAU/n), math.sin(phase+i*TAU/n))
        for i in range(n)
    ]


RECT = [
    (-1, -1), (1, -1), (1, 1), (-1, 1)
]

HEX = [
    (-0.69, -1.0), (0.69, -1.0),
    (1.0, 0.0), (0.69, 1.0),
    (-0.69, 1.0), (-1.0, 0.0)
]

OCT = [
    (-0.73, -1.0), (0.73, -1.0),
    (1.0, -0.64), (1.0, 0.64),
    (0.73, 1.0), (-0.73, 1.0),
    (-1.0, 0.64), (-1.0, -0.64)
]


def ring(center, u, v, rx, ry, shape):
    center = Vector(center)

    return [
        center+u*(rx*x)+v*(ry*y)
        for x, y in shape
    ]


def fit_ring(points, xmin=-0.329, xmax=0.329, ymax=0.199):
    center = sum(points, Vector((0, 0, 0)))/len(points)

    min_x = min(p.x for p in points)
    max_x = max(p.x for p in points)
    max_y = max(p.y for p in points)

    if min_x < xmin:
        factor = (center.x-xmin)/max(1.0e-9, center.x-min_x)

        for p in points:
            if p.x < center.x:
                p.x = center.x+(p.x-center.x)*factor

    if max_x > xmax:
        factor = (xmax-center.x)/max(1.0e-9, max_x-center.x)

        for p in points:
            if p.x > center.x:
                p.x = center.x+(p.x-center.x)*factor

    if max_y > ymax:
        factor = (ymax-center.y)/max(1.0e-9, max_y-center.y)

        for p in points:
            if p.y > center.y:
                p.y = center.y+(p.y-center.y)*factor

    return points


def loft(bone, levels, material, shape=OCT, sides=None,
         end=None, smooth=False, borders=None):

    u = Vector((1, 0, 0))
    v = Vector((0, 1, 0))

    rings = [
        ring((x, y, z), u, v, rx, ry, shape)
        for z, x, y, rx, ry in levels
    ]

    P[bone].solid(
        rings, material, sides, end, smooth, borders
    )


def axial(bone, a, b, levels, material, shape=None, n=8,
          phase=0.0, hint=(1, 0, 0), sides=None,
          end=None, smooth=False, restrict=False, borders=None):

    a, b = Vector(a), Vector(b)
    u, v, w = basis(b-a, hint)

    if shape is None:
        shape = circle(n, phase)

    rings = []

    for data in levels:
        t, rx, ry = data[:3]
        dx = data[3] if len(data) > 3 else 0.0
        dy = data[4] if len(data) > 4 else 0.0

        center = a.lerp(b, t)+dx*u+dy*v
        points = ring(center, u, v, rx, ry, shape)

        if restrict:
            fit_ring(points)

        rings.append(points)

    P[bone].solid(
        rings, material, sides, end, smooth, borders
    )


def cylinder(bone, a, b, radius, material, n=6,
             end=None, phase=0.0, smooth=False, restrict=False):

    axial(
        bone, a, b,
        [(0, radius, radius), (1, radius, radius)],
        material, n=n, phase=phase, end=end,
        smooth=smooth, restrict=restrict
    )


def box(bone, center, size, material, axes=None):
    if axes is None:
        axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))

    x, y, z = [Vector(axis).normalized() for axis in axes]

    center = Vector(center)
    rx, ry, rz = [value*0.5 for value in size]

    P[bone].solid([
        ring(center-z*rz, x, y, rx, ry, RECT),
        ring(center+z*rz, x, y, rx, ry, RECT)
    ], material)


def beam(bone, a, b, width, depth, material, hint=(1, 0, 0)):
    a, b = Vector(a), Vector(b)

    box(
        bone, (a+b)*0.5,
        (width, depth, (b-a).length),
        material, basis(b-a, hint)
    )


def limb(bone, next_bone, start_radius, end_radius, material):
    a = J[bone]
    b = J[next_bone]
    length = (b-a).length

    u, v, w = basis(b-a)

    levels = [
        (-0.030, 0.68),
        (0.008, 1.00),
        (length-0.008, 0.99),
        (length+0.030, 0.68),
    ]

    rings = []

    for distance, scale in levels:
        t = min(1.0, max(0.0, distance/length))

        rx = (start_radius[0]*(1-t)+end_radius[0]*t)*scale
        ry = (start_radius[1]*(1-t)+end_radius[1]*t)*scale

        points = ring(
            a+w*distance, u, v, rx, ry,
            circle(6, PI/6)
        )

        fit_ring(points)
        rings.append(points)

    P[bone].solid(rings, material, smooth=True)


def armour(bone, next_bone, levels, material,
           shape=HEX, sides=None, end=None, borders=None):

    axial(
        bone, J[bone], J[next_bone],
        levels, material, shape=shape,
        sides=sides, end=end, restrict=True,
        borders=borders
    )


# ============================================================
# Pelvis and wide armoured belt
# ============================================================

loft("Hips", [
    (0.842, 0.000, 0.004, 0.166, 0.115),
    (0.932, 0.000, 0.000, 0.198, 0.141),
    (1.082, 0.000, 0.000, 0.168, 0.120),
], CLOTH)

loft("Hips", [
    (0.940, 0.000,-0.004, 0.192, 0.138),
    (0.958, 0.000,-0.005, 0.211, 0.151),
    (1.048, 0.000,-0.005, 0.207, 0.149),
    (1.069, 0.000,-0.003, 0.188, 0.135),
], EDGE, OCT, sides=[EDGE, BLACK, EDGE], end=EDGE)

loft("Hips", [
    (0.837, 0.000,-0.107, 0.060, 0.035),
    (0.954, 0.000,-0.125, 0.102, 0.044),
    (1.035, 0.000,-0.134, 0.113, 0.036),
], OXIDE, HEX, sides=[OXIDE, RUST], end=EDGE)

for s in (-1, 1):
    loft("Hips", [
        (0.904, s*0.165,-0.017, 0.045, 0.090),
        (1.034, s*0.170,-0.015, 0.050, 0.105),
    ], OXIDE, HEX, end=EDGE)


# ============================================================
# Abdomen, thoracic shell and enclosed high collar
# ============================================================

loft("Spine", [
    (1.027, 0.000, 0.000, 0.164, 0.119),
    (1.137, 0.000,-0.002, 0.176, 0.128),
    (1.253, 0.000,-0.006, 0.191, 0.139),
], CLOTH, HEX)

loft("Spine", [
    (1.052, 0.000,-0.089, 0.159, 0.053),
    (1.139, 0.000,-0.094, 0.176, 0.063),
    (1.225, 0.000,-0.096, 0.181, 0.061),
], EDGE, HEX, sides=[BLACK, OXIDE], end=EDGE)

# The main thoracic shell measures 440 by 300 mm.
loft("Chest", [
    (1.187, 0.000,-0.004, 0.182, 0.128),
    (1.283, 0.000,-0.008, 0.216, 0.148),
    (1.417, 0.000,-0.008, 0.220, 0.150),
    (1.485, 0.000,-0.004, 0.176, 0.127),
], BLACK, OCT, sides=[EDGE, BLACK, EDGE], end=BLACK)

# Continuous frontal breastplate with flat decal space.
loft("Chest", [
    (1.201, 0.000,-0.107, 0.157, 0.045),
    (1.237, 0.000,-0.108, 0.181, 0.050),
    (1.358, 0.000,-0.105, 0.207, 0.053),
    (1.447, 0.000,-0.085, 0.185, 0.058),
], EDGE, OCT, sides=[EDGE, RUST, OXIDE], end=EDGE,
    borders={1: EDGE, 3: EDGE, 5: EDGE, 7: EDGE})

# Collar reaches under the chin and behind the helmet skirt.
loft("Chest", [
    (1.411, 0.000, 0.000, 0.185, 0.131),
    (1.482,-0.015,-0.006, 0.180, 0.137),
    (1.565,-0.041,-0.013, 0.150, 0.123),
], EDGE, OCT, sides=[OXIDE, BLACK], end=EDGE)

for s in (-1, 1):
    loft("Chest", [
        (1.439, s*0.129, 0.013, 0.053, 0.104),
        (1.535, s*0.127, 0.020, 0.044, 0.094),
        (1.580, s*0.116, 0.032, 0.035, 0.068),
    ], EDGE, HEX, sides=[RUST, OXIDE], end=EDGE)

# Rear ammunition box with chamfered shoulders and a broad lid.
loft("Chest", [
    (1.083, 0.000, 0.141, 0.148, 0.046),
    (1.125, 0.000, 0.143, 0.181, 0.056),
    (1.448, 0.000, 0.143, 0.181, 0.056),
    (1.491, 0.000, 0.139, 0.153, 0.050),
], EDGE, HEX, sides=[EDGE, OXIDE, BLACK], end=EDGE)

box("Chest", (0.000, 0.184, 1.286),
    (0.243, 0.032, 0.252), BLACK)

box("Chest", (-0.173, 0.131, 1.425),
    (0.078, 0.108, 0.119), STEEL)


# ============================================================
# Upper arms, pauldrons and layered forearm armour
# ============================================================

for side, s in [("R", -1), ("L", 1)]:
    upper = "UpperArm_"+side
    fore = "ForeArm_"+side
    hand = "Hand_"+side

    limb(
        upper, fore,
        (0.106, 0.103), (0.086, 0.085), CLOTH
    )

    limb(
        fore, hand,
        (0.097, 0.096), (0.068, 0.065), RUBBER
    )

    loft(upper, [
        (1.279, s*0.229,-0.023, 0.092, 0.116),
        (1.323, s*0.224,-0.017, 0.105, 0.141),
        (1.417, s*0.213,-0.005, 0.116, 0.149),
        (1.492, s*0.201, 0.000, 0.118, 0.136),
        (1.543, s*0.190, 0.002, 0.075, 0.089),
    ], EDGE, circle(8), sides=[EDGE, OXIDE, RUST, RUST],
        end=OXIDE)

    armour(fore, hand, [
        (-0.040, 0.085, 0.087, 0.000, 0.000),
        (0.135, 0.108, 0.106, 0.000, 0.000),
        (0.355, 0.105, 0.104, 0.000, 0.000),
        (0.890, 0.073, 0.073, 0.000, 0.000),
    ], EDGE, HEX, sides=[EDGE, OXIDE, BLACK], end=EDGE)

    armour(fore, hand, [
        (0.242, 0.082, 0.043, s*0.012, 0.062),
        (0.415, 0.087, 0.046, s*0.011, 0.067),
        (0.812, 0.063, 0.034, s*0.008, 0.047),
    ], EDGE, HEX, sides=[EDGE, RUST], end=EDGE)


def fist(bone, grip, tip, radius):
    wrist = J[bone]
    end = Vector(grip)+Vector(tip).normalized()*0.036

    axial(bone, wrist, end, [
        (-0.30, 0.048, 0.048),
        (0.59, radius, radius*0.98),
        (1.00, radius*0.84, radius*0.89),
    ], RUBBER, shape=HEX, sides=[RUBBER, BLACK], end=BLACK)


fist("Hand_R", (-0.130,-0.310,1.340), (0,-1,0.1), 0.058)
fist("Hand_L", (-0.100,-0.480,1.360), (-0.3,-1,0.1), 0.060)


# ============================================================
# Heavy thighs, layered greaves and reinforced boots
# ============================================================

for side, s in [("R", -1), ("L", 1)]:
    thigh = "Thigh_"+side
    shin = "Shin_"+side
    foot = "Foot_"+side

    limb(
        thigh, shin,
        (0.137, 0.140), (0.109, 0.112), CLOTH
    )

    limb(
        shin, foot,
        (0.112, 0.114), (0.084, 0.081), CLOTH
    )

    armour(thigh, shin, [
        (0.045, 0.115, 0.080, s*0.018, 0.056),
        (0.165, 0.129, 0.089, s*0.020, 0.063),
        (0.695, 0.114, 0.078, s*0.017, 0.062),
        (0.843, 0.094, 0.060, s*0.012, 0.055),
    ], EDGE, HEX, sides=[EDGE, RUST, OXIDE], end=EDGE)

    # Outboard shell wraps farther around the rear of the thigh.
    armour(thigh, shin, [
        (0.145, 0.047, 0.105, s*0.094,-0.013),
        (0.695, 0.040, 0.086, s*0.087,-0.010),
    ], BLACK, HEX, end=EDGE)

    armour(shin, foot, [
        (-0.183, 0.088, 0.060, 0.000, 0.063),
        (0.002, 0.115, 0.081, 0.000, 0.074),
        (0.201, 0.096, 0.067, 0.000, 0.065),
    ], EDGE, HEX, sides=[RUST, OXIDE], end=EDGE)

    # Greave wraps around the calf instead of stopping at the shin.
    armour(shin, foot, [
        (0.125, 0.099, 0.100, 0.000, 0.020),
        (0.298, 0.110, 0.111, 0.000, 0.021),
        (0.737, 0.091, 0.088, 0.000, 0.017),
        (0.903, 0.077, 0.070, 0.000, 0.016),
    ], EDGE, HEX, sides=[EDGE, BLACK, OXIDE], end=EDGE)

    armour(shin, foot, [
        (0.262, 0.076, 0.033, 0.000, 0.100),
        (0.689, 0.060, 0.027, 0.000, 0.081),
    ], RUST, HEX, end=EDGE)

    ankle = J[foot]
    x, y = ankle.x, ankle.y
    heel = min(0.199, y+0.094)
    toe = y-0.226

    def boot_ring(z, front, rear, width, rear_width):
        return [
            (x-width*0.72, front, z),
            (x+width*0.72, front, z),
            (x+width, front+0.043, z),
            (x+rear_width, rear-0.023, z),
            (x+rear_width*0.73, rear, z),
            (x-rear_width*0.73, rear, z),
            (x-rear_width, rear-0.023, z),
            (x-width, front+0.043, z),
        ]

    P[foot].solid([
        boot_ring(0.000, toe, heel, 0.097, 0.084),
        boot_ring(0.043, toe, heel, 0.098, 0.085),
        boot_ring(0.094, toe+0.012, heel-0.001, 0.094, 0.082),
        boot_ring(0.136, y-0.117, heel-0.003, 0.085, 0.078),
        boot_ring(0.182, y-0.082, heel-0.007, 0.079, 0.073),
    ], RUBBER, sides=[RUBBER, EDGE, BLACK, OXIDE], end=EDGE)


# ============================================================
# Enclosed helmet and paired luminous optics
# ============================================================

# Continuous neck and skull core closes the helmet from below.
# The anatomical chin and crown remain 230 mm apart.
loft("Head", [
    (1.467,-0.016,-0.016, 0.082, 0.078),
    (1.540,-0.074,-0.061, 0.082, 0.087),
    (1.641,-0.092,-0.061, 0.096, 0.106),
    (1.770,-0.086,-0.037, 0.059, 0.065),
], RUBBER, HEX, sides=[RUBBER, BLACK, BLACK], end=BLACK)

loft("Head", [
    (1.610,-0.090,-0.042, 0.106, 0.110),
    (1.655,-0.091,-0.060, 0.116, 0.136),
    (1.722,-0.088,-0.044, 0.115, 0.124),
    (1.775,-0.085,-0.032, 0.090, 0.096),
    (1.800,-0.082,-0.028, 0.052, 0.055),
], EDGE, OCT, sides=[EDGE, OXIDE, RUST, RUST], end=OXIDE)

loft("Head", [
    (1.556,-0.093,-0.125, 0.084, 0.052),
    (1.648,-0.093,-0.134, 0.103, 0.056),
], SOOT, OCT)

loft("Head", [
    (1.524,-0.083,-0.105, 0.060, 0.052),
    (1.554,-0.089,-0.141, 0.069, 0.059),
    (1.590,-0.094,-0.151, 0.060, 0.047),
], EDGE, HEX, sides=[BLACK, STEEL], end=EDGE)

LENS_RADIUS = 0.0275

for x in (-0.130, -0.056):
    cylinder(
        "Head",
        (x,-0.163,1.603),
        (x,-0.199,1.603),
        0.0355, EDGE, n=8
    )

    cylinder(
        "Head",
        (x,-0.197,1.603),
        (x,-0.209,1.603),
        LENS_RADIUS, RED, n=12, end=RED
    )

for s in (-1, 1):
    x = -0.090+s*0.091

    cylinder(
        "Head",
        (x,-0.040,1.632),
        (x+s*0.026,-0.040,1.632),
        0.050, OXIDE, n=6, end=EDGE
    )


# ============================================================
# Rotary machine gun
# ============================================================

W = "Weapon"
GX = -0.130
GZ = 1.430


def gun(y0, y1, levels, material, shape=OCT,
        sides=None, end=None):

    axial(
        W, (GX, y0, GZ), (GX, y1, GZ),
        levels, material, shape=shape,
        sides=sides, end=end
    )


gun(-0.080, -0.268, [
    (0.000, 0.064, 0.081),
    (0.260, 0.062, 0.073),
    (1.000, 0.050, 0.056),
], BLACK, HEX, sides=[RUBBER, BLACK])

gun(-0.218, -0.597, [
    (0.000, 0.064, 0.063),
    (0.130, 0.082, 0.080),
    (0.785, 0.082, 0.080),
    (1.000, 0.073, 0.072),
], BLACK, OCT, sides=[STEEL, BLACK, OXIDE], end=EDGE)

beam(
    W, (GX,-0.293,1.389),
    (GX,-0.325,1.277), 0.044, 0.055, RUBBER
)

beam(
    W, (-0.107,-0.464,1.398),
    (-0.100,-0.491,1.313), 0.048, 0.055, BLACK
)

# Deep receiver overlaps the incoming ammunition belt.
box(W, (-0.222,-0.340,1.411),
    (0.066, 0.125, 0.112), OXIDE)

# Transverse drum with a positive connection to the receiver.
axial(W, (-0.234,-0.407,1.256),
      (-0.029,-0.407,1.256), [
          (0.000, 0.099, 0.099),
          (0.120, 0.115, 0.115),
          (0.880, 0.115, 0.115),
          (1.000, 0.099, 0.099),
      ], BLACK, n=8, hint=(0,1,0),
      sides=[EDGE, OXIDE, BLACK], end=EDGE)

cylinder(
    W, (-0.230,-0.407,1.256),
    (-0.249,-0.407,1.256),
    0.076, BLACK, n=6
)

box(W, (GX,-0.406,1.363),
    (0.134,0.097,0.066), BLACK)

gun(-0.548, -0.916, [
    (0.000, 0.074, 0.074),
    (0.105, 0.094, 0.094),
    (0.745, 0.094, 0.094),
    (0.850, 0.100, 0.100),
    (1.000, 0.100, 0.100),
], STEEL, circle(8, PI/8),
    sides=[BLACK, STEEL, EDGE, OXIDE], end=SOOT)


def barrel(x, z, radius, bore_radius):
    part = P[W]
    shape = circle(6, PI/6)
    u = Vector((1,0,0))
    v = Vector((0,0,1))
    rings = []

    for y, radius_at_y in [
        (-0.901, radius),
        (-1.000, radius),
        (-1.000, bore_radius),
        (-0.971, bore_radius),
    ]:
        points = ring(
            (x,y,z), u, v,
            radius_at_y, radius_at_y, shape
        )

        rings.append([part.vertex(p) for p in points])

    part.face(reversed(rings[0]), BLACK)

    for k, material in enumerate((BLACK, STEEL, SOOT)):
        for i in range(6):
            j = (i+1) % 6

            part.face(
                (rings[k][i], rings[k][j],
                 rings[k+1][j], rings[k+1][i]),
                material
            )

    part.face(rings[-1], SOOT)


for i in range(5):
    angle = PI*0.5+i*TAU/5

    barrel(
        GX+0.055*math.cos(angle),
        GZ+0.055*math.sin(angle),
        0.027, 0.017
    )

cylinder(
    W, (GX,-0.907,GZ), (GX,-0.972,GZ),
    0.020, STEEL, n=6
)

# Rear sight base penetrates the receiver and optic housing.
box(W, (GX,-0.362,1.528),
    (0.047,0.110,0.068), BLACK)

axial(W, (GX,-0.301,1.580), (GX,-0.435,1.580), [
    (0.000, 0.034, 0.032),
    (1.000, 0.029, 0.028),
], STEEL, n=6, end=SOOT)

# The front sight has a continuous foot seated inside the shroud.
# Its top remains on the 1.580 m sight line.
loft(W, [
    (1.503, GX,-0.692, 0.025, 0.029),
    (1.530, GX,-0.692, 0.022, 0.022),
    (1.580, GX,-0.692, 0.010, 0.012),
], BLACK, RECT, sides=[EDGE, BLACK], end=STEEL)


# ============================================================
# Continuous segmented ammunition feed
# ============================================================

def feed_run(bone, positions, initial_width, link_count):
    points = [Vector(p) for p in positions]

    lengths = [
        (b-a).length
        for a, b in zip(points[:-1], points[1:])
    ]

    total = sum(lengths)

    def sample(fraction):
        distance = max(0.0, min(1.0, fraction))*total

        for i, length in enumerate(lengths):
            if distance <= length or i == len(lengths)-1:
                return points[i].lerp(
                    points[i+1],
                    min(1.0, distance/length)
                )
            distance -= length

        return points[-1].copy()

    fractions = [0.0]

    for i in range(link_count):
        fractions.append((i+0.74)/link_count)
        fractions.append((i+1.00)/link_count)

    centers = [sample(t) for t in fractions]

    rings = []
    previous_u = Vector(initial_width).normalized()
    sides = []

    for i, center in enumerate(centers):
        tangent = (
            centers[min(i+1, len(centers)-1)]
            - centers[max(0, i-1)]
        ).normalized()

        u = previous_u-tangent*previous_u.dot(tangent)

        if u.length < 0.00001:
            u, v, tangent = basis(tangent)
        else:
            u.normalize()
            v = tangent.cross(u).normalized()

        if u.dot(previous_u) < 0:
            u = -u
            v = -v

        previous_u = u.copy()

        width = 0.029 if i % 2 == 0 else 0.030
        depth = 0.012 if i % 2 == 0 else 0.014

        points_at_center = ring(
            center, u, v, width, depth, RECT
        )

        fit_ring(points_at_center)
        rings.append(points_at_center)

        if i > 0:
            sides.append(LINK if i % 2 == 1 else EDGE)

    P[bone].solid(
        rings, EDGE, sides=sides, end=EDGE
    )


# The belt leaves the rear ammunition box above the shoulder,
# wraps over the pauldron and meets the moving elbow guide.
feed_run(
    "UpperArm_R",
    [
        (-0.178, 0.143,1.449),
        (-0.215, 0.121,1.515),
        (-0.244, 0.067,1.540),
        (-0.257,-0.014,1.541),
        (-0.271,-0.092,1.503),
        (-0.283,-0.141,1.435),
        (-0.292,-0.165,1.352),
        (-0.299,-0.173,1.275),
        (-0.289,-0.155,1.198),
    ],
    (1,0,0), 6
)

feed_run(
    "ForeArm_R",
    [
        (-0.287,-0.146,1.185),
        (-0.298,-0.191,1.225),
        (-0.289,-0.229,1.277),
        (-0.271,-0.271,1.333),
        (-0.249,-0.303,1.383),
        (-0.226,-0.332,1.411),
    ],
    (1,0,0), 4
)

axial(
    "ForeArm_R",
    (-0.307,-0.125,1.168),
    (-0.263,-0.163,1.216), [
        (0.0, 0.042, 0.046),
        (1.0, 0.043, 0.047),
    ], BLACK, shape=HEX, restrict=True, end=EDGE
)


# ============================================================
# Remaining silhouette detail
# ============================================================

if room(24):
    for s in (-1, 1):
        box(
            "Chest", (s*0.144,0.161,1.282),
            (0.044,0.065,0.260), BLACK
        )

if room(40):
    for side, s in [("R",-1), ("L",1)]:
        bone = "Shin_"+side
        ankle = "Foot_"+side

        a = J[bone].lerp(J[ankle], 0.24)
        b = J[bone].lerp(J[ankle], 0.78)

        a += Vector((s*0.090,0.024,0))
        b += Vector((s*0.071,0.021,0))

        cylinder(
            bone, a, b, 0.019, STEEL,
            n=6, restrict=True
        )

if room(24):
    for s in (-1, 1):
        box(
            W, (GX+s*0.060,-0.706,1.489),
            (0.025,0.220,0.025), BLACK
        )

if room(12):
    box(
        "Head", (-0.093,-0.176,1.645),
        (0.187,0.047,0.023), EDGE
    )


# ============================================================
# Mesh creation and validation
# ============================================================

assert tri_count() <= MAX_TRIS, (
    "Triangle budget exceeded: "+str(tri_count())
)

assert abs(LENS_RADIUS*2.0-0.055) < 1.0e-8

objects = [part.finish() for part in P.values()]

triangle_count = sum(
    len(obj.data.polygons) for obj in objects
)

assert triangle_count == tri_count()
assert triangle_count <= MAX_TRIS
assert len(objects) == len(J)
assert all(len(obj.data.materials) > 0 for obj in objects)

minimum = Vector((100,100,100))
maximum = Vector((-100,-100,-100))

for obj in objects:
    assert obj.name.startswith("Bone_")
    assert len(obj.data.uv_layers) == 0
    assert len(obj.modifiers) == 0

    for poly in obj.data.polygons:
        assert len(poly.vertices) == 3
        assert poly.area > 1.0e-11

    for vertex in obj.data.vertices:
        point = vertex.co+obj.location

        for axis in range(3):
            minimum[axis] = min(minimum[axis], point[axis])
            maximum[axis] = max(maximum[axis], point[axis])

        assert point.z >= -0.00001, obj.name
        assert point.y <= 0.20001, obj.name

        if obj.name != "Bone_Weapon":
            assert abs(point.x) <= 0.33001, obj.name

assert abs(minimum.z) < 0.00001
assert abs(maximum.z-1.800) < 0.00001
assert abs(minimum.y+1.000) < 0.00001

scene = bpy.context.scene
scene["asset_name"] = "soldier_gunner"
scene["triangle_count"] = triangle_count
scene["height_metres"] = 1.800
scene["chest_armour_width_metres"] = 0.440
scene["chest_armour_depth_metres"] = 0.300
scene["lens_diameter_metres"] = 0.055
scene["front_axis"] = "-Y"
scene["bind_pose"] = "standing_left_forward_aiming"
