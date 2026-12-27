# Character animation (morpheme)

Characters, hands, weapons, Tachikomas and drones are animated with NaturalMotion morpheme. The files are loose in `Data\anim`, one
folder per **network**:

```
Data/anim/GIS_female_3rd_runtimeBinary/
  GIS_female_3rd.nmb        skeletons, channel maps, clip list, state machine, events
  *.qsa                     clips
```

Seven of the fourteen networks:

| Network | Clips | Skeletons | For |
|---|---|---|---|
| `base_1st` | 711 | 70 | First-person hands and weapons |
| `base_3rd` | 812 | 70 | Male characters with weapons |
| `female_3rd` | 753 | 70 | Female characters with weapons |
| `base_3rd_OutGame`, `female_3rd_OutGame` | 145, 144 | 69, 68 | Menu poses |
| `tachikoma`, `tachikoma_Upper` | 39, 37 | 1 | Body and legs; arms and turret |

The others are `tachikoma_1st` (29 clips), `smalltachi` (15), `turret` (10), `DMD_DRONE` (6), `EMP` (5), `brainshield_machine` (5) and
`mon` (30), whose creatures are [not in the archives](cut-content.md#battle-wave).

All clips run at 30 frames per second. Quaternions are stored **x, y, z, w**, positions in centimetres.

## Finding the bones of a clip

A clip only has numbered **channels**. The network connects them to bones. It has a skeleton per weapon: a weapon is an **animation set**, and
every node that plays a clip has an entry for each set.

```
clip file --(clip list)--> clip number --(entry in a node)--> channel map --> bone numbers --> skeleton --> bone names
                                            |                                                    ^
                                            +--> number of the entry = animation set --(root node)
```

1,516 of the 2,741 clips serve weapons with different skeletons, so a clip can have several valid pairs of skeleton and channel map. The importer takes the
one that moves the most bones of the selected armatures. If that is a tie, the weapon named in the clip decides.

Do not choose a skeleton by its number of bones, or by how well its bone lengths suit the clip. Many skeletons have the same number of bones in another order.
That method picks a wrong one for about 130 clips, and the mistake is easy to miss: the body moves, but the legs stay stiff or the magazine does not move.

## Networks (`.nmb`)

A series of assets, each with a 40-byte header:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | `0x18` |
| +0x04 | u32 | Version, 6 |
| +0x08 | u32 | Asset type |
| +0x0C | u32 | Asset id |
| +0x10 | 16 bytes | GUID, see below |
| +0x20 | u32 | Data size |
| +0x24 | u32 | Data alignment |

The data starts at the next multiple of the alignment after the header, and the next header at the next multiple of 4 after the data.

The GUID is a random one (version 4, bytes in reading order) for 2,734 of the 3,954 assets. The exceptions are 1,194 of the 1,215 channel maps, which have
another kind of value, the lists of plug-ins, where it is 0, and the 12 `DefaultDiscreteEventTrack` fillers, where it begins with `defa000d0c0eee0e000a0000`.

| Type | Asset |
|---|---|
| 1 | Skeleton (rig) |
| 2 | Channel map |
| 3 | [Event track](#events) with moments |
| 4 | [Event track](#events) with ranges |
| 10 | [Network definition](#network-definition) |
| 13 | Clip list |
| 6 | [Physics](#physics-and-character-controller): joint limits, such as `Bip01_PelvisLimit` |
| 7 | [Character controller](#character-controller), one per skeleton |
| 12 | Names of the plug-ins, such as `acPluginPhysX2_target_LE32` |

Offsets below count from the start of the asset's data. Values that are always 0 in all files are listed, but nothing shows what they are for. Many are probably pointers that the game fills in.
Bytes that mean nothing are filled with `CD`.

**(T)** marks meanings that come from [comparing the values with a tool](state-machines.md#where-the-meanings-come-from) for another game.

**String table**, used in several places: `u32` count, size of the text, offset of the ids, offset of the text positions, offset of the
text. The three offsets count from the table itself, the positions from the start of the text.

**Skeleton**

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 8 | A rotation (quaternion) and a movement. Always none |
| +0x20 | u32 | Offset of the hierarchy: `u32` bone count, `u32` 0 (a pointer that the game fills in), `i32` parent per bone |
| +0x24 | u32 | Trajectory bone, which carries the root motion |
| +0x28 | u32 | Root bone |
| +0x2C | u32 | Offset of the string table with the bone names |
| +0x30 | u32 | Offset *b* of the bind pose |

The bind pose has a transform buffer *T* at *b* + 0x10. Positions and rotations are relative to the parent bone. All offsets count from *T*:

| Offset | Type | Field |
|---|---|---|
| +0x00, +0x04 | u32 | Size and alignment (16) of the buffer |
| +0x08 | u32 | Bone count |
| +0x10 | u32 | Number of lists, always 2 |
| +0x14 | u32 | Offset of a description per list, `u32` × 3: kind (2 positions, 6 rotations), bytes per bone (16), alignment (16) |
| +0x18 | u32 | Offset of a `u32` offset per list: the positions (f32[4] per bone) and the rotations (quaternion per bone) |
| +0x1C | u32 | Offset of a set of bones: `u32` bone count, `u32` number of words, then a bit per bone, the highest first. All bones are set |

The lists at +0x14 were understood with the help of [morpheme-formats](https://github.com/Kalmarv/morpheme-formats), a reader for the skeletons of another game. All 361 skeletons of this game fit the table.

**Channel map**

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Always 1, unknown |
| +0x04 | u32 | Offset of a set of bones: `u32` bone count, `u32` number of words, then a bit per bone, the highest first. The bones that have a channel are set |
| +0x08, +0x0C | u32 | Size and alignment (4) of the map |
| +0x10 | u32 | Offset *m* of the map |
| *m* | u32 | Number of channels |
| *m* + 4 | u16 | How many of them have a bone |
| *m* + 6 | u16 | Number of channels up to the last one that has a bone |
| *m* + 8 | u32 | 14, the offset of the bone numbers from *m* |
| *m* + 12 | u16 | Always 0 |
| *m* + 14 | u16 each | Bone number per channel. 0 means the channel is not in this skeleton |

**Clip list.** Four offsets of string tables: +0x00 file names, +0x04 formats (`qsa` or `nsa`), +0x08 source files, +0x0C take names.
The base name of the source file is the readable clip name.

### Physics and character controller

The importer builds the [ragdoll](importer.md#ragdoll) from the first of these two types. It does not read the second.

**Physics** (type 6) is the ragdoll: 17 body parts and 16 joints. Only `base_3rd` and `female_3rd` have it.

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 16 | A matrix without rotation or movement |
| +0x40 | u32 | 0, unknown |
| +0x50, +0x60 | u32 | Number and offset of the [lists of parts](#lists-of-parts-and-materials) |
| +0x54, +0x64 | u32 | Probably number and offset of something that is not used: the number is 0 |
| +0x58, +0x5C | u32 | Number and offset of the [materials](#lists-of-parts-and-materials) |
| +0x68, +0x6C | u32 | Number of body parts and of joints |
| +0x70 | u32 | Offset of the body parts, 0x80 bytes each |
| +0x74 | u32 | Offset of a table with a `u32` offset per joint |

A matrix is f32 × 16: the X, Y and Z axis and the position, each followed by a 0. The last 0 has to be read as 1 to multiply matrices.

Parts, capsules, materials and joints are built alike: the common values first, then the offset of a few more. These extra values fit settings of PhysX, the physics engine of the game. NVIDIA's reference for the
later version 3 ([bodies](https://docs.nvidia.com/gameworks/content/gameworkslibrary/physx/apireference/3.3.4/files/classPxRigidDynamic.html), [joints](https://docs.nvidia.com/gameworks/content/gameworkslibrary/physx/apireference/files/classPxD6Joint.html))
and the [numbers of version 2.8](https://www.panda3d.org/reference/cxx/physxEnums_8h_source.html) were used to compare them. The game has version 2.8.4.

#### Body parts

Each part is one bone with one capsule. The offsets that are stored in a part or a capsule count from the start of the asset's data, not from the part:

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 16 | Matrix of the part in the pose of the ragdoll, relative to the character |
| +0x40 | 28 bytes | The same in all parts: `u32` 1, 0, 0, eight unused bytes, 0, 0. Unknown |
| +0x5C | u32 | Offset of the [settings](#settings-of-a-part) |
| +0x60, +0x64, +0x68 | u32 | Offsets of three kinds of shapes. All three are the offset of the capsule |
| +0x6C, +0x70, +0x74 | u32 | Number of shapes of each kind: always 0, 0 and 1. The third kind is the capsule, the others are not used |
| +0x78 | u32 | Offset of a text, always `volume` |
| +0x7C | u32 | Offset of the name of the bone. Part 0 is `Bip01`, part 1 `Bip01_Pelvis` |

**Capsule**, 0x60 bytes:

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 16 | Matrix of the capsule, relative to the part. The capsule lies along its own Z axis, with the position in the middle |
| +0x40 | u32 | Always 0, unknown |
| +0x44 | f32 | Always 60, probably the density, from which PhysX calculates the mass. Unit unknown |
| +0x48 | u32 | 1 for the pelvis and `Bip01_Spine`, otherwise 0. Probably the number of the [material](#lists-of-parts-and-materials) |
| +0x4C | u32 | Offset of a `f32` that is always 0.01. Probably the skin width: how far two shapes may sink into each other |
| +0x50 | f32 | Radius |
| +0x54 | f32 | Height, measured between the centres of the two half spheres. The whole capsule is two radii longer |

For example, the head in `base_3rd` has a radius of 7.3 cm and a height of 7.0 cm, which makes it 21.5 cm long. In the pose of the ragdoll its capsules reach from 1 cm above the floor to 179 cm,
and in both networks only parts that are joined or listed together overlap.

##### Settings of a part

13 bytes, the same in all parts:

| Offset | Type | Value | Probably |
|---|---|---|---|
| +0x00 | f32 | −1 | How fast the part may spin. In PhysX 2.8, a negative number stands for the general limit |
| +0x04 | u32 | 4 | Solver iterations. 4 is the default of PhysX |
| +0x08 | f32 | 0.00005 | Energy below which the part comes to rest and is no longer calculated. The default of PhysX 3, before it is scaled to the size of the world |
| +0x0C | u8 | 1 | Unknown. Probably a switch, because it is a single byte |

So probably nothing was adjusted here for this game.

#### Lists of parts and materials

**List of parts**, 12 bytes: `u32` offset of the part numbers, `u32` how many there are, `u8` always 1. There are nine: (0, 1), (0, 13), (0, 15), (4, 7), (4, 10), (4, 8),
(4, 11), (0, 1, 14) and (0, 1, 16), such as `Bip01_Spine2` with the clavicles and upper arms. These are probably the parts that do not collide with each other.

**Material**, 12 bytes: two `f32` and the `u32` offset of 16 more bytes, a `f32` and three `u32`. Material 0 has 0.5, 0 and 0.25, 2, 2, 0; material 1 has 0.9, 0 and 0.7, 2, 2, 0.
The meanings are **unconfirmed**, but fit PhysX without a rest:

| Values | Probably |
|---|---|
| 0.5 and 0.9 | Friction at rest |
| 0 | Bounciness: none |
| 0.25 and 0.7 | Friction while sliding, lower than at rest, as it should be |
| 2, 2 | How friction and bounciness of two touching materials are combined. 2 means multiplied |
| 0 | Flags: none |

So the hips and the lowest part of the spine grip the floor, and all other parts slide more easily.

#### Joints

Offsets count from the start of the joint:

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 16 | Frame of the joint, relative to the parent part |
| +0x40 | f32 × 16 | Frame of the joint, relative to the child part. Its position is always 0: the joint is at the origin of the child |
| +0x80, +0x90 | f32 × 4 | The rotations of the two frames again, as quaternions |
| +0xA0 | u32 | Always 0 |
| +0xA4, +0xA8 | u32 | Numbers of the parent part and the child part |
| +0xAC | u32 | Offset of the name, always 0xE0 |
| +0xB0 | 12 bytes | Always 0 |
| +0xBC | u32 | Offset of the settings, at the next multiple of 4 after the name |
| +0xC0 | f32 | Always 0, perhaps a limit of the distance |
| +0xC4 | f32 | Swing limit around Y |
| +0xC8 | f32 | Swing limit around Z |
| +0xCC, +0xD0 | f32 | Lowest and highest twist around X |

The limits are in radians. They apply to the rotation from the frame in the parent to the frame in the child:

```
rotation = (parent part × frame at +0x80)⁻¹ × (child part × frame at +0x90)      (quaternion products)
```

At 0 the two frames coincide. That is not the pose of the ragdoll, in which the neck and the clavicles are more than 20° away from it. The limits suit the bind poses of the skeletons:
in all 140, only four joints are outside them. With Y and Z exchanged, the spine and the thighs would be outside in every skeleton.

| Joint | Around Y | Around Z | Twist |
|---|---|---|---|
| Pelvis, neck, clavicles | 5° | 5° | ±2.5° |
| Spine, Spine1 | 5° | 15°, 20° | ±2.5° |
| Spine2 | 10° | 30° | ±5° |
| Head | 15° | 40° | ±60° |
| Upper arms | 20° | 37.5°, in `female_3rd` 32.1° | ±25° |
| Thighs | 15° | 45° | ±20° |
| Forearms, calves | 5° | 5° | ±60° |

Elbows and knees are hinges around X. Their frames are turned so that ±60° covers a bend of 120°: a straight knee is at 59.9°. Animated clips are not bound by the limits.

**Settings** of the joint, the last 32 bytes. The numbers are the same in all 32 joints, so comparing joints does not show what they mean. The last column is the most likely reading, but it is **unconfirmed**:

| Offset | Type | Value | Probably |
|---|---|---|---|
| +0x00 | f32 | 1 | Limit: bounciness |
| +0x04 | f32 | 3500 | Limit: spring that pushes the joint back inside |
| +0x08 | f32 | 1 | Limit: damping of that spring |
| +0x0C | f32 | 3500 | Drive: spring that pulls the joint to a pose |
| +0x10 | f32 | 50 | Drive: damping |
| +0x14 | f32 | 10000 | Drive: the most it may push |
| +0x18 | u32 | 1 | Drive: kind, where 1 means towards a position |
| +0x1C | u32 | 0 for forearms and calves, otherwise 1 | Drive: 1 turns around all axes at once (*slerp*), 0 has separate swing and twist |

- **Order.** PhysX 2.8 describes a soft limit as restitution, spring, damping, and a drive as spring, damping, largest force. One after the other, they fit the six numbers with none left over.
  In PhysX the kind "position" and the slerp flag are both 1.
- **Size.** The springs seem to give an angular acceleration (rad/s² per radian), not a torque. Take a limb that is held out level, the [strength](#physics-nodes) of the two kinds of physics nodes, and the
  `gravity` of 1960 in [`commonstat`](game-data.md) as cm/s². The limb then sags by 1° to 3° in a `SoftKey` node, which follows a clip, and by 35° to 61° in a `Ragdoll` node, which should be limp. The mass makes no
  difference. As a torque, with the density of 60, the spring could not hold the limb at all in centimetres, and in metres even a `Ragdoll` node would hold it within 2°.
- **What stays open.** Other orders are possible. With 10,000 as the spring of the drive, for example, the limb would sag by less than 1° and by 14° to 36°.

#### Character controller

Type 7, 44 bytes: the capsule with which a character collides while it moves normally. The names come from [comparing it with a tool](state-machines.md#where-the-meanings-come-from) for another game, which has exactly as many
settings as the record has values:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Shape. Always 1, a capsule |
| +0x04 | f32 | Height, 5.6 to 269 cm |
| +0x08, +0x0C | f32 | Width and depth. Always 0, because only a box needs them |
| +0x10 | f32 | Radius, always a quarter of the height |
| +0x14 | f32 | Skin width, always 0.01 |
| +0x18 | f32 | Always 0.25, probably the highest step it can climb |
| +0x1C | f32 | Always 0, probably the force with which it pushes objects. These two could be the other way round |
| +0x20 | f32 | Steepest slope in degrees, always 45 |
| +0x24 | u8 × 4 | Colour in the editor, always `7F 7F FF 80`: light blue, half transparent |
| +0x28 | u32 | 1: visible in the editor |

All 361 are the same except for the height and radius. In centimetres, a step of 0.25 is far too low to be useful, so these are probably defaults that nobody changed.
The program seems to use values of its own: the table [`commonstat`](game-data.md) has a collision cylinder with a radius of 0.35, a height of 1.69 and a height of 1.24 when crouching, apparently in metres.

### Network definition

The network is a tree of nodes: state machines, the states in them, and in each state the nodes that play, blend and correct clips. The asset begins with node 0, the network itself, so its first 0x50 bytes are a
[node header](#node-header). Offsets in this table count from the start of the asset:

| Offset | Type | Field |
|---|---|---|
| +0x50 | u32 | Number of nodes |
| +0x54 | u32 | Offset of the node table: a `u32` offset per node |
| +0x58 | u16 | Number of animation sets |
| +0x5C, +0x64 | u32 | Offsets of two lists of nodes that are always empty. Unknown |
| +0x60 | u32 | Offset of the list of all state machines |
| +0x68 | u32 | Offset of the list of all nodes that several others use, the ones with the [flag](#node-flags) `0x0080` |
| +0x6C | u32 | Offset of the string table with the node names |
| +0x70 | u32 | Offset of the string table with the requests |
| +0x74 | u32 | Offset of the string table with the event names |
| +0x78 | u32 | Offset of a table with a `u16` per node, all 0. Unknown |
| +0x7C, +0x80 | u32 | Offsets of two tables with the functions of the program that calculate a node, see +0x24 in the [node header](#node-header). `u32` number of rows, `u32` 74, and a `u32` offset per row at +0x0C. A row has a `u32` per [kind of data](#kinds-of-data), `0xFFFFFFFF` for none |
| +0x84, +0x88 | u32 | Number of requests, and offset of a table with a `u32` offset per [request](#requests-in-the-network) |
| +0x8C, +0x90 | u32 | Number and offset of a table with a `u32` offset per type of node: `u32` type, `u8` number of records, and from +0x0C a `u8` per [kind of data](#kinds-of-data): which of the node's records has it, 0xFF for none. Types without records are missing |
| +0x94 | u32 | Number of bones of the largest skeleton |
| +0x98 | u32 | Number of control parameters |
| +0x9C | u8 × 2 | 1, 0 in the two networks with a ragdoll, otherwise 0, 1. So the first probably means "has physics" |
| +0xA0, +0xA4 | u32 | Always 0 |
| +0xA8, +0xAC | u32 | Offsets of two tables with a `u32` offset per animation set, see [Bones of all skeletons](#bones-of-all-skeletons) |

The ids in the first string table are node numbers. Many nodes are listed a second time with a short name; the first entry has the full path.
A list of nodes is a `u32` count, the `u32` offset of the numbers from the start of the list, and the numbers as `u16`.

#### Bones of all skeletons

The network numbers the names of all bones in all its skeletons, sorted by their characters. `base_3rd` has 254 different names, although no skeleton has more than 67 bones. So a bone can be found in every skeleton without comparing names:

- the table at +0xA8 has this number for each bone of a skeleton, as `u32`;
- the table at +0xAC has the opposite, the bone number for each name. 0 means that the skeleton does not have this bone, or that it is bone 0.

#### Requests in the network

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Number of the request |
| +0x04 | u32 | Kind of message. 10 is a request to state machines. Only `RigScaleChanged` has 104, which changes the size of the skeleton (T) |
| +0x08, +0x0C | u32 | Number and offset of the list of state machines that wait for it, `u16` each. The offset counts from the start of the record |

This shows at once which requests have no effect: the number is 0 for 86 of the 642. The program can probably attach values to other kinds of messages, but not to requests.

#### Kinds of data

Everything that a node can store or calculate has a number from 0 to 73. The numbers are used in three places: the functions of a node (+0x7C and +0x80 above), the order of its records (+0x90), and the [conditions](state-machines.md#condition) of a state machine that read a value. These are understood:

| Number | Data | Where |
|---|---|---|
| 1, 4 | Position in the clip: counted in events, and as a fraction | Calculated by clips, transitions of type 400 and the blends that [keep steps together](state-machines.md#blends) |
| 6 | Pose | Calculated by all nodes that play, blend or correct |
| 7 | Movement of the character | The same, but not by inverse kinematics |
| 12 | The steps that keep blends together | The nodes of 1 and 4 without the clips, and the change of speed |
| 13 | Events | Calculated by clips, blends and transitions |
| 15, in physics nodes 23 | Whether it loops | Record `0x0000` |
| 16, 41, 44 | Skeleton, ragdoll, character controller | Records `0x0014`, `0x0029`, `0x002B` |
| 17, 19 | Clip, and its event tracks | Records `0x0015`, `0x0017` |
| 18, 55 | First event, and how events with a duration are mixed | The two records `0x0001` |
| 21 | Events of all inputs | Record `0x0055` |
| 27, 28, 29 | Value: number, position, rotation | Records `0x0003` to `0x0005` |
| 32, 33 | Mirrored bones, and the shift of events | Records `0x0042`, `0x0002` |
| 34, 35 | Weights, and weights per bone | Records `0x0009` and `0x0041`, and `0x0057` |
| 36 | List of bones | Record `0x0008` |
| 37, 38 | Settings of the node, and settings per animation set | Such as `0x0026`, `0x002D`, `0x003B`, and `0x002E` |
| 45, 47 | Bones of the ragdoll, and a number per bone | Records `0x002C`, `0x0006` |
| 56 | End of a transition that is interrupted | Record `0x003E` |

All 132,945 [records](#records-of-a-node) in the 14 networks fit this. The meanings of 1 to 13 follow from the nodes that calculate them, so they are likely, not certain. The other numbers are not used by records, or not understood.

#### Node header

Offsets in a node count from the start of the node:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Type |
| +0x04 | u16 | [Flags](#node-flags) |
| +0x06 | u16 | Number of the node |
| +0x08 | u16 | Number of the parent node |
| +0x0A, +0x18 | u16, u32 | Number and offset of the list of inputs: node numbers, `u16`, 0xFFFF for none |
| +0x0C | u16 | How many inputs can be active at once: 0 for clips, 1 for state machines and corrections, 2 for transitions and most blends, 4 for a grid |
| +0x0E, +0x1C | u8, u32 | Number and offset of the list of control parameters: node numbers, `u16` followed by 0, or `0xFFFFFFFF` for none |
| +0x0F | u8 | 1 if the node has a value as its result: control parameters and smoothing nodes |
| +0x10, +0x20 | u16, u32 | Number and offset of the table of [records](#records-of-a-node) |
| +0x12 | u16 | 1 in a single node, otherwise 0. Unknown |
| +0x24, +0x26 | u16 | Rows in the two tables at +0x7C and +0x80 of the network. Nodes with the same row are calculated in the same way |
| +0x30 | u32 × 5 | Numbers of functions in the program. They are the same in all nodes of a type, except in some blends and smoothing nodes. In blends, the third (+0x38) shows if [steps are kept together](state-machines.md#blends) |

What is left up to +0x4F is always 0.

The inputs of a node are its child nodes, with one exception: the machines `Action_UpperBody` and `Loco_UpperBody` of a player network are inputs of nodes further down, and not of their parent.
This is how the [layers](state-machines.md#layers-of-a-player-character) of a character are connected.

| Type | Node |
|---|---|
| 9 | The network itself, always node 0 |
| 10 | [State machine](#state-machines) |
| 20, 21, 22 | Control parameter: number, position, rotation |
| **104** | **Plays a clip** |
| 107, 108, 147 | Blends two, three or a grid of inputs |
| 114 | Blends with a weight per bone, for example a grip over a movement |
| 105 | Removes bones from a pose. `Filter_Head` leaves only the head, taken from the aiming pose, and blends it into jumps and turns |
| 109 | Holds a single frame of its input |
| 125 | Changes the speed |
| 135 | Mirrors left and right |
| 134 | Passes its input on |
| 142 | [Smooths a control parameter](#smoothing) |
| 120, 122, 129, 150 | [Inverse kinematics](#inverse-kinematics): left hand, head, hips, aiming |
| 123 | [Physics](#physics-nodes): `Ragdoll` or `SoftKeyFrameAndActiveAnimation` |
| 400, 402, 403 | [Transition](state-machines.md#transition) between two states, with a blend time |

The control parameters and the blends they drive are described under [State machines](state-machines.md#control-parameters).

**Animation sets.** Node 0 contains one [record](#records-of-a-node) per set, in order: `u32` `0x0014FFFF`, then the `u32` asset id of its skeleton. The importer searches node 0 for
them, because the space between the records differs between networks. Set number and skeleton number are the same except in `female_3rd_OutGame`, where 69 sets share 68 skeletons.
The column `anim_set` of the table [`weapons`](game-data.md#weapons) says which set belongs to a weapon, starting at 0.

**Nodes that play a clip** (type 104):

| Offset | Type | Field |
|---|---|---|
| +0x50 | u32 | Offset of the loop record. Its byte at + 8 is 1 if the clip loops |
| +0x5C + 0x30 × *set* | u32 | Offset of the clip record of this set |
| +0x68 + 0x30 × *set* | u32 | Offset of the event record of this set |

The entries end where the loop record begins, so the number of sets is (offset of the loop record − 0x50) / 0x30.

**Clip record**

| Offset | Type | Field |
|---|---|---|
| +0x04 | u32 | `0x0015FFFF` |
| +0x10, +0x20 | f32 × 4 | Position and rotation of the character at the start of the played part. Almost always none |
| +0x30 | f32 × 4 | Total movement of the character during the clip |
| +0x40 | f32 × 4 | Total rotation of the character, a quaternion |
| +0x50 | u32 | Always 0 |
| +0x58 | u32 | Size of the channel map |
| +0x60 | u32 | Clip number |
| +0x64 | u32 | Asset id of the channel map |
| +0x68 | u8 | Clip format: 2 `.nsa`, 3 `.qsa` |
| +0x69, +0x6A, +0x7C | u8 | Three switches, always 0. One of them probably plays the clip backwards (T) |
| +0x6C, +0x70 | f32 | Start and end of the part that is played, as fractions of the clip |
| +0x74 | f32 | Duration of the whole clip in seconds |
| +0x78 | u32 | Which of the clip's tracks with moments counts the steps, starting at 0. Always `Footsteps` or the filler. Blends and transitions that keep steps together use this track, and so do conditions that [count events](state-machines.md#type-611) |

What this tells you about a clip:

- **Loops.** 927 clips loop. Names are a poor guide to this. The setting belongs to the node: 31 clips loop in one state and play once in another, such as an idle pose of which a turn uses the first moment.
  The importer calls a clip looping if any node loops it.
- **Played part.** 85 clips are longer than what the game plays. `Male_2nd_Action` lasts 13.3 seconds, of which the game uses the first 2.3%.
  If nodes differ, the importer takes the longest part among the nodes that loop, or among all if none does.
- **States.** The path of the node without its last part says when a clip plays: `Live|Weapon|Reload`, `Weapon|Sprint_Fire`. A clip can have up to 21 of them.

#### Records of a node

The table at +0x20 has 12 bytes per record: `u32` offset from the start of the node, `u32` size, `u32` alignment. Size 0 means there is none. If a node has its own values for each animation set, the table has the same number of entries
for each set, one set after the other. So the offsets of the [clip records](#network-definition) above are simply entries of this table.

A record begins with 0, then comes its kind as a `u32` at +0x04. The low half is always 0xFFFF:

| Kind | In nodes | Contents |
|---|---|---|
| `0x0000` | 104, 123, 400, blends | `u8` 1 if the node loops |
| `0x0001` | 400, blends that keep steps together | Two records, `u32` 0 and 1; type 400 has only the second. Probably the event with which to start, and how events with a duration are mixed (T) |
| `0x0002` | 135 | `u32` 0. How many events a mirrored clip is shifted (T) |
| `0x0003`, `0x0004`, `0x0005` | 20, 21, 22 | Start value of a control parameter: number, position, rotation. The first also in 123, there 1 |
| `0x0006` | 0 | +0x08 `u32` bone count, +0x0C `u32` offset of a `u8` per bone, always 1. Unknown |
| `0x0008` | 105, 135 | +0x08 `u32` count, +0x0C `u32` offset of `u32` bone numbers. Type 105 removes these bones: all but the head, though some sets of `base_3rd` also leave others, such as the right foot. Type 135 does **not** mirror them: in player networks, they are the weapon |
| `0x0009`, `0x0041`, `0x0057` | Blends | [Weights](state-machines.md#blends) |
| `0x0055` | Blends | `u8` at +0x08. 1 if the events of all active inputs count, even while one has the full weight (T). Set in 45 of the 131 blends of type 107 and 120 of the 129 of type 114 |
| `0x0014` | 0 | `u32` asset id of the skeleton |
| `0x0015`, `0x0017` | 104 | Clip and events |
| `0x0018`, `0x0019`, `0x001A`, `0x001B`, `0x001C`, `0x001D`, `0x0021`, `0x0022` | 120, 122, 129, 150 | [Inverse kinematics](#inverse-kinematics) |
| `0x0026` | 10 | [State machine](state-machines.md#machine) |
| `0x0029`, `0x002B` | 0 | `u32` asset id of the ragdoll, and of the character controller |
| `0x002C` | 0 | [Bones of the ragdoll](#bones-of-the-ragdoll) |
| `0x002D`, `0x002E` | 123 | [Physics node](#physics-nodes) |
| `0x0034` | 142 | [Smoothing](#smoothing) |
| `0x003B`, `0x003C`, `0x003E` | 400, 402, 403 | [Transition](state-machines.md#types-402-and-403) |
| `0x0042` | 0 | [Mirrored bones](#mirrored-bones) |

##### Bones of the ragdoll

Kind `0x002C`. +0x14 `u32` number of parts, +0x1C `u32` number of bones. From +0x24 there is a `u32` per bone with the number of its part, or `0xFFFFFFFF`, and then a `u32` per part with the number of its bone.
139 of the 140 animation sets have one. The last set of `female_3rd` has no ragdoll.

##### Mirrored bones

Kind `0x0042`, only in the three networks that [mirror clips](#network-definition) with nodes of type 135. Offsets count from the start of the record:

| Offset | Type | Field |
|---|---|---|
| +0x0C, +0x10 | u32 | Number and offset of the pairs that change places, 48 bytes each: two quaternions, then `u32` × 2 bone numbers, left and right |
| +0x24 | u32 | Number of all other bones, such as the spine |
| +0x28, +0x2C | u32 | Offsets of a quaternion and of a `u32` bone number for each of these |

Each bone of the skeleton is listed once. 7 sets of `base_3rd` and 9 of `female_3rd` have no pairs, so left and right do not change places there.

##### Inverse kinematics

These nodes correct the finished pose, for example so that the left hand really touches the weapon. Each has a record for the whole node and one per animation set, whose values hardly differ between the sets.
The names of the settings come from the tool (T). The bones and directions were tested with the skeletons and clips of this game. Directions are relative to the bone they belong to, and lengths are in centimetres.

**Left hand** (type 120): `IK_LeftHand` in `base_1st`, `TwoBoneIK1` in the two `OutGame` networks. It bends the arm so that the hand reaches its target, which probably comes from the [table `weaponsik`](state-machines.md#where-the-values-come-from). Record `0x001D` of a set:

| Offset | Type | Field |
|---|---|---|
| +0x08 | u32 | Last bone of the arm, always `Bip01_L_Hand`. The forearm and upper arm above it belong to it |
| +0x0C, +0x30 | u32 | 0xFFFFFFFF. Probably the other two bones, which are found through the skeleton |
| +0x10 | f32 × 3 | Axis of the elbow, (0, 0, −1) |
| +0x20 | f32 × 3 | Always 0. Probably the axis from which the elbow's direction is measured, not used |
| +0x34 | u32 | The bone that the hand follows, always `Grip`, a bone of the weapon |
| +0x38 | u8 | 1. Probably whether the axis at +0x20 is relative to the character |

Record `0x001C` of the node has seven switches from +0x20: 1, 1, 1, 0, 0, 1, 1. The tool also has seven, among them "the target is a bone". Which is which is unknown.

**Head** (type 122): `HeadLook1` in `base_3rd` and `female_3rd`. It turns the neck and head towards `GunIK_Target`. Record `0x0019` of a set:

| Offset | Type | Field |
|---|---|---|
| +0x08, +0x0C | u32 | Last and first bone, `Bip01_Head` and `Bip01_Neck` |
| +0x10 | f32 × 3 | Point from which the character looks, relative to the last bone: (−6, 10, 0) |
| +0x20 | u32 | Number of bones, 2 |
| +0x24 | u32 | Offset of the settings of the chain, see below. The direction is the line of sight |

**Aiming** (type 150): `GunAimIK1` in the same networks. It turns the spine and the right arm until the weapon points at the target, and brings the left hand along. Record `0x001B` of a set:

| Offset | Type | Field |
|---|---|---|
| +0x08 | u32 | Bone of the weapon, `Weapon_R` |
| +0x0C | u32 | Bone that the stock is held against, `Bip01_R_UpperArm` |
| +0x10 | f32 × 3 | Position of the stock, relative to the bone of the weapon: (−30, 0, 7), so 30 cm behind the grip |
| +0x20 | f32 × 3 | A point on the barrel, always 0 |
| +0x30 | f32 × 3 | Direction of the barrel, (1, 0, 0) |
| +0x40, +0x50 | f32 × 3 | Axes of the left and the right elbow, (0, 0, −1) |
| +0x60 | u32 | First bone that turns, `Bip01_Spine` |
| +0x64, +0x68 | u32 | `Bip01_L_Hand` and `Bip01_R_Hand` |
| +0x6C | f32 | −1: mostly the lower spine turns, in 118 of 140 sets. 1: mostly the bones near the weapon |
| +0x70 | u8 | 0. Probably whether the target moves along with the character |
| +0x71 | u8 | 1 if the left hand is brought along |
| +0x74 | u32 | Number of bones from the first one to the one at +0x0C, usually 6 |
| +0x78 | u32 | Offset of the settings of the chain |

Five sets in each network have no left hand: +0x64 is 0xFFFFFFFF, and `Bip01_R_Hand` takes the place of the weapon.

**Settings of the chain**, for the head and for aiming. Their offsets, also the one at +0x28, count from the start of these settings:

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 3 | Direction that is to point at the target |
| +0x10 | f32 × 3 | Up, (0, 0, 1) |
| +0x20 | u32 | Always 0, unknown |
| +0x24 | u8 × 2 | Both 1. Probably "turn as little as possible" and "stay upright" |
| +0x28 | u32 | Offset of the bones, 0x90 bytes each, from the first to the last. When aiming, the bone of the weapon follows. One unused entry closes the list |

The `f32` at +0x14 of a bone is its share of the turn. All shares of a chain add up to 1. When aiming, they change evenly along the chain. With six bones and the weapon they are 0.29, 0.24, 0.19, 0.14, 0.10, 0.05 and 0 for −1, and the reverse for 1. The head and the neck have half each.
The `u8` at +0x80 is 1, but 0 in the unused entry. All other values are the same in every bone. They are probably limits for the joints that nobody set.

**Hips** (type 129): `HipsIK1` in the same networks. It moves and turns the pelvis by `Hip_Position` and `Hip_Rotation`, and bends the legs so that the feet stay on the ground. Record `0x0022` of a set:

| Offset | Type | Field |
|---|---|---|
| +0x08 | u32 | The pelvis, `Bip01_Pelvis` |
| +0x0C | u8 | 1: the ball of the foot stays in its place, not the ankle |
| +0x10, +0x20 | f32 × 3 | Axes of the left and the right knee, (0, 0, −1) |
| +0x30, +0x40 | u32 × 4 | Bones of the left and the right leg: `Thigh`, `Calf`, `Foot`, `Toe0` |

Record `0x0021` of the node has two `f32` at +0x08, both 0.75: how far the feet turn with the hips, and how far the knees may swing to the side. The order is unknown. At +0x10 follows the direction up, and at +0x20 two switches, 0 and 1.

The node records of the head (`0x0018`) and of aiming (`0x001A`) have a `f32` 1 at +0x08, which is unknown, and switches from +0x0C: 0, 0 for the head and 1, 0, 0 for aiming.

#### Node flags

What the flags have in common was read from the 14 networks:

| Flag | Nodes that have it |
|---|---|
| `0x0001` | Nodes that play a clip (104) |
| `0x0004` | Control parameters |
| `0x0008` | [Transitions](state-machines.md#flags), which also have flags of their own: `0x0200` and `0x0400` |
| `0x0010` | State machines |
| `0x0080` | Nodes that several others use: control parameters, and `Action_UpperBody` and `Loco_UpperBody` in the player networks |
| `0x0100` | Nodes that pass on the time and the events of one input: state machines, 105, 109, 120, 122, 123, 125, 129, 134, 135, 150, and some of the blends 107 and 114 |
| `0x0020`, `0x2000` | Physics nodes (123). `0x2000` also transitions of type 403 |
| `0x1000` | Smoothing nodes (142) |
| `0x4000` | Blends (107, 108, 114, 147) |

#### Smoothing

A node of type 142 follows a control parameter with a delay. The `f32` at +0x68 is the delay in seconds: 0.1 for `Hip_Position` and `Hip_Rotation`, 0.05 or 0.1 for `GunIK_Target`.
The meaning of this value comes from [comparing it with a tool](state-machines.md#where-the-meanings-come-from) for another game. There, the output needs about ten times as long to follow a sudden change completely.

#### State machines

Nodes of type 10 decide which clip plays. Their states are their child nodes, and the transitions between them wait for a request from the program, or until a clip has played to a certain point.
How they work, how they are stored and what drives the blends is on a page of its own: [State machines](state-machines.md). It also covers the [change from a death clip to the ragdoll](state-machines.md#from-the-death-clip-to-the-ragdoll).

#### Physics nodes

`base_3rd` and `female_3rd` have 51 nodes of type 123 each, all in their 26 death states. In 25 of these, a node called `SoftKeyFrameAndActiveAnimation` first moves the ragdoll along the death clip. Then a node
called `Ragdoll` takes over, with a blend of 0.05, 0.1 or 0.2 seconds. `Death_Fall` has only the second. [What starts the change](state-machines.md#from-the-death-clip-to-the-ragdoll) is the end of the clip.

The last part of such a node, from +0xDC0, is a record of 0x40 bytes per animation set. In each node all 70 are the same:

| Offset | Type | `SoftKey…` | `Ragdoll` | Field |
|---|---|---|---|---|
| +0x04 | u32 | `0x002EFFFF` | `0x002EFFFF` | Marks the record |
| +0x08 | u8 × 2 | 1, 1 | 1, 1 | Probably two switches: the parts collide, and the limits of the joints apply (T) |
| +0x0C, +0x10 | f32 | −1 | −1 | Probably the largest acceleration, straight and turning (T). −1 means no limit |
| +0x14 | f32 | 1 | **0.02** | Strength of the [joint drives](#joints) (T). In `Ragdoll` they pull to the middle of the joint's range |
| +0x18 | f32 | 1 | 1, in `Death_Fall` 1.5 | Damping of the joint drives (T) |
| +0x1C, +0x20 | f32 | 1 | 1 | Probably how far movement from inside and a push from outside travel through the joints (T). Only for a newer PhysX than this game has |
| +0x24 | f32 | 0 | 0 | Probably how much of gravity is cancelled (T): nothing |
| +0x28, +0x2C | f32 | 3.4 × 10³⁸, π | 3.4 × 10³⁸, π | Probably the distance and the angle by which a joint may come apart before PhysX puts it back at once. The largest possible values, so this never happens |
| +0x30, +0x34 | f32 | 1, 1 | 1, **0** | Probably width and height of the [character controller](#character-controller), as a fraction (T). A capsule of height 0 is a ball: a body on the floor no longer needs a standing one |

Before it, there is one more record per node at +0xDA0:

| Offset | Type | `SoftKey…` | `Ragdoll` | Field |
|---|---|---|---|---|
| +0x04 | u32 | `0x002DFFFF` | `0x002DFFFF` | Marks the record |
| +0x08 | u8 × 6 | 1, 0, 0, 1, 0, 0 | 0, 0, 0, 0, 0, 1 | Switches. One of the first four is probably "never comes to rest" (T). Which one, and what the others do, is unknown |
| +0x10 | u32 | 2 | 1 | Unknown |
| +0x14 | u32 | 5 | 0 | Probably the kind of physics node. The tool has six kinds, which would be 0 to 5 |

**(T)** marks meanings that come from [comparing the values with a tool](state-machines.md#where-the-meanings-come-from) for another game. For a new `SoftKey…` node, it suggests 1 for six decimal numbers, 0 for gravity and no limit for the accelerations.
The record has exactly six numbers that are 1 and one that is 0. For a new `Ragdoll` node, it suggests a strength of 0.02. So the makers of the game kept nearly all defaults.

`SoftKey…` has two inputs for control parameters. They set how strongly the ragdoll is moved to the pose of the clip and how strongly the joints are driven towards it (T). Both come from `Constant_1`, so both are 1.
But the first goes through a [smoothing node](#smoothing) with a delay of 5 seconds. It probably starts at 0 and rises slowly, because smoothing a fixed value makes no sense otherwise. The clip would then have only a weak hold on the body during the whole death, which lasts 2.6 seconds at most. This is unconfirmed.

So the game's ragdoll is not completely limp: its joints keep 2% of the strength with which they follow a clip. The importer uses this for its [**Joint Stiffness**](importer.md#ragdoll).

### Events

An event record lists the event tracks of a clip. At + 4 it has `0x0017FFFF`, and at + 8 three groups for moments, curves and ranges, each with `u32` number of tracks, `u32` offset of their asset ids (from the
start of the record) and `u32` offset of their sizes. The curves are not used.

**Event track** (asset types 3 and 4):

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Number of events |
| +0x04 | u32 | 0 for moments, 2 for ranges. 1 is probably for curves |
| +0x08 | u32 | Offset of the name |
| +0x0C | u32 | A number that the author can give a track (T). 1 in seven tracks `Right`, otherwise 0. The importer does not need it |
| +0x10 | u32 | Number of the event name in the network definition |
| +0x14 | u32 | Offset of the events, 12 bytes each: `f32` start, `f32` length, `u32` user value (1 for the right foot, otherwise 0) |

Start and length are fractions of the **whole** clip, even if only a part of it is played.

| Type | Track | Length |
|---|---|---|
| 3 | Moments, such as a footstep or a step of a reload | Only the distance to the next event |
| 4 | Ranges, such as `Left` and `Right` while that foot is on the ground | A range can go past the end of the clip and continue at its beginning |

| Name | Clips | Events | Meaning |
|---|---|---|---|
| `Footsteps` | 697 | 1,390 | A foot comes down |
| `Left`, `Right` | 267 | 531 | The foot is on the ground. In looping third-person movement |
| `weapon/…`, `foley/…` | 298 | 788 | [Sound event](audio.md#events) without its group prefix |
| `Effect_…` | 39 | 46 | [Effect](effects.md), such as `Effect_3P_Death` |
| `OneHand_Left`, `OneHand_Right` | 4 | 8 | Ranges in first-person sprint clips |

Six rare names are left out of this table: `S_NPCFoot`, `Sound_Foot`, `ArmLauncher_Tier01`, `ArmLauncher_Tier02`, `Transform_Hide` and `Right_1`.

Clips without events of their own have a filler, which the importer leaves out: a track named `DefaultDiscreteEventTrack`, or `Footsteps` with one event at 0 and length 1.
That leaves 1,023 clips with events. The two `OutGame` networks have none.

### Names in a network

The names show how the program controls the animation:

| Table | Examples |
|---|---|
| Nodes, with the control parameters | `ControlParameters\|Sprint`, `ControlParameters\|AimYaw`, `Live\|Loco_UpperBody\|Forward` |
| Requests, the messages with which the program changes the state | `Reload`, `Death_Head_Front1`, `Stun_Start` |
| Events | `weapon/ar/AN-94/reload_01`, `Footsteps`, `Effect_1P_Death` |

How many nodes, states and requests each network has is listed under [State machines](state-machines.md#the-networks).

## Rotations

Rotations are stored as `v = axis × tan(angle / 4)`, which needs three numbers and has no special cases up to a full turn:

```
quaternion = (2v, 1 − |v|²) / (1 + |v|²)
```

To save bits, a rotation is split into a coarse part from one byte per axis and a fine part:

```
coarse   = tanquarter(−1 + byte × 2 / 255)
rotation = coarse × fine           (quaternion product)
```

Positions are split the same way with addition.

## Clips: `.qsa`

2,700 files. Offsets count from the start of the file.

| Offset | Type | Field |
|---|---|---|
| +0x04 | u32 | End of the constants (start of the first section) |
| +0x08 | u32 | Alignment, 16 |
| +0x0C | u32 | Format, 3 |
| +0x18 | f32 | Duration in seconds |
| +0x1C | f32 | Frames per second |
| +0x20 | u32 | Number of channels |
| +0x24 | u32 | Number of sections. 0 in 29 files, in which nothing moves |
| +0x28 | u32 | Flags. `0x1`: always set, also in the 29 files without a section. `0x100`: see "Character space" |
| +0x2C | u32 | Length of the longest of the six channel lists |
| +0x30 | u32 × 6 | Offsets of the channel lists: constant positions, constant rotations, sampled positions, sampled rotations, spline positions, spline rotations |
| +0x48 | u32 | Offset of the section table: `u32` first frame and `u32` size per section |
| +0x4C | u32 | Offset of the constants |
| +0x50 | u32 | Offset of the section offsets, one `u32` each |
| +0x54 | u32 | Offset of the root motion, 0 = none |

+0x00, +0x10, +0x14, +0x58 and +0x5C are always 0.

A channel list is a `u16` count and `u16` channel numbers. Each channel's position and rotation are in one of three forms:
**constant** for the whole clip, **sampled** with a value per frame, or a **spline** through a few keys.

**Constants**, from their offset *u*:

| Offset | Type | Field |
|---|---|---|
| +0x00 | f32 × 4 | Rotation of the bone at +0x10 relative to the character, see "Character space" |
| +0x10 | u16 | Its channel, or 0xFFFF for none |
| +0x12 | u16 | Number of channels |
| +0x14, +0x16 | u16 | Number of channels without a position, and without a rotation |
| +0x18, +0x1A | u16 | Number of constant positions and of constant rotations |
| +0x1C | f32 × 12 | Minimum and maximum of the positions, minimum and maximum of the rotations, x y z each |
| +0x4C | u32 | Always 0 |
| +0x60 | u16 × 3 each | The positions, then, at the next multiple of 4, the rotations. `value = min + u16 / 65535 × (max − min)` |

**Character space.** With flag `0x100` (1,511 files) the sampled and spline rotations are relative to the character instead of the
parent bone. Constant rotations are always relative to the parent.

In 1,463 of these files, the constants begin with the rotation of one bone relative to the character, most often `Bip01_Pelvis`, `Character_Root` or `Bip01_Neck`. This bone does not turn during the clip, and all bones that do are below it.
So the program can probably start there instead of at the root. The importer does not need this, because it goes through the whole skeleton. In the other 48 files the rotation is empty and there is no such bone.

### Sections

Long clips are cut into sections. Neighbouring sections share their boundary frame. A section begins with twenty `u16`:

| Index | Field |
|---|---|
| 0 | Size of the section |
| 1 | Number of channels |
| 2 | First frame |
| 3 | Frames |
| 4, 5 | Sampled positions, sampled rotations |
| 6 | Spline keys (knots) |
| 7, 8 | Spline positions, spline rotations |
| 9, 10, 11, 13, 14 | Bytes per row: sampled positions, sampled rotations, spline positions, spline rotation keys, spline tangents |
| 12 | Bytes of sign flags per knot |
| 15–19 | Number of ranges for the same five blocks |

At + 0x28 are minimum and maximum of the coarse positions (6 × f32), at + 0x40 of the coarse tangents. From + 0x58 there are only zeros. The data begins at + 0x9C, with every
part padded to a multiple of 4, in this order:

1. sampled positions
2. sampled rotations
3. the frame number of each knot, `u16`
4. spline positions
5. spline rotations: ranges and descriptors, sign flags, keys, then the tangents with their own ranges and descriptors

Each **block** is made of

- its **ranges**: low xyz and high xyz, 24 bytes each;
- a 9-byte **descriptor** per channel, their number rounded up to a multiple of 4: bit widths for x, y, z; coarse bytes for x, y, z; range numbers for x, y, z;
- the **rows**: for each channel x, y, z as whole numbers of the given widths, packed without gaps, lowest bit first. A row is rounded up to whole bytes.

```
fine = low[range] + number / (2^bits − 1) × (high[range] − low[range])
```

A width of 0 stands for the number 0.

**Spline positions** are cubic Bézier curves. With *k* knots there are 3*k* − 2 rows: *k* keys, then the *k* − 1 handles after each key, then
the *k* − 1 handles before the next key.

**Spline rotations** use *k* keys and 2(*k* − 1) tangents, first those leaving a key and then those arriving. A set sign flag negates the
key. The tangents *a* and *b* are half-angle rotation vectors, and for `t` from 0 to 1 between keys *p* and *q*:

```
m = log( exp(−a) · p⁻¹ · q · exp(−b) )
r = p · exp(a (1 − (1−t)³)) · exp(m (3t² − 2t³)) · exp(b t³)
```

The section size is the end of the data rounded up to a multiple of 16.

## Clips: `.nsa`

42 files of an older kind: drones, the brain shield machine and `mon`. The start of the header is the same with format 2. After it:

| Offset | Type | Field |
|---|---|---|
| +0x04 | u32 | Offset of the section, or the end of the constants if there is none |
| +0x28 | u32 | Flags. `0x1`: has a section |
| +0x2C | u32 | Length of the longest channel list |
| +0x30, +0x34 | u32 | Offsets of the constant position and rotation channel lists |
| +0x38, +0x3C | u32 | Offset of a `u32` that holds the offset of the sampled position (rotation) list |
| +0x40 | f32 × 6 | Coarse positions: base xyz and step xyz |
| +0x58, +0x5C | u32 | Number of position and rotation ranges |
| +0x60, +0x64 | u32 | Offsets of the ranges: low xyz and step xyz, 24 bytes each |
| +0x68 | u32 | Offset of the constants |
| +0x6C | u32 | Size of the section. No file has more than one |
| +0x70, +0x74, +0x78 | u32 | Offsets of the sections' first frames, of their sizes and of their offsets |
| +0x7C | u32 | Offset of the root motion, 0 = none |

**Constants:** `u32` number of positions and rotations, twelve `f32` (minimum and step of the positions, minimum and step of the rotations), and at + 0x38
two offsets from the constants to the `u16` × 3 values.

**Section:** seven `u32`: frames, positions, rotations, then offsets from the section to position data, position descriptors, rotation data and rotation
descriptors. A descriptor is six bytes: coarse xyz and range numbers xyz. `fine = low + number × step`.

- Positions are one `u32` each: x in the top 11 bits, y in the next 11, z in the low 10.
- Rotations are `u16` × 3, each frame padded to a multiple of 4.

## Root motion

Movement of the whole character, from the offset in the header:

| Offset | Type | Field |
|---|---|---|
| +0x00 | u32 | Format, the same as that of the clip |
| +0x04 | u32 | Always 0 |
| +0x08, +0x0C | u32 | Size and alignment (16) of this block. It ends with the file |
| +0x10 | f32 | Frames per second |
| +0x14 | u16 | Frames |
| +0x16 | u8, u8 | Has movement, has rotation |
| +0x18 | f32 × 12 | Position step, position start, rotation step, rotation start |
| +0x48 | u32 × 2 | Offsets of the positions (packed 11/11/10) and rotations (`u16` × 3), from this block |

`value = start + number × step`. Rotations are in the tan-quarter form.

## Example

```python
import glob, os, sys
sys.path.insert(0, "firstassault_importer")
from core.morpheme import Network, read_clip

folder = r"C:\Program Files (x86)\Steam\steamapps\common\firstassault\Data\anim\GIS_tachikoma_runtimeBinary"
net = Network(open(os.path.join(folder, "GIS_tachikoma.nmb"), "rb").read())
info = net.clips[0]
print(info.name, info.states, "loops" if info.loop else "plays once")
for event in info.events:
    print(event.name, event.start, event.length)    # length is None for a moment

clip = read_clip(open(os.path.join(folder, info.file), "rb").read(), info.name)
rig, bones = net.resolve(info, clip)                # also converts character space to parent space
for k, channel in enumerate(clip.rot_channels):
    if channel in bones:
        print(rig.names[bones[channel]], clip.rotations[0, k])
```

Reader: [`core/morpheme.py`](../firstassault_importer/core/morpheme.py)
