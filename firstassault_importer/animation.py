"""Animation import: morpheme clips, KF sequences and controllers stored in NIF files.

All of it ends up in layered actions (Blender 5): one action per clip, one slot
per animated object, F-curves filled in bulk with ``foreach_set``.
"""
from __future__ import annotations

import os
import re

import bpy
import numpy as np

from .builder import BONE_FIX, BONE_UNFIX, SCALE, to_blender
from .core import keys, morpheme, xform
from .core.morpheme import norm_bone
from .core.nif import Nif

FPS = 30.0
LINEAR = 1  # Keyframe.interpolation enum value
CONSTANT = 0
SLIDE = 0.05  # cm; a bone whose offset changes more than this does not have a fixed length


# ------------------------------------------------------------------- F-curves

class ActionWriter:
    def __init__(self, name: str, rate: float = FPS, start: float = 1.0):
        self.action = bpy.data.actions.new(name)
        self.action.use_fake_user = True
        self.strip = self.action.layers.new("Layer").strips.new(type="KEYFRAME")
        self.start = start
        self.step = scene_fps() / rate
        self.last = start

    def bag(self, owner):
        kind = {"Object": "OBJECT", "ShaderNodeTree": "NODETREE", "Armature": "ARMATURE"}.get(
            type(owner).__name__, "OBJECT")
        slot = self.action.slots.new(kind, owner.name)
        ad = owner.animation_data or owner.animation_data_create()
        ad.action = self.action
        ad.action_slot = slot
        return self.strip.channelbag(slot, ensure=True)

    def curves(self, bag, path, values, group="", tol=1e-5, interpolation=LINEAR, first=0):
        """Key a (frames, components) array; constant components get a single key.

        Channels at rest need that key too: without it they keep the pose of the action used before.
        """
        values = np.asarray(values, "f8")
        if values.ndim == 1:
            values = values[:, None]
        scalar = values.shape[1] == 1
        for k in range(values.shape[1]):
            v = values[:, k]
            fc = bag.fcurves.new(path, index=0 if scalar else k, group_name=group)
            n = 1 if np.ptp(v) < tol * 0.1 else len(v)
            co = np.empty((n, 2), "f4")
            co[:, 0] = self.start + (first + np.arange(n)) * self.step
            co[:, 1] = v[:n]
            fc.keyframe_points.add(n)
            fc.keyframe_points.foreach_set("co", co.ravel())
            fc.keyframe_points.foreach_set("interpolation", np.full(n, interpolation, "i4"))
            fc.update()
        self.last = max(self.last, self.start + (first + len(values) - 1) * self.step)

    def finish(self, cyclic=False):
        a = self.action
        a.use_frame_range = True
        a.frame_start, a.frame_end = self.start, max(self.last, self.start + 1)
        a.use_cyclic = cyclic
        return a


def scene_fps():
    r = bpy.context.scene.render
    return r.fps / r.fps_base


def set_scene_range(action, fps=None):
    scene = bpy.context.scene
    if fps:
        scene.render.fps, scene.render.fps_base = int(round(fps)), 1.0
    scene.frame_start = int(action.frame_start)
    scene.frame_end = int(np.ceil(action.frame_end - 1e-3))
    scene.frame_set(scene.frame_start)


# ------------------------------------------------------------------- armatures

class RestPose:
    """Rest matrices of an armature as NIF-style node frames (metres)."""

    def __init__(self, arm):
        self.arm = arm
        bones = list(arm.data.bones)  # parents come first
        self.names = [b.name for b in bones]
        self.nodes = [b.get("fa_node", b.name) for b in bones]
        index = {n: i for i, n in enumerate(self.names)}
        self.parent = [index[b.parent.name] if b.parent else -1 for b in bones]
        self.world = np.array([np.array(b.matrix_local) for b in bones]) @ BONE_UNFIX
        self.local = np.array([self.world[i] if p < 0 else xform.rigid_inverse(self.world[p]) @ self.world[i]
                               for i, p in enumerate(self.parent)])

    def write(self, writer, bag, local):
        """``local``: {bone index: (frames, 4, 4)} parent-space node matrices."""
        for i, m in local.items():
            # basis = C^-1 rest_local^-1 anim_local C
            basis = BONE_UNFIX @ (xform.rigid_inverse(self.local[i]) @ m) @ BONE_FIX
            path = f'pose.bones["{bpy.utils.escape_identifier(self.names[i])}"]'
            group = self.names[i]
            writer.curves(bag, path + ".location", basis[:, :3, 3], group)
            s = np.linalg.norm(basis[:, :3, :3], axis=1)
            r = basis[:, :3, :3] / np.maximum(s[:, None, :], 1e-9)
            q = xform.continuous(xform.mat3_to_quat(r))
            if q[0, 3] < 0:
                q = -q
            writer.curves(bag, path + ".rotation_quaternion", q[:, [3, 0, 1, 2]], group)
            writer.curves(bag, path + ".scale", s, group, tol=1e-4)


