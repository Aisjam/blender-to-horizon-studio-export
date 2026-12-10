"""PNG header/pixel/alpha/collision-independent tests; Blender not required."""
import importlib.util
import pathlib
import struct
import sys
import tempfile
import unittest
import zlib

ROOT=pathlib.Path(__file__).resolve().parents[1]/'horizon_studio_export'
for module in ('png_tools',):
    spec=importlib.util.spec_from_file_location(module,ROOT/(module+'.py'))
    mod=importlib.util.module_from_spec(spec)
    sys.modules[module]=mod
    spec.loader.exec_module(mod)
import png_tools as png


def test_pixels(w,h,alpha=False):
    buff=bytearray(w*h*8)
    for y in range(h):
        for x in range(w):
            v=(x*59+y*17)%256
            struct.pack_into('>HHHH',buff,(y*w+x)*8,v*257,(255-v)*257,4096 if x==0 else 65535, (x+y)*65535//max(1,w+h-2) if alpha else 65535)
    return buff


class TestPNG(unittest.TestCase):
    def test_header_modes_depths_and_alpha(self):
        for depth in (8,16):
            for alpha in (False,True):
                raw=png.encode_png(test_pixels(16,9,alpha),16,9,depth=depth,rgba=alpha,space='SRGB')
                m=png.parse_png(raw)
                self.assertEqual((m['width'],m['height'],m['bit_depth'],m['colour_type'],m['interlaced']),
                                 (16,9,depth,6 if alpha else 2,False))
                self.assertEqual(m['alpha'],alpha)

    def test_no_resize_palette_preservation(self):
        raw=png.encode_png(test_pixels(32,64),32,64)
        self.assertEqual(png.normalise_png(raw,colour='PRESERVE',depth='PRESERVE',
                          resolution='ORIGINAL',strip_metadata=True),raw)
        info=png.parse_png(raw)
        self.assertEqual((info['width'],info['height']),(32,64))

    def test_convert_rgb_and_16_to_8(self):
        source=test_pixels(8,8,True)
        raw=png.encode_png(source,8,8,depth=16,rgba=True)
        cooked=png.normalise_png(raw,colour='RGB',depth='8',color_space='SRGB')
        info=png.parse_png(cooked)
        self.assertEqual((info['colour_type'],info['bit_depth']),(2,8))
        self.assertTrue(info['srgb'])
        self.assertLessEqual(abs(int.from_bytes(png.rgba_pixels(cooked)[4:6], 'big') - int.from_bytes(png.rgba_pixels(raw)[4:6], 'big')), 128)  # expected 16->8 quantisation

    def test_alpha_preservation(self):
        original=test_pixels(4,6,True)
        encoded=png.encode_png(original,4,6,rgba=True,depth=8)
        normal=png.normalise_png(encoded,colour='RGBA',depth='8')
        self.assertEqual(png.rgba_pixels(normal),png.rgba_pixels(encoded))

    def test_rectangular_no_upscale(self):
        src=png.encode_png(test_pixels(16,256),16,256)
        out=png.normalise_png(src,colour='RGB',depth='8')
        self.assertEqual((png.parse_png(out)['width'],png.parse_png(out)['height']),(16,256))
        for dim in (32,64,128):
            raw=png.encode_png(test_pixels(dim,dim),dim,dim)
            out=png.normalise_png(raw,colour='RGB',depth='8',power_of_two='NEAREST')
            self.assertEqual((png.parse_png(out)['width'],png.parse_png(out)['height']),(dim,dim))

    def test_interlaced_round_trip(self):
        raw=png.encode_png(test_pixels(9,7,True),9,7,rgba=True,interlace=True)
        self.assertTrue(png.parse_png(raw)['interlaced'])
        fixed=png.normalise_png(raw,colour='RGBA',depth='8',interlace=False)
        self.assertFalse(png.parse_png(fixed)['interlaced'])
        self.assertEqual(png.rgba_pixels(raw),png.rgba_pixels(fixed))

    def test_16bit_preservation(self):
        original=test_pixels(7,5)
        raw=png.encode_png(original,7,5,depth=16)
        normal=png.normalise_png(raw,colour='RGB',depth='16')
        self.assertEqual(png.parse_png(normal)['bit_depth'],16)
        self.assertEqual(png.rgba_pixels(raw),png.rgba_pixels(normal))

    def test_detect_damage(self):
        image=png.encode_png(test_pixels(3,3),3,3)
        with self.assertRaises(png.PNGError):
            png.parse_png(b'notpng')
        broken=bytearray(image)
        broken[-20]^=1
        with self.assertRaises(png.PNGError):
            png.parse_png(bytes(broken))

    def test_generate_suite(self):
        with tempfile.TemporaryDirectory() as d:
            paths=png.generate_test_textures(d)
            self.assertEqual(len(paths),8)
            expected={'test_032.png':(32,32,2,8),'test_064.png':(64,64,2,8),
                      'test_128.png':(128,128,2,8),'test_256.png':(256,256,2,8),
                      'test_512.png':(512,512,2,8),'test_alpha.png':(128,128,6,8),
                      'test_rectangular.png':(16,256,2,8),'test_16bit.png':(128,128,2,16)}
            for p in paths:
                i=png.inspect_file(p)
                self.assertEqual((i['width'],i['height'],i['colour_type'],i['bit_depth']),expected[pathlib.Path(p).name])
                self.assertFalse(i['interlaced'])
                self.assertTrue(i['srgb'])

    def test_indexed_and_grayscale_and_metadata(self):
        try:
            from PIL import Image,PngImagePlugin
        except ImportError:
            self.skipTest('Pillow not installed')
        with tempfile.TemporaryDirectory() as d:
            for mode in ('P','L','LA'):
                img=Image.new(mode,(5,3))
                if mode=='P':
                    img.putpalette([255,0,0,0,255,0]+[0]*762)
                    img.putdata([0,1,0,1,0]*3)
                data=PngImagePlugin.PngInfo();data.add_text('Author','Test')
                path=pathlib.Path(d)/'in.png'
                img.save(path,pnginfo=data)
                original=path.read_bytes()
                info=png.parse_png(original)
                self.assertEqual(info['indexed'],mode=='P')
                normal=png.normalise_png(original,colour='RGB',depth='8',strip_metadata=True)
                after=png.parse_png(normal)
                self.assertEqual((after['colour_type'],after['bit_depth']),(2,8))
                self.assertEqual(after['metadata'],[])
                self.assertEqual(after['width'],5)
                self.assertEqual(after['height'],3)

    def test_resize_modes(self):
        src=png.encode_png(test_pixels(8,4),8,4)
        for method in ('NEAREST','BILINEAR','BICUBIC'):
            cooked=png.normalise_png(src,colour='RGB',depth='8',resolution='32',resampling=method)
            self.assertEqual((png.parse_png(cooked)['width'],png.parse_png(cooked)['height']),(32,16))


if __name__=='__main__':
    unittest.main()

class TestPNGExternalReader(unittest.TestCase):
    def test_indexed_palette_pixels_preserved(self):
        try:
            from PIL import Image
            import io
        except ImportError:
            self.skipTest('Pillow not installed')
        original=Image.new('P',(4,1))
        original.putpalette([10,20,30,200,150,100]+[0]*762)
        original.putdata([0,1,0,1])
        stream=io.BytesIO();original.save(stream,format='PNG',transparency=bytes([255,64]))
        raw=stream.getvalue()
        self.assertEqual(png.parse_png(raw)['colour_type'],3)
        pixels=png.rgba_pixels(raw)
        self.assertEqual(struct.unpack_from('>HHHH',pixels,0),(10*257,20*257,30*257,65535))
        self.assertEqual(struct.unpack_from('>HHHH',pixels,8),(200*257,150*257,100*257,64*257))
        normal=png.normalise_png(raw,colour='RGBA',depth='8')
        self.assertEqual(png.rgba_pixels(normal),pixels)
