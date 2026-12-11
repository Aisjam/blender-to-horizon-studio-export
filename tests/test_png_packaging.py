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
from horizon_studio_export.packaging import package_textures,references,SharedTexturePool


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
            self.assertEqual(refs, ['./textures/same.png', './textures/same02.png', './textures/same.png'])
            self.assertEqual((root/'a'/'same.png').read_bytes(),make_png((255,0,0)))
            self.assertFalse(any(f['severity']=='ERROR' for f in issues))

    def test_clean_filename_and_legacy_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            folder=root/'textures'
            folder.mkdir()
            legacy=folder/'Clouds_hs_9aee1e97f5d3.png'
            red=make_png((255,0,0))
            legacy.write_bytes(red)
            usd=root/'asset.usda'
            usd.write_text(f'asset inputs:file = @./textures/{legacy.name}@')
            converted, issues=package_textures(usd)
            self.assertEqual(converted, ['Clouds.png'])
            self.assertEqual(references(usd.read_text()), ['./textures/Clouds.png'])
            self.assertEqual((folder/'Clouds.png').read_bytes(), red)
            self.assertEqual(legacy.read_bytes(), red)
            self.assertFalse(issues)
            # Repackaging is idempotent; the old hashed file remains untouched.
            self.assertEqual(package_textures(usd)[0], ['Clouds.png'])
            self.assertEqual(len(list(folder.iterdir())), 2)

    def test_normalisation_in_isolated_folder_keeps_original_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            (root/'textures').mkdir()
            source=root/'textures'/'Clouds.png'
            original=make_png((255,0,0))
            source.write_bytes(original)
            usd=root/'asset.usda'
            usd.write_text('asset inputs:file = @./textures/Clouds.png@')
            converted, issues=package_textures(
                usd, normalise=True, options={'colour':'RGBA','depth':'8'},
                texture_folder='packaged_textures')
            self.assertEqual(converted, ['Clouds.png'])
            self.assertEqual(references(usd.read_text()), ['./packaged_textures/Clouds.png'])
            self.assertEqual(source.read_bytes(), original)
            self.assertNotEqual((root/'packaged_textures'/'Clouds.png').read_bytes(), original)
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

class TestSharedTexturePool(unittest.TestCase):
    def _stage(self, root, name, textures):
        staging = root / ('staging_' + name)
        staging.mkdir()
        (staging / 'textures').mkdir()
        refs = []
        for filename, content in textures.items():
            (staging / 'textures' / filename).write_bytes(content)
            refs.append(f'asset inputs:file = @./textures/{filename}@')
        usd = staging / (name + '.usda')
        usd.write_text('\n'.join(refs), encoding='utf-8')
        return usd

    def test_assets_at_root_and_cross_asset_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            red = make_png((255, 0, 0))
            blue = make_png((0, 0, 255))
            pool = SharedTexturePool(root)
            first = self._stage(root, 'Tower', {'stone.png': red})
            second = self._stage(root, 'Platform', {'different_name.png': red, 'stone.png': blue})
            pool.publish(first, root / 'Tower.usda')
            pool.publish(second, root / 'Platform.usda')
            refs_a = references((root / 'Tower.usda').read_text())
            refs_b = references((root / 'Platform.usda').read_text())
            self.assertEqual(refs_a[0], refs_b[0])
            self.assertNotEqual(refs_a[0], refs_b[1])
            self.assertTrue(all(ref.startswith('./textures/') for ref in refs_a + refs_b))
            self.assertEqual((root / refs_a[0]).read_bytes(), red)
            self.assertEqual((root / refs_b[1]).read_bytes(), blue)
            self.assertEqual(len(list((root / 'textures').iterdir())), 2)

            # Fresh pool (later batch / re-export) also reuses existing images.
            third = self._stage(root, 'Arch', {'yet_another.png': red})
            SharedTexturePool(root).publish(third, root / 'Arch.usda')
            self.assertEqual(references((root / 'Arch.usda').read_text()), refs_a)
            self.assertEqual(len(list((root / 'textures').iterdir())), 2)

    def test_publish_uses_clean_name_not_existing_legacy_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root/'textures').mkdir()
            clouds = make_png((255,0,0))
            legacy = root/'textures'/'Clouds_hs_9aee1e97f5d3.png'
            legacy.write_bytes(clouds)
            first = self._stage(root, 'Tower', {'Clouds.png': clouds})
            second = self._stage(root, 'Platform', {'Clouds.png': clouds})
            pool = SharedTexturePool(root)
            pool.publish(first, root/'Tower.usda')
            pool.publish(second, root/'Platform.usda')
            for asset in ('Tower', 'Platform'):
                self.assertEqual(references((root/(asset+'.usda')).read_text()), ['./textures/Clouds.png'])
            self.assertEqual((root/'textures'/'Clouds.png').read_bytes(), clouds)
            self.assertEqual(legacy.read_bytes(), clouds)
            self.assertEqual(len(list((root/'textures').iterdir())), 2)

    def test_packed_map_names_preserved_and_collisions_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            red = make_png((255, 0, 0))
            blue = make_png((0, 0, 255))
            pool = SharedTexturePool(root)
            first = self._stage(root, 'Tower', {'Stone_BR.png': red})
            second = self._stage(root, 'Platform', {'Stone_BR.png': blue, 'Stone_BA.png': red})
            third = self._stage(root, 'Arch', {'Stone_BR.png': blue, 'Other_BR.png': red})
            pool.publish(first, root / 'Tower.usda')
            names = pool.publish(second, root / 'Platform.usda')
            repeated = SharedTexturePool(root).publish(third, root / 'Arch.usda')
            self.assertEqual(names['Stone_BR.png'], 'Stone02_BR.png')
            self.assertEqual(repeated['Stone_BR.png'], names['Stone_BR.png'])
            self.assertEqual(repeated['Other_BR.png'], 'Other_BR.png')
            self.assertEqual(names['Stone_BA.png'], 'Stone_BA.png')
            self.assertEqual((root / 'textures' / 'Stone_BR.png').read_bytes(), red)
            self.assertEqual((root / 'textures' / 'Stone02_BR.png').read_bytes(), blue)

    def test_failed_or_disallowed_publication_leaves_existing_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pool = SharedTexturePool(root)
            asset = root / 'Tower.usda'
            asset.write_text('existing')
            staged = self._stage(root, 'Tower', {'unconverted.jpg': b'raw image'})
            with self.assertRaises(FileExistsError):
                pool.publish(staged, asset, overwrite=False)
            self.assertEqual(asset.read_text(), 'existing')
            self.assertFalse((root / 'textures').exists())
            staged.write_text(staged.read_text() + '\n@./textures/missing.png@')
            with self.assertRaises(FileNotFoundError):
                pool.publish(staged, asset)
            self.assertEqual(asset.read_text(), 'existing')
            self.assertFalse((root / 'textures').exists())

    def test_publish_without_png_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pool = SharedTexturePool(root)
            staged = self._stage(root, 'Tower', {'source.jpg': b'raw image'})
            names = pool.publish(staged, root / 'Tower.usda')
            self.assertEqual(names, {'source.jpg': 'source.jpg'})
            self.assertEqual((root / 'textures' / 'source.jpg').read_bytes(), b'raw image')
            self.assertEqual(references((root / 'Tower.usda').read_text()), ['./textures/source.jpg'])


if __name__=='__main__':
    unittest.main()
