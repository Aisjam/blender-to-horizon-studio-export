"""Safely rename USD materials and rewire verified USD Preview Surface networks.

Requires Blender's OpenUSD pxr Python bindings at runtime. No blanket USDA
string substitution: all paths and shader edits use USD APIs.
"""
from __future__ import annotations
import hashlib
import os
import re
from pathlib import Path
from .channel_packing import pack_texture
from .png_tools import parse_png
from .horizon_naming import expected_suffixes


def _source(usd_input):
    if not usd_input or not usd_input.HasConnectedSource():return None
    try:
        connected=usd_input.GetConnectedSource()
        if not connected:return None
        return connected[0],str(connected[1])
    except (RuntimeError,TypeError,AttributeError):return None


def _uv_info(usd_input):
    """(shader, output letter, file) if directly connected to a UVTexture."""
    from pxr import UsdShade
    c=_source(usd_input)
    if not c:return None
    node=UsdShade.Shader(c[0].GetPrim())
    if not node or not node.GetIdAttr() or node.GetIdAttr().Get()!='UsdUVTexture':return None
    attr=node.GetInput('file')
    if not attr or not attr.Get():return None
    suffix=c[1].lower()
    if suffix not in ('r','g','b','a','rgb') :return None
    return node,suffix,attr.Get().path


def _uv_key(node):
    """Check UV sources and texture behaviour are identical before packing."""
    key=[]
    for name in ('st','wrapS','wrapT','fallback','scale','bias'):
        inp=node.GetInput(name)
        if inp:
            src=_source(inp)
            key.append((name,str(src[0].GetPath())+'.'+src[1] if src else repr(inp.Get())))
    return tuple(key)


def _safe_sampler(node):
    for key,default in (('scale',(1,1,1,1)),('bias',(0,0,0,0))):
        value=node.GetInput(key)
        if value is not None and value.Get() is not None:
            actual=tuple(float(v) for v in value.Get())
            if len(actual)!=4 or any(abs(a-b)>1e-6 for a,b in zip(actual,default)):
                raise ValueError('Non-neutral UVTexture '+key+' requires manual review')


def _read_png(path, usda):
    p=Path(path)
    if not p.is_absolute():p=usda.parent/p
    if not p.is_file():raise FileNotFoundError(str(p))
    return p.read_bytes()


def _reference_path(usda, file):
    return './'+os.path.relpath(file,usda.parent).replace('\\','/')


def _safe_target(folder,base,suffix,encoded):
    """Choose deterministic suffix when an existing file differs."""
    proposed=folder/f'{base}{suffix}.png'
    if not proposed.exists() or proposed.read_bytes()==encoded:return proposed
    index=2
    while True:
        candidate=folder/f'{base}{index:02d}{suffix}.png'
        if not candidate.exists() or candidate.read_bytes()==encoded:return candidate
        index+=1


def _copy_rgb_uv(stage,source,target_name):
    """Reuse the original texture sampler settings and primvar connection."""
    from pxr import UsdShade,Sdf
    path=source.GetPath().GetParentPath().AppendChild(target_name)
    if stage.GetPrimAtPath(path):
        # New textures must not overwrite existing shader nodes.
        i=2
        while stage.GetPrimAtPath(path.GetParentPath().AppendChild(target_name+str(i))):i+=1
        path=path.GetParentPath().AppendChild(target_name+str(i))
    target=UsdShade.Shader.Define(stage,path)
    target.CreateIdAttr('UsdUVTexture')
    for inp in source.GetInputs():
        if inp.GetBaseName()=='file':continue
        dest=target.CreateInput(inp.GetBaseName(),inp.GetTypeName())
        conn=_source(inp)
        if conn:dest.ConnectToSource(conn[0],conn[1])
        elif inp.HasAuthoredValueOpinion():dest.Set(inp.Get())
    target.CreateOutput('rgb',Sdf.ValueTypeNames.Float3)
    for letter in ('r','g','b','a'):
        target.CreateOutput(letter,Sdf.ValueTypeNames.Float)
    return target


def _prepare_scalar(usd_input,reference_node,usda,fallback):
    """Return channel spec for safe direct connection or scalar constant."""
    source=_uv_info(usd_input)
    if source:
        node,output,path=source
        if output=='rgb':raise ValueError('Scalar input uses RGB instead of a single channel')
        _safe_sampler(node)
        if output!='a':
            color=node.GetInput('sourceColorSpace')
            if not color or color.Get()!='raw':
                raise ValueError('Scalar RGB data is not explicitly raw/linear')
        if _uv_key(node)!=_uv_key(reference_node):
            raise ValueError('Different UV coordinates or sampler settings')
        return (_read_png(path,usda),output)
    if usd_input and usd_input.HasConnectedSource():
        raise ValueError('Scalar input has unsupported shader connection')
    if usd_input and usd_input.Get() is not None:
        v=usd_input.Get()
        if isinstance(v,(float,int)) and 0<=float(v)<=1:return float(v)
        raise ValueError('Non-scalar or out-of-range constant')
    return fallback


