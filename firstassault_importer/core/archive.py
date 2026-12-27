"""Reader for First Assault's ``.dat`` archives.

They are ZIP files with three changed signatures.  Entries in the retail build
are stored uncompressed, so reads are zero-copy ``memoryview`` slices of the
memory-mapped archive.
"""
from __future__ import annotations

import mmap
import os
import struct
import zlib

SIG_LOCAL = 0x225588DD
SIG_CENTRAL = 0x2A2CEB87
SIG_END = b"\xee\x99\x66\x33"

_CENTRAL = struct.Struct("<IHHHHHHIIIHHHHHII")
_END = struct.Struct("<IHHHHIIH")

ARCHIVES = ("model", "weapon", "world", "worldEnv", "map", "effect", "ui")


class ArchiveError(Exception):
    pass


def norm(path: str) -> str:
    return path.replace("\\", "/").strip("/").lower()


class Archive:
    def __init__(self, path: str):
        self.path = path
        self._file = open(path, "rb")
        try:
            self._map = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
        except ValueError as exc:
            self._file.close()
            raise ArchiveError(f"{path}: empty file") from exc
        self.entries: dict[str, tuple] = {}  # lower-case path -> (offset, method, csize, size, name)
        self._read_directory()

    def _read_directory(self):
        m = self._map
        end = m.rfind(SIG_END, max(0, len(m) - 65557))
        if end < 0:
            raise ArchiveError(f"{self.path}: no end-of-directory record")
        _, _, _, _, count, _size, pos, _ = _END.unpack_from(m, end)
        for _ in range(count):
            rec = _CENTRAL.unpack_from(m, pos)
            if rec[0] != SIG_CENTRAL:
                raise ArchiveError(f"{self.path}: bad directory record at {pos:#x}")
            name = m[pos + 46:pos + 46 + rec[10]].decode("cp949", "replace").replace("\\", "/")
            pos += 46 + rec[10] + rec[11] + rec[12]
            self.entries[name.lower()] = (rec[16], rec[4], rec[8], rec[9], name)

    def read(self, name: str):
        """Return the entry's bytes (``memoryview`` when it is stored uncompressed)."""
        offset, method, csize, size, real = self.entries[norm(name)]
        sig = struct.unpack_from("<I", self._map, offset)[0]
        if sig != SIG_LOCAL:
            raise ArchiveError(f"{real}: bad local header")
        nlen, xlen = struct.unpack_from("<HH", self._map, offset + 26)
        start = offset + 30 + nlen + xlen
        view = memoryview(self._map)[start:start + csize]
        if method == 0:
            return view
        if method == 8:
            data = zlib.decompress(view, -15)
            if len(data) != size:
                raise ArchiveError(f"{real}: wrong size after inflate")
            return data
        raise ArchiveError(f"{real}: unsupported compression {method}")


class GameData:
    """All archives below ``Data``, opened on demand and searched as one tree."""

    _cache: dict[str, "GameData"] = {}

    def __init__(self, root: str):
        self.root = root
        self.data_dir = find_data_dir(root)
        self._archives: dict[str, Archive] = {}
        self._basenames: dict[str, dict[str, list[str]]] = {}

    @classmethod
    def get(cls, root: str) -> "GameData":
        key = os.path.normcase(os.path.abspath(root))
        if key not in cls._cache:
            cls._cache[key] = cls(root)
        return cls._cache[key]

    @classmethod
    def clear(cls):
        cls._cache.clear()  # mmaps close once the last view on them is gone

    def archive(self, stem: str) -> Archive | None:
        if stem not in self._archives:
            path = os.path.join(self.data_dir, stem + ".dat")
            if not os.path.isfile(path):
                return None
            self._archives[stem] = Archive(path)
        return self._archives[stem]

    def _stem_of(self, path: str) -> str:
        head = path.split("/", 1)[0]
        return next((a for a in ARCHIVES if a.lower() == head), head)

    def exists(self, path: str) -> bool:
        path = norm(path)
        arc = self.archive(self._stem_of(path))
        return bool(arc and path in arc.entries)

    def read(self, path: str):
        path = norm(path)
        arc = self.archive(self._stem_of(path))
        if arc is None or path not in arc.entries:
            raise FileNotFoundError(path)
        return arc.read(path)

    def real_name(self, path: str) -> str:
        path = norm(path)
        return self.archive(self._stem_of(path)).entries[path][4]

    def names(self, stem: str, ext: str = "") -> list[str]:
        arc = self.archive(stem)
        if arc is None:
            return []
        return [e[4] for k, e in arc.entries.items() if k.endswith(ext)]

    def by_basename(self, stem: str, base: str) -> list[str]:
        if stem not in self._basenames:
            table: dict[str, list[str]] = {}
            arc = self.archive(stem)
            for key in (arc.entries if arc else ()):
                table.setdefault(key.rsplit("/", 1)[-1], []).append(key)
            self._basenames[stem] = table
        return self._basenames[stem].get(base.lower(), [])


def find_data_dir(root: str) -> str:
    for cand in (root, os.path.join(root, "Data"), os.path.dirname(root)):
        if os.path.isfile(os.path.join(cand, "model.dat")):
            return cand
    raise ArchiveError(f"No First Assault data (model.dat) found in {root!r}")
