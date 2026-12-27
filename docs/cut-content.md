# Cut and unused content

What the retail Steam build still contains, or still mentions, of things a player could not use.

## How to read this page

The data shows that something is **referenced but missing**, **present but not referenced**, or **switched off**. It rarely says why. Something can be missing because it was dropped,
because it was only planned, or because this build is older or newer than the one that had it. "Cut" is used here only where several independent traces agree.
A reference search also misses names that the program puts together itself, so an unreferenced file is weak evidence.

| | Evidence |
|---|---|
| **Strong** | Battle Wave with its monsters; 12 weapons without models; the levels Military Dome and Palace |
| **Fair** | The Christmas level, three characters without videos, four outfits, skill announcements |
| **Weak** | A spy mode, magazines and sights without models, unreferenced effect files |

## Battle Wave

A mode against waves of computer-controlled monsters. Traces:

- `gamemode.tdb` row 4, mode number 7, with the English name BATTLE WAVE, the description "BATTLE WAVE DESCRIPTION" and no preview video;
- `gamemodeoption.tdb` has `battlewave` for five players, with score, rounds and time all 0;
- `levels.tdb` has a column `battlewave` that is −1, not offered, for every level; the string tables have a section `BTW` with one level name, LAB (4030601);
- `gfxnumberinfo.tdb` has a column `BW` for elements shown in this mode;
- the animation network `GIS_mon` has six creatures, `mon1` to `mon6`, with five clips each: idle, run, fire, hit, die. **There are no models for them**;
- `effectresource.tdb` names 14 files in `effect/ai/` that do not exist: `mon1_exp` to `mon4_exp`, `mon4_spawn` to `mon6_spawn`, `mon1_icon` to `mon6_icon` and `player_icon`.
  The archive has no folder `effect/ai` at all.

The clips can be read, but without a model their skeletons are all that can be seen.

## Weapons without models

17 of the 83 rows in `weapons.tdb` point to a model folder that is not in `weapon.dat`. Two of them, 103 (Seburo C-26A) and 309 (C30), are probably early entries of
Seburo weapons that exist under other numbers. The other 15:

| Key | Table name | Name shown | Item and shop row | Clips | Sound events | Recordings in banks | Recordings only named |
|---|---|---|---|---|---|---|---|
| 107 | SCOLPION | SCORPION | yes | 99 | 16 | 6 | 2 |
| 110 | MP9 | MP9-S1 | yes | 79 | 13 | | 3 |
| 112 | DAO-12 | TAO-12 | yes | 86 | 14 | | 4 |
| 113 | 871MCS | 871MCS | yes | | 15 | | |
| 114 | PDW BY-806 | PDW-DY-30 | yes | 47 | 24 | | 2 |
| 118 | SG552 | | | 13 | | | |
| 202 | AN-94 | AN99 | yes | 13 | 27 | 14 | 30 |
| 206 | G36 | G38 | yes | 9 | 28 | | 14 |
| 212 | M6 IC | M6-IC1 | yes | 2 | 13 | | 3 |
| 213 | COLT SCW | STAG SCR | yes | 5 | 27 | | 3 |
| 302 | SVU | SVU-54R | yes | 13 | 22 | 12 | 10 |
| 308 | M24 | | | 12 | | | |
| 701 | P99 | P99-S | yes | 153 | 15 | 6 | 5 |
| 705 | DESERTEAGLE | DUNE FALCON | yes | 19 | 15 | 36 | |
| 706 | BERETTA | | | | | | |

- Twelve have a finished shop entry with a trademark-free name, statistics and an icon path, but the icon files are missing as well. These were most likely removed late. SG552, M24 and BERETTA never got that far.
- The stock MG36 (402) is a different weapon and complete; it is not counted under G36.
- P99, SCOLPION, DAO-12, MP9 and PDW have full sets with walking, crouching and climbing. Existing weapons with a similar grip probably use them, so those clips are not unused.
- The SVU still has its barrel, silencer and two magazines in `weapon/Parts/<kind>/SR_SVU`, the only geometry left of these weapons.
- Camera movements remain for the AN-94, SVU and P99, such as `effect/camera/cam_shake_reload_an94.nif`.

To look at them, search the clip list of `base_1st` for `base_AN94_1st`, `base_SVU_AS_1st`, `base_DesertEAGLE_1st` and so on. They animate the first-person hands without the weapon.

## Weapon parts

