"""What can be imported, grouped the way the browser panel shows it."""
from __future__ import annotations

import os

from .core import morpheme
from .core.archive import GameData

CATEGORIES = [
    ("CHARACTER", "Characters", "Operators, enemies and first-person hands", "ARMATURE_DATA", 0),
    ("NPC", "Tachikomas and Drones", "Tachikomas, turrets, drones and wrecks", "GHOST_ENABLED", 1),
    ("WEAPON", "Weapons", "Weapon bodies in first- and third-person versions", "MOD_PHYSICS", 2),
    ("PART", "Weapon Parts", "Barrels, magazines, sights, silencers, grips", "TOOL_SETTINGS", 3),
    ("PROP", "Props", "Breakable and placed world objects", "OBJECT_DATA", 4),
    ("MAP", "Maps", "Complete levels with lightmaps and placed props", "WORLD", 5),
    ("SCENE", "Cinematics and Menus", "Intro movie, MVP stage and other scene files", "CAMERA_DATA", 6),
    ("EFFECT", "Effect Meshes", "Mesh-based effects; particle systems are not supported", "SHADERFX", 7),
    ("ANIM", "Animations", "Motion clips for characters, hands, weapons and drones", "ACTION", 8),
]


def _files(game, stem, *prefixes, ext=".nif", skip=()):
    out = []
    for name in game.names(stem, ext):
        low = name.lower()
        if (not prefixes or low.startswith(prefixes)) and not any(x in low for x in skip):
            out.append(name)
    return sorted(out, key=str.lower)


def _label(path, drop):
    parts = path.rsplit(".", 1)[0].split("/")[drop:]
    if len(parts) > 1 and parts[-1].lower().startswith(parts[-2].lower()):
        parts.pop(-2)  # Motoko/Motoko_A/Motoko_A_TPS -> Motoko/Motoko_A_TPS
    return " / ".join(parts)


def clip_info(identifier: str) -> morpheme.ClipInfo:
    """What the network says about a clip in the "ANIM" category."""
    from .animation import load_network
    path, file = identifier.rsplit("|", 1)
    return load_network(path).by_file[file]


def entries(game: GameData, category: str) -> list[tuple[str, str]]:
    """(label, identifier); identifiers are archive paths, or ``network|clip file`` for animations."""
    if category == "CHARACTER":
        return [(_label(p, 2), p) for p in _files(game, "model", "model/actorghost/", "model/cyborg/", skip=("_empty",))]
    if category == "NPC":
        return [(_label(p, 2), p) for p in _files(game, "model", "model/npc/", "model/enemy/", skip=("_empty",))]
    if category == "WEAPON":
        return [(_label(p, 1), p) for p in _files(game, "weapon", skip=("weapon/parts/",))]
    if category == "PART":
        return [(_label(p, 2), p) for p in _files(game, "weapon", "weapon/parts/")]
    if category == "PROP":
        return ([(_label(p, 1), p) for p in _files(game, "worldEnv")]
                + [(_label(p, 1), p) for p in _files(game, "model", "model/object")]
                + [(_label(p, 1), p) for p in _files(game, "world", "world/worldobjfx/")])
    if category == "MAP":
        out = {}
        for stem in ("map", "world"):
            for p in game.names(stem, ".nif"):
                folder, base = p.rsplit("/", 1)
                if base.lower() == "world_lmap.nif" or folder.lower().startswith("map/fixedmap/"):
                    out.setdefault(folder.lower(), folder)
        return sorted((f.rsplit("/", 1)[-1].removeprefix("Fix_"), f) for f in out.values())
    if category == "SCENE":
        return [(_label(p, 1), p) for p in _files(game, "world", skip=("world/worldobjfx/", "world_lmap"))]
    if category == "EFFECT":
        return [(_label(p, 1), p) for p in _files(game, "effect")]
    if category == "ANIM":
        from .animation import load_network
        out = []
        for path in morpheme.find_networks(game.data_dir):
            folder = os.path.dirname(path)
            present = {f.lower() for f in os.listdir(folder)}
            net = load_network(path)
            stem = os.path.basename(path)[:-4].removeprefix("GIS_")
            out += [(f"{stem} / {c.name}", f"{path}|{c.file}") for c in net.clips if c.file.lower() in present]
        return sorted(out, key=lambda e: e[0].lower())
    return []
