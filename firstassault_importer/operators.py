"""Import operators. Every option is an operator property, so all of it can be scripted."""
import os
import time

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ImportHelper

from . import animation, importer, prefs, ragdoll
from .builder import aim_cards
from .core.archive import ArchiveError, GameData
from .core.morpheme import MorphemeError
from .core.nif import NifError

ERRORS = (ArchiveError, NifError, MorphemeError, ragdoll.RagdollError, OSError, KeyError)


def game_data(context) -> GameData:
    p = prefs.get(context)
    if not p.game_dir:
        p.game_dir = prefs.detect_game()
    if not p.game_dir:
        raise ArchiveError("Set the First Assault folder in the add-on preferences first")
    return GameData.get(bpy.path.abspath(p.game_dir))


def extract_dir(context):
    p = prefs.get(context)
    if p.texture_storage != "FOLDER":
        return ""
    if not p.texture_dir:
        raise ArchiveError("Set a texture folder in the add-on preferences, or switch textures back to Pack")
    return bpy.path.abspath(p.texture_dir)


class Importer:
    """Shared run/report logic."""
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        start = time.perf_counter()
        context.window_manager.progress_begin(0, 1)
        try:
            message, warnings = self.run(context)
        except ERRORS as exc:
            self.report({"ERROR"}, str(exc) or type(exc).__name__)
            return {"CANCELLED"}
        finally:
            context.window_manager.progress_end()
        for w in warnings:
            self.report({"WARNING"}, w)
        self.report({"INFO"}, f"{message} in {time.perf_counter() - start:.2f} s")
        return {"FINISHED"}


class ModelOptions:
    structure: EnumProperty(name="Nodes", default="AUTO", items=[
        ("AUTO", "Automatic", "Armature for skinned models and weapons, objects for everything else"),
        ("ARMATURE", "Armature", "Turn every node into a bone"),
        ("OBJECTS", "Objects", "Keep the full node tree as empties; needed to apply .kf files to it")])
    lods: BoolProperty(name="Distant LODs", description="Also import the low-detail versions")
    hidden: BoolProperty(name="Hidden Geometry", description="Import meshes the game keeps hidden, such as collision helpers")
    weld: BoolProperty(name="Merge UV Seams", default=True,
                       description="Join vertices that were only split for texture coordinates. Hard edges stay split")
    animation: BoolProperty(name="Built-in Animation", default=True,
                            description="Import transform animation stored in the model file")
    billboards: BoolProperty(name="Camera-Facing Cards", default=True,
                             description="Constrain flat cards such as flames and glows to the scene camera, as in the game")
    prop_state: EnumProperty(name="Breakable Props", default="INTACT", items=[
        ("INTACT", "Intact", ""), ("CRACKED", "Cracked", ""), ("BROKEN", "Breaking", "Animated debris"),
        ("ALL", "All States", "Every state at once")])

    def model_options(self, path=""):
        breakable = path.lower().startswith("worldenv/")
        return importer.Options(structure=self.structure, lods=self.lods, hidden=self.hidden, weld=self.weld,
                                animation=self.animation, billboards=self.billboards,
                                prop_state=self.prop_state if breakable else "ALL")

    def draw_model_options(self, col):
        for p in ("structure", "prop_state", "weld", "animation", "billboards", "lods", "hidden"):
            col.prop(self, p)


def held_by(context):
    ob = context.active_object
    if ob and ob.parent and ob.type != "ARMATURE":
        ob = ob.parent
    return ob if ob and ob.type == "ARMATURE" and ob.select_get() and importer.socket_bone(ob, "Weapon_R") else None


def select(objects, active):
    bpy.context.view_layer.update()  # objects made a moment ago cannot be selected before this
    for ob in bpy.context.view_layer.objects.selected:
        ob.select_set(False)
    for ob in objects:
        if ob.name in bpy.context.view_layer.objects:
            ob.select_set(True)
    if active is not None:
        bpy.context.view_layer.objects.active = active


