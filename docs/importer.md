# Importer guide

## Install

1. In Blender 5.2 or newer, open **Edit > Preferences > Get Extensions**, then the menu in the top right corner, **Install from Disk**.
2. Pick `dist/firstassault_importer-1.4.0.zip`.
3. The game folder is found through Steam. If it is not, set it in the add-on's preferences.

| Preference | |
|---|---|
| **Game Folder** | The folder that contains `Data` |
| **Textures: Pack in .blend** | Default. The original DDS or TGA bytes go from the archive into the .blend file; nothing is written to disk |
| **Textures: Extract to Folder** | The originals are written to **Texture Folder** and linked. Better for large maps, because Blender keeps only linked DDS files compressed in graphics memory |

With packed textures the console shows "DDS image falling back to uncompressed". That is this same limitation; the images are fine.

## The First Assault tab

Press **N** in the 3D viewport. Choose a category, pick an entry, press the button. The small arrow under the list opens a search box; every
word you type has to appear in the name or, for an animation, in one of its states. Options are in **Adjust Last Operation** after each import.

![The panel with an imported character](images/character.webp)

### Models

| Option | Default | |
|---|---|---|
| **Head Parts** | Hair | Characters: also add their hair, or hair and goggles |
| **Weapon Parts** | Barrel and Magazine | Weapons: none, the matching barrel and magazine, or also the silencer and other parts made for it |
| **Put in Selected Character's Hand** | on | Weapons: attach to the right hand of the selected character or first-person hands |
| **Nodes** | Automatic | *Armature* for skinned models and weapons, *Objects* otherwise. *Objects* keeps every node as an empty |
| **Breakable Props** | Intact | Which state of a breakable prop to import |
| **Merge UV Seams** | on | Joins vertices that were split only for texture coordinates. Hard edges stay split |
| **Built-in Animation** | on | Import animation stored in the model or in its `.kf` files |
| **Camera-Facing Cards** | on | Constrain flat cards, such as flames and glows, to the scene camera (below) |
| **Distant LODs** | off | Also import the low-detail versions |
| **Hidden Geometry** | off | Also import meshes the game hides, such as collision helpers |

The complete modular Tachikoma is `TACHIKOMAPARTS / Tachikoma_basebody` in **Tachikomas and Drones**: the other parts are added to it.

![An imported Tachikoma](images/vehicle.webp)

#### Named sequences

The 12 loot boxes (`Gacha_Box` in **Effect Meshes**) divide their animation into the sequences `idle` and `open`. After the import the whole animation is active, with markers
where each sequence starts and ends. Each sequence is also an action of its own, such as `GaCha_Box_bronze: open`. The names come from the game and are misleading: the box opens during `idle`.

