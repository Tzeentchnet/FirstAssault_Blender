# Documentation

| Page | What it covers |
|---|---|
| [Importer guide](importer.md) | Installing, every option, clips and held weapons, scripting, how the add-on is built, limits |
| [Archives](archives.md) | The `.dat` containers, and which one holds what |
| [Models](nif.md) | Gamebryo `.nif` models and `.kf` sequences: header, blocks, vertex streams, skinning, keyframes |
| [Materials](materials.md) | Texture naming, shader inputs, lightmaps, and how they map to Blender |
| [Character animation](animation.md) | NaturalMotion morpheme `.nmb`, `.qsa` and `.nsa` files |
| [Maps](maps.md) | Level folders, prop placement, light and sky files |

These pages cover what the importer does **not** read. They are for research and for building other tools.

| Page | What it covers |
|---|---|
| [State machines](state-machines.md) | How the game chooses and blends clips: states, requests, layers, control parameters, deaths and ragdolls |
| [Audio](audio.md) | FMOD sound banks, their encryption, events, voices, and how to extract recordings |
| [Effects](effects.md) | Particle systems block by block, and the tables that start effects |
| [Game data](game-data.md) | Decoding `DB.dat`, `StringTable.dat` and `options.dat`; the 91 tables with weapons, characters, skills, modes and missions; what the scripting looks like |
| [Level data](map-data.md) | Spawn points, navigation, sentries, cameras, sound sources, image effects |
| [Cinematics](cinematics.md) | Videos, the intro film's 3D scene, camera movements, menu scenes |
| [User interface](ui.md) | Scaleform Flash files, images, fonts |
| [Cut content](cut-content.md) | Weapons, levels, modes and recordings that are named but missing, and leftovers |

Two scripts in [`tools`](tools) go with them. They need Python 3 and NumPy, and read your own copy of the game:

| Script | What it does |
|---|---|
| [`decode_tables.py`](tools/decode_tables.py) | Writes all tables as `.tsv` and all texts as UTF-8. Takes about a minute |
| [`extract_sounds.py`](tools/extract_sounds.py) | Lists a sound bank or extracts recordings as `.wav` and `.mp3` |

## Which file is which

```
firstassault/Data/
  model.dat weapon.dat world.dat worldEnv.dat map.dat effect.dat    archives with .nif, .kf, .dds, .tga   (read)
  ui.dat                                                            archive with interface and videos      (searched for textures only)
  DB.dat StringTable.dat options.dat                                same container, encoded contents       (not read)
  anim/GIS_*_runtimeBinary/                                         loose .nmb, .qsa, .nsa                 (read)
  audio/                                                            loose .fsb, .fev                       (not read)
  shaders/                                                          loose files                            (not read)
```

## Conventions

These hold for every format below unless a page says otherwise.

- **Byte order** is little-endian.
- **Text** in archives and models is code page 949 (Korean).
- **Space** is right-handed with Z up, in centimetres. The importer multiplies positions by 0.01.
- **Type names** in the tables: `u8 u16 u32` unsigned, `i16 i32` signed, `f16 f32` floats, `x[n]` an array.
- **Offsets** written `+0x20` are in hexadecimal and count from the start of the structure being described.

## How far to trust this

The descriptions come from studying the files of the retail Steam build, not from official documentation.

- Container and block layouts are checked by the reader itself: a NIF block or a `.qsa` section that does not end exactly on its
  recorded size is an error. All 2,641 `.nif`/`.kf` files and all 2,741 clips named by the networks read without one.
- The *meaning* of a field is inferred from its values and from how the result looks. Where that was not enough, the page says **unknown**.
- The pages on what is not imported were checked with separate scripts: record sizes against file sizes, names against the archives, extracted sounds by their length. Each page says where a check is missing.
  The key for the encoded tables was recovered statistically, so a few characters in the last rows of the longest tables may be wrong.
- The names of some settings in networks, state machines, physics nodes and the character controller come from comparing the values with an unofficial tool for another game with the same middleware. They are marked **(T)**, and
  [State machines](state-machines.md#where-the-meanings-come-from) says how far to trust them.
- The game's program itself was not examined. It is packed and protected, and nothing here depends on it.
- Other builds of the game may differ.
