import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(2091)

PI = math.pi
TAU = 2.0 * PI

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

J = {name: Vector(p) for name, p in J.items()}


# ------------------------------------------------------------
# Baked surface materials
# ------------------------------------------------------------

def surface(name, base, shadow, exposed, metal, roughness,
            frequency=23.0, streak=0.4, grain=0.12,
            oxidation=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base, 1.0)
    mat.metallic = metal
    mat.roughness = roughness

    nt = mat.node_tree
    nt.nodes.clear()

    def node(kind, x, y):
        n = nt.nodes.new(kind)
        n.location = (x, y)
        return n

    def connect(a, out_socket, b, in_socket):
        nt.links.new(a.outputs[out_socket], b.inputs[in_socket])

    bsdf = node("ShaderNodeBsdfPrincipled", 960, 200)
    output = node("ShaderNodeOutputMaterial", 1240, 200)
    connect(bsdf, "BSDF", output, "Surface")

    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Emission Color"].default_value = (0, 0, 0, 1)
    bsdf.inputs["Emission Strength"].default_value = 0.0

    geo = node("ShaderNodeNewGeometry", -1300, 240)

    stretch = node("ShaderNodeVectorMath", -1080, 450)
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (1.0, 1.0, streak)
    connect(geo, "Position", stretch, 0)

    macro = node("ShaderNodeTexNoise", -850, 470)
    macro.noise_dimensions = '3D'
    macro.inputs["Scale"].default_value = frequency
    macro.inputs["Detail"].default_value = 3.5
    macro.inputs["Roughness"].default_value = 0.68
    connect(stretch, 0, macro, "Vector")

    fine = node("ShaderNodeTexNoise", -850, 120)
    fine.noise_dimensions = '3D'
    fine.inputs["Scale"].default_value = 135.0
    fine.inputs["Detail"].default_value = 3.0
    fine.inputs["Roughness"].default_value = 0.69
    connect(geo, "Position", fine, "Vector")

    grit = node("ShaderNodeTexNoise", -850, -230)
    grit.noise_dimensions = '3D'
    grit.inputs["Scale"].default_value = 390.0
    grit.inputs["Detail"].default_value = 2.0
    grit.inputs["Roughness"].default_value = 0.65
    connect(geo, "Position", grit, "Vector")

    color = node("ShaderNodeValToRGB", -600, 490)
    ramp = color.color_ramp
    ramp.interpolation = 'EASE'
    ramp.elements[0].position = 0.245
    ramp.elements[0].color = (*shadow, 1.0)
    ramp.elements[1].position = 0.670
    ramp.elements[1].color = (*base, 1.0)

    middle = ramp.elements.new(0.455)
    middle.color = tuple(
        base[i] * 0.76 + shadow[i] * 0.24
        for i in range(3)
    ) + (1.0,)
    connect(macro, "Fac", color, "Fac")

    corrosion = node("ShaderNodeValToRGB", -580, 260)
    corrosion.color_ramp.elements[0].position = 0.54
    corrosion.color_ramp.elements[1].position = 0.70
    corrosion.color_ramp.elements[0].color = (0, 0, 0, 1)
    corrosion.color_ramp.elements[1].color = (
        oxidation, oxidation, oxidation, 1
    )
    connect(macro, "Fac", corrosion, "Fac")

    oxide_mix = node("ShaderNodeMixRGB", -290, 460)
    oxide_mix.blend_type = 'MIX'
    oxide_mix.inputs[2].default_value = (0.215, 0.058, 0.014, 1)
    connect(corrosion, "Color", oxide_mix, 0)
    connect(color, "Color", oxide_mix, 1)

    chip_noise = node("ShaderNodeMath", -565, 20)
    chip_noise.operation = 'MULTIPLY'
    connect(fine, "Fac", chip_noise, 0)
    connect(grit, "Fac", chip_noise, 1)

    chip_mask = node("ShaderNodeValToRGB", -335, 60)
    chip_mask.color_ramp.interpolation = 'EASE'
    chip_mask.color_ramp.elements[0].position = 0.405
    chip_mask.color_ramp.elements[1].position = 0.505
    connect(chip_noise, 0, chip_mask, "Fac")

    chips = node("ShaderNodeMixRGB", 10, 365)
    chips.blend_type = 'MIX'
    chips.inputs[2].default_value = (*exposed, 1)
    connect(chip_mask, "Color", chips, 0)
    connect(oxide_mix, 0, chips, 1)
    connect(chips, 0, bsdf, "Base Color")

    rough = node("ShaderNodeMapRange", 110, 30)
    rough.inputs["From Min"].default_value = 0.20
    rough.inputs["From Max"].default_value = 0.80
    rough.inputs["To Min"].default_value = max(0.15, roughness - 0.15)
    rough.inputs["To Max"].default_value = min(0.96, roughness + 0.12)
    connect(fine, "Fac", rough, "Value")
    connect(rough, "Result", bsdf, "Roughness")

    bump = node("ShaderNodeBump", 515, -185)
    bump.inputs["Strength"].default_value = grain
    bump.inputs["Distance"].default_value = 0.00065
    connect(grit, "Fac", bump, "Height")
    connect(bump, "Normal", bsdf, "Normal")

    return mat


