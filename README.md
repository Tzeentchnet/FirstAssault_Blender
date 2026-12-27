# First Assault Importer for Blender 5.2

> [!NOTE]
> **How to get the game:** it is no longer listed in the Steam store, but Steam can still install it. With Steam installed, do one of these:
>
> - Send this address in a Steam chat, then click it:
>   ```
>   steam://install/369200
>   ```
> - Or enter this in a Windows console (Command Prompt or PowerShell):
>   ```
>   start steam://install/369200
>   ```

![Motoko firing beside a Tachikoma on the Urban map, rendered in Blender](docs/images/hero.jpg)

Imports characters, weapons, Tachikomas, props, effect meshes, animations and complete maps from
*Ghost in the Shell: Stand Alone Complex – First Assault Online* straight from the installed game's archives.
Nothing has to be extracted first. You need your own copy of the game.

| | |
|---|---|
| ![Character import](docs/images/character.webp)<br>**Characters** with armature, weights and materials | ![Animation import](docs/images/animation.webp)<br>**Animations** that move the body and the weapon it holds |
| ![Vehicle import](docs/images/vehicle.webp)<br>**Tachikomas** and drones, rigged | ![Map import](docs/images/map.webp)<br>**Maps** with lightmaps, props and sky |

**Documentation:** [importer guide](docs/importer.md) · [archives](docs/archives.md) · [models](docs/nif.md) · [materials](docs/materials.md) · [character animation](docs/animation.md) · [maps](docs/maps.md)

**What the add-on does not import** is documented too, for research: [state machines](docs/state-machines.md) · [audio](docs/audio.md) · [effects](docs/effects.md) · [game data and scripting](docs/game-data.md) · [level data](docs/map-data.md) · [cinematics](docs/cinematics.md) · [user interface](docs/ui.md) · [cut content](docs/cut-content.md)

## Install

1. In Blender 5.2 or newer, open **Edit > Preferences > Get Extensions**, then the menu in the top right corner, **Install from Disk**.
2. Pick `dist/firstassault_importer-1.4.0.zip`.
3. The game folder is found through Steam. If it is not, set it in the add-on's preferences.

## Use

Press **N** in the 3D viewport and open the **First Assault** tab.

| Category | What you get |
|---|---|
| Characters, Tachikomas and Drones | Armature, skin weights, materials, hair; the modular Tachikoma is assembled from its parts |
| Weapons | Body with its barrel and magazine. With a character or the first-person hands selected, it goes into the right hand |
| Animations | Select an armature, pick a clip, **Apply to Selected**. A held weapon is animated by the same action. Footsteps, sounds and effects become [markers](docs/importer.md#event-markers) |
| Maps | Geometry, lightmaps, placed props, sky, character light |
| Props, Weapon Parts, Cinematics, Effect Meshes | Meshes with the animation stored for them |

Import options are in the **Adjust Last Operation** panel after each import; the [importer guide](docs/importer.md) explains each one.
The filter arrow under the list opens a search box. Animations can also be found by the state that plays them, such as `reload` or `sprint_fire`.

**Ragdoll** (same tab) lets the selected third-person character go limp at the current frame. It uses the capsules and joints of the game's own ragdoll as Blender rigid bodies;
see the [guide](docs/importer.md#ragdoll).

**Map Lighting** (same tab) blends between the game's lightmaps (1) and Blender's own lights (0).

Flames, glows and other flat cards are constrained to face the scene camera, as in the game.
If you switch cameras, press **Aim at Active Camera** in the same tab.

Loose files: **File > Import > First Assault (.nif/.kf)**, or drop them into the viewport.
To apply a `.kf`, import its model with **Nodes: Objects**, keep it selected, then import the `.kf`.

### Animations

![Twelve of Motoko's clips, five frames each: idle, walk, run, sprint, crouch walk, reload, climb, land, death and lobby pose with the M4A1, attack and death with the axe](docs/images/motoko_preview.webp)

Twelve of Motoko's clips, five frames each.

![Twelve clips of the modular Tachikoma, five frames each: idle, walk, run, turn left, jump landing, fire, grenade, damage, stunned, destroyed, dance and lobby idle; below them the small Tachikoma running and being destroyed](docs/images/tachikoma_preview.webp)

Twelve clips of the modular Tachikoma and two of the small one.

The game has 2,741 clips, grouped into networks. The main ones:

| Network | For |
|---|---|
| `base_1st` | first-person hands (`CommonHand / 1stHand`) and first-person weapons |
| `base_3rd`, `female_3rd` | male and female characters with third-person weapons |
| `tachikoma`, `tachikoma_Upper` | Tachikoma body and legs; arms and turret (select the upper armature; `Tachikoma_G` and `_K` have only one and get both) |
| `tachikoma_1st`, `smalltachi`, `turret`, `DMD_DRONE`, `EMP` | the model of the same name |

## Scripting

```python
import bpy
imp = bpy.ops.import_scene
imp.firstassault_asset(path="model/ActorGhost/Motoko/Motoko_New/Motoko_New_TPS.nif")
imp.firstassault_asset(path="weapon/AR_M4A1/3rd/M4A1_body_3rd.nif")      # goes into the selected character's hand
imp.firstassault_animation(network="GIS_female_3rd.nmb", file="<clip file>.qsa")
imp.firstassault_map(folder="map/FixedMap/Fix_Downtown", event_props=True)
```

All properties, and how to look up clip files, are in the [importer guide](docs/importer.md#scripting).

## Textures

By default the original DDS/TGA bytes go straight from the archive into the .blend file.
For large maps you can switch **Textures** to **Extract to Folder** in the preferences: Blender 5.2 can keep linked DDS files
compressed on the GPU, but not packed ones. With packed textures the console shows
"DDS image falling back to uncompressed"; that is only this limitation, the images are fine.

## Limits

- Particle systems, and animated UVs, opacity, visibility and flip-book textures are not imported. An effect that starts invisible and fades in is imported at its strongest opacity. 201 of the 1,357 effect files give no mesh: 88 are particles only, most others are camera movements.
- Camera-facing cards follow the scene camera, not the viewport. On breakable props placed in a map they keep a fixed orientation, because instances share one rotation.
- Game shaders are translated to the Principled BSDF. Cube-map reflections are approximated.
- The direction of the character light is not in the game data, so the sun's angle is a guess. The level casts no shadow from it, so characters are lit indoors too.
- The headquarters, the tutorials and the shooting range have a black sky in the game and are imported without one. You can pick another under **Sky**.
- Ladders have no model in the archives and are placed as empties.
- Some weapons have no muzzle socket. Their silencer is left out, with a warning.
- Clips of the `mon` network belong to creatures that are not in the archives.
- The stiffness of the ragdoll's joints is an approximation, because the game's springs and damping are only probably decoded.

## Layout

`firstassault_importer/core` has no Blender dependency (only NumPy). The formats are described in [docs](docs/README.md):
`archive` (.dat), `nif` (Gamebryo 30.2), `keys` (keyframes and B-splines), `morpheme` (.nmb/.qsa/.nsa), `world` (.evf/.wpf/.ini).
The other modules build Blender data from it.

Build the package with:

```
blender -b --factory-startup --command extension build --source-dir firstassault_importer --output-dir dist
```

*Ghost in the Shell* and the game assets shown here belong to their respective owners. This project is not affiliated with them.
