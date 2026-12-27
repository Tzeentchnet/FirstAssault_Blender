"""Gamebryo NIF/KF reader for the versions First Assault ships.

30.2.0.3 (2569 files), 20.6.0.0 (70), 20.5.0.0 (1) and 20.3.0.9 (1).
Blocks are parsed lazily.  When the header has a block-size table every parsed
block must end exactly on its recorded size, so layout errors cannot pass
silently.  Vertex streams are exposed as numpy views on the source buffer.
"""
from __future__ import annotations

import struct
from types import SimpleNamespace

import numpy as np

_U32 = struct.Struct("<I")
_U16 = struct.Struct("<H")
_I32 = struct.Struct("<i")
_F32 = struct.Struct("<f")

V20_5_0_4 = 0x14050004
V20_2_0_7 = 0x14020007
V20_3_0_4 = 0x14030004

# Low byte of a component format -> (dtype, normalised divisor)
_KINDS = [
    (range(0x01, 0x05), "i1", 0), (range(0x05, 0x09), "u1", 0),
    (range(0x09, 0x0D), "i1", 127.0), (range(0x0D, 0x11), "u1", 255.0),
    (range(0x11, 0x15), "<i2", 0), (range(0x15, 0x19), "<u2", 0),
    (range(0x19, 0x1D), "<i2", 32767.0), (range(0x1D, 0x21), "<u2", 65535.0),
    (range(0x21, 0x25), "<i4", 0), (range(0x25, 0x29), "<u4", 0),
    (range(0x29, 0x2D), "<i4", 2147483647.0), (range(0x2D, 0x31), "<u4", 4294967295.0),
    (range(0x31, 0x35), "<f2", 0), (range(0x35, 0x39), "<f4", 0),
    (range(0x3C, 0x3D), "u1", 255.0),
]
FORMATS = {b: (dt, div) for r, dt, div in _KINDS for b in r}
BGRA = 0x3C


class NifError(Exception):
    pass


class Block(SimpleNamespace):
    """A parsed block. ``.type`` is the RTTI name, ``.index`` its position."""


class Reader:
    __slots__ = ("d", "p", "v", "strings")

    def __init__(self, data, pos, version, strings):
        self.d, self.p, self.v, self.strings = data, pos, version, strings

    def u8(self):
        self.p += 1
        return self.d[self.p - 1]

    def u16(self):
        self.p += 2
        return _U16.unpack_from(self.d, self.p - 2)[0]

    def u32(self):
        self.p += 4
        return _U32.unpack_from(self.d, self.p - 4)[0]

    def i32(self):
        self.p += 4
        return _I32.unpack_from(self.d, self.p - 4)[0]

    def f32(self):
        self.p += 4
        return _F32.unpack_from(self.d, self.p - 4)[0]

    def floats(self, n):
        self.p += 4 * n
        return struct.unpack_from(f"<{n}f", self.d, self.p - 4 * n)

    def ints(self, n):
        self.p += 4 * n
        return struct.unpack_from(f"<{n}i", self.d, self.p - 4 * n)

    def shorts(self, n):
        self.p += 2 * n
        return struct.unpack_from(f"<{n}H", self.d, self.p - 2 * n)

    def refs(self):
        return self.ints(self.u32())

    def string(self):
        i = self.i32()
        return self.strings[i] if 0 <= i < len(self.strings) else ""

    def array(self, dtype, count):
        a = np.frombuffer(self.d, dtype, count, self.p)
        self.p += a.nbytes
        return a

    def transform(self):  # NiTransform: rotation, translation, scale
        m = np.eye(4)
        rot = np.array(self.floats(9)).reshape(3, 3)
        m[:3, 3] = self.floats(3)
        m[:3, :3] = rot * self.f32()
        return m

    def quat_transform(self):
        return SimpleNamespace(translation=self.floats(3), rotation=self.floats(4), scale=self.f32())


# ---------------------------------------------------------------- base classes

def _object_net(r, b):
    b.name = r.string()
    b.extra_data = r.refs()
    b.controller = r.i32()