def emitter():
    mat = bpy.data.materials.new("Gunner | Red combat optics")
    mat.use_nodes = True
    mat.diffuse_color = (1.0, 0.005, 0.002, 1.0)

    nt = mat.node_tree
    nt.nodes.clear()
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    output = nt.nodes.new("ShaderNodeOutputMaterial")
    output.location = (310, 0)

    bsdf.inputs["Base Color"].default_value = (0.65, 0.003, 0.001, 1)
    bsdf.inputs["Metallic"].default_value = 0.23
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Emission Color"].default_value = (7.0, 0.016, 0.005, 1)
    bsdf.inputs["Emission Strength"].default_value = 1.0

    nt.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


RUST = surface(
    "Gunner | Weathered iron brown",
    (0.275, 0.079, 0.030),
    (0.046, 0.014, 0.007),
    (0.340, 0.226, 0.144),
    0.52, 0.51, 26.0, 0.28, 0.15, 0.16
)

OXIDE = surface(
    "Gunner | Blackened oxide",
    (0.145, 0.043, 0.018),
    (0.019, 0.009, 0.005),
    (0.260, 0.159, 0.091),
    0.62, 0.58, 23.0, 0.35, 0.14, 0.23
)

BLACK = surface(
    "Gunner | Black armoured steel",
    (0.047, 0.055, 0.061),
    (0.006, 0.009, 0.012),
    (0.203, 0.199, 0.183),
    0.70, 0.45, 31.0, 0.48, 0.11, 0.075
)

STEEL = surface(
    "Gunner | Exposed gunmetal",
    (0.130, 0.147, 0.154),
    (0.021, 0.026, 0.029),
    (0.345, 0.342, 0.316),
    0.86, 0.36, 37.0, 0.65, 0.09, 0.045
)

CLOTH = surface(
    "Gunner | Ballistic undersuit",
    (0.039, 0.043, 0.040),
    (0.007, 0.009, 0.008),
    (0.079, 0.075, 0.063),
    0.03, 0.84, 56.0, 0.95, 0.23
)

RUBBER = surface(
    "Gunner | Sealed black elastomer",
    (0.019, 0.022, 0.024),
    (0.003, 0.004, 0.005),
    (0.058, 0.056, 0.049),
    0.05, 0.74, 44.0, 0.9, 0.13
)

LINK = surface(
    "Gunner | Oiled ammunition links",
    (0.223, 0.140, 0.069),
    (0.043, 0.026, 0.013),
    (0.362, 0.279, 0.175),
    0.79, 0.43, 42.0, 0.65, 0.10, 0.07
)

SOOT = surface(
    "Gunner | Carbon fouling",
    (0.007, 0.009, 0.011),
    (0.001, 0.001, 0.001),
    (0.028, 0.031, 0.033),
    0.32, 0.72, 53.0, 0.9, 0.06
)

RED = emitter()


# ------------------------------------------------------------
# Closed mesh components
# ------------------------------------------------------------

