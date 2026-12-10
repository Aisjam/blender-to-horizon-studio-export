"""Package and verify USDA asset dependencies.

USDA asset references use @path@ quoting. These functions deliberately only
change asset references, not arbitrary text/parameters in the USDA.
"""
import re
from pathlib import Path

ASSET_RE = re.compile(r'@([^@\r\n]+)@')


def references(contents):
    return [m.group(1) for m in ASSET_RE.finditer(contents)]


def is_texture_reference(reference):
    return Path(reference.replace('\\', '/')).suffix.lower() in {'.exr', '.hdr', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.tga', '.webp', '.png'}


def convert_textures_to_png(usda_path, overwrite=True):
    """Convert USDA-referenced images with Blender's image API and rewrite paths.

    Only images already referenced by USD are transformed. Blender may export
    generated internal material images even when source images are PNG.
    """
    import bpy
    usda_path = Path(usda_path)
    data = usda_path.read_text(encoding='utf-8')
    texture_folder = usda_path.parent / 'textures'
    texture_folder.mkdir(exist_ok=True)
    replaced = {}
    warnings = []
    converted = []
    for ref in dict.fromkeys(references(data)):
        if not is_texture_reference(ref):
            continue
        ref_normal = ref.replace('\\', '/')
        if ref_normal.startswith('./'):
            ref_normal = ref_normal[2:]
        source = Path(ref_normal)
        if not source.is_absolute():
            source = usda_path.parent / source
        source = source.resolve()
        if not source.is_file():
            warnings.append(f"Missing exported texture: {ref}")
            continue
        # Keep PNG data byte-for-byte; vital for gradient-index lookup textures.
        if source.suffix.lower() == '.png':
            if source.parent.resolve() != texture_folder.resolve():
                import shutil
                target = texture_folder / source.name
                if target.resolve() != source and (overwrite or not target.exists()):
                    shutil.copyfile(source, target)
                newref = './textures/' + target.name
            else:
                newref = './textures/' + source.name
            replaced[ref] = newref
            continue
        stem = re.sub(r'[^a-zA-Z0-9_.-]', '_', source.stem)
        target = texture_folder / (stem + '.png')
        # Avoid collisions where different source images share a stem.
        i = 2
        reserved = set(replaced.values())
        while './textures/' + target.name in reserved:
            target = texture_folder / (stem + '_' + str(i) + '.png')
            i += 1
        try:
            if overwrite or not target.exists():
                image = bpy.data.images.load(str(source), check_existing=False)
                try:
                    image.filepath_raw = str(target)
                    image.file_format = 'PNG'
                    image.save()
                finally:
                    bpy.data.images.remove(image)
            replaced[ref] = './textures/' + target.name
            converted.append(target.name)
        except Exception as exc:
            warnings.append(f"Unable to convert {ref}: {exc}")
    for original, new in replaced.items():
        data = data.replace('@' + original + '@', '@' + new + '@')
    if replaced:
        usda_path.write_text(data, encoding='utf-8')
    missing = []
    for ref in references(data):
        if not is_texture_reference(ref):
            continue
        local_path = Path(ref.replace('\\', '/'))
        if not local_path.is_absolute():
            local_path = usda_path.parent / local_path
        if not local_path.is_file():
            missing.append(ref)
    non_png = [ref for ref in references(data) if is_texture_reference(ref) and Path(ref).suffix.lower() != '.png']
    return converted, warnings, missing, non_png
