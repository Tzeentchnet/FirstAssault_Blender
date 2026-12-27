"""NaturalMotion morpheme runtime files: ``.nmb`` networks, ``.qsa`` and ``.nsa`` clips.

Only what an importer needs is read: rigs, channel maps, clip names, how the
network plays each clip (rig, loop, range, events), ragdolls, and the clips themselves.  Decoding is vectorised over (frames, channels).

Conventions: quaternions are (x, y, z, w); rotations are stored as
``axis * tan(angle / 4)`` vectors split into a coarse 8-bit offset and a finer
delta, recombined as ``offset * delta``.
"""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np


class MorphemeError(Exception):
    pass


def _u32(d, o, n=1):
    return struct.unpack_from(f"<{n}I", d, o)


def _align(p, a):
    return (p + a - 1) // a * a


# ----------------------------------------------------------------- quaternions

def quat_mul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0)
    bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack((aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz), -1)


def quat_conj(q):
    return q * np.array((-1.0, -1.0, -1.0, 1.0))


def from_tan_quarter(v):
    s = (v * v).sum(-1, keepdims=True)
    return np.concatenate((2 * v, 1 - s), -1) / (1 + s)


def quat_exp(v):
    """exp of a half-angle vector."""
    a = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.concatenate((v * np.sinc(a / np.pi), np.cos(a)), -1)


def quat_log(q):
    s = np.linalg.norm(q[..., :3], axis=-1, keepdims=True)
    k = np.where(s > 1e-9, np.arctan2(s, q[..., 3:]) / np.maximum(s, 1e-9), 1.0)
    return q[..., :3] * k


# ------------------------------------------------------------------ containers

@dataclass
class Rig:
    names: list
    parents: list
    positions: np.ndarray  # (n, 3) bind pose, parent space
    rotations: np.ndarray  # (n, 4)
    trajectory: int
    root: int
    sliding: np.ndarray | None = None  # (n,) bones without a fixed length, filled in by animation.load_clip


@dataclass
class ChannelMap:
    num_bones: int
    bones: tuple  # channel -> rig bone, 0 = channel is not in the rig


@dataclass
class Clip:
    name: str
    duration: float
    rate: float
    num_frames: int
    pos_channels: list
    rot_channels: list
    positions: np.ndarray  # (frames, len(pos_channels), 3)
    rotations: np.ndarray  # (frames, len(rot_channels), 4)
    root_positions: np.ndarray | None = None
    root_rotations: np.ndarray | None = None
    object_space: int | None = None  # rotations from this index on are relative to the character, not the parent


@dataclass(frozen=True)
class Event:
    """Something that happens during a clip; times are fractions of the whole clip."""
    name: str
    start: float
    length: float | None = None  # None: a moment. Ranges can run past the end and go on at the start


@dataclass
class ClipInfo:
    file: str
    name: str
    source: str
    skeletons: list = field(default_factory=list)  # (rig, channel map) for every weapon that uses the clip
    states: list = field(default_factory=list)  # paths in the state machine, such as "Weapon|Reload"
    loop: bool = False
    start: float = 0.0  # the part the game plays, as fractions of the clip
    end: float = 1.0
    events: list = field(default_factory=list)


@dataclass
class Body:
    """Part of a ragdoll: a capsule on a bone. Lengths are in centimetres."""
    bone: str
    capsule: np.ndarray  # (4, 4) relative to the bone. The capsule lies along its Z axis, with the origin in the middle
    radius: float
    height: float  # between the centres of the half spheres
    friction: float


@dataclass
class Joint:
    """Joins two bodies. The limits count from the pose in which both frames coincide."""
    parent: int
    child: int
    frames: tuple  # two (4, 4), relative to the parent and to the child
    low: tuple  # radians: twist around X, swing around Y and Z
    high: tuple
    spring: float  # pull towards that pose. Probably an angular acceleration: 1/s² for each radian ...
    damping: float  # ... and 1/s


@dataclass
class Ragdoll:
    bodies: list
    joints: list  # the joint of a body comes before those of its children
    apart: set  # pairs of bodies that do not collide, besides those with a joint