class Part:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.materials = []
        self.indices = []
        self.smoothing = []

    def vertex(self, point):
        self.vertices.append(tuple(Vector(point) - J[self.name]))
        return len(self.vertices) - 1

    def face(self, vertices, mat, smooth=False):
        if mat not in self.materials:
            self.materials.append(mat)
        self.faces.append(tuple(vertices))
        self.indices.append(self.materials.index(mat))
        self.smoothing.append(smooth)

    def solid(self, rings, mat, sides=None, end=None, smooth=False):
        n = len(rings[0])
        assert n >= 3
        assert all(len(ring) == n for ring in rings)

        ids = [
            [self.vertex(point) for point in ring]
            for ring in rings
        ]

        self.face(reversed(ids[0]), mat)

        for k in range(len(ids) - 1):
            side_mat = mat if sides is None else sides[k]
            for i in range(n):
                j = (i + 1) % n
                self.face(
                    (ids[k][i], ids[k][j],
                     ids[k+1][j], ids[k+1][i]),
                    side_mat, smooth
                )

        self.face(ids[-1], end if end is not None else mat)

    def tris(self):
        return sum(len(f) - 2 for f in self.faces)

    def finish(self):
        mesh = bpy.data.meshes.new("soldier_gunner_" + self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        for m in self.materials:
            mesh.materials.append(m)

        for poly, index, smooth in zip(
                mesh.polygons, self.indices, self.smoothing):
            poly.material_index = index
            poly.use_smooth = smooth

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.normal_update()

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.ops.triangulate(
            bm,
            faces=list(bm.faces),
            quad_method='BEAUTY',
            ngon_method='BEAUTY'
        )
        bm.normal_update()

        assert all(edge.is_manifold for edge in bm.edges)
        assert all(face.calc_area() > 1.0e-11 for face in bm.faces)

        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new("Bone_" + self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = J[self.name]
        obj["asset"] = "soldier_gunner"
        obj["bone"] = self.name
        return obj


P = {name: Part(name) for name in J}


def tri_count():
    return sum(part.tris() for part in P.values())


def room(n):
    return tri_count() + n <= 2900


def basis(direction, hint=(1, 0, 0)):
    w = Vector(direction).normalized()
    u = Vector(hint)
    u -= w * u.dot(w)
    if u.length < 0.00001:
        u = Vector((0, 1, 0))
        u -= w * u.dot(w)
    u.normalize()
    v = w.cross(u).normalized()
    return u, v, w


def circle(n, phase=0.0):
    return [
        (math.cos(phase + i * TAU / n),
         math.sin(phase + i * TAU / n))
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
    c = Vector(center)
    return [
        c + u * (rx * x) + v * (ry * y)
        for x, y in shape
    ]


def loft(bone, levels, mat, shape=OCT, sides=None,
         end=None, smooth=False):
    u = Vector((1, 0, 0))
    v = Vector((0, 1, 0))
    rings = [
        ring((x, y, z), u, v, rx, ry, shape)
        for z, x, y, rx, ry in levels
    ]
    P[bone].solid(rings, mat, sides, end, smooth)


def axial(bone, a, b, levels, mat, shape=None, n=8,
          phase=0.0, hint=(1, 0, 0), sides=None,
          end=None, smooth=False, restrict=False):
    a, b = Vector(a), Vector(b)
    u, v, w = basis(b - a, hint)
    if shape is None:
        shape = circle(n, phase)

    rings = []
    for data in levels:
        t, rx, ry = data[:3]
        dx = data[3] if len(data) > 3 else 0.0
        dy = data[4] if len(data) > 4 else 0.0
        center = a.lerp(b, t) + dx * u + dy * v
        r = ring(center, u, v, rx, ry, shape)
        if restrict:
            for p in r:
                p.x = min(0.329, max(-0.329, p.x))
        rings.append(r)

    P[bone].solid(rings, mat, sides, end, smooth)


def cylinder(bone, a, b, radius, mat, n=6, end=None,
             phase=0.0, smooth=False):
    axial(
        bone, a, b,
        [(0, radius, radius), (1, radius, radius)],
        mat, n=n, phase=phase, end=end, smooth=smooth
    )


def box(bone, center, size, mat, axes=None):
    if axes is None:
        axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))

    x, y, z = [Vector(axis).normalized() for axis in axes]
    center = Vector(center)
    rx, ry, rz = [v * 0.5 for v in size]
    P[bone].solid([
        ring(center - z * rz, x, y, rx, ry, RECT),
        ring(center + z * rz, x, y, rx, ry, RECT)
    ], mat)


def beam(bone, a, b, width, depth, mat, hint=(1, 0, 0)):
    a, b = Vector(a), Vector(b)
    box(bone, (a+b)*0.5, (width, depth, (b-a).length),
        mat, basis(b-a, hint))


def limb(bone, next_bone, start_radius, end_radius, mat):
    a = J[bone]
    b = J[next_bone]
    length = (b-a).length
    u, v, w = basis(b-a)

    levels = [
        (-0.030, 0.63),
        (0.002, 1.00),
        (length * 0.54, 1.03),
        (length - 0.002, 0.98),
        (length + 0.030, 0.63),
    ]

    rings = []
    for distance, scale in levels:
        t = min(1.0, max(0.0, distance / length))
        rx = (start_radius[0] * (1-t) + end_radius[0] * t) * scale
        ry = (start_radius[1] * (1-t) + end_radius[1] * t) * scale

        r = ring(a + w*distance, u, v, rx, ry, circle(6, PI/6))

        for p in r:
            p.x = min(0.329, max(-0.329, p.x))
            p.y = min(0.199, p.y)

        rings.append(r)

    P[bone].solid(rings, mat, smooth=True)


def armour(bone, next_bone, levels, mat, shape=HEX, sides=None):
    axial(
        bone, J[bone], J[next_bone], levels, mat,
        shape=shape, sides=sides, restrict=True
    )


# ------------------------------------------------------------
# Pelvis and overlapping trunk armour
# ------------------------------------------------------------

loft("Hips", [
    (0.842, 0.000, 0.004, 0.150, 0.106),
    (0.938, 0.000, 0.000, 0.188, 0.132),
    (1.082, 0.000, 0.000, 0.155, 0.112),
], CLOTH)

loft("Hips", [
    (0.974, 0.000,-0.005, 0.185, 0.132),
    (1.055, 0.000,-0.003, 0.176, 0.129),
], BLACK)

loft("Hips", [
    (0.851, 0.000,-0.105, 0.059, 0.033),
    (1.006, 0.000,-0.112, 0.094, 0.041),
], OXIDE, HEX)

loft("Spine", [
    (1.028, 0.000, 0.000, 0.155, 0.110),
    (1.132, 0.000,-0.002, 0.166, 0.122),
    (1.254, 0.000,-0.007, 0.184, 0.133),
], CLOTH, HEX)

loft("Spine", [
    (1.058, 0.000,-0.087, 0.141, 0.048),
    (1.143, 0.000,-0.093, 0.157, 0.058),
    (1.224, 0.000,-0.097, 0.166, 0.058),
], BLACK, HEX, sides=[BLACK, OXIDE])

loft("Chest", [
    (1.187, 0.000,-0.003, 0.169, 0.121),
    (1.297, 0.000,-0.008, 0.203, 0.143),
    (1.416, 0.000,-0.002, 0.221, 0.143),
    (1.488, 0.000, 0.003, 0.156, 0.114),
], BLACK)

# Sloping lower edge and a large uninterrupted frontal decal surface.
loft("Chest", [
    (1.204, 0.000,-0.105, 0.145, 0.047),
    (1.337, 0.000,-0.111, 0.195, 0.066),
    (1.447, 0.000,-0.081, 0.170, 0.057),
], RUST, OCT, sides=[OXIDE, RUST])

# Solid raised collar bed closes the shoulder transition.
loft("Chest", [
    (1.414, 0.000, 0.000, 0.175, 0.121),
    (1.480,-0.007, 0.002, 0.167, 0.116),
    (1.510,-0.015, 0.011, 0.139, 0.094),
], BLACK, OCT, sides=[OXIDE, BLACK])

# Raised collar sides protect the neck without opening a hollow trough.
for s in (-1, 1):
    loft("Chest", [
        (1.439, s*0.116, 0.019, 0.053, 0.091),
        (1.546, s*0.112, 0.028, 0.037, 0.071),
    ], OXIDE, HEX, end=STEEL)

# Rear ammunition housing.
loft("Chest", [
    (1.085, 0.000, 0.141, 0.141, 0.046),
    (1.135, 0.000, 0.143, 0.173, 0.056),
    (1.448, 0.000, 0.143, 0.173, 0.056),
    (1.491, 0.000, 0.139, 0.145, 0.050),
], OXIDE, OCT, sides=[BLACK, OXIDE, BLACK])

box("Chest", (0.000, 0.184, 1.286),
    (0.247, 0.032, 0.243), BLACK)

box("Chest", (-0.174, 0.118, 1.390),
    (0.074, 0.111, 0.110), STEEL)


# ------------------------------------------------------------
# Upper arms, shoulder armour, bracers and fists
# ------------------------------------------------------------

for side, s in [("R", -1), ("L", 1)]:
    upper = "UpperArm_" + side
    fore = "ForeArm_" + side
    hand = "Hand_" + side

    limb(upper, fore, (0.096, 0.093), (0.077, 0.076), CLOTH)
    limb(fore, hand, (0.080, 0.078), (0.056, 0.055), RUBBER)

    loaf_shape = circle(8)

    loft(upper, [
        (1.295, s*0.233,-0.016, 0.088, 0.103),
        (1.340, s*0.228,-0.012, 0.101, 0.128),
        (1.419, s*0.217,-0.003, 0.112, 0.139),
        (1.490, s*0.205, 0.000, 0.108, 0.123),
        (1.533, s*0.196, 0.002, 0.066, 0.079),
    ], RUST, loaf_shape, sides=[BLACK, OXIDE, RUST, RUST])

    armour(fore, hand, [
        (0.040, 0.080, 0.081, 0.000, 0.000),
        (0.240, 0.086, 0.085, 0.000, 0.000),
        (0.865, 0.059, 0.060, 0.000, 0.000),
    ], BLACK, HEX, sides=[STEEL, BLACK])


def fist(bone, grip, tip, radius):
    wrist = J[bone]
    g = Vector(grip)
    end = g + Vector(tip).normalized() * 0.034

    axial(bone, wrist, end, [
        (-0.30, 0.043, 0.044),
        (0.16, 0.054, 0.051),
        (0.67, radius, radius*0.97),
        (1.00, radius*0.82, radius*0.86),
    ], RUBBER, shape=HEX, sides=[BLACK, RUBBER, BLACK])


fist("Hand_R", (-0.130,-0.310,1.340), (0,-1,0.1), 0.055)
fist("Hand_L", (-0.100,-0.480,1.360), (-0.3,-1,0.1), 0.057)


# ------------------------------------------------------------
# Heavy leg armour and reinforced boots
# ------------------------------------------------------------

for side, s in [("R", -1), ("L", 1)]:
    thigh = "Thigh_" + side
    shin = "Shin_" + side
    foot = "Foot_" + side

    limb(thigh, shin, (0.117, 0.119), (0.095, 0.094), CLOTH)
    limb(shin, foot, (0.096, 0.096), (0.071, 0.068), CLOTH)

    # Full-width cuisses follow the thigh taper.
    armour(thigh, shin, [
        (0.065, 0.102, 0.069, s*0.011, 0.050),
        (0.200, 0.111, 0.077, s*0.012, 0.055),
        (0.700, 0.097, 0.064, s*0.010, 0.054),
        (0.840, 0.080, 0.050, s*0.008, 0.047),
    ], OXIDE, HEX, sides=[BLACK, RUST, OXIDE])

    # The knee shell wraps over both adjoining limb volumes.
    armour(shin, foot, [
        (-0.175, 0.075, 0.051, 0.000, 0.052),
        (0.005, 0.100, 0.071, 0.000, 0.062),
        (0.192, 0.082, 0.059, 0.000, 0.053),
    ], RUST, HEX, sides=[RUST, OXIDE])

    armour(shin, foot, [
        (0.130, 0.082, 0.061, 0.000, 0.041),
        (0.304, 0.092, 0.067, 0.000, 0.042),
        (0.755, 0.073, 0.051, 0.000, 0.036),
        (0.890, 0.060, 0.043, 0.000, 0.032),
    ], BLACK, HEX, sides=[STEEL, BLACK, OXIDE])

    ankle = J[foot]
    x, y = ankle.x, ankle.y
    heel = min(0.199, y + 0.082)
    toe = y - 0.208

    def boot_ring(z, f, r, width, rear_width):
        return [
            (x-width*0.70, f, z),
            (x+width*0.70, f, z),
            (x+width, f+0.036, z),
            (x+rear_width, r-0.022, z),
            (x+rear_width*0.75, r, z),
            (x-rear_width*0.75, r, z),
            (x-rear_width, r-0.022, z),
            (x-width, f+0.036, z),
        ]

    P[foot].solid([
        boot_ring(0.000, toe, heel, 0.084, 0.073),
        boot_ring(0.035, toe, heel, 0.085, 0.074),
        boot_ring(0.082, toe+0.011, heel-0.001, 0.081, 0.072),
        boot_ring(0.120, y-0.106, heel-0.003, 0.073, 0.069),
        boot_ring(0.170, y-0.073, heel-0.008, 0.068, 0.063),
    ], RUBBER, sides=[RUBBER, BLACK, BLACK, OXIDE])


# ------------------------------------------------------------
# Helmet, protected face and paired combat optics
# ------------------------------------------------------------

axial("Head", (0.000,-0.010,1.465),
      (-0.078,-0.048,1.610), [
          (0.00, 0.085, 0.076),
          (1.00, 0.079, 0.075),
      ], RUBBER, n=6, smooth=True)

# Enclosed adult head, 230 mm from chin to crown.
loft("Head", [
    (1.540,-0.088,-0.073, 0.059, 0.069),
    (1.641,-0.092,-0.061, 0.096, 0.106),
    (1.770,-0.086,-0.037, 0.059, 0.065),
], BLACK, OCT)

# Continuous low brow with a tapered, rearward-sloping crown.
loft("Head", [
    (1.625,-0.090,-0.049, 0.106, 0.112),
    (1.657,-0.091,-0.060, 0.116, 0.136),
    (1.722,-0.088,-0.044, 0.115, 0.124),
    (1.775,-0.085,-0.032, 0.090, 0.096),
    (1.800,-0.082,-0.028, 0.052, 0.055),
], RUST, OCT, sides=[BLACK, OXIDE, RUST, RUST])

loft("Head", [
    (1.568,-0.093,-0.135, 0.080, 0.043),
    (1.648,-0.093,-0.134, 0.101, 0.056),
], SOOT, OCT)

loft("Head", [
    (1.531,-0.087,-0.116, 0.054, 0.048),
    (1.554,-0.089,-0.141, 0.069, 0.059),
    (1.591,-0.094,-0.151, 0.060, 0.047),
], STEEL, HEX, sides=[BLACK, STEEL])

for x in (-0.130, -0.056):
    cylinder("Head", (x,-0.163,1.603),
             (x,-0.197,1.603), 0.035,
             BLACK, n=8, phase=PI/8)

    axial("Head", (x,-0.195,1.603),
          (x,-0.207,1.603), [
              (0.0, 0.0275, 0.0275),
              (1.0, 0.0245, 0.0245),
          ], RED, n=8, phase=PI/8, end=RED)

for s in (-1, 1):
    x = -0.090 + s*0.091
    cylinder("Head", (x,-0.040,1.632),
             (x+s*0.026,-0.040,1.632),
             0.050, OXIDE, n=6)


# ------------------------------------------------------------
# Heavy rotary machine gun
# ------------------------------------------------------------

W = "Weapon"
GX = -0.130
GZ = 1.430


def gun(y0, y1, levels, mat, shape=OCT, sides=None, end=None):
    axial(W, (GX, y0, GZ), (GX, y1, GZ),
          levels, mat, shape=shape, sides=sides, end=end)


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
], BLACK, OCT, sides=[STEEL, BLACK, OXIDE])

