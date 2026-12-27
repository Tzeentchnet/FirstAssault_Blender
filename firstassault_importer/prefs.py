"""Add-on preferences and game folder detection."""
import os
import re

import bpy
from bpy.props import EnumProperty, StringProperty

GAME_DIR = os.path.join("steamapps", "common", "firstassault")


def detect_game() -> str:
    """Look through Steam's library list for an installed copy."""
    roots = [os.path.join(os.environ.get(v, ""), "Steam") for v in ("ProgramFiles(x86)", "ProgramFiles")]
    roots += [os.path.expanduser("~/.steam/steam"), os.path.expanduser("~/.local/share/Steam")]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.insert(0, winreg.QueryValueEx(key, "SteamPath")[0])
    except (ImportError, OSError):
        pass
    for root in list(roots):
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8") as f:
                roots += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
        except OSError:
            pass
    for root in roots:
        path = os.path.join(root, GAME_DIR)
        if os.path.isfile(os.path.join(path, "Data", "model.dat")):
            return os.path.normpath(path)
    return ""


class FA_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    def _changed(self, context):
        from . import ui
        ui.clear_items(context)

    game_dir: StringProperty(name="Game Folder", subtype="DIR_PATH", update=_changed,
                             description="First Assault install folder (the one that contains Data)")
    texture_storage: EnumProperty(
        name="Textures", default="PACK",
        items=[("PACK", "Pack in .blend", "Keep the original DDS/TGA data inside the .blend; nothing is written to disk"),
               ("FOLDER", "Extract to Folder", "Write the originals to a folder and link them. Blender can then keep them "
                                               "compressed on the GPU, which helps on whole maps")])
    texture_dir: StringProperty(name="Texture Folder", subtype="DIR_PATH")

    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        row = col.row(align=True)
        row.prop(self, "game_dir")
        row.operator("firstassault.detect", text="", icon="VIEWZOOM")
        col.prop(self, "texture_storage")
        if self.texture_storage == "FOLDER":
            col.prop(self, "texture_dir")


class FA_OT_detect(bpy.types.Operator):
    bl_idname = "firstassault.detect"
    bl_label = "Find First Assault"
    bl_description = "Search the Steam libraries for the game"

    def execute(self, context):
        path = detect_game()
        if not path:
            self.report({"WARNING"}, "First Assault was not found in any Steam library")
            return {"CANCELLED"}
        get(context).game_dir = path
        return {"FINISHED"}


def get(context=None) -> FA_Preferences:
    return (context or bpy.context).preferences.addons[__package__].preferences


classes = (FA_Preferences, FA_OT_detect)
