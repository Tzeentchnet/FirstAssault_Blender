# Models (`.nif`) and sequences (`.kf`)

First Assault is built on Gamebryo. Models are NIF files, and `.kf` files are the same container holding only animation.

| Version | Value in the file | Files |
|---|---|---|
| 30.2.0.3 | `0x1E020003` | 2,363 `.nif`, 206 `.kf` |
| 20.6.0.0 | `0x14060000` | 70 `.nif` |
| 20.5.0.0 | `0x14050000` | 1 `.nif` |
| 20.3.0.9 | `0x14030009` | 1 `.nif` |

All are little-endian with user version 0.

## File layout

A NIF is a list of typed **blocks** that refer to each other by index. −1 means "none".

| Type | Field |
|---|---|
| text | `Gamebryo File Format, Version ...` ending in `\n` |
| u32 | Version |
| u8 | Byte order, 1 = little-endian |
| u32 | User version |
| u32 | Number of blocks |
| u32, bytes | Metadata size and metadata. Version 30.0 and later only |
| u16, then strings | Block type names, each a `u32` length and its characters |
| u16 per block | Index into the type names. Ignore the top bit |
| u32 per block | Size in bytes |
| u32, u32, then strings | Number of strings, length of the longest, the strings |
| u32, then u32s | Groups |
| ... | The blocks, one after another |
| u32, then i32s | Root blocks |

Inside a block, a *string* is an `i32` index into the string table, a *reference* is an `i32` block index, and a *reference list* is a `u32`
count followed by references.

A type name can carry arguments behind `\x01` characters: `NiDataStream\x01<usage>\x01<access>`.

## Nodes

Each type starts with the fields of the type it derives from.

| Type | Fields |
|---|---|
| `NiObjectNET` | string name, reference list extra data, reference controller |
| `NiAVObject` | + `u16` flags (bit 0 = hidden), f32[3] translation, f32[9] rotation (row by row), f32 scale, reference list properties, reference collision |
| `NiNode` | + reference list children, reference list effects |
| `NiSwitchNode` | + `u16` flags, `i32` active child |
| `NiLODNode` | + reference to `NiRangeLODData` |
| `NiBillboardNode` | + `u16` mode, see below |
| `NiSortAdjustNode` | + `u32` mode |

A node's matrix is relative to its parent. Properties apply to everything below the node that has them, until a node further down
sets one of the same type.

**Levels of detail** come in two forms: `NiLODNode`, whose `NiRangeLODData` lists a near and far distance per child, or sibling nodes
named `L0`, `L1`, ... In both, the version for the nearest distance has the most detail.

**Billboards** turn what is below them to the camera. The front is the node's +Z axis and up is +Y. Gamebryo's modes are in the low
three bits of the field; bit 3 is set on every billboard in the game, and its meaning is unverified.

| Bits 0–2 | Turns | Nodes |
|---|---|---|
| 0 | Freely, to face the camera | 487 |
| 1 | Only about its own Y axis | 372 |
| 2 | Parallel to the picture, upright | 2 |
| 4 | To the camera's position, upright | 57 |

**Names.** Most meshes are called `Editable Poly`, the 3ds Max default. The parent node has the useful name.

**Sockets** are plain nodes that mark where something attaches:

| Node | Attaches |
|---|---|
| `Head_Attach` | Hair, goggles |
| `Weapon_R` | Weapon in the right hand |
| `wea_ba`, `wea_ma` | Barrel, magazine |
| `SC_DUMMY`, `ST_DUMMY` | Sight; silencer (this one is on the barrel) |
| `wea_bi`, `wea_gr`, `wea_la` | Bipod, grip, laser or extra sight |
| `Cabin`, `Cabin_Support_L/R`, `Leg_F_L`, `Leg_F_R`, `Leg_B_L`, `Leg_B_R`, `Lower_core`, `Hull`, `MainArm_L/R`, `SubArm` | Parts of the modular Tachikoma |

## Meshes

`NiMesh` follows `NiAVObject`:

