# Cinematics, cameras and videos

The importer lists the models of the cutscenes under **Cinematics** and imports them with their animation. It does not import cameras, timing or sound. This page says where those are.

| What | Where |
|---|---|
| Intro cutscene, played in the engine | `world/IntroMovie/MovieMaker.txt` in `world.dat` |
| Victory pose after a match (MVP) | `world/MVP/*.ini` in `world.dat` |
| Camera shakes and close-combat cameras | `effect/camera/*.nif` in `effect.dat` |
| Menu cameras | `effect/outgame_camera/**/*.nif` in `effect.dat` |
| Trains and helicopters in levels | `WorldObjFx.txt` in the level folder |
| Shooting range | `world/TutorialStep.txt`, `world/*.tsd` in `world.dat` |
| Videos | `.usm` in `ui.dat` |

The text files use code page 949 and `//` for comments.

## The intro cutscene

`MovieMaker.txt` is a list of commands in square brackets. The scenes show the street `world/IntroMovie/model/map/map01` and the characters of `INTRO_CH.nif`.
Times are seconds on the character file's own animation:

| Scene | From–to | Camera | Speech |
|---|---|---|---|
| 0 | 0.0–8.0 | `Intro_sc000_CAM.nif` | `voice/tutorial/intro_cut_scene_01` |
| 1 | 7.0–16.3 | `Intro_sc001_CAM.nif` | |
| 2 | 18.2–21.5 | `Intro_sc002_CAM.nif` | |
| 3 | 10.0–14.8 | `Intro_sc003_CAM.nif` | `..._02` |
| 4 | 15.0–18.5 | `Intro_sc004_CAM.nif` | |
| 5 | 18.5–21.5 | `Intro_sc005_CAM.nif` | `..._03` |
| 6 | 21.7–24.55 | `Intro_sc006_CAM.nif` | |
| 7 | 24.7–27.42 | `Intro_sc007_CAM.nif` | |
| 8 | 27.5–28.7 | `Intro_sc008_CAM.nif` | |
| 9 | 29.0–32.0 | `Intro_sc009_CAM.nif` | |

The ranges overlap and scene 2 lies out of order, so the scenes are cuts, not one continuous shot.

| Command | Meaning |
|---|---|
| `[LEVEL_DATA] 0 map01`, `[CHAR_DATA] 0 INTRO_CH.nif` | Files, with the numbers used by `[MAP_FILE]` and `[CHAR_FILE]` |
| `[SOUND_BG_GROUP]`, `[SOUND_BG]` | Music: group and event, here `bgm/tutorial_intro_cut_scene` |
| `[IBL_DUMMY]` | Objects lit by the image-based light |
| `[SCENE] n` ... `[/SCENE]` | One scene |
| `[BEGIN_TIME]`, `[END_TIME]` | Its range |
| `[CAM_FILE]`, `[EFF_FILE]` | Camera and effect file, `null` for none |
| `[SOUND_SCENE_GROUP]`, `[SOUND_SCENE]`, `[SOUND_AMBIENT...]` | Sounds of the scene |
| `[HIDE_MESH]` | Objects hidden in this scene, to clear the view |
| `[DOF_CONTROL]` | Depth of field on an object: `NEAR_MIN`, `NEAR_MAX`, `NEAR_BLUR`, `FAR_MIN`, `FAR_MAX`, `FAR_BLUR` |

**To rebuild it in Blender:** import `INTRO_CH.nif` and the street, then add a camera per scene that follows the animated node of the scene's camera file, and set markers from the
table. The camera itself is an `NiCamera` block; the reader in [`core/nif.py`](../firstassault_importer/core/nif.py) parses it, although the importer makes no object from it.

## Victory pose (MVP)

`CamControl.ini` describes two steps. Times are in hundredths of a second:

| Key | Step 1 | Step 2 | |
|---|---|---|---|
| `TIMEB`, `TIMEE` | 0, 600 | 620, 1000 | From, to |
| `FOV`, `FOVLERPTIME` | 15, 0 | 15, 5 | Field of view, time to reach it |
| `DOFBLURFACTOR` | 3.5 | 6 | |
| `DOFFARMIN`, `DOFFARMAX` | 1200, 50000 | 300, 500 | Centimetres |

