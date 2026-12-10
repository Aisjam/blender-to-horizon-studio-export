"""Standalone tests of naming rules and deterministic channel packing."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import importlib.util
pkg=Path(__file__).resolve().parents[1]/'horizon_studio_export'
# Import modules without importing the Blender-only __init__.
import types
sys.modules['horizon_studio_export']=types.ModuleType('horizon_studio_export')
sys.modules['horizon_studio_export'].__path__=[str(pkg)]
from horizon_studio_export import horizon_naming as naming
from horizon_studio_export import channel_packing as packing
from horizon_studio_export import png_tools


def sample(w,h,rgb=(25,89,137),alpha=255):
    raw=bytearray(w*h*8)
    for i in range(w*h):
        for j,v in enumerate((*rgb,alpha)):
            raw[i*8+j*2:i*8+j*2+2]=(v*257).to_bytes(2,'big')
    return png_tools.encode_png(raw,w,h,space='SRGB',rgba=(alpha!=255))


class FakeSocket:
    def __init__(self,value=0,is_linked=False,upstream=None):
        self.default_value=value
        self.is_linked=is_linked
        self.links=[types.SimpleNamespace(from_node=upstream)] if upstream else []


class FakeInputs(dict):
    def get(self,k):return dict.get(self,k)


class FakeNode:
    def __init__(self,typ,inputs=None,active=False):
        self.type=typ
        self.inputs=FakeInputs(inputs or {})
        self.is_active_output=active


class FakeMaterial:
    def __init__(self,shader,mode=''):
        out=FakeNode('OUTPUT_MATERIAL',{'Surface':FakeSocket(is_linked=True,upstream=shader)},True)
        self.use_nodes=True
        self.node_tree=types.SimpleNamespace(nodes=[out,shader])
        self.surface_render_method=mode


class TestNaming(unittest.TestCase):
    def test_suffix_idempotence(self):
        self.assertEqual(naming.material_name('Chronolith Level_Unlit','UNLIT'),'ChronolithLevel_Unlit')
        self.assertEqual(naming.texture_name('Chronolith Level_BR','_BR'),'ChronolithLevel_BR.png')
    def test_collision_suffix_final(self):
        used=set()
        self.assertEqual(naming.material_name('Stone','UNLIT',used),'Stone_Unlit')
        self.assertEqual(naming.material_name('Stone','UNLIT',used),'Stone02_Unlit')
    def test_all_material_suffixes(self):
        self.assertEqual(naming.MATERIAL_SUFFIX['VXC'],'_VXC')
        self.assertEqual(naming.MATERIAL_SUFFIX['UIO'],'_UIO')
        self.assertEqual(naming.MATERIAL_SUFFIX['TRANSPARENT'],'_Transparent')
    def test_pure_emission_unlit(self):
        m=FakeMaterial(FakeNode('EMISSION',{'Color':FakeSocket((1,1,1,1))}))
        self.assertEqual(naming.analyse_material(m)['kind'],'UNLIT')
    def test_principled_emission_not_unlit(self):
        m=FakeMaterial(FakeNode('BSDF_PRINCIPLED',{'Emission Color':FakeSocket((1,1,1,1)),
                                     'Base Color':FakeSocket((1,1,1,1))}))
        self.assertEqual(naming.analyse_material(m)['kind'],'STANDARD')
    def test_alpha_transparency_and_mask(self):
        s=FakeNode('BSDF_PRINCIPLED',{'Alpha':FakeSocket(.5)})
        self.assertEqual(naming.analyse_material(FakeMaterial(s))['kind'],'TRANSPARENT')
        self.assertEqual(naming.analyse_material(FakeMaterial(s,'CLIP'))['kind'],'MASKED')
    def test_transmission_not_opacity(self):
        s=FakeNode('BSDF_PRINCIPLED',{'Alpha':FakeSocket(1),'Transmission Weight':FakeSocket(.8)})
        x=naming.analyse_material(FakeMaterial(s))
        self.assertEqual(x['kind'],'STANDARD')
        self.assertTrue(any('Transmission' in i for i in x['warnings']))
    def test_manual_overrides(self):
        s=FakeNode('BSDF_PRINCIPLED',{'Base Color':FakeSocket((1,1,1,1))})
        self.assertEqual(naming.analyse_material(FakeMaterial(s),'UIO')['kind'],'UIO')


class TestChannelPacking(unittest.TestCase):
    def test_br_rgb_and_alpha_roughness(self):
        rgb=sample(16,256,(12,84,219))
        packed=packing.pack_texture(rgb,{3:.6})
        info=png_tools.parse_png(packed)
        self.assertEqual((info['width'],info['height'],info['bit_depth'],info['colour_type']),(16,256,8,6))
        self.assertEqual(packing.decoded_8bit_pixel(packed),(12,84,219,153))
    def test_base_plus_alpha(self):
        rgba=sample(64,64,(40,90,100),90)
        packed=packing.pack_texture(rgba,{3:(rgba,'a')})
        self.assertEqual(packing.decoded_8bit_pixel(packed),(40,90,100,90))
    def test_mesa_scalar_channels(self):
        packed=packing.pack_texture(None,{0:.5,1:0,2:1,3:.25},resolution=(1,1),space='LINEAR')
        self.assertEqual(packing.decoded_8bit_pixel(packed),(128,0,255,64))
    def test_b_rgb(self):
        result=packing.pack_texture(sample(128,4),{},rgba=False)
        self.assertEqual(png_tools.parse_png(result)['colour_type'],2)
        self.assertEqual((png_tools.parse_png(result)['width'],png_tools.parse_png(result)['height']),(128,4))
    def test_cannot_implicitly_resize(self):
        with self.assertRaisesRegex(ValueError,'dimensions differ'):
            packing.pack_texture(sample(64,64),{3:(sample(32,32),'r')})
    def test_repeat_determinism(self):
        data=sample(32,32)
        self.assertEqual(packing.pack_texture(data,{3:.5}),packing.pack_texture(data,{3:.5}))
    def test_source_image_unchanged(self):
        data=sample(32,32)
        original=bytes(data)
        packing.pack_texture(data,{3:.5})
        self.assertEqual(data,original)

if __name__=='__main__':unittest.main()
