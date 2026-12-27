"""The game's ragdoll as Blender rigid bodies: one capsule per bone, which follows the clip and later leads the bone.

Blender measures the limits of a joint from the pose in which it builds the joint, the game from a pose of its own.
The bodies therefore start in that pose, and are then keyed to the clip until the character is let go.
"""
from __future__ import annotations

import bpy
import numpy as np
from bpy_extras import anim_utils
from mathutils import Matrix

from . import animation
from .builder import BONE_FIX, BONE_UNFIX, SCALE
from .core import morpheme, xform
from .core.morpheme import norm_bone

TAG = "fa_ragdoll"  # on the armature: the collection of the ragdoll. On its objects: the armature. On its action: the clip
FOLLOW = "FA Ragdoll"  # name of the constraints on the bones
START = 2  # frames in the pose from which the limits count. Blender builds the joints on the second one
LEAD = START + 2  # the bodies need two more frames along the clip to pick up its speed
BONES = {"bip01", *(f"bip01_{n}" for n in ("pelvis", "spine", "spine1", "spine2", "neck", "head")),
         *(f"bip01_{side}_{n}" for side in "lr" for n in ("clavicle", "upperarm", "forearm", "thigh", "calf"))}


class RagdollError(Exception):
    pass


def load(data_dir):
    """The game's ragdolls: one for men, one for women."""
    out = []
    for path in morpheme.find_networks(data_dir):
        with open(path, "rb") as f:
            ragdoll = morpheme.read_ragdoll(f.read(), path)
        if ragdoll:
            out.append(ragdoll)
    return out


def is_character(arm):
    """Whether an armature has all the bones of a ragdoll. First-person hands lack two of the spine."""
    return BONES <= {norm_bone(b.get("fa_node", b.name)) for b in arm.data.bones}


def choose(arm, ragdolls):
    """The ragdoll whose joints are closest to those of the model, and the name of the bone for each body."""
    pose = animation.RestPose(arm)
    index = {norm_bone(n): i for i, n in enumerate(pose.nodes)}
    best = None
    for r in ragdolls:
        bones = [index.get(norm_bone(b.bone)) for b in r.bodies]
        if None in bones:
            continue
        w = pose.world[bones]
        error = sum(np.linalg.norm(_offset(w, j) / SCALE - j.frames[0][:3, 3]) for j in r.joints)
        if best is None or error < best[0]:
            best = error, r, [pose.names[i] for i in bones]
    if best is None:
        raise RagdollError(f"No ragdoll in the game's files fits {arm.name}")
    return best[1:]


