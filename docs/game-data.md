# Game data and gameplay logic

Weapon damage, movement speeds, skills, modes, items and every line of text are in three archives the importer does not read: `DB.dat`, `StringTable.dat` and `options.dat`.

## Where behaviour is defined

No Lua, Python or other script files were found in any archive. The behaviour is compiled into the program and steered by data:

| What | Where |
|---|---|
| Numbers: weapons, characters, skills, AI, modes, scores | 91 tables in `DB.dat`, this page |
| What happens during an animation: sounds, effects, state changes | [Events](animation.md#events) and [state machines](state-machines.md) of the animation networks |
| Level objects, spawns, cameras, navigation | [Files in the level folder](map-data.md) |
| Cutscenes, tutorial steps | [Text files with their own commands](cinematics.md) |
| Menus and the display in play | ActionScript 3 inside the [Flash movies](ui.md) |
| Rules of a match, damage, items owned | Partly the servers, which no longer exist |

`GAME.exe` (32-bit, built 28 August 2017) is packed: its sections have random names, look like random data, and it imports a single function. A decompiler sees only the unpacking code. Nothing in this
documentation comes from the program itself, so formulas, such as how `spreadMin` and `spreadMove` combine, are not known.
The libraries next to it show what it is built on:

| Library | Use |
|---|---|
| PhysX 2.8.4 | Collision, breakable props, ragdolls |
| FMOD Ex 4.44.11 | [Audio](audio.md) |
| Umbra 3 | Visibility |
| Awesomium 1.7.5 | Web pages in the menus |
| Bandicam's `bdvid32`, libavcodec 53 | Recording gameplay |
| ICU 4.6, Steamworks, Nexon voice chat | Text, platform, voice |
| XIGNCODE, NeoMon, BlackCipher | Protection against cheating |

Gamebryo, morpheme, Scaleform and the CRI video player are built into the program.

## Decoding the files

Every file in the three archives is XORed with **the same keystream, starting at its first byte**. The files are readable once enough of that stream is known.

[`docs/tools/decode_tables.py`](tools/decode_tables.py) does all of it and writes tab-separated tables and text files. It takes about a minute:

```
python docs/tools/decode_tables.py "<game>/Data" decoded
```

It should end with `check: 2988 of 2988 column offsets agree with the column before them`.

### How the keystream is found

How the game generates it is not known; it has no short period and is not a common random number generator. It can be worked out from the files, because 187 of them share it:

1. All string tables begin with the same three lines, which gives the first 104 bytes. They start `1A 93 E7 1C C5 22 08 D7 01 E8 5F 8D B7 4C 36 F2`.
2. The text is UTF-16. In Western languages every second byte is 0, so there the encoded byte *is* the key. For the others, the most plausible letters across 72 files decide.
3. Tables are arrays of equal records. A byte tends to repeat what the same column holds in other rows, which carries the key on past the end of the longest text, up to 2,087,717 bytes.

Only the end of `shopitem.tdb` is longer than that; its last 398 rows are missing.

### How reliable the result is

- The offsets in all 2,988 column descriptions agree with each other.
- Of 59,573 texts in the tables, 3 contain an obviously wrong character.
- The key is weakest beyond 620,000 bytes. That concerns `items`, `gfxnumberinfo`, `weaponparts` and `shopitem`, where a letter or digit can be wrong here and there. Compare with
  neighbouring rows before relying on a single value.

## `.tdb` tables

All values little-endian, offsets from the start of the decoded file:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | `0x06138A01` |
| +0x04 | u32 | 20140812, a format date |
| +0x08 | u32 | Columns *c* |
| +0x0C | u32 | Rows *r* |
| +0x10 | u32 | Size *s* of a row |
| +0x14 | 108 bytes × *c* | Column descriptions |
| | *s* bytes × *r* | Rows |

The file size is `20 + 108c + rs` in all 91 tables. A column description:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Type: 0 text, 1 yes/no (1 byte), 3 enumeration, 4 whole number, 5 `f32`, 6 comment |
| +0x04 | u32 | Number of values, more than 1 for an array |
| +0x08 | u32 | Size of one value |
| +0x0C | u32 | Offset in the row |
| +0x10 | 30 bytes | 0 |
| +0x2E | 60 bytes | Name, UTF-16 |
| +0x6A | 2 bytes | Left-over memory |

Text is UTF-16 of fixed length, ending in 0. −1, `NULL` or `-` usually mean "none".

## String tables

Nine files in ten languages (`ENG ESP FRA GER ITA JPN KOR POL POR TUR`), tab-separated: a number and a text. Lines in `[...]` are section headings in Korean.
Columns ending in `_key` in the tables refer to these numbers.

| Numbers | Contents |
|---|---|
| 1010000 | System messages and errors |
| 2010000 | Shop, inventory, characters (2030001 = MOTOKO) |
| 3011000 | Messages in play, skills |
| 4010000 | Lobby; 4030000 level names |
| 5011000 | Weapon and item names |
| 6010000 | Missions, achievements |
| 7000000 | Tutorials |
| 8010000 | Texts of the Flash menus |
| 9000000 | Forbidden words |

The names in the menus differ from those in the tables: `MP9` is shown as MP9-S1, `F2000` as F2020, `AN-94` as AN99.

## `options.dat`

Settings in Korean code page 949. `camera.ini` explains its units: 100 units are 1 metre. The archive also has files for voice chat and
the addresses of the former servers.

## The tables

Rows × columns. Many columns have English names that explain themselves.

**Combat**

| Table | Size | Contents |
|---|---|---|
| `weapons` | 83 × 354 | See below |
| `weaponparts` | 434 × 82 | Attachments, their models and changes to the weapon |
| `sight`, `ironsight`, `sightposoffset` | 21, 80, 1,220 | Sights, and the position of the weapon when aiming, per weapon and sight |
| `silencer` | 2 × 23 | Changes to sound, range and recoil |
| `weaponsik` | 72 × 67 | [Position of the left hand](state-machines.md#where-the-values-come-from) per weapon, and when it lets go during a reload |
| `throwing`, `connector` | 29 × 102, 7 × 86 | Grenades; knives and other melee weapons |
| `skills`, `skilleffects` | 64 × 75, 27 × 91 | Skills with up to 16 numbers for each of two effects; the kinds of effect, with descriptions of their numbers in Korean |
| `chipset`, `chipsetattribute` | 452, 115 | Chips that improve a character |
| `material` | 44 × 9 | Surfaces: penetration, impact effect, sound |

**Characters, vehicles and AI**

| Table | Size | Contents |
|---|---|---|
| `initstat` | 72 × 242 | One row per outfit: health, all speeds, jumps, slides, camera movements, start weapons, model and textures |
| `characterclass`, `commonstat`, `cameras` | 3, 1, 7 | Classes; collision cylinder, gravity; camera presets |
| `tachikoma`, `turret`, `sptachi`, `dmddrone`, `cbwall` | 1 each | Behaviour of the computer-controlled Tachikoma, sentry, seeker drone, siphon drone and barrier |
| `tachikomatake`, `tachikomaparts`, `tachikomapartsset` | 1, 31, 3 | Riding a Tachikoma, its parts |

**Matches**

| Table | Size | Contents |
|---|---|---|
| `levels`, `gamemode` | 39 × 35, 9 × 156 | See below |
| `gamemodeoption`, `gamemodeoptionitem` | 10, 47 | Limits and defaults for score, rounds, time and players |
| `scoretable`, `mvp` | 51, 4 | Points per action and mode |
| `detotarget`, `resguider` | 1, 1 | Bomb: 45 s, 5 s to plant, 7 s to defuse. Capture points |
| `survival_hacking`, `survival_mission`, `survival_pickup` | 1, 2, 1 | Rules of Ghost Assault |
| `automatch_setting`, `ladder`, `ladder_grade` | 3, 1, 9 | Matchmaking, ranks |

**Presentation**

| Table | Size | Contents |
|---|---|---|
| `effectdata`, `effectresource`, `screeneffect`, `screenui_fx`, `cameraeffect`, `muzzlelight`, `connectionline`, `solid` | | [Effects](effects.md) |
| `action_voice`, `radiomsg`, `ingameui_cifeedback`, `audio_channel` | | [Audio](audio.md) |
| `gfxnumberinfo`, `ingameui`, `outgameui`, `ingameui_iconindex` | 1,823, 1, 1, 936 | Positions and conditions of elements in the [Flash movies](ui.md) |
| `errmsg`, `web_service` | 506, 6 | Error messages, web pages in the menus |

**Shop and progress**

`items` (2,697), `shopitem` (1,684), `itempackage`, `functional`, `paint_spray`, `palette`, `sticker`, `subweapon_skin`, `emblems`, `bgcards`, `gacha_info`, `gacha_contents` (2,837 loot box entries with
`Prob`), `gacha_setting`, `probabilitytable`, `weaponpartsset`, `weaponslock`, `socketset`, `licensechipset`, `charexp` (80 levels), `achievements` (56), `achievement_conditions`, `mission_daily`, `mission_event`,
`event_buff`, `clan`, `clanmark` and a few smaller ones.

### Finding things across tables

| From | To |
|---|---|
| `items.key` where `items.type` = 0 | `weapons.key` |
| `weapons.resourceRoot_1st` + `filename_1st`, also `_3rd` | `weapon/...` in `weapon.dat`. The same columns in `weaponparts`, `ironsight`, `throwing`, `connector` |
| `initstat.model_3rd`, `BaseTexture`, `SkinTexture` | Model and texture folders in `model.dat`. This is how an outfit without its own model gets its textures |
| `weapons.muzzleflashID_1rd` ... | `effectdata.tag` |
| `skills.skillmovieclip`, `initstat.animation_clip` | [Videos](cinematics.md#videos) |
| `achievements.condition` | `achievement_conditions.index` |
| `gacha_info.Gid1` ... | `gacha_contents.Gid` |

### `weapons`

Values of the M4A1 (key 201). The units follow from the values and are not confirmed:

| Column | Value | |
|---|---|---|
| `damage` | 74 | Base damage |
| `damageHead`, `damageBody`, `damageArm`, `damageLeg` | 300, 80, 60, 60 | Percent of it per body part |
| `rangeValid`, `rangeVary`, `rangeOut` | 20, 30, 120 | Metres: full damage, falling, end |
| `rangeOutDamageRatio` | 80 | Percent left at long range |
| `ammoPerMag`, `ammoMax` | 30, 90 | |
| `reloadTime`, `fastReloadTime` | 2.4, 1.68 | Seconds |
| `fireRate` | 0.086 | Seconds between shots, about 700 per minute |
| `aimConvTime`, `aimZoom` | 0.12, 1.3 | Time to aim, magnification |
| `anim_set` | 0 | Number of the [animation set](animation.md#network-definition) |

The other columns come in groups: `spread...` (accuracy by stance and shot number), `recoil...` (by shot number, hip and aimed), `Z_...` (sway and inertia of the weapon on screen; `_Zm` when aimed),
`bullet...` (visible tracers), `cam_shake_...`, and `LIK_...` (left hand).

### `gamemode`

| Row | Mode number | Name | Remarks |
|---|---|---|---|
| 1 | 4 | Terminal Conquest | |
| 2 | 0 | Team Deathmatch | |
| 3 | 5 | Demolition | |
| 4 | 7 | Battle Wave | No video, [not in use](cut-content.md#battle-wave) |
| 5 | 6 | Tutorial | |
| 6 | 8 | Ghost Assault | From player level 7; "survival" in the tables |
| 7 | 11 | Quick Dive | Any mode, the only one for automatic matchmaking |
| 8 | 9 | TC-Tachikoma | Terminal Conquest with Tachikomas to ride |
| 9 | 10 | Elimination | |

### `levels`

`path` is the folder in `map.dat`, `skydome` the sky image. `kraken_key` and `cyborg_key` are unknown. The columns `teamTactics`, `teamDeathmatch`, `eliminationmission`, `demolitionmission`,
`battlewave`, `survivalmission`, `tachikoma_boarding` and `randomTDM` say in which modes a level is offered: −1 is no, any other number yes. `fix_level` says whether the row is in use.

| Id | Name | Folder | Mode |
|---|---|---|---|
| 205, 206, 208, 308 | Neon Ruins, Headquarters, Electronics Center, Downtown Dejima | `RuinedNight`, `Headquarter`, `Ecenter`, `Downtown` | Team Deathmatch |
| 251, 252, 253 | Port, Urban City, Dubbing Site | `Port`, `Urban`, `Ghost_Storage` | Elimination |
| 301, 302, 304, 305, 309, 311 | PSS9, Electronics Center, Downtown Dejima, Station, Geofront, Headquarters | `PSS9`, `Ecenter`, `Downtown`, `Trainstation`, `Zioplant`, `Headquarter` | Demolition |
| 401, 407, 408 | District Ruins, Cyber Ward, Underground Base | `RuinedTokyo`, `Berutalube`, `Underground` | Terminal Conquest |
| 912–916 | Training programs | `Tutorial`, `Tutorial2`, `Tutorial3`, `Shooting` | |

The rows with `fix_level` = 0 are listed under [Cut content](cut-content.md#levels).
