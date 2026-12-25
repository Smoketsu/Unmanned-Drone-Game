"""The one skeleton that every human soldier shares, and its four animations.

Astra only models the body parts, standing in the aim pose given by JOINTS. build.py then calls weigh() to tie
each part to its bone and animate() to add the skeleton with idle, run, shoot and death.

Everything here is in Blender's axes while Astra works: metres, Z up, the soldier faces -Y, his right side is -X.
A "move" is a 4 x 4 matrix that carries a point from the aim pose to where it is in the animation.
"""
import math

import bpy                                                   # must come first: it provides mathutils
from mathutils import Matrix, Quaternion, Vector

FPS = 24                                                     # animation frames per second

# Where each bone starts in the aim pose, in metres. The left foot is forward, the weapon is at the right shoulder.
JOINTS = {name: Vector(at) for name, at in {
    "Hips": (0, 0, .93), "Spine": (0, 0, 1.06), "Chest": (0, 0, 1.22), "Head": (0, -.01, 1.50),
    "UpperArm_R": (-.19, 0, 1.42), "ForeArm_R": (0, 0, 0), "Hand_R": (-.13, -.24, 1.33),
    "UpperArm_L": (.19, 0, 1.42), "ForeArm_L": (0, 0, 0), "Hand_L": (-.05, -.41, 1.34),
    "Thigh_R": (-.10, 0, .90), "Shin_R": (0, 0, 0), "Foot_R": (-.13, .14, .09),
    "Thigh_L": (.10, 0, .90), "Shin_L": (0, 0, 0), "Foot_L": (.12, -.16, .09),
    "Weapon": (-.13, -.08, 1.43)}.items()}                   # elbows and knees are worked out below
PARENT = {"Spine": "Hips", "Chest": "Spine", "Head": "Chest", "Weapon": "Chest",
          **{f"{bone}_{side}": above if above in ("Chest", "Hips") else f"{above}_{side}" for side in "LR"
             for bone, above in (("UpperArm", "Chest"), ("ForeArm", "UpperArm"), ("Hand", "ForeArm"),
                                 ("Thigh", "Hips"), ("Shin", "Thigh"), ("Foot", "Shin"))}}
ARM, LEG = (.28, .26), (.43, .42)                            # length of the upper and lower half of a limb, metres
ELBOW = {"R": Vector((-.6, .1, -1)), "L": Vector((.35, 0, -1))}     # direction in which each elbow points
KNEE = Vector((0, -1, 0))                                    # direction in which the knees point
SOFT = .07                                                   # metres around a joint where both bones pull on the skin
STIFF = {"Weapon", "Head", "Hand_L", "Hand_R", "Foot_L", "Foot_R"}  # parts that never bend


def bend(start, end, lengths, pole):
    """Find the elbow or knee of a limb.

    start, end: shoulder and wrist, or hip and ankle; lengths: (upper, lower) in metres; pole: way the joint points
    Returns (joint, end), with end pulled in when the limb is too short to reach it.
    """
    upper, lower = lengths
    way = end - start
    reach = min(max(way.length, abs(upper - lower) + .01), upper + lower - .002)     # distance the limb can cover
    way.normalize()
    along = (upper ** 2 - lower ** 2 + reach ** 2) / (2 * reach)     # how far along the straight line the joint sits
    side = (pole - way * pole.dot(way)).normalized()
    return start + way * along + side * math.sqrt(max(upper ** 2 - along ** 2, 0)), start + way * reach


for _side in "LR":
    JOINTS["ForeArm_" + _side] = bend(JOINTS["UpperArm_" + _side], JOINTS["Hand_" + _side], ARM, ELBOW[_side])[0]
    JOINTS["Shin_" + _side] = bend(JOINTS["Thigh_" + _side], JOINTS["Foot_" + _side], LEG, KNEE)[0]


def bone_of(name):
    """Return the bone an object called Bone_<bone> or Bone_<bone>_<anything> belongs to."""
    for bone in JOINTS:
        if name == "Bone_" + bone or name.startswith(("Bone_" + bone + "_", "Bone_" + bone + ".")):
            return bone
    raise ValueError(f"object {name} must be named Bone_<bone>, with a bone out of {', '.join(JOINTS)}")


