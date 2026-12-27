"""Turn a parsed NIF into Blender data.

Everything is converted to metres (the game works in centimetres) in the mesh,
bone and object data itself, so imported objects keep a scale of 1.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

from .core import xform
from .core.nif import NODE_TYPES, MeshData, Nif

SCALE = 0.01
# 3ds Max bones point along +X, Blender bones along +Y
BONE_FIX = np.array([[0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], "f8")
BONE_UNFIX = BONE_FIX.T
CARD = "FA Face Camera"  # name of the constraints on camera-facing cards
LOD_NAME = re.compile(r"l(\d)$", re.I)


@dataclass
class Options:
    structure: str = "AUTO"  # AUTO, ARMATURE, OBJECTS
    lods: bool = False
    hidden: bool = False
    weld: bool = True
    animation: bool = True
    billboards: bool = True
    is_map: bool = False
    prop_state: str = "ALL"  # breakable props: INTACT, CRACKED, BROKEN or ALL
    uv_names: tuple = ("UVMap", "UVMap.001", "UVMap.002", "UVMap.003")


@dataclass
class Result:
    name: str
    path: str
    roots: list = field(default_factory=list)      # objects to move or parent as a unit
    objects: list = field(default_factory=list)
    armature: object = None
    sockets: dict = field(default_factory=dict)    # lower-case node name -> (4, 4) in Blender units
    nodes: dict = field(default_factory=dict)      # NIF node name -> object, object mode only
    action: object = None
    cards: int = 0  # nodes that were given camera constraints


def local_matrix(b):
    m = np.eye(4)
    m[:3, :3] = np.array(b.rotation).reshape(3, 3) * b.scale
    m[:3, 3] = b.translation
    return m


def prop_state(name: str) -> str | None:
    """Breakable props keep each state in its own node below the scene root."""
    n = name.lower()
    if n.startswith("ani_break") or "debris" in n or n.startswith("animated"):
        return "BROKEN"
    if "crack" in n:
        return "CRACKED"
    return "INTACT"


def face_camera(owner, mode: int, bone=False):
    """Constrain a NiBillboardNode's object or pose bone to the scene camera.

    A card's front is the node's +Z and its up is +Y. The low three bits of the mode say how it turns.
    """
    def add(kind, **props):
        c = owner.constraints.new(kind)
        c.name = CARD
        c.target = bpy.context.scene.camera
        for k, v in props.items():
            setattr(c, k, v)

    mode &= 7
    if mode in (1, 5):  # about its own up axis only; BONE_FIX puts the node's Y on the bone's -X
        add("LOCKED_TRACK", track_axis="TRACK_Z", lock_axis="LOCK_X" if bone else "LOCK_Y")
        return
    if mode in (2, 4) and not bone:  # upright in the picture
        add("COPY_ROTATION")
        if mode == 2:  # parallel to the image instead of turned to the camera's position
            return
    add("DAMPED_TRACK", track_axis="TRACK_Z")


def aim_cards(scene) -> int:
    """Point every camera-facing card at the scene's current camera."""
    count = 0
    for ob in scene.objects:
        for owner in (ob, *(ob.pose.bones if ob.pose else ())):
            hits = [c for c in owner.constraints if c.name.startswith(CARD)]
            for c in hits:
                c.target = scene.camera
            count += bool(hits)
    return count


def to_blender(m):
    """NIF space (cm) -> Blender space (m)."""
    out = np.array(m, "f8")
    out[..., :3, 3] *= SCALE
    return out


