"""Check actual exported subset glyphs, metrics and deterministic bytes."""
import base64
from io import BytesIO
from pathlib import Path
import re
import sys
import unittest
from fontTools.ttLib import TTFont
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from portable_fonts import _build_subset_woff, FONT_ROOT, embed_plate_fonts, subset_woff, fallback_text_width

class PortableFontsTests(unittest.TestCase):
    def test_subset_keeps_engineering_symbols_and_licence(self):
        data = subset_woff('NotoSansSymbols.ttf', '⌀⌴')
        font = TTFont(BytesIO(data))
        self.assertTrue({ord('⌀'), ord('⌴')} <= set(font.getBestCmap()))
        self.assertIn('ShapeLex', font['name'].getDebugName(1))
        self.assertTrue(font['name'].getDebugName(13))
        subset_woff.cache_clear()
        self.assertEqual(data, subset_woff('NotoSansSymbols.ttf', '⌀⌴'))
        self.assertEqual(data, _build_subset_woff('NotoSansSymbols.ttf', '⌀⌴'))

    def test_svg_contains_reopenable_font_data(self):
        svg = embed_plate_fonts('<svg><style>text{font-family:Inter}</style><text>⌀6.6 Counterbore</text></svg>')
        fonts = re.findall('data:font/woff;base64,([A-Za-z0-9+/=]+)', svg)
        self.assertEqual(len(fonts), 2)
        for encoded in fonts:
            with TTFont(BytesIO(base64.b64decode(encoded))) as font:
                self.assertEqual(font.flavor, 'woff')
        self.assertNotIn('https:', svg)

    def test_fallback_width_uses_actual_symbol_advance(self):
        mono = ImageFont.truetype(str(FONT_ROOT / 'JetBrainsMono-Bold.ttf'), 22)
        symbol = ImageFont.truetype(str(FONT_ROOT / 'NotoSansSymbols.ttf'), 22)
        symbol.set_variation_by_axes([700])
        expected = symbol.getlength('⌴') + mono.getlength('11')
        self.assertAlmostEqual(fallback_text_width('⌴11', 'JetBrainsMono-Bold.ttf', 22), expected)
        self.assertNotEqual(expected, mono.getlength('⌴11'))

if __name__ == '__main__':
    unittest.main()
