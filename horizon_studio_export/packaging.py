"""Package and verify USD asset dependencies without overwriting input textures."""
import hashlib
import re
import os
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


# These suffixes describe channel layouts, not just image content. Keep both
# the material base and its suffix intact when publishing packed Horizon maps.
_HORIZON_SUFFIX = re.compile(r'(_MESA|_MEO|_BR|_BA|_B)$', re.IGNORECASE)


class SharedTexturePool:
    """Publish completed exports into one directory without replacing shared images.

    Blender writes raw textures beside its USDA using source basenames. Run
    that export in isolation, then publish only the final referenced files.
    """
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.folder = self.root / 'textures'
        self._files = None
        self._fingerprints = {}

    @staticmethod
    def _key(path, data):
        return (path.suffix.lower(), hashlib.sha256(data).digest())

    def _initialise(self):
        if self._files is not None:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        self._files = {}
        for path in sorted(self.folder.iterdir()):
            self._files[path.name.casefold()] = path
            # Named channel maps are reused by matching name instead, so a
            # material never inherits an unrelated material's packed map name.
            if path.is_file() and is_texture_reference(path.name) and not _HORIZON_SUFFIX.search(path.stem):
                self._fingerprints.setdefault(self._key(path, path.read_bytes()), path)

    def store(self, source):
        """Reuse identical ordinary textures; preserve named channel-map suffixes."""
        self._initialise()
        data = source.read_bytes()
        key = self._key(source, data)
        suffix_match = _HORIZON_SUFFIX.search(source.stem)
        if not suffix_match and key in self._fingerprints:
            return self._fingerprints[key]
        stem = source.stem
        suffix = suffix_match.group(0) if suffix_match else ''
        base = stem[:-len(suffix)] if suffix else stem
        name = source.name
        index = 2
        while name.casefold() in self._files:
            existing = self._files[name.casefold()]
            if existing.is_file() and existing.read_bytes() == data:
                return existing
            name = f'{base}{index:02d}{suffix}{source.suffix}'
            index += 1
        target = self.folder / name
        # Never overwrite an existing image: earlier USDA files may reference it.
        with target.open('xb') as stream:
            stream.write(data)
        self._files[name.casefold()] = target
        if not suffix_match:
            self._fingerprints[key] = target
        return target

    def publish(self, staged_usda, outfile, overwrite=True):
        """Move an isolated USDA to root and rebase its image references.

        Return a mapping of staged texture filenames to final texture filenames
        for the export report. A missing dependency prevents publication.
        """
        staged_usda, outfile = Path(staged_usda), Path(outfile)
        if outfile.exists() and not overwrite:
            raise FileExistsError(f'File already exists: {outfile.name}')
        content = staged_usda.read_text(encoding='utf-8')
        sources = {}
        for ref in dict.fromkeys(references(content)):
            source = _source_path(staged_usda, ref)
            # Include any file Blender exported inside its texture directory,
            # even when it is an image format not recognised by the PNG tools.
            if not is_texture_reference(ref) and not source.is_relative_to(staged_usda.parent.resolve() / 'textures'):
                continue
            if not source.is_file():
                raise FileNotFoundError(f'Missing exported texture: {ref}')
            sources[ref] = source

        changes = {}
        names = {}
        for ref, source in sources.items():
            target = self.store(source)
            changes[ref] = './' + target.relative_to(self.root).as_posix()
            names[source.name] = target.name
        content = ASSET_RE.sub(lambda match: '@' + changes.get(match.group(1), match.group(1)) + '@', content)
        staged_usda.write_text(content, encoding='utf-8')
        # The temporary directory is inside root, so replacement is on the
        # same filesystem and the old USDA survives if processing fails.
        os.replace(staged_usda, outfile)
        return names