def _av_object(r, b):
    _object_net(r, b)
    b.flags = r.u16()
    b.translation = r.floats(3)
    b.rotation = r.floats(9)
    b.scale = r.f32()
    b.properties = r.refs()
    b.collision = r.i32()


def _node(r, b):
    _av_object(r, b)
    b.children = r.refs()
    b.effects = r.refs()


def _switch_node(r, b):
    _node(r, b)
    b.switch_flags = r.u16()
    b.active = r.i32()


def _lod_node(r, b):
    _switch_node(r, b)
    b.lod_data = r.i32()


def _billboard(r, b):
    _node(r, b)
    b.mode = r.u16()


def _sort_adjust(r, b):
    _node(r, b)
    b.mode = r.u32()


def _render_object(r, b):
    _av_object(r, b)
    n = r.u32()
    b.materials = [r.string() for _ in range(n)]
    b.material_extra = r.ints(n)
    b.active_material = r.i32()
    b.needs_update = r.u8() if r.v >= V20_2_0_7 else 0


def _mesh(r, b):
    _render_object(r, b)
    b.primitive = r.u32()
    b.num_submeshes = r.u16()
    b.instancing = r.u8()
    b.bound = r.floats(4)
    b.streams = []
    for _ in range(r.u32()):
        ref, inst, nsub = r.i32(), r.u8(), r.u16()
        regions = r.shorts(nsub)
        semantics = [(r.string(), r.u32()) for _ in range(r.u32())]
        b.streams.append(SimpleNamespace(ref=ref, per_instance=inst, regions=regions, semantics=semantics))
    b.modifiers = r.refs()


def _data_stream(r, b):
    nbytes = r.u32()
    b.cloning = r.u32()
    b.regions = [(r.u32(), r.u32()) for _ in range(r.u32())]
    b.formats = [r.u32() for _ in range(r.u32())]
    b.data = r.d[r.p:r.p + nbytes]
    r.p += nbytes
    b.streamable = r.u8()


def _mesh_modifier(r, b):
    b.submit_points = r.shorts(r.u32())
    b.complete_points = r.shorts(r.u32())


def _skinning(r, b):
    _mesh_modifier(r, b)
    b.flags = r.u16()
    b.root = r.i32()
    b.skeleton_transform = r.transform()
    n = r.u32()
    b.bones = r.ints(n)
    raw = r.array("<f4", n * 13).reshape(n, 13).astype("f8")
    m = np.zeros((n, 4, 4))
    m[:, :3, :3] = raw[:, :9].reshape(n, 3, 3) * raw[:, 12, None, None]
    m[:, :3, 3] = raw[:, 9:12]
    m[:, 3, 3] = 1
    b.bone_transforms = m  # skin space -> bone space
    if b.flags & 2:
        r.p += 16 * n


def _morph_modifier(r, b):
    _mesh_modifier(r, b)
    b.flags = r.u8()
    b.num_targets = r.u16()
    b.elements = [(r.string(), r.u32(), r.u32()) for _ in range(r.u32())]


# ------------------------------------------------------------------ properties

def _tex_desc(r):
    t = SimpleNamespace(source=r.i32(), flags=r.u16(), aniso=r.u16() if r.v >= V20_5_0_4 else 0, transform=None)
    if r.u8():
        t.transform = SimpleNamespace(translation=r.floats(2), scale=r.floats(2), rotation=r.f32(),
                                      method=r.u32(), center=r.floats(2))
    return t


TEX_SLOTS = ("base", "dark", "detail", "gloss", "glow", "bump", "normal", "parallax",
             "decal0", "decal1", "decal2", "decal3")


def _texturing(r, b):
    _object_net(r, b)
    b.flags = r.u16()
    b.maps = {}
    for slot in TEX_SLOTS[:r.u32()]:
        if r.u8():
            b.maps[slot] = _tex_desc(r)
            if slot == "bump":
                r.p += 24
            elif slot == "parallax":
                r.p += 4
    b.shader_maps = {}
    for _ in range(r.u32()):
        if r.u8():
            desc = _tex_desc(r)
            b.shader_maps[r.u32()] = desc


