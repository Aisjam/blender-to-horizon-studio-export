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
        box = layout.box()
        row = box.row(align=True)
        row.prop(settings, 'texture_settings_expanded', text='Texture Settings', icon='TRIA_DOWN' if settings.texture_settings_expanded else 'TRIA_RIGHT', emboss=False)
        if settings.texture_settings_expanded:
            box.prop(settings, 'png_preset')
            box.prop(settings, 'normalise_png')
            col = box.column(align=True)
            col.enabled = settings.normalise_png
            for key in ('png_colour','png_depth','png_resolution','png_resize_mode',
                        'png_pot','png_resampling','png_compression','png_strip_metadata',
                        'png_colour_space','png_interlaced'):
                col.prop(settings, key)
        # Horizon material naming is nested under Texture Settings, and fully opt-in.
        if settings.texture_settings_expanded:
            naming=box.box()
            naming.prop(settings,'naming_expanded',text='Horizon Texture Naming',
                icon='TRIA_DOWN' if settings.naming_expanded else 'TRIA_RIGHT',emboss=False)
            if settings.naming_expanded:
                naming.prop(settings,'use_horizon_naming')
                ncol=naming.column(align=True)
                ncol.enabled=settings.use_horizon_naming
                ncol.prop(settings,'material_detection')
                if settings.material_detection=='MANUAL':ncol.prop(settings,'manual_material_type')
                for prop in ('rename_exported_materials','rename_exported_textures',
                             'pack_channels','update_usda_references'):
                    ncol.prop(settings,prop)
                nr=ncol.row(align=True)
                nr.operator('horizon_studio.preview_naming',text='Preview Naming',icon='VIEWZOOM')
                nr.operator('horizon_studio.validate_naming',text='Validate Naming',icon='CHECKMARK')
                for item in settings.naming_preview:
                    mp=ncol.box()
                    mp.label(text=item.original,icon='MATERIAL')
                    mp.prop(item,'material_type',text='Override')
                    mp.label(text='Detected: '+item.detected[:50])
                    mp.label(text='Proposed: '+item.exported[:50])
                    mp.label(text='Source: '+item.image_names[:65])
                    mp.label(text='PNG: '+item.output_textures[:65])
                    mp.label(text='Channels: '+item.channels[:65])
                    mp.label(text='Status: '+item.status[:65])
                if settings.naming_report:ncol.label(text=settings.naming_report[:100],icon='INFO')
        row = box.row(align=True)
        row.operator('horizon_studio.validate_textures' , text='Validate Textures', icon='CHECKMARK')
        row.operator('horizon_studio.normalise_textures', text='Normalise Textures', icon='IMAGE_DATA')
        box.operator('horizon_studio.test_textures', text='Generate Test Textures', icon='FILE_IMAGE')
        if settings.texture_report:
            for line in settings.texture_report.split('\n')[:8]:
                box.label(text=line[:96], icon='INFO')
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

