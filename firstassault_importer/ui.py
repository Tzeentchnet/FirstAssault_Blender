"""Sidebar browser (3D View > N > First Assault)."""
import bpy
from bpy.props import CollectionProperty, EnumProperty, IntProperty, PointerProperty, StringProperty

from . import animation, catalog, materials, operators, prefs
from .core.archive import GameData


class FA_Item(bpy.types.PropertyGroup):
    path: StringProperty()
    states: StringProperty()  # animations: where the game plays the clip


def refresh(browser, context):
    browser.items.clear()
    browser.index = 0
    browser.error = ""
    try:
        for label, path in catalog.entries(operators.game_data(context), browser.category):
            item = browser.items.add()
            item.name, item.path = label, path
            if browser.category == "ANIM":
                item.states = "\n".join(catalog.clip_info(path).states)
    except operators.ERRORS as exc:
        browser.error = str(exc)
    browser.loaded = browser.category


def clear_items(context):
    GameData.clear()
    animation.clear_cache()
    operators._sky_items.clear()
    b = getattr(context.window_manager, "firstassault", None)
    if b:
        b.items.clear()
        b.loaded = b.error = ""


class FA_Browser(bpy.types.PropertyGroup):
    category: EnumProperty(name="Category", items=catalog.CATEGORIES, update=refresh)
    items: CollectionProperty(type=FA_Item)
    index: IntProperty()
    loaded: StringProperty()
    error: StringProperty()


class FA_OT_refresh(bpy.types.Operator):
    bl_idname = "firstassault.refresh"
    bl_label = "Open Game Files"
    bl_description = "Read the list of assets from the game folder"

    def execute(self, context):
        b = context.window_manager.firstassault
        refresh(b, context)
        if b.error:
            self.report({"ERROR"}, b.error)
            return {"CANCELLED"}
        return {"FINISHED"}


class FA_UL_items(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        layout.label(text=item.name)

    def filter_items(self, context, data, prop):
        """Every typed word has to appear somewhere in the name or, for a clip, in its states."""
        words = self.filter_name.lower().split()
        items = getattr(data, prop)
        if not words:
            return [], []
        hit = self.bitflag_filter_item
        texts = (f"{it.name}\n{it.states}".lower() for it in items)
        return [hit if all(w in t for w in words) != self.use_filter_invert else 0 for t in texts], []


class FA_PT_browser(bpy.types.Panel):
    bl_label = "First Assault"
    bl_idname = "FA_PT_browser"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "First Assault"

    def draw(self, context):
        layout = self.layout
        b = context.window_manager.firstassault
        p = prefs.get(context)
        if not b.loaded or b.error:
            row = layout.row(align=True)
            row.prop(p, "game_dir", text="")
            row.operator("firstassault.detect", text="", icon="VIEWZOOM")
            if b.error:
                layout.label(text=b.error, icon="ERROR")
            layout.operator("firstassault.refresh", icon="FILE_REFRESH")
            return
        layout.prop(b, "category", text="")
        layout.template_list("FA_UL_items", "", b, "items", b, "index", rows=12)
        if not 0 <= b.index < len(b.items):
            return
        item = b.items[b.index]
        col = layout.column()
        col.scale_y = 1.4
        if b.category == "MAP":
            col.operator_context = "INVOKE_DEFAULT"
            col.operator("import_scene.firstassault_map", text="Import Map", icon="IMPORT").folder = item.path
        elif b.category == "ANIM":
            op = col.operator("import_scene.firstassault_animation", text="Apply to Selected", icon="IMPORT")
            op.network, op.file = item.path.rsplit("|", 1)
            states = item.states.split("\n")
            box = layout.column(align=True)
            for state in states[:3]:
                box.label(text=state.replace("|", " / "), icon="PLAY")
            if len(states) > 3:
                box.label(text=f"and {len(states) - 3} more", icon="BLANK1")
        else:
            col.operator("import_scene.firstassault_asset", text="Import", icon="IMPORT").path = item.path
        layout.label(text="Options appear in the Adjust Last Operation panel", icon="INFO")


class FA_PT_ragdoll(bpy.types.Panel):
    bl_label = "Ragdoll"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "First Assault"

    @classmethod
    def poll(cls, context):
        return operators.character(context) is not None

    def draw(self, context):
        col = self.layout.column(align=True)
        col.operator("firstassault.add_ragdoll", text=f"Go Limp at Frame {context.scene.frame_current}", icon="PHYSICS")
        col.operator("firstassault.remove_ragdoll", icon="X")


class FA_PT_lighting(bpy.types.Panel):
    bl_label = "Map Lighting"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "First Assault"

    @classmethod
    def poll(cls, context):
        return materials.baked_lighting_value() is not None

    def draw(self, context):
        col = self.layout.column()
        col.prop(materials.baked_lighting_value(), "default_value", text="Baked Lighting", slider=True)
        col.label(text="1: game lightmaps   0: Blender lights")


class FA_PT_cards(bpy.types.Panel):
    bl_label = "Camera-Facing Cards"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "First Assault"

    @classmethod
    def poll(cls, context):
        return "fa_cards" in context.scene

    def draw(self, context):
        self.layout.operator("firstassault.aim_cards", icon="CAMERA_DATA")


def menu(self, context):
    self.layout.operator(operators.FA_OT_import_file.bl_idname, text="First Assault (.nif/.kf)")


classes = (FA_Item, FA_Browser, FA_OT_refresh, FA_UL_items, FA_PT_browser, FA_PT_ragdoll, FA_PT_lighting, FA_PT_cards)


def register_ui():
    bpy.types.WindowManager.firstassault = PointerProperty(type=FA_Browser)
    bpy.types.TOPBAR_MT_file_import.append(menu)


def unregister_ui():
    bpy.types.TOPBAR_MT_file_import.remove(menu)
    del bpy.types.WindowManager.firstassault