- 66 of the 434 rows of `weaponparts.tdb` name a missing model. Most are magazines:

  | Magazine | Rows | Missing | Which |
  |---|---|---|---|
  | EXTENDED A1 | 40 | 30 | All but the sniper rifles and the PP-2000 |
  | DUAL A1 | 40 | 16 | Nine sniper rifles and the SVU, G36, M249, Seburo MG, MG3, P90, PP-2000 |
  | BASIC | 41 | 4 | |

  This looks like a regular scheme rather than lost models: sniper rifles got the extended magazine, other weapons the double one, and the table has a row for both.
  Only the G36, SVU, M249, Seburo MG, P90 and MG3 have neither. The SVU's extended magazine exists, but as `svu_ma_ex.nif` where the table asks for `SVU_EX_MA.nif`.
  The others are nine barrels, the scopes ALLOSAUR 6 and COUNTER SNIPER, the grip VG-2 and the bipods TL0304, MORRIS Q7 and MORRIS SH.
- 39 of the 80 rows of `ironsight.tdb` name a missing model: all sights of the G36, AN-94, A26 and MP5K, two general sets (`IS_SF_SMG_01`, `IS_SF_AR_01`) and mostly the folded versions (`_D`) of others.
- 46 of 601 weapon models are named by no table: an older set of barrels per weapon (`parts/barrel/ar_ak47` ...), magazines of the L86 LSW, extended magazines of the SVU, and a `870mcs_graffiti` body. Two magazines
  of the M4A1 are in folders called `firstassault` and `tachikoma`.
- The knife's `WP_CN_CW_NoActive.nif` exists, but in `CW_CW` instead of the `CN_CW` folder that the table names.

## Levels

Rows of `levels.tdb` with `fix_level` = 0:

| Id | Name | Folder | |
|---|---|---|---|
| 204 | STREET MARKET | `Dummy_MilitaryDome` | **No folder.** Achievements "TDM Street Market I–III" and missions exist (6041103, 6061103). The name MILITARY DOME is 4030211 |
| 402 | PALACE | `Dummy_Castle` | **No folder.** Terminal Conquest |
| 201–203 | PORT, URBAN CITY, DUBBING SITE | | Under the heading TDM. The same levels are now used for Elimination |
| 307 | PSS9 | | `randomTDM` is 1, so probably Team Deathmatch |
| 501–503 | DISTRICT RUINS, CYBER WARD, UNDERGROUND BASE | | Under a second heading TTM, so probably TC-Tachikoma |
| 701, 310 | HEADQUARTERS, GEOFRONT | | Under the heading GSM and with `automatch` = 1, unlike all others. Probably Ghost Assault |

**Ghost Assault and TC-Tachikoma are therefore switched off in this build**: `survivalmission` and `tachikoma_boarding` are −1 for every level. Unlike Battle Wave they have most of their data. Ghost Assault has voices,
missions and a placeholder as preview video, TC-Tachikoma 25 camera movements for riding (`effect/camera/cam_boarding_tachikoma_...`).

The string tables also keep names of levels from development that no row uses, with the studio's remarks:

- `MARKET[LEVEL]`, `Waterway[LEVEL]`, `Mansion [LEVEL]`, `DUST2 [LEVEL]`, `PORT[LEVEL]`, `TTM_04_A&D`, `Genesis Andross`, `Bertarve`, `SECTION BASE[SCENE]`, `LAB`;
- `[2.0]PORT`, `[2.0]Urban`, `[2.0]Ghost_Storage`: reworked versions;
- test levels: `WG-Test-Level`, `Firing Test[DESIGN]`, `Art_Test`, `MATERIAL TEST`, `SABOTAGE TEST`, `Tech-Window`, `Random-Respawn`;
- `지스타_세트01` and `02`: sets for G-Star, the Korean games fair.

"[LEVEL]" and "[ART]" mark the grey-box and the art version of a level. `world.dat` has path nodes named after a BeeHive (`BeeHiveMovie`, `BeeHiveNode`, `BeeHiveTutorial`), but no such level.

Downtown's sounds are called `hongkong01_...`, which was probably its working title.

## Characters and outfits

- **Azuma, Reiko and Sitara**, the last three characters, have a skill video named in `initstat.tdb` (`AZUMA_ani.usm` ...) that does not exist. The nine others have one.
- Outfit 102, Motoko's ORIGINAL, is the only one switched off (`character_IsAvailable` = 0). Its folder `Motoko_B` is missing.
- Three outfits of Batou, 203 to 205, are switched on but their folders `Bato_B` and `Bato_C` are missing. 203 is called CYBERIZED.