# -------------------------------------------------------------- morpheme clips

_networks: dict[str, morpheme.Network] = {}


def load_network(path: str) -> morpheme.Network:
    net = _networks.get(path)
    if net is None:
        with open(path, "rb") as f:
            net = _networks[path] = morpheme.Network(f.read(), os.path.basename(path))
    return net


def clear_cache():
    _networks.clear()


def load_clip(network_path: str, file: str, armatures=()):
    net = load_network(network_path)
    info = net.by_file[file]
    with open(os.path.join(os.path.dirname(network_path), file), "rb") as f:
        clip = morpheme.read_clip(f.read(), info.name)
    rig, mapping = net.resolve(info, clip, set().union(*map(_node_names, armatures)))
    if rig.sliding is None:
        rig.sliding = _sliding_bones(net, os.path.dirname(network_path), rig)
    return info, clip, rig, mapping


def load_clips(network_path: str, file: str, armatures):
    """The clip, plus the one for the other half of a Tachikoma if one armature has both legs and arms. Legs first."""
    clips = [load_clip(network_path, file, armatures)]
    stem = os.path.splitext(os.path.basename(network_path))[0]
    upper = stem.lower().endswith("_upper")
    other = stem[:-6] if upper else stem + "_Upper"
    path = os.path.join(os.path.dirname(os.path.dirname(network_path)), other + "_runtimeBinary", other + ".nmb")
    if not os.path.isfile(path):
        return clips
    net, info = load_network(path), clips[0][0]
    here, there = ({norm_bone(n) for r in x.rigs for n in r.names} for x in (load_network(network_path), net))
    if not any(b & (here - there) and b & (there - here) for b in map(_node_names, armatures)):
        return clips
    name = info.name.lower()
    name = name.removesuffix("_upper") if upper else name + "_upper"
    states = {s.lower() for s in info.states}
    match = next((c for c in net.clips if c.name.lower() == name), None) or next(
        (c for c in net.clips if states & {s.lower() for s in c.states}), None)
    if match:
        clips.insert(0 if upper else 1, load_clip(path, match.file, armatures))
    return clips


def _node_names(arm):
    return {norm_bone(b.get("fa_node", b.name)) for b in arm.data.bones}


def _is_person(rig):
    """Characters and first-person arms, not machines."""
    return any(norm_bone(n) in ("bip01_pelvis", "bip01_l_forearm") for n in rig.names)


def _sliding_bones(net, folder, rig):
    """Bones of a machine that some clip moves within their parent, such as the body of a Tachikoma.

    Another clip can hold such a bone still but away from its rest position, which is a pose and not a bone length.
    Characters share clips, so only the clip itself counts for them.
    """
    out = np.zeros(len(rig.names), bool)
    if _is_person(rig) or not any(_fixed_length(n, False) for n in rig.names):
        return out
    for info in net.clips:
        try:
            with open(os.path.join(folder, info.file), "rb") as f:
                clip = morpheme.read_clip(f.read(), info.name)
        except (OSError, morpheme.MorphemeError):
            continue
        used, mapping = net.resolve(info, clip)
        if used is rig:
            for k, channel in enumerate(clip.pos_channels):
                if channel in mapping and np.ptp(clip.positions[:, k], axis=0).max() > SLIDE:
                    out[mapping[channel]] = True
    return out


def rig_locals(clip, rig, mapping):
    """Parent-space (frames, bones, 4, 4) in metres, plus which bones the clip moves."""
    n, frames = len(rig.names), clip.num_frames
    t = np.repeat(rig.positions[None], frames, 0)
    q = np.repeat(rig.rotations[None], frames, 0)
    moved = np.zeros(n, bool)
    slides = np.zeros(n, bool)
    for channels, src, dst in ((clip.pos_channels, clip.positions, t), (clip.rot_channels, clip.rotations, q)):
        pairs = [(k, mapping[c]) for k, c in enumerate(channels) if c in mapping]
        if pairs:
            k, b = np.array(pairs).T
            dst[:, b] = src[:, k]
            moved[b] = True
            if dst is t:
                slides[b] = np.ptp(src[:, k], axis=0).max(1) > SLIDE
    return xform.compose(t * SCALE, q), moved, slides