class FA_OT_import_asset(Importer, ModelOptions, bpy.types.Operator):
    bl_idname = "import_scene.firstassault_asset"
    bl_label = "Import First Assault Asset"
    bl_description = "Import a model from the game archives with its materials and loose parts"

    path: StringProperty(name="Archive Path", description="For example model/ActorGhost/Motoko/Motoko_A/Motoko_A_TPS.nif")
    head_parts: EnumProperty(name="Head Parts", default="HAIR", items=[
        ("NONE", "None", ""), ("HAIR", "Hair", ""), ("ALL", "Hair and Goggles", "")])
    parts: EnumProperty(name="Weapon Parts", default="MATCHING", items=[
        ("NONE", "None", "Weapon body only"),
        ("MATCHING", "Barrel and Magazine", "The parts made for this weapon"),
        ("ALL", "With Silencer", "Everything made for this weapon")])
    hold: BoolProperty(name="Put in Selected Character's Hand", default=True,
                       description="Attach a weapon to the right hand of the selected character or first-person hands")

    def run(self, context):
        game = game_data(context)
        if not game.exists(self.path):
            raise ArchiveError(f"Not in the game archives: {self.path!r}")
        holder = held_by(context) if self.hold and self.path.lower().startswith("weapon/") else None
        s = importer.Session(game, self.model_options(self.path), extract_dir(context))
        res = importer.import_model(s, self.path, head_parts=self.head_parts, parts=self.parts, hold_with=holder)
        if not any(o.type == "MESH" for o in res.objects):
            s.warnings.append("No visible geometry in this file; try Hidden Geometry")
        # keep the character selected too, so the next clip drives both
        select([*res.roots, *([holder] if holder else [])], holder or (res.roots[0] if res.roots else None))
        return f"{res.name}: {sum(o.type == 'MESH' for o in res.objects)} meshes", s.report()

    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        low = self.path.lower()
        if low.startswith("model/"):
            col.prop(self, "head_parts")
        if low.startswith("weapon/"):
            col.prop(self, "parts")
            col.prop(self, "hold")
        self.draw_model_options(col)


_sky_items = []


def sky_items(self, context):
    if not _sky_items:
        items = [("AUTO", "Automatic", "The sky the game uses for this level"), ("NONE", "None", "")]
        try:
            items += [(p, p.rsplit("/", 1)[-1].rsplit(".", 1)[0].removeprefix("world_sky_").upper(), "")
                      for p in importer.sky_textures(game_data(context))]
        except ERRORS:
            return items
        _sky_items[:] = items  # Blender needs these strings to stay alive
    return _sky_items


class FA_OT_import_map(Importer, bpy.types.Operator):
    bl_idname = "import_scene.firstassault_map"
    bl_label = "Import First Assault Map"
    bl_description = "Import a level: geometry, lightmaps, placed props and sky"

    folder: StringProperty(name="Map Folder", description="For example map/FixedMap/Fix_Downtown")
    props: BoolProperty(name="Props", default=True, description="Place the breakable props as instances")
    event_props: BoolProperty(name="Seasonal Props", description="Also place the holiday event objects")
    prop_state: EnumProperty(name="Breakable Props", default="INTACT", items=[
        ("INTACT", "Intact", ""), ("CRACKED", "Cracked", ""), ("BROKEN", "Debris", "")])
    collision: BoolProperty(name="Collision Meshes", description="Import the collision and sound volumes, hidden")
    sky: EnumProperty(name="Sky", items=sky_items)
    light: BoolProperty(name="Character Light", default=True,
                        description="Add the level's character light as a sun that ignores the level itself. Its direction is not in the game data")
    weld: BoolProperty(name="Merge UV Seams", default=True)
    display: BoolProperty(name="Set View Transform to Standard", default=True,
                          description="Show the textures as authored instead of through AgX")

    def run(self, context):
        game = game_data(context)
        s = importer.Session(game, importer.Options(weld=self.weld, prop_state=self.prop_state), extract_dir(context))
        prefix = self.folder.replace("\\", "/").strip("/").lower() + "/"
        arc = game.archive(prefix.split("/", 1)[0]) if prefix != "/" else None
        if arc is None or not any(k.startswith(prefix) for k in arc.entries):
            raise ArchiveError(f"Not a map folder: {self.folder!r}")
        root, stats = importer.import_map(s, self.folder, props=self.props, event_props=self.event_props,
                                          collision=self.collision, sky=self.sky or "AUTO", light=self.light)
        if self.display:
            importer.setup_scene()
        select([], None)
        return f"{root.name}: {stats['meshes']} meshes, {stats['props']} props", s.report()

    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        for p in ("props", "event_props", "prop_state", "sky", "light", "collision", "weld", "display"):
            col.prop(self, p)