class Scene:
    """Flattened node tree: world matrices, inherited properties, visibility."""

    def __init__(self, nif: Nif):
        self.nif = nif
        self.world: dict[int, np.ndarray] = {}
        self.parent: dict[int, int] = {}
        self.props: dict[int, dict] = {}
        self.hidden: dict[int, bool] = {}
        self.lod: dict[int, bool] = {}
        self.order: list[int] = []
        stack = [(r, np.eye(4), -1, {}, False, False) for r in reversed(nif.roots)]
        while stack:
            i, m, parent, props, hidden, lod = stack.pop()
            b = nif.block(i)
            if b is None or not hasattr(b, "rotation") or i in self.world:
                continue
            m = m @ local_matrix(b)
            hidden = hidden or bool(b.flags & 1)
            own = {p.type: p for p in map(nif.block, b.properties) if p is not None}
            props = {**props, **own} if own else props
            self.world[i], self.parent[i], self.props[i] = m, parent, props
            self.hidden[i], self.lod[i] = hidden, lod
            self.order.append(i)
            children = [c for c in getattr(b, "children", ()) if c >= 0]
            far = self._distant(b, children)
            stack += [(c, m, i, props, hidden, lod or c in far) for c in reversed(children)]

    def _distant(self, b, children):
        """Children that are only shown far away."""
        nif = self.nif
        if b.type == "NiLODNode":
            data = nif.block(b.lod_data)
            near = [r[0] for r in getattr(data, "levels", ())]
            best = near.index(min(near)) if near else 0
            slots = [c for c in b.children]
            return {c for k, c in enumerate(slots) if k != best}
        levels = {}
        for c in children:
            m = LOD_NAME.match(getattr(nif.block(c), "name", "").strip())
            if m and nif.type_of(c) in NODE_TYPES:
                levels[c] = int(m[1])
        return {c for c, n in levels.items() if n > min(levels.values())}

    def state(self, i):
        """Prop state of the top-level node that holds block i."""
        while self.parent[i] >= 0 and self.parent[i] not in self.nif.roots:
            i = self.parent[i]
        return prop_state(self.nif.block(i).name)

    def name(self, i):
        """Meshes are called 'Editable Poly'; the parent node has the useful name."""
        b = self.nif.block(i)
        p = self.nif.block(self.parent[i])
        if p is not None and b.name.strip().lower() in ("", "editable poly", "polymesh", "editable mesh"):
            return p.name.strip() or b.name
        return b.name.strip() or b.type