def _material_prop(r, b):
    _object_net(r, b)
    b.ambient, b.diffuse, b.specular, b.emissive = (r.floats(3) for _ in range(4))
    b.glossiness = r.f32()
    b.alpha = r.f32()


def _alpha_prop(r, b):
    _object_net(r, b)
    b.flags = r.u16()
    b.threshold = r.u8()
    b.blend = bool(b.flags & 1)
    b.src_blend = (b.flags >> 1) & 15
    b.dst_blend = (b.flags >> 5) & 15
    b.test = bool(b.flags & 0x200)
    b.test_func = (b.flags >> 10) & 7


def _flags_prop(r, b):
    _object_net(r, b)
    b.flags = r.u16()


def _stencil(r, b):
    _flags_prop(r, b)
    b.ref, b.mask = r.u32(), r.u32()
    b.draw_mode = (b.flags >> 10) & 3  # 0 = CCW or both, 1 = CCW, 2 = CW, 3 = both


# -------------------------------------------------------------------- textures

def _source_texture(r, b):
    _object_net(r, b)
    b.external = r.u8()
    b.file = r.string()
    b.pixels = r.i32()
    b.prefs = r.ints(3)
    b.static, b.direct, b.persist = r.u8(), r.u8(), r.u8()


def _pixel_data(r, b):
    b.format = r.u32()
    b.bpp = r.u8()
    r.p += 8  # renderer hint, extra data
    b.flags = r.u8()
    b.tiling = r.u32()
    b.srgb = r.u8() if r.v >= V20_3_0_4 else 0
    b.channels = [(r.u32(), r.u32(), r.u8(), r.u8()) for _ in range(4)]
    b.palette = r.i32()
    n = r.u32()
    b.bytes_per_pixel = r.u32()
    b.mips = [(r.u32(), r.u32(), r.u32()) for _ in range(n)]
    b.face_bytes = r.u32()
    b.faces = r.u32()
    total = b.face_bytes * b.faces
    b.data = r.d[r.p:r.p + total]
    r.p += total


# ------------------------------------------------------------------ extra data

def _extra(value):
    def read(r, b):
        b.name = r.string()
        b.value = value(r)
    return read


def _text_keys(r, b):
    b.name = r.string()
    b.value = [(r.f32(), r.string()) for _ in range(r.u32())]


# --------------------------------------------------------------- lights, camera

def _dynamic_effect(r, b):
    _av_object(r, b)
    b.enabled = r.u8()
    b.affected = r.refs()


def _light(r, b):
    _dynamic_effect(r, b)
    b.dimmer = r.f32()
    b.ambient, b.diffuse, b.specular = (r.floats(3) for _ in range(3))


def _point_light(r, b):
    _light(r, b)
    b.attenuation = r.floats(3)


def _spot_light(r, b):
    _point_light(r, b)
    b.outer, b.inner, b.exponent = r.floats(3)


def _camera(r, b):
    _av_object(r, b)
    b.camera_flags = r.u16()
    b.left, b.right, b.top, b.bottom, b.near, b.far = r.floats(6)
    b.ortho = r.u8()
    b.viewport = r.floats(4)
    b.lod_adjust = r.f32()
    b.scene = r.i32()
    r.p += 8


def _texture_effect(r, b):
    _dynamic_effect(r, b)
    b.projection = r.floats(12)
    b.filter = r.u32()
    b.aniso = r.u16() if r.v >= V20_5_0_4 else 0
    b.clamp = r.u32()
    b.tex_type = r.u32()
    b.coord_gen = r.u32()
    b.source = r.i32()
    r.p += 17


# ------------------------------------------------------- controllers and keys

def _controller(r, b):
    b.next = r.i32()
    b.flags = r.u16()
    b.frequency, b.phase, b.start, b.stop = r.floats(4)
    b.target = r.i32()


