"""Images straight from the archives: nothing is unpacked to disk.

``Image.pack(data=...)`` hands Blender the original DDS/TGA bytes, so a .blend
stores the textures block-compressed and bit-identical.  Blender only uploads
*compressed* GPU textures from files, though; ``extract_to`` writes the
originals to a folder instead, which saves video memory on whole maps.
"""
from __future__ import annotations

import os
import struct

import bpy

from .core.archive import ARCHIVES, GameData, norm

# NiPixelData pixel formats
_RGB, _RGBA, _DXT1, _DXT3, _DXT5 = 0, 1, 4, 5, 6


def _dds_header(px):
    """DDS file for an embedded NiPixelData block."""
    w, h, _ = px.mips[0]
    fourcc = {_DXT1: b"DXT1", _DXT3: b"DXT3", _DXT5: b"DXT5"}.get(px.format)
    flags = 0x1007 | (0x80000 if fourcc else 8) | (0x20000 if len(px.mips) > 1 else 0)
    size = px.mips[1][2] if len(px.mips) > 1 else len(px.data)
    pitch = size if fourcc else w * px.bytes_per_pixel
    if fourcc:
        fmt = struct.pack("<2I4s5I", 32, 4, fourcc, 0, 0, 0, 0, 0)
    elif px.format == _RGBA:
        fmt = struct.pack("<8I", 32, 0x41, 0, 32, 0xFF, 0xFF00, 0xFF0000, 0xFF000000)
    elif px.format == _RGB:
        fmt = struct.pack("<8I", 32, 0x40, 0, 24, 0xFF, 0xFF00, 0xFF0000, 0)
    else:
        return None
    caps = 0x1000 | (0x400008 if len(px.mips) > 1 else 0)
    return (b"DDS " + struct.pack("<7I", 124, flags, h, w, pitch, 0, len(px.mips)) + bytes(44) + fmt
            + struct.pack("<5I", caps, 0, 0, 0, 0) + bytes(px.data[:px.face_bytes]))


class Textures:
    def __init__(self, game: GameData | None, extract_to: str = ""):
        self.game = game
        self.extract_to = extract_to
        self.missing: set[str] = set()
        self._images: dict[tuple, bpy.types.Image] = {}
        self._found: dict[tuple, str | None] = {}

    # ---------------------------------------------------------------- lookup

    def find(self, name: str, nif_path: str) -> str | None:
        """Resolve a texture reference the way the engine's search paths do.

        Next to the NIF first, then by file name in the same archive (closest
        folder wins), then in the other archives.
        """
        folder = norm(nif_path).rsplit("/", 1)[0]
        key = (folder, name.lower())
        if key not in self._found:
            self._found[key] = self._search(name, folder)
        return self._found[key]

    def _search(self, name, folder):
        ref = norm(name)
        base = ref.rsplit("/", 1)[-1]
        if os.path.isabs(folder) or ":" in folder:  # loose NIF
            for cand in (os.path.join(folder, ref), os.path.join(folder, base)):
                if os.path.isfile(cand):
                    return cand
        if self.game is None:
            return None
        for cand in (f"{folder}/{ref}", f"{folder}/{base}"):
            if self.game.exists(cand):
                return cand
        home = folder.split("/", 1)[0]
        order = sorted(ARCHIVES, key=lambda a: a.lower() != home)
        stem = base.rsplit(".", 1)[0]
        for cand in (base, stem + ".dds", stem + ".tga"):
            for arc in order:
                hits = self.game.by_basename(arc, cand)
                if hits:
                    return max(hits, key=lambda h: len(os.path.commonprefix((h, folder))))
        return None

    # ---------------------------------------------------------------- images

    def image(self, name: str, nif_path: str, color: bool) -> bpy.types.Image | None:
        path = self.find(name, nif_path)
        if path is None:
            self.missing.add(name)
            return None
        return self.load(path, color)

    def load(self, path: str, color: bool = True) -> bpy.types.Image | None:
        key = (path, color)
        img = self._images.get(key)
        if img is None:
            if os.path.isfile(path):
                with open(path, "rb") as f:
                    data = f.read()
            else:
                data = bytes(self.game.read(path))
            img = self._make(path.replace("\\", "/").rsplit("/", 1)[-1], path, data, color)
            self._images[key] = img
        return img

    def embedded(self, nif, source, nif_path, color):
        key = (nif_path, source.index, color)
        if key not in self._images:
            data = _dds_header(nif.block(source.pixels))
            name = (source.name or source.file or f"embedded_{source.index}").replace("\\", "/").rsplit("/", 1)[-1]
            self._images[key] = self._make(name, f"{nif_path}#{source.index}", data, color) if data else None
        return self._images[key]

    def _extract(self, path, data):
        rel = path.split("#")[0].replace(":", "") + (f".{path.split('#')[1]}.dds" if "#" in path else "")
        out = os.path.join(self.extract_to, *rel.replace("\\", "/").strip("/").split("/"))
        if not os.path.isfile(out) or os.path.getsize(out) != len(data):
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as f:
                f.write(data)
        return out

    def _make(self, name, path, data, color):
        space = "sRGB" if color else "Non-Color"
        for old in bpy.data.images:  # reuse across imports
            if old.get("fa_path") == path and old.colorspace_settings.name == space:
                return old
        if self.extract_to:
            img = bpy.data.images.load(self._extract(path, data))
            img.name = name
        else:
            img = bpy.data.images.new(name, 1, 1)
            img.pack(data=data, data_len=len(data))
            img.source = "FILE"
        img.colorspace_settings.name = space
        img.alpha_mode = "CHANNEL_PACKED"
        img["fa_path"] = path
        return img