def target_armatures(context):
    """Selected armatures plus whatever they hold."""
    picked = []
    for ob in context.selected_objects or ([context.active_object] if context.active_object else []):
        while ob is not None and ob.type != "ARMATURE":
            ob = ob.parent
        if ob is not None and ob not in picked:
            picked.append(ob)
    for ob in list(picked):
        picked += [c for c in ob.children_recursive if c.type == "ARMATURE" and c not in picked]
    return picked


class FA_OT_import_animation(Importer, bpy.types.Operator):
    bl_idname = "import_scene.firstassault_animation"
    bl_label = "Import First Assault Animation"
    bl_description = "Apply a clip to the selected armature and the weapon it holds"

    network: StringProperty(name="Network", description="Path of the .nmb file")
    file: StringProperty(name="Clip File", description=".qsa or .nsa file name")
    keep_proportions: BoolProperty(name="Keep Model Proportions", default=True,
                                   description="Use the model's bone lengths instead of the ones stored with the clip")
    root_motion: BoolProperty(name="Root Motion", default=True, description="Include movement of the character's origin")
    markers: BoolProperty(name="Event Markers", default=True,
                          description="Mark footsteps, sounds and effects on the action. To see them, turn on "
                                      "Marker > Show Pose Markers in the Action Editor")
    game_range: BoolProperty(name="Range Used in Game", default=True,
                             description="Some clips are longer than the part the game plays. The action's range is set "
                                         "to that part; the other keyframes are kept")
    set_range: BoolProperty(name="Set Scene Range", default=True,
                            description="Match the scene's frame range and frame rate (30 fps) to the clip")

    @classmethod
    def poll(cls, context):
        if target_armatures(context):
            return True
        cls.poll_message_set("Select an imported armature first")
        return False

    def run(self, context):
        if self.set_range:
            context.scene.render.fps, context.scene.render.fps_base = 30, 1.0
        arms = target_armatures(context)
        limp = [ragdoll.remove(a) for a in arms]  # it was made for the clip these had until now
        network = self.network
        if not os.path.isfile(network):  # allow just the file name
            from .core.morpheme import find_networks
            want = os.path.basename(network).lower()
            network = next((p for p in find_networks(game_data(context).data_dir)
                            if os.path.basename(p).lower() == want), network)
        action, matched = importer.import_clip(arms, network, self.file, keep_proportions=self.keep_proportions,
                                               root_motion=self.root_motion, markers=self.markers,
                                               game_range=self.game_range)
        if action is None:
            raise MorphemeError("None of the clip's bones exist on the selected armature")
        if self.set_range:
            animation.set_scene_range(action)
        return (f"{action.name}: {matched} bones on {len(arms)} armature(s), "
                f"{len(action.pose_markers)} event markers{', ragdoll removed' if any(limp) else ''}"), []


def character(context):
    """The selected third-person character, also if only its weapon is selected."""
    for arm in target_armatures(context):
        while arm is not None:
            if arm.type == "ARMATURE" and ragdoll.is_character(arm):
                return arm
            arm = arm.parent
    return None


class FA_OT_add_ragdoll(Importer, bpy.types.Operator):
    bl_idname = "firstassault.add_ragdoll"
    bl_label = "Add Ragdoll"
    bl_description = ("Let the selected character go limp at the current frame, with the body parts and joints the game uses. "
                      "Replaces a ragdoll it already has")

    frame: IntProperty(name="Release Frame", options={"SKIP_SAVE"},
                       description="Until this frame the character follows its animation. "
                                   "At least four frames after the start of the simulation")
    length: IntProperty(name="Length", default=150, min=1, soft_max=600,
                        description="Frames after the release. The scene's range is extended if it is shorter")
    mass: FloatProperty(name="Weight", default=70, min=1, soft_max=300, unit="MASS",
                        description="Weight of the whole character. The parts get their share by volume")
    stiffness: FloatProperty(name="Joint Stiffness", default=2, min=0, max=100, precision=1, subtype="PERCENTAGE",
                             description="How strongly the joints pull back to the middle of their range. The game probably "
                                         "uses 2%. 0% turns their springs and damping off")
    floor: BoolProperty(name="Floor", default=True,
                        description="Add a floor at the character's origin, which renders do not show. Turn it off if the scene has its own "
                                    "passive rigid bodies")

    @classmethod
    def poll(cls, context):
        if character(context):
            return True
        cls.poll_message_set("Select an imported third-person character first")
        return False

    def run(self, context):
        arm = character(context)
        frame = self.frame if self.properties.is_property_set("frame") else context.scene.frame_current
        held = [c for c in arm.children_recursive if c.type == "ARMATURE"]
        doll, bones = ragdoll.choose(arm, ragdoll.load(game_data(context).data_dir))
        self.frame = ragdoll.build(arm, doll, bones, held, frame, self.mass, self.length, self.floor, self.stiffness / 100)
        select([arm, *held], arm)
        return f"{arm.name} goes limp at frame {self.frame}. Play from frame {context.scene.frame_current}", []