beam(W, (GX,-0.293,1.389),
     (GX,-0.325,1.277), 0.044, 0.055, RUBBER)

beam(W, (-0.107,-0.464,1.398),
     (-0.100,-0.491,1.313), 0.048, 0.055, BLACK)

# Deep, overlapping feed receiver.
box(W, (-0.222,-0.340,1.411),
    (0.066, 0.125, 0.112), OXIDE)

# Transverse ammunition drum.
axial(W, (-0.234,-0.407,1.256),
      (-0.029,-0.407,1.256), [
          (0.000, 0.099, 0.099),
          (0.120, 0.115, 0.115),
          (0.880, 0.115, 0.115),
          (1.000, 0.099, 0.099),
      ], BLACK, n=10, hint=(0,1,0),
      sides=[STEEL, OXIDE, BLACK])

cylinder(W, (-0.230,-0.407,1.256),
         (-0.249,-0.407,1.256),
         0.076, BLACK, n=8)

# Jacket, clamping shoulder and muzzle bearing.
gun(-0.548, -0.916, [
    (0.000, 0.074, 0.074),
    (0.105, 0.094, 0.094),
    (0.745, 0.094, 0.094),
    (0.850, 0.100, 0.100),
    (1.000, 0.100, 0.100),
], STEEL, circle(10, PI/10),
    sides=[BLACK, STEEL, BLACK, OXIDE], end=SOOT)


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
        pts = ring((x,y,z), u, v, radius_at_y, radius_at_y, shape)
        rings.append([part.vertex(p) for p in pts])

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
    angle = PI*0.5 + i*TAU/5
    barrel(
        GX + 0.055*math.cos(angle),
        GZ + 0.055*math.sin(angle),
        0.027, 0.017
    )

