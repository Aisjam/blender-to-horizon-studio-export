"""Preview and validate opt-in legacy material names in Blender's Horizon panel."""
from __future__ import annotations
import json
from pathlib import Path
import bpy
from .horizon_naming import analyse_material,material_name,expected_suffixes,texture_name,texture_sources,TYPE_LABELS
from .validation import candidate_objects


def _source_materials(objects):
    result={}
    for obj in objects:
        for slot in obj.material_slots:
            if slot.material:result[slot.material.name]=slot.material
    return [result[k] for k in sorted(result)]


def _overrides(settings):
    return {p.original:p.material_type for p in settings.naming_preview}


def prepare_plans(objects,settings):
    """Deterministic plan shared by preview and export. Does not alter Blender data."""
    existing=set();plans=[]
    overrides=_overrides(settings)
    for mat in _source_materials(objects):
        override=overrides.get(mat.name,'AUTOMATIC')
        if settings.material_detection=='MANUAL' and override=='AUTOMATIC':
            override=settings.manual_material_type
        result=analyse_material(mat,override)
        kind=result['kind']
        name=material_name(mat.name,kind,existing)
        textures=texture_sources(mat)
        suffixes=expected_suffixes(kind)
        exports=[texture_name(name,s) for s in suffixes]
        warning=list(result['warnings'])
        if not suffixes:
            warning.append('Packed naming not verified for this material variant')
        if not settings.pack_channels and suffixes:
            warning.append('Channel packing disabled; cannot assert a packed suffix on original images')
        if settings.pack_channels and kind in ('DOUBLE','TRANSPARENT'):
            warning.append('Secondary MEO/MESA mapping may require manual review')
        plans.append({'original':mat.name,'source_material':mat,'kind':kind,
                      'label':TYPE_LABELS[kind],'export_name':name,'base':name.split('_')[0],
                      'images':[i['name'] for i in textures],
                      'textures':exports,'suffixes':suffixes,'warnings':warning})
    return plans


def _build_preview(context,settings):
    previous=_overrides(settings)
    objects=candidate_objects(context,settings.scope)
    plans=prepare_plans(objects,settings)
    settings.naming_preview.clear()
    for plan in plans:
        item=settings.naming_preview.add()
        item.original=plan['original'];item.detected=plan['label']
        item.material_type=previous.get(item.original,'AUTOMATIC')
        item.exported=plan['export_name']
        item.image_names=', '.join(plan['images']) or '(none)'
        item.output_textures=', '.join(plan['textures']) or '(not verified)'
        item.channels=', '.join(plan['suffixes']) or 'Original USD'
        item.status='WARNING: '+plan['warnings'][0] if plan['warnings'] else 'INFO: ready'
    return plans


class HORIZON_OT_preview_naming(bpy.types.Operator):
    bl_idname='horizon_studio.preview_naming'
    bl_label='Preview Naming'
    bl_description='Preview inferred material types and proposed legacy Horizon names; does not alter Blender assets'
    def execute(self,context):
        settings=context.scene.horizon_studio_export
        if not settings.use_horizon_naming:
            self.report({'WARNING'},'Enable Use Horizon Naming Conventions first')
            return {'CANCELLED'}
        plans=_build_preview(context,settings)
        settings.naming_report=f'Previewed {len(plans)} material(s), no originals modified'
        self.report({'INFO'},settings.naming_report)
        return {'FINISHED'}


class HORIZON_OT_validate_naming(bpy.types.Operator):
    bl_idname='horizon_studio.validate_naming'
    bl_label='Validate Naming'
    bl_description='Check proposed suffixes, ambiguity, filename collisions and missing texture sources'
    def execute(self,context):
        settings=context.scene.horizon_studio_export
        if not settings.use_horizon_naming:
            self.report({'WARNING'},'Enable Use Horizon Naming Conventions first')
            return {'CANCELLED'}
        plans=_build_preview(context,settings)
        findings=[];exported=set()
        for plan in plans:
            if plan['export_name'] in exported:
                findings.append({'severity':'ERROR','material':plan['original'],'message':'Duplicate export material name'})
            exported.add(plan['export_name'])
            for warning in plan['warnings']:
                findings.append({'severity':'WARNING','material':plan['original'],'message':warning})
            for image in [s.image for s in plan['source_material'].node_tree.nodes if s.type=='TEX_IMAGE' and s.image] if plan['source_material'].use_nodes else []:
                if image.source=='FILE' and not image.packed_file:
                    original=Path(bpy.path.abspath(image.filepath,library=image.library))
                    if not original.is_file():
                        findings.append({'severity':'ERROR','material':plan['original'],'message':'Missing image: '+image.name})
        root=Path(bpy.path.abspath(settings.directory)).resolve()
        try:
            root.mkdir(parents=True,exist_ok=True)
            report={'version':'0.3.0','legacy_conventions_not_verified_in_studio':True,
                'materials':[{k:v for k,v in p.items() if k!='source_material'} for p in plans],
                'findings':findings}
            (root/'horizon_naming_validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        except OSError as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        errors=sum(f['severity']=='ERROR' for f in findings)
        warnings=sum(f['severity']=='WARNING' for f in findings)
        settings.naming_report=f'{len(plans)} material(s): {errors} errors, {warnings} warnings'
        self.report({'ERROR'} if errors else {'WARNING'} if warnings else {'INFO'},settings.naming_report)
        return {'CANCELLED'} if errors else {'FINISHED'}

CLASSES=(HORIZON_OT_preview_naming,HORIZON_OT_validate_naming)
def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