class FA_OT_remove_ragdoll(Importer, bpy.types.Operator):
    bl_idname = "firstassault.remove_ragdoll"
    bl_label = "Remove Ragdoll"
    bl_description = "Delete the ragdoll of the selected character and give it its animation back"

    @classmethod
    def poll(cls, context):
        arm = character(context)
        return arm is not None and ragdoll.TAG in arm

    def run(self, context):
        arm = character(context)
        ragdoll.remove(arm)
        return f"Ragdoll of {arm.name} removed", []


class FA_OT_import_file(Importer, ModelOptions, ImportHelper, bpy.types.Operator):
    bl_idname = "import_scene.firstassault_nif"
    bl_label = "Import First Assault NIF"
    bl_description = "Import an extracted .nif, or apply a .kf sequence to the selected objects"

    filename_ext = ".nif"
    filter_glob: StringProperty(default="*.nif;*.kf", options={"HIDDEN"})
    files: bpy.props.CollectionProperty(type=bpy.types.OperatorFileListElement, options={"HIDDEN", "SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        if self.directory and self.files:  # dropped into the viewport
            return self.execute(context)
        return ImportHelper.invoke(self, context, event)

    def run(self, context):
        try:
            game = game_data(context)
        except ERRORS:
            game = None  # loose files still work, with the textures beside them
        s = importer.Session(game, self.model_options(), extract_dir(context))
        paths = [os.path.join(self.directory, f.name) for f in self.files if f.name] or [self.filepath]
        count, roots = 0, []
        for path in paths:
            if path.lower().endswith(".kf"):
                targets = kf_targets(context)
                if not targets:
                    raise NifError("Select the model this .kf belongs to first (import it with Nodes: Objects)")
                acts = importer.import_kf(s, path, targets)
                if not acts:
                    s.warnings.append(f"{os.path.basename(path)}: no node names match the selection")
                count += len(acts)
            else:
                roots += importer.import_model(s, path).roots
                select(roots, roots[0] if roots else None)
                count += 1
        return f"{count} item(s)", s.report()

    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        self.draw_model_options(col)


class FA_OT_aim_cards(bpy.types.Operator):
    bl_idname = "firstassault.aim_cards"
    bl_label = "Aim at Active Camera"
    bl_description = "Make every imported camera-facing card in this scene follow the scene's current camera"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        if context.scene.camera:
            return True
        cls.poll_message_set("The scene has no camera")
        return False

    def execute(self, context):
        self.report({"INFO"}, f"{aim_cards(context.scene)} card(s) follow {context.scene.camera.name}")
        return {"FINISHED"}


def kf_targets(context):
    arms = target_armatures(context)
    if arms:
        return arms[0]
    out = {}
    for ob in context.selected_objects:
        while ob.parent:
            ob = ob.parent
        for o in (ob, *ob.children_recursive):
            if "fa_node" in o:
                out.setdefault(o["fa_node"], o)
    return out


class FA_FH_nif(bpy.types.FileHandler):
    bl_idname = "FA_FH_nif"
    bl_label = "First Assault NIF"
    bl_import_operator = "import_scene.firstassault_nif"
    bl_file_extensions = ".nif;.kf"

    @classmethod
    def poll_drop(cls, context):
        return context.area and context.area.type == "VIEW_3D"


classes = (FA_OT_import_asset, FA_OT_import_map, FA_OT_import_animation, FA_OT_import_file, FA_OT_add_ragdoll,
           FA_OT_remove_ragdoll, FA_OT_aim_cards, FA_FH_nif)