| Type | Field |
|---|---|
| u32 *n*, string × *n*, i32 × *n* | Material names and their extra data |
| i32, u8 | Active material, "needs update" |
| u32 | Primitive type. 0 = triangle list, 1 = triangle strip (3 of 32,345 meshes) |
| u16, u8 | Number of submeshes, instancing |
| f32[4] | Bounding sphere |
| u32, then streams | Per stream: reference to a `NiDataStream`; `u8` per-instance; `u16` *s* and `u16` × *s* submesh regions; `u32` *c* and *c* × (string semantic, `u32` index) |
| reference list | Modifiers, such as skinning |

### NiDataStream

| Type | Field |
|---|---|
| u32 | Bytes of data |
| u32 | Cloning behaviour |
| u32, then u32 pairs | Regions: first element, number of elements |
| u32, then u32s | Component formats |
| bytes | The elements, interleaved |
| u8 | Streamable |

The *k*-th component of a stream has the *k*-th semantic the mesh lists for it. A component format packs three numbers:

| Bits | Meaning |
|---|---|
| 0–7 | Kind (below) |
| 8–15 | Bytes per value |
| 16–23 | Values per component |

| Kind | Type | Kind | Type |
|---|---|---|---|
| `01`–`04` | i8 | `19`–`1C` | i16, divided by 32767 |
| `05`–`08` | u8 | `1D`–`20` | u16, divided by 65535 |
| `09`–`0C` | i8, divided by 127 | `21`–`24`, `25`–`28` | i32, u32 |
| `0D`–`10` | u8, divided by 255 | `31`–`34` | f16 |
| `11`–`14`, `15`–`18` | i16, u16 | `35`–`38` | f32 |
| | | `3C` | colour as blue, green, red, alpha bytes |

So `0x00030437` is three `f32`, and `0x00010215` is one `u16` index.

### Semantics

| Name | Contents |
|---|---|
| `POSITION`, `NORMAL`, `TANGENT`, `BINORMAL` | Unskinned meshes |
| `POSITION_BP`, `NORMAL_BP`, ... | The same for skinned meshes, in the bind pose |
| `TEXCOORD` 0–3 | UV sets. V points down |
| `COLOR` | Vertex colour |
| `INDEX` | Triangle indices, counted from the start of the submesh's vertex region |
| `BLENDINDICES`, `BLENDWEIGHT` | Bones and weights. With three weights, the fourth is what is missing to 1 |
| `BONE_PALETTE` | Per submesh: translates `BLENDINDICES` to entries of the skin's bone list |

### NiSkinningMeshModifier

| Type | Field |
|---|---|
| u32 + u16s, twice | Submit points, complete points |
| u16 | Flags. Bit 1: bounding spheres follow |
| i32 | Skeleton root |
| f32[13] | Skeleton transform: rotation (9), translation (3), scale |
| u32, then i32s | Bones (node blocks) |
| f32[13] per bone | Transform from skin space to bone space |
| f32[4] per bone | Bounding spheres, if flagged |

A vertex in the current pose is `Σ weight × bone world matrix × bone transform × position`.

## Animation in a model

A controller hangs on a block's *controller* reference; further ones are chained by *next*.

`next (reference), u16 flags, f32 frequency, phase, start, stop, target (reference)`, and for most types a reference to an interpolator.

A `NiTransformInterpolator` is a pose — translation f32[3], quaternion f32[4] as **w, x, y, z**, scale — and a reference to `NiTransformData`.
A pose value of about −3.4 × 10³⁸ means "not set": keep the node's own value.

`NiTransformData` has rotation, translation and scale keys. Each group is a `u32` count and, if that is not 0, a `u32` type and the keys:

| Type | Key |
|---|---|
| 1 linear | time, value |
| 2 quadratic | time, value, incoming tangent, outgoing tangent, in value per key interval (Hermite). Rotations have no tangents |
| 3 TBC | time, value, tension, bias, continuity. Read, but interpolated linearly |
| 4 XYZ | Rotations only: three separate scalar groups, applied X, then Y, then Z |
| 5 step | time, value, held until the next key |

The importer uses transform controllers only. Alpha, visibility, UV, flip-book and colour controllers are parsed and ignored.

