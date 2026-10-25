"""Actual published derivatives, including embedded CAD pixels and typography."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from export_rasters import raster_source
from section_plate import cad_image_layout


class RasterExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogue = json.loads((ROOT / 'public/data/catalogue.json').read_text())
        cls.manifest = json.loads((ROOT / 'public/data/raster-manifest.json').read_text())

    def test_every_entry_has_current_full_card_and_thumbnail_webp_at_required_sizes(self):
        self.assertEqual(set(self.manifest['entries']), {e['id'] for e in self.catalogue['entries']})
        source_hash = hashlib.sha256(json.dumps(self.manifest['renderInputs'], sort_keys=True).encode()).hexdigest()
        for entry in self.catalogue['entries']:
            name = entry['id']
            record = self.manifest['entries'][name]
            svg_hash = hashlib.sha256((ROOT / 'public/plates' / f'{name}.svg').read_bytes()).hexdigest()
            expected = hashlib.sha256((source_hash + svg_hash).encode()).hexdigest()
            self.assertEqual(record['sourceSha256'], expected, f'{name}: raster does not match its master')
            for key, size in [('full', (1600, 1200)), ('card', (480, 360)), ('thumbnail', (160, 120))]:
                path = ROOT / 'public' / record[key]
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), record['artifactSha256'][key], name)
                if key == 'thumbnail':
                    self.assertLessEqual(path.stat().st_size, 12*1024, name)
                    self.assertLess(path.stat().st_size, (ROOT / 'public' / record['card']).stat().st_size, name)
                with Image.open(path) as image:
                    self.assertEqual(image.format, 'WEBP', name)
                    self.assertEqual(image.size, size, name)

    def test_every_cad_raster_retains_the_actual_mesh_render(self):
        # A native SVG renderer can silently omit embedded WebP while still
        # drawing all annotations. Check the geometry's actual coloured area.
        for entry in self.catalogue['entries']:
            if not entry.get('cadModel'):
                continue
            name = entry['id']
            anchors = json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            left, top, width, height = cad_image_layout(anchors)
            bounds = (round(left), round(top), round(left + width), round(top + height))
            with Image.open(ROOT / 'pipeline/output/geometry' / name / 'render/mask.png') as image:
                mask = np.asarray(image.getchannel('A').resize((bounds[2]-bounds[0], bounds[3]-bounds[1]), Image.Resampling.NEAREST)) > 0
            with Image.open(ROOT / 'public/plates' / f'{name}.webp') as image:
                pixels = np.asarray(image.convert('RGB').crop(bounds)).astype(np.int16)
            # Grey stock and pale-orange sections must be recognized too.
            # The white/light render field is excluded by its small deviation.
            coloured = np.sum(255 - pixels, axis=2) > 60
            retained = np.count_nonzero(coloured & mask) / np.count_nonzero(mask)
            self.assertGreater(retained, .80, f'{name}: rendered geometry disappeared from the raster ({retained:.1%})')

    def test_native_renderer_gets_lossless_png_decodes_and_bundled_fonts(self):
        svg = ROOT / 'public/plates/bezel.svg'
        self.assertIn('data:image/webp;base64,', svg.read_text())
        prepared = raster_source(svg)
        self.assertIn('data:image/png;base64,', prepared)
        self.assertNotIn('data:image/webp;base64,', prepared)
        for name, license_name in [('Inter-Regular.ttf', 'Inter-OFL.txt'), ('JetBrainsMono-Regular.ttf', 'JetBrainsMono-OFL.txt'), ('NotoSansSymbols2-Regular.ttf', 'NotoSansSymbols2-OFL.txt')]:
            self.assertTrue((ROOT / 'pipeline/compose/fonts' / name).is_file())
            self.assertIn('SIL OPEN FONT LICENSE', (ROOT / 'pipeline/compose/fonts' / license_name).read_text().upper())

    def test_bundled_fonts_cover_every_displayed_character_including_gdt_symbols(self):
        coverage = set()
        for path in (ROOT / 'pipeline/compose/fonts').glob('*.ttf'):
            with TTFont(path) as font:
                coverage.update(font.getBestCmap())
        characters = set()
        for path in (ROOT / 'public/plates').glob('*.svg'):
            root = ET.parse(path).getroot()
            characters.update(''.join(''.join(element.itertext()) for element in root.iter() if element.tag.endswith('text')))
        missing = {character for character in characters if ord(character) not in coverage}
        self.assertEqual(missing, set(), f'Catalogue glyphs missing from bundled fonts: {missing}')