def _single_controller(r, b):
    _controller(r, b)
    b.interpolator = r.i32()


def _tex_transform_ctlr(r, b):
    _single_controller(r, b)
    b.shader_map, b.slot, b.operation = r.u8(), r.u32(), r.u32()


def _flip_ctlr(r, b):
    _single_controller(r, b)
    b.slot = r.u32()
    b.sources = r.refs()


def _material_color_ctlr(r, b):
    _single_controller(r, b)
    b.color_target = r.u16()


def _extra_data_ctlr(r, b):
    _single_controller(r, b)
    b.extra_name = r.string()


def _morph_ctlr(r, b):
    _controller(r, b)
    b.count = r.u32()
    b.interpolators = r.refs()
    b.targets = [r.string() for _ in range(r.u32())]


LINEAR, QUADRATIC, TBC, XYZ, STEP = 1, 2, 3, 4, 5


def _key_group(r, width, dtype="<f4"):
    """Return (times, values, interpolation, (incoming, outgoing) | None)."""
    n = r.u32()
    if not n:
        return None
    kind = r.u32()
    if dtype == "u1":
        a = r.array(np.dtype([("t", "<f4"), ("v", "u1")]), n)
        return a["t"].astype("f8"), a["v"][:, None].astype("f8"), STEP, None
    cols = 1 + width + (2 * width if kind == QUADRATIC else 3 if kind == TBC else 0)
    a = r.array(dtype, n * cols).reshape(n, cols).astype("f8")
    tangents = (a[:, 1 + width:1 + 2 * width], a[:, 1 + 2 * width:]) if kind == QUADRATIC else None
    return a[:, 0], a[:, 1:1 + width], kind, tangents


def _transform_data(r, b):
    b.rotations = b.euler = None
    n = r.u32()
    if n:
        kind = r.u32()
        if kind == XYZ:
            b.euler = [_key_group(r, 1) for _ in range(3)]
        else:
            cols = 5 + (3 if kind == TBC else 0)
            a = r.array("<f4", n * cols).reshape(n, cols).astype("f8")
            b.rotations = (a[:, 0], a[:, 1:5], kind, None)
    b.translations = _key_group(r, 3)
    b.scales = _key_group(r, 1)


def _group_data(width, dtype="<f4"):
    def read(r, b):
        b.keys = _key_group(r, width, dtype)
    return read


def _transform_interp(r, b):
    b.pose = r.quat_transform()
    b.data = r.i32()


def _value_interp(value):
    def read(r, b):
        b.pose = value(r)
        b.data = r.i32()
    return read


def _path_interp(r, b):
    b.flags = r.u16()
    b.bank_dir = r.i32()
    b.max_bank, b.smoothing = r.floats(2)
    b.axis = r.u16()
    b.path, b.percent = r.i32(), r.i32()


def _lookat_interp(r, b):
    b.flags = r.u16()
    b.look_at = r.i32()
    b.look_at_name = r.string()
    b.translation, b.roll, b.scale = r.ints(3)


# ------------------------------------------------------- .kf sequence evaluators

def _sequence(r, b):
    b.name = r.string()
    b.evaluators = r.refs()
    b.text_keys = r.i32()
    b.duration = r.f32()
    b.cycle = r.u32()
    b.frequency = r.f32()
    b.accum_root = r.string()
    b.accum_flags = r.u32()


def _evaluator(r, b):
    b.node, b.property_type, b.controller_type, b.controller_id, b.interpolator_id = (r.string() for _ in range(5))
    b.channels = bytes(r.d[r.p:r.p + 4])
    r.p += 4


def _data_evaluator(r, b):
    _evaluator(r, b)
    b.data = r.i32()


def _transform_evaluator(r, b):
    _evaluator(r, b)
    b.pose = r.quat_transform()
    b.data = r.i32()


def _const_evaluator(value):
    def read(r, b):
        _evaluator(r, b)
        b.value = value(r)
    return read


def _bspline_evaluator(r, b):
    _evaluator(r, b)
    b.start, b.end = r.floats(2)
    b.data, b.basis = r.ints(2)


