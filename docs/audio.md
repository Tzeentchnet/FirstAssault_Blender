# Audio

The game uses FMOD Ex with an FMOD Designer 4.44.11 project. Everything is loose in `Data/audio/Fmod_Build`:

| File | Contents |
|---|---|
| `sac.fev` | The project: events, categories, which recordings an event plays. Not encrypted |
| `sac.h` | Header made by FMOD Designer: names and numbers of all 6,273 events. Plain text, the best place to start |
| `sac_bank*.fsb` | 21 sound banks, encrypted |

## Getting the sounds out

[`docs/tools/extract_sounds.py`](tools/extract_sounds.py) lists and extracts a bank. It needs Python and NumPy:

```
python docs/tools/extract_sounds.py "<game>/Data/audio/Fmod_Build/sac_bank03_ui_eng_jpn_kor.fsb"
python docs/tools/extract_sounds.py "<game>/Data/audio/Fmod_Build/sac_bank02_bgm_eng_jpn_kor.fsb" out tutorial
```

The first line lists every sound, the second writes those with "tutorial" in the name to the folder `out`.

## Banks

| Bank | Sounds | Codec | Length | Contents |
|---|---|---|---|---|
| `00_weapon` | 414 | IMA ADPCM | 10.0 min | Weapon handling, shots |
| `01_ambience` | 88 | IMA ADPCM | 21.3 min | Level ambience. One file for all languages |
| `02_bgm` | 31 | MPEG | 19.7 min | Music |
| `03_ui` | 192 | IMA ADPCM | 7.7 min | Menus, hit marks, countdowns |
| `04_tachikoma` | 108 | IMA ADPCM | 3.8 min | Tachikoma movement and weapons |
| `05_intel` | 136 | IMA ADPCM | 4.6 min | Skills: camouflage, scan, drones, sentry, shields |
| `06_voice` | 2,181 | MPEG | 73 min English, 80 min Japanese | Characters, radio, operator, tutorial |
| `07_foley` | 826 | MPEG | 11.7 min | Footsteps, clothes, close combat |
| `08_weapon_02` | 685 | IMA ADPCM | 33.2 min | Shots per weapon, indoors and outdoors |
| `09_weapon_03` | 309 | IMA ADPCM | 4.0 min | Shots and reloads of later weapons |

The end of the file name says for which language settings it is loaded. `eng_jpn_kor` is the normal quality (44.1 kHz) and `el_jl_kl` the same
sounds in low quality (22.05 kHz); the `l` stands for "low". Voices have a file per language: `eng`, `el`, `jpn`, `jl`. **There are no Korean voices**,
although the project defines `kor` and `kl`.

## Encryption of the `.fsb` files

Every byte has its bits in reverse order and is then XORed with a repeating key of 31 bytes. The key starts at the first byte of the file.

```python
KEY = b"%lAn2{Pi*Lhw3T}@7*!kV=?qS$@iNlJ"
reverse = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))
plain = bytes(reverse[b] ^ KEY[i % 31] for i, b in enumerate(data))   # starts with b"FSB5"
```

This is FMOD's own FSB encryption, so FSB tools that accept a key should take this one.

## Format of a bank (FSB5, version 1)

```
60-byte header
sample headers
name table: count x u32 position, then the names, each ending in 0
sample data
```

| Offset | Type | Field |
|---|---|---|
| +0x00 | char[4] | `FSB5` |
| +0x04 | u32 | Version, 1 |
| +0x08 | u32 | Number of sounds |
| +0x0C | u32 | Size of the sample headers |
| +0x10 | u32 | Size of the name table |
| +0x14 | u32 | Size of the sample data |
| +0x18 | u32 | Codec: 7 = IMA ADPCM, 11 = MPEG |
| +0x1C | 32 bytes | not used by the reader |

60 plus the three sizes is the size of the file in all 21 banks.

A **sample header** is a `u64`, followed by extra fields if bit 0 is set:

| Bits | Field |
|---|---|
| 0 | Extra fields follow |
| 1–4 | Sample rate: 5 = 22,050, 8 = 44,100, 9 = 48,000, ... |
| 5 | Stereo |
| 6–33 | Offset of the data / 16, from the start of the sample data |
| 34–63 | Number of samples |

