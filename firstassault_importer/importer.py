"""High-level imports: models with their loose parts, assembled weapons, props and whole maps."""
from __future__ import annotations

import math
import os
from dataclasses import replace

import bpy
from mathutils import Euler, Matrix

from . import animation
from .builder import BONE_UNFIX, SCALE, Builder, Options, Result
from .core import world as mapfiles
from .core.archive import GameData, norm
from .core.nif import Nif
from .materials import Materials
from .textures import Textures

PART_SOCKETS = {  # weapon part folder -> (socket node, part is included by default)
    "barrel": ("wea_ba", True), "magazine": ("wea_ma", True), "ironsight": ("sc_dummy", False),
    "silencer": ("st_dummy", False), "scopesight": ("sc_dummy", False), "bipod": ("wea_bi", False),
    "grip": ("wea_gr", False), "attachsight": ("wea_la", False),
}
TACHIKOMA_PARTS = "model/npc/tachikomaparts/"
TACHIKOMA_LAYOUT = (  # part file below TACHIKOMAPARTS, socket
    ("cabin/{0}/{0}.nif", "Cabin"), ("cabin_support/{0}/{0}_l.nif", "Cabin_Support_L"),
    ("cabin_support/{0}/{0}_r.nif", "Cabin_Support_R"), ("leg/{0}/{0}_l.nif", "Leg_F_L"),
    ("leg/{0}/{0}_l.nif", "Leg_B_L"), ("leg/{0}/{0}_r.nif", "Leg_F_R"), ("leg/{0}/{0}_r.nif", "Leg_B_R"),
    ("tachikoma_basebody_upper.nif", "Lower_core"), ("hull/{0}/{0}.nif", "Hull"),
    ("mainarm/{0}/3rd/{0}_l.nif", "MainArm_L"), ("mainarm/{0}/3rd/{0}_r.nif", "MainArm_R"),
    ("subarm/{0}/3rd/{0}.nif", "SubArm"),
)


class Session:
    """State shared by one import: caches, the target collection and a log."""

    def __init__(self, game: GameData | None, options: Options | None = None, extract_to: str = ""):
        self.game = game
        self.options = options or Options()
        self.textures = Textures(game, extract_to)
        self.materials = Materials(self.textures)
        self.warnings: list[str] = []
        self.cards = 0
        self._library: dict[str, tuple] = {}  # NIF path -> (Result, collection) for repeated props

    def read(self, path):
        if os.path.isfile(path):
            with open(path, "rb") as f:
                return f.read()
        return self.game.read(path)

    def nif(self, path, collection, options=None, animate=None) -> Result:
        nif = Nif(self.read(path), path)
        opt = options or self.options
        b = Builder(nif, path, self.materials, opt, collection)
        res = b.build()
        self.cards += res.cards
        if opt.animation if animate is None else animate:
            res.action = animation.apply_nif_controllers(b)
        return res

    def report(self):
        out = list(self.warnings)
        if self.cards:
            scene = bpy.context.scene
            scene["fa_cards"] = True  # shows the panel that re-aims them
            if scene.camera is None:
                out.append(f"{self.cards} camera-facing card(s) have no camera to follow. Add one, then use Aim at Active Camera")
        if self.textures.missing:
            names = sorted(self.textures.missing)
            out.append(f"{len(names)} texture(s) not in the game files: {', '.join(names[:8])}"
                       + (" ..." if len(names) > 8 else ""))
        return out


def new_collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def activate(layer_collection_of):
    """Make a collection active so operators that create data use it."""
    def walk(lc):
        if lc.collection == layer_collection_of:
            return lc
        for ch in lc.children:
            hit = walk(ch)
            if hit:
                return hit
        return None
    hit = walk(bpy.context.view_layer.layer_collection)
    if hit:
        bpy.context.view_layer.active_layer_collection = hit


# ---------------------------------------------------------------------- sockets

def socket_bone(arm, name):
    want = animation.norm_bone(name)
    return next((b for b in arm.data.bones if animation.norm_bone(b.get("fa_node", b.name)) == want), None)


