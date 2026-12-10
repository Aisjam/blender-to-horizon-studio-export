"""Blender to Horizon Studio Export add-on."""
bl_info = {
    "name": "Blender to Horizon Studio Export",
    "author": "Aisjam",
    "version": (0, 3, 0),
    "blender": (5, 2, 0),
    "location": "View3D > Sidebar > Horizon Studio; File > Export",
    "description": "Export USDA assets and PNG textures for Meta Horizon Studio",
    "category": "Import-Export",
}

import bpy
from . import properties, operators, texture_actions, naming_actions, ui


def register():
    properties.register()
    operators.register()
    naming_actions.register()
    texture_actions.register()
    ui.register()


def unregister():
    ui.unregister()
    texture_actions.unregister()
    naming_actions.unregister()
    operators.unregister()
    properties.unregister()

