# Materials and textures

A mesh gets its look from three places in the [NIF](nif.md): the **material name** on the `NiMesh`, which selects the game shader;
the inherited **properties** (`NiTexturingProperty`, `NiMaterialProperty`, `NiAlphaProperty`, `NiStencilProperty`); and named
**extra data** that sets shader parameters.

## Textures

Images are DDS or TGA files in the archives. 133 are embedded in models as `NiPixelData`: pixel format (0 RGB, 1 RGBA, 4 DXT1,
5 DXT3, 6 DXT5), then a table of mip levels (width, height, offset), then the pixels. The importer puts a DDS header in front of them.

| Suffix | Slot | Contents |
|---|---|---|
| `_D` | base | Colour, and opacity in alpha |
| `_N` | normal | Tangent-space normal map. Green points down (DirectX style), so Blender needs it inverted |
| `_S` | gloss | Specular colour |
| `_E`, `_G` | glow | Light the surface emits |
| `_C` | shader map 0 | Mask: red = specular power ÷ 255, green = ambient occlusion, blue = reflection, alpha = smoothness (not used by the importer) |
| `_V` | shader map 1 | Red = where the weapon colour is painted |
| | shader maps 3, 4 | Pattern maps, usually the mask again. Not used by the importer |

The importer goes by slot, not by suffix. The suffixes are the naming habit of the game's artists and have exceptions.

## Shaders

| Material name | Used for | Imported as |
|---|---|---|
| *(none)* | Fixed-function meshes: simple props, effects | Map group (below); emission if additive |
| `CustomMaterial` | Map geometry | Map group with lightmap |
| `WeaponMaterial` | Characters, weapons, Tachikomas | Principled BSDF with mask |
| `WeaponColorMaterial` | The same with a paint colour | Principled BSDF with mask and paint |
| `MaterialMaskValue`, `DissolveMaterial` | Variants with the same mask | Principled BSDF with mask |
| `WGStandardMaterial`, `WGStandardColorMaterial` | Weapons and some models: no mask, the second with a paint colour | Principled BSDF, with paint |
| `SoftParticlesMaterial`, `SoftParticlesExMaterial`, `SoftParticlesExSpriteMaterial` | Flames, smoke, beams | Emission. The game does not light them |
| others, such as `ScopeMaterial` | Special cases | Principled BSDF with whatever textures there are |

### Parameters

`NiFloatExtraData` and `NiColorExtraData` on the mesh:

| Name | Effect in the importer |
|---|---|
| `Specular_Value` | Specular level, limited to 1 |
| `Glow_Value` | Multiplies the glow map |
| `Reflact_Value` *(sic)* | Reflection strength. Half of it, times the mask's blue, becomes Metallic |
| `g_AOPower` | How strongly the mask's green darkens the base colour |
| `g_Normal_Value` | Normal strength on maps, limited to 1 |
| `g_WeaponChgColor` | RGBA paint colour. `mix(base, colour, mask red × colour alpha)` |
| `Diffuse_Value` | Not applied |
| `Fresnel_...`, `g_Rim...`, `BackLight_...`, `g_CubeMap...` | Rim light and reflection settings. Not applied |
| `SpriteXCount`, `SpriteYCount`, `SpriteSPF` | Columns, rows and timing of a flip-book texture. Not imported |

### Specular power to roughness

The mask stores a Blinn-Phong exponent. Blender uses GGX roughness. The **FA Specular Power** node group converts it:

```
roughness = (2 / (red * 255 + 2)) ^ 0.25
```

### Lightmaps

Map meshes keep the baked light in the slot Gamebryo calls *detail*, mapped with the second UV set. The game computes
`base × lightmap × 2` on gamma-encoded values. Blender works on linear values, where the factor 2 becomes 2^2.2 ≈ 4.59.

Every map material uses one shared node group, **FA Map Surface**. Its *Baked Lighting* value fades between the game's result (1)
and a normal lit surface (0), which is why one slider relights a whole level.

## Property fields

### NiTexturingProperty

A `u16` of flags and a `u32` slot count, then for each slot a `u8` "present" and, if set, a texture description.
The slots in order: base, dark, detail, gloss, glow, bump, normal, parallax, decal 0–3. *Bump* has 24 more bytes and *parallax* 4.
Shader maps follow: a `u32` count, and for each a `u8` "present", a texture description and its `u32` number.

| Texture description | |
|---|---|
| i32 | `NiSourceTexture` block |
| u16 | Flags. Bits 0–7: UV set. Bits 12–15: wrapping, 0 = clamp both axes |
| u16 | Anisotropy (file versions from 20.5.0.4) |
| u8 | Has a transform. If set: translation (2 × f32), scale (2 × f32), rotation, `u32` method, centre (2 × f32) |

*Dark* multiplies the base colour. Rotation of the UV transform is not applied by the importer.

### NiAlphaProperty

`u16` flags and a `u8` test threshold.

| Bits | Meaning |
|---|---|
| 0 | Blending on |
| 1–4, 5–8 | Source and destination factor. Destination 0 (one) means additive |
| 9 | Alpha test on |
| 10–12 | Test function. The importer always uses "greater than" |

### NiStencilProperty

Bits 10–11 of the flags are the draw mode: 3 shows both sides. Other surfaces are imported with backface culling.

### NiMaterialProperty

Ambient, diffuse, specular and emissive colour (3 × f32 each), glossiness and alpha. The colours only matter when a mesh has no
base texture or no shader; alpha multiplies the opacity.

Many effects have alpha 0 and fade in with a `NiAlphaController`. Fades are not imported, so the importer uses the highest
opacity of the fade for files in an `effect` or `WorldObjFx` folder. On other models such fades are warning flashes over a solid surface, and stay invisible.

Code: [`materials.py`](../firstassault_importer/materials.py), [`textures.py`](../firstassault_importer/textures.py)