def attach(objects, target: Result | bpy.types.Object, socket: str) -> bool:
    """Parent objects so that their origin sits on a socket node."""
    if isinstance(target, Result):
        arm, sockets, roots = target.armature, target.sockets, target.roots
    else:
        arm, sockets, roots = target, {}, [target]
    if arm is not None:
        bone = socket_bone(arm, socket)
        if bone is None:
            return False
        for ob in objects:
            local = ob.matrix_basis.copy()
            ob.parent = arm
            ob.parent_type = "BONE"
            ob.parent_bone = bone.name
            # bone children hang off the tail and use Blender's bone axes; undo both
            ob.matrix_parent_inverse = Matrix.Translation((0, -bone.length, 0)) @ Matrix(BONE_UNFIX)
            ob.matrix_basis = local
        return True
    m = sockets.get(socket.lower())
    if m is None or not roots:
        return False
    for ob in objects:
        ob.parent = roots[0]
        ob.matrix_parent_inverse = roots[0].matrix_basis.inverted() @ Matrix(m)
    return True


# ----------------------------------------------------------------------- models

def companions(game, path):
    """Loose head parts stored beside a character body: (hair, other)."""
    folder, base = norm(path).rsplit("/", 1)
    if not base.endswith("_tps.nif"):
        return [], []
    arc = game.archive(folder.split("/", 1)[0])
    names = [k for k in arc.entries if k.endswith(".nif") and k.rsplit("/", 1)[0] == folder and k != norm(path)]
    hair = [n for n in names if "hair" in n.rsplit("/", 1)[-1]]
    return hair, [n for n in names if n not in hair]


def kf_files(game, path):
    """Sequences named after a model; '..._start' sorts last and so ends up as the active action."""
    stem = norm(path)[:-4] + "_"
    names = [k for k in game.archive(stem.split("/", 1)[0]).entries if k.startswith(stem)]
    others = tuple(k[:-4] + "_" for k in names if k.endswith(".nif"))  # box_effect_start.kf is not for box.nif
    return sorted(k for k in names if k.endswith(".kf") and not k.startswith(others))


def weapon_parts(game, path):
    """Parts made for a weapon body: {part folder: [paths]}, plain versions first."""
    p = norm(path).split("/")
    if len(p) < 4 or p[0] != "weapon" or p[1] == "parts":
        return {}
    weapon, view = p[1], p[2]
    out = {}
    for key in game.archive("weapon").entries:
        q = key.split("/")
        if len(q) >= 6 and q[1] == "parts" and q[3] == weapon and q[4] == view and key.endswith(".nif"):
            out.setdefault(q[2], []).append(key)
    for v in out.values():
        v.sort(key=lambda k: (k.count("/"), "2x" in k or "dual" in k, len(k)))
    return out


def import_model(session: Session, path, collection=None, head_parts="HAIR", parts="MATCHING", hold_with=None):
    """Import one NIF with whatever belongs to it."""
    game, opt = session.game, session.options
    name = path.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    collection = collection or new_collection(name)
    activate(collection)
    stem = norm(path).split("/", 1)[0]
    options = opt
    if stem in ("model", "weapon") and opt.structure == "AUTO" and "/parts/" not in norm(path):
        options = replace(opt, structure="ARMATURE" if _has_skeleton(session, path) else "AUTO")
    if game is None or os.path.isfile(path):
        return session.nif(path, collection, options)
    sequences = kf_files(game, path) if opt.animation else []
    if sequences:
        options = replace(options, structure="OBJECTS")
    res = session.nif(path, collection, options)
    for kf in sequences:
        import_kf(session, kf, res.nodes)
    extras = []
    hair, other = companions(game, path)
    if head_parts != "NONE":
        extras += [(n, "head_attach") for n in hair]
    if head_parts == "ALL":
        extras += [(n, "head_attach") for n in other]
    if parts != "NONE":
        for kind, paths in weapon_parts(game, path).items():
            socket, default = PART_SOCKETS.get(kind, (None, False))
            if socket and (default or parts == "ALL"):
                extras.append((paths[0], socket))
        if norm(path) == TACHIKOMA_PARTS + "tachikoma_basebody.nif":
            extras += [(TACHIKOMA_PARTS + f.format("default"), socket) for f, socket in TACHIKOMA_LAYOUT]
    mounted = []
    extras.sort(key=lambda e: e[1] == "st_dummy")  # the muzzle socket is on the barrel
    for part, socket in extras:
        upper = part.endswith("_upper.nif")
        host = next((h for h in [res, *mounted] if _has_socket(h, socket)), None)
        if host is None:
            session.warnings.append(f"{part} left out: {name} has no {socket} socket")
            continue
        r = session.nif(part, collection, replace(opt, structure="ARMATURE" if upper else "AUTO"))
        attach(r.roots, host, socket)
        mounted.append(r)
        res.objects += r.objects
    if hold_with is not None and stem == "weapon" and res.roots:
        if not attach(res.roots, hold_with, "Weapon_R"):
            session.warnings.append(f"{hold_with.name} has no Weapon_R bone")
    return res