cylinder(W, (GX,-0.907,GZ), (GX,-0.972,GZ),
         0.020, STEEL, n=6)

# Sight centreline coincides with the right lens in X.
box(W, (GX,-0.362,1.529), (0.043,0.106,0.058), BLACK)

axial(W, (GX,-0.301,1.580), (GX,-0.435,1.580), [
    (0.000, 0.034, 0.032),
    (1.000, 0.029, 0.028),
], STEEL, n=6, end=SOOT)

box(W, (GX,-0.692,1.553), (0.024,0.035,0.054), BLACK)


# ------------------------------------------------------------
# Articulated ammunition feed
#
# The upper run follows the right upper arm. The lower run
# follows the forearm. Their overlapping ends terminate inside
# the elbow guide, instead of leaving the entire feed rigidly
# attached to the backpack during the run animation.
# ------------------------------------------------------------

def feed_frame(tangent, preferred):
    w = Vector(tangent).normalized()
    v = Vector(preferred)
    v -= w*v.dot(w)
    if v.length < 0.00001:
        v = Vector((0,1,0))
        v -= w*v.dot(w)
    v.normalize()
    u = v.cross(w).normalized()
    return u, v, w


def feed_run(bone, positions, preferred, width, height):
    points = [Vector(p) for p in positions]
    rings = []
    frames = []

    for i, point in enumerate(points):
        tangent = (
            points[min(i+1, len(points)-1)]
            - points[max(0, i-1)]
        )
        u, v, w = feed_frame(tangent, preferred)
        if frames and u.dot(frames[-1][0]) < 0:
            u = -u
            v = -v
        frames.append((u,v,w))
        pts = ring(point, u, v, width, height, RECT)

        for p in pts:
            p.x = max(-0.329, min(0.329, p.x))
            p.y = min(0.199, p.y)

        rings.append(pts)

    P[bone].solid(rings, RUBBER)
    return points