def weigh(part):
    """Tie the points of one body part to its bone, and near a joint partly to the neighbour. part: mesh object. Returns the bone."""
    bone = bone_of(part.name)
    part.vertex_groups.clear()
    groups = {}                                              # bone -> vertex group on this part
    near = [] if bone in STIFF else [(PARENT[bone], JOINTS[bone])] if bone in PARENT else []
    near += [(child, JOINTS[child]) for child, above in PARENT.items()
             if above == bone and bone not in STIFF and child not in STIFF]
    for point in part.data.vertices:
        pull = {bone: 1.0}                                   # bone -> its share of this point
        for other, joint in near:
            distance = (point.co - joint).length
            if distance < SOFT:
                pull[other] = .5 * (1 - distance / SOFT)
                pull[bone] -= pull[other]
        for name, share in pull.items():
            if share > 0:
                groups.setdefault(name, part.vertex_groups.get(name) or part.vertex_groups.new(name=name))\
                    .add([point.index], share, "REPLACE")
    return bone


def around(pivot, *turns):
    """A move that turns about pivot. turns: (degrees, axis letter) pairs, the first one is done first."""
    turn = Matrix.Identity(4)
    for degrees, axis in turns:
        turn = Matrix.Rotation(math.radians(degrees), 4, axis) @ turn
    return Matrix.Translation(pivot) @ turn @ Matrix.Translation(-pivot)


def blend(a, b, share):
    """A move between a and b. share: 0 gives a, 1 gives b."""
    (at, turn, _), (to, end, _) = a.decompose(), b.decompose()
    return Matrix.LocRotScale(at.lerp(to, share), turn.slerp(end, share), None)


def blend_at(pivot, a, b, share):
    """Like blend, but pivot travels in a straight line, instead of a swing about the far-off origin."""
    there = Matrix.Translation(pivot)
    return blend(a @ there, b @ there, share) @ there.inverted()


def limb(old, new, pole_old, pole_new):
    """The move of one limb bone. old, new: (start, end) points; pole_old, pole_new: way the elbow or knee points."""
    frames = []                                              # axes of the bone before and after
    for (start, end), pole in ((old, pole_old), (new, pole_new)):
        along = (end - start).normalized()
        side = along.cross(pole).normalized()
        frames.append(Matrix((along, side, along.cross(side))).transposed().to_4x4())
    return Matrix.Translation(new[0]) @ frames[1] @ frames[0].inverted() @ Matrix.Translation(-old[0])


def pose(hips=None, spine=(), chest=(), head=(), weapon=None, feet=None, drop=0, wrists=None, ground=None):
    """Work out the move of every bone for one moment.

    hips: move of the pelvis; spine, chest, head: turns at those joints, as for around()
    weapon: move of the weapon relative to the chest; both hands follow it
    feet: side -> move of that foot
    drop: 0 holds the weapon, 1 has let go. Then wrists (side -> point) and ground (move of the weapon) take over.
    Returns (bone -> move, metres by which the worst limb fell short of its target).
    """
    still = Matrix.Identity(4)
    moves = {"Hips": hips or still}
    for bone, turns in (("Spine", spine), ("Chest", chest), ("Head", head)):
        moves[bone] = moves[PARENT[bone]] @ around(JOINTS[bone], *turns)
    held = moves["Chest"] @ (weapon or still)
    moves["Weapon"] = blend_at(JOINTS["Weapon"], held, ground, drop) if drop else held
    short = 0
    for side in "LR":
        for names, body, lengths, pole in (
                (("UpperArm", "ForeArm", "Hand"), "Chest", ARM, ELBOW[side]),
                (("Thigh", "Shin", "Foot"), "Hips", LEG, KNEE)):
            top, middle, tip = (f"{name}_{side}" for name in names)
            foot = (feet or {}).get(side, still)             # move of this foot
            target = (held if tip.startswith("Hand") else foot) @ JOINTS[tip]
            if drop and tip.startswith("Hand"):
                target = target.lerp(wrists[side], drop)
            start, way = moves[body] @ JOINTS[top], moves[body].to_3x3() @ pole
            joint, end = bend(start, target, lengths, way)
            short = max(short, (end - target).length)
            moves[top] = limb((JOINTS[top], JOINTS[middle]), (start, joint), pole, way)
            moves[middle] = limb((JOINTS[middle], JOINTS[tip]), (joint, end), pole, way)
            grip = (held if tip.startswith("Hand") else foot).copy()     # the hand turns with the weapon, the foot freely
            if drop and tip.startswith("Hand"):
                grip = blend(grip, moves[middle], drop)
            grip.translation = end - grip.to_3x3() @ JOINTS[tip]
            moves[tip] = grip
    return moves, short


