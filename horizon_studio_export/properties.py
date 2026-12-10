"""Persist export preferences on the Blender scene."""
import bpy
from bpy.props import BoolProperty, EnumProperty, PointerProperty, StringProperty, IntProperty


def _update_preset(self, context):
    if self.png_preset != 'CUSTOM':
        from .texture_settings import apply_preset
        apply_preset(self, self.png_preset)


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
    texture_settings_expanded: BoolProperty(name="Texture Settings", default=False)
    png_preset: EnumProperty(name="Compatibility Preset", items=[
        ('ORIGINAL', 'Original', 'Preserve original PNG properties'),
        ('HORIZON', 'Horizon Compatibility', 'RGB 8-bit sRGB non-interlaced'),
        ('GRADIENT', 'Gradient Atlas', 'RGB 8-bit original resolution, nearest resampling'),
        ('TRANSPARENCY', 'Transparency', 'RGBA 8-bit, preserve alpha'),
        ('TEST', 'Compatibility Test', '256 x 256 RGB 8-bit sRGB'),
        ('CUSTOM', 'Custom', 'Manually configured settings')], default='ORIGINAL', update=_update_preset)
    normalise_png: BoolProperty(name="Normalise PNG Textures", default=False,
                               description="Re-encode exported PNGs without touching source images")
    png_colour: EnumProperty(name="Colour Mode", items=[('PRESERVE','Preserve','Keep original'),('RGB','RGB','Discard alpha'),('RGBA','RGBA','Include alpha')], default='PRESERVE')
    png_depth: EnumProperty(name="Bit Depth", items=[('PRESERVE','Preserve','Keep original'),('8','8-bit','8-bit per channel'),('16','16-bit','16-bit per channel')], default='PRESERVE')
    png_resolution: EnumProperty(name="Resolution", items=[('ORIGINAL','Original','No resizing')] + [(str(i),str(i),f'Longest edge {i}px') for i in (32,64,128,256,512,1024,2048,4096)], default='ORIGINAL')
    png_resize_mode: EnumProperty(name="Resize Mode", items=[('ASPECT','Preserve Aspect Ratio','Fit longest edge'),('SQUARE','Square','Set width and height to resolution')], default='ASPECT')
    png_pot: EnumProperty(name="Power of Two", items=[('OFF','Disabled','No power-of-two changes'),('UP','Round Up','Round each dimension up'),('DOWN','Round Down','Round each dimension down'),('NEAREST','Nearest','Round each dimension to nearest')], default='OFF')
    png_resampling: EnumProperty(name="Resampling", items=[('NEAREST','Nearest Neighbour','Best for indexed gradients'),('BILINEAR','Bilinear','Smooth linear filtering'),('BICUBIC','Bicubic','Smooth cubic filtering')], default='NEAREST')
    png_compression: IntProperty(name="Compression", min=0, max=100, default=75, subtype='PERCENTAGE', description="Lossless zlib compression effort (not quality)")
    png_strip_metadata: BoolProperty(name="Strip Metadata", default=False)
    png_colour_space: EnumProperty(name="Colour Space", items=[('PRESERVE','Preserve','Keep embedded colour annotations'),('SRGB','sRGB','Set sRGB profile tag; does not change pixels'),('LINEAR','Linear','Set linear gamma tag; does not change pixels')], default='PRESERVE')
    png_interlaced: BoolProperty(name="Interlacing", default=False)
    texture_report: StringProperty(name="Texture Findings", default='', options={'SKIP_SAVE'})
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
