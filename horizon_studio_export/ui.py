"""Blender viewport and file-menu controls."""
import bpy


class HORIZON_PT_main(bpy.types.Panel):
    bl_label = 'Horizon Studio Export'
    bl_idname = 'HORIZON_PT_main'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Horizon Studio'

    def draw(self, context):
        settings = context.scene.horizon_studio_export
        layout = self.layout
        layout.prop(settings, 'scope', text='Mode')
        layout.prop(settings, 'directory')
        if settings.scope != 'INDIVIDUAL':
            layout.prop(settings, 'filename')
        layout.prop(settings, 'origin')
        geom = layout.box()
        geom.label(text='Geometry', icon='MESH_DATA')
        geom.prop(settings, 'apply_modifiers')
        geom.prop(settings, 'triangulate')
        geom.prop(settings, 'export_uvs')
        geom.prop(settings, 'export_normals')
        mat = layout.box()
        mat.label(text='Materials & Textures', icon='MATERIAL')
        mat.prop(settings, 'export_materials')
        mat.prop(settings, 'convert_png')
        out = layout.box()
        out.label(text='Output', icon='FILE_FOLDER')
        out.prop(settings, 'overwrite')
        out.prop(settings, 'write_report')
        out.prop(settings, 'validate_first')
        row = layout.row(align=True)
        row.operator('horizon_studio.validate', icon='CHECKMARK')
        row.operator('horizon_studio.export', icon='EXPORT')
        if settings.last_report:
            layout.label(text=settings.last_report[:90], icon='INFO')


def export_menu(self, context):
    self.layout.operator('horizon_studio.export', text='Horizon Studio (.usda)', icon='EXPORT')


CLASSES = (HORIZON_PT_main,)

def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.TOPBAR_MT_file_export.append(export_menu)

def unregister():
    bpy.types.TOPBAR_MT_file_export.remove(export_menu)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
