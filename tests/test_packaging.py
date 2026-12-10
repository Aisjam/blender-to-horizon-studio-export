"""Pure-text USDA reference tests. Run with python -m unittest discover -s tests."""
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'horizon_studio_export'))
import packaging as usd_packaging


class TestUSDAReferences(unittest.TestCase):
    def test_reference_parser(self):
        sample = 'asset inputs:texture:file = @./textures/color_0C0C0C.exr@'
        self.assertEqual(usd_packaging.references(sample), ['./textures/color_0C0C0C.exr'])

    def test_texture_classification(self):
        self.assertTrue(usd_packaging.is_texture_reference('./textures/a.png'))
        self.assertFalse(usd_packaging.is_texture_reference('./other.usda'))


if __name__ == '__main__':
    unittest.main()
