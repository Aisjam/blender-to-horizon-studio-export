"""Blender operators for PNG preflight, standalone normalisation and test assets."""
import hashlib
import json
import re
import tempfile
from pathlib import Path

import bpy
from .validation import candidate_objects
from .texture_validation import source_textures, validate_selected_textures, finding
from .png_tools import normalise_png, parse_png, generate_test_textures
from .texture_settings import options
from .packaging import package_textures


def _save_reports(root, filename, issues):
    root.mkdir(parents=True,exist_ok=True)
    (root/filename).write_text(json.dumps({'findings':issues},indent=2),encoding='utf-8')


def _summarise(settings, issues, prefix):
    errors=sum(i['severity']=='ERROR' for i in issues)
    warnings=sum(i['severity']=='WARNING' for i in issues)
    infos=sum(i['severity']=='INFO' for i in issues)
    settings.texture_report=f'{prefix}: {errors} ERROR, {warnings} WARNING, {infos} INFO'
    for item in [i for i in issues if i['severity']!='INFO'][:5]:
        settings.texture_report+='\n'+item['severity']+': '+item['message']
    return errors,warnings


def _bytes_for_image(image):
    packed=getattr(image,'packed_file',None)
    if packed:
        return bytes(packed.data), image.name
    path=Path(bpy.path.abspath(image.filepath,library=image.library))
    if not path.is_file():
        raise FileNotFoundError(path)
    return path.read_bytes(), str(path)


def _convert_blender(image):
    # Source image is cloned by reloading to avoid changing image.filepath_raw.
    # Packed non-PNGs cannot safely reuse the source file path; unpack to scratch.
    data,source=_bytes_for_image(image)
    with tempfile.TemporaryDirectory() as tmp:
        tempdir=Path(tmp)
        suffix=Path(source).suffix or '.bin'
        src=tempdir/('input'+suffix)
        src.write_bytes(data)
        converted=tempdir/'output.png'
        copy=bpy.data.images.load(str(src),check_existing=False)
        try:
            copy.file_format='PNG'
            copy.filepath_raw=str(converted)
            copy.save()
            return converted.read_bytes()
        finally:
            bpy.data.images.remove(copy)


class HORIZON_OT_validate_textures(bpy.types.Operator):
    bl_idname='horizon_studio.validate_textures'
    bl_label='Validate Textures'
    bl_description='Inspect textures used by selected mesh materials, write a detailed JSON report'

    def execute(self,context):
        settings=context.scene.horizon_studio_export
        objects=[o for o in context.selected_objects if o.type=='MESH']
        if not objects:
            self.report({'ERROR'},'Select one or more mesh objects')
            return {'CANCELLED'}
        issues=validate_selected_textures(objects,bpy)
        root=Path(bpy.path.abspath(settings.directory)).resolve()
        try:
            _save_reports(root,'horizon_texture_validation.json',issues)
        except OSError as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        errors,warnings=_summarise(settings,issues,'Texture validation')
        self.report({'ERROR'} if errors else {'WARNING'} if warnings else {'INFO'},settings.texture_report.split('\n')[0])
        return {'FINISHED'}


class HORIZON_OT_normalise_textures(bpy.types.Operator):
    bl_idname='horizon_studio.normalise_textures'
    bl_label='Normalise Textures'
    bl_description='Create separate PNG output files for selected material images without changing originals'

    def execute(self,context):
        settings=context.scene.horizon_studio_export
        objects=[o for o in context.selected_objects if o.type=='MESH']
        images=source_textures(objects)
        if not images:
            self.report({'ERROR'},'Select meshes referencing Image Texture nodes')
            return {'CANCELLED'}
        folder=Path(bpy.path.abspath(settings.directory)).resolve()/'textures'
        folder.mkdir(parents=True,exist_ok=True)
        issues=[]
        normalized=[]
        for image in images:
            try:
                data,source=_bytes_for_image(image)
                if not data.startswith(b'\x89PNG\r\n\x1a\n'):
                    data=_convert_blender(image)
                    issues.append(finding('WARNING',image.name,'Non-PNG converted through Blender; inspect colour values'))
                result=normalise_png(data,**options(settings))
                parse_png(result)
                digest=hashlib.sha256(result).hexdigest()[:12]
                stem=re.sub(r'[^A-Za-z0-9_.-]','_',Path(image.name).stem) or 'texture'
                target=folder/f'{stem}_hs_{digest}.png'
                if target.exists() and target.read_bytes()!=result:
                    idx=2
                    while (folder/f'{stem}_hs_{digest}_{idx}.png').exists():
                        idx+=1
                    target=folder/f'{stem}_hs_{digest}_{idx}.png'
                if not target.exists():
                    target.write_bytes(result)
                normalized.append(str(target))
                issues.append(finding('INFO',image.name,'Normalised PNG: '+str(target)))
            except Exception as exc:
                issues.append(finding('ERROR',image.name,str(exc)))
        # Repackage any existing USDA exports under this export root as well.
        # This updates references only inside exported USDA; it never changes the .blend.
        root=folder.parent
        for usd in list(root.glob('*.usda')) + list(root.glob('*/*.usda')):
            try:
                pngs,usd_findings=package_textures(usd, settings.overwrite, True, options(settings))
                issues.extend(usd_findings)
                issues.append(finding('INFO',usd.name,f'Updated USDA references ({len(pngs)} PNG(s))'))
            except Exception as exc:
                issues.append(finding('ERROR',usd.name,f'Unable to update USDA: {exc}'))
        _save_reports(folder.parent,'horizon_texture_normalisation.json',issues)
        errors,warnings=_summarise(settings,issues,f'Wrote {len(normalized)} PNG(s)')
        self.report({'ERROR'} if errors else {'WARNING'} if warnings else {'INFO'},settings.texture_report.split('\n')[0])
        return {'CANCELLED'} if errors and not normalized else {'FINISHED'}


class HORIZON_OT_test_textures(bpy.types.Operator):
    bl_idname='horizon_studio.test_textures'
    bl_label='Generate Test Textures'
    bl_description='Create eight labelled RGB/RGBA 8-bit and RGB 16-bit PNG test images'

    def execute(self,context):
        settings=context.scene.horizon_studio_export
        folder=Path(bpy.path.abspath(settings.directory)).resolve()/'compatibility_tests'
        try:
            names=generate_test_textures(folder)
            settings.texture_report=f'Generated {len(names)} test textures in {folder}'
            self.report({'INFO'},f'Generated {len(names)} PNGs under compatibility_tests/')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}


CLASSES=(HORIZON_OT_validate_textures,HORIZON_OT_normalise_textures,HORIZON_OT_test_textures)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