class Builder:
    def __init__(self, nif: Nif, path: str, materials, options: Options, collection):
        self.nif, self.path, self.materials, self.opt = nif, path, materials, options
        self.collection = collection
        self.scene = Scene(nif)
        self.result = Result(path.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0], path)
        self.bones: dict[int, str] = {}

    # ------------------------------------------------------------- entry point

    def build(self) -> Result:
        s, o = self.scene, self.opt
        self.mesh_ids = [i for i in s.order if self.nif.type_of(i) == "NiMesh"
                         and (o.hidden or not s.hidden[i] or (o.lods and s.lod[i])) and (o.lods or not s.lod[i])]
        if o.prop_state != "ALL":
            wanted = [i for i in self.mesh_ids if s.state(i) == o.prop_state]
            self.mesh_ids = wanted or self.mesh_ids
        skinned = any(self._skin(i) for i in self.mesh_ids)
        use_armature = o.structure == "ARMATURE" or (o.structure == "AUTO" and skinned)
        for i in s.order:
            b = self.nif.block(i)
            if b.type in NODE_TYPES and b.name:
                self.result.sockets.setdefault(b.name.strip().lower(), to_blender(xform.orthonormal(s.world[i])))
        if use_armature:
            self._armature()
            for i in self.mesh_ids:
                self._armature_mesh(i)
            for i in self._billboards():
                if i in self.bones:
                    self._card(self.result.armature.pose.bones[self.bones[i]], i, bone=True)
            self.result.roots = [self.result.armature]
        else:
            self._object_tree()
        return self.result

    def _billboards(self):
        """Billboard nodes that hold imported meshes."""
        s, out = self.scene, set()
        if self.opt.billboards:
            for i in self.mesh_ids:
                while i >= 0:
                    if self.nif.type_of(i) == "NiBillboardNode":
                        out.add(i)
                    i = s.parent[i]
        return sorted(out)

    def _card(self, owner, i, bone=False):
        face_camera(owner, self.nif.block(i).mode, bone)
        self.result.cards += 1

    def _skin(self, i):
        return next((m for m in map(self.nif.block, self.nif.block(i).modifiers)
                     if m is not None and m.type == "NiSkinningMeshModifier"), None)

    def _link(self, ob):
        self.collection.objects.link(ob)
        self.result.objects.append(ob)
        ob["fa_source"] = self.path
        return ob

    # ----------------------------------------------------------------- armature

    def _bone_nodes(self):
        """Every node except the scene root and containers that only hold skinned meshes.

        Nodes with (hidden) unskinned boxes are kept: 3ds Max bones are exported that way.
        """
        s, nif = self.scene, self.nif
        used = set()
        for i in self.mesh_ids:
            skin = self._skin(i)
            for b in (skin.bones if skin else (s.parent[i],)):
                while b >= 0 and b not in used:
                    used.add(b)
                    b = s.parent.get(b, -1)
        out = []
        for i in s.order:
            if nif.type_of(i) not in NODE_TYPES or i in nif.roots:
                continue
            children = [c for c in nif.block(i).children if c in s.world]
            container = bool(children) and all(nif.type_of(c) == "NiMesh" and self._skin(c) for c in children)
            if i in used or not (container or s.lod[i]):
                out.append(i)
        return out

    def _armature(self):
        s = self.scene
        nodes = self._bone_nodes()
        data = bpy.data.armatures.new(self.result.name)
        arm = self._link(bpy.data.objects.new(self.result.name, data))
        self.result.armature = arm
        arm["fa_kind"] = "armature"
        view = bpy.context.view_layer
        for ob in view.objects.selected:
            ob.select_set(False)
        view.objects.active = arm
        rest = {i: to_blender(xform.orthonormal(s.world[i])) for i in nodes}
        children: dict[int, list] = {}
        for i in nodes:
            p = s.parent[i]
            while p >= 0 and p not in rest:
                p = s.parent[p]
            children.setdefault(p, []).append(i)
        up = {c: p for p, cs in children.items() for c in cs}
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            made = {}
            for i in nodes:
                name = self.nif.block(i).name.strip() or f"node_{i}"
                eb = data.edit_bones.new(name)
                m, head = rest[i], rest[i][:3, 3]
                length = 0.0
                for c in children.get(i, ()):
                    d = rest[c][:3, 3] - head
                    along = d @ m[:3, 0]
                    if along > 0.004 and along > 0.9 * np.linalg.norm(d):
                        length = max(length, along)
                if not length:
                    parent = made.get(up[i])
                    length = min(max(parent.length * 0.4, 0.01), 0.08) if parent else 0.05
                eb.head, eb.tail = (0, 0, 0), (0, length, 0)
                eb.matrix = Matrix(m @ BONE_FIX)
                if up[i] in made:
                    eb.parent = made[up[i]]
                made[i] = eb
                self.bones[i] = eb.name
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
        data.display_type = "STICK"
        arm.show_in_front = True
        for i, n in self.bones.items():
            data.bones[n]["fa_node"] = self.nif.block(i).name.strip()

    def _bone_of(self, i):
        while i >= 0:
            if i in self.bones:
                return self.bones[i]
            i = self.scene.parent[i]
        return None

    def _armature_mesh(self, i):
        s = self.scene
        skin = self._skin(i)
        md = MeshData(self.nif, self.nif.block(i))
        pos = md.get("POSITION_BP", "POSITION")
        if pos is None or not len(md.triangles):
            return
        pos = pos[:, :3].astype("f8")
        nrm = md.get("NORMAL_BP", "NORMAL")
        nrm = None if nrm is None else nrm[:, :3].astype("f8")
        if skin is not None:
            idx = md.raw("BLENDINDICES")
            w = md.get("BLENDWEIGHT")
            if idx is None or w is None:
                return
            idx = idx.astype("i4")
            w = w.astype("f8")
            if w.shape[1] == 3 and idx.shape[1] == 4:
                w = np.concatenate((w, 1 - w.sum(1, keepdims=True)), 1)
            w = np.clip(w[:, :idx.shape[1]], 0, 1)
            w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
            # rest pose = node pose, evaluated once so stale bind poses still line up
            mats = np.stack([s.world[b] @ skin.bone_transforms[k] for k, b in enumerate(skin.bones)])
            pos, nrm = skin_vertices(mats, idx, w, pos, nrm)
            names = [self._bone_of(b) for b in skin.bones]
        else:
            m = s.world[i]
            pos = pos @ m[:3, :3].T + m[:3, 3]
            nrm = None if nrm is None else rotate_normals(nrm, m)
            idx, w = np.zeros((len(pos), 1), "i4"), np.ones((len(pos), 1))
            names = [self._bone_of(s.parent[i])]
        me, order = self._mesh(i, md, pos * SCALE, nrm, (idx, w), free_normals=False)
        if me is None:
            return
        ob = self._link(bpy.data.objects.new(me.name, me))
        assign_weights(ob, names, idx[order], w[order])
        ob.parent = self.result.armature
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = self.result.armature
        self._visibility(ob, i)

    def _visibility(self, ob, i):
        if self.scene.hidden[i]:
            ob.hide_render = True
            ob.hide_set(True)

    # ------------------------------------------------------------------ objects

    def _object_tree(self):
        """Meshes as objects. Only animated nodes and billboards become empties; the rest is baked into the objects."""
        s, nif = self.scene, self.nif
        moving = set()
        if self.opt.animation or self.opt.structure == "OBJECTS":
            from .animation import node_controller
            moving = {i for i in s.order if nif.type_of(i) in NODE_TYPES and node_controller(nif, nif.block(i))}
        if self.opt.structure == "OBJECTS":
            moving = {i for i in s.order if nif.type_of(i) in NODE_TYPES}
        elif moving:  # drop the ones that move nothing we import
            used = set()
            for i in self.mesh_ids:
                p = s.parent[i]
                while p >= 0:
                    used.add(p)
                    p = s.parent[p]
            moving &= used
        cards = self._billboards()
        moving.update(cards)
        made = {}

        def anchor(i):
            p = s.parent[i]
            while p >= 0 and p not in made:
                p = s.parent[p]
            return p

        def place(ob, i):
            a = anchor(i)
            m = to_blender(s.world[i])
            if a >= 0:
                ob.parent = made[a]
                m = np.linalg.inv(to_blender(s.world[a])) @ m
            else:
                self.result.roots.append(ob)
            ob.matrix_local = Matrix(m)

        for i in s.order:
            if i in moving:
                b = nif.block(i)
                ob = self._link(bpy.data.objects.new(b.name.strip() or f"node_{i}", None))
                ob.empty_display_size = 0.05
                ob["fa_node"] = b.name.strip()
                place(ob, i)
                made[i] = ob
                self.result.nodes.setdefault(b.name.strip(), ob)
        for i in cards:
            self._card(made[i], i)
        self.node_objects = made
        shared = {}
        for i in self.mesh_ids:
            b = nif.block(i)
            key = (tuple((x.ref, x.regions) for x in b.streams), tuple(b.materials),
                   tuple(sorted((k, v.index) for k, v in s.props[i].items())))
            me = shared.get(key)
            if me is None:
                md = MeshData(nif, b)
                pos = md.get("POSITION", "POSITION_BP")
                if pos is None or not len(md.triangles):
                    continue
                nrm = md.get("NORMAL", "NORMAL_BP")
                pos = pos[:, :3].astype("f8")
                nrm = None if nrm is None else nrm[:, :3].astype("f8")
                skin = self._skin(i)
                if skin is not None:
                    idx, w = md.raw("BLENDINDICES").astype("i4"), md.get("BLENDWEIGHT").astype("f8")
                    if w.shape[1] == 3 and idx.shape[1] == 4:
                        w = np.concatenate((w, 1 - w.sum(1, keepdims=True)), 1)
                    inv = np.linalg.inv(s.world[i])
                    mats = np.stack([inv @ s.world[x] @ skin.bone_transforms[k] for k, x in enumerate(skin.bones)])
                    pos, nrm = skin_vertices(mats, idx, w, pos, nrm)
                me, _ = self._mesh(i, md, pos * SCALE, nrm, None, free_normals=True)
                shared[key] = me
            if me is None:
                continue
            ob = self._link(bpy.data.objects.new(s.name(i), me))
            place(ob, i)
            self._visibility(ob, i)

    # ------------------------------------------------------------------- meshes

    def _mesh(self, i, md, pos, nrm, weights, free_normals):
        tris = md.triangles
        uvs = [uv for uv in (md.get("TEXCOORD", index=k) for k in range(4)) if uv is not None]
        color = md.get("COLOR")
        if color is not None and (color >= 0.999).all():
            color = None
        order, corner = None, tris.ravel()
        if self.opt.weld:
            order, inverse = weld(pos, nrm, weights)
            faces = inverse[tris]
            good = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
            tris, corner = tris[good], faces[good].ravel()
        points = pos if order is None else pos[order]
        keep = unique_faces(corner.reshape(-1, 3), points, None if nrm is None else nrm if order is None else nrm[order])
        if keep is not None:
            tris, corner = tris[keep], corner.reshape(-1, 3)[keep].ravel()
        me = bpy.data.meshes.new(self.scene.name(i))
        fill_mesh(me, points, corner)
        for k, uv in enumerate(uvs):
            layer = me.uv_layers.new(name=self.opt.uv_names[k], do_init=False)
            v = uv[tris.ravel(), :2].astype("f4")
            v[:, 1] = 1 - v[:, 1]
            layer.uv.foreach_set("vector", v.ravel())
        if uvs:
            me.uv_layers.active_index = 0
            me.uv_layers[0].active_render = True
        if color is not None:
            attr = me.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
            attr.data.foreach_set("color_srgb", color[tris.ravel()].astype("f4").ravel())
        mesh = self.nif.block(i)
        me.materials.append(self.materials.get(self.nif, mesh, self.path, self.scene.props[i], self.opt.is_map,
                                               len(uvs), color is not None))
        if nrm is not None:
            unit = nrm if order is None else nrm[order]
            set_normals(me, unit, free_normals)
        return me, (order if order is not None else np.arange(len(pos)))


