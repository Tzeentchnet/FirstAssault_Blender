# Effects and particles

The importer reads effect *meshes* and their transform animation. This page covers what it leaves out: particle systems, animated materials, and the
tables that decide when an effect plays.

`effect.dat` holds 1,357 `.nif`, 206 `.kf`, 71 `.kfm`, 76 `.ifl` and 1,676 `.dds`.

| Folder below `effect/` | Contents |
|---|---|
| `muzzle`, `weapon`, `missile` | Muzzle flashes, cartridges, rockets |
| `camera`, `outgame_camera` | [Camera movements](cinematics.md#camera-movements), no visible geometry |
| `screen`, `kfm` | Full-screen effects |
| `ui`, `ui/<language>` | Kill and score animations; the ten language folders have the same 37 files |
| `cyberbrain`, `character`, `tachikoma`, `ai` | Skills, characters, vehicles |
| `map`, `ghost_mode`, `tutorial` | Level and mode objects |
| `gacha_box` | Loot box openings |

## From a game event to a file

Three steps, all in [tables](game-data.md):

```
tag "EFFECT_blood_C"  ->  effectdata.tdb  ->  ids per quality level  ->  effectresource.tdb  ->  effect.dat
```

**`effectdata`** (474 rows) has a `tag`, which the code and other tables use, and for each quality `Low_`, `Normal_`, `High_` five resource ids (0 = none).

| Column | Meaning |
|---|---|
| `Low_1` … `High_5` | Ids in `effectresource`. For 53 effects the lowest and the highest setting differ |
| `bRandomPlay`, `GrupID` | Random choice among rows of a group; 211 rows |
| `fPosX` …, `fDirX` …, `fScale` | Offset, direction, scale |
| `bLoop`, `iLoopCnt`, `fDelayTime`, `Cycletype` | Timing. `Cycletype` is 2 in 380 rows and 0 in 94, meaning unknown |

**`effectresource`** (401 rows) names the file (`pathfolder` + `name`), how many copies to load in advance (`precache`), a drawing `Layer`, and the probability per
quality level. `type` is 0 for a `.nif`, 2 for a `.kfm`, and 1 for impacts and third-person cartridges, which probably marks a cheaper way of drawing many copies.

Other tables name files directly:

| Table | Rows | For |
|---|---|---|
| `screeneffect` | 35 | Full-screen effects: `eAttacked`, `edie`, `eOpticalCamo`, `grenade_flashbang`, `eSniper_zoom` ... |
| `screenui_fx` | 115 | Kill and score animations: `eScore_Dblkill` ... |
| `cameraeffect` | 136 | Camera movements: `CAMERA_SPRINT_ACCEL` ... |
| `material` | 44 | Impact effect per surface |
| `muzzlelight` | 7 | Light of a shot: colours, attenuation, duration |
| `connectionline` | 10 | Lines between linked players |
| `solid` | 64 | Coloured silhouettes: allies, scanned enemies, menu selection |

Weapons name their tags in `weapons.tdb`: `muzzleflashID_1rd`, `_3rd`, `_Zm` (zoomed), `cartridgeID_1rd`, `_3rd`, `bulletimage`, `bullettrailimage`.

723 effect models are named by none of the four main tables. 370 of them are the language copies; most of the rest is loaded by the program or by map files.

## `.kfm`: effects with several sequences

A Gamebryo KFM (version 30.2.0.3) joins a model and its `.kf` files. It holds the model's path, the name of the root node, the sequences with number, `.kf` path and name, usually
`start`, `loop` and `end`, and the transitions between them. `.ifl` files are text: a texture name and a number of frames per line.

## Particle systems

There are 247 systems in 149 files of `effect.dat`. `worldEnv.dat` has one more pair, with meshes as particles.
All of these blocks end exactly where the descriptions below say, except the two marked *partly*.

```
NiPSParticleSystem
  +- emitter                NiPSMeshEmitter 231, NiPSBoxEmitter 15, NiPSSphereEmitter 1
  +- NiPSSimulator
  |    +- NiPSSimulatorGeneralStep     size, colour and rotation over the lifetime
  |    +- NiPSSimulatorForcesStep      NiPSGravityForce 110, NiPSDragForce 57
  |    +- NiPSSimulatorCollidersStep   NiPSPlanarCollider 6 (partly)
  |    +- NiPSSimulatorFinalStep       no fields
  +- NiPSAlignedQuadGenerator 221 or NiPSFacingQuadGenerator 26 (partly)
NiPSEmitParticlesCtlr       when to emit
NiPSForceActiveCtlr 57      switches a force on and off
```

Every system has exactly one emitter and no spawner.

### `NiPSParticleSystem`

Starts like a [`NiMesh`](nif.md). Then:

| Type | Field |
|---|---|
| ref | Simulator |
| ref | Bound updater |
| u32, ref[n] | Emitters |
| u32, ref[n] | Spawners |
| ref | Spawner for dying particles |
| u32 | Maximum number of particles, up to 6,000 |
| u8 × 4 | Has colours, rotations, rotation axes, animated textures |
| u8 | World space: particles stay behind when the emitter moves; 226 of 247 |
| u32, f32 × 3 | Direction the quads face: method and fixed vector. 16 = camera, in 245 systems; 2 in the others |
| u32, f32 × 3 | Up direction: method and vector. 16 in 191 systems, 9 in 51, 2 in 5 |
| ref | Spawner for living particles |
| u8, ... | Keys of the spawn rate, then one more u8 |

### `NiPSSimulatorGeneralStep`

| Type | Field |
|---|---|
| u8, (f32 time, f32 size)[n], u32 | Size keys and loop mode. Never used in this game |
| u8, (u8 × 4 RGBA, f32 time)[n], u32 | Colour keys and loop mode; 105 systems |
| u8, (f32 time, f32 × 4)[n], u32 | Rotation keys and loop mode |
| f32, f32 | Grow time, shrink time; 28 systems grow |
| u16, u16 | Generations that grow and shrink |

The loop mode is always 2: key times run from 0 at birth to 1 at death.

### Emitters

All begin with a name and 18 `f32`, most of them a value and its random variation:

| f32 | Field | | f32 | Field |
|---|---|---|---|---|
| 0, 1 | Speed, variation | | 9, 10 | Lifetime in seconds, variation |
| 2 | Share of particles sent the opposite way | | 11, 12 | Start rotation, variation |
| 3, 4 | Declination from the Z axis, variation | | 13, 14 | Rotation speed, variation |
| 5, 6 | Angle around it, variation | | 15–17 | Rotation axis |
| 7, 8 | Size, variation | | | |

Then `u8` random direction of rotation and `u8` random axis. Angles are in radians.

| Emitter | Further fields |
|---|---|
| Mesh | `u32` count and refs of the source meshes, ref of an object, `u32` where on the mesh, `u32` how the direction is chosen. The pairs are 3/0 (137 systems), 1/0 (45), 0/0 (43), 4/0 (6) |
| Box | ref of an object, `f32` × 3 size |
| Sphere | ref of an object, `f32` radius |

### Forces

| Force | Fields after name, type and `u8` active |
|---|---|
| Gravity | axis `f32` × 3, decay, strength, `u32` kind (plane or point), turbulence, turbulence scale, ref of an object |
| Drag | axis `f32` × 3, strength from 0 to 1, range, falloff, ref of an object |

### Rebuilding one in Blender

The textures follow the usual [material](materials.md) rules. For the motion, a Geometry Nodes simulation or a particle system with
the emitter's speed, declination, lifetime and size gets close. `NiPSEmitParticlesCtlr` has an interpolator for the rate and one that switches emission on and off;
both use the same key blocks as [transform animation](nif.md).
Soft particles use the shaders `SoftParticlesMaterial` (36 systems) and `SoftParticlesExMaterial` (29), which fade where a quad meets the scene.

## Animated materials

Not imported. In `effect.dat`:

| Block | Number | Animates |
|---|---|---|
| `NiAlphaController` | 4,765 | Opacity |
| `NiTextureTransformController` | 2,366 | UV offset, scale and rotation |
| `NiVisController` | 246 | Visibility |
| `NiFlipController` | 143 | Flip-book textures |

## Shaders and image effects

`Data/shaders` has compiled Direct3D 9 shaders, no source:

- `FX/*.fxo`: image effects such as `PostEffects`, `PostHdrScene`, `ScreenBlur`, `Solid` (silhouettes) and `underwater`;
- `data/generated/*_DX9.cache`: vertex and pixel shaders for each material: `SkinMaterial`, `DistortionMaterial`, `OutLineAlphaMaterial`, `ReflectionNoiseMaterial`, `ScopeMaterial`, `WeaponMaterialArmLauncher` ...

The Direct3D compiler `fxc.exe` was shipped with them. It can turn a shader back into assembly (`fxc /dumpbin`); that was not tried here. The strength of bloom, fog and
colour grading per level is in [`world.ini`](map-data.md#worldini-and-worldppf).