An **extra field** is a `u32`: bit 0 = another one follows, bits 1–24 = size of its data, bits 25–31 = kind (1 channels, 2 sample rate, 3 loop start and end).

**MPEG** data is a plain MPEG stream. Written to a `.mp3` file it plays as it is.

**IMA ADPCM** data consists of blocks of 36 bytes per channel. Each channel has a header of `i16` sample, `u8` step index and `u8` 0, then 64 nibbles,
low nibble first. In a stereo sound the channels take turns every four bytes, header included. A block gives 64 samples: the one in the header and one for each of
the first 63 nibbles. The 64th nibble is always 0. The step table and the decoding are those of standard IMA ADPCM.

## Names

Recordings are named by what they are. The prefixes help to search:

| Prefix | Contents |
|---|---|
| `wp_<weapon>_fire_fp_`, `_tp_` | Shot heard by the shooter (first person), by others (third person), with `indoor`/`outdoor`, `loop`, `tail`, `silencer` |
| `foot_`, `foley_`, `cqc_` | Footsteps, movement, close combat |
| `shelldrop_`, `hit_` | Falling cartridges, impacts, by surface |
| `is_` | Skills |
| `act_<character>_` | Shouts in action: reload, throw, detect |
| `r_<character>_` | Radio commands |
| `d_<name>_` | Announcements: `d_aramaki` (89), `d_op` = operator (83), `d_mastermind` (17) |
| `v_character_select_` | Character selection |
| `sk_tut_`, `sh_tut_`, `m_tut_` | Tutorials |

## Events

The game plays events, not recordings. `sac.h` has a line for each, in the form `const int EVENTID_SAC_<group>_<name> = <number>;`

| Group | Events | | Group | Events |
|---|---|---|---|---|
| FOLEY | 2,666 | | AMBIENCE | 121 |
| WEAPON | 1,741 | | IMPACT | 117 |
| VOICE | 1,076 | | TACHIKOMA | 99 |
| UI | 288 | | BGM | 24 |
| INTEL | 141 | | | |

A rifle has about 27: `WEAPON_AR_AK47_FIRE_FP`, `_FIRE_FP_LOOP`, `_FIRE_TP_SILENCER`, `_RELOAD_01` to `_04`, `_EQUIP_ON`, `_DRYFIRE`, `_RUNOUT` and so on.
`EVENTPARAMETER_...` lines give the parameters of an event: `PARAM00` (4,717 times), `DISTANCE` (1,956), `SUSTAIN` (505), `AIM` (152) and `ANGLE` (6).

`sac.fev` is a RIFF file of type `FEV ` (format version `0x00450000`) with these parts: `PROJ` (objects, properties), `LGCY` (3.9 MB, the events themselves),
`EPRP`, `STRR` (strings) and `LANG` (`eng el jpn jl kor kl`). Its structure is not decoded here, but the text in it is readable. It names 5,354 recordings by the path
they had at the studio, `fmod_resouce/<category>/<name>.wav`. 384 of them are in no bank; see [Cut content](cut-content.md#recordings).

## What plays an event

| Where | What it says |
|---|---|
| [Event tracks](animation.md#events) of the animation networks | Sounds at a certain moment of a clip, such as `weapon/ar/AN-94/reload_01` or `foley/common/window_land`. The path is the event without its group prefix |
| `sounddata.sdf` of a [level](map-data.md#sound-sources-sounddatasdf) | Ambient sounds at a position |
| `WorldObjFx.txt` | [Moving objects](cinematics.md#moving-objects-in-levels) in two levels |
| `action_voice.tdb` (847 rows) | Shouts: event, character, sound (`reiko/reiko_jump`), radius, delay |
| `radiomsg.tdb` (288) | Radio menu: command, text, sound, icon on the minimap |
| `ingameui_cifeedback.tdb` (221) | Operator messages: up to ten sounds, portrait, cooldown, text |
| `material.tdb` (44) | Surface names of the collision meshes (`cob_metal1`), with impact effect, sound type and how much damage passes through |
| `audio_channel.tdb` (59) | Presets that change the mix, such as `low_hp`, `flashbang`, `cloaking`, `emp`: volume, pitch, low-pass and reverb with fade times, and which groups of sounds they apply to |

The tables are described in [Game data](game-data.md).