def add_event_markers(action, events, start, length):
    """Pose markers for a clip's events. Ranges get one at each end, and can go on at the start of the clip."""
    for e in events:
        times = [(e.name, e.start)] if e.length is None else [(f"{e.name} start", e.start),
                                                              (f"{e.name} end", (e.start + e.length) % 1)]
        for text, t in times:
            action.pose_markers.new(text).frame = round(start + t * length)


def apply_clip(armatures, clips, name="", keep_proportions=True, root_motion=True, markers=True, game_range=True):
    """Put a clip on one or more armatures (body, weapon, ...) that share a rig.

    Bones are matched by name.  Every armature gets its own slot in one action.  ``clips`` comes from ``load_clips``:
    of a second one, only the bones that the first does not have are used.
    """
    # bodies first, so that a loose weapon can follow the hand it belongs to
    poses = sorted((RestPose(a) for a in armatures), key=lambda p: -len(p.names))
    solved = [_solve(poses, *c[1:], keep_proportions, root_motion) for c in clips]
    if not any(have for _, have in solved[0]):
        return None, 0
    info, clip = clips[0][:2]
    writer = ActionWriter(name or info.name, clip.rate or FPS)
    matched_total = 0
    for pose, (out, have), *others in zip(poses, *solved):
        if not have:
            continue
        for more, bones in others:
            for i in bones - have:
                out[i] = more[i].copy()
                if pose.parent[i] not in bones - have:  # where the halves join, the model has the only valid offset
                    out[i][:, :3, 3] = pose.local[i][:3, 3]
            have = have | bones
        matched_total += len(have)
        pose.write(writer, writer.bag(pose.arm), out)
    action = writer.finish(cyclic=info.loop)
    spans, states = [], {}
    for info, clip, *_ in clips:
        length = clip.num_frames - 1
        if length:
            first = round(info.start * length)
            spans.append((first, max(round(info.end * length), first + 1)))
        if markers:
            add_event_markers(action, info.events, writer.start, length * writer.step)
        for s in info.states:
            states.setdefault(s.lower(), s)  # the two halves do not always agree on capitals
    if game_range and spans:
        action.frame_start = writer.start + min(first for first, _ in spans) * writer.step
        action.frame_end = writer.start + max(last for _, last in spans) * writer.step
    action["fa_clip"] = ", ".join(clip.name for _, clip, *_ in clips)
    action["fa_states"] = ", ".join(states.values())
    return action, matched_total


def _solve(poses, clip, rig, mapping, keep_proportions, root_motion):
    """[({bone index: parent-space matrices}, indices of the bones the rig has)] for each armature."""
    local, moved, slides = rig_locals(clip, rig, mapping)
    if rig.sliding is not None:
        slides |= rig.sliding
    rig_index = {norm_bone(n): i for i, n in enumerate(rig.names)}
    rig_rest = xform.compose(rig.positions * SCALE, rig.rotations)
    frames = clip.num_frames
    person = _is_person(rig)
    if root_motion and clip.root_positions is not None:
        m = xform.compose(clip.root_positions * SCALE, clip.root_rotations)
        local[:, rig.trajectory] = m @ local[:, rig.trajectory]
    solved: dict[int, np.ndarray] = {}  # rig bone -> armature-space matrices of the first armature that has it
    result = []

    def chain(bone, stop):
        """Matrix of a rig bone relative to the nearest ancestor in ``stop``."""
        m = local[:, bone]
        p = rig.parents[bone]
        while p >= 0 and p not in stop:
            m = local[:, p] @ m
            p = rig.parents[p]
        return m, p

    for pose in poses:
        match = [rig_index.get(norm_bone(n), -1) for n in pose.nodes]
        have = {r for r in match if r >= 0}
        if not have:
            result.append(({}, have))
            continue
        held_by = rig_index.get(norm_bone(pose.arm.parent_bone), -1) if pose.arm.parent_type == "BONE" else -1
        out, world = {}, {}
        rig_bone_to_index = {r: i for i, r in enumerate(match) if r >= 0}
        for i, r in enumerate(match):
            p = pose.parent[i]
            parent_world = world[p] if p >= 0 else None
            if r < 0:
                world[i] = pose.local[i] if p < 0 else parent_world @ pose.local[i]
                out[i] = pose.local[i][None]  # not in this skeleton, for example the face in a combat clip
                continue
            anchors = {x for x in rig_bone_to_index if rig_bone_to_index[x] < i}
            if held_by >= 0:
                anchors.add(held_by)
            elif not any(_is_ancestor(rig, a, r) for a in anchors):
                anchors |= set(solved)
            m, a = chain(r, anchors)
            if keep_proportions and norm_bone(rig.names[r]) == "bip01":
                start = rig_rest_world(rig, rig_rest, r)[:3, 3]
                # the leg length is the height of the hips: the root of the M249 rigs is 10 cm below them
                hip = rig_index.get("bip01_pelvis", r)
                hip = hip if hip in rig_bone_to_index else r
                height, own = rig_rest_world(rig, rig_rest, hip)[2, 3], pose.world[rig_bone_to_index[hip]][2, 3]
                k = own / height if height > 0.1 else 1
                if height < 0.1 < own:  # upper-body rig that sits on a socket in the game
                    m = m.copy()
                    m[:, :3, 3] += pose.world[i][:3, 3] - start
                elif 0.5 < k < 2:
                    m = m.copy()
                    m[:, :3, 3] *= k
            if a >= 0 and a == held_by and a not in rig_bone_to_index:
                w = m
            elif a >= 0:
                w = (world[rig_bone_to_index[a]] if a in rig_bone_to_index else solved[a]) @ m
            else:
                w = m
            w = np.broadcast_to(w, (frames, 4, 4))
            if keep_proportions and p >= 0 and _fixed_length(rig.names[r], slides[r]):
                own = pose.local[i][:3, 3]
                if person and match[p] == rig.parents[r]:
                    own = _swing(own, local[0, r, :3, 3])
                w = w.copy()
                w[:, :3, 3] = parent_world[..., :3, :3] @ own + parent_world[..., :3, 3]
            world[i] = w
            out[i] = world[i] if p < 0 else xform.rigid_inverse(np.broadcast_to(parent_world, (frames, 4, 4))) @ world[i]
        if held_by < 0:
            for i, r in enumerate(match):
                if r >= 0:
                    solved.setdefault(r, world[i])
        result.append((out, {i for i, r in enumerate(match) if r >= 0}))
    return result


