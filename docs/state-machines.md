# State machines

State machines decide which clip a character plays, and how one clip changes into the next. The game's program never picks a clip itself: it sends *requests* such as `Reload`, and the state machine does the rest.
They are part of the [network definition](animation.md#network-definition) in the `.nmb` files. This page explains how they work, then how they are stored.

The importer reads only the names of the states, so that a clip can be found by the state that plays it.

- [How it works](#how-it-works)
- [The networks](#the-networks)
- [Layers of a player character](#layers-of-a-player-character)
- [Examples](#examples): [reload](#reload-while-running), [jump and landing](#jump-and-landing), [shotgun](#shotgun-reload), [turret](#turret), [result screen](#result-screen), [death and ragdoll](#from-the-death-clip-to-the-ragdoll)
- [Requests](#requests) and [control parameters](#control-parameters)
- [File format](#file-format)
- [What is not known](#what-is-not-known) and [where the meanings come from](#where-the-meanings-come-from)

## How it works

| Part | What it does |
|---|---|
| **State** | Plays something: one clip, a blend of several, or another state machine |
| **Transition** | Leads from one state to another and blends between them, for 0 to 0.5 seconds. Most take 0.1 or 0.2. [A few](#type-400) count in steps instead of seconds |
| **Condition** | Starts a transition. Almost always a request, or that the clip has reached a certain point |
| **Request** | A message from the program, such as `Reload`. It has a name and no value |
| **Control parameter** | A number, position or rotation that the program sets, such as `Zoom`. It changes what a state looks like, not which state is active |
| **Event** | A mark in a clip, such as a footstep or a sound. It goes the other way, from the animation to the program. See [Events](animation.md#events) |

A machine is always in one state, or in a transition between two. There are two kinds of transitions:

- **From any state**, 529 of 746. They always wait for exactly one request. So `Reload` works from every state of its machine, and most states need no transition of their own to get there.
- **From one particular state**, 217. Most wait until the clip has played to its end or nearly (164), or for a request that makes sense only there (31).

Each state is either the one in which its machine starts, or at least one transition leads to it. A state without a transition of its own stays until a request comes that is accepted in any state.

While a transition is still blending, another one can only start if it is [allowed to interrupt](#flags). 486 of 746 are:

| Can interrupt a running transition | Has to wait until it has ended |
|---|---|
| Nearly everything in `Weapon`, such as `Fire`, `Reload` and `Swap_Start` | Jumping, falling and climbing. In first person, `Jump` can interrupt |
| Landing, and going back to the resting state | In third person all directions of movement and `Idle` |
| Nearly everything of Tachikomas, turrets and drones, winning and losing | Deaths with a ragdoll and some others |

In each machine, a request leads to only one transition, whatever state is active. So two transitions can only compete if two requests come at once, or if a request comes just when a clip reaches its end.

A machine inside a state begins again in its first state each time it is entered (T). The deaths need this: no transition leads back from `Ragdoll` to the death clip, so otherwise the clip would only play the first time.

## The networks

Each of the 14 `.nmb` files has one network. It has one or more state machines:

| Network | Nodes | Machines | States | Transitions | Requests | of these without effect | Event names |
|---|---|---|---|---|---|---|---|
| `base_1st` | 449 | 3 | 60 | 87 | 61 | 0 | 251 |
| `base_3rd` | 798 | 35 | 233 | 234 | 198 | 19 | 188 |
| `female_3rd` | 755 | 35 | 209 | 210 | 186 | 31 | 181 |
| `base_3rd_OutGame` | 77 | 9 | 35 | 29 | 15 | 0 | 1 |
| `female_3rd_OutGame` | 57 | 5 | 23 | 21 | 11 | 0 | 1 |
| `tachikoma` | 88 | 1 | 38 | 42 | 37 | 6 | 6 |
| `tachikoma_Upper` | 88 | 1 | 38 | 42 | 37 | 6 | 1 |
| `tachikoma_1st` | 69 | 1 | 31 | 34 | 30 | 1 | 1 |
| `smalltachi` | 40 | 1 | 15 | 15 | 13 | 0 | 2 |
| `turret` | 22 | 1 | 10 | 10 | 10 | 1 | 1 |
| `DMD_DRONE` | 18 | 1 | 7 | 7 | 15 | 8 | 1 |
| `EMP` | 12 | 1 | 5 | 5 | 9 | 4 | 1 |
| `mon` | 12 | 1 | 5 | 5 | 15 | 10 | 1 |
| `brainshield_machine` | 12 | 1 | 5 | 5 | 5 | 0 | 2 |

A machine inside another one counts as a state of the outer machine, too. Requests without effect are in the list of names, but no transition waits for them. The network has a [table](animation.md#requests-in-the-network) of the machines that wait for each request, and it says the same.
A single event name is always the filler `DefaultDiscreteEventTrack`.

The outermost machine of `base_3rd` and `female_3rd` has 63 states. One of them, `Live`, contains everything a living player does. The others are 26 deaths with a ragdoll and 32 without, and four machines for winning and losing.
All 63 are entered by a request from any state.

## Layers of a player character

A living character runs three machines on top of each other. Each has a resting state that shows what the layer below it does:

| Layer | Resting state | Its other states |
|---|---|---|
| `Weapon` | `Base_Upperbody` | Fire, reload, swap, throw, skills, being hit |
| `Action_UpperBody` | `OnGround` | Jump, fall, land, climb, vault through a window, close combat. In `base_3rd` also 16 poses for computer-controlled characters, such as `Kra_typing` |
| `Loco_UpperBody` | | Idle, moving in each direction, starting and stopping a sprint, sliding. This is the lowest layer |

```
                       base_3rd: Live                                 base_1st

   HeadLook1           turns the head to the target             IK_LeftHand   holds the left hand to the weapon
     GunAimIK1         turns the upper body to the target         Weapon
       HipsIK1         moves the hips                               Base_Upperbody
         Weapon                                                       Action_UpperBody
           Base_Upperbody                                               OnGround
             Action_UpperBody                                             Loco_UpperBody
               OnGround
                 Loco_UpperBody
                   Idle         a machine of its own: stand, turn left, turn right
```

What happens when a layer leaves its resting state depends on the network:

- **Third person.** 20 of the 21 states of `Weapon` blend per bone: pelvis and legs come from `Action_UpperBody`, everything from the spine up from the weapon clip. So the legs keep running while the arms reload. The 21st is the resting state.
- **First person.** The weapon clip covers everything, because only the arms are visible. In 21 of the 23 states, `Action_UpperBody` is still connected, but with the weight `Constant_0`, which is 0.
  This probably keeps the lower layers running, so that they are in step when the clip ends. `Sprint_Fire` is the exception and blends per bone.
- **`Action_UpperBody`** always replaces the movement below it completely.

Walking, crouching and aiming are not states. Nor is sprinting, except for its start, its stop and the one-handed sprint in first person. They are [control parameters](#control-parameters) that change how the states look.

Tachikomas and the smaller machines have a single layer. `tachikoma` and `tachikoma_Upper` have the same states.

## Examples

Requests are written `like this`, blend times in brackets.

### Reload while running

`Live|Weapon` in `base_3rd`:

1. The program sends `Reload`. From any state, the machine goes to `Reload` [0.1 s].
2. The clip plays at the speed `Reload_Playspeed`. The legs still follow `Loco_UpperBody`.
3. At 90% of the clip, the machine goes back to `Base_Upperbody` [0.275 s], and the arms follow the movement again.

If the reload is interrupted, the program sends `Cancel_Weapon`, or any other request of this machine, such as `Swap_Start`. In first person, the clip plays to its end before the machine goes back [0.225 s].

`Fire` works in the same way and goes back at 85%.

### Jump and landing

`Live|Action_UpperBody` in `base_3rd`:

1. `Jump` starts `Jump_Up` [0.1 s].
2. At the end of the clip, the machine goes to `Jump_Fall` by itself [0.3 s] and stays there. If the character only walks off an edge, `FreeFall` leads there directly.
3. `Land` starts the landing [0.1 s]. There are also `Land1` and `Land2`.
4. At the second footstep of the landing clip, before its end, the machine goes back to `OnGround` [0.225 s]. This is a condition of the type [611](#type-611).

### Shotgun reload

Shells are loaded one at a time, and only the program knows how many. So `SG_ReloadStart` and `SG_Reload` have no way out of their own. The program sends `SG_Reload_Start`, then presumably `SG_Reload` for each shell, and `SG_Reload_End`.
Only the last state goes back to `Base_Upperbody` by itself, at the end of its clip.

### Turret

The smallest useful example. The nine requests `Idle`, `Enable`, `Enable_Idle`, `Enable_Stop`, `Turn`, `Fire_Start`, `Fire_End`, `Damage` and `Death` each lead from any state to one clip.
A single transition works by itself: at the end of `Fire_Start` the machine goes to `Fire_Loop`, which repeats until `Fire_End` or another request comes.

### Result screen

The only two transitions with more than one condition are in `female_3rd_OutGame`. They lead from `Result_Idle` to `Result_Win` and to `Result_Lose`. Both have two conditions: the end of the clip, and the request `Result_Win` or `Result_Lose`.
Probably both have to be true, so that the idle clip finishes first.

### From the death clip to the ragdoll

This is about the 26 death states of the outermost machine in `base_3rd` and `female_3rd` that use [physics nodes](animation.md#physics-nodes). Each is a machine of its own. In most of them the ragdoll first follows the death clip (`SoftKey…`) and then falls freely (`Ragdoll`).
The end of the death clip is the only condition for this change. There is none for a hit, for contact with the floor or for a fixed time:

| Death states | What happens |
|---|---|
| 22, such as `Death_Head_Front1` | The request of the same name starts `SoftKey…`. When its clip has played to the end, `Ragdoll` takes over |
| `Death_CQC_Back_Bato`, `Death_CQC_Saito`, `Death_CQC_Saito_3rd` | The *ready* clip plays until the request of the same name comes, then the death clip without physics. At 75% of it, `SoftKey…` takes over. It has the same clip and starts at 75%, so the movement goes on. `Ragdoll` follows at the end |
| `Death_Fall` | The request starts `Ragdoll` at once |

- The clip under `SoftKey…` lasts from 0.27 to 2.6 seconds. This depends on the direction of the hit and on the weapon, because each set has its own clip.
- No transition leads out of a `Ragdoll` state. The character stays in it until the game sends a request that is accepted in any state, such as `Live`.
- Each network has 31 more requests with `_Key` in the name, such as `Death_Head_Front1_Key`. They play a death without any physics, mostly with clips of their own whose names end in `_Key`.
  These are usually about twice as long. The game's graphics settings have an option "Ragdoll effects", which is off in `option_def.ini`. These requests are probably used while it is off.

## Requests

A request belongs to one machine: no name is used by two machines of the same network. The names follow a pattern:

| Request | Meaning |
|---|---|
| `Forward`, `Sprint_Accel2`, `Jump`, `Reload`, `Death_Head_Front1` | Go to the state of this name |
| `…_Start`, `…_End` | Begin and end of something that the program times, such as `Install_start` and `Install_end` |
| `Cancel_Weapon`, `Cancel_Action` | Go back to the resting state of `Weapon` or `Action_UpperBody` |
| `Cancel_Weapon_IM` | The same without a blend, only in first person. `IM` probably stands for *immediate* |
| `Live` | Back from a death or a result to the living character |

The program sends the requests. Which of its rules sends which request is not known, because [it cannot be read](game-data.md#where-behaviour-is-defined).

Some names without effect are misspelt or left over, such as `walf_Left`, `Los_Femalee_5th_A` and `Death_Head_Front2_Key1`.

## Control parameters

They are nodes of the types 20 (number), 21 (position) and 22 (rotation), and hold the value with which they start. The importer does not use them.

| Parameter | Start | What it controls |
|---|---|---|
| `Zoom` | 0 | From the hip to aiming. In first person mostly with a step at 0.5 |
| `Crouch`, `Walk` | 0 | Standing or crouching, running or walking. In third person, movement clips are a grid of the two |
| `Sprint` | 0 | From running to sprinting |
| `Sprint_LR` | 0.5 | Sprinting in third person: clip `sprint_Left` at 0, straight at 0.5, `sprint_Right` at 1 |
| `Sprint_Diagonal` | 0 | The straight part of it: clip `sprint_L` at −1, `sprint` at 0, `sprint_R` at 1 |
| `Turn` | 0 | Tachikomas: turning on the spot (0) or while moving (1) |
| `Grip_Blend` | 0 | First person and lobby: clips for a weapon with a fore grip |
| `Fire_Playspeed`, `Reload_Playspeed`, `Swap_Playspeed` and others | 1 | Speed of the clips in one kind of state. This lets one clip fit weapons with different reload times |
| `GunIK_Target`, `GunIK_Weight` | (0, −2000, 150), 1 | Where the character aims and looks, in centimetres, and how strongly. See [Inverse kinematics](animation.md#inverse-kinematics), also for the next two rows |
| `Hip_Position`, `Hip_Rotation`, `HipsIK_Weight` | 0, 0, 1 | Correction of the hips |
| `IK_TargetPos`, `IK_TargetOri`, `IK_Weight` and others | 0 | First person: position of the left hand on the weapon |
| `Constant_0`, `Constant_1` | 0, 1 | Fixed values |

- Diagonal movement such as `Forward_Right` is an equal mix of two clips, forwards and right: `Constant_1` drives a blend that goes from 0 to 2.
- In third person, `Zoom` changes the body from the spine up and `Walk` the legs, so a character can aim while it walks.
- Some are connected to nothing: `AimYaw`, `AimPitch`, `Upperbody_Weight` and `Knife_Playspped` in third person, `Crouch`, `Knife_Playspeed` and `Damage_Playspeed` in first person, `Kusanagi_MVP1` and four others in `female_3rd`.

### Where the values come from

The program sets the values, and its rules cannot be read. But some columns of the [game tables](game-data.md) fit the parameters by name and by number. This is likely, but not proven:

| Parameter | Table and columns | What supports it |
|---|---|---|
| The animation set | `weapons`, `throwing`, `connector`: `anim_set` | The number of the set, starting at 0. The clips in the set carry the name of the weapon, or of a similar one: set 5 has a grenade, set 7 a knife |
| `IK_TargetPos`, `IK_SwivelOri`, `IK_SwivelAngle` | `weaponsik`: `Defalt_…` (spelled like this), and `Grip_…` and `Triangle_…` for weapons with a fore grip | Centimetres, relative to the bone `Grip`. When the character stands with an 870MCS, the clip has the hand at (22.9, 3.4, 2.6), and the table says (22.98, 3.38, 2.63). This is one of the best matches: of 69 weapons, 8 are within 1 cm and 47 within 5 cm |
| `IK_Weight` | `weaponsik`: `Reload_01` to `Reload_04`, `FastReload_01` to `FastReload_04`, `Swap_01`, `Swap_02` | Seconds in the clip at its normal speed. The hand is probably let go between 01 and 02, and held again between 03 and 04. In 66 of 75 clips, the hand is back at the weapon just then. With the times of other weapons, this would be true for 8% of the reloads and 35% of the fast ones |
| `Reload_Playspeed` | `weapons`: `reloadTime`, `fastReloadTime` | Probably the length of the clip divided by this time. The reload of the Seburo SR lasts 16 seconds in first person and 4 in third person, and the table says 3.8 for both |
| `Swap_Playspeed` | `weapons`: `changingTimeIn`, `changingTimeOut` | By name. The `Swap_Start` clip lasts 0.2 seconds and the table says 0.1, for all weapons but one |
| `Grip_Blend` | `weaponsik`: `GW_Open`, `GW_Triangle`, `GW_Grip` | By name. Values from 0 to 1 for three ways to hold the weapon |
| `Zoom`, `Crouch` | `weapons`: `aimConvTime`. `initstat`: `crouchConvTime` | By name. Probably the time from 0 to 1 |

The columns `Out_Male_…` and `Out_Female_…` of `weaponsik` have the same for the two `OutGame` networks.

## File format

All offsets are inside the [network definition](animation.md#network-definition), asset type 10. The type of a node, its parent and its lists of inputs and parameters are described [there](animation.md#network-definition).

**(T)** marks a meaning that was not found in the game's files, but by [comparing them with a tool](#where-the-meanings-come-from) for another game.

### Machine

Node type 10. The `u32` at +0x20 is the offset of another `u32`, and that one is the offset of the table below. Both count from the start of the node, the offsets in the table from the start of the table:

| Offset | Type | Field |
|---|---|---|
| +0x04 | u32 | `0x0026FFFF` |
| +0x08 | u16 | Number of the state in which it starts, counted in the list of states |
| +0x0A | u16 | Number of states. Transitions are states, too |
| +0x0C | u32 | Offset of the states |
| +0x10 | u32 | Offset of one more state for the transitions that can start anywhere. It has 0xFFFF as its node |
| +0x14 | u8 | Always 0, unknown |
| +0x16 | u16 | Number of conditions |
| +0x18 | u32 | Offset of a table with a `u32` offset per condition |

### State

28 bytes. The offsets count from the start of the state, and the lists contain `u16`:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u16 | Number of the node. The states of a machine are exactly its child nodes |
| +0x02, +0x04 | u16, u32 | Only transitions: number and offset of the list of their conditions |
| +0x08, +0x0A | u16 | Only transitions: the state they leave, or 0xFFFF for any, and the state they lead to |
| +0x0C, +0x10 | u16, u32 | Number and offset of the list of conditions of all transitions that leave the state |
| +0x14 | u16 | How many of these conditions belong to transitions that can [interrupt](#flags) another. Always 0 in the state for "anywhere" |
| +0x16, +0x18 | u16, u32 | Number and offset of the list of transitions that leave the state |

The list of states has the real states first, then the transitions. The transitions and conditions in the lists of a state are always sorted by their number. The bytes between the fields mean nothing.

All 96 machines of the 14 networks fit this layout, with 746 transitions.

### Condition

It begins with its type, a `u16`. The `u8` at +0x02 turns a condition around, so that a request must *not* come (T). It is 0 in all 748 conditions. The 32 bytes from +0x04 are always 0, probably pointers that the game fills in. The fields start at +0x24:

| Type | Transitions | True when | Fields |
|---|---|---|---|
| 601 | 562 | The game sends a request | +0x24 `u32`: number of the request |
| 603 | 166 | The state passes a fraction of its clip. Only in that moment, not from then on (T) | +0x24 `u16`: node, always the state that is left. +0x28 `u16`: 4. +0x2C `i32`: −3. +0x30 `f32`: fraction: 1 (140 times), 0.9, 0.85 or 0.75 |
| [611](#type-611) | 18 | The state is between two of its events | +0x24 `u16`: node, always the state that is left. +0x28 `u16`: 1. +0x2C `i32`: −3. +0x30 `u16`: the same node. +0x34 `u16`: 12. +0x38 `i32`: −3. +0x3C, +0x40 `f32`: from 1 to 2 |
| [607](#type-607) | 2 | Never (T) | None |

So a condition names the value that it reads: the node, the [kind of data](animation.md#kinds-of-data), and −3. Kind 4 is the played fraction. Kind 1 is the position counted in events, and kind 12 the list of the steps, which tells how many events there are.
The −3 probably says from which frame the value has to be. It cannot be the number of a frame, so it may stand for "whichever there is". It is the same in all 184 conditions of these two types. Each `u16` is followed by 0xFFFF.

The fraction of type 603 counts the part of the clip that the game plays, not seconds: it is never above 1, although the clips last from 0.2 to 6.3 seconds, and it is 1 even where a clip is only played up to 19%.

#### Type 611

It is the only way out of the six landing states `Land`, `Land1`, `Land2`, `Window_Land`, `Window_Land_A` and `Climb_land` back to `OnGround`, in each of the three player networks, and it occurs nowhere else.

The two numbers are positions counted in events: 0 is the first event of the clip, 1 the second, and the last event reaches to the end of the clip. All 18 have the range from 1 to 2, so the state is left at the second event, or at the end of a clip with only one:

- 86% of the landing clips, counted per animation set, have exactly two `Footsteps` events: one at the start and one between 9% and 90%. The character moves on after its second step, before the clip ends.
- The others have a single event that lasts for the whole clip, among them all of `Climb_land` in first person and `Window_Land_A` in `base_3rd`. There, position 1 is the end of the clip.

The numbers cannot be fractions of the clip, because one of them is 2, nor seconds, because no landing clip is longer than 0.67 seconds. The tool has the same type 611 with the same two settings.

#### Type 607

It has no fields. It occurs twice, both in `Action_UpperBody` of `base_1st`, between the upward part of a double jump and the fall: `Double_Jump_Up` to `DoubleJump_Fall`, and `Sprint_Double_Jump_Up1` to `Sprint_DoubleJump_Fall1`.

The tool knows only one condition without settings, one that is always false, and its place in the list of types fits 607. It is probably what is stored if nobody chose a condition.

This looks like an oversight. Nothing else leads to these two fall states, so they would never be shown in first person, and the upward clip of 1.2 seconds would hold its last frame until the landing. The third-person networks have the same step with type 603 at the end of the clip.

#### Types that the game does not use

These are all (T). They may help with other games that use the same middleware:

| Type | True when |
|---|---|
| 602 | An event with a certain value comes |
| 604, 605 | The state passes a position counted in events, or is in a certain event |
| 609, 616 | A control parameter is in a range, or larger or smaller than a value |
| 610 | The value of an event with a curve falls below a limit |
| 612, 613 | Physics is available, or in use |
| 614, 615 | The character has contact with the ground, or a ray hits something |
| 617 | A certain state inside a machine is active |
| 618 | An event with a duration is running |
| 619, 620 | The ragdoll moves, or is too far from its clip |

### Transition

Transitions are nodes of the types 400, 402 and 403. Their two [inputs](animation.md#network-definition) are the nodes they leave (0xFFFF for any) and lead to.

| Type | Number | Where |
|---|---|---|
| 402 | 610 | Everywhere |
| 403 | 110 | Only around the [ragdolls](#from-the-death-clip-to-the-ragdoll): into these deaths, from `SoftKey…` to `Ragdoll`, and back to `Live` |
| [400](#type-400) | 26 | Only in `Loco_UpperBody` in third person, into idle, the directions of movement, and starting and stopping a sprint. Keeps the steps of both movements together (T) |

The `u16` at +0x50 and +0x52 are the two inputs again. The [table of records](animation.md#records-of-a-node) follows at +0x54. All transitions of a type are built alike, so the fields below are always in the same place. They count from the start of the node.

#### Flags

The `u16` at +0x04 of the node:

| Flag | Transitions | Meaning |
|---|---|---|
| `0x0008` | 746 | A transition |
| `0x0200` | 486 | It can interrupt: it may start while a transition into the state it leaves is still blending (T). The files support this, because each state has a [count](#state) of just these conditions, +0x14 |
| `0x0400` | 62 | Probably: if it is interrupted by the way back to the state it came from, that state is replaced by a continued movement (T). Only together with `0x0200`, mostly in `Weapon` |
| `0x2000` | 110 | Works with physics. All of type 403 |

The [other nodes](animation.md#node-flags) have flags, too.

#### Types 402 and 403

| Offset | Type | Field |
|---|---|---|
| +0x74 | u32 | `0x003BFFFF` |
| +0x78 | f32 | Blend time in seconds |
| +0x7C | u32 | Where the next clip starts (T): 0 at the fraction in +0x80 (540 transitions), 3 at the same place between two events as the clip before it (180). See below |
| +0x80 | f32 | Start of the next clip as a fraction. 0.75 in the six [`CQC` transitions](#from-the-death-clip-to-the-ragdoll) to `SoftKey…`, 0.1 in the transition to `Walk` of `tachikoma_1st`, otherwise 0 |
| +0x84 | f32 | The same as a position counted in events (T). Always 0 |
| +0x88 | u8 | It can run backwards (T). Always 0 |
| +0x8C | u32 | How positions and rotations are blended (T). Always 0, the normal way |
| +0x90 | u8 × 3 | Stop the clip that is left, stop the next clip, blend the path along an arc (T). Always 0, so the order is unknown |
| +0x94 | u32 | Control parameter that makes it run backwards (T). Always 0xFFFFFFFF, none |
| +0x98 | u32 | State in which the next machine starts, if not in its own (T). Always 0, none |
| +0xA4 | u32 | `0x003EFFFF` |
| +0xA8 | u8 | If a state is replaced because of flag `0x0400`, the character keeps moving (T). 1 in 604 transitions |
| +0xA9 | u8 | Also blend the bones that physics moves (T). 1 in the six transitions that lead from a clip straight to a physics node, otherwise 0 |

The value 3 at +0x7C is usual where the next movement is already running and must not jump:

| The transition leads to | 0 | 3 |
|---|---|---|
| The layer below, at the end of a clip or an action | 5 | 63 |
| A physics node | 6 | 50, all from `SoftKey…` to `Ragdoll` |
| A clip that plays once | 264 | 55, of which 52 are poses for winning or losing, without a blend |
| A clip or blend that loops | 102 | 10 |

The remaining 165 lead to other machines or to a mixture of these, 163 of them with 0. The tool has five choices for this setting and does not give their numbers. That 3 is this one follows from their order and from the table.

#### Type 400

| Offset | Type | Field |
|---|---|---|
| +0x94 | u32 | `0x003CFFFF` |
| +0x98 | f32 | Blend time, counted **in events** such as steps, not in seconds (T): 0.2, once 0.16 |
| +0x9C, +0xA0 | u32 | Shift between the events of the two clips, and the event with which the next one starts (T). Always 0 |
| +0xA4, +0xA5 | u8 | Use this first event, and run backwards (T). Always 0 |
| +0xA8 | u32 | Like +0x8C above (T). Always 0 |
| +0xAC | u8 | Blend the path along an arc (T). Always 0 |
| +0xAE, +0xB0 | u16 | Control parameter that makes it run backwards (T). Always 0xFFFF, none |
| +0xB4 | u32 | Like +0x98 above (T). Always 0 |
| +0xC4, +0xC8 | u32, u8 | `0x0000FFFF`, then 1: it loops |
| +0xD4, +0xD8 | u32 | `0x0001FFFF`, then how events with a duration are mixed (T). Always 1 |
| +0xE4 | u32 | `0x003EFFFF` |
| +0xE8, +0xE9 | u8 | Like +0xA8 and +0xA9 above (T). Always 0 |

So a change of direction takes a fifth of a step, however fast the character walks. The clips fit this: nearly all that walk in one of the eight directions have exactly two `Footsteps` events, one for each foot.

### Blends

The [parameter](#control-parameters) that drives a blend is in the node's list of parameters. At which value each input is fully visible is in a record of its own:

| Node type | Offset of the record | Contents |
|---|---|---|
| 107, 108 | `u32` at +0x58, in type 108 at +0x5C | +0x04 `0x0009FFFF`, +0x08 `u32` number of inputs, +0x0C `u32` offset of an `f32` per input |
| 147 | `u32` at +0x60 | +0x04 `0x0041FFFF`, +0x08 `u16` × 2 number of columns and rows, +0x0C `u8` × 2 whether columns and rows go round, +0x10, +0x14 `u32` offsets of the `f32` values for each |
| 114 | | One record per animation set, in order: +0x04 `0x0057FFFF`, +0x08 `u16` number of inputs, +0x0A `u16` number of bones, +0x0C `u32` offset of an `f32` per bone: 0 takes the first input, 1 the second. The first record of the node is like that of type 107, with the values 0 and 1 |

The offsets in the third column count from the start of the record. The parameter of type 147 for the columns comes first in the list, then that for the rows. Type 114 has a parameter only in first person, in the `OutGame` networks and for aiming while sliding.
If columns or rows of a grid go round, there is one more value, at which the first input is fully visible again (T). Only the two grids of `Forward_Left` in `female_3rd` have this, from 0 over 1 to 2. It is probably an oversight without effect, because `Walk`, `Zoom` and `Crouch` probably stay between 0 and 1.

**Steps.** The `u32` at +0x38 of a blend shows how it treats clips of different length:

| Value | Blends | Meaning |
|---|---|---|
| 9, 10 | 165 | Keeps the steps together: each clip is played faster or slower, so that all feet come down at the same time. 114 of them are the eight directions of movement in third person |
| 7, 8 | 155 | Takes the time of one input, for example when a weapon clip is laid over a movement |

This follows from where they are used, and from the options of [the tool](#where-the-meanings-come-from). The [functions](animation.md#kinds-of-data) of the nodes agree in all 320 blends: only those with 9 and 10 calculate the position in the clip and the steps themselves. The others take both from an input.

## Reading a machine

This prints all transitions of a network. Run it from the folder of this repository:

```python
import struct, sys
sys.path.insert(0, "firstassault_importer")
from core.morpheme import _assets, _string_table

data = open(sys.argv[1], "rb").read()    # such as ...\Data\anim\GIS_turret_runtimeBinary\GIS_turret.nmb
d = next(data[at:at + size] for kind, _, at, size in _assets(data) if kind == 10)

def read(fmt, at):
    values = struct.unpack_from("<" + fmt, d, at)
    return values if len(values) > 1 else values[0]

names, requests = (_string_table(d, read("I", o)) for o in (0x6C, 0x70))
count, table = read("2I", 0x50)
nodes = {read("H", o + 6): o for o in read(f"{count}I", table)}

for number, node in nodes.items():
    if read("I", node) != 10:
        continue
    print(names.get(number) or "(outermost)")
    t = node + read("I", node + read("I", node + 0x20))
    total, states, conditions = read("H", t + 0x0A), t + read("I", t + 0x0C), t + read("I", t + 0x18)

    def state_name(i):
        return "any" if i == 0xFFFF else names[read("H", states + 28 * i)]

    for i in range(total):
        s = states + 28 * i
        why = []
        for k in range(read("H", s + 2)):
            c = t + read("I", conditions + 4 * read("H", s + read("I", s + 4) + 2 * k))
            kind = read("H", c)
            why.append(requests[read("I", c + 0x24)] if kind == 601 else
                       f"at {read('f', c + 0x30):.0%}" if kind == 603 else f"type {kind}")
        if why:
            n = nodes[read("H", s)]
            blend, unit = (read("f", n + 0x98), "events") if read("I", n) == 400 else (read("f", n + 0x78), "s")
            print(f"  {state_name(read('H', s + 8))} -> {state_name(read('H', s + 10))}: {' and '.join(why)} [{blend:.3g} {unit}]")
```

## What is not known

- What happens to a request that cannot be used at once, because the current state does not accept it or a transition has to finish first. It may be lost or kept. The first case is rare: only 33 of the 562 conditions for requests belong to a particular state. The tool has a node that can set a request and take it back, so a request probably stays set for a while (T).
- Which transition wins if two become possible at the same moment. The files give no order of importance.
- When the program sends which request, and how exactly it computes the control parameters. [Some of the numbers](#where-the-values-come-from) come from the game tables.
- The −3 in the conditions, and the fields that are always 0. They have the same value everywhere, so nothing can be compared.

## Where the meanings come from

The layout of the records, the values and all numbers were read from the files, with scripts over the 14 networks. Nothing was checked in the running game, because its servers are closed.

The files do not say what a value is called. For the meanings marked **(T)**, they were compared with [DS2AnimToolset](https://github.com/LordRadai/DS2AnimToolset), an unofficial tool for *Dark Souls II*. That game uses the same middleware, and the types of its nodes and conditions have the same numbers.
The tool lists the settings of each type. A meaning is given here if number, kind and values of the settings fit the record in this game. So it is a comparison, not proof. The two games may use different versions of the middleware.

If you want to build on this, note that the tool has no licence, and that parts of its repository carry the copyright notice of NaturalMotion, the maker of the middleware. Those parts were not read for this page, and nothing was copied.
