"""Detailed PNG and Blender image source validation; no irreversible edits."""
from pathlib import Path
from .png_tools import PNGError, inspect_file, parse_png


def finding(level, source, message, detail=None):
    result={'severity':level,'texture':str(source),'message':message}
    if detail:
        result['details']=detail
    return result


def check_png(path, data=None):
    """ERROR means demonstrably malformed; WARNING means risk, never a Studio verdict."""
    rows=[]
    try:
        p=Path(path)
        data = data if data is not None else p.read_bytes()
        info=parse_png(data, check_pixels=True)
    except (PNGError, OSError, ValueError, zlib_error()) as exc:
        return [finding('ERROR',path,f'Invalid or unreadable PNG: {exc}')],None
    w,h=info['width'],info['height']
    if w&(w-1) or h&(h-1):
        rows.append(finding('INFO',path,f'Non-power-of-two resolution {w} x {h}; not inherently invalid'))
    else:
        rows.append(finding('INFO',path,f'Power-of-two resolution {w} x {h}'))
    rows.append(finding('INFO',path,f'{info["colour_name"]} {info["bit_depth"]}-bit; alpha={info["alpha"]}; {info["file_size"]} bytes'))
    if info['indexed']:
        rows.append(finding('WARNING',path,'Indexed palette PNG: consider RGB normalisation if upload fails'))
    if info['grayscale']:
        rows.append(finding('WARNING',path,'Grayscale PNG: consider RGB normalisation if upload fails'))
    if info['bit_depth']==16:
        rows.append(finding('WARNING',path,'16-bit channels: test or convert to 8-bit if upload fails'))
    if info['interlaced']:
        rows.append(finding('WARNING',path,'Interlaced PNG: test or re-encode without interlacing'))
    if info['icc']:
        rows.append(finding('INFO',path,'Embedded ICC profile detected'))
    if info['metadata']:
        rows.append(finding('INFO',path,'Metadata chunks: '+', '.join(info['metadata'])))
    if info['alpha']:
        rows.append(finding('INFO',path,'Contains alpha/transparency'))
    return rows,info


def zlib_error():
    import zlib
    return zlib.error


def source_textures(objects):
    """Collect image datablocks from selected mesh materials, including node groups."""
    result={}
    visited=set()
    def walk(tree):
        if tree is None:
            return
        pointer=tree.as_pointer()
        if pointer in visited:
            return
        visited.add(pointer)
        for node in tree.nodes:
            if node.type=='TEX_IMAGE' and node.image:
                result[node.image.as_pointer()]=node.image
            if node.type=='GROUP' and getattr(node,'node_tree',None):
                walk(node.node_tree)
    for obj in objects:
        for slot in obj.material_slots:
            mat=slot.material
            if mat and mat.use_nodes:
                walk(mat.node_tree)
    return list(result.values())


def validate_selected_textures(objects, bpy):
    results=[]
    by_basename={}
    images=source_textures(objects)
    if not images:
        results.append(finding('INFO','Selection','No image texture nodes found'))
    for image in images:
        packed=getattr(image,'packed_file',None)
        path=bpy.path.abspath(image.filepath, library=image.library) if image.filepath else ''
        if image.source=='FILE' and not packed and not path:
            results.append(finding('ERROR',image.name,'File image has no source path'))
            continue
        if packed:
            results.append(finding('INFO',image.name,'Packed Blender image detected'))
        if image.source!='FILE':
            results.append(finding('WARNING',image.name,f'Image source {image.source}: needs material export verification'))
        if packed:
            data=bytes(packed.data)
            if data.startswith(b'\x89PNG\r\n\x1a\n'):
                checks,_=check_png(image.name, data)
                results.extend(checks)
            else:
                results.append(finding('INFO',image.name,'Packed non-PNG image: Blender conversion needed'))
        elif path:
            p=Path(path)
            if not p.is_file():
                results.append(finding('ERROR',image.name,f'Missing external texture: {path}'))
            elif p.suffix.lower()=='.png':
                checks,_=check_png(p)
                results.extend(checks)
            else:
                results.append(finding('WARNING',image.name,f'Non-PNG source ({p.suffix}); Blender conversion needed'))
            by_basename.setdefault(p.name.lower(),set()).add(str(p.resolve()))
            results.append(finding('INFO',image.name,f'External path: {path}'))
    for basename,paths in by_basename.items():
        if len(paths)>1:
            results.append(finding('WARNING',basename,'Duplicate filename across source paths; output will be disambiguated'))
    return results
