# Level data that is not imported

A level folder has more than the geometry, props and light described under [Maps](maps.md): navigation, spawns, sounds, cameras and light probes.
All files are in `map/FixedMap/<level>` in `map.dat`.

Positions are in centimetres, angles in radians unless noted. `version` is a `u32` that reads as a date, such as 20150513. Where a table says "each" with a size, that size
was checked against every file of that type.

| File | Levels | Contents | Understood |
|---|---|---|---|
| [`NaviMesh.nmf`, `DroneNaviMesh.nmf`](#navigation) | 13 | Navigation mesh | little |
| [`*.npf`, `*.tpn`, `RoadManager.lmf`](#navigation) | 13, 13, 1 | Path graphs | mostly |
| [`Navigation.ini`](#navigation) | 12 | Names of the meshes | yes |
| [`SpawnSystem.ssf`](#spawns) | 16 | Player spawns | partly |
| [`SpecialSpawn.spw`, `SpecialSpawnServer.spw`](#spawns) | 7 | Spawn groups | partly |
| [`SoundData.sdf`](#sound-sources-sounddatasdf) | 11 | Ambient sounds | mostly |
| [`WorldEffectFX.wff`](#effects-worldeffectfxwff) | 13 | Placed effects | partly |
| [`CameraEvent.cef`](#cameras-cameraeventcef) | 13 | Cameras | partly |
| [`NpcTurret.ntf`](#turrets-npcturretntf) | 3 | Fixed turrets | mostly |
| [`MapItems.mif`](#pick-ups-mapitemsmif) | 4 | Pick-ups of Ghost Assault | mostly |
| [`SpecialManeuver.smf`](#climbing-and-vaulting-specialmaneuversmf) | 16 | Windows and ledges | partly |
| [`AreaMaker.vmf`](#areas-areamakervmf) | 17 | Zones | partly |
| [`LightProbeCloud.lpf`](#light-probes-lightprobecloudlpf) | 19 | Light probes | yes |
| [`World.ini`, `World.ppf`](#worldini-and-worldppf) | 21 | Fog and image effects | sizes |
| [`UmbraFile.*`, `UmbraData.udf`, `UmbraToolInfo.uif`](#visibility) | 14 | Visibility | not needed |
| `BeastSettings.xml`, `BeastLight.blf` | 11, 6 | Settings of Autodesk Beast, which baked the lightmaps | text |
| `WorldObjFx.txt` | 2 | [Moving objects](cinematics.md#moving-objects-in-levels) | yes |

`tutorial.tag` in two levels is a 500 × 500 `.tga` with a wrong extension.

## Navigation

The `.npf` files belong to the navigation meshes, one node per triangle. The `.tpn` files are free graphs: `DroneNode`, `SpiderNode` (for the small Tachikoma) and `PathNode`. Both have the same layout:

| Type | Field |
|---|---|
| u32 | Highest number of nodes ever; equal to the next field in `.npf` |
| u32 | Nodes *n* |
| 20 bytes × *n* | u32 id, position f32 × 3, f32 unknown |
| u32 | Next free edge number |
| u32 | *n* again |
| *n* records | u32 id, position f32 × 3, u32 number of edges, then per edge 24 bytes: u32 id of the other node, u32, u32, f32 × 3 |
| rest | A further table, unknown |

This reads all 26 `.npf`, all 31 `.tpn` and `RoadManager.lmf` of RuinedTokyo, whose nodes are the route of the Tachikoma there.

`.nmf`: u32 version (20141028), then three counts. The third is the number of triangles and equals the nodes of the `.npf`. The records are not decoded.

`Navigation.ini` names the meshes and has a number for each kind of special link: `ELINK_NAVI_ROADMGR`, `SPIDERMINE`, `SYS_MELEE_A`, `SYS_MELEE_D`, `SYS_GUN`, `SUM_DRONE`, `SUM_LAUNCHER`, `SUM_GIANT`.
All of them are 0 in this build.

## Spawns

**`SpawnSystem.ssf`** has a fixed size: 19,348 bytes in version 20151029 and 10,172 in version 20150121. It holds arrays of fixed length for the teams and phases of each mode. An array is a count and entries
of 24 bytes: position f32 × 3, two unknown values, and the direction (yaw) f32.

**`SpecialSpawn.spw`** (version 20140325) has named groups of points, such as `GROUP_1`, `TDM_SPAWN` and `DEM_SPAWN`. **`SpecialSpawnServer.spw`** is u32 count, 4 bytes, and 660 bytes each, with points of 28 bytes.

## Sound sources: `SoundData.sdf`

u32 version (201302), u32 count, 92 bytes each:

| Offset | Type | Field |
|---|---|---|
| +0x00 | char[32] | Name |
| +0x20 | char[32] | FMOD event, see [Audio](audio.md#events) |
| +0x40 | f32 | Outer radius |
| +0x44 | f32 | Inner radius |
| +0x48 | f32 × 3 | Position |
| +0x54 | u32 × 2 | unknown |

## Effects: `WorldEffectFX.wff`

u32 version (20150519), u32 count, 728 bytes each: char[64] name of the `.nif`, at +0x40 its folder below `effect` (`map` or `tutorial`), at +0x248 the position f32 × 3. The rest is unknown.

There are only 18 records in all levels. Most name one file with the effects of the whole level, such as `effect/map/DM_downtown.nif`, placed at the origin. To add the effects to an imported
map, import that file on its own; its particles will be missing.

## Cameras: `CameraEvent.cef`

u32 count, 156 bytes each:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Left-over memory |
| +0x04 | u32 | Kind, 4 or 1 |
| +0x28 | u32 | Id |
| +0x30, +0x38 | f32 | Pitch, yaw |
| +0x3C | f32 × 3 | Position |

Then limits. The f32 at +0x74 is 10 for kind 1 and 15 or 20 for kind 4. There are 53 records in all levels.

## Turrets: `NpcTurret.ntf`

u32 version (201308), u32 count, 80 bytes each: u32 left-over memory, char[32] name, f32, at +0x28 position f32 × 3, rotation f32 × 3, then four limits of the angle in degrees.
Only Downtown, Headquarter and Ghost_Storage have the file.

## Pick-ups: `MapItems.mif`

50 records of 276 bytes, unused ones empty: u32 kind, char[] name, and at +0x108 the position f32 × 3.

| Kind | Name |
|---|---|
| 1 | `ExtraAmmo_01` |
| 4, 5 | `UnlockWeaponFIRST_01`, `UnlockWeapon_01` |
| 6, 7 | `SpiderMineFIRST_01`, `SpiderMine_01` |

Present in Headquarter, Port, PSS9 and Zioplant.

## Climbing and vaulting: `SpecialManeuver.smf`

u32 version (201212), u32 count *n*, then 628 bytes each, followed by a number of 92-byte records. A record has the corner points of the surface and points of Bézier curves for the
path of the player. `SmPreset.smp` in RuinedTokyo has ten named templates of 660 bytes.

## Areas: `AreaMaker.vmf`

u32 count, 2,320 bytes each, 136 bytes at the end: polygons with a team and a kind. They limit where a team may go. The file of Ghost_Storage is 832 bytes too short for its count.

## Light probes: `LightProbeCloud.lpf`

Text: the distance of the probes in metres, their number, then per probe a position and nine red-green-blue triples. The nine are spherical harmonics, the usual form of diffuse light from
all directions. The game lights characters and props with them. The importer uses the simpler `light.ini`.

## `World.ini` and `World.ppf`

The values are structures written with the Windows function `WritePrivateProfileStruct`: hexadecimal bytes, and a last byte that is the sum of the others. All 235 checksums are right.
`World.ppf` (1,409 bytes, version 20141121) is a binary copy of the same structures.

| Section or key | Bytes | |
|---|---|---|
| `FogInfo`, `HeightFogInfo` | 12, 32 | Fog, fog by height |
| `HdrInfo`, `HdrActorInfo` | 32, 4 | Exposure |
| `NewBloomInfo` | 8 | Bloom |
| `DofInfo` | 44 | Depth of field |
| `SunInfo` | 24 | Sun glare |
| `NEWToneInfo` | 208 | Tone mapping |
| `FxaaInfo` | 16 | Edge smoothing |
| `ColorCgInfo` | 1,025 | u8 on, then the path of the colour grading table |

The fields within them have not been worked out, except for `ColorCgInfo`.

## Visibility

`UmbraFile.scene` and `.tome` are files of the Umbra 3 library (they begin with `0xBEEFCAFE` and `0xD6000012`). `UmbraData.udf` connects its objects to meshes: u32 count, 44 bytes each, with a char[32] name at +0x08 and a u32 id.
`UmbraToolInfo.uif` has 56 bytes with bounds and settings.

## Example

List the ambient sounds of a level:

```python
import struct, sys
sys.path.insert(0, "firstassault_importer")
from core.archive import GameData

game = GameData(r"C:\Program Files (x86)\Steam\steamapps\common\firstassault")
data = bytes(game.read("map/FixedMap/Fix_Downtown/SoundData.sdf"))
version, count = struct.unpack_from("<2I", data)
for i in range(count):
    name, event, outer, inner, x, y, z = struct.unpack_from("<32s32s5f", data, 8 + 92 * i)
    print(event.split(b"\0")[0].decode("cp949"), round(outer), (round(x), round(y), round(z)))
```
