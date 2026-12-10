"""Blender to Horizon Studio Export add-on."""
bl_info = {
    "name": "Blender to Horizon Studio Export",
    "author": "Aisjam",
    "version": (0, 1, 0),
    "blender": (5, 2, 0),
    "location": "View3D > Sidebar > Horizon Studio; File > Export",
    "description": "Export USDA assets and PNG textures for Meta Horizon Studio",
    "category": "Import-Export",
}

import bpy
from . import properties, operators, ui


def register():
    properties.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    properties.unregister()
