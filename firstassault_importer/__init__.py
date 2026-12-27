"""Import Ghost in the Shell: Stand Alone Complex - First Assault Online assets into Blender."""
import bpy

from . import operators, prefs, ui

classes = (*prefs.classes, *operators.classes, *ui.classes)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    ui.register_ui()


def unregister():
    ui.unregister_ui()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    from .animation import clear_cache
    from .core.archive import GameData
    clear_cache()
    GameData.clear()