RIG, MAP, EVENTS, RANGES, PHYSICS, NETWORK, FILES = 1, 2, 3, 4, 6, 10, 13  # asset types
PLAY_CLIP = 104  # node type
RIG_ATTRIBUTE, CLIP_ATTRIBUTE = 0x14FFFF, 0x15FFFF


def norm_bone(name: str) -> str:
    return name.strip().replace(" ", "_").lower()


def _string_table(d, o):
    n, size, ids, offs, blob = _u32(d, o, 5)
    data = bytes(d[o + blob:o + blob + size])
    out = {}
    for i, p in zip(_u32(d, o + ids, n), _u32(d, o + offs, n)):
        out.setdefault(i, data[p:data.index(b"\0", p)].decode("latin-1"))  # nodes are listed again with short names
    return out


def _assets(data, name=""):
    """(type, id, offset, size) of everything in an .nmb file."""
    p = 0
    while p + 40 <= len(data):
        magic, _ver, kind, ident = _u32(data, p, 4)
        if magic != 0x18:
            raise MorphemeError(f"{name}: bad asset header at {p:#x}")
        size, align = _u32(data, p + 32, 2)
        q = _align(p + 40, max(align, 1))
        yield kind, ident, q, size
        p = _align(q + size, 4)


class Network:
    def __init__(self, data, name=""):
        self.name = name
        self.rigs: list[Rig] = []
        self.maps: dict[int, ChannelMap] = {}
        self.clips: list[ClipInfo] = []
        assets = list(_assets(data, name))
        rig_ids, tracks = {}, {}
        for kind, ident, q, size in assets:
            if kind == RIG:
                rig_ids[ident] = len(self.rigs)
                self.rigs.append(self._rig(data, q))
            elif kind == MAP:
                self.maps[ident] = self._map(data, q)
            elif kind in (EVENTS, RANGES):
                tracks[ident] = self._track(data, q, kind)
            elif kind == FILES:
                self._files(data, q)
        for kind, ident, q, size in assets:
            if kind == NETWORK:
                self._nodes(data[q:q + size], rig_ids, tracks)
        self.by_file = {c.file: c for c in self.clips}

    @staticmethod
    def _rig(d, q):
        hier, traj, root, names, bind = _u32(d, q + 0x20, 5)
        n, = _u32(d, q + hier)
        parents = struct.unpack_from(f"<{n}i", d, q + hier + 8)
        table = _string_table(d, q + names)
        t = q + bind + 0x10  # transform buffer of the bind pose
        opos, orot = _u32(d, t + _u32(d, t + 0x18)[0], 2)  # follows a bit set of variable length
        pos = np.frombuffer(d, "<f4", n * 4, t + opos).reshape(n, 4)[:, :3].astype("f8")
        rot = np.frombuffer(d, "<f4", n * 4, t + orot).reshape(n, 4).astype("f8")
        if n and abs(np.linalg.norm(rot, axis=1) - 1).max() > 0.01:
            raise MorphemeError("rig bind pose is not where it was expected")
        return Rig([table[i] for i in range(n)], list(parents), pos, rot, traj, root)

    @staticmethod
    def _map(d, q):
        h = _u32(d, q, 5)
        bones, = _u32(d, q + h[1])
        m = q + h[4]
        channels, = _u32(d, m)
        return ChannelMap(bones, struct.unpack_from(f"<{channels}H", d, m + 14))

    def _files(self, d, q):
        h = _u32(d, q, 4)
        files, source, takes = (_string_table(d, q + h[i]) for i in (0, 2, 3))
        for i in range(len(files)):
            src = source.get(i, "").replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
            self.clips.append(ClipInfo(files[i], src or takes.get(i, files[i]), source.get(i, "")))

    @staticmethod
    def _track(d, q, kind):
        count, _, name = _u32(d, q, 3)
        name = bytes(d[q + name:d.index(b"\0", q + name)]).decode("latin-1")
        first = q + _u32(d, q + 0x14)[0]
        times = [struct.unpack_from("<2f", d, first + 12 * i) for i in range(count)]
        # The exporter gives clips without events of their own a single one that lasts from start to end
        if name == "DefaultDiscreteEventTrack" or (kind == EVENTS and name == "Footsteps" and count == 1
                                                   and times[0][0] == 0 and times[0][1] > 0.999):
            return []
        # the length of a discrete event is only the distance to the next one
        return [Event(name, start, length if kind == RANGES else None) for start, length in times]

    def _nodes(self, d, rig_ids, tracks):
        """The nodes that play clips. Each has one entry per animation set, and a set is a weapon with its rig."""
        count, table = _u32(d, 0x50, 2)
        names = _string_table(d, _u32(d, 0x6C)[0])
        nodes = _u32(d, table, count)
        root = np.frombuffer(d, "<u4", (nodes[1] if count > 1 else len(d)) // 4)
        at = np.flatnonzero(root[:-1] == RIG_ATTRIBUTE) + 1
        sets = [rig_ids[int(i)] for i in root[at] if int(i) in rig_ids]
        best = {}
        for o in nodes:
            kind, ident = struct.unpack_from("<I2xH", d, o)
            if kind != PLAY_CLIP:
                continue
            loop, = _u32(d, o + 0x50)
            if (loop - 0x50) / 0x30 != len(sets):
                raise MorphemeError(f"{self.name}: node {ident} does not have an entry for each of the {len(sets)} rigs")
            loops = d[o + loop + 8] != 0
            state = names.get(ident, "").rpartition("|")[0]
            for k, rig in enumerate(sets):
                source, _, _, events = _u32(d, o + 0x5C + 0x30 * k, 4)
                source += o
                events += o
                if _u32(d, source + 4)[0] != CLIP_ATTRIBUTE:
                    raise MorphemeError(f"{self.name}: node {ident} has no clip where it was expected")
                number, channel_map = _u32(d, source + 0x60, 2)
                start, end = struct.unpack_from("<2f", d, source + 0x6C)
                info = self.clips[number]
                if (rig, channel_map) not in info.skeletons:
                    info.skeletons.append((rig, channel_map))
                if state and state not in info.states:
                    info.states.append(state)
                # States can play a clip differently: a turn takes the first pose of an idle that loops elsewhere
                if number not in best:
                    for n, at in struct.iter_unpack("<2I4x", d[events + 8:events + 44]):
                        for i in _u32(d, events + at, n):
                            info.events += tracks[i]
                if number not in best or (loops, end - start) > best[number]:
                    best[number] = loops, end - start
                    info.loop, info.start, info.end = loops, start, end
        for info in self.clips:
            info.events = sorted(set(info.events), key=lambda e: (e.start, e.name))

    def resolve(self, info: ClipInfo, clip: Clip, wanted=()) -> tuple[Rig, dict[int, int]]:
        """The rig and the {channel: bone} table for a clip, whose rotations become relative to the parent bones.

        Weapons can share a clip, but each has its own rig. ``wanted`` are the (normalised) bone names to be
        animated; the rig that moves most of them wins, then the one of the weapon named in the clip.
        """
        text = f"{info.name} {info.source}".lower()
        channels = {*clip.pos_channels, *clip.rot_channels}
        best = None
        for number, ident in info.skeletons:
            rig = self.rigs[number]
            bones = {c: b for c, b in enumerate(self.maps[ident].bones) if b}
            moved = {rig.names[b] for c, b in bones.items() if c in channels}
            words = {n.split("_")[0].lower() for n in moved if "_" in n and not n.startswith("Bip01")}
            score = (len({norm_bone(n) for n in moved} & set(wanted)), sum(w in text for w in words if len(w) > 2))
            if best is None or score > best[0]:
                best = score, rig, bones
        if best is None:
            raise MorphemeError(f"{self.name} does not use {info.file}")
        _to_parent_space(clip, best[1], best[2])
        return best[1], best[2]


def _matrix(d, o):
    """Stored as rows of axes and position, with a 0 where a matrix has its 1."""
    m = np.frombuffer(d, "<f4", 16, o).reshape(4, 4).T.astype("f8")
    m[3, 3] = 1
    return m


def read_ragdoll(data, name="") -> Ragdoll | None:
    """The ragdoll of a network. Only those of third-person characters have one."""
    d = next((data[q:q + size] for kind, _, q, size in _assets(data, name) if kind == PHYSICS), None)
    if d is None:
        return None
    num_lists, _, _, materials, lists, _, num_bodies, num_joints, bodies, joints = _u32(d, 0x50, 10)
    out = Ragdoll([], [], set())
    for p in range(bodies, bodies + 0x80 * num_bodies, 0x80):
        *others, capsules = _u32(d, p + 0x6C, 3)
        if any(others) or capsules != 1:
            raise MorphemeError(f"{name}: a part of the ragdoll is not a single capsule")
        c, = _u32(d, p + 0x68)
        text, = _u32(d, p + 0x7C)
        material, = _u32(d, c + 0x48)
        radius, height = struct.unpack_from("<2f", d, c + 0x50)
        friction, = struct.unpack_from("<f", d, materials + 12 * material)
        bone = bytes(d[text:d.index(b"\0", text)]).decode("latin-1")
        out.bodies.append(Body(bone, _matrix(d, c), radius, height, friction))
    for p in _u32(d, joints, num_joints):
        parent, child = _u32(d, p + 0xA4, 2)
        y, z, low, high = struct.unpack_from("<4f", d, p + 0xC4)
        drive = struct.unpack_from("<2f", d, p + _u32(d, p + 0xBC)[0] + 0x0C)
        out.joints.append(Joint(parent, child, (_matrix(d, p), _matrix(d, p + 0x40)), (low, -y, -z), (high, y, z), *drive))
    joined = {(j.parent, j.child) for j in out.joints}
    for i in range(num_lists):
        at, count = _u32(d, lists + 12 * i, 2)
        out.apart |= set(combinations(sorted(_u32(d, at, count)), 2)) - joined
    return out


def _to_parent_space(clip: Clip, rig: Rig, mapping: dict[int, int]):
    """Some clips store their animated rotations in character space; make them local."""
    first, clip.object_space = clip.object_space, None
    if first is None:
        return
    column = {mapping[c]: k for k, c in enumerate(clip.rot_channels) if c in mapping}
    shape = (clip.num_frames, 4)
    glob = []
    for bone, parent in enumerate(rig.parents):  # parents come first
        up = glob[parent] if parent >= 0 else np.broadcast_to((0.0, 0.0, 0.0, 1.0), shape)
        k = column.get(bone)
        if k is not None and k >= first:
            g = clip.rotations[:, k].copy()
            q = quat_mul(quat_conj(up), g)
            clip.rotations[:, k] = q / np.linalg.norm(q, axis=-1, keepdims=True)
        else:
            g = quat_mul(up, clip.rotations[:, k] if k is not None else np.broadcast_to(rig.rotations[bone], shape))
        glob.append(g)


# ----------------------------------------------------------------- clip decoding

_OFFSET_LO, _OFFSET_SCALE = -1.0, 2.0 / 255.0


def _channel_list(d, o):
    n, = struct.unpack_from("<H", d, o)
    return list(struct.unpack_from(f"<{n}H", d, o + 2))


def _unpack_bits(d, p, stride, rows, widths):
    """Rows of consecutive little-endian bit fields, each scaled to 0..1."""
    bits = np.unpackbits(np.frombuffer(d, "u1", stride * rows, p).reshape(rows, stride), axis=1, bitorder="little")
    ends = np.cumsum(widths)
    total = int(ends[-1]) if len(ends) else 0
    place = np.arange(total) - np.repeat(ends - widths, widths)
    out = np.zeros((rows, len(widths)))
    weighted = bits[:, :total] * (2.0 ** place)
    used = np.flatnonzero(widths)  # a zero-width field is always 0
    if len(used):
        out[:, used] = np.add.reduceat(weighted, (ends - widths)[used], axis=1)
        out[:, used] /= 2.0 ** widths[used] - 1
    return out


class _Section:
    """One block of a .qsa clip; blocks share their boundary frame."""

    def __init__(self, d, o):
        self.d = d
        h = struct.unpack_from("<20H", d, o)
        self.size, _, _, self.frames, sp, sr, knots, kp, kr = h[:9]
        self.pos_range = np.frombuffer(d, "<f4", 6, o + 0x28).reshape(2, 3).astype("f8")
        self.tan_range = np.frombuffer(d, "<f4", 6, o + 0x40).reshape(2, 3).astype("f8")
        self.p = o + 0x9C
        self.sampled_pos = self.sampled_rot = self.spline_pos = self.spline_rot = None
        if sp:
            sets, desc = self._quant(h[15], sp)
            self.sampled_pos = self._offset(desc, self.pos_range) + self._block(h[9], self.frames, sets, desc)
        if sr:
            sets, desc = self._quant(h[16], sr)
            self.sampled_rot = quat_mul(self._rot_offset(desc), from_tan_quarter(
                self._block(h[10], self.frames, sets, desc)))
        if knots:
            k = np.frombuffer(d, "<u2", knots, self.p).astype("f8")
            self.p = _align(self.p + 2 * knots, 4)
            self._basis(k - k[0])
            if kp:
                sets, desc = self._quant(h[17], kp)
                v = self._offset(desc, self.pos_range) + self._block(h[11], 3 * knots - 2, sets, desc)
                self.spline_pos = self._bezier(v[:knots], v[knots:2 * knots - 1], v[2 * knots - 1:])
            if kr:
                sets, desc = self._quant(h[18], kr)
                flags = np.frombuffer(d, "u1", h[12] * knots, self.p).reshape(knots, h[12])
                negate = np.unpackbits(flags, axis=1, bitorder="little")[:, :kr].astype(bool)
                self.p = _align(self.p + h[12] * knots, 4)
                keys = from_tan_quarter(self._block(h[13], knots, sets, desc))
                keys[negate] *= -1
                offset = self._rot_offset(desc)
                sets, desc = self._quant(h[19], kr)
                w = self._offset(desc, self.tan_range) + self._block(h[14], 2 * (knots - 1), sets, desc)
                self.spline_rot = quat_mul(offset, self._quat_bezier(keys, w[:knots - 1], w[knots - 1:]))
        if _align(self.p - o, 16) != self.size:
            raise MorphemeError(f"section at {o:#x}: parsed {self.p - o} of {self.size} bytes")

    def _quant(self, num_sets, channels):
        sets = np.frombuffer(self.d, "<f4", num_sets * 6, self.p).reshape(num_sets, 2, 3).astype("f8")
        self.p += num_sets * 24
        padded = _align(channels, 4)
        desc = np.frombuffer(self.d, "u1", padded * 9, self.p).reshape(padded, 9)[:channels]
        self.p += padded * 9
        return sets, desc

    @staticmethod
    def _offset(desc, rng):
        return rng[0] + desc[:, 3:6] / 255.0 * (rng[1] - rng[0])

    @staticmethod
    def _rot_offset(desc):
        return from_tan_quarter(_OFFSET_LO + desc[:, 3:6] * _OFFSET_SCALE)

    def _block(self, stride, rows, sets, desc):
        widths = desc[:, :3].astype("i8").ravel()
        if (int(widths.sum()) + 7) // 8 != stride:
            raise MorphemeError("bit widths disagree with the row size")
        unit = _unpack_bits(self.d, self.p, stride, rows, widths).reshape(rows, -1, 3)
        self.p = _align(self.p + stride * rows, 4)
        axis = np.arange(3)
        lo, hi = sets[desc[:, 6:9], 0, axis], sets[desc[:, 6:9], 1, axis]
        return lo + unit * (hi - lo)

    def _basis(self, knots):
        f = np.arange(self.frames, dtype="f8")
        self.seg = np.clip(np.searchsorted(knots, f, "right") - 1, 0, len(knots) - 2)
        a, b = knots[self.seg], knots[self.seg + 1]
        self.t = ((f - a) / np.maximum(b - a, 1e-9))[:, None, None]

    def _bezier(self, keys, start, end):
        t, s, i = self.t, 1 - self.t, self.seg
        return s ** 3 * keys[i] + 3 * s * s * t * start[i] + 3 * s * t * t * end[i] + t ** 3 * keys[i + 1]

    def _quat_bezier(self, keys, start, end):
        """Cumulative cubic Bezier on S3; start/end are thirds of the end velocities."""
        t, i = self.t, self.seg
        middle = quat_log(quat_mul(quat_mul(quat_exp(-start), quat_mul(quat_conj(keys[:-1]), keys[1:])),
                                   quat_exp(-end)))
        q = quat_mul(keys[i], quat_exp(start[i] * (1 - (1 - t) ** 3)))
        q = quat_mul(q, quat_exp(middle[i] * (3 * t * t - 2 * t ** 3)))
        return quat_mul(q, quat_exp(end[i] * t ** 3))


def _packed_vectors(d, o, rows, columns):
    """x:11 y:11 z:10 bit vectors, x in the high bits."""
    w = np.frombuffer(d, "<u4", rows * columns, o).reshape(rows, columns)
    return np.stack((w >> 21, (w >> 10) & 0x7FF, w & 0x3FF), -1).astype("f8")


def _trajectory(d, o, frames):
    """Root motion as (positions, rotations), or (None, None) when it never moves."""
    if not o:
        return None, None
    count, moves, turns = struct.unpack_from("<H2B", d, o + 20)
    if not (moves or turns) or not count:
        return None, None
    v = np.frombuffer(d, "<f4", 12, o + 24).reshape(4, 3).astype("f8")
    opos, orot = _u32(d, o + 72, 2)
    index = np.minimum(np.arange(frames), count - 1)
    pos = np.zeros((count, 3))
    rot = np.tile((0.0, 0.0, 0.0, 1.0), (count, 1))
    if moves:
        pos = v[1] + _packed_vectors(d, o + opos, count, 1)[:, 0] * v[0]
    if turns:
        rot = from_tan_quarter(v[3] + np.frombuffer(d, "<u2", count * 3, o + orot).reshape(-1, 3) * v[2])
    return pos[index], rot[index]


def _merge(sections, starts, frames, attr, count, width):
    out = np.zeros((frames, count, width))
    for s, a in zip(sections, starts):
        v = getattr(s, attr)
        if v is not None:
            n = min(len(v), frames - a)
            out[a:a + n] = v[:n]
    return out


def _concat(frames, const, *animated):
    parts = [np.broadcast_to(const[None], (frames,) + const.shape)]
    return np.concatenate(parts + [a for a in animated if a.shape[1]], axis=1)


def read_qsa(d, name="") -> Clip:
    h = _u32(d, 0, 24)
    duration, rate = struct.unpack_from("<2f", d, 0x18)
    num_sections = h[9]
    up, ur, sp, sr, kp, kr = (_channel_list(d, o) for o in h[12:18])
    frames = max(1, int(round(duration * rate)) + 1)
    sections, starts = [], []
    if num_sections:
        starts = [_u32(d, h[18] + 8 * i)[0] for i in range(num_sections)]
        sections = [_Section(d, o) for o in _u32(d, h[20], num_sections)]
        frames = max(a + s.frames for a, s in zip(starts, sections))
    u = h[19]
    npos, nrot = struct.unpack_from("<2H", d, u + 0x18)
    if npos != len(up) or nrot != len(ur):
        raise MorphemeError(f"{name}: constant channel counts disagree")
    rng = np.frombuffer(d, "<f4", 12, u + 0x1C).reshape(4, 3).astype("f8")
    cpos = np.frombuffer(d, "<u2", npos * 3, u + 0x60).reshape(-1, 3) / 65535.0
    crot = np.frombuffer(d, "<u2", nrot * 3, _align(u + 0x60 + npos * 6, 4)).reshape(-1, 3) / 65535.0
    pos = _concat(frames, rng[0] + cpos * (rng[1] - rng[0]),
                  _merge(sections, starts, frames, "sampled_pos", len(sp), 3),
                  _merge(sections, starts, frames, "spline_pos", len(kp), 3))
    rot = _concat(frames, from_tan_quarter(rng[2] + crot * (rng[3] - rng[2])),
                  _merge(sections, starts, frames, "sampled_rot", len(sr), 4),
                  _merge(sections, starts, frames, "spline_rot", len(kr), 4))
    return Clip(name, duration, rate, frames, up + sp + kp, ur + sr + kr, pos, rot,
                *_trajectory(d, h[21], frames), len(ur) if h[10] & 0x100 else None)


def read_nsa(d, name="") -> Clip:
    h = _u32(d, 0, 32)
    duration, rate = struct.unpack_from("<2f", d, 0x18)
    num_sections = h[9]
    up, ur = _channel_list(d, h[12]), _channel_list(d, h[13])
    glob = np.frombuffer(d, "<f4", 6, 0x40).reshape(2, 3).astype("f8")
    frames = max(1, int(round(duration * rate)) + 1)
    u = h[26]
    npos, nrot = _u32(d, u, 2)
    rng = np.frombuffer(d, "<f4", 12, u + 8).reshape(4, 3).astype("f8")
    opos, orot = _u32(d, u + 0x38, 2)
    if npos != len(up) or nrot != len(ur):
        raise MorphemeError(f"{name}: constant channel counts disagree")
    cpos = np.frombuffer(d, "<u2", npos * 3, u + opos).reshape(-1, 3) * rng[1] + rng[0]
    crot = np.frombuffer(d, "<u2", nrot * 3, u + orot).reshape(-1, 3) * rng[3] + rng[2]
    sp, sr = [], []
    pos = rot = np.zeros((frames, 0, 3))
    if num_sections:
        sp, sr = _channel_list(d, _u32(d, h[14])[0]), _channel_list(d, _u32(d, h[15])[0])
        psets = np.frombuffer(d, "<f4", h[22] * 6, h[24]).reshape(-1, 2, 3).astype("f8")
        rsets = np.frombuffer(d, "<f4", h[23] * 6, h[25]).reshape(-1, 2, 3).astype("f8")
        starts, offs = _u32(d, h[28], num_sections), _u32(d, h[30], num_sections)
        pos, rot = np.zeros((frames, len(sp), 3)), np.zeros((frames, len(sr), 4))
        axis = np.arange(3)
        for a, o in zip(starts, offs):
            n, np_, nr, pd, pi, rd, ri = _u32(d, o, 7)
            n = min(n, frames - a)
            if np_:
                raw = _packed_vectors(d, o + pd, n, np_)
                q = np.frombuffer(d, "u1", np_ * 6, o + pi).reshape(-1, 6)
                lo, sc = psets[q[:, 3:], 0, axis], psets[q[:, 3:], 1, axis]
                pos[a:a + n] = glob[0] + q[:, :3] * glob[1] + lo + raw * sc
            if nr:
                stride = _align(nr * 6, 4) // 2
                raw = np.frombuffer(d, "<u2", n * stride, o + rd).reshape(n, stride)[:, :nr * 3].reshape(n, nr, 3)
                q = np.frombuffer(d, "u1", nr * 6, o + ri).reshape(-1, 6)
                lo, sc = rsets[q[:, 3:], 0, axis], rsets[q[:, 3:], 1, axis]
                offset = from_tan_quarter(_OFFSET_LO + q[:, :3] * _OFFSET_SCALE)
                rot[a:a + n] = quat_mul(offset, from_tan_quarter(lo + raw * sc))
    return Clip(name, duration, rate, frames, up + sp, ur + sr, _concat(frames, cpos, pos),
                _concat(frames, from_tan_quarter(crot), rot), *_trajectory(d, h[31], frames))


def read_clip(data, name="") -> Clip:
    kind = _u32(data, 0x0C)[0]
    if kind == 3:
        return read_qsa(data, name)
    if kind == 2:
        return read_nsa(data, name)
    raise MorphemeError(f"{name}: unknown clip format {kind}")


def find_networks(data_dir: str) -> list[str]:
    root = os.path.join(data_dir, "anim")
    out = []
    if os.path.isdir(root):
        for sub in sorted(os.listdir(root)):
            folder = os.path.join(root, sub)
            if os.path.isdir(folder):
                out += [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith(".nmb")]
    return out
