bl_info = {
    "name": "Live Animation Retargeting",
    "author": "Pablo Tamariz",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > Retarget",
    "description": "Interactive real-time mocap to rig retargeting with live tweaking and one-click baking",
    "warning": "",
    "doc_url": "https://github.com/PabloTamarizCajas/Blender_Live_Animation_Retargeting",
    "tracker_url": "https://github.com/PabloTamarizCajas/Blender_Live_Animation_Retargeting/issues",
    "category": "Animation",
}

# Support reloading submodules
if "bpy" in locals():
    import importlib
    if "properties" in locals():
        importlib.reload(properties)
    if "core" in locals():
        importlib.reload(core)
    if "operators" in locals():
        importlib.reload(operators)
    if "ui" in locals():
        importlib.reload(ui)

import bpy
from . import properties
from . import operators
from . import ui


def register():
    properties.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    properties.unregister()


if __name__ == "__main__":
    register()