def _bspline_transform(r, b):
    _bspline_evaluator(r, b)
    b.pose = r.quat_transform()
    b.handles = [r.u32() for _ in range(3)]
    b.ranges = r.floats(6)


def _bspline_scalar(r, b):
    _bspline_evaluator(r, b)
    b.handle = r.u32()
    b.ranges = r.floats(2)


def _bspline_data(r, b):
    b.floats = r.array("<f4", r.u32())
    b.compact = r.array("<i2", r.u32())


def _basis(r, b):
    b.count = r.u32()


def _lod_range(r, b):
    b.center = r.floats(3)
    b.levels = [r.floats(2) for _ in range(r.u32())]


READERS = {
    "NiNode": _node, "NiBillboardNode": _billboard, "NiSortAdjustNode": _sort_adjust,
    "NiSwitchNode": _switch_node, "NiLODNode": _lod_node, "NiRangeLODData": _lod_range,
    "NiMesh": _mesh, "NiPSParticleSystem": None, "NiDataStream": _data_stream,
    "NiSkinningMeshModifier": _skinning, "NiMorphMeshModifier": _morph_modifier,
    "NiTexturingProperty": _texturing, "NiMaterialProperty": _material_prop, "NiAlphaProperty": _alpha_prop,
    "NiVertexColorProperty": _flags_prop, "NiSpecularProperty": _flags_prop, "NiZBufferProperty": _flags_prop,
    "NiWireframeProperty": _flags_prop, "NiStencilProperty": _stencil,
    "NiSourceTexture": _source_texture, "NiSourceCubeMap": _source_texture, "NiPixelData": _pixel_data,
    "NiFloatExtraData": _extra(Reader.f32), "NiIntegerExtraData": _extra(Reader.i32),
    "NiStringExtraData": _extra(Reader.string), "NiBooleanExtraData": _extra(Reader.u8),
    "NiColorExtraData": _extra(lambda r: r.floats(4)),
    "NiIntegersExtraData": _extra(lambda r: r.ints(r.u32())),
    "NiFloatsExtraData": _extra(lambda r: r.floats(r.u32())),
    "NiStringsExtraData": _extra(lambda r: [_sized(r) for _ in range(r.u32())]),
    "NiTextKeyExtraData": _text_keys,
    "NiDirectionalLight": _light, "NiAmbientLight": _light, "NiPointLight": _point_light, "NiSpotLight": _spot_light,
    "NiCamera": _camera, "NiTextureEffect": _texture_effect,
    "NiTransformController": _single_controller, "NiAlphaController": _single_controller,
    "NiVisController": _single_controller, "NiTextureTransformController": _tex_transform_ctlr,
    "NiFlipController": _flip_ctlr, "NiMaterialColorController": _material_color_ctlr,
    "NiFloatExtraDataController": _extra_data_ctlr, "NiMorphWeightsController": _morph_ctlr,
    "NiTransformInterpolator": _transform_interp, "NiFloatInterpolator": _value_interp(Reader.f32),
    "NiPoint3Interpolator": _value_interp(lambda r: r.floats(3)), "NiBoolInterpolator": _value_interp(Reader.u8),
    "NiBoolTimelineInterpolator": _value_interp(Reader.u8),
    "NiPathInterpolator": _path_interp, "NiLookAtInterpolator": _lookat_interp,
    "NiTransformData": _transform_data, "NiFloatData": _group_data(1), "NiPosData": _group_data(3),
    "NiBoolData": _group_data(1, "u1"),
    "NiSequenceData": _sequence, "NiTransformEvaluator": _transform_evaluator,
    "NiConstTransformEvaluator": _const_evaluator(Reader.quat_transform),
    "NiFloatEvaluator": _data_evaluator, "NiPoint3Evaluator": _data_evaluator, "NiBoolEvaluator": _data_evaluator,
    "NiConstFloatEvaluator": _const_evaluator(Reader.f32), "NiConstBoolEvaluator": _const_evaluator(Reader.u32),
    "NiConstPoint3Evaluator": _const_evaluator(lambda r: r.floats(3)),
    "NiBSplineCompTransformEvaluator": _bspline_transform, "NiBSplineCompFloatEvaluator": _bspline_scalar,
    "NiBSplineCompPoint3Evaluator": _bspline_scalar, "NiBSplineData": _bspline_data, "NiBSplineBasisData": _basis,
}
READERS = {k: v for k, v in READERS.items() if v}

