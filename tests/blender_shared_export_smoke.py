"""Headless Blender operator smoke test with a stub USD backend.

Run from the repo root: blender -b --factory-startup --python-exit-code 1 --python tests/blender_shared_export_smoke.py
"""
import bpy
import json
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import horizon_studio_export as addon
from horizon_studio_export import operators
from horizon_studio_export.png_tools import encode_png
from horizon_studio_export.packaging import package_textures, references

# Actual Blender scene and operator registration, with the unavailable USD
# export backend replaced by staged USDA + texture output.
addon.register()
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
for name in ('Tower', 'Platform', 'Platform?', 'Platform_'):
    bpy.ops.mesh.primitive_cube_add()
    bpy.context.object.name = name
bpy.ops.object.select_all(action='SELECT')
png = encode_png(struct.pack('>HHHH',65535,0,0,65535),1,1,depth=8)
def stage(context, objects, path, settings):
    (path.parent / 'textures').mkdir()
    name = 'alternate.png' if objects[0].name == 'Tower' else 'Clouds.png'
    (path.parent / 'textures' / name).write_bytes(png)
    path.write_text(f'asset inputs:file = @./textures/{name}@')
    converted, findings = package_textures(path, texture_folder='packaged_textures')
    return {'file':str(path), 'objects':[o.name for o in objects],
            'png_converted':converted, 'horizon_naming':[], 'warnings':[], 'texture_findings':findings}
operators._export_staged = stage

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    settings = bpy.context.scene.horizon_studio_export
    settings.directory = str(root)
    settings.scope = 'INDIVIDUAL'
    assert bpy.ops.horizon_studio.export() == {'FINISHED'}
    files = sorted(root.glob('*.usda'))
    assert len(files) == 4, files
    assert {p.name for p in files} == {'Tower.usda','Platform.usda','Platform_.usda','Platform__2.usda'}, files
    assert {p.name for p in root.iterdir() if p.is_dir()} == {'textures'}
    assert len(list((root/'textures').iterdir())) == 1
    paths = [references(p.read_text())[0] for p in files]
    assert set(paths) == {'./textures/Clouds.png'}
    assert (root/paths[0]).read_bytes() == png
    report = json.loads((root/'horizon_export_report.json').read_text())
    for asset in report['assets']:
        assert Path(asset['file']).is_file()
        assert (root/'textures'/asset['png_converted'][0]).is_file()
    assert bpy.ops.horizon_studio.export() == {'FINISHED'}
    assert len(list((root/'textures').iterdir())) == 1
    print('BLENDER SMOKE PASSED: four flat USDA assets, one shared texture, valid reports, collision-safe names, repeatable exports')
addon.unregister()
