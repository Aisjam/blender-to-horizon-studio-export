"""Export workflow for Meta Horizon Studio."""
import json
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import bpy
from mathutils import Vector
from .validation import candidate_objects, check_objects
from .packaging import package_textures, SharedTexturePool
from .texture_settings import options
from .texture_validation import validate_selected_textures
from .naming_actions import prepare_plans
from .usd_naming import process_stage


def safe_name(name):
    return re.sub(r'[^a-zA-Z0-9_.-]', '_', name.strip()) or 'Horizon_Asset'


@contextmanager
def temporary_export_objects(context, source_objects, settings):
    """Create evaluated mesh copies and remove them, restoring user selection.

    Geometry Nodes instances are evaluated by to_mesh where supported. Complex
    instance-only results may need Realize Instances in the node tree.
    """
    original_selected = list(context.selected_objects)
    original_active = context.view_layer.objects.active
    staging = bpy.data.collections.new('HORIZON_TEMP_EXPORT')
    context.scene.collection.children.link(staging)
    copies = []
    temp_meshes = []
    material_copies = []
    material_plan = []
    source_to_temp = {}
    if settings.use_horizon_naming and settings.export_materials and settings.update_usda_references:
        material_plan = prepare_plans(source_objects,settings)
    plans_by_name = {p['original']:p for p in material_plan}
    try:
        depsgraph = context.evaluated_depsgraph_get()
        for source in source_objects:
            evaluated = source.evaluated_get(depsgraph) if settings.apply_modifiers else source
            mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=depsgraph) if settings.apply_modifiers else source.data.copy()
            temp_meshes.append(mesh)
            obj = bpy.data.objects.new(source.name, mesh)
            obj.matrix_world = source.matrix_world.copy()
            staging.objects.link(obj)
            copies.append(obj)
            if material_plan:
                for idx,mat in enumerate(mesh.materials):
                    if mat is None:continue
                    if mat.name not in source_to_temp:
                        cloned=mat.copy()
                        cloned.name='HSPTmpMaterial'+str(len(source_to_temp)+1)
                        source_to_temp[mat.name]=cloned
                        material_copies.append(cloned)
                        plans_by_name[mat.name]['temporary']=cloned.name
                    mesh.materials[idx]=source_to_temp[mat.name]
        if copies and settings.origin != 'KEEP':
            if settings.origin == 'OBJECT':
                origin = source_objects[0].matrix_world.translation.copy()
            else:
                world_corners = [obj.matrix_world @ Vector(corner) for obj in copies for corner in obj.bound_box]
                origin = Vector(((min(c.x for c in world_corners) + max(c.x for c in world_corners)) / 2,
                                 (min(c.y for c in world_corners) + max(c.y for c in world_corners)) / 2,
                                 min(c.z for c in world_corners)))
            for obj in copies:
                transform = obj.matrix_world.copy()
                transform.translation -= origin
                obj.matrix_world = transform
        bpy.ops.object.select_all(action='DESELECT')
        for obj in copies:
            obj.select_set(True)
        if copies:
            context.view_layer.objects.active = copies[0]
        yield copies, material_plan
    finally:
        for obj in copies:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in temp_meshes:
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(staging)
        for mat in material_copies:
            if mat.users==0:bpy.data.materials.remove(mat)
        bpy.ops.object.select_all(action='DESELECT')
        for obj in original_selected:
            if obj.name in bpy.data.objects:
                try:
                    obj.select_set(True)
                except RuntimeError:
                    pass
        if original_active and original_active.name in bpy.data.objects:
            try:
                context.view_layer.objects.active = original_active
            except RuntimeError:
                pass


def _export_staged(context, source_objects, outfile, settings):
    with temporary_export_objects(context, source_objects, settings) as (_, naming_plans):
        result = bpy.ops.wm.usd_export(
            filepath=str(outfile),
            check_existing=False,
            selected_objects_only=True,
            export_animation=False,
            export_hair=False,
            export_uvmaps=settings.export_uvs,
            rename_uvmaps=True,
            export_normals=settings.export_normals,
            export_materials=settings.export_materials,
            export_subdivision='TESSELLATE',
            generate_preview_surface=settings.export_materials,
            generate_materialx_network=False,
            convert_world_material=False,
            export_textures_mode='NEW',
            overwrite_textures=settings.overwrite,
            relative_paths=True,
            export_meshes=True,
            export_lights=False,
            export_cameras=False,
            export_curves=False,
            export_points=False,
            export_volumes=False,
            triangulate_meshes=settings.triangulate,
            convert_scene_units='METERS',
            export_custom_properties=False,
            use_instancing=False,
        )
        if 'FINISHED' not in result or not outfile.is_file():
            raise RuntimeError(f"Blender did not create {outfile.name}")
    converted = []
    issues = []
    # Use a separate, isolated folder for processed textures. A normalised
    # image can keep its original name even if its raw exported bytes differ.
    texture_folder = 'textures'
    if settings.convert_png or settings.normalise_png:
        texture_folder = 'packaged_textures'
        converted, issues = package_textures(outfile, settings.overwrite,
                                            settings.normalise_png, options(settings),
                                            texture_folder=texture_folder)
    errors = [f for f in issues if f['severity'] == 'ERROR']
    if errors:
        raise RuntimeError('PNG export validation failed: ' + '; '.join(f['message'] for f in errors))
    naming_findings=[]
    naming_manifest=[]
    if settings.use_horizon_naming and settings.export_materials:
        if settings.update_usda_references:
            try:
                naming_findings,naming_manifest=process_stage(outfile,naming_plans,settings,texture_folder=texture_folder)
            except ImportError:
                naming_findings=[{'severity':'WARNING','message':'OpenUSD Python bindings unavailable: naming skipped safely'}]
            except Exception as exc:
                # Do not silently claim naming succeeded. Original USD was exported;
                # leave it intact and report an integration failure.
                naming_findings=[{'severity':'ERROR','message':f'USD material naming failed: {exc}'}]
                raise RuntimeError(naming_findings[0]['message']) from exc
        else:
            naming_findings=[{'severity':'WARNING','message':'USD Reference Updates disabled; material and texture renaming skipped'}]
    return {'file': str(outfile), 'objects': [o.name for o in source_objects],
            'horizon_naming':naming_manifest,'naming_findings':naming_findings,
            'png_converted': converted, 'texture_findings': issues,
            'warnings': [f['message'] for f in issues if f['severity'] == 'WARNING']+[f['message'] for f in naming_findings if f['severity'] in ('WARNING','ERROR')]}