# --------------------------------------------------------------------- numpy bits

def rotate_normals(n, m):
    n = n @ np.linalg.inv(m[:3, :3])  # inverse transpose
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def skin_vertices(mats, idx, w, pos, nrm):
    if np.abs(mats - np.eye(4)).max() < 1e-5:
        return pos, nrm
    blend = np.einsum("vk,vkij->vij", w, mats[idx])
    pos = np.einsum("vij,vj->vi", blend[:, :3, :3], pos) + blend[:, :3, 3]
    if nrm is not None:
        nrm = np.einsum("vij,vj->vi", blend[:, :3, :3], nrm)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    return pos, nrm


def weld(pos, nrm, weights):
    """Join vertices that were split only for UVs.

    Normals and weights are part of the key, so hard edges and back-to-back
    sheets stay apart.
    """
    cols = [np.round(pos, 6).astype("f4")]
    if nrm is not None:
        cols.append(np.round(nrm, 3).astype("f4"))
    if weights is not None:
        cols += [weights[0].astype("f4"), np.round(weights[1], 3).astype("f4")]
    key = np.ascontiguousarray(np.concatenate(cols, 1) + 0.0)  # + 0 turns -0 into 0
    rows = key.view(np.dtype((np.void, key.dtype.itemsize * key.shape[1]))).ravel()
    _, order, inverse = np.unique(rows, return_index=True, return_inverse=True)
    rank = np.argsort(order)  # keep the original vertex order
    place = np.empty_like(rank)
    place[rank] = np.arange(len(rank))
    return order[rank], place[inverse.ravel()]