def sample_curve(points, fraction):
    lengths = [
        (b-a).length
        for a,b in zip(points[:-1], points[1:])
    ]
    d = sum(lengths) * fraction

    for i, length in enumerate(lengths):
        if d <= length or i == len(lengths)-1:
            a, b = points[i], points[i+1]
            return a.lerp(b, min(1.0, d/length)), (b-a).normalized()
        d -= length

    return points[-1], (points[-1]-points[-2]).normalized()


def link_block(bone, point, tangent, preferred, length):
    u, v, w = feed_frame(tangent, preferred)
    rings = [
        ring(point-w*length*0.5, u, v, 0.016, 0.032, RECT),
        ring(point+w*length*0.5, u, v, 0.016, 0.032, RECT)
    ]
    for r in rings:
        for p in r:
            p.x = max(-0.329, min(0.329, p.x))
            p.y = min(0.199, p.y)
    P[bone].solid(rings, LINK)


upper_feed = feed_run(
    "UpperArm_R",
    [
        (-0.177, 0.123,1.407),
        (-0.250, 0.111,1.432),
        (-0.300, 0.055,1.429),
        (-0.306,-0.054,1.371),
        (-0.302,-0.113,1.255),
        (-0.286,-0.115,1.182),
    ],
    (0,1,0), 0.010, 0.025
)

