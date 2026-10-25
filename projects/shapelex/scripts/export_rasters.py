"""Export uniform full-size, card and thumbnail WebPs using pinned, bundled typography."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import base64
import hashlib
from io import BytesIO
from importlib.metadata import version
import json
import re
from pathlib import Path
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline' / 'geometry'))
from artifact_identity import file_sha256, write_bytes_if_changed, write_json_if_changed


def raster_source(svg):
    # resvg's native image decoder does not support embedded WebP. Decode
    # each already validated plate image losslessly to PNG for this renderer.
    # The source SVG and the geometry pixels are preserved.
    def png_href(match):
        with Image.open(BytesIO(base64.b64decode(match.group(1)))) as image:
            output = BytesIO()
            image.save(output, format='PNG')
        return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()
    return re.sub(r'data:image/webp;base64,([^"\s]+)', png_href, svg.read_text())


def export_rasters(ids=None, workers=4):
    catalogue = json.loads((ROOT / 'public/data/catalogue.json').read_text())
    manifest_path = ROOT / 'public/data/raster-manifest.json'
    old = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    previous = old.get('entries', {})
    fonts = ROOT / 'pipeline/compose/fonts'
    source = {
        'exporter': file_sha256(Path(__file__)),
        'worker': file_sha256(ROOT / 'pipeline/compose/raster-worker.mjs'),
        'fonts': {p.name: file_sha256(p) for p in sorted(fonts.glob('*.ttf'))},
        'renderer': json.loads((ROOT / 'node_modules/@resvg/resvg-js/package.json').read_text())['version'],
        'pillow': version('Pillow'),
        'fullSize': [1600, 1200], 'cardSize': [480, 360], 'thumbnailSize': [160, 120], 'quality': [90, 85, 80],
    }
    source_hash = hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest()
    records = dict(previous)
    local = threading.local(); processes = []; guard = threading.Lock()
    cache = ROOT / 'pipeline/output/rasters'
    cache.mkdir(parents=True, exist_ok=True)
    jobs = []; reused = 0
    def outputs_for(identifier):
        return {'full': ROOT / 'public/plates' / f'{identifier}.webp',
                'card': ROOT / 'public/cards' / f'{identifier}.webp',
                'thumbnail': ROOT / 'public/thumbs' / f'{identifier}.webp'}
    for entry in catalogue['entries']:
        identifier = entry['id']
        if ids and identifier not in ids: continue
        svg = ROOT / 'public/plates' / f'{identifier}.svg'
        fingerprint = hashlib.sha256((source_hash + file_sha256(svg)).encode()).hexdigest()
        candidates = [previous.get(identifier, {})]
        try: candidates.append(json.loads((cache / f'{identifier}.json').read_text()))
        except (OSError, ValueError): pass
        record = next((record for record in candidates
                       if record.get('sourceSha256') == fingerprint and all(
                           path.is_file() and file_sha256(path) == record.get('artifactSha256', {}).get(key)
                           for key, path in outputs_for(identifier).items())), None)
        if record:
            records[identifier] = record; reused += 1
        else: jobs.append((identifier, fingerprint))
    def render_one(job):
        identifier, fingerprint = job
        worker = getattr(local, 'worker', None)
        if worker is None:
            worker = subprocess.Popen(['node', str(ROOT / 'pipeline/compose/raster-worker.mjs')],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=ROOT)
            local.worker = worker
            with guard: processes.append(worker)
        svg = ROOT / 'public/plates' / f'{identifier}.svg'
        worker.stdin.write(json.dumps({'svg': str(svg), 'content': raster_source(svg)}) + '\n')
        worker.stdin.flush()
        line = worker.stdout.readline()
        if not line: raise RuntimeError(f'{identifier}: raster renderer stopped before returning an image')
        result = json.loads(line)
        if 'error' in result: raise ValueError(f"{identifier}: {result['error']}")
        image = Image.open(BytesIO(base64.b64decode(result['png']))).convert('RGB')
        if image.size != (1600, 1200): raise ValueError(f'{identifier}: incorrect full raster dimensions')
        outputs = outputs_for(identifier)
        for key, size, quality in (('full', (1600, 1200), 90), ('card', (480, 360), 85), ('thumbnail', (160, 120), 80)):
            output = BytesIO()
            image.resize(size, Image.Resampling.LANCZOS).save(output, format='WEBP', quality=quality, method=6)
            encoded = output.getvalue()
            if key == 'thumbnail' and len(encoded) > 12*1024:
                raise ValueError(f'{identifier}: thumbnail exceeds 12 KiB delivery ceiling')
            with Image.open(BytesIO(encoded)) as check:
                if check.size != size or check.format != 'WEBP': raise ValueError(f'{identifier}: invalid {key} WebP')
            outputs[key].parent.mkdir(parents=True, exist_ok=True)
            write_bytes_if_changed(outputs[key], encoded)
        record = {'sourceSha256': fingerprint,
                  'artifactSha256': {key:file_sha256(path) for key,path in outputs.items()},
                  'full': f'plates/{identifier}.webp', 'card': f'cards/{identifier}.webp',
                  'thumbnail': f'thumbs/{identifier}.webp'}
        write_json_if_changed(cache / f'{identifier}.json', record)
        return identifier, record
    print(f'Rasterizing {len(jobs)} plate/card/thumbnail sets; reusing {reused}', flush=True)
    try:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for i, future in enumerate(as_completed([executor.submit(render_one, job) for job in jobs]), 1):
                identifier, record = future.result(); records[identifier] = record
                if i % 50 == 0 or i == len(jobs): print(f'Rasterized {i}/{len(jobs)}', flush=True)
    finally:
        for process in processes:
            process.stdin.close()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()
    current_ids = {entry['id'] for entry in catalogue['entries']}
    records = {key:record for key,record in records.items() if key in current_ids}
    write_json_if_changed(manifest_path, {'schemaVersion':1, 'renderInputs':source, 'entries':records})
    print(f'Exported {len(jobs)} plate/card/thumbnail WebP sets; reused {reused} unchanged sets.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--id', action='append', dest='ids')
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 8: parser.error('workers must be 1..8')
    export_rasters(args.ids, args.workers)