`[ZHEIGHT]` moves the camera for each of the twelve characters, for example `CHRTYPE_KUSANAGI=-8`. `RimControl.ini` has the rim light. The poses are the `MVP1` and `MVP2` clips of the
[networks](animation.md).

## Camera movements

A camera movement is a `.nif` whose animated node carries the camera. `effect/camera` has 143 and `effect/outgame_camera` 83.
A Korean `Readme.txt` next to the first group explains the original 44.

| Names | For |
|---|---|
| `cam_walk_loop*`, `cam_run_loop*`, `cam_sprint_loop*_accel2` | Movement in first person |
| `cam_shake_*` | Shots, explosions, landing |
| `cam_wd_inrush_*` | Jumping through a window: `ready`, `start`, `air`, `hit`, `land` |
| `cam_1p_cqc_*`, `cam_3p_cqc_*` | Close combat, first and third person |
| `cam_boarding_tachikoma_*` | Riding a Tachikoma: walk, run, jump, fire, grenade, stun, destroyed |

The table `cameraeffect` (136 rows) gives each a tag, such as `CAMERA_RUN_2`. `initstat` and `weapons` have the strengths in their columns `cam_...`. Resting cameras (field of view, eye height, limits) are
in the table `cameras`: the first-person view has 90° and an eye height of 1.526 m, or 1.08 m crouched. See [Game data](game-data.md).

## Moving objects in levels

`WorldObjFx.txt` exists for `Fix_Trainstation` (a train) and `Fix_Urban` (a helicopter). The models are in `world/WorldObjFx`.

| Command | Meaning |
|---|---|
| `[FILE_NAME]` | Model with its animation, `train/Train_ani.nif` |
| `[BEGIN_TIME]`, `[END_TIME]`, `[RESET_TIME]` | Range of the animation and pause in seconds. The train: 0–21, then 20 |
| `[INTER_DUMMY]`, `[INTER_DUMMY_COUNT]` | Nodes used to find the nearest part of the object to the player: `shock01` to `shock20` |
| `[AMB_SOUND_...]` | Sound for the whole time: event, node, inner and outer radius |
| `[EVENT_SOUND_...]` | Sound at a time: `_PLAYTIME`, `_LOOPTIME` |
| `[EFFECT_...]` | Effect at a node and time |

The importer leaves these objects out of the map. They can be imported on their own.

## Shooting range

`TutorialStep.txt` names, per `[EVENT]`, a `.tsd` file, whether it repeats, and `[TARGET_GROUP]`s with target ids. The `.tsd` files say where the targets are:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | 20150513 |
| +0x04 | u32 | Count |
| +0x08 | 112 bytes each | u32 unknown, u32 id, f32 (3.0), u32 (200), then 4 × (position f32 × 3, rotation f32 × 3) |

`TutShootBot2.tsd` exists but no event uses it.

## Videos

34 files in CRI's `.usm` format, 1.1 GB, in `ui/GFx_DA/Data/rsc/video`:

| Folder | Files |
|---|---|
| `lobby` | `allmod`, `DemolitionMission`, `GhostMission`, `TeamDeathmatch`, `TeamTactics`: previews of the modes |
| `skill` | 12 skills, 9 characters (`motoko_ani` ...) |
| `tutorial` | `tutorial_1` to `7` and `9`, without sound |

They are not encrypted: MPEG-1 video from 712 × 400 to 1280 × 720, and ADX sound at 44.1 kHz stereo. `allmod` has HCA sound. `GhostMission` is a short placeholder of 606 KB with 5 frames per second.
FFmpeg 7.1 reads all 34. To get one out of the archive and convert it:

```python
import subprocess, sys
sys.path.insert(0, "firstassault_importer")
from core.archive import GameData

game = GameData(r"C:\Program Files (x86)\Steam\steamapps\common\firstassault")
with open("motoko.usm", "wb") as f:
    f.write(game.read("ui/GFx_DA/Data/rsc/video/skill/motoko_ani.usm"))
subprocess.run(["ffmpeg", "-i", "motoko.usm", "motoko.mp4"], check=True)
```