lower_feed = feed_run(
    "ForeArm_R",
    [
        (-0.285,-0.107,1.176),
        (-0.293,-0.164,1.222),
        (-0.268,-0.226,1.292),
        (-0.241,-0.282,1.361),
        (-0.226,-0.322,1.410),
    ],
    (0,0,1), 0.011, 0.025
)

# Functional elbow guide encloses the junction between the runs.
axial("ForeArm_R",
      (-0.307,-0.095,1.166),
      (-0.264,-0.119,1.206), [
          (0.0, 0.039, 0.042),
          (1.0, 0.040, 0.044),
      ], BLACK, shape=HEX, restrict=True)

link_slots = [
    ("UpperArm_R", upper_feed, (0,1,0), 0.10),
    ("UpperArm_R", upper_feed, (0,1,0), 0.24),
    ("UpperArm_R", upper_feed, (0,1,0), 0.38),
    ("UpperArm_R", upper_feed, (0,1,0), 0.52),
    ("UpperArm_R", upper_feed, (0,1,0), 0.66),
    ("UpperArm_R", upper_feed, (0,1,0), 0.80),
    ("UpperArm_R", upper_feed, (0,1,0), 0.92),
    ("ForeArm_R", lower_feed, (0,0,1), 0.14),
    ("ForeArm_R", lower_feed, (0,0,1), 0.31),
    ("ForeArm_R", lower_feed, (0,0,1), 0.48),
    ("ForeArm_R", lower_feed, (0,0,1), 0.65),
    ("ForeArm_R", lower_feed, (0,0,1), 0.82),
]