Folders that only hold textures, such as `motoko_valentine` or `bato_a_fire`, are **not** unused: `initstat.BaseTexture` puts them on another outfit's model.

## Recordings

The FMOD project names 384 recordings that are in no bank:

| Kind | Number | What |
|---|---|---|
| Weapons | 122 | AN-94 (30), G36, SVU, Colt SCW, M6 IC and others from the table above; replaced takes of the MP5, MG36, F2000 |
| Movement | 93 | Footsteps of women on stone (4 speeds), belt and spine equipment, close combat of cyborgs with double blades |
| Voices | 82 | See below |
| Skills | 49 | Older sounds of the seeker drone (`is_mini_tachikoma_...`), a hacked sentry (18), shield and shield dome (10) |
| Menus | 26 | Hits (9), countdown (6), Ghost Assault (5: `ui_ghost_brain`, `ui_ghost_ammo_pickup` ...), `ui_tckm_cabin` |
| Others | 12 | Tachikoma cannon, grenade hits, music `bgm_lobby_sy_01` |

Many are simply takes that were replaced. The voices are more interesting because their names say what was planned:

- `act_<character>_sniper`: every character calls out a sniper. No such line is in a bank;
- `d_op_enemy_spy`, `d_op_ready_spy`: announcements about a spy. No text and no other recording mentions one;
- `d_emp_use_...`, `d_emp_share`: lines for the use of nine skills and for sharing;
- `d_aramaki_gm_...`, `d_mastermind_gm_...`, `d_op_gm_...`: 16 of the 50 lines of what is probably Ghost Assault ("ghost mission"). The other 34 are in the banks;
- `d_op_tachi_waiting_summon`.

Only the names remain. None of these can be recovered from the game.

## Christmas event

A Christmas version of a Team Deathmatch level, probably Urban City, was made and is still there apart from the level itself:

- 119 textures in `map/fixedmap/texture` with `xmas` or `christmas` in the name, such as `re_urbancity01_xmas1`, `xmas_bus_d_1` and `christmas_marble_na_d`. **No level model uses any of them**;
- the sky `world/skydome/world_sky_tdm_xmas.dds`, and the pictures `tdm_xmas.png` and `tdm_xmas_thumb.png` in `ui.dat`. No row of `levels.tdb` names them;
- a flying Santa, `world/worldobjfx/christmas/santa_ani.nif`, with the sound `ambi_christmas_santa_flyby` and the effects `effect/event/santa_snow.nif` and `effect/impact/impact_santa.nif`.
  A fourth file, `santa_smoke.nif`, is named in `effectresource.tdb` but missing.

It was most likely shown during the season and then replaced by the normal version.

## Effects and files left over from development

- Tests: `effect/test`, `effect/testeffect`, `effect/dummy_map`, `effect/camera/camtest.nif`, `effect/screen/screen_smaileman.nif`, the recordings `ui_result_test` and `wp_kriss_fire_fp_01_test` to `05_test`, and a second
  sentry position file for Dubbing Site, `NpcTurret_bu.ntf`.
- `effect/kfm/screen_tachikoma_boarding.nif` and two camera movements for a stunned Tachikoma are named but missing.
- 18 of the 401 effect files in `effectresource.tdb` are used by no effect.
- `mission_event.tdb` has five missions called TEST to TEST4.
- One clip on disk is in no clip list: `mon6_run_Mon6_run_a9f55b80__.nsa`.
- The video `tutorial_8.usm` is missing between 7 and 9.
- The breakable-prop tables use a ladder, `Ladder.nif`, that is in no archive.
- The interface archive includes the studio's own tools: `gfxexport.exe`, its batch files and the `.swf` sources. See [User interface](ui.md).

## Checking it yourself

Decode the tables as described in [Game data](game-data.md#decoding-the-files). This lists the weapons without a model:

```python
import csv, sys
sys.path.insert(0, "firstassault_importer")
from core.archive import GameData

game = GameData(r"C:\Program Files (x86)\Steam\steamapps\common\firstassault")
with open("decoded/db/global_nxa/weapons.tsv", encoding="utf-8") as f:
    for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        path = f"weapon/{row['resourceRoot_1st']}/{row['filename_1st']}"
        if not game.exists(path):
            print(row["key"], row["name"], path)
```
