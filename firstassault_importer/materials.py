"""Node materials that follow the game's Shader Model 3 material programs.

Characters and weapons (``WeaponMaterial`` family)
    base ``_D``, normal ``_N``, specular colour ``_S``, glow ``_E``/``_G`` and a mask ``_C``:
    R = Blinn-Phong power / 255, G = ambient occlusion, B = reflection, A = smoothness.
    ``_V`` red is the paint mask for the weapon colour.
Maps (``CustomMaterial``)
    ``base * lightmap * 2`` plus specular and glow, multiplied in gamma space.
"""
from __future__ import annotations

import bpy

LIGHTMAP_GAIN = 2.0 ** 2.2  # the shader's "x 2" happens on gamma-encoded colour
MAP_GROUP = "FA Map Surface"
EFFECT_FOLDERS = {"effect", "worldobjfx"}
PAINTED = ("WeaponColorMaterial", "WGStandardColorMaterial")
MASKED = ("WeaponMaterial", "WeaponColorMaterial", "MaterialMaskValue", "DissolveMaterial")


# ---------------------------------------------------------------- node helpers

def _socket(sockets, name, kind):
    return next(s for s in sockets if s.name == name and s.type == kind)


class Tree:
    """Small layer over a node tree that lays nodes out by column."""

    def __init__(self, tree):
        self.t = tree
        self.rows: dict[int, int] = {}

    def node(self, kind, col, height=300, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        y = self.rows.get(col, 0)
        n.location = (col * 260, -y)
        self.rows[col] = y + height
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def mix(self, col, mode, a, b, fac=1.0):
        n = self.node("ShaderNodeMix", col, 250, data_type="RGBA", blend_type=mode)
        fs = _socket(n.inputs, "Factor", "VALUE")
        for sock, v in ((fs, fac), (_socket(n.inputs, "A", "RGBA"), a), (_socket(n.inputs, "B", "RGBA"), b)):
            self.put(sock, v)
        return _socket(n.outputs, "Result", "RGBA")

    def math(self, col, op, a, b=None):
        n = self.node("ShaderNodeMath", col, 180, operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif sock.type == "RGBA":
            v = tuple(v) if hasattr(v, "__len__") else (v, v, v)
            sock.default_value = v if len(v) == 4 else (*v, 1.0)
        else:
            sock.default_value = v


def _group(name, inputs, outputs, build):
    g = bpy.data.node_groups.get(name)
    if g:
        return g
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    for direction, items in (("INPUT", inputs), ("OUTPUT", outputs)):
        for label, kind, *default in items:
            s = g.interface.new_socket(label, in_out=direction, socket_type=kind)
            if default:
                s.default_value = default[0]
                if kind == "NodeSocketFloat":
                    s.min_value, s.max_value = 0.0, max(1.0, default[0])
            elif kind == "NodeSocketVector" and direction == "INPUT":
                s.hide_value = True
    t = Tree(g)
    i, o = t.node("NodeGroupInput", -3), t.node("NodeGroupOutput", 4)
    build(t, i.outputs, o.inputs)
    return g


def normal_group():
    """Tangent-space normal map; the game's green channel points down (DirectX)."""
    def build(t, i, o):
        sep = t.node("ShaderNodeSeparateColor", -2)
        t.link(i["Color"], sep.inputs[0])
        com = t.node("ShaderNodeCombineColor", 0)
        t.link(sep.outputs[0], com.inputs[0])
        t.link(t.math(-1, "SUBTRACT", 1.0, sep.outputs[1]), com.inputs[1])
        t.link(sep.outputs[2], com.inputs[2])
        nm = t.node("ShaderNodeNormalMap", 1)
        t.link(com.outputs[0], nm.inputs["Color"])
        t.link(i["Strength"], nm.inputs["Strength"])
        t.link(nm.outputs[0], o[0])
    return _group("FA Normal", [("Color", "NodeSocketColor", (0.5, 0.5, 1, 1)), ("Strength", "NodeSocketFloat", 1.0)],
                  [("Normal", "NodeSocketVector")], build)


def roughness_group():
    """Blinn-Phong exponent (mask red x 255) to GGX roughness: (2 / (n + 2)) ^ 0.25."""
    def build(t, i, o):
        p = t.math(-1, "MULTIPLY_ADD", i[0], 255.0)
        p.node.inputs[2].default_value = 2.0
        t.link(t.math(1, "POWER", t.math(0, "DIVIDE", 2.0, p), 0.25), o[0])
    return _group("FA Specular Power", [("Power", "NodeSocketFloat", 0.12)], [("Roughness", "NodeSocketFloat")], build)


def map_group():
    """One group shared by every map material, so one slider relights a whole level."""
    def build(t, i, o):
        baked = t.node("ShaderNodeValue", -1, 120, name="Baked Lighting", label="Baked Lighting")
        baked.outputs[0].default_value = 1.0
        lit = t.mix(-1, "MULTIPLY", i["Base Color"], i["Lightmap"])
        em = t.node("ShaderNodeEmission", 0, 160)
        t.link(lit, em.inputs[0])
        em.inputs[1].default_value = LIGHTMAP_GAIN
        pbr = t.node("ShaderNodeBsdfPrincipled", 0, 700)
        t.link(i["Base Color"], pbr.inputs["Base Color"])
        t.link(i["Specular"], pbr.inputs["Specular Tint"])
        t.link(i["Normal"], pbr.inputs["Normal"])
        pbr.inputs["Roughness"].default_value = 0.6
        mix = t.node("ShaderNodeMixShader", 1)
        t.link(baked.outputs[0], mix.inputs[0])
        t.link(pbr.outputs[0], mix.inputs[1])
        t.link(em.outputs[0], mix.inputs[2])
        glow = t.node("ShaderNodeEmission", 1)
        t.link(i["Glow"], glow.inputs[0])
        add = t.node("ShaderNodeAddShader", 2)
        t.link(mix.outputs[0], add.inputs[0])
        t.link(glow.outputs[0], add.inputs[1])
        t.link(add.outputs[0], o[0])
    neutral = 0.5 ** 2.2  # no lightmap: base colour unchanged
    return _group(MAP_GROUP, [("Base Color", "NodeSocketColor", (0.8, 0.8, 0.8, 1)),
                              ("Lightmap", "NodeSocketColor", (neutral, neutral, neutral, 1)),
                              ("Specular", "NodeSocketColor", (0, 0, 0, 1)),
                              ("Glow", "NodeSocketColor", (0, 0, 0, 1)), ("Normal", "NodeSocketVector")],
                  [("Surface", "NodeSocketShader")], build)


def baked_lighting_value():
    g = bpy.data.node_groups.get(MAP_GROUP)
    n = g and g.nodes.get("Baked Lighting")
    return n.outputs[0] if n else None


# ------------------------------------------------------------------- materials

UV = ("UVMap", "UVMap.001", "UVMap.002", "UVMap.003")


class Materials:
    def __init__(self, textures):
        self.tex = textures
        self._cache: dict[tuple, bpy.types.Material] = {}

    def get(self, nif, mesh, path, props, is_map=False, num_uvs=1, has_color=False):
        """Material for a NiMesh; ``props`` are its own and inherited NiProperties by type."""
        kind = mesh.materials[mesh.active_material] if 0 <= mesh.active_material < len(mesh.materials) else ""
        texturing, alpha = props.get("NiTexturingProperty"), props.get("NiAlphaProperty")
        mat = props.get("NiMaterialProperty")
        stencil = props.get("NiStencilProperty")
        extra = nif.extra(mesh)
        maps = {}
        for table in (texturing.maps, texturing.shader_maps) if texturing else ():
            for slot, desc in table.items():
                src = nif.block(desc.source)
                if src is not None and src.type != "NiSourceCubeMap" and (src.file or src.pixels >= 0):
                    maps[slot] = (src, desc.flags & 0xF0FF, desc.transform)
        two_sided = bool(stencil and stencil.draw_mode == 3)
        blend = (alpha.src_blend, alpha.dst_blend) if alpha and alpha.blend else None
        test = alpha.threshold / 255 if alpha and alpha.test else None
        opacity = _opacity(nif, mat, not EFFECT_FOLDERS.isdisjoint(path.replace("\\", "/").lower().split("/")))
        tint = tuple(extra.get("g_WeaponChgColor", ())) if kind in PAINTED else ()
        numbers = tuple(round(float(extra.get(k, d)), 4) for k, d in
                        (("Diffuse_Value", 1), ("Specular_Value", 1), ("Glow_Value", 1), ("Reflact_Value", 0),
                         ("g_AOPower", 0), ("g_Normal_Value", 1)))
        flat = tuple(mat.diffuse) if mat and "base" not in maps else None
        lightmapped = is_map and kind in ("", "CustomMaterial")
        glowing = tuple(mat.emissive) if mat and not kind else (0, 0, 0)
        colored = has_color and not kind
        key = (path.rsplit("/", 1)[0], kind, lightmapped, two_sided, blend, test, round(opacity, 3), tint, numbers,
               flat, glowing, colored, num_uvs,
               tuple(sorted(((str(s), (m[0].file or f"{path}#{m[0].index}").lower(), m[1], _tkey(m[2]))
                             for s, m in maps.items()))))
        if key in self._cache:
            return self._cache[key]
        base = maps.get("base")
        label = (base[0].file or base[0].name if base else mesh.name) or "material"
        m = bpy.data.materials.new(label.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0])
        self._cache[key] = m
        m["fa_shader"] = kind or "fixed function"
        m.use_backface_culling = not two_sided and blend is None
        if blend:
            m.surface_render_method = "BLENDED"
            m.use_backface_culling = not two_sided
            m.show_transparent_back = False
        m.node_tree.nodes.clear()
        t = Tree(m.node_tree)
        ctx = _Ctx(t, nif, path, self.tex, maps, num_uvs)
        out = t.node("ShaderNodeOutputMaterial", 6)

        rgb = ctx.color("base")
        if rgb is None:
            rgb = (*flat, 1) if flat else (0.8, 0.8, 0.8, 1)
        dark = ctx.color("dark")
        if dark is not None:
            rgb = t.mix(1, "MULTIPLY", rgb, dark)
        a = ctx.alpha("base")
        if colored:
            vc = t.node("ShaderNodeVertexColor", -2, layer_name="Color")
            rgb = t.mix(1, "MULTIPLY", rgb, vc.outputs[0])
            a = t.math(1, "MULTIPLY", a, vc.outputs[1]) if a is not None else vc.outputs[1]
        glow = ctx.color("glow")
        if glow is not None and numbers[2] != 1 and kind:
            glow = t.mix(1, "MULTIPLY", glow, (numbers[2],) * 3)
        additive = blend is not None and blend[1] == 0
        if kind.startswith("SoftParticles") or (additive and not kind and "detail" not in maps):
            # flames, smoke, beams: unlit in the game, so they must not react to Blender's lights
            surface = self._light_only(t, rgb, glow)
        elif lightmapped or not kind:
            surface = self._map(t, ctx, rgb, glow, glowing, numbers)
        else:
            surface = self._character(t, ctx, kind, rgb, glow, numbers, tint)
        if additive:
            if a is not None or opacity < 1:
                fac = t.math(3, "MULTIPLY", a, opacity) if a is not None else opacity
                surface = self._fade(t, 4, fac, surface, None)
            add = t.node("ShaderNodeAddShader", 5)
            t.link(surface, add.inputs[0])
            t.link(t.node("ShaderNodeBsdfTransparent", 4).outputs[0], add.inputs[1])
            surface = add.outputs[0]
        elif blend or test is not None:
            fac = a if a is not None else 1.0
            if test is not None:
                fac = t.math(3, "GREATER_THAN", fac, test)
                if blend and a is not None:
                    fac = t.math(3, "MULTIPLY", fac, a)
            if blend and opacity < 1:
                fac = t.math(3, "MULTIPLY", fac, opacity)
            surface = self._fade(t, 5, fac, surface, True)
        t.link(surface, out.inputs[0])
        return m

    @staticmethod
    def _fade(t, col, fac, surface, transparent):
        mix = t.node("ShaderNodeMixShader", col)
        t.put(mix.inputs[0], fac)
        if transparent:
            t.link(t.node("ShaderNodeBsdfTransparent", col - 1).outputs[0], mix.inputs[1])
        t.link(surface, mix.inputs[2])
        return mix.outputs[0]

    @staticmethod
    def _light_only(t, rgb, glow):
        em = t.node("ShaderNodeEmission", 3)
        t.put(em.inputs[0], rgb if glow is None else t.mix(2, "ADD", rgb, glow))
        return em.outputs[0]

    @staticmethod
    def _map(t, ctx, rgb, glow, glowing, numbers):
        g = t.node("ShaderNodeGroup", 3, node_tree=map_group())
        t.put(g.inputs["Base Color"], rgb)
        lm = ctx.color("detail")
        if lm is not None:
            t.link(lm, g.inputs["Lightmap"])
        spec = ctx.color("gloss")
        if spec is not None:
            t.link(spec, g.inputs["Specular"])
        if glow is not None:
            t.link(glow, g.inputs["Glow"])
        elif any(glowing):
            t.put(g.inputs["Glow"], t.mix(2, "MULTIPLY", rgb, glowing))
        nrm = ctx.color("normal", data=True)
        if nrm is not None:
            n = t.node("ShaderNodeGroup", 2, node_tree=normal_group())
            t.link(nrm, n.inputs[0])
            n.inputs[1].default_value = min(numbers[5], 1.0)
            t.link(n.outputs[0], g.inputs["Normal"])
        return g.outputs[0]

    @staticmethod
    def _character(t, ctx, kind, rgb, glow, numbers, tint):
        b = t.node("ShaderNodeBsdfPrincipled", 4, 700)
        paint = ctx.color(1, data=True) if tint and len(tint) == 4 and tint[3] > 0 else None
        if paint is not None:  # lerp(base, colour, mask * colour alpha)
            sep = t.node("ShaderNodeSeparateColor", 0)
            t.link(paint, sep.inputs[0])
            rgb = t.mix(1, "MIX", rgb, tuple(c ** 2.2 for c in tint[:3]), t.math(0, "MULTIPLY", sep.outputs[0], tint[3]))
        mask = ctx.color(0, data=True) if kind in MASKED else None
        if mask is not None:
            sep = t.node("ShaderNodeSeparateColor", 0)
            t.link(mask, sep.inputs[0])
            r = t.node("ShaderNodeGroup", 2, node_tree=roughness_group())
            t.link(sep.outputs[0], r.inputs[0])
            t.link(r.outputs[0], b.inputs["Roughness"])
            if numbers[4] > 0:
                rgb = t.mix(2, "MULTIPLY", rgb, sep.outputs[1], min(numbers[4], 1.0))
            if numbers[3] > 0:  # reflection strength; the cube maps themselves are not used
                m = t.math(2, "MULTIPLY", sep.outputs[2], numbers[3] * 0.5)
                m.node.use_clamp = True
                t.link(m, b.inputs["Metallic"])
        else:
            b.inputs["Roughness"].default_value = 0.6
        t.put(b.inputs["Base Color"], rgb)
        spec = ctx.color("gloss")
        if spec is not None:
            t.link(spec, b.inputs["Specular Tint"])
            b.inputs["Specular IOR Level"].default_value = min(numbers[1], 1.0)
        nrm = ctx.color("normal", data=True)
        if nrm is not None:
            n = t.node("ShaderNodeGroup", 3, node_tree=normal_group())
            t.link(nrm, n.inputs[0])
            t.link(n.outputs[0], b.inputs["Normal"])
        if glow is not None:
            t.link(glow, b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = 1.0
        return b.outputs[0]


def _opacity(nif, mat, is_effect):
    """Opacity without its animation. Effects that fade in start at 0, so those get their peak instead.

    On other models such fades are warning flashes over a solid surface, which stay invisible.
    """
    if mat is None or mat.alpha >= 0.01 or not is_effect:
        return mat.alpha if mat else 1.0
    for c in nif.controllers(mat):
        if c.type == "NiAlphaController":
            keys = getattr(nif.block(getattr(nif.block(c.interpolator), "data", -1)), "keys", None)
            return min(float(keys[1].max()), 1.0) if keys else 1.0  # no keys: a .kf drives it
    return mat.alpha


def _tkey(tr):
    return None if tr is None else (*tr.translation, *tr.scale, tr.rotation)


class _Ctx:
    """Texture nodes of one material, created on first use."""

    def __init__(self, t, nif, path, textures, maps, num_uvs):
        self.t, self.nif, self.path, self.tex, self.maps, self.num_uvs = t, nif, path, textures, maps, num_uvs
        self.nodes = {}

    def _node(self, slot, data=False):
        if slot in self.nodes:
            return self.nodes[slot]
        node = None
        if slot in self.maps:
            src, flags, transform = self.maps[slot]
            uv = flags & 0xFF
            if src.pixels >= 0:
                img = self.tex.embedded(self.nif, src, self.path, not data)
            else:
                img = self.tex.image(src.file, self.path, not data)
            if img is not None:
                node = self.t.node("ShaderNodeTexImage", -1, 290, image=img, label=str(slot))
                node.extension = "EXTEND" if flags >> 12 == 0 else "REPEAT"  # clamp both axes, or wrap
                co = None
                if 0 < uv < self.num_uvs:
                    uvn = self.t.node("ShaderNodeUVMap", -3, 290, uv_map=UV[uv])
                    co = uvn.outputs[0]
                if transform is not None:
                    mp = self.t.node("ShaderNodeMapping", -2, 380, name=f"{slot} transform")
                    if co is None:
                        co = self.t.node("ShaderNodeUVMap", -3, 290, uv_map=UV[0]).outputs[0]
                    self.t.link(co, mp.inputs[0])
                    s, tr = transform.scale, transform.translation
                    mp.inputs["Scale"].default_value = (s[0], s[1], 1)
                    # the V axis is flipped on import
                    mp.inputs["Location"].default_value = (tr[0], 1 - s[1] - tr[1], 0)
                    co = mp.outputs[0]
                if co is not None:
                    self.t.link(co, node.inputs[0])
        self.nodes[slot] = node
        return node

    def color(self, slot, data=False):
        n = self._node(slot, data)
        return n.outputs[0] if n else None

    def alpha(self, slot):
        n = self._node(slot)
        return n.outputs[1] if n else None