for bone, path, preferred, fraction in link_slots:
    if room(12):
        point, tangent = sample_curve(path, fraction)
        link_block(bone, point, tangent, preferred, 0.034)


# ------------------------------------------------------------
# Remaining silhouette and mechanical detail
# ------------------------------------------------------------

# Exposed greave actuators.
if room(40):
    for side, s in [("R",-1), ("L",1)]:
        bone = "Shin_" + side
        ankle = "Foot_" + side
        a = J[bone].lerp(J[ankle], 0.24)
        b = J[bone].lerp(J[ankle], 0.78)
        a += Vector((s*0.075,0.021,0))
        b += Vector((s*0.059,0.021,0))
        cylinder(bone, a, b, 0.018, STEEL, n=6)

# Armoured magazine guides on the back.
if room(24):
    for s in (-1,1):
        box("Chest", (s*0.146,0.167,1.280),
            (0.043,0.060,0.252), BLACK)

# Distinct longitudinal shroud stiffeners.
if room(24):
    for s in (-1,1):
        box(W, (GX+s*0.062,-0.706,1.497),
            (0.025,0.220,0.022), BLACK)

# Heavy glove backplates.
if room(24):
    beam("Hand_R", (-0.166,-0.268,1.347),
         (-0.168,-0.331,1.347), 0.030, 0.063, BLACK)
    beam("Hand_L", (-0.059,-0.439,1.365),
         (-0.077,-0.503,1.373), 0.030, 0.061, BLACK)

# Reinforced drum mount.
if room(12):
    box(W, (GX,-0.406,1.364), (0.134,0.089,0.057), BLACK)

# Helmet brow overhang.
if room(12):
    box("Head", (-0.093,-0.176,1.644),
        (0.187,0.047,0.023), BLACK)


# ------------------------------------------------------------
# Build one independent mesh per skeleton bone.
# ------------------------------------------------------------

assert tri_count() <= 2900, "Triangle budget exceeded"

objects = [part.finish() for part in P.values()]

triangle_count = sum(len(obj.data.polygons) for obj in objects)
assert triangle_count <= 2900
assert len(objects) == len(J)
assert all(obj.data.materials for obj in objects)

minimum = Vector((100,100,100))
maximum = Vector((-100,-100,-100))

for obj in objects:
    assert obj.name.startswith("Bone_")
    assert len(obj.data.uv_layers) == 0

    for poly in obj.data.polygons:
        assert len(poly.vertices) == 3

    for vertex in obj.data.vertices:
        p = vertex.co + obj.location

        for axis in range(3):
            minimum[axis] = min(minimum[axis], p[axis])
            maximum[axis] = max(maximum[axis], p[axis])

        assert p.z >= -0.00001
        assert p.y <= 0.20001

        if obj.name != "Bone_Weapon":
            assert abs(p.x) <= 0.33001

assert abs(minimum.z) < 0.00001
assert abs(maximum.z - 1.800) < 0.00001
assert abs(minimum.y + 1.000) < 0.00001

scene = bpy.context.scene
scene["asset_name"] = "soldier_gunner"
scene["triangle_count"] = triangle_count
scene["height_metres"] = 1.800
scene["front_axis"] = "-Y"
scene["bind_pose"] = "standing_left_forward_aiming"
