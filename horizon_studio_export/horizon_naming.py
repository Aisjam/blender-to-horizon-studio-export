"""Legacy Horizon naming helpers, material-node analysis, and cautious export planning.

The suffix rules are legacy Horizon Worlds conventions. They are NOT verified
Meta Horizon Studio USDA conventions. Never mutate the user's source material.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field

TYPES = ('AUTOMATIC','STANDARD','SINGLE_METAL','DOUBLE','UNLIT','BLEND','TRANSPARENT',
         'MASKED','VXC','VXM','UIO')
TYPE_LABELS = {
 'STANDARD':'Standard PBR', 'SINGLE_METAL':'Single Texture Metallic PBR',
 'DOUBLE':'Double Texture PBR', 'UNLIT':'Unlit', 'BLEND':'Unlit Blend',
 'TRANSPARENT':'Transparent', 'MASKED':'Masked',
 'VXC':'Vertex Colour PBR', 'VXM':'Vertex Colour Single Texture',
 'UIO':'UI Optimised', 'AUTOMATIC':'Automatic',
}
MATERIAL_SUFFIX = {'STANDARD':'','SINGLE_METAL':'_Metal','DOUBLE':'','UNLIT':'_Unlit',
                   'BLEND':'_Blend','TRANSPARENT':'_Transparent','MASKED':'_Masked',
                   'VXC':'_VXC','VXM':'_VXM','UIO':'_UIO'}
TEXTURE_CHANNELS = {
 '_B':('Base R','Base G','Base B',None),
 '_BA':('Base R','Base G','Base B','Opacity'),
 '_BR':('Base R','Base G','Base B','Roughness'),
 '_MEO':('Metalness','Emission','Occlusion',None),
 '_MESA':('Metalness','Emission','Specular','Opacity'),
}
KNOWN_MATERIAL_SUFFIXES=('_Transparent','_Masked','_Metal','_Unlit','_Blend','_VXC','_VXM','_UIO')
KNOWN_TEXTURE_SUFFIXES=('_MESA','_MEO','_BA','_BR','_B')


def base_name(name):
    """Deterministic clean PascalCase with known trailing suffixes removed."""
    stem = str(name).rsplit('.',1)[0] if re.search(r'\.\d{3}$', str(name)) else str(name)
    stem = re.sub(r'\.(?:png|jpg|jpeg|exr|tif|tiff)$','',stem,flags=re.I)
    for suffix in sorted(KNOWN_MATERIAL_SUFFIXES+KNOWN_TEXTURE_SUFFIXES,key=len,reverse=True):
        if stem.lower().endswith(suffix.lower()):
            stem=stem[:-len(suffix)]
            break
    # Honour camel-case boundaries, then transliterate only plain ASCII characters.
    words=re.findall(r'[A-Za-z]+|[0-9]+',stem)
    return ''.join(w[:1].upper()+w[1:] for w in words) or 'Material'


def material_name(original,kind,existing=None):
    root=base_name(original)
    suffix=MATERIAL_SUFFIX[kind]
    name=root+suffix
    if existing is None:
        return name
    i=2
    result=name
    while result in existing:
        result=f'{root}{i:02d}{suffix}';i+=1
    existing.add(result)
    return result


def texture_name(base,suffix):
    if suffix not in TEXTURE_CHANNELS:
        raise ValueError('Unknown texture suffix')
    return base_name(base)+suffix+'.png'


def expected_suffixes(kind):
    if kind == 'UNLIT': return ('_B',)
    if kind == 'BLEND': return ('_BA',)
    if kind == 'TRANSPARENT': return ('_BR','_MESA')
    if kind == 'MASKED': return ('_BA',)
    if kind in ('DOUBLE','STANDARD'): return ('_BR','_MEO') if kind=='DOUBLE' else ('_BR',)
    # Specialised metallic / vertex packing requires importer verification.
    return ()


def _socket(node, names):
    for name in names:
        s=node.inputs.get(name)
        if s is not None: return s
    return None


def _value(sock,default=0.0):
    if sock is None: return default
    try: return float(sock.default_value)
    except (TypeError,ValueError,AttributeError): return default


def _source_type(socket,depth=0):
    """Trace connected active shader links; node groups are opaque and ambiguous."""
    if socket is None or not socket.is_linked: return 'CONSTANT'
    if depth>24:return 'UNKNOWN'
    node=socket.links[0].from_node
    if node.type=='TEX_IMAGE':return 'TEXTURE'
    if node.type in ('VERTEX_COLOR','ATTRIBUTE'):return 'ATTRIBUTE'
    if node.type=='GROUP':return 'GROUP'
    if node.type in ('SEPRGB','SEPARATE_COLOR','COMBRGB','COMBINE_COLOR','MIX_RGB','MIX'):
        kinds={_source_type(s,depth+1) for s in node.inputs if s.is_linked}
        if 'GROUP' in kinds:return 'GROUP'
        if 'TEXTURE' in kinds:return 'TEXTURE'
        if 'ATTRIBUTE' in kinds:return 'ATTRIBUTE'
        return 'CONSTANT'
    kinds={_source_type(s,depth+1) for s in node.inputs if s.is_linked}
    if 'GROUP' in kinds:return 'GROUP'
    if 'TEXTURE' in kinds:return 'TEXTURE'
    if 'ATTRIBUTE' in kinds:return 'ATTRIBUTE'
    return 'UNKNOWN' if node.type not in ('RGB','VALUE') else 'CONSTANT'


def _active_shader(material):
    if not material or not material.use_nodes or not material.node_tree:return None,[]
    outs=[n for n in material.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output]
    if not outs:outs=[n for n in material.node_tree.nodes if n.type=='OUTPUT_MATERIAL']
    if not outs:return None,['No material output node']
    surf=outs[0].inputs.get('Surface')
    if not surf or not surf.is_linked:return None,['Material surface is not connected']
    node=surf.links[0].from_node
    if node.type=='GROUP':return None,['Active shader is inside a node group; manual type recommended']
    if node.type=='MIX_SHADER':return None,['Mixed shader requires manual inspection']
    return node,[]


def _image_nodes(material):
    shader,_=_active_shader(material)
    if not shader:return []
    found=set()
    def walk(node,depth=0):
        if depth>40 or node in found:return
        found.add(node)
        for socket in (node.inputs.values() if isinstance(node.inputs,dict) else node.inputs):
            if socket.is_linked:
                for link in socket.links:
                    walk(link.from_node,depth+1)
    walk(shader)
    return [n for n in found if n.type=='TEX_IMAGE' and n.image]


def _binary_alpha(socket):
    if socket is None or not socket.is_linked:return False
    node=socket.links[0].from_node
    if node.type=='MATH' and getattr(node,'operation','') in (
        'GREATER_THAN','LESS_THAN','COMPARE','LESS_THAN','GREATER_THAN'):
        return True
    return False


def analyse_material(material,override='AUTOMATIC'):
    """Report conservative type inference; emission inputs alone never imply unlit."""
    shader,warnings=_active_shader(material)
    images=_image_nodes(material)
    has_image=bool(images)
    if shader is None:
        kind='STANDARD';warnings.append('Could not determine a unique surface shader')
    elif shader.type=='EMISSION':
        kind='UNLIT'
        if _source_type(_socket(shader,('Color',)))=='GROUP':warnings.append('Emission colour is driven by a node group')
    elif shader.type=='BSDF_TRANSPARENT':
        kind='BLEND';warnings.append('Transparent BSDF has no direct base-colour shader')
    elif shader.type=='BSDF_PRINCIPLED':
        alpha=_socket(shader,('Alpha',))
        alpha_src=_source_type(alpha)
        alpha_value=_value(alpha,1.0)
        metallic=_socket(shader,('Metallic',));emission=_socket(shader,('Emission Color','Emission'))
        base=_socket(shader,('Base Color',))
        image_base=_source_type(base) in ('TEXTURE','GROUP')
        attr_base=_source_type(base)=='ATTRIBUTE'
        images_other=any(_source_type(s)=='TEXTURE' for s in (metallic,emission))
        # Blend method renamed/removed in newer Blender. Alpha threshold is a hint only.
        surface_render_method=getattr(material,'surface_render_method','')
        threshold=getattr(material,'alpha_threshold',0.5)
        alpha_present=alpha_src != 'CONSTANT' or alpha_value<0.999
        masked=alpha_present and (_binary_alpha(alpha) or
                                   getattr(material,'blend_method','')=='CLIP' or
                                   surface_render_method=='CLIP')
        if attr_base:
            kind='VXM' if has_image else 'VXC'
        elif alpha_present:
            kind='MASKED' if masked else 'TRANSPARENT'
        elif images_other:
            kind='DOUBLE'
        else:kind='STANDARD'
        if alpha_present and masked:
            warnings.append('Alpha clipping inferred from binary operation or explicit clip mode; verify threshold')
        elif alpha_present and surface_render_method=='DITHERED':
            warnings.append('Dithered alpha may be clipped or blended in Studio; verify visually')
        if _source_type(base)=='GROUP' or any(_source_type(s)=='GROUP' for s in (alpha,metallic,emission)):
            warnings.append('Node group influences shader; detection may be incomplete')
        if _value(_socket(shader,('Transmission Weight','Transmission')),0)>0:
            warnings.append('Transmission detected; not treated as opacity')
    else:
        kind='STANDARD';warnings.append(f'Unsupported active shader: {shader.type}')
    if override!='AUTOMATIC':
        if override not in TYPES:raise ValueError('Unsupported manual type')
        kind=override
    return {'kind':kind,'label':TYPE_LABELS[kind], 'shader':shader,
            'images':images,'warnings':warnings,'override':override}


def texture_sources(material):
    """Source images linked to active shader inputs, not merely names."""
    result=[]
    for node in _image_nodes(material):
        result.append({'node':node,'image':node.image,'name':node.image.name})
    return result