def rig_rest_world(rig, rest, bone):
    m = rest[bone]
    p = rig.parents[bone]
    while p >= 0:
        m = rest[p] @ m
        p = rig.parents[p]
    return m


def _is_ancestor(rig, a, b):
    p = rig.parents[b]
    while p >= 0:
        if p == a:
            return True
        p = rig.parents[p]
    return False


def _fixed_length(name, slides):
    """Biped bones whose offset is constant: the model's own bone length wins over the rig's."""
    n = norm_bone(name)
    return not slides and n.startswith("bip01_") and not n.endswith("footsteps")


def _swing(own, clip):
    """The model's bone length in the direction the clip gives: collarbones swing around the spine.

    With quite another length the clip was made for a different build, and the model's own offset is kept.
    """
    a, b = np.linalg.norm(own), np.linalg.norm(clip)
    if b < 1e-3 or abs(a - b) > 0.1 * a or own @ clip < 0:
        return own
    return clip * (a / b)


# --------------------------------------------------------------- NIF controllers

def node_controller(nif: Nif, b):
    """Interpolator of an animated NiTransformController, if there is one."""
    for c in nif.controllers(b):
        if c.type == "NiTransformController":
            i = nif.block(c.interpolator)
            if keys.is_animated(nif, i):
                return c, i
    return None


def _node_matrices(nif, b, interp, times):
    t, q, s = keys.sample_transform(nif, interp, times)
    n = len(times)
    if t is None:
        t = np.tile(b.translation, (n, 1))
    if q is None:
        q = np.tile(xform.mat3_to_quat(np.array(b.rotation).reshape(1, 3, 3))[0], (n, 1))
    if s is None:
        s = np.full(n, b.scale)
    return to_blender(xform.compose(t, q, s))


def _write_object(writer, ob, m):
    bag = writer.bag(ob)
    s = np.linalg.norm(m[:, :3, :3], axis=1)
    q = xform.continuous(xform.mat3_to_quat(m[:, :3, :3] / np.maximum(s[:, None, :], 1e-9)))
    ob.rotation_mode = "QUATERNION"
    writer.curves(bag, "location", m[:, :3, 3])
    writer.curves(bag, "rotation_quaternion", q[:, [3, 0, 1, 2]])
    writer.curves(bag, "scale", s, tol=1e-4)
    return bag


def named_sequences(nif: Nif):
    """[(name, start, end, loops)]: parts of a model's timeline named in its text keys, in seconds."""
    out = []
    for block in nif.of_type("NiTextKeyExtraData"):
        part = None
        for time, text in block.value:
            begin = re.match(r"start -name (\S+)", text)
            if begin:
                part = begin[1], time, "-loop" in text
            elif part and text.startswith("end"):
                out.append((part[0], part[1], time, part[2]))
                part = None
    return out