### Named sequences in a model

A model can name parts of its timeline in a `NiTextKeyExtraData` block: string name, `u32` count, then for each key `f32` time and string text.
A part begins with `start -name <name>`, with `-loop` if it repeats, and ends with `end`. The other options in the text belong to the exporter.

22 models have such a block, and 14 of them name more than one part:

| Model | Sequences, in seconds | Movement |
|---|---|---|
| The 12 loot boxes, `effect/Gacha_Box/GaCha_Box_bronze.nif` and so on | `idle` 0–1.37 (loop), `open` 1.40–3.00 | yes |
| `effect/screen/screen_linkable.nif` | `start` 0–0.50, `loop` 0.53–11.47 (loop), `end` 11.50–12.00 | Texture and opacity only, during `start` |
| `model/Objects/DM/bomb_1p.nif` | `start` 0–0.17, `loop` 0.20–1.27 (loop), `end` 1.30–1.37 | none: the file has no controllers |

Do not rely on the names of the loot boxes. The lid opens during `idle`, mostly between 1.0 and 1.4 seconds, and in `open` the box just stands open. The full timeline shows the
opening as a whole, so the importer keeps it and adds the sequences as extra actions.

The other eight are `effect/tachikoma/tachikoma_stun_cenlight.nif`, whose only part is called `EMPTY_SEQUENCE_AT_24f`, and seven files of the intro movie, each with the name of one scene, such as `Intro_SC003`.

## Sequences (`.kf`)

All 206 are in `effect.dat`, with one `NiSequenceData` each. A sequence is named after the model it belongs to, plus a suffix:
`<model>_<sequence>.kf`. If several models fit, the longest name is the right one: `GaCha_Box_bronze_effect_root_start.kf` belongs to `GaCha_Box_bronze_effect.nif`, not to
`GaCha_Box_bronze.nif`.

`NiSequenceData`: string name, reference list evaluators, reference text keys, f32 duration, `u32` cycle (0 = loop), f32 frequency,
string accumulation root, `u32` accumulation flags.

Every evaluator starts with five strings (**node name**, property type, controller type, controller id, interpolator id) and four
channel bytes, then its own data:

| Evaluator | Data |
|---|---|
| `NiConstTransformEvaluator` | A pose |
| `NiTransformEvaluator` | A pose and a reference to `NiTransformData` |
| `NiBSplineCompTransformEvaluator` | f32 start and end; references to `NiBSplineData` and `NiBSplineBasisData`; a pose; `u32` handles for translation, rotation, scale; f32 offset and half-range for each |

### Compressed B-splines

`NiBSplineBasisData` holds the number of control points *n*. `NiBSplineData` holds one `f32` array and one `i16` array for all curves.
A handle is the index of a curve's first value in the `i16` array; `0xFFFF` or `0xFFFFFFFF` means the channel is not animated.

```
control point = i16 / 32767 * half_range + offset
curve         = open uniform cubic B-spline over n control points, from start to end
```

Quaternions (w, x, y, z) are normalised after evaluation.

## Not read

- Particle systems (`NiPS...`). 88 effect files contain nothing else that is visible. Their blocks are described under [Effects](effects.md).
- Physics (`NiPhysX...`) and `NiCollisionData`.
- Lights, cameras and texture effects are parsed but not turned into Blender objects. Morph targets are ignored.

## Example

```python
import sys
sys.path.insert(0, "firstassault_importer")
from core.archive import GameData
from core.nif import MeshData, Nif

path = "weapon/AR_M4A1/3rd/M4A1_body_3rd.nif"
nif = Nif(GameData(r"C:\Program Files (x86)\Steam\steamapps\common\firstassault").read(path), path)
for mesh in nif.of_type("NiMesh"):
    data = MeshData(nif, mesh)
    print(mesh.name, mesh.materials, data.num_vertices, len(data.triangles), sorted(data.columns))
```

Reader: [`core/nif.py`](../firstassault_importer/core/nif.py), key evaluation: [`core/keys.py`](../firstassault_importer/core/keys.py)