def _get_surface(material):
    from pxr import UsdShade
    out=material.GetSurfaceOutput()
    link=_source(out)
    if not link:return None
    shader=UsdShade.Shader(link[0].GetPrim())
    if not shader or not shader.GetIdAttr() or shader.GetIdAttr().Get()!='UsdPreviewSurface':return None
    return shader


def _connection(shader,input_name,texture,channel):
    from pxr import Sdf
    i=shader.GetInput(input_name)
    if not i:
        typ=Sdf.ValueTypeNames.Color3f if input_name in ('diffuseColor','emissiveColor') else Sdf.ValueTypeNames.Float
        i=shader.CreateInput(input_name,typ)
    i.ConnectToSource(texture.ConnectableAPI(),channel)


def _material_png_file(shader,input_name,usda):
    info=_uv_info(shader.GetInput(input_name))
    return _read_png(info[2],usda) if info else None


def process_stage(usda_path,plans,settings,texture_folder="textures"):
    """Rename only material copies already present in exported USDA.

    Repack _BR/_BA and conservative _MEO/_MESA cases. If any source is
    incompatible, retain original shader connections and list a WARNING.
    """
    from pxr import Usd,UsdShade,Sdf
    usda=Path(usda_path)
    stage=Usd.Stage.Open(str(usda))
    if not stage:raise RuntimeError('Could not open exported USD stage')
    findings=[]
    manifest=[]
    folder=usda.parent/texture_folder;folder.mkdir(exist_ok=True)
    mat_prims={prim.GetName():prim for prim in stage.Traverse() if prim.IsA(UsdShade.Material)}
    for plan in plans:
        temp_name=plan['temporary']
        prim=mat_prims.get(temp_name)
        if not prim:
            findings.append({'severity':'WARNING','material':plan['original'],'message':'USD exporter omitted material or changed its name: '+temp_name})
            continue
        name=plan['export_name'] if settings.rename_exported_materials else re.sub(r'[^A-Za-z0-9_]', '_',plan['original'])
        if not re.match(r'^[A-Za-z_]',name):name='_'+name
        if prim.GetName()!=name:
            editor=Usd.NamespaceEditor(stage)
            target=prim.GetPath().GetParentPath().AppendChild(name)
            if stage.GetPrimAtPath(target):
                findings.append({'severity':'WARNING','material':plan['original'],'message':'USD material naming collision; retaining original prim name'})
            elif editor.MovePrimAtPath(prim.GetPath(),target):
                try:
                    editor.ApplyEdits()
                    prim=stage.GetPrimAtPath(target)
                except Exception as exc:
                    findings.append({'severity':'WARNING','material':plan['original'],'message':f'USD namespace rename failed: {exc}'})
        material=UsdShade.Material(prim)
        shader=_get_surface(material)
        if not shader:
            findings.append({'severity':'WARNING','material':plan['original'],'message':'No USD Preview Surface network: naming and packing skipped'})
            continue
        kind=plan['kind']
        suffixes=expected_suffixes(kind)
        base=plan['base']
        # All writes are to exported USD and new PNGs, never Blender source.
        if settings.pack_channels and kind in ('STANDARD','DOUBLE','TRANSPARENT','MASKED','UNLIT','BLEND'):
            base_input=shader.GetInput('diffuseColor')
            base_uv=_uv_info(base_input)
            reference=base_uv[0] if base_uv else None
            try:
                # Constant base colours are supported when a reference UV image
                # supplies resolution, or as a deliberate 1x1 material swatch.
                rgb=_read_png(base_uv[2],usda) if base_uv and base_uv[1]=='rgb' else None
                if base_uv and base_uv[1]!='rgb':
                    raise ValueError('Base colour source is not RGB')
                if base_input and base_input.HasConnectedSource() and rgb is None:
                    raise ValueError('Complex base-colour node network cannot be packed')
                if reference is not None:_safe_sampler(reference)
                if reference is None:
                    for key in ('roughness','metallic','opacity'):
                        other=_uv_info(shader.GetInput(key))
                        if other:
                            reference=other[0];break
                if reference is not None:_safe_sampler(reference)
                if rgb is not None:
                    inf=parse_png(rgb);dimensions=(inf['width'],inf['height'])
                elif reference is not None:
                    path=reference.GetInput('file').Get().path
                    inf=parse_png(_read_png(path,usda));dimensions=(inf['width'],inf['height'])
                else:
                    dimensions=(1,1)
                if rgb is None:
                    colour=base_input.Get() if base_input else None
                    if colour is None:colour=(0.8,0.8,0.8)
                    if len(colour)<3:raise ValueError('Missing RGB base colour')
                    base_channels={i:max(0.0,min(1.0,float(colour[i]))) for i in range(3)}
                else:base_channels={}
                def scalar(input_name,fallback):
                    value=shader.GetInput(input_name)
                    if reference is None:
                        if value and value.HasConnectedSource():raise ValueError('No UV reference for map '+input_name)
                        v=value.Get() if value else None
                        return float(v) if v is not None else fallback
                    return _prepare_scalar(value,reference,usda,fallback)
                if kind in ('UNLIT','BLEND','MASKED'):
                    suffix='_BA' if kind in ('BLEND','MASKED') else '_B'
                    channels=dict(base_channels)
                    if suffix=='_BA':channels[3]=scalar('opacity',1.0)
                else:
                    suffix='_BR'
                    channels=dict(base_channels)
                    channels[3]=scalar('roughness',0.5)
                original_space=reference.GetInput('sourceColorSpace').Get() if reference is not None and reference.GetInput('sourceColorSpace') else 'raw'
                image=pack_texture(rgb,channels,resolution=dimensions,rgba=(suffix!='_B'),space='SRGB' if original_space=='sRGB' else 'PRESERVE')
                target=_safe_target(folder,base,suffix,image)
                if not target.exists():target.write_bytes(image)
                if reference is not None:
                    texture=_copy_rgb_uv(stage,reference,'HSP_'+suffix.lstrip('_'))
                else:
                    # Missing UV coordinates are fine for a constant material.
                    texture=UsdShade.Shader.Define(stage,material.GetPath().AppendChild('HSP_'+suffix.lstrip('_')))
                    texture.CreateIdAttr('UsdUVTexture')
                    texture.CreateOutput('rgb',Sdf.ValueTypeNames.Float3)
                    texture.CreateOutput('a',Sdf.ValueTypeNames.Float)
                texture.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(_reference_path(usda,target)))
                texture.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set(original_space)
                _connection(shader,'diffuseColor',texture,'rgb')
                if suffix=='_BR':_connection(shader,'roughness',texture,'a')
                if suffix=='_BA':_connection(shader,'opacity',texture,'a')
                manifest.append({'material':name,'texture':target.name,'channels':suffix,'packed':True})
                # For multi-map cases, encode a second texture and rewire only
                # scalar inputs that have an unambiguous USD representation.
                if kind in ('DOUBLE','TRANSPARENT'):
                    try:
                        metallic=scalar('metallic',0.0)
                        emission=shader.GetInput('emissiveColor')
                        ev=emission.Get() if emission and not emission.HasConnectedSource() else None
                        if emission and emission.HasConnectedSource():
                            raise ValueError('Emission texture has 3 channels; cannot pack it losslessly into one scalar')
                        if ev is None:emission_value=0.0
                        elif all(abs(float(ev[i])-float(ev[0]))<1e-6 for i in (1,2)):
                            emission_value=max(0,min(1,float(ev[0])))
                        else:raise ValueError('Coloured emission cannot fit one scalar channel')
                        if kind=='DOUBLE':
                            extra_suffix='_MEO'
                            data_channels={0:metallic,1:emission_value,2:1.0}
                        else:
                            extra_suffix='_MESA'
                            specular=scalar('specular',0.5)
                            opacity=scalar('opacity',1.0)
                            data_channels={0:metallic,1:emission_value,2:specular,3:opacity}
                        second=pack_texture(None,data_channels,resolution=dimensions,space='LINEAR',rgba=(kind=='TRANSPARENT'))
                        second_target=_safe_target(folder,base,extra_suffix,second)
                        if not second_target.exists():second_target.write_bytes(second)
                        if reference is not None:
                            second_shader=_copy_rgb_uv(stage,reference,'HSP_'+extra_suffix.lstrip('_'))
                        else:
                            second_shader=UsdShade.Shader.Define(stage,material.GetPath().AppendChild('HSP_'+extra_suffix.lstrip('_')))
                            second_shader.CreateIdAttr('UsdUVTexture')
                            for ch in ('r','g','b','a'):
                                second_shader.CreateOutput(ch,Sdf.ValueTypeNames.Float)
                        second_shader.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(_reference_path(usda,second_target)))
                        second_shader.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('raw')
                        _connection(shader,'metallic',second_shader,'r')
                        if kind=='TRANSPARENT':
                            _connection(shader,'opacity',second_shader,'a')
                            if shader.GetInput('specular'):
                                _connection(shader,'specular',second_shader,'b')
                        manifest.append({'material':name,'texture':second_target.name,
                                         'channels':extra_suffix,'packed':True})
                        findings.append({'severity':'INFO','material':plan['original'],
                            'message':'Occlusion uses a documented white fallback (USD Preview Surface has no AO input); emission remains its original USD constant'})
                    except Exception as exc:
                        findings.append({'severity':'WARNING','material':plan['original'],
                            'message':'Secondary '+('_MESA' if kind=='TRANSPARENT' else '_MEO')+f' map skipped: {exc}; original scalar shader inputs retained'})
            except Exception as exc:
                findings.append({'severity':'WARNING','material':plan['original'],
                    'message':f'Packing {kind} skipped: {exc}; original USD inputs retained'})
        elif settings.pack_channels:
            findings.append({'severity':'WARNING','material':plan['original'],
                'message':'Specialised metallic/vertex/UI packing not verified; original shader network retained.'})
        # Texture rename only when content really has the advertised channels:
        if settings.rename_exported_textures and not settings.pack_channels:
            for inp_name in ('diffuseColor','roughness','metallic','opacity','emissiveColor'):
                uv=_uv_info(shader.GetInput(inp_name))
                if not uv:continue
                # A bare BaseColor image has RGB channels, but _BR needs roughness in A.
                # Do not mislabel an arbitrary PNG as _BR or _BA.
                suffix='_B' if kind=='UNLIT' and inp_name=='diffuseColor' else None
                if suffix is None:
                    findings.append({'severity':'WARNING','material':plan['original'],
                       'message':f'Cannot verify a valid legacy packed suffix for {inp_name}; original texture filename preserved'})
                    continue
                current=Path(uv[2])
                if current.stem.endswith(suffix):continue
                data=_read_png(uv[2],usda)
                target=_safe_target(folder,base,suffix,data)
                if not target.exists():target.write_bytes(data)
                if settings.update_usda_references:
                    uv[0].GetInput('file').Set(Sdf.AssetPath(_reference_path(usda,target)))
                manifest.append({'material':name,'texture':target.name,'channels':suffix,'packed':False})
    stage.GetRootLayer().Save()
    findings.extend(validate_stage(usda,manifest))
    return findings,manifest


