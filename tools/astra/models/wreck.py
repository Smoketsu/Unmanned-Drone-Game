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
             burned=False, emission=None):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True

    nodes = m.node_tree.nodes
    links = m.node_tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new(kind)
        n.location = (x,y)
        return n

    def connect(a,b):
        links.new(a,b)

    out = node('ShaderNodeOutputMaterial',1100,0)
    bs = node('ShaderNodeBsdfPrincipled',810,0)
    connect(bs.outputs['BSDF'],out.inputs['Surface'])

    bs.inputs['Base Color'].default_value = (*color,1)
    bs.inputs['Metallic'].default_value = metallic
    bs.inputs['Roughness'].default_value = roughness
    bs.inputs['Emission Strength'].default_value = 0.0

    if emission is not None:
        bs.inputs['Emission Color'].default_value = (*emission,1)
        bs.inputs['Emission Strength'].default_value = 1.0

    def ramp(source, stops, x, y):
        n = node('ShaderNodeValToRGB',x,y)
        cr = n.color_ramp
        cr.elements.remove(cr.elements[1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*stops[0][1],1)
        for pos,c in stops[1:]:
            e = cr.elements.new(pos)
            e.color = (*c,1)
        connect(source,n.inputs['Fac'])
        return n.outputs['Color']

    def noise(source, scale, detail, x, y):
        n = node('ShaderNodeTexNoise',x,y)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = 0.72
        connect(source,n.inputs['Vector'])
        return n.outputs['Fac']

    def mix(a,b,factor,x,y):
        n = node('ShaderNodeMixRGB',x,y)
        if isinstance(factor,(float,int)):
            n.inputs[0].default_value = factor
        else:
            connect(factor,n.inputs[0])
        if isinstance(a,tuple):
            n.inputs[1].default_value = (*a,1)
        else:
            connect(a,n.inputs[1])
        if isinstance(b,tuple):
            n.inputs[2].default_value = (*b,1)
        else:
            connect(b,n.inputs[2])
        return n.outputs[0]

    def scaled(c,k):
        return tuple(min(1.0,v*k) for v in c)

    if weather > 0:
        tc = node('ShaderNodeTexCoord',-1500,0)
        xyz = tc.outputs['Object']

        broad = noise(xyz,1.55,4.5,-1260,450)
        fine = noise(xyz,43.0,3.5,-1260,-430)
        chips = noise(xyz,12.5,5.0,-1260,160)

        base = ramp(broad,[
            (0.18,scaled(color,0.28)),
            (0.36,scaled(color,0.66)),
            (0.51,color),
            (0.67,scaled(color,1.18)),
            (0.83,scaled(color,1.32))
        ],-990,480)

        stretch = node('ShaderNodeVectorMath',-1270,-100)
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = (4.8,4.8,0.66)
        connect(xyz,stretch.inputs[0])

        streak = noise(stretch.outputs[0],3.1,4.0,-1010,-100)
        streakmask = ramp(streak,[
            (0.38,(0,0,0)),
            (0.57,(0,0,0)),
            (0.645,(weather*0.28,)*3),
            (0.705,(weather*0.83,)*3),
            (0.80,(weather,)*3)
        ],-750,-80)

        result = mix(base,(0.188,0.052,0.015),streakmask,-450,350)

        chipmask = ramp(chips,[
            (0.31,(0,0,0)),
            (0.645,(0,0,0)),
            (0.675,(weather*0.42,)*3),
            (0.73,(weather*0.82,)*3)
        ],-710,165)

        result = mix(result,(0.245,0.163,0.093),chipmask,-210,350)

        if burned:
            # Concentrated fire damage around the open compartment.
            dist = node('ShaderNodeVectorMath',-1240,780)
            dist.operation = 'DISTANCE'
            dist.inputs[1].default_value = (-0.32,0.15,1.69)
            connect(xyz,dist.inputs[0])

            mult = node('ShaderNodeMath',-1000,740)
            mult.operation = 'MULTIPLY'
            mult.inputs[1].default_value = 0.55
            connect(dist.outputs['Value'],mult.inputs[0])

            variation = node('ShaderNodeMath',-1000,610)
            variation.operation = 'MULTIPLY'
            variation.inputs[1].default_value = 0.52
            connect(broad,variation.inputs[0])

            add = node('ShaderNodeMath',-750,730)
            add.operation = 'ADD'
            connect(mult.outputs[0],add.inputs[0])
            connect(variation.outputs[0],add.inputs[1])

            soot = ramp(add.outputs[0],[
                (0.26,(1,1,1)),
                (0.51,(0.96,0.96,0.96)),
                (0.75,(0.78,0.78,0.78)),
                (0.91,(0.18,0.18,0.18)),
                (1.00,(0,0,0))
            ],-500,740)

            result = mix(result,(0.015,0.013,0.012),soot,60,430)

        grain = ramp(fine,[
            (0.20,(0.53,0.50,0.47)),
            (0.48,(0.86,0.83,0.78)),
            (0.72,(1.18,1.15,1.09))
        ],-680,-430)

        overlay = node('ShaderNodeMixRGB',360,230)
        overlay.blend_type = 'MULTIPLY'
        overlay.inputs[0].default_value = 0.48
        connect(result,overlay.inputs[1])
        connect(grain,overlay.inputs[2])
        connect(overlay.outputs[0],bs.inputs['Base Color'])

        bump = node('ShaderNodeBump',490,-250)
        bump.inputs['Strength'].default_value = 0.23
        bump.inputs['Distance'].default_value = 0.008
        connect(fine,bump.inputs['Height'])
        connect(bump.outputs['Normal'],bs.inputs['Normal'])

        rough = node('ShaderNodeMapRange',215,-100)
        rough.inputs['From Min'].default_value = 0.23
        rough.inputs['From Max'].default_value = 0.76
        rough.inputs['To Min'].default_value = max(0,roughness-0.12)
        rough.inputs['To Max'].default_value = min(1,roughness+0.14)
        connect(broad,rough.inputs['Value'])
        connect(rough.outputs[0],bs.inputs['Roughness'])

    materials.append(m)
    return len(materials)-1

armor = material("Scorched graphite armour",(0.073,0.085,0.091),0.67,0.61,0.80,True)
plate = material("Heat damaged gunmetal",(0.112,0.121,0.122),0.72,0.58,0.86,True)
black = material("Carbonised steel",(0.024,0.026,0.027),0.45,0.85,0.34,True)
edge = material("Exposed steel",(0.224,0.207,0.181),0.79,0.52,0.54)
rust = material("Bare oxidised iron",(0.213,0.066,0.022),0.42,0.83,0.88)
oxide = material("Deep heat oxidation",(0.097,0.035,0.015),0.54,0.79,0.84)
rubber = material("Melted rubber",(0.014,0.013,0.012),0.025,0.94,0.045)
tread = material("Burnt ash covered tread",(0.035,0.032,0.028),0.025,0.91,0.065)
hub = material("Phosphated drive housings",(0.057,0.060,0.059),0.69,0.67,0.75)
inside = material("Charred interior",(0.009,0.008,0.007),0.13,0.98,0.12)
ash = material("Ash deposits",(0.209,0.192,0.165),0.09,0.94,0.10)
cable = material("Burned cable jacket",(0.011,0.012,0.011),0.06,0.87,0.035)
accent = material("Faded ochre paint",(0.302,0.132,0.030),0.44,0.70,0.50)
glass = material("Dead optical ceramic",(0.008,0.016,0.019),0.41,0.33)
ember = material("Faint orange embers",(0.31,0.029,0.003),0.0,0.90,
                 emission=(0.82,0.065,0.004))

# ------------------------------------------------------------
# Closed solid construction and exact triangle accounting
# ------------------------------------------------------------

components = []
priority = 0

def body(p):
    x,y,z = p
    return V((x,y,z+0.145*x+0.085*y))

def solid(points,polygons,mats,transform=True):
    points = [body(p) if transform else V(p) for p in points]
    polygons = [tuple(f) for f in polygons]
    if isinstance(mats,int):
        mats = [mats]*len(polygons)
    else:
        mats = list(mats)

    ref = points[0]
    volume = 0.0
    for f in polygons:
        a = points[f[0]]-ref
        for i in range(1,len(f)-1):
            b = points[f[i]]-ref
            c = points[f[i+1]]-ref
            volume += a.dot(b.cross(c))

    if volume < 0:
        polygons = [tuple(reversed(f)) for f in polygons]

    cost = sum(len(f)-2 for f in polygons)
    components.append((priority,cost,points,polygons,mats))

def loft(rings,mat,caps=None,transform=True):
    n = len(rings[0])
    points = [p for ring in rings for p in ring]
    faces = [tuple(reversed(range(n)))]

    if caps is None:
        caps = (
            mat if isinstance(mat,int) else mat[0],
            mat if isinstance(mat,int) else mat[-1]
        )

    mats = [caps[0]]
    for j in range(len(rings)-1):
        for i in range(n):
            q = (i+1)%n
            faces.append((j*n+i,j*n+q,(j+1)*n+q,(j+1)*n+i))
            mats.append(mat if isinstance(mat,int) else mat[j])

    faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
    mats.append(caps[1])
    solid(points,faces,mats,transform)

def closed_frame(rings,mats,transform=True):
    n = len(rings[0])
    points = [p for ring in rings for p in ring]
    faces = []
    ms = []

    for j in range(len(rings)):
        k = (j+1)%len(rings)
        for i in range(n):
            q = (i+1)%n
            faces.append((j*n+i,j*n+q,k*n+q,k*n+i))
            ms.append(mats[j])

    solid(points,faces,ms,transform)

def box(center,size,mat,axes=None,transform=True):
    c = V(center)
    if axes is None:
        axes = (V((1,0,0)),V((0,1,0)),V((0,0,1)))
    a,b,d = [V(axes[i])*size[i]*0.5 for i in range(3)]
    loft([
        [c+a*x+b*y+d*z for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        for z in (-1,1)
    ],mat,transform=transform)

def beam(a,b,w,h,mat,transform=True):
    a,b = V(a),V(b)
    t = (b-a).normalized()
    ref = V((0,0,1)) if abs(t.z)<0.91 else V((0,1,0))
    u = t.cross(ref).normalized()
    v = t.cross(u).normalized()
    box((a+b)*0.5,(w,h,(b-a).length),mat,(u,v,t),transform)

def cylinder(a,b,r,mat,n=8,r2=None,transform=True,caps=None,phase=0.0):
    a,b = V(a),V(b)
    t = (b-a).normalized()
    ref = V((0,0,1)) if abs(t.z)<0.9 else V((0,1,0))
    u = t.cross(ref).normalized()
    v = t.cross(u).normalized()
    if r2 is None:
        r2 = r
    rings = []
    for center,rad in ((a,r),(b,r2)):
        rings.append([
            center+rad*(u*cos(phase+2*pi*i/n)+v*sin(phase+2*pi*i/n))
            for i in range(n)
        ])
    loft(rings,mat,caps,transform)

def pipe(path,radius,mat,n=4,transform=True):
    path = [V(p) for p in path]
    rings = []
    old = None

    for i,p in enumerate(path):
        t = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()

        if old is None:
            ref = V((0,0,1)) if abs(t.z)<0.9 else V((0,1,0))
            u = t.cross(ref).normalized()
        else:
            u = old-t*old.dot(t)
            if u.length<0.001:
                ref = V((1,0,0)) if abs(t.x)<0.9 else V((0,1,0))
                u = t.cross(ref)
            u.normalize()

        v = t.cross(u).normalized()
        old = u
        rings.append([
            p+radius*(u*cos(2*pi*j/n)+v*sin(2*pi*j/n))
            for j in range(n)
        ])

    loft(rings,mat,transform=transform)

def plan(x0,x1,y0,y1,c,z):
    return [
        (x0+c,y0,z),(x1-c,y0,z),
        (x1,y0+c,z),(x1,y1-c,z),
        (x1-c,y1,z),(x0+c,y1,z),
        (x0,y1-c,z),(x0,y0+c,z)
    ]

def slab(x0,x1,y0,y1,z0,z1,c,mat):
    loft([plan(x0,x1,y0,y1,c,z0),plan(x0,x1,y0,y1,c,z1)],mat)

def side_panel(s,x,outline,thickness,mat,offsets=None,side_mat=None):
    if offsets is None:
        offsets = [0.0]*len(outline)
    if side_mat is None:
        side_mat = mat
    rings = []
    for depth in (0.0,thickness):
        rings.append([
            (s*(x+depth+offsets[i]),y,z)
            for i,(y,z) in enumerate(outline)
        ])
    loft(rings,side_mat,caps=(mat,mat))

def jagged_plate(points,delta,mat,side_mat):
    points = [V(p) for p in points]
    loft([points,[p+V(delta) for p in points]],
         side_mat,caps=(mat,mat))

# ------------------------------------------------------------
# Low, heavily listed armoured hull
# ------------------------------------------------------------

priority = 0

loft([
    plan(-0.78,0.78,-3.05,3.02,0.29,0.385),
    plan(-0.98,0.98,-3.29,3.22,0.31,0.65),
    plan(-1.04,1.04,-3.32,3.25,0.36,1.18)
],[oxide,black],caps=(black,armor))

loft([
    plan(-1.12,1.12,-3.36,3.27,0.36,1.035),
    plan(-1.41,1.41,-3.47,3.43,0.37,1.305),
    plan(-1.395,1.395,-3.34,3.37,0.33,1.495),
    plan(-1.12,1.12,-2.45,3.03,0.31,1.855),
    plan(-0.95,0.51,-0.43,1.10,0.115,1.855),
    plan(-0.91,0.47,-0.39,1.06,0.11,1.775),
    plan(-0.91,0.47,-0.39,1.06,0.11,1.15)
],[black,armor,armor,plate,oxide,inside],caps=(black,inside))

for s in (-1,1):
    box((s*0.994,0.04,0.915),(0.105,5.98,0.205),black)
    box((s*1.075,0.05,1.105),(0.13,6.02,0.115),oxide)

# ------------------------------------------------------------
# Six distinctly collapsed, deformed tyres
# ------------------------------------------------------------

wheel_y = [-2.32,-0.805,0.805,2.32]

def road_wheel(s,station,cy):
    global priority
    priority = 0

    cx = s*1.213
    heights = {
        (1,0):0.425,
        (1,1):0.485,
        (1,2):0.535,
        (1,3):0.555,
        (-1,2):0.405,
        (-1,3):0.472
    }
    cz = heights[(s,station)]

    n = 12
    phase = pi/12
    radial = [rng.uniform(0.96,1.02) for _ in range(n)]
    damage = (station*3+(1 if s<0 else 6))%n
    radial[damage] *= 0.85
    radial[(damage+1)%n] *= 0.93

    profile = [
        (-0.205,0.277),
        (-0.216,0.483),
        (-0.147,0.602),
        (0.143,0.602),
        (0.218,0.486),
        (0.206,0.277)
    ]

    rings = []
    for j,(off,rad) in enumerate(profile):
        ring = []
        for i in range(n):
            a = 2*pi*i/n+phase
            r = rad*(radial[i] if rad>0.4 else 1.0)
            dy = r*cos(a)
            z = cz+r*sin(a)
            x = cx+s*off

            if rad>0.4:
                compression = max(0.0,(0.20-z)/0.20)
                compression = min(1.0,compression)
                dy *= 1.0+0.19*compression
                if off>0:
                    x += s*(0.045*compression)
                else:
                    x -= s*(0.031*compression)

                if z<0.035:
                    z = 0.0
                    if j in (1,4):
                        z = 0.017

            if j in (2,3) and i==damage:
                x += s*0.035

            ring.append((x,cy+dy,z))
        rings.append(ring)

    closed_frame(rings,[rubber,rubber,tread,rubber,rubber,rubber],False)

    # Continuous deep-dished wheel.
    rim = []
    for off,rad in [
        (-0.18,0.298),
        (0.181,0.298),
        (0.222,0.246),
        (0.198,0.133)
    ]:
        rim.append([
            (cx+s*off,cy+rad*cos(2*pi*i/8),cz+rad*sin(2*pi*i/8))
            for i in range(8)
        ])

    loft(rim,[hub,edge,hub],caps=(black,hub),transform=False)

    cylinder((cx+s*0.19,cy,cz),(cx+s*0.253,cy,cz),
             0.124,oxide if station==1 else hub,6,0.106,
             False,caps=(hub,edge))

    a = body((s*0.84,cy-0.19,0.88))
    b = V((s*1.13,cy,cz))
    beam(a,b,0.145,0.15,black,False)

    # Tread follows each irregular outer polygon segment.
    for i in range(n):
        k = (i+1)%n
        p = (V(rings[2][i])+V(rings[3][i]))*0.5
        q = (V(rings[2][k])+V(rings[3][k]))*0.5

        if min(p.z,q.z)<0.075 or (i+station)%5==0:
            continue

        tangent = (q-p).normalized()
        axial = V((1,0,0))
        normal = axial.cross(tangent).normalized()
        center = (p+q)*0.5
        outward = V((0,center.y-cy,center.z-cz))

        if normal.dot(outward)<0:
            normal = -normal

        tangent = normal.cross(axial).normalized()
        skew = 0.17 if i%2 else -0.17
        u = axial*cos(skew)+tangent*sin(skew)
        v = -axial*sin(skew)+tangent*cos(skew)

        priority = 1 if i%2==0 else 3
        box(center+normal*0.014,
            (0.325,min(0.166,(q-p).length*0.62),0.051),
            tread,(u,v,normal),False)

    # Slumped rubber is integral to the contact patch.
    priority = 1
    if station in (0,2) or s<0:
        yy = cy-0.15
        points = [
            (cx-s*0.14,yy-0.26,0.004),
            (cx+s*0.19,yy-0.29,0.004),
            (cx+s*0.254,yy-0.09,0.004),
            (cx+s*0.225,yy+0.28,0.004),
            (cx-s*0.13,yy+0.25,0.004)
        ]
        upper = [
            (cx-s*0.10,yy-0.20,0.094),
            (cx+s*0.15,yy-0.23,0.112),
            (cx+s*0.205,yy-0.08,0.066),
            (cx+s*0.18,yy+0.21,0.12),
            (cx-s*0.11,yy+0.20,0.09)
        ]
        loft([points,upper],rubber,transform=False)

    priority = 6
    for i in range(4):
        a = i*pi/2+pi/4
        y = cy+0.175*cos(a)
        z = cz+0.175*sin(a)
        cylinder((cx+s*0.204,y,z),(cx+s*0.232,y,z),
                 0.027,edge if i%2 else rust,4,transform=False)

    priority = 0

for s in (-1,1):
    for station,cy in enumerate(wheel_y):
        if s==-1 and station in (0,1):
            continue
        road_wheel(s,station,cy)

# ------------------------------------------------------------
# Torn-off front-left wheels, exposed axles and suspension
# ------------------------------------------------------------

priority = 0

for i in (0,1):
    y = wheel_y[i]
    z = 0.238 if i==0 else 0.334
    center = V((-1.165,y,z))

    cylinder((-0.78,y,z),(-1.185,y,z),0.164,oxide,7,
             transform=False)
    cylinder((-1.155,y,z),(-1.25,y,z),0.231,rust,9,
             transform=False,caps=(oxide,oxide))
    cylinder((-1.226,y,z),(-1.315,y,z),0.116,edge,7,
             0.086,False,caps=(rust,black))

    for direction in (-1,1):
        a = body((-0.88,y+direction*0.37,0.86))
        b = center+V((0.075,direction*0.063,0.035))
        beam(a,b,0.102,0.125,oxide,False)

    upper = body((-1.085,y+0.23,1.135))
    joint = center+V((0.035,-0.08,0.03))
    mid = upper.lerp(joint,0.56)

    cylinder(upper,mid,0.078,black,6,transform=False)
    cylinder(mid,joint,0.045,edge,5,transform=False)

    priority = 2
    for j in range(5):
        a = j*2*pi/5+0.13
        yy = y+0.164*cos(a)
        zz = z+0.164*sin(a)
        cylinder((-1.24,yy,zz),(-1.283,yy,zz),
                 0.023,edge if j!=1 else rust,4,transform=False)
    priority = 0

pipe([
    (-1.085,-2.89,1.17),(-1.26,-2.73,0.99),
    (-1.39,-2.52,0.79),(-1.435,-2.26,0.66),
    (-1.35,-2.09,0.76)
],0.032,cable,4)

pipe([
    (-1.065,-1.48,1.13),(-1.31,-1.39,0.92),
    (-1.37,-1.18,0.69),(-1.33,-0.91,0.61),
    (-1.29,-0.75,0.72)
],0.026,oxide,4)

# ------------------------------------------------------------
# Buckled modular side armour
# ------------------------------------------------------------

priority = 0

for s in (-1,1):
    for i,y in enumerate(wheel_y):
        left = y-0.715
        right = y+0.715

        if s==-1 and i==0:
            outline = [
                (left+0.15,1.10),(y-0.39,1.055),
                (y-0.12,1.265),(y+0.09,1.375),
                (y+0.29,1.135),(right-0.08,1.17),
                (right,1.53),(left+0.18,1.60)
            ]
            offsets = [-0.06,0.074,-0.10,-0.04,0.082,0.03,-0.045,-0.04]
            side_panel(s,1.353,outline,0.067,black,offsets,rust)

        elif s==-1 and i==1:
            outline = [
                (left+0.07,1.20),(y-0.16,1.36),
                (y+0.06,1.23),(right-0.045,1.085),
                (right,1.52),(y+0.16,1.67),
                (left+0.05,1.58)
            ]
            side_panel(s,1.35,outline,0.064,plate,
                       [0.048,-0.05,0.08,0.095,-0.02,-0.05,0.05],oxide)

        else:
            outline = [
                (left+0.09,1.235),(right-0.09,1.235),
                (right,1.325),(right-0.04,1.58),
                (right-0.17,1.625),(left+0.105,1.625),
                (left,1.53),(left,1.315)
            ]
            offsets = [0.0]*8
            if i==3 and s==1:
                offsets[1] = 0.045
                offsets[2] = 0.058
                offsets[3] = -0.045
            if i==2 and s==-1:
                offsets[0] = 0.055
                offsets[6] = -0.045
                offsets[7] = 0.085
            side_panel(s,1.365,outline,0.062,
                       plate if (i+int(s>0))%3==0 else armor,
                       offsets,black)

        priority = 4
        for dy in (-0.49,0.49):
            if s==-1 and i in (0,1):
                continue
            box((s*1.437,y+dy,1.49),(0.044,0.102,0.117),
                oxide if (i+int(dy>0))%3==0 else hub)
        priority = 0

for s in (-1,1):
    for i,(ya,yb) in enumerate([
        (-2.47,-1.04),(-0.98,0.42),
        (0.48,1.86),(1.92,2.98)
    ]):
        pts = []
        for depth in (0.0,0.049):
            pts.extend([
                (s*(1.345+depth),ya,1.535),
                (s*(1.345+depth),yb,1.535),
                (s*(1.14+depth),yb-0.075,1.813),
                (s*(1.14+depth),ya+0.075,1.813)
            ])

        if s==-1 and i==1:
            pts[5] = (s*1.485,yb-0.09,1.47)
            pts[6] = (s*1.26,yb-0.15,1.77)
            pts[7] = (s*1.20,ya+0.02,1.865)

        loft([pts[:4],pts[4:]],oxide if s==-1 and i==1 else black,
             caps=(armor,black if s==-1 and i==1 else armor))

# Bent, attached torn ends with irregular silhouettes.
priority = 1

for i,(y,z) in enumerate([
    (-2.84,1.14),(-2.03,1.13),
    (-1.35,1.20),(-0.46,1.17)
]):
    outline = [
        (y-0.17,z+0.135),(y+0.125,z+0.115),
        (y+0.055,z-0.225),(y-0.08,z-0.10)
    ]
    side_panel(-1,1.306,outline,0.036,
               rust if i%2==0 else oxide,
               [0.012,0.02,0.12,0.073],edge)

# ------------------------------------------------------------
# Front glacis, crushed lower ram and dead sensor cluster
# ------------------------------------------------------------

priority = 0

def glacis(x0,x1,y0,y1,z0,z1,thick,mat):
    t = V((0,y1-y0,z1-z0)).normalized()
    n = V((0,-t.z,t.y))
    p = [
        V((x0,y0,z0)),V((x1,y0,z0)),
        V((x1,y1,z1)),V((x0,y1,z1))
    ]
    loft([p,[q+n*thick for q in p]],black,caps=(mat,mat))

glacis(0.005,0.98,-3.325,-2.497,1.495,1.832,0.033,armor)

# Split left glacis follows a hard diagonal buckle.
jagged_plate([
    (-0.985,-3.317,1.495),
    (-0.11,-3.317,1.495),
    (-0.39,-2.95,1.715),
    (-0.98,-2.71,1.726)
],(0,-0.014,0.038),plate,oxide)

jagged_plate([
    (-0.982,-2.715,1.729),
    (-0.39,-2.954,1.713),
    (-0.11,-3.312,1.496),
    (-0.047,-3.312,1.496),
    (-0.047,-2.494,1.834),
    (-0.981,-2.494,1.834)
],(0,-0.012,0.032),armor,oxide)

beam((-1.135,-3.403,1.01),(-0.31,-3.493,1.175),
     0.15,0.19,oxide)
beam((-0.32,-3.493,1.175),(1.13,-3.43,1.18),
     0.145,0.19,black)

for s in (-1,1):
    box((s*0.895,-3.369,1.415),(0.38,0.115,0.164),black)
    box((s*0.895,-3.434,1.418),(0.275,0.028,0.077),
        glass if s>0 else oxide)
    box((s*0.895,-3.421,1.513),(0.42,0.14,0.037),plate)

slab(-0.65,0.65,-2.49,-2.085,1.814,1.952,0.075,black)
box((0,-2.493,1.898),(1.055,0.045,0.081),glass)
box((0,-2.47,1.959),(1.24,0.17,0.043),armor)

priority = 3
for x in (-0.48,0.055,0.48):
    box((x,-2.524,1.904),(0.039,0.052,0.108),hub)

# ------------------------------------------------------------
# Actual open hatch and fire-damaged coaming
# ------------------------------------------------------------

priority = 0

outer = plan(-1.022,0.582,-0.50,1.176,0.14,1.841)
inner = plan(-0.945,0.505,-0.425,1.095,0.11,1.841)

outer_top = [(x,y,1.943) for x,y,z in outer]
inner_top = [(x,y,1.943) for x,y,z in inner]

closed_frame([outer,outer_top,inner_top,inner],
             [black,edge,oxide,inside])

hinge = V((-0.22,1.115,1.935))
angle = math.radians(34.0)
lid_u = V((0.994,0.041,-0.098)).normalized()
lid_v = V((-0.035,cos(angle),sin(angle)))
lid_v = (lid_v-lid_u*lid_u.dot(lid_v)).normalized()
lid_n = lid_u.cross(lid_v).normalized()

def lp(x,y,z):
    return hinge+lid_u*x+lid_v*y+lid_n*z

outline = [
    (-0.65,-0.045),(0.62,-0.045),
    (0.735,0.082),(0.727,1.27),
    (0.61,1.455),(0.15,1.455),
    (-0.08,1.39),(-0.29,1.475),
    (-0.51,1.455),(-0.735,1.275),
    (-0.735,0.11)
]

bend = [0,0,0.006,-0.035,-0.115,-0.067,
        -0.027,0.065,0.077,0.063,0]

lid_rings = []
for height in (0.0,0.092):
    lid_rings.append([
        lp(x,y,height+bend[i])
        for i,(x,y) in enumerate(outline)
    ])

loft(lid_rings,oxide,caps=(black,plate))

box(lp(0,0.70,0.102),(1.105,1.05,0.046),
    black,(lid_u,lid_v,lid_n))

for x in (-0.48,0.48):
    box(lp(x,0.705,0.145),(0.07,1.105,0.077),
        hub,(lid_u,lid_v,lid_n))
    cylinder((x-0.37,1.11,1.946),(x-0.07,1.11,1.946),
             0.081,oxide,6)

beam(lp(-0.54,0.25,0.145),lp(0.50,0.25,0.145),
     0.063,0.062,edge)
beam(lp(-0.54,1.13,0.145),lp(0.49,1.13,0.145),
     0.066,0.062,oxide)

cylinder((-0.965,0.72,1.904),(-1.013,1.335,2.065),
         0.04,black,5)
cylinder((-1.013,1.335,2.065),lp(-0.68,0.67,0.058),
         0.027,edge,5)

# Torn triangles of steel around the blast opening.
priority = 1

jagged_plate([
    (-0.97,-0.38,1.88),(-0.74,-0.49,1.87),
    (-0.61,-0.47,1.88),(-0.78,-0.565,2.035),
    (-0.91,-0.54,1.964)
],(0.012,-0.018,0.016),oxide,edge)

jagged_plate([
    (0.42,0.55,1.89),(0.54,0.39,1.88),
    (0.66,0.51,1.99),(0.605,0.69,1.945),
    (0.51,0.79,1.89)
],(0.017,0.005,0.015),black,rust)

# ------------------------------------------------------------
# Burned crew compartment, structural debris and embers
# ------------------------------------------------------------

priority = 0

box((-0.735,0.31,1.36),(0.21,1.16,0.29),black)
box((0.265,0.46,1.34),(0.265,0.84,0.275),oxide)
box((-0.235,0.325,1.246),(0.91,1.09,0.168),inside)

beam((-0.805,-0.22,1.425),(0.35,0.77,1.305),
     0.119,0.114,black)
beam((-0.59,0.954,1.38),(0.39,0.22,1.41),
     0.071,0.077,rust)

# Uneven ash bed with six small, partially buried hot fragments.
for i in range(6):
    x = rng.uniform(-0.59,0.12)
    y = rng.uniform(-0.17,0.80)
    radius = rng.uniform(0.064,0.118)
    z = rng.uniform(1.345,1.393)
    cylinder((x,y,1.295),(x+0.012,y-0.014,z),
             radius,ash if i in (0,3) else black,5,radius*0.70)

    a = rng.uniform(0,pi)
    u = V((cos(a),sin(a),0))
    v = V((-sin(a),cos(a),0))
    box((x+0.012,y-0.014,z+0.005),
        (rng.uniform(0.034,0.076),rng.uniform(0.016,0.029),0.018),
        ember,(u,v,V((0,0,1))))

priority = 1

pipe([
    (-0.825,0.78,1.81),(-0.75,0.65,1.59),
    (-0.54,0.42,1.485),(-0.32,0.23,1.45),
    (-0.15,0.13,1.54)
],0.023,cable,4)

# ------------------------------------------------------------
# Bent autonomous weapon station
# ------------------------------------------------------------

priority = 0

mx,my = 0.335,-1.315

cylinder((mx,my,1.815),(mx,my,1.945),0.495,black,10,0.464,
         caps=(black,plate))
cylinder((mx,my,1.93),(mx,my,2.015),0.359,hub,8,0.303,
         caps=(black,oxide))

pivot_bottom = V((mx,my,1.968))
pivot_top = V((0.545,-1.215,2.245))

cylinder(pivot_bottom,pivot_top,0.18,oxide,7,0.14)
cylinder((0.28,-1.215,2.21),(0.755,-1.215,2.21),
         0.132,hub,7,caps=(edge,black))

forward = V((-0.26,-0.952,-0.155)).normalized()
right = V((0.886,-0.16,-0.435)).normalized()
right = (right-forward*right.dot(forward)).normalized()
up = forward.cross(right).normalized()

receiver = V((0.485,-1.399,2.285))
gun_axes = (right,-forward,up)

def gp(x,y,z):
    return receiver+right*x+forward*y+up*z

box(receiver,(0.388,0.752,0.282),armor,gun_axes)
box(gp(0,-0.165,0.151),(0.327,0.394,0.092),black,gun_axes)
box(gp(0.228,-0.035,-0.014),(0.125,0.491,0.246),oxide,gun_axes)
box(gp(-0.232,-0.072,0.027),(0.129,0.333,0.19),hub,gun_axes)

base = gp(0,0.315,0.026)
joint = gp(0,0.815,0.026)
tip = joint+V((-0.31,-0.515,-0.25))

cylinder(base,joint,0.088,black,7,0.071)
cylinder(gp(0,0.375,0.026),gp(0,0.506,0.026),0.111,hub,7)
cylinder(joint,tip,0.071,edge,6,0.056)

tip_dir = (tip-joint).normalized()
cylinder(tip-tip_dir*0.075,tip+tip_dir*0.099,
         0.085,black,7,0.081,caps=(oxide,inside))

box(gp(-0.223,0.155,0.115),(0.19,0.248,0.146),plate,gun_axes)
box(gp(-0.223,0.286,0.115),(0.124,0.028,0.083),glass,gun_axes)
box(gp(0.294,-0.09,0.04),(0.02,0.198,0.094),accent,gun_axes)

priority = 1
pipe([
    (0.66,-1.11,2.225),(0.83,-0.94,2.115),
    (0.84,-0.915,1.957),(0.67,-1.12,1.921),
    (0.49,-1.30,1.939)
],0.029,cable,4)

# ------------------------------------------------------------
# Rear engine deck, exhaust ports and access door
# ------------------------------------------------------------

priority = 0

slab(-1.015,1.015,2.565,2.985,1.841,1.897,0.058,black)

for i in range(7):
    x = -0.849+i*0.282
    box((x,2.775,1.921),(0.173,0.344,0.054),hub)

slab(0.653,1.047,-0.271,1.739,1.841,1.902,0.06,armor)

box((0,3.382,1.25),(1.62,0.088,0.492),black)
box((0,3.437,1.269),(1.395,0.064,0.383),plate)
box((0,3.483,1.188),(1.267,0.043,0.071),hub)

for s in (-1,1):
    box((s*0.647,3.494,1.305),(0.081,0.05,0.272),oxide)
    box((s*1.068,3.354,1.463),(0.284,0.115,0.13),black)
    box((s*1.068,3.42,1.46),(0.183,0.026,0.063),glass)
    cylinder((s*0.93,3.245,1.572),(s*0.93,3.48,1.677),
             0.131,oxide,7,0.111,caps=(black,inside))

priority = 3
for i in range(5):
    box((0.849,0.91+i*0.14,1.92),(0.284,0.065,0.038),black)

# ------------------------------------------------------------
# Secondary battlefield damage and silhouette details
# ------------------------------------------------------------

priority = 2

cylinder((0.94,1.895,1.84),(0.94,1.895,1.977),0.069,hub,6)
pipe([
    (0.94,1.895,1.966),
    (0.985,1.94,2.15),
    (1.156,2.17,2.275)
],0.019,black,4)

for d in (0.0,0.073):
    pipe([
        (-1.018,1.52+d,1.839),
        (-1.165,1.65+d,1.80),
        (-1.262,2.09+d,1.69),
        (-1.26,2.38+d,1.685),
        (-1.113,2.52+d,1.79)
    ],0.028,cable if d==0 else oxide,4)

priority = 4

for s in (-1,1):
    pipe([
        (s*0.94,-3.12,1.595),
        (s*0.94,-3.185,1.715),
        (s*0.76,-3.185,1.715),
        (s*0.76,-3.12,1.595)
    ],0.036,oxide,4)

priority = 5

for s in (-1,1):
    for y in (-2.77,-1.87,-1.23,-0.37,0.33,1.28,1.88,2.74):
        if s==-1 and y<0:
            continue
        cylinder((s*1.428,y,1.493),(s*1.466,y,1.493),
                 0.029,edge,4)

# ------------------------------------------------------------
# Allocate complete components within the triangle ceiling
# ------------------------------------------------------------

verts = []
faces = []
face_mats = []
tri_count = 0

ordered = sorted(
    enumerate(components),
    key=lambda entry:(entry[1][0],entry[0])
)

for original_index,component in ordered:
    part_priority,cost,points,polygons,mats = component

    if tri_count+cost>LIMIT:
        continue

    offset = len(verts)
    verts.extend(points)

    for f,m in zip(polygons,mats):
        faces.append(tuple(offset+i for i in f))
        face_mats.append(m)

    tri_count += cost

# ------------------------------------------------------------
# True-scale bounds and ground contact
# ------------------------------------------------------------

minimum = V(tuple(min(p[i] for p in verts) for i in range(3)))
maximum = V(tuple(max(p[i] for p in verts) for i in range(3)))

cx = (minimum.x+maximum.x)*0.5
cy = (minimum.y+maximum.y)*0.5

sx = 3.0/(maximum.x-minimum.x)
sy = 7.0/(maximum.y-minimum.y)
sz = 2.6/(maximum.z-minimum.z)

coords = [
    (
        (p.x-cx)*sx,
        (p.y-cy)*sy,
        (p.z-minimum.z)*sz
    )
    for p in verts
]

mesh = bpy.data.meshes.new("wreck")
mesh.from_pydata(coords,[],faces)

for m in materials:
    mesh.materials.append(m)

for polygon,index in zip(mesh.polygons,face_mats):
    polygon.material_index = index
    polygon.use_smooth = False

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)

bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))

bmesh.ops.triangulate(
    bm,
    faces=list(bm.faces),
    quad_method='BEAUTY',
    ngon_method='BEAUTY'
)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.validate(verbose=False)
mesh.update()
mesh.calc_loop_triangles()

wreck = bpy.data.objects.new("wreck",mesh)
bpy.context.scene.collection.objects.link(wreck)
wreck.location = (0.0,0.0,0.0)