def build(arm, ragdoll, bones, held=(), frame=None, mass=70.0, length=150, floor=True, stiffness=0.02):
    """Let a character go limp at a frame. Returns that frame: the simulation needs a few before it.

    ``stiffness``: part of the strength of the game's joints that is left. 0 leaves out their damping too.
    """
    scene = bpy.context.scene
    world = _world(scene)
    remove(arm)
    first = world.point_cache.frame_start
    release = max(scene.frame_current if frame is None else frame, first + LEAD)
    last = release + length
    size = SCALE * arm.matrix_world.median_scale

    path = _sample(scene, arm, bones, first + START, release)
    zero, pivots = path[0].copy(), []  # the pose from which the limits count: both frames of every joint coincide
    for j in ragdoll.joints:
        mine, childs = map(xform.orthonormal, j.frames)
        mine[:3, 3] = _offset(path[-1], j)  # the model has its own bone lengths
        pivots.append(zero[j.parent] @ mine)
        zero[j.child] = pivots[-1] @ xform.rigid_inverse(childs)
    path = np.concatenate((np.repeat(zero[None], START, 0), path))

    collection = bpy.data.collections.new(f"{arm.name} ragdoll")
    scene.collection.children.link(collection)
    arm[TAG] = collection

    def add(name, data=None, matrix=None):
        ob = bpy.data.objects.new(name, data)
        ob.hide_render = True
        ob[TAG] = arm
        if matrix is not None:
            ob.matrix_world = Matrix(matrix)
        collection.objects.link(ob)
        return ob

    bodies, leads, hidden = [], [], []
    shapes = [xform.orthonormal(b.capsule) for b in ragdoll.bodies]
    for b, shape, m in zip(ragdoll.bodies, shapes, zero):
        shape[:3, 3] *= size
        ob = add(f"{b.bone} body", _capsule(f"{b.bone} body", b.radius * size, b.height * size), m @ shape)
        ob.rotation_mode = "QUATERNION"
        ob.display_type = "WIRE"
        ob.show_in_front = True
        bodies.append(ob)
        lead = add(f"{b.bone} lead")  # the capsule has other axes than the bone, which cannot follow it directly
        lead.parent = ob
        lead.matrix_local = Matrix(xform.rigid_inverse(shape) @ BONE_FIX)
        leads.append(lead)
    _make_rigid(bodies, "ACTIVE")
    masses = np.array([b.radius ** 2 * (b.height + b.radius * 4 / 3) for b in ragdoll.bodies])
    masses *= mass / masses.sum()  # by volume
    writer = animation.ActionWriter(f"{arm.name} ragdoll bodies", animation.scene_fps(), first)
    for i, (b, ob) in enumerate(zip(ragdoll.bodies, bodies)):
        rb = ob.rigid_body
        rb.collision_shape = "CAPSULE"
        rb.mass = masses[i]
        rb.friction, rb.restitution = b.friction, 0
        m = path[:, i] @ shapes[i]
        bag = writer.bag(ob)
        writer.curves(bag, "location", m[:, :3, 3])
        writer.curves(bag, "rotation_quaternion", xform.continuous(xform.mat3_to_quat(m[:, :3, :3]))[:, [3, 0, 1, 2]])
        # "kinematic" is Animated in the interface. Off, the simulation takes over
        writer.curves(bag, "rigid_body.kinematic", np.arange(first, release + 2) <= release,
                      interpolation=animation.CONSTANT)
    writer.finish()

    for j, m in zip(ragdoll.joints, pivots):
        ob = add(f"{ragdoll.bodies[j.child].bone} joint", matrix=m)
        c = _join(ob, bodies[j.parent], bodies[j.child])
        for k, axis in enumerate("xyz"):
            setattr(c, f"use_limit_lin_{axis}", True)
            setattr(c, f"limit_lin_{axis}_lower", 0)
            setattr(c, f"limit_lin_{axis}_upper", 0)
            setattr(c, f"use_limit_ang_{axis}", True)
            setattr(c, f"limit_ang_{axis}_lower", -j.high[k])  # Blender counts these angles backwards
            setattr(c, f"limit_ang_{axis}_upper", -j.low[k])
        c.use_override_solver_iterations, c.solver_iterations = True, 50  # with the usual 10, joints gape by centimetres
        hidden.append(ob)
        if stiffness:
            ob = add(f"{ragdoll.bodies[j.child].bone} spring", matrix=m)
            c = _join(ob, bodies[j.parent], bodies[j.child], "GENERIC_SPRING")
            c.spring_type = "SPRING2"  # in units of torque. It pulls to the pose in which Blender builds the joint
            inertia = _inertia(ragdoll.bodies[j.child], masses[j.child], zero[j.child] @ shapes[j.child], m, size)
            for axis, i in zip("xyz", inertia):
                setattr(c, f"use_spring_ang_{axis}", True)
                setattr(c, f"spring_stiffness_ang_{axis}", stiffness * j.spring * i)
                setattr(c, f"spring_damping_ang_{axis}", j.damping * i)
            hidden.append(ob)
    for a, b in sorted(ragdoll.apart):
        ob = add(f"{ragdoll.bodies[a].bone} {ragdoll.bodies[b].bone} no collision", matrix=zero[b])
        _join(ob, bodies[a], bodies[b])  # without limits, all it does is to keep the two from colliding
        hidden.append(ob)
    if floor:
        x, y = path[-1, 0, :2, 3]
        ob = add("Ragdoll floor", _box("Ragdoll floor", 20, 1),
                 Matrix.Translation((x, y, arm.matrix_world.translation.z - 0.5)))
        ob.display_type = "WIRE"
        _make_rigid([ob], "PASSIVE")
        ob.rigid_body.collision_shape = "BOX"
        ob.rigid_body.friction = 1  # Blender multiplies it with that of the body
    _follow(arm, bones, leads, ragdoll)
    _hold_clip(arm, held, first, release, last)
    for ob in hidden + leads:
        ob.hide_set(True)
    world.point_cache.frame_end = max(world.point_cache.frame_end, last)
    scene.frame_end = max(scene.frame_end, last)
    scene.frame_set(first)  # a simulation can only be played from its start
    return release