def validate_stage(usda_path,manifest):
    """Reload exported USD and verify material binding/texture input links."""
    from pxr import Usd,UsdShade
    stage=Usd.Stage.Open(str(usda_path))
    if not stage:raise RuntimeError('Exported USD stage cannot be re-opened')
    issues=[]
    base=Path(usda_path).parent
    shader_maps={}
    for prim in stage.Traverse():
        if prim.IsA(UsdShade.Shader):
            shader=UsdShade.Shader(prim)
            if shader.GetIdAttr() and shader.GetIdAttr().Get()=='UsdUVTexture':
                f=shader.GetInput('file')
                if f and f.Get():
                    filepath=f.Get().path
                    target=Path(filepath)
                    if not target.is_absolute():target=base/target
                    if not target.is_file():
                        issues.append({'severity':'ERROR','message':'Missing USD texture: '+str(filepath)})
                    shader_maps[str(prim.GetPath())]=target.name
        if prim.IsA(UsdShade.Material):
            material=UsdShade.Material(prim)
            preview=_get_surface(material)
            if not preview:
                continue
            shaders={}
            for name in ('diffuseColor','roughness','metallic','opacity','specular'):
                c=_uv_info(preview.GetInput(name))
                if c:shaders[name]=(str(c[0].GetPath()),c[1])
            for entry in manifest:
                if entry['material']!=prim.GetName():continue
                textures=[k for k,v in shader_maps.items() if v==entry['texture']]
                # Shader traversal order may be before/after the material; defer validation.
                entry['_connections']=shaders
        if prim.GetTypeName()=='Mesh':
            rel=prim.GetRelationship('material:binding')
            if rel:
                for target in rel.GetTargets():
                    if not stage.GetPrimAtPath(target):
                        issues.append({'severity':'ERROR','message':'Dangling USD material binding: '+str(target)})
    for item in manifest:
        links=item.pop('_connections',{})
        texture=item['texture'];suffix=item['channels']
        requirements={'_B':{'diffuseColor':'rgb'},'_BR':{'diffuseColor':'rgb','roughness':'a'},
                      '_BA':{'diffuseColor':'rgb','opacity':'a'},'_MEO':{'metallic':'r'},
                      '_MESA':{'metallic':'r','opacity':'a'}}.get(suffix,{})
        for name,out in requirements.items():
            link=links.get(name)
            if not link or link[1]!=out or shader_maps.get(link[0])!=texture:
                issues.append({'severity':'ERROR','message':f'USD channel connection invalid: {item["material"]} {name} expected {texture}.{out}'})
    return issues