def _has_socket(res, socket):
    return socket_bone(res.armature, socket) is not None if res.armature else socket in res.sockets


def _has_skeleton(session, path):
    nif = Nif(session.read(path), path)
    return any(t.startswith("NiSkinning") for t in nif.types) or norm(path).split("/")[0] == "weapon"


# ------------------------------------------------------------------------- maps

def find_nif(game, name, prefer="worldenv"):
    for arc in ("worldEnv", "world", "map", "model", "effect", "weapon"):
        hits = game.by_basename(arc, name if name.lower().endswith(".nif") else name + ".nif")
        if hits:
            return min(hits, key=len)
    return None


def place_prop(session, path, matrix, collection, library, name):
    """Instance a prop: its geometry is imported once into a hidden library collection."""
    key = norm(path)
    if key not in session._library:
        c = bpy.data.collections.new(path.rsplit("/", 1)[-1].rsplit(".", 1)[0])
        library.children.link(c)
        activate(c)
        session._library[key] = (session.nif(path, c, replace(session.options, structure="AUTO", is_map=False,
                                                    prop_state="INTACT" if session.options.prop_state == "ALL"
                                                    else session.options.prop_state, animation=False,
                                                    billboards=False)), c)  # instances share one rotation
    c = session._library[key][1]
    e = bpy.data.objects.new(name, None)
    e.instance_type = "COLLECTION"
    e.instance_collection = c
    e.empty_display_size = 0.2
    e.matrix_world = matrix
    collection.objects.link(e)
    return e


def sky_textures(game):
    return sorted(n for n in game.archive("world").entries if n.startswith("world/skydome/") and
                  n.rsplit("/", 1)[-1].startswith("world_sky") and n.endswith((".dds", ".tga")))


def import_map(session: Session, folder, geometry=True, props=True, event_props=False, collision=False, sky="AUTO",
               light=True):
    """Import a level folder such as ``map/fixedmap/fix_downtown``."""
    game = session.game
    folder = norm(folder)
    title = game.real_name(next(k for k in game.archive(folder.split("/", 1)[0]).entries
                                if k.startswith(folder + "/"))).split("/")[folder.count("/")]
    root = new_collection(title)
    opt = replace(session.options, is_map=True, structure="AUTO", prop_state="ALL")
    stats = {"meshes": 0, "props": 0}

    def files(*names):
        return [f"{folder}/{n}" for n in names if game.exists(f"{folder}/{n}")]

    if geometry:
        main = files("world_lmap.nif") or [k for k in game.archive(folder.split("/", 1)[0]).entries
                                           if k.rsplit("/", 1)[0] == folder and k.endswith(".nif")
                                           and not any(x in k for x in ("world_col", "world_s.", "area"))]
        for path in main:
            c = new_collection(f"{title} geometry", root)
            activate(c)
            res = session.nif(path, c, opt)
            stats["meshes"] += len(res.objects)
    if collision:
        c = new_collection(f"{title} collision", root)
        activate(c)
        for path in files("world_colb.nif", "world_colp.nif", "world_colx.nif", "world_s.nif"):
            res = session.nif(path, c, Options(weld=session.options.weld, hidden=True, animation=False))
            for ob in res.objects:
                ob.display_type = "WIRE"
                ob.hide_render = True
        _layer(c).hide_viewport = True
    if props:
        library = None
        for name, label in mapfiles.PLACEMENT_FILES.items():
            path = f"{folder}/{name}"
            if not game.exists(path) or (name == "environmentevent.evf" and not event_props):
                continue
            records = mapfiles.read_placements(game.read(path), name.endswith(".evf"))
            if not records:
                continue
            c = new_collection(f"{title} {label.lower()}", root)
            for r in records:
                m = Matrix.Translation([v * SCALE for v in r.position]) @ Euler(r.rotation, "XYZ").to_matrix().to_4x4()
                stem = r.nif.rsplit(".", 1)[0]
                nif = find_nif(game, r.nif)
                if nif is None:  # e.g. Ladder.nif is a trigger with no model
                    e = bpy.data.objects.new(f"{stem}_{r.ident}", None)
                    e.empty_display_type, e.empty_display_size = "ARROWS", 0.5
                    e.matrix_world = m
                    c.objects.link(e)
                else:
                    if library is None:
                        library = new_collection(f"{title} prop library", root)
                    e = place_prop(session, nif, m, c, library, f"{stem}_{r.ident}")
                e["fa_prop_id"] = r.ident
                stats["props"] += 1
        if library is not None:
            _layer(library).exclude = True
    if sky != "NONE":
        _import_sky(session, folder, root, title, sky)
    if light and game.exists(f"{folder}/light.ini"):
        _actor_light(mapfiles.read_actor_light(game.read(f"{folder}/light.ini")), root, title)
    activate(root)
    return root, stats