def unique_faces(faces, points, normals):
    """Indices of the faces to keep where some use the same three vertices, or None if none do.

    A few game meshes list a triangle twice, which Blender calls an invalid mesh.
    Of two opposite windings the one that agrees with the normals stays.
    """
    if not len(faces):
        return None
    f = np.sort(faces.astype("i8"), axis=1)
    n = len(points)
    key = (f[:, 0] * n + f[:, 1]) * n + f[:, 2]
    ordered = np.sort(key)
    if (ordered[1:] != ordered[:-1]).all():
        return None
    rank = np.arange(len(faces))
    if normals is not None:
        a, b, c = (points[faces[:, k]] for k in range(3))
        against = (np.cross(b - a, c - a) * normals[faces].sum(1)).sum(1) < 0
        rank = np.argsort(against, kind="stable")
    return np.sort(rank[np.unique(key[rank], return_index=True)[1]])


def fill_mesh(me, points, corner):
    n = len(corner) // 3
    me.vertices.add(len(points))
    me.attributes["position"].data.foreach_set("vector", points.astype("f4").ravel())
    me.loops.add(n * 3)
    me.loops.foreach_set("vertex_index", corner.astype("i4"))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype="i4"))
    me.update(calc_edges=True)


def set_normals(me, normals, free):
    if free:
        # Blender 5: "free" normals are a plain vector attribute, no tangent-space encoding
        attr = me.attributes.new("custom_normal", "FLOAT_VECTOR", "POINT")
        attr.data.foreach_set("vector", normals.astype("f4").ravel())
        me.update()
    else:
        me.normals_split_custom_set_from_vertices(normals.astype("f4"))


def assign_weights(ob, names, idx, w):
    """Weights go straight into the deform layer; VertexGroup.add() per vertex is far slower."""
    groups: dict[str, int] = {}
    table = np.zeros(max(len(names), 1), "i4")
    used = np.unique(idx[w > 0])
    for k in used:
        name = names[k] if k < len(names) else None
        if name is None:
            continue
        if name not in groups:
            groups[name] = ob.vertex_groups.new(name=name).index
        table[k] = groups[name]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    layer = bm.verts.layers.deform.verify()
    gi, wl = table[idx].tolist(), w.tolist()
    for v, g, x in zip(bm.verts, gi, wl):
        d = v[layer]
        for a, b in zip(g, x):
            if b > 0:
                d[a] = d.get(a, 0.0) + b
    bm.to_mesh(ob.data)
    bm.free()