PARTIAL = {"NiSourceCubeMap"}  # face list after the common part is not needed

NODE_TYPES = {"NiNode", "NiBillboardNode", "NiSortAdjustNode", "NiSwitchNode", "NiLODNode"}
LIGHT_TYPES = {"NiDirectionalLight", "NiAmbientLight", "NiPointLight", "NiSpotLight"}


def _sized(r):
    n = r.u32()
    s = bytes(r.d[r.p:r.p + n]).decode("cp949", "replace")
    r.p += n
    return s


class Nif:
    def __init__(self, data, name=""):
        self.name = name
        d = self.data = memoryview(data)
        head = bytes(d[:64])
        eol = head.find(b"\n")
        if eol < 0 or not head.startswith((b"Gamebryo File Format", b"NetImmerse File Format")):
            raise NifError(f"{name}: not a NIF file")
        r = Reader(d, eol + 1, 0, [])
        self.version = r.v = r.u32()
        if r.u8() != 1:
            raise NifError(f"{name}: big-endian NIFs are not supported")
        self.user_version = r.u32()
        n = r.u32()
        if self.version >= 0x1E000000:
            metadata = r.u32()
            r.p += metadata
        self.types = [_sized(r) for _ in range(r.u16())]
        self.type_index = [i & 0x7FFF for i in r.shorts(n)]
        self.sizes = [r.u32() for _ in range(n)] if self.version >= 0x14020005 else None
        count = r.u32()
        r.u32()
        self.strings = r.strings = [_sized(r) for _ in range(count)]
        r.refs()
        self._reader = r
        self._blocks = [None] * n
        self.offsets = []
        pos = r.p
        for size in self.sizes or ():
            self.offsets.append(pos)
            pos += size
        r.p = pos
        self.roots = r.refs()

    def __len__(self):
        return len(self._blocks)

    def type_of(self, i) -> str:
        return self.types[self.type_index[i]].split("\x01", 1)[0]

    def block(self, i) -> Block | None:
        if not 0 <= i < len(self._blocks):
            return None
        b = self._blocks[i]
        if b is None:
            kind = self.types[self.type_index[i]]
            kind, _, args = kind.partition("\x01")
            b = Block(type=kind, index=i)
            if kind == "NiDataStream":
                b.usage = int(args.split("\x01")[0])
            read = READERS.get(kind)
            if read:
                r = self._reader
                r.p = self.offsets[i]
                read(r, b)
                if r.p != self.offsets[i] + self.sizes[i] and kind not in PARTIAL:
                    raise NifError(f"{self.name}: {kind} #{i} used {r.p - self.offsets[i]} "
                                   f"of {self.sizes[i]} bytes")
            self._blocks[i] = b
        return b

    def of_type(self, *kinds):
        want = {i for i, t in enumerate(self.types) if t.split("\x01", 1)[0] in kinds}
        return [self.block(i) for i, t in enumerate(self.type_index) if t in want]

    def controllers(self, obj):
        i, seen = getattr(obj, "controller", -1), set()
        while i >= 0 and i not in seen:
            seen.add(i)
            c = self.block(i)
            yield c
            i = getattr(c, "next", -1)

    def extra(self, obj) -> dict:
        out = {}
        for i in getattr(obj, "extra_data", ()):
            e = self.block(i)
            if e is not None and hasattr(e, "value"):
                out[e.name] = e.value
        return out


# ---------------------------------------------------------------- mesh streams

