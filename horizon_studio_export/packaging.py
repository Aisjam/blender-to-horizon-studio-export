"""Package and verify USD asset dependencies without overwriting input textures."""
import hashlib
import json
import re
import shutil
from pathlib import Path

ASSET_RE = re.compile(r'@([^@\r\n]+)@')


def references(contents):
    return [m.group(1) for m in ASSET_RE.finditer(contents)]


def is_texture_reference(reference):
    return Path(reference.replace('\\','/')).suffix.lower() in {'.exr','.hdr','.jpg','.jpeg','.tif','.tiff','.bmp','.tga','.webp','.png'}


def _source_path(usda_path, ref):
    source=Path(ref.replace('\\','/'))
    if not source.is_absolute():
        source=usda_path.parent/source
    return source.resolve()


def package_textures(usda_path, overwrite=True, normalise=False, options=None):
    """Repoint USDA refs to collision-safe local PNGs; return names, findings and errors.

    Non-PNG sources require Blender image loading. The normal PNG-to-PNG path uses
    a stdlib codec that never invokes Blender colour management.
    """
    from .png_tools import normalise_png, parse_png
    from .texture_validation import check_png, finding
    usda_path=Path(usda_path)
    content=usda_path.read_text(encoding='utf-8')
    outdir=usda_path.parent/'textures'
    outdir.mkdir(parents=True, exist_ok=True)
    changes={}
    converted=[]
    issues=[]
    fingerprints={}
    options=options or {}
    for ref in dict.fromkeys(references(content)):
        if not is_texture_reference(ref):
            continue
        source=_source_path(usda_path,ref)
        if not source.is_file():
            issues.append(finding('ERROR',ref,'Missing exported texture'))
            continue
        try:
            if source.suffix.lower()=='.png':
                source_bytes=source.read_bytes()
                parse_png(source_bytes)
                result=normalise_png(source_bytes,**options) if normalise else source_bytes
            else:
                import bpy
                image=bpy.data.images.load(str(source),check_existing=False)
                try:
                    # Blender decodes non-PNG data. Conversion of HDR and float data
                    # may quantise values. This cannot guarantee byte-exact input colours.
                    # Export to an unshared scratch file, never the original source.
                    import tempfile
                    with tempfile.TemporaryDirectory() as temp:
                        target_temp=Path(temp)/'converted.png'
                        image.filepath_raw=str(target_temp)
                        image.file_format='PNG'
                        image.save()
                        result=target_temp.read_bytes()
                    if normalise:
                        result=normalise_png(result,**options)
                finally:
                    bpy.data.images.remove(image)
                issues.append(finding('WARNING',ref,'Non-PNG image converted by Blender; review colour values'))
            checks,_=check_png(ref,result)
            if any(c['severity']=='ERROR' for c in checks):
                raise ValueError('Resulting PNG failed integrity validation')
            digest=hashlib.sha256(result).hexdigest()
            # Identical encoded images map to one file, across shared materials.
            if digest in fingerprints:
                newref=fingerprints[digest]
            else:
                # Content hash makes names unique regardless of same source basename.
                stem=re.sub(r'[^A-Za-z0-9_.-]','_',source.stem) or 'texture'
                name=f'{stem}_hs_{digest[:12]}.png'
                target=outdir/name
                if target.exists() and target.read_bytes()!=result:
                    # Cryptographic prefix collision / user-modified file.
                    idx=2
                    while (outdir/f'{stem}_hs_{digest[:12]}_{idx}.png').exists():
                        idx+=1
                    target=outdir/f'{stem}_hs_{digest[:12]}_{idx}.png'
                if not target.exists():
                    target.write_bytes(result)
                newref='./textures/'+target.name
                fingerprints[digest]=newref
                converted.append(target.name)
            changes[ref]=newref
        except Exception as exc:
            issues.append(finding('ERROR',ref,f'PNG packaging failed: {exc}'))
    for previous,new in changes.items():
        content=content.replace('@'+previous+'@','@'+new+'@')
    if changes:
        usda_path.write_text(content,encoding='utf-8')
    for ref in references(content):
        if not is_texture_reference(ref):
            continue
        target=_source_path(usda_path,ref)
        if not target.is_file():
            issues.append(finding('ERROR',ref,'Missing final texture reference'))
        if target.suffix.lower()!='.png':
            issues.append(finding('ERROR',ref,'Non-PNG texture reference remains'))
        if target.is_file() and target.suffix.lower()=='.png':
            checks,_=check_png(target)
            issues.extend(c for c in checks if c['severity']=='ERROR')
    return converted, issues


def convert_textures_to_png(usda_path, overwrite=True):
    """Backwards-compatible function used by v0.1 scripts."""
    converted,issues=package_textures(usda_path,overwrite,False)
    warnings=[f'{i["severity"]}: {i["texture"]}: {i["message"]}' for i in issues]
    missing=[i['texture'] for i in issues if 'Missing' in i['message']]
    remaining=[ref for ref in references(Path(usda_path).read_text(encoding='utf-8'))
               if is_texture_reference(ref) and Path(ref).suffix.lower()!='.png']
    return converted,warnings,missing,remaining
