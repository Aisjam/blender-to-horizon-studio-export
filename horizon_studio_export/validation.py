"""Preflight checks for selected objects."""
from pathlib import Path
import bpy


def candidate_objects(context, scope):
    if scope in {'SELECTED', 'INDIVIDUAL'}:
        objs = list(context.selected_objects)
    elif scope == 'COLLECTION':
        collection = context.view_layer.active_layer_collection.collection
        objs = list(collection.all_objects)
    else:
        objs = list(context.scene.objects)
    return sorted((o for o in objs if o.type == 'MESH'), key=lambda o: o.name)


def check_objects(objects, settings):
    errors = []
    warnings = []
    if not objects:
        errors.append("No mesh objects found in the export scope.")
    for obj in objects:
        if obj.type != 'MESH':
            continue
        if len(obj.data.vertices) == 0 and not obj.modifiers:
            warnings.append(f"{obj.name}: empty mesh.")
        if settings.export_uvs and not obj.data.uv_layers and not obj.modifiers:
            warnings.append(f"{obj.name}: no UV map.")
        if settings.export_materials:
            for slot in obj.material_slots:
                mat = slot.material
                if mat and mat.use_nodes:
                    for node in mat.node_tree.nodes:
                        if node.type == 'TEX_IMAGE' and node.image:
                            img = node.image
                            if img.source == 'FILE' and not img.packed_file:
                                source = bpy.path.abspath(img.filepath, library=img.library)
                                if source and not Path(source).exists():
                                    warnings.append(f"{obj.name}: missing image '{img.name}'.")
                        if node.type not in {'OUTPUT_MATERIAL', 'BSDF_PRINCIPLED', 'TEX_IMAGE',
                                             'UVMAP', 'TEX_COORD', 'NORMAL_MAP', 'MAPPING',
                                             'VALUE', 'RGB', 'REROUTE'}:
                            warnings.append(f"{obj.name}: material '{mat.name}' uses {node.bl_label or node.type}; check in Studio.")
    return errors, list(dict.fromkeys(warnings))