def ease(value, start, end):
    """0 before start, 1 after end, and a smooth climb between."""
    share = min(max((value - start) / (end - start), 0), 1)
    return share * share * (3 - 2 * share)


LOW = Matrix.Translation((.03, -.02, -.06)) @ around(JOINTS["Weapon"], (24, "X"), (14, "Z"))     # weapon lowered, muzzle down


def idle(t):
    """Weapon lowered, breathing, a slow look around. t: 0 to 1, where 1 equals 0."""
    breath, look = math.sin(4 * math.pi * t), math.sin(2 * math.pi * t)  # two breaths and one look per round
    return pose(Matrix.Translation((.008 * look, 0, .004 * breath - .01)), chest=[(-1.2 * breath, "X"), (2 * look, "Z")],
                head=[(14 * look, "Z")], weapon=LOW)


def run(t):
    """A run on the spot. t: 0 to 1, one left and one right step. Looks right at about 3.1 m/s."""
    feet = {}
    for side, late in (("L", 0), ("R", .5)):
        p = (t + late) % 1                                   # where this leg is in its own step, 0 as the foot lands
        ground = .36                                         # share of the round that a foot is on the ground
        if p < ground:
            y, z, tilt = -.30 + .70 * p / ground, 0, 25 * ease(p, .6 * ground, ground)
        else:
            q = (p - ground) / (1 - ground)                  # 0 at toe-off, 1 at landing
            y, z = .40 - .70 * ease(q, 0, 1), .34 * math.sin(math.pi * q) ** .8 * (1 - .35 * q)
            tilt = 25 + 45 * math.sin(math.pi * min(q * 1.5, 1)) - 25 * ease(q, .3, .9)
        ankle = JOINTS["Foot_" + side]
        z += .13 * math.sin(math.radians(max(tilt, 0))) if p < ground else .055 * (1 - ease((p - ground) / (1 - ground), 0, .5))
        feet[side] = Matrix.Translation(Vector((.09 if side == "L" else -.09, y, .09 + z)) - ankle) @ around(ankle, (tilt, "X"))
    swing = math.sin(2 * math.pi * t)                        # 1 while the left leg goes back
    bob = math.cos(4 * math.pi * (t - .18))                  # lowest in the middle of each step on the ground
    hips = Matrix.Translation((0, 0, -.065 - .025 * bob)) @ around(JOINTS["Hips"], (6, "X"), (7 * swing, "Z"))
    return pose(hips, spine=[(7, "X"), (-6 * swing, "Z")], chest=[(5, "X"), (-7 * swing, "Z")],
                head=[(-14, "X"), (6 * swing, "Z")], weapon=LOW, feet=feet)


def shoot(t):
    """One shot from the shoulder: a kick back, then settling. t: 0 to 1. Starts and ends in the aim pose."""
    kick = ease(t, 0, .12) * (1 - ease(t, .15, 1))
    return pose(chest=[(-2.5 * kick, "X")], head=[(-1.5 * kick, "X")],
                weapon=Matrix.Translation((0, .025 * kick, 0)) @ around(JOINTS["Weapon"], (-3 * kick, "X")))


