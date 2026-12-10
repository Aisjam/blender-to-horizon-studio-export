"""Exercise USD path rewriting, shared textures, collisions and missing/corrupt files."""
import importlib.util
import pathlib
import struct
import sys
import tempfile
import types
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]/'horizon_studio_export'
package=types.ModuleType('horizon_studio_export')
package.__path__=[str(ROOT)]
sys.modules['horizon_studio_export']=package
for name in ('png_tools','texture_validation','packaging'):
    spec=importlib.util.spec_from_file_location('horizon_studio_export.'+name,ROOT/(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
from horizon_studio_export.png_tools import encode_png
from horizon_studio_export.packaging import package_textures,references


def make_png(rgb):
    return encode_png(struct.pack('>HHHH',rgb[0]*257,rgb[1]*257,rgb[2]*257,65535),1,1,depth=8)


class TestPackagedReferences(unittest.TestCase):
    def test_collisions_and_shared_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/'a').mkdir();(root/'b').mkdir()
            (root/'a'/'same.png').write_bytes(make_png((255,0,0)))
            (root/'b'/'same.png').write_bytes(make_png((0,0,255)))
            (root/'b'/'duplicate.png').write_bytes(make_png((255,0,0)))
            usd=root/'asset.usda'
            usd.write_text('a=@./a/same.png@\nb=@./b/same.png@\nc=@./b/duplicate.png@',encoding='utf-8')
            converted, issues=package_textures(usd,normalise=True,options={'colour':'RGB','depth':'8'})
            self.assertEqual(len(converted),2)
            refs=references(usd.read_text())
            self.assertEqual(refs[0],refs[2]);self.assertNotEqual(refs[0],refs[1])
            self.assertTrue(all(ref.startswith('./textures/') for ref in refs))
            self.assertEqual((root/'a'/'same.png').read_bytes(),make_png((255,0,0)))
            self.assertFalse(any(f['severity']=='ERROR' for f in issues))

    def test_invalid_and_missing_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/'bad.png').write_bytes(b'bad')
            usd=root/'asset.usda'
            usd.write_text('a=@./bad.png@ b=@./missing.png@')
            converted, issues=package_textures(usd,normalise=True)
            self.assertFalse(converted)
            self.assertEqual(sum(i['severity']=='ERROR' for i in issues),4) # errors during conversion and final checks

if __name__=='__main__':
    unittest.main()