A box consists of 16 animated objects, and the Action Editor changes the action of one at a time. To switch the whole box in one step, import it with **Nodes: Armature**, or
use the [script](#scripting) below. The same goes for effects with `.kf` sequences, except that these always use objects.

#### Camera-facing cards

Many effects are flat cards that the game keeps turned to the camera. The importer gives each one an empty (or a bone) with constraints
named `FA Face Camera`:

| In the game | Constraint |
|---|---|
| Turns freely | Damped Track |
| Turns about its own long axis, like a muzzle flame along the barrel | Locked Track |
| Matches the camera's rotation | Copy Rotation |
| Faces the camera and stays upright in the picture | Copy Rotation, then Damped Track. On a bone, Damped Track only |

They follow the camera that is the scene's active one at import. After adding or switching a camera, press **Aim at Active Camera** in the
**Camera-Facing Cards** panel, which appears once a scene has such cards. To place a card yourself, disable its constraints.

### Animations

1. Import a character.
2. Keep it selected and import a third-person weapon. It goes into the hand, and both stay selected.
3. Choose a clip for that weapon in **Animations** and press **Apply to Selected**.

![A character and weapon driven by one clip](images/animation.webp)

Clips are named after characters and weapons; Motoko's begin with `kusanagi`, and those with `base` name no particular character.
Bones are matched by name, so a clip works on any model with the same skeleton. Body and weapon share one action with a slot for each.

Below the list you see the [**states**](state-machines.md) in which the game plays the selected clip, such as `Live / Weapon / Reload`. The search box finds them too: `sprint_fire` lists
everything that plays while firing in a sprint, `kusanagi jump_up` Motoko's clips for jumping.

| Option | Default | |
|---|---|---|
| **Keep Model Proportions** | on | Use the model's bone lengths. Off, the lengths of the clip's skeleton are used, which can stretch a differently built character |
| **Root Motion** | on | Include movement of the character's origin |
| **Event Markers** | on | Mark footsteps, sounds and effects on the action (below) |
| **Range Used in Game** | on | 85 clips are longer than the part the game plays. The action's range is set to that part; the other keyframes are kept |
| **Set Scene Range** | on | Set the scene's frame range to the action's, and the frame rate to 30 |

Clips that loop in the game have **Cyclic Animation** turned on in their action.

#### Event markers

About a third of the clips say when something happens in them. The importer puts these events on the action as pose markers. To see them, open the **Action Editor**
and turn on **Marker > Show Pose Markers**.

| Marker | Meaning |
|---|---|
| `Footsteps` | A foot comes down |
| `Left start`, `Left end`, `Right start`, `Right end` | The time that foot stays on the ground, useful for foot locking. In a loop it can run past the last frame, so an *end* may come before its *start* |
| `weapon/…`, `foley/…` | The game plays this [sound](audio.md#events) |
| `Effect_…` | The game starts an [effect](effects.md) |

Markers sit on whole frames. The sounds and effects themselves are not imported.

| Network | For |
|---|---|
| `base_1st` | first-person hands (`CommonHand / 1stHand`) and first-person weapons |
| `base_3rd`, `female_3rd` | male and female characters with third-person weapons |
| `base_3rd_OutGame`, `female_3rd_OutGame` | menu poses for the same characters |
| `tachikoma`, `tachikoma_Upper` | Tachikoma body and legs; arms and turret (select the upper armature) |
| `tachikoma_1st`, `smalltachi`, `turret`, `DMD_DRONE`, `EMP` | the model of the same name |

Tachikoma clips come in pairs, such as `tachikoma_fire_loop` for body and legs and `tachikoma_fire_loop_upper` for the arms:

- The **modular Tachikoma** has an armature for each half, so apply each clip to its own. You can also mix pairs, for example walking legs with firing arms.
- **`Tachikoma_G`** and **`Tachikoma_K`** have one armature for everything. Apply either clip of a pair, and the importer adds the other. Both go into one action, named
  after the clip for the legs.

### Ragdoll

The game has two ragdolls, one for men and one for women: 17 capsules and the [joints](animation.md#joints) between them. The importer builds the matching one
from Blender's rigid bodies, so that a character can go limp in the middle of a clip.

1. Select a third-person character that has a clip or a pose.
2. Go to the frame at which it should go limp, and press **Go Limp at Frame** in the **Ragdoll** panel.
3. Play from the first frame. A simulation cannot start in the middle.

The character follows its clip up to that frame and then falls with the speed it had. The weapon stays in its hand.

To let a character die much as in the game, apply a clip with `death` in its name and release the character at the last frame. This is where the [ragdoll takes over](state-machines.md#from-the-death-clip-to-the-ragdoll).
Clips that end in `_Key` are the versions for a death without a ragdoll.

| Option | Default | |
|---|---|---|
| **Release Frame** | the current frame | The last frame that follows the clip. The earliest is the fourth after the start of the simulation, so frame 5 if that starts at 1 |
| **Length** | 150 | Frames after the release. The scene's range is extended if it is shorter |
| **Weight** | 70 kg | Of the whole character. The parts get their share by volume |
| **Joint Stiffness** | 2% | How strongly the joints pull back to the middle of their range. The game probably uses 2% for a fallen body, and 100% while it still follows a death clip. 0% turns springs and damping off, for a completely loose body |
| **Floor** | on | A floor at the height of the character's origin. Renders do not show it |

To let a character fall on a map or on stairs, turn **Floor** off and give those meshes a rigid body of the type *Passive* with the shape *Mesh*.

**Remove Ragdoll** deletes everything and gives the character its clip back. The scene keeps its longer range. Applying another clip removes the ragdoll too.

To turn the fall into ordinary keyframes, select all bones in Pose Mode and use **Pose > Animation > Bake Action** with **Visual Keying** and **Clear Constraints** on and
**Overwrite Current Action** off. Then press **Remove Ragdoll**; the baked action stays.

### Maps

![An imported map](images/map.webp)

| Option | Default | |
|---|---|---|
| **Props** | on | Place breakable props and ladders |
| **Seasonal Props** | off | Also place the holiday objects |
| **Breakable Props** | Intact | Intact, cracked or debris |
| **Sky** | Automatic | The sky the game uses for the level; you can pick any of the others, or none |
| **Character Light** | on | A sun with the colour the game uses on characters. The level casts no shadow from it |
| **Collision Meshes** | off | Import collision and sound volumes as hidden wireframes |
| **Merge UV Seams** | on | As for models |
| **Set View Transform to Standard** | on | Show the textures as they were painted, instead of through AgX |

The level becomes one collection with others inside for geometry, props and sky. Props are instances: each model is imported
once, into a *prop library* collection that is excluded from the view layer.

**Map Lighting** below the browser fades the whole level between the game's lightmaps (1) and Blender's lights (0). Use something in between to have your
own lights and shadows on top of the baked look.

### Loose files

**File > Import > First Assault (.nif/.kf)**, or drop the files into the viewport. Textures are looked up beside the file, then in the game.

To apply a `.kf`, import its model with **Nodes: Objects**, keep it selected, then import the `.kf`. Effects imported from the game's archives get their
sequences by themselves: the last one by name (usually `..._start`) is active, and the others are kept as actions.

## Scripting

Every option above is an operator property. Paths are archive paths and ignore case.

```python
import bpy
imp = bpy.ops.import_scene

imp.firstassault_asset(path="model/ActorGhost/Motoko/Motoko_New/Motoko_New_TPS.nif", head_parts="HAIR")
imp.firstassault_asset(path="weapon/AR_M4A1/3rd/M4A1_body_3rd.nif", parts="MATCHING")   # goes into the selected hand
imp.firstassault_animation(network="GIS_female_3rd.nmb", file="<clip file>.qsa", root_motion=False)
imp.firstassault_map(folder="map/FixedMap/Fix_Downtown", event_props=True, sky="AUTO")
imp.firstassault_nif(filepath=r"D:\loose\model.nif", structure="OBJECTS")
```

| Operator | Properties |
|---|---|
| `firstassault_asset` | `path`, `head_parts` (`NONE`, `HAIR`, `ALL`), `parts` (`NONE`, `MATCHING`, `ALL`), `hold`, and the model options |
| `firstassault_nif` | `filepath`, or `directory` and `files`, and the model options |
| model options | `structure` (`AUTO`, `ARMATURE`, `OBJECTS`), `prop_state` (`INTACT`, `CRACKED`, `BROKEN`, `ALL`), `weld`, `animation`, `billboards`, `lods`, `hidden` |
| `firstassault_animation` | `network`, `file`, `keep_proportions`, `root_motion`, `markers`, `game_range`, `set_range` |
| `bpy.ops.firstassault.aim_cards` | none. Points the camera-facing cards of the scene at its active camera |
| `bpy.ops.firstassault.add_ragdoll` | `frame`, `length`, `mass`, `stiffness` (in percent), `floor`. For the selected character |
| `bpy.ops.firstassault.remove_ragdoll` | none. For the selected character |
| `firstassault_map` | `folder`, `props`, `event_props`, `prop_state`, `collision`, `sky` (`AUTO`, `NONE` or an archive path), `light`, `weld`, `display` |

Clip files have generated names. This prints them with the readable ones:

```python
from bl_ext.user_default.firstassault_importer import catalog, operators
for label, ident in catalog.entries(operators.game_data(bpy.context), "ANIM"):
    if "kusanagi_m4a1" in label.lower():
        print(label, "->", ident.rsplit("|", 1)[1])
```

This switches everything that has a part in an action to it, for example a loot box or an effect:

```python
action = bpy.data.actions["GaCha_Box_bronze: idle"]
for ob in bpy.context.scene.objects:
    if ob.animation_data and ob.animation_data.last_slot_identifier in action.slots:
        ob.animation_data.action = action
```

Imported data carries custom properties you can use in scripts:

| Property | On | |
|---|---|---|
| `fa_source` | objects | Archive path of the model |
| `fa_node` | bones, empties | Original node name. Blender may have to rename duplicates |
| `fa_shader` | materials | Name of the game shader |
| `fa_path` | images | Archive path |
| `fa_prop_id` | placed props | Id from the prop list |
| `fa_clip` | actions | Clip name. Two names, separated by a comma, if the action holds both halves of a Tachikoma |
| `fa_states` | actions | States in which the game plays the clip, separated by commas |

Event markers are ordinary pose markers. For example, to list the sounds of the active object's clip:

```python
for marker in bpy.context.object.animation_data.action.pose_markers:
    if "/" in marker.name:
        print(marker.frame, marker.name)
```

## How it works

```
.dat ──archive──> bytes ──nif──> blocks, vertex arrays ──builder──> meshes, armatures, objects
                    │                    └──materials──> node trees <──textures── DDS/TGA bytes
                    └──world──> props, light, sky ──importer──> collections and instances
.nmb .qsa .nsa ──morpheme──> skeleton and matrices per frame ──animation──> actions
                    └──> capsules and joints ──ragdoll──> rigid bodies and constraints
```

| Module | Task |
|---|---|
| [`core/`](../firstassault_importer/core) | Format readers. They need Python and NumPy, not Blender |
| [`builder.py`](../firstassault_importer/builder.py) | One NIF to meshes, bones and objects |
| [`materials.py`](../firstassault_importer/materials.py), [`textures.py`](../firstassault_importer/textures.py) | Node trees and images |
| [`animation.py`](../firstassault_importer/animation.py) | Clips, `.kf` files and built-in animation to actions |
| [`ragdoll.py`](../firstassault_importer/ragdoll.py) | The game's ragdoll to rigid bodies |
| [`importer.py`](../firstassault_importer/importer.py) | What belongs together: hair, weapon parts, Tachikoma parts, maps |
| [`operators.py`](../firstassault_importer/operators.py), [`ui.py`](../firstassault_importer/ui.py), [`catalog.py`](../firstassault_importer/catalog.py), [`prefs.py`](../firstassault_importer/prefs.py) | Operators, panel, asset lists, preferences |

### Decisions worth knowing

- **Speed.** Archives are memory-mapped, vertex streams are NumPy views on them, and Blender is filled with `foreach_set`. Animation is decoded for all frames and
  channels at once.
- **Scale.** Centimetres become metres in the data itself, so objects keep a scale of 1.
- **Bones.** 3ds Max bones point along X, Blender's along Y. Bones are turned by 90° and animation is converted to match. The rest pose is the
  pose of the nodes in the file, not the bind pose in the skin.
- **Duplicate triangles.** A few game meshes list a triangle twice, which Blender considers invalid. One is dropped.
- **Held weapons.** The weapon is parented to the `Weapon_R` bone. Its bones follow the clip relative to the hand of the first body that has it.
- **Upper-body clips.** Skeletons that sit on a socket in the game, such as the Tachikoma's arms, start at the model's own height.
- **Two skeletons, one armature.** In `Tachikoma_G` and `Tachikoma_K` the arms hang directly on the body, without the turret joints of the modular one. No clip moves
  those joints, so nothing is lost. The other half of a pair is found by its name. The two `_move` turns have no partner of that name and take the one that plays in the same state.
- **Bone lengths and poses.** Some clips also move bones within their parent: the body of a Tachikoma sinks between its legs, collarbones swing around the spine.
  A clip can hold such a position without changing it, which looks like a different bone length. On characters, the direction therefore comes from the
  clip and the length from the model. An offset more than 10% longer or shorter belongs to a clip made for another build and is not used. On machines, a bone that moves within its
  parent in any clip of the network follows the clip in all of them.
- **Height.** With *Keep Model Proportions*, the movement of the root is scaled by the height of the hips in the model and in the clip's skeleton. The height
  of the root bone will not do: in the skeletons of the M249 it is 10 cm below the hips.
- **Ragdoll joints.** The game counts the limits of a joint from a pose of its own, Blender from the pose in which the simulation starts. The capsules therefore spend the first
  two frames in the game's pose and then join the clip. The character itself does not show this. Blender also counts the angles backwards.
- **Ragdoll springs.** The game's [numbers](animation.md#joints) seem to be angular accelerations, while Blender's springs take torques. Each one is therefore multiplied by the moment of
  inertia of the body part around its joint. The springs are constraints of their own, next to those with the limits.
- **Ragdoll and clip.** The capsules follow keyframes until the release, then the simulation takes over. From there on, constraints named `FA Ragdoll` make the bones follow the
  capsules. This happens in a copy of the clip that stands still after the release, so the clip itself does not change.

### Blender 5.2 features used

- `Image.pack(data=...)` to create images from the archive's DDS and TGA bytes
- Custom normals stored as a plain vector attribute, for static meshes
- Layered actions with a slot per object
- Light linking, so the character light passes through the level
- A file handler for drag and drop, and the extension package format

## Limits

- Particle systems, and animated UVs, opacity, visibility and flip-book textures are not imported. [Effects](effects.md) describes the particle systems. An effect that starts invisible and fades in is imported at its strongest opacity. 201 of the 1,357 effect files give no mesh: 88 are particles only, most others are camera movements.
- Camera-facing cards follow the scene camera, not the viewport. On breakable props placed in a map they keep a fixed orientation, because instances share one rotation.
- Game shaders are translated, not reproduced. Cube-map reflections are approximated with Metallic.
- The direction of the character light is not in the game data. The sun's angle is a guess.
- Levels with a black sky in the game are imported without one; pick another under **Sky**. See [the levels](maps.md#the-levels).
- Ladders have no model in the archives and are placed as empties.
- Some weapons have no muzzle socket. Their silencer is left out, with a warning.
- Clips of the `mon` network belong to creatures that are [not in the archives](cut-content.md#battle-wave).
- The ragdoll has the capsules, joints and limits of the game. **Joint Stiffness** is an approximation: it uses the [most likely reading](animation.md#joints) of the game's numbers, which is unconfirmed, and
  assumes that the joints pull to the middle of their range.
- Clips can bend joints further than the ragdoll allows, above all when crouching. Such joints snap back within a few frames of the release.
- Hands, feet and weapons have no capsules. They keep their pose and can sink into the floor. A magazine that is out of the gun at the release stays in the air beside it.
- If you remove Blender's Rigid Body World while a scene has a ragdoll or other constraints between rigid bodies, Blender 5.2 can crash later. Press **Remove Ragdoll** first.
- There is no exporter.

## Build

```
blender -b --factory-startup --command extension build --source-dir firstassault_importer --output-dir dist
```

The package metadata is in [`blender_manifest.toml`](../firstassault_importer/blender_manifest.toml).