def apply_nif_controllers(builder):
    """Transform animation stored inside the NIF itself. Named parts of it also become actions of their own."""
    nif, s, res = builder.nif, builder.scene, builder.result
    found = {}
    lo, hi = np.inf, -np.inf
    for i in s.order:
        b = nif.block(i)
        c = node_controller(nif, b)
        if c and (i in builder.bones or i in getattr(builder, "node_objects", {})):
            found[i] = c[1]
            lo, hi = min(lo, c[0].start), max(hi, c[0].stop)
    if not found or not hi > lo or hi - lo > 600:
        return None
    parts = named_sequences(nif)
    if len(parts) < 2:  # a single name covers the whole timeline or is left over from a longer one
        parts = []
    for name, first, last, loops in parts:
        _write_controllers(builder, found, first, last, f"{res.name}: {name}").use_cyclic = loops
    action = _write_controllers(builder, found, lo, hi, res.name)  # comes last, so it is the active one
    for name, first, last, _ in parts:
        for text, time in ((f"{name} start", first), (f"{name} end", last)):
            action.pose_markers.new(text).frame = round(action.frame_start + (time - lo) * scene_fps())
    return action


def _write_controllers(builder, found, first, last, name):
    nif, s, res = builder.nif, builder.scene, builder.result
    times = np.arange(int(np.ceil((last - first) * FPS - 1e-3)) + 1) / FPS + first
    writer = ActionWriter(name)
    if builder.bones:
        pose = RestPose(res.armature)
        index = {n: k for k, n in enumerate(pose.names)}
        out = {}
        for i, interp in found.items():
            k = index[builder.bones[i]]
            m = xform.orthonormal(_node_matrices(nif, nif.block(i), interp, times))
            # nodes between this bone and its parent bone are static
            q = s.parent[i]
            skipped = np.eye(4)
            while q >= 0 and q not in builder.bones:
                skipped = xform.orthonormal(_local(nif.block(q))) @ skipped
                q = s.parent[q]
            out[k] = skipped @ m
        pose.write(writer, writer.bag(res.armature), out)
    else:
        for i, interp in found.items():
            ob = builder.node_objects[i]
            m = _node_matrices(nif, nif.block(i), interp, times)
            q, pre = s.parent[i], np.eye(4)
            while q >= 0 and q not in builder.node_objects:
                pre = to_blender(_local(nif.block(q))) @ pre
                q = s.parent[q]
            _write_object(writer, ob, pre @ m)
    return writer.finish()


def _local(b):
    from .builder import local_matrix
    return to_blender(local_matrix(b))


# -------------------------------------------------------------------- KF files

def apply_kf(nif: Nif, targets, name):
    """Apply every NiSequenceData in a .kf to objects (by node name) or an armature.

    ``targets``: an armature object or {node name: object}.
    """
    actions = []
    for seq in nif.of_type("NiSequenceData"):
        n = max(2, int(np.ceil(seq.duration * FPS - 1e-3)) + 1)
        times = np.minimum(np.arange(n) / FPS, seq.duration)
        writer = ActionWriter(f"{name}: {seq.name}")
        hits = 0
        pose = bag = None
        out = {}
        if not isinstance(targets, dict):
            pose = RestPose(targets)
            by_node = {norm_bone(x): k for k, x in enumerate(pose.nodes)}
        for e in map(nif.block, seq.evaluators):
            if e is None or "Transform" not in e.type:
                continue
            t, q, s = keys.sample_transform(nif, e, times)
            if t is None and q is None and s is None:
                continue
            if pose is not None:
                k = by_node.get(norm_bone(e.node))
                if k is None:
                    continue
                rest = pose.local[k]
            else:
                ob = targets.get(e.node)
                if ob is None:
                    continue
                rest = np.array(ob.matrix_basis)  # not matrix_local, which includes constraints
            rs = np.linalg.norm(rest[:3, :3], axis=0)
            m = xform.compose(np.tile(rest[:3, 3], (n, 1)) if t is None else t * SCALE,
                              np.tile(xform.mat3_to_quat((rest[:3, :3] / rs)[None])[0], (n, 1)) if q is None else q,
                              np.full(n, rs[0]) if s is None else s)
            hits += 1
            if pose is not None:
                out[k] = xform.orthonormal(m)
            else:
                _write_object(writer, ob, m)
        if pose is not None and out:
            pose.write(writer, writer.bag(targets), out)
        if hits:
            actions.append(writer.finish(cyclic=seq.cycle == 0))
        else:
            bpy.data.actions.remove(writer.action)
    return actions

