"""Deterministic, self-contained fonts for portable catalogue SVG masters."""
from __future__ import annotations

import base64
import re
import hashlib
import inspect
import fontTools
from font_subset_cache import cached_subset
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET
from fontTools import subset
from fontTools.ttLib import TTFont

FONT_ROOT = Path(__file__).resolve().parents[1] / 'pipeline/compose/fonts'
FACES = (
    ('Inter', 'Inter-Regular.ttf', '400', 'normal'),
    ('Inter', 'Inter-SemiBold.ttf', '600', 'normal'),
    ('Inter', 'Inter-Bold.ttf', '700', 'normal'),
    ('Inter', 'Inter-Italic.ttf', '400', 'italic'),
    ('JetBrains Mono', 'JetBrainsMono-Regular.ttf', '400', 'normal'),
    ('JetBrains Mono', 'JetBrainsMono-Bold.ttf', '700', 'normal'),
    ('Noto Sans Symbols', 'NotoSansSymbols.ttf', '100 900', 'normal'),
    ('Noto Sans Symbols 2', 'NotoSansSymbols2-Regular.ttf', '400', 'normal'),
    ('Noto Sans Math', 'NotoSansMath-Regular.ttf', '400', 'normal'),
)

def _build_subset_woff(filename: str, characters: str) -> bytes:
    font = TTFont(FONT_ROOT / filename, recalcTimestamp=False)
    available = set(font.getBestCmap())
    options = subset.Options()
    options.drop_tables += ['FFTM']
    options.name_IDs = ['*']  # Retain copyright and OFL licence metadata.
    options.name_legacy = True
    options.name_languages = ['*']
    worker = subset.Subsetter(options=options)
    worker.populate(unicodes=sorted(available.intersection(map(ord, characters))))
    worker.subset(font)
    # Derived subsets have their own internal names; the CSS aliases preserve
    # the same family selection as the bundled full-font raster renderer.
    family = 'ShapeLex ' + filename.removesuffix('.ttf')
    for record in font['name'].names:
        if record.nameID in {1, 3, 4, 6, 16}:
            value = family.replace(' ', '') if record.nameID == 6 else family
            record.string = value.encode(record.getEncoding(), errors='replace')
    font.flavor = 'woff'
    output = BytesIO()
    font.save(output, reorderTables=True)
    font.close()
    return output.getvalue()



@lru_cache(maxsize=16)
def font_source_sha(filename):
    return hashlib.sha256((FONT_ROOT/filename).read_bytes()).hexdigest()

@lru_cache(maxsize=1024)
def subset_woff(filename: str, characters: str) -> bytes:
    characters=''.join(sorted(set(characters)))
    inputs={'font':font_source_sha(filename),'filename':filename,'characters':characters,
            'producer':hashlib.sha256(inspect.getsource(_build_subset_woff).encode()).hexdigest(),
            'fontTools':fontTools.__version__}
    return cached_subset(FONT_ROOT.parents[1]/'output/font-subsets',inputs,lambda:_build_subset_woff(filename,characters))


def font_usage(root):
    """Collect glyphs for the actual CSS face used by each visible text node."""
    rules=[]
    for node in root.iter():
        if node.tag.rsplit('}',1)[-1]=='style':
            for selectors,body in re.findall(r'([^{}]+)\{([^{}]+)\}',node.text or ''):
                declarations=dict((key.strip(),value.strip()) for key,value in re.findall(r'([\w-]+)\s*:\s*([^;]+)',body))
                rules.extend((selector.strip(),declarations) for selector in selectors.split(','))
    usage={face[1]:set() for face in FACES}
    for node in root.iter():
        if node.tag.rsplit('}',1)[-1]!='text':continue
        classes=set(node.get('class','').split())
        style={'font-family':'Inter','font-weight':'400','font-style':'normal'}
        style.update({key:node.attrib[key] for key in style if key in node.attrib})
        for selector,declarations in rules:
            if selector=='text' or (selector.startswith('.') and selector[1:] in classes):style.update(declarations)
        style.update(dict((key.strip(),value.strip()) for key,value in re.findall(r'([\w-]+)\s*:\s*([^;]+)',node.get('style',''))))
        family=style['font-family'].split(',')[0].strip("'\" ")
        weight=700 if style['font-weight']=='bold' else int(style['font-weight'])
        if family=='JetBrains Mono':primary='JetBrainsMono-Bold.ttf' if weight>=600 else 'JetBrainsMono-Regular.ttf'
        elif style['font-style']=='italic':primary='Inter-Italic.ttf'
        else:primary='Inter-Bold.ttf' if weight>=700 else 'Inter-SemiBold.ttf' if weight>=600 else 'Inter-Regular.ttf'
        for character in ''.join(node.itertext()):
            filename=next((name for name in (primary,'NotoSansSymbols.ttf','NotoSansSymbols2-Regular.ttf','NotoSansMath-Regular.ttf','JetBrainsMono-Bold.ttf' if weight>=600 else 'JetBrainsMono-Regular.ttf') if ord(character) in font_cmap(name)),None)
            if filename:usage[filename].add(character)
            elif not character.isspace():raise ValueError(f'No bundled font contains U+{ord(character):04X}')
    return usage


def embed_plate_fonts(svg: str) -> str:
    usage=font_usage(ET.fromstring(svg))
    rules=[]
    for family,filename,weight,style in FACES:
        characters=''.join(sorted(usage[filename]))
        if not characters:continue
        encoded=base64.b64encode(subset_woff(filename,characters)).decode('ascii')
        rules.append(f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:{style};src:url(data:font/woff;base64,{encoded}) format('woff')}}")
    return svg.replace('<style>','<style>'+''.join(rules),1)


@lru_cache(maxsize=16)
def font_cmap(filename: str) -> frozenset[int]:
    with TTFont(FONT_ROOT / filename) as font:
        return frozenset(font.getBestCmap())

@lru_cache(maxsize=16)
def metric_font(filename: str, size: int):
    from PIL import ImageFont
    font = ImageFont.truetype(str(FONT_ROOT / filename), size)
    if filename == 'NotoSansSymbols.ttf':
        font.set_variation_by_axes([700])
    return font


@lru_cache(maxsize=4096)
def fallback_text_width(text: str, primary: str, size: int) -> float:
    candidates = (primary, 'NotoSansSymbols.ttf', 'NotoSansSymbols2-Regular.ttf', 'NotoSansMath-Regular.ttf', 'JetBrainsMono-Bold.ttf')
    runs = []
    for character in text:
        filename = next((name for name in candidates if ord(character) in font_cmap(name)), primary)
        if runs and runs[-1][0] == filename:
            runs[-1][1] += character
        else:
            runs.append([filename, character])
    return sum(float(metric_font(name, size).getlength(run)) for name, run in runs)
