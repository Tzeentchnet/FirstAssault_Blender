# Maps

A level is a folder below `map/FixedMap` in `map.dat`. There are 17 playable or tutorial levels. The other four folders there
(`Lobby`, `SceneGacha`, `SceneTachikomaDetail`, `SceneWeaponDetail`) are menu backdrops without a `world_lmap.nif`. The street from the
intro movie is in `world.dat`, below `world/IntroMovie/model/map/map01`.

## Files in a level folder

| File | Contents | Imported |
|---|---|---|
| `world_lmap.nif` | The visible geometry, with lightmaps | yes |
| `world_colb.nif`, `world_colp.nif`, `world_colx.nif` | Collision geometry | with **Collision Meshes** |
| `world_s.nif` | Collision and sound volumes | with **Collision Meshes** |
| `environment.evf` | Breakable props | yes |
| `environmentevent.evf` | Holiday props: in this build always `break_kagamimochi.nif`, a New Year decoration | with **Seasonal Props** |
| `worldproperty.wpf` | World properties, in practice ladders | yes |
| `light.ini` | Light for characters | yes |
| `world.ini` | Fog, bloom, tone, colour grading | no |
| `*.dds`, `*.tga` | Textures and lightmaps | yes |
| `.nmf`, `.npf`, `.tpn` | Navigation meshes and paths | no |
| `.ssf`, `.spw`, `.ntf`, `.cef`, `.mif` | Spawn points, sentries, cameras, mission points | no |
| `.vmf`, `.smf` | Zones per team; windows and ledges to climb through | no |
| `.sdf`, `.wff`, `.ppf`, `.lpf` | Sound sources, placed effects, image effects, light probes | no |
| `.tome`, `.umb`, `.udf`, `.uif` | Visibility data of the Umbra middleware | no |

The files that are not imported are described under [Level data](map-data.md).

## Prop lists: `.evf` and `.wpf`

```
u32 count
.evf only:  count x { u32 id, u32 state }
count x record, 244 bytes each
```

The files end after the last record. The state is 1 for everything in `environment.evf` and 0 for everything in `environmentevent.evf`,
so it probably says whether the prop starts switched on. The importer places both kinds.

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | unknown, looks like left-over memory |
| +0x04 | char[32] | Model file name, ending in 0, for example `break_glass_C.nif` |
| +0x24 | u32 | Id |
| +0x28 | u32 | Kind: 3 = breakable prop, 1 = world property |
| +0x2C | f32 × 3 | Position in centimetres |
| +0x38 | f32 × 3 | Rotation in radians, XYZ order |
| +0x44 | 176 bytes | unknown |

The name has no folder. The model is usually in `worldEnv.dat`. `Ladder.nif` does not exist in any archive, so ladders become empties.

### Breakable models

A breakable prop holds all its states in one file, each below its own top-level node:

| Node name | State |
|---|---|
| starts with `ani_break` or `animated`, or contains `debris` | Breaking, with its animation |
| contains `crack` | Cracked |
| anything else | Intact |

## `light.ini`

```ini
[ACTOR]
use = 1
actor_ambient = 50.50.65
actor_diffuse = 244.245.249
actor_specular = 255.252.208
actor_dimmer = 1.2
```

Colours are `red.green.blue` from 0 to 255 and gamma-encoded. This is the directional light the game puts on characters; the level is lit by its
lightmaps. The file has no direction.

## The sky

The skies are images named `world/skydome/world_sky_<name>` for one dome model, `world_sky.nif`. The game takes the image from the column `skydome` of the table
[`levels`](game-data.md#levels). That table is encoded, so the importer has its own copy of the assignment in `SKIES` in [`core/world.py`](../firstassault_importer/core/world.py).

The headquarters, the tutorials and the shooting range use `black.dds`. The importer adds no dome for them.

`world.ini` contains a similar name that is **not** the sky. Most of its values are binary structures written as hexadecimal text. `ColorCgInfo` is one flag byte followed by the path of a
colour grading table on the developers' disk, such as `...\Art_Downtown_DEM\DM02_CG_....tga`. This code belongs to the level and differs from its sky in some cases:
Zioplant has DM03 but uses the sky DM02.

## The levels

| Level | Props | Holiday props | Ladders | Sky |
|---|---|---|---|---|
| Berutalube | 5 | 30 | | TTM02 |
| Downtown | 1 | 15 | 4 | DM02 |
| Ecenter | 10 | | | DM03 |
| Ghost_Storage | 5 | 16 | | TDM01 |
| Headquarter | 33 | 15 | | `black.dds` |
| Port | | 15 | | TDM02 |
| PSS9 | 11 | 15 | | DM01 |
| RuinedNight | 2 | 15 | | TDM05 |
| RuinedTokyo | 2 | 30 | | TTM11 |
| Shooting | | | | `black.dds` |
| Trainstation | 12 | 15 | | TDM06 |
| Tutorial, Tutorial3 | | | | `black.dds` |
| Tutorial2 | 1 | | | `black.dds` |
| Underground | 7 | 18 | | TTM01 |
| Urban | 17 | 15 | | TDM03 |
| Zioplant | 8 | 15 | | DM02 |

Reader: [`core/world.py`](../firstassault_importer/core/world.py)
