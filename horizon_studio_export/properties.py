"""Persist export preferences on the Blender scene."""
import bpy
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty


class HORIZON_PG_export_settings(bpy.types.PropertyGroup):
    directory: StringProperty(name="Export Folder", subtype='DIR_PATH', default="//Exports/HorizonStudio/")
    filename: StringProperty(name="Asset Name", default="Horizon_Asset", description="Name of a single USDA file")
    scope: EnumProperty(name="Export Mode", items=[
        ('SELECTED', "Selected Objects", "Export all selected mesh objects in one USDA"),
        ('INDIVIDUAL', "Individual Assets", "Export each selected mesh object to a separate USDA"),
        ('COLLECTION', "Active Collection", "Export mesh objects in the active collection and its children"),
        ('SCENE', "Entire Scene", "Export all mesh objects in the scene"),
    ], default='SELECTED')
    origin: EnumProperty(name="Pivot", items=[
        ('KEEP', "Preserve Position", "Keep world-space placement"),
        ('OBJECT', "Object Origin", "Place each export group at its active object's origin"),
        ('BOTTOM', "Bottom Centre", "Place group at its world-space bounding-box bottom centre"),
    ], default='KEEP')
    apply_modifiers: BoolProperty(name="Evaluate Modifiers", default=True, description="Export evaluated mesh copies (including Geometry Nodes) without changing originals")
    triangulate: BoolProperty(name="Triangulate", default=False)
    export_uvs: BoolProperty(name="UV Maps", default=True)
    export_normals: BoolProperty(name="Normals", default=True)
    export_materials: BoolProperty(name="USD Preview Materials", default=True)
    convert_png: BoolProperty(name="Convert Textures to PNG", default=True, description="Convert exported texture references to local PNG files")
    validate_first: BoolProperty(name="Validate Before Export", default=True)
    write_report: BoolProperty(name="Write Export Report", default=True)
    overwrite: BoolProperty(name="Overwrite Existing Files", default=True)
    last_report: StringProperty(name="Last Report", default="", options={'SKIP_SAVE'})


CLASSES = (HORIZON_PG_export_settings,)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.horizon_studio_export = PointerProperty(type=HORIZON_PG_export_settings)


def unregister():
    del bpy.types.Scene.horizon_studio_export
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
