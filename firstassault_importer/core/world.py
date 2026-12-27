"""Map side-car files: prop placement, actor light and sky selection."""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass

RECORD = 244
PLACEMENT_FILES = {
    "environment.evf": "Props",           # breakable glass and objects
    "environmentevent.evf": "Event props",  # seasonal extras
    "worldproperty.wpf": "World properties",
}

# The sky of each level, from the column ``skydome`` of the game's table ``levels.tdb``. That table is encoded, so it is not read here.
# Levels that are not listed have no sky: the game gives the headquarters, tutorials and shooting range a black one.
SKIES = {
    "fix_berutalube": "world_sky_ttm02",
    "fix_downtown": "world_sky_dm02",
    "fix_ecenter": "world_sky_dm03",
    "fix_ghost_storage": "world_sky_tdm01",
    "fix_port": "world_sky_tdm02",
    "fix_pss9": "world_sky_dm01",
    "fix_ruinednight": "world_sky_tdm05",
    "fix_ruinedtokyo": "world_sky_ttm11",
    "fix_trainstation": "world_sky_tdm06",
    "fix_underground": "world_sky_ttm01",
    "fix_urban": "world_sky_tdm03",
    "fix_zioplant": "world_sky_dm02",
}


@dataclass
class Placement:
    nif: str
    ident: int
    kind: int
    position: tuple
    rotation: tuple  # radians, XYZ
    enabled: bool = True


def read_placements(data, has_states: bool) -> list[Placement]:
    """``.evf`` (id/state table first) and ``.wpf`` prop lists."""
    data = bytes(data)
    if len(data) < 4:
        return []
    count, = struct.unpack_from("<I", data)
    pos, states = 4, {}
    if has_states:
        states = {i: s for i, s in struct.iter_unpack("<2I", data[4:4 + 8 * count])}
        pos += 8 * count
    if len(data) < pos + count * RECORD:
        raise ValueError("prop list is shorter than its record count")
    out = []
    for p in range(pos, pos + count * RECORD, RECORD):
        name = data[p + 4:p + 36].split(b"\0", 1)[0].decode("cp949", "replace")
        ident, kind = struct.unpack_from("<2I", data, p + 36)
        v = struct.unpack_from("<6f", data, p + 44)
        out.append(Placement(name, ident, kind, v[:3], v[3:], bool(states.get(ident, 1))))
    return out


def read_ini(data) -> dict[str, str]:
    text = bytes(data).decode("cp949", "replace")
    return {k.strip().lower(): v.strip() for k, v in re.findall(r"^([^=\[\r\n]+)=([^\r\n]*)", text, re.M)}


def read_actor_light(data) -> dict | None:
    ini = read_ini(data)
    try:
        rgb = {k: tuple(int(x) / 255 for x in ini["actor_" + k].split("."))
               for k in ("ambient", "diffuse", "specular")}
        return {**rgb, "dimmer": float(ini.get("actor_dimmer", 1))}
    except (KeyError, ValueError):
        return None