def _layer(collection):
    def walk(lc):
        for ch in lc.children:
            if ch.collection == collection:
                return ch
            hit = walk(ch)
            if hit:
                return hit
        return None
    return walk(bpy.context.view_layer.layer_collection)


def _import_sky(session, folder, root, title, choice):
    game = session.game
    path = "world/skydome/world_sky.nif"
    if not game.exists(path):
        return
    if choice == "AUTO":
        name = mapfiles.SKIES.get(folder.rsplit("/", 1)[-1])
        choice = next((s for s in sky_textures(game) if s.rsplit("/", 1)[-1].rsplit(".", 1)[0] == name), "")
        if not choice:
            return
    c = new_collection(f"{title} sky", root)
    activate(c)
    res = session.nif(path, c, Options(is_map=True, animation=False))
    img = session.textures.load(choice, True)
    for ob in res.objects:
        ob.visible_shadow = False
        for slot in ob.material_slots:
            m = slot.material = slot.material.copy()
            m.name = choice.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            m.use_backface_culling = True  # lets you look at the map from outside
            node = next((n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.label == "base"), None)
            if node:
                node.image = img


def _actor_light(info, root, title):
    """The game lights characters with one directional light; its direction is set in code."""
    if not info:
        return
    data = bpy.data.lights.new(f"{title} actor light", "SUN")
    data.color = [c ** 2.2 for c in info["diffuse"]]
    data.energy = info["dimmer"] * 2.5
    data.angle = math.radians(3)
    ob = bpy.data.objects.new(data.name, data)
    ob.rotation_euler = (math.radians(45), 0, math.radians(35))
    ob.location = (0, 0, 10)
    root.objects.link(ob)
    # in the game this light reaches characters indoors too, so the level must not block it
    data.shadow_maximum_resolution = 0.01
    level = bpy.data.collections.new(f"{title} casts no shadow")
    for c in root.children:
        level.children.link(c)
    for c in level.collection_children:
        c.light_linking.link_state = "EXCLUDE"
    ob.light_linking.blocker_collection = level
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new(f"{title} ambient")
        scene.world.color = [c ** 2.2 for c in info["ambient"]]


def setup_scene():
    """The game's textures are authored for a plain sRGB display."""
    vs = bpy.context.scene.view_settings
    vs.view_transform, vs.look, vs.exposure, vs.gamma = "Standard", "None", 0, 1


# ------------------------------------------------------------------- animations

def import_clip(armatures, network, file, name="", **options):
    return animation.apply_clip(armatures, animation.load_clips(network, file, armatures), name, **options)


def import_kf(session, path, targets):
    return animation.apply_kf(Nif(session.read(path), path), targets, path.rsplit("/", 1)[-1].rsplit(".", 1)[0])


__all__ = ["Session", "Options", "import_model", "import_map", "import_clip", "import_kf", "setup_scene"]