def stream_columns(ds: Block) -> list[tuple[np.ndarray, int]]:
    """Split an interleaved stream into per-component arrays (views, not copies)."""
    fields, offset = [], 0
    for fmt in ds.formats:
        kind, width, count = fmt & 0xFF, (fmt >> 8) & 0xFF, (fmt >> 16) & 0xFF
        if kind not in FORMATS:
            raise NifError(f"unknown vertex format {fmt:#010x}")
        fields.append((FORMATS[kind], count, offset, kind))
        offset += width * count
    if not offset:
        return []
    dt = np.dtype({"names": [f"c{i}" for i in range(len(fields))],
                   "formats": [(f[0][0], (f[1],)) for f in fields],
                   "offsets": [f[2] for f in fields], "itemsize": offset})
    rec = np.frombuffer(ds.data, dt, len(ds.data) // offset)
    return [(rec[f"c{i}"], f[3]) for i, f in enumerate(fields)]


def to_float(col: np.ndarray, kind: int) -> np.ndarray:
    out = col.astype("f4")
    div = FORMATS[kind][1]
    if div:
        out /= div
    return out[:, [2, 1, 0, 3]] if kind == BGRA else out


class MeshData:
    """Geometry of one NiMesh, all submeshes merged."""

    def __init__(self, nif: Nif, mesh: Block):
        self.columns: dict[tuple[str, int], tuple[np.ndarray, int]] = {}
        self.palette = None
        self.triangles = np.zeros((0, 3), "i4")
        gathered: dict[tuple[str, int], list] = {}
        index_regions = palette_regions = None
        for s in mesh.streams:
            ds = nif.block(s.ref)
            if ds is None or s.per_instance:
                continue
            for (sem, idx), (col, kind) in zip(s.semantics, stream_columns(ds)):
                parts = [col[a:a + n] for a, n in (ds.regions[k] for k in s.regions)]
                if sem == "INDEX":
                    index_regions = [p[:, 0] for p in parts]
                elif sem == "BONE_PALETTE":
                    palette_regions = [p[:, 0] for p in parts]
                else:
                    gathered[(sem, idx)] = (parts, kind)
        base = np.zeros(1, "i8")
        pos = next((gathered[k] for k in (("POSITION", 0), ("POSITION_BP", 0)) if k in gathered), None)
        if pos:
            counts = [len(p) for p in pos[0]]
            base = np.concatenate(([0], np.cumsum(counts)))
        self.num_vertices = int(base[-1])
        self.submesh_base = base
        for key, (parts, kind) in gathered.items():
            if key[0] == "BLENDINDICES" and palette_regions:
                parts = [palette_regions[min(i, len(palette_regions) - 1)][p.astype("i4")]
                         for i, p in enumerate(parts)]
            col = parts[0] if len(parts) == 1 else np.concatenate(parts)
            if len(col) != self.num_vertices:
                if len(col) != 1:  # morph weights and other non-vertex streams
                    continue
                col = np.broadcast_to(col, (self.num_vertices, col.shape[1]))  # one value for the whole mesh
            self.columns[key] = (col, kind)
        if index_regions is None and self.num_vertices:
            index_regions = [np.arange(b - a, dtype="i4") for a, b in zip(base, base[1:])]
        if index_regions is not None and mesh.primitive in (0, 1):
            tris = []
            for i, idx in enumerate(index_regions):
                idx = idx.astype("i4") + int(base[i])
                if mesh.primitive == 0:
                    t = idx[:len(idx) // 3 * 3].reshape(-1, 3)
                else:
                    t = np.stack((idx[:-2], idx[1:-1], idx[2:]), 1) if len(idx) > 2 else np.zeros((0, 3), "i4")
                    t[1::2] = t[1::2, ::-1]
                tris.append(t)
            t = np.concatenate(tris)
            self.triangles = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]

    def get(self, *names, index=0):
        for n in names:
            hit = self.columns.get((n, index))
            if hit is not None:
                return to_float(*hit)
        return None

    def raw(self, name, index=0):
        hit = self.columns.get((name, index))
        return None if hit is None else hit[0]