def remove(arm) -> bool:
    """Delete an armature's ragdoll and give it its clip back."""
    if TAG not in arm:
        return False
    for bone in arm.pose.bones:
        for c in [c for c in bone.constraints if c.name.startswith(FOLLOW)]:
            bone.constraints.remove(c)
    action = arm.animation_data and arm.animation_data.action
    if action and action.get("fa_ragdoll_action"):
        for ob in [o for o in bpy.data.objects if o.animation_data and o.animation_data.action == action]:
            _use_action(ob, action.get(TAG))
        bpy.data.actions.remove(action)
    objects = [ob for ob in bpy.data.objects if ob.get(TAG) == arm]
    trash = {ob.animation_data.action for ob in objects if ob.animation_data and ob.animation_data.action}
    trash |= {ob.data for ob in objects if ob.data}
    # Blender crashes if a joint outlives its bodies, or if bpy.data deletes either while the simulation has them
    joints = [ob for ob in objects if ob.rigid_body_constraint]
    for some in (joints, [ob for ob in objects if ob not in joints]):
        if some:
            with bpy.context.temp_override(selected_objects=some):
                bpy.ops.object.delete()
    collection = arm[TAG]
    del arm[TAG]
    if collection and not collection.all_objects and not collection.children:  # someone may have put more into it
        trash.add(collection)
    bpy.data.batch_remove(trash)
    return True


# --------------------------------------------------------------------- helpers

def _offset(world, joint):
    """Where a joint is, seen from its parent body. ``world``: a matrix per body."""
    return (xform.rigid_inverse(world[joint.parent]) @ world[joint.child] @ joint.frames[1])[:3, 3]


def _world(scene):
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
        scene.rigidbody_world.point_cache.frame_start = scene.frame_start
    if scene.rigidbody_world.point_cache.is_baked:
        raise RagdollError("The scene's rigid body simulation is baked. Delete the bake first (Scene > Rigid Body World > Cache)")
    return scene.rigidbody_world


def _sample(scene, arm, bones, first, last):
    """(frames, bones, 4, 4): the bones as the game sees them, in world space and without scale."""
    out = []
    for frame in range(first, last + 1):
        scene.frame_set(frame)
        out.append(np.array(arm.matrix_world) @ np.array([arm.pose.bones[b].matrix for b in bones]) @ BONE_UNFIX)
    return xform.orthonormal(np.array(out))


def _activate(objects):
    view = bpy.context.view_layer
    view.update()  # objects made a moment ago cannot be selected before this
    for ob in view.objects.selected:
        ob.select_set(False)
    for ob in objects:
        ob.select_set(True)
    view.objects.active = objects[0]


def _make_rigid(objects, kind):
    _activate(objects)
    bpy.ops.rigidbody.objects_add(type=kind)


def _join(ob, a, b, kind="GENERIC"):
    _activate([ob])
    bpy.ops.rigidbody.constraint_add(type=kind)
    c = ob.rigid_body_constraint
    c.object1, c.object2 = a, b
    c.disable_collisions = True
    return c


def _inertia(body, mass, capsule, joint, size):
    """Moments of inertia of a body around the three axes of a joint. ``capsule``, ``joint``: matrices in world space."""
    radius, half = body.radius * size, (body.height / 2 + body.radius) * size
    along, across = mass * radius ** 2 * 2 / 3, mass * (radius ** 2 + half ** 2) / 3  # Bullet takes the box around it
    axes, arm = joint[:3, :3].T, capsule[:3, 3] - joint[:3, 3]
    return across + (along - across) * (axes @ capsule[:3, 2]) ** 2 + mass * (arm @ arm - (axes @ arm) ** 2)


