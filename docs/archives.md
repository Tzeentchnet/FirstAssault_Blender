# Archives (`.dat`)

The archives in `Data` are ordinary ZIP files whose three signatures were changed. Everything else follows the ZIP layout,
so a ZIP reader works once it accepts these values:

| Record | ZIP signature | First Assault | Bytes in the file |
|---|---|---|---|
| Local file header | `0x04034B50` | `0x225588DD` | `DD 88 55 22` |
| Central directory entry | `0x02014B50` | `0x2A2CEB87` | `87 EB 2C 2A` |
| End of central directory | `0x06054B50` | `0x336699EE` | `EE 99 66 33` |

## Reading one

1. Search backwards from the end of the file for `EE 99 66 33`. It is the last 22 bytes when there is no comment.
2. Read the entry count and the central directory offset from it.
3. Walk the central directory. It holds the name, sizes, method and local header offset of every entry.
4. For an entry, go to its local header, read the **name length and extra length there**, and skip 30 + both. The data starts at that point.

### End of central directory, 22 bytes

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | signature |
| +0x04 | u16 × 2 | disk numbers, 0 |
| +0x08 | u16 | entries on this disk |
| +0x0A | u16 | entries in total |
| +0x0C | u32 | size of the central directory |
| +0x10 | u32 | offset of the central directory |
| +0x14 | u16 | comment length |

### Central directory entry, 46 bytes plus name, extra field and comment

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | signature |
| +0x04 | u16 × 2 | version made by (0), version needed (20) |
| +0x08 | u16 | flags, 0 |
| +0x0A | u16 | method: 0 stored, 8 deflate |
| +0x0C | u16 × 2 | DOS time and date |
| +0x10 | u32 | CRC-32 of the uncompressed data |
| +0x14 | u32 | compressed size |
| +0x18 | u32 | uncompressed size |
| +0x1C | u16 × 3 | name, extra and comment lengths |
| +0x22 | u16 × 2 | disk number, internal attributes |
| +0x26 | u32 | external attributes |
| +0x2A | u32 | offset of the local header |

### Local file header, 30 bytes plus name and extra field

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | signature |
| +0x04 | u16 × 5 | version (45), flags, method, time, date |
| +0x0E | u32 | CRC-32 |
| +0x12 | u32 × 2 | compressed and uncompressed size: **always `0xFFFFFFFF`** |
| +0x1A | u16 × 2 | name length, extra length (20) |

> **Do not take sizes from the local header.** `0xFFFFFFFF` normally means "see the ZIP64 extra field", and the field is there,
> but its sizes are zero. Only the central directory has the real ones.

### Names

Names use code page 949. Some archives separate folders with `\`, others with `/`, and letter case is not consistent between a
reference and the file it means. Convert `\` to `/` and compare in lower case.

## What each archive holds

Every one of the 12,554 entries in these seven archives is stored uncompressed, so a reader can map the archive into memory and use the data in place.

| Archive | Entries | Size | Contents |
|---|---|---|---|
| `model.dat` | 916 | 389 MB | Characters (`ActorGhost`, `Cyborg`), Tachikomas and drones (`NPC`, `Enemy`), menu objects: 244 `.nif`, 669 `.dds` |
| `weapon.dat` | 2,505 | 347 MB | Weapons in `1st` and `3rd` person versions, attachments below `Parts`: 601 `.nif`, 1,903 `.dds` |
| `world.dat` | 493 | 140 MB | Skies, the intro movie set, the MVP stage, animated world objects: 24 `.nif` |
| `worldEnv.dat` | 208 | 57 MB | Breakable props: 102 `.nif` |
| `map.dat` | 3,625 | 1,852 MB | Levels, see [Maps](maps.md): 104 `.nif`, 2,956 `.dds`, 179 `.tga` |
| `effect.dat` | 3,393 | 163 MB | [Effects](effects.md): 1,357 `.nif`, 206 `.kf`, 71 `.kfm`, 1,676 `.dds` |
| `ui.dat` | 1,414 | 1,317 MB | [Interface](ui.md): `.png`, `.gfx`/`.swf`, `.usm` [videos](cinematics.md#videos) |

`DB.dat` (91 `.tdb`), `StringTable.dat` (90 `.txt`) and `options.dat` (8 entries) use the same container and their file lists can be
read the same way. The entries themselves are encoded. The importer does not need them; [Game data](game-data.md#decoding-the-files) describes how to read them.

## Finding a texture

Models refer to textures by file name, usually without a folder. The importer looks

1. next to the model,
2. in the same archive, by file name, preferring the folder that shares the longest path with the model,
3. in the other archives, by file name.

If the exact name is missing, the same name with `.dds` and then `.tga` is tried, because many references give the wrong one of the two.

## Example

`core` needs only Python and NumPy. Put the add-on's folder itself on the path, because the add-on package imports `bpy`:

```python
import sys
sys.path.insert(0, "firstassault_importer")
from core.archive import GameData

game = GameData(r"C:\Program Files (x86)\Steam\steamapps\common\firstassault")
for name in game.names("model", ".nif")[:5]:
    print(name)
data = game.read("model/ActorGhost/Motoko/Motoko_New/Motoko_New_TPS.nif")  # memoryview, no copy
```

Reader: [`core/archive.py`](../firstassault_importer/core/archive.py)