def export_once(context, source_objects, outfile, settings, texture_pool=None):
    """Export in isolation, then publish with shared texture dependencies."""
    outfile.parent.mkdir(parents=True, exist_ok=True)
    if outfile.exists() and not settings.overwrite:
        raise FileExistsError(f"File already exists: {outfile.name}")
    if texture_pool is None:
        texture_pool = SharedTexturePool(outfile.parent)
    with tempfile.TemporaryDirectory(prefix='.horizon_export_', dir=outfile.parent) as temp:
        staged = Path(temp) / outfile.name
        asset = _export_staged(context, source_objects, staged, settings)
        names = texture_pool.publish(staged, outfile, settings.overwrite)
    asset['file'] = str(outfile)
    # The stage may have created intermediate PNGs that no longer have a
    # reference after optional channel packing. Only report published files.
    asset['png_converted'] = list(dict.fromkeys(
        names[name] for name in asset['png_converted'] if name in names))
    for entry in asset['horizon_naming']:
        if entry['texture'] in names:
            entry['texture'] = names[entry['texture']]
    return asset


def individual_asset_names(objects):
    """Avoid overwrites when differently named objects sanitise to the same name."""
    used = set()
    reserved = {safe_name(obj.name).casefold() for obj in objects}
    for obj in objects:
        base = safe_name(obj.name)
        name = base
        index = 2
        while name.casefold() in used:
            name = f'{base}_{index}'
            index += 1
            while name.casefold() in reserved:
                name = f'{base}_{index}'
                index += 1
        used.add(name.casefold())
        yield name


class HORIZON_OT_validate(bpy.types.Operator):
    bl_idname = 'horizon_studio.validate'
    bl_label = 'Validate Assets'
    bl_description = 'Check selected export assets for common problems'
    def execute(self, context):
        settings = context.scene.horizon_studio_export
        objects = candidate_objects(context, settings.scope)
        errors, warnings = check_objects(objects, settings)
        settings.last_report = f"{len(objects)} mesh(es), {len(errors)} errors, {len(warnings)} warnings" + (" | " + " | ".join((errors + warnings)[:4]) if errors or warnings else '')
        self.report({'ERROR'} if errors else {'WARNING'} if warnings else {'INFO'}, settings.last_report[:1000])
        return {'CANCELLED'} if errors else {'FINISHED'}


class HORIZON_OT_export(bpy.types.Operator):
    bl_idname = 'horizon_studio.export'
    bl_label = 'Export to Horizon Studio'
    bl_description = 'Export USDA assets with PNG texture packaging'
    def execute(self, context):
        settings = context.scene.horizon_studio_export
        objects = candidate_objects(context, settings.scope)
        errors, warnings = check_objects(objects, settings)
        if errors:
            self.report({'ERROR'}, '; '.join(errors))
            return {'CANCELLED'}
        if not settings.validate_first:
            warnings = []
        if settings.use_horizon_naming and settings.update_usda_references and settings.export_materials:
            try:
                from pxr import Usd, UsdShade, Sdf
            except ImportError:
                self.report({'ERROR'}, 'Horizon naming requires Blender OpenUSD Python bindings; ordinary export remains available if naming is disabled')
                return {'CANCELLED'}
        root = Path(bpy.path.abspath(settings.directory)).resolve()
        report = {'version': '0.3.0', 'timestamp_utc': datetime.now(timezone.utc).isoformat(),
                  'scope': settings.scope, 'warnings': warnings, 'assets': [],
                  'texture_preflight': validate_selected_textures(objects,bpy)}
        if settings.validate_first and any(f['severity']=='ERROR' for f in report['texture_preflight']):
            self.report({'ERROR'}, 'Texture preflight failed; run Validate Textures for details')
            return {'CANCELLED'}
        if settings.scope == 'INDIVIDUAL':
            groups = [([o], name) for o, name in zip(objects, individual_asset_names(objects))]
        else:
            groups = [(objects, safe_name(settings.filename))]
        try:
            root.mkdir(parents=True, exist_ok=True)
            texture_pool = SharedTexturePool(root)
            for source_objects, name in groups:
                filename = root / (name + '.usda')
                report['assets'].append(export_once(context, source_objects, filename, settings, texture_pool))
            if settings.write_report:
                (root / 'horizon_export_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        except Exception as exc:
            settings.last_report = 'Export failed: ' + str(exc)
            self.report({'ERROR'}, settings.last_report[:1000])
            return {'CANCELLED'}
        warnings_count = len(report['warnings']) + sum(len(a['warnings']) for a in report['assets'])
        settings.last_report = f"Exported {len(report['assets'])} USDA file(s); {warnings_count} warning(s)."
        self.report({'WARNING'} if warnings_count else {'INFO'}, settings.last_report)
        return {'FINISHED'}


CLASSES = (HORIZON_OT_validate, HORIZON_OT_export)

def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