def death(t):
    """Hit in the chest, the knees give way, down on the back, the weapon falls beside the body. t: 0 to 1."""
    hit, fall, settle = ease(t, 0, .18), ease(t, .1, .62) ** 1.3, ease(t, .55, .8)
    bounce = .035 * math.sin(math.pi * min(max((t - .6) / .2, 0), 1))
    down = Matrix.Translation(Vector((0, .30 * fall, (.19 - .93) * fall + bounce)))
    hips = down @ around(JOINTS["Hips"], (-88 * fall, "X"), (6 * fall, "Z"))
    feet = {}
    for side, out, far in (("L", .20, -.42), ("R", -.16, -.50)):
        ankle = JOINTS["Foot_" + side]
        slide = ease(t, .3, .8)                              # the feet slip forward as the body lands
        feet[side] = Matrix.Translation((Vector((out, far, .10)) - ankle) * slide) @ around(ankle, (-68 * slide, "X"))
    drop = ease(t, .15, .58)
    ground = Matrix.Translation(Vector((-.72, .25, .09)) - JOINTS["Weapon"]) @ around(JOINTS["Weapon"], (82, "Y"), (-24, "Z"))
    wrists = {"R": Vector((-.52, .95, .08)), "L": Vector((.56, .62, .08))}
    back = 14 * hit * (1 - settle)                           # arch of the back while falling
    return pose(hips, spine=[(-back * .5, "X")], chest=[(-back, "X")], head=[(16 * hit * (1 - fall), "X"), (22 * settle, "Z")],
                feet=feet, drop=drop, wrists=wrists, ground=ground)


CLIPS = {"idle": (idle, 4.0), "run": (run, .625), "shoot": (shoot, .375), "death": (death, 1.25)}   # name -> (pose at t, seconds)


def animate(body, turn):
    """Give the finished soldier its skeleton and animations.

    body: the joined mesh with its weights, already turned to face the way the game wants
    turn: the matrix that turned it, so that the bones and moves can follow
    Returns (skeleton object, function that puts it in a pose: strike(clip name, t)).
    """
    data = bpy.data.armatures.new("Skeleton")
    name = body.name                                         # the model's name goes to the skeleton, the top node
    body.name = body.data.name = "Mesh"
    rig = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, at in JOINTS.items():
        bone = data.edit_bones.new(name)
        bone.head = turn @ at
        bone.tail = bone.head + Vector((0, 0, .1))           # all bones point up, so no bone starts out turned
        if name in PARENT:
            bone.parent = data.edit_bones[PARENT[name]]
    bpy.ops.object.mode_set(mode="OBJECT")
    body.parent = rig
    body.modifiers.new("Skeleton", "ARMATURE").object = rig
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    back = turn.inverted()

    def strike(clip, t):
        """Put the skeleton in the pose of clip at t, 0 to 1. Returns the reach that was missing, in metres."""
        moves, short = CLIPS[clip][0](t)
        placed = {name: turn @ moves[name] @ back @ data.bones[name].matrix_local for name in JOINTS}
        for name in JOINTS:
            rest, above = data.bones[name].matrix_local, PARENT.get(name)
            local = data.bones[above].matrix_local.inverted() @ rest if above else rest
            now = placed[above].inverted() @ placed[name] if above else placed[name]
            basis = local.inverted() @ now
            rig.pose.bones[name].location = basis.to_translation()
            rig.pose.bones[name].rotation_quaternion = basis.to_quaternion()
        return short

    rig.animation_data_create()
    bpy.context.scene.render.fps = FPS
    for clip, (_, seconds) in CLIPS.items():
        action = rig.animation_data.action = bpy.data.actions.new(clip)
        frames = round(seconds * FPS)
        last = {}                                            # bone -> its previous rotation, to keep the short way round
        for frame in range(frames + 1):
            strike(clip, frame / frames)
            for bone in rig.pose.bones:
                turned = bone.rotation_quaternion.copy()
                if bone.name in last and turned.dot(last[bone.name]) < 0:
                    turned = Quaternion([-part for part in turned])
                bone.rotation_quaternion = last[bone.name] = turned
                bone.keyframe_insert("rotation_quaternion", frame=frame)
                bone.keyframe_insert("location", frame=frame)
        slot = rig.animation_data.action_slot
        rig.animation_data.action = None
        track = rig.animation_data.nla_tracks.new()          # one track per clip is what the glTF export reads
        track.name = clip
        strip = track.strips.new(clip, 0, action)
        strip.action_slot, strip.name = slot, clip
    return rig, strike


def describe():
    """The joint table as text for Astra."""
    return "\n".join(f"  {name}: ({at.x:.3f}, {at.y:.3f}, {at.z:.3f})" for name, at in JOINTS.items())