def _follow(arm, bones, leads, ragdoll):
    """The bones turn with their bodies. Only the hips move with them too, so that no bone is stretched."""
    moves = {0} | {j.child for j in ragdoll.joints if np.linalg.norm(j.frames[0][:3, 3]) < 0.01}
    for i, (name, lead) in enumerate(zip(bones, leads)):
        for kind in ("COPY_LOCATION", "COPY_ROTATION") if i in moves else ("COPY_ROTATION",):
            c = arm.pose.bones[name].constraints.new(kind)
            c.name = FOLLOW
            c.target = lead


def _use_action(ob, action):
    slot = ob.animation_data.action_slot
    name = slot.identifier if slot else ""
    ob.animation_data.action = action
    if action and name in action.slots:
        ob.animation_data.action_slot = action.slots[name]


def _hold_clip(arm, held, first, release, last):
    """Let the bodies lead from the release on, in a copy of the clip that stands still from there on.

    Otherwise hands, feet and the held weapon, which have no body of their own, would go on with the clip.
    """
    ad = arm.animation_data or arm.animation_data_create()
    clip = ad.action if ad.action_slot else None
    action = clip.copy() if clip else bpy.data.actions.new(arm.name)
    action.name = f"{clip.name if clip else arm.name} ragdoll"
    action["fa_ragdoll_action"] = True
    if clip:
        action[TAG] = clip
    for ob in (arm, *held) if clip else ():
        if ob.animation_data and ob.animation_data.action == clip and ob.animation_data.action_slot:
            _use_action(ob, action)
            for fc in anim_utils.action_ensure_channelbag_for_slot(action, ob.animation_data.action_slot).fcurves:
                hold = fc.modifiers.new("LIMITS")  # of time, not of the value
                hold.use_max_x, hold.max_x = True, release
    if not clip:
        ad.action = action
        ad.action_slot = action.slots.new("OBJECT", arm.name)
    bag = anim_utils.action_ensure_channelbag_for_slot(action, ad.action_slot)
    for bone in arm.pose.bones:
        for c in bone.constraints:
            if c.name.startswith(FOLLOW):
                fc = bag.fcurves.new(c.path_from_id("influence"), group_name=bone.name)
                fc.keyframe_points.add(2)
                fc.keyframe_points.foreach_set("co", (first, 0, release + 1, 1))
                fc.keyframe_points.foreach_set("interpolation", (animation.CONSTANT,) * 2)
                fc.update()
    action.use_frame_range, action.use_cyclic = True, False
    action.frame_start, action.frame_end = first, last


def _capsule(name, radius, height, sides=12, rings=3):
    """A capsule along Z. Blender takes its radius and length from the size of the mesh."""
    bow = np.linspace(0, np.pi / 2, rings + 1)[:-1]
    r = radius * np.cos(np.concatenate((-bow[::-1], bow)))
    z = radius * np.sin(np.concatenate((-bow[::-1], bow))) + height / 2 * np.repeat((-1, 1), rings)
    turn = np.arange(sides) * 2 * np.pi / sides
    points = [(a * np.cos(t), a * np.sin(t), b) for a, b in zip(r, z) for t in turn]
    low, high = len(points), len(points) + 1
    points += [(0, 0, -height / 2 - radius), (0, 0, height / 2 + radius)]
    top = len(points) - 2 - sides
    faces = [(k * sides + i, k * sides + (i + 1) % sides, (k + 1) * sides + (i + 1) % sides, (k + 1) * sides + i)
             for k in range(2 * rings - 1) for i in range(sides)]
    faces += [(low, (i + 1) % sides, i) for i in range(sides)]
    faces += [(high, top + i, top + (i + 1) % sides) for i in range(sides)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(points, [], faces)
    return me


def _box(name, width, height):
    x, z = width / 2, height / 2
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a, b, c) for c in (-z, z) for a, b in ((-x, -x), (x, -x), (x, x), (-x, x))], [],
                   [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    return me
