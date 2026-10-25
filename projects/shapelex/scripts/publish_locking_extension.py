#!/usr/bin/env python3
"""Publish the conceptual locking extension over an existing catalogue snapshot.

Old CAD plates/models stay attached to their previously published content. This
command does not promote pending CAD source edits or bypass full-build evidence
checks. It stages the extension's raster assets before committing catalogue data.
"""
from collections import Counter
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import xml.etree.ElementTree as ET
import yaml

import build_catalog as builder
import export_rasters as rasters
from import_locking_library import FIELDS
from review_identity import review_fingerprint

ROOT=Path(__file__).resolve().parents[1]
PUBLIC=ROOT/'public'
def encode(value):return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
def sha(value):return hashlib.sha256(value).hexdigest()
def write(path,payload):builder.write_bytes_if_changed(path,payload)


def main():
    source=yaml.safe_load(builder.SOURCE.read_text())
    builder.validate(source)
    source_by_id={e['id']:e for e in source}
    library=yaml.safe_load((ROOT/'content/locking-library.yaml').read_text())
    groups=library['groups']
    path=PUBLIC/'data/catalogue.json'
    if not path.is_file():
        raise ValueError('No published catalogue exists. Run the normal complete build first.')
    before=path.read_bytes(); catalogue=json.loads(before)
    published={e['id']:e for e in catalogue['entries']}
    if len(published)!=len(catalogue['entries']):raise ValueError('Published IDs are not unique.')
    if set(published)-set(source_by_id):raise ValueError('Published terms were removed from source; use a full build.')
    omitted=[e['id'] for e in source if e['id'] not in published and e['category']!='locking']
    if omitted:raise ValueError(f'Unpublished unrelated terms require a full build: {omitted[:5]}')
    members=[e for e in source if e['category']=='locking' or 'locking' in e.get('relatedCategories',[])]
    new_plates=[]; affected=[]
    for source_entry in members:
        identifier=source_entry['id']; old=published.get(identifier)
        if source_entry['category']=='locking':
            if old and old.get('cadModel'):raise ValueError(f'{identifier}: cannot replace a published CAD plate with a schematic.')
            entry=deepcopy(source_entry)
            entry.update(cadModel=None,geometryRender=None,illustrationStatus='mechanism-schematic')
            entry['reviewFingerprint']=review_fingerprint(entry,builder.plate_svg(entry).encode())
            published[identifier]=entry;new_plates.append(entry)
        else:
            if old is None:raise ValueError(f'{identifier}: existing related term has no published snapshot.')
            entry=old
            for field in (*FIELDS,'aliases','hiddenAliases','misspellings','confusedWith','tags'):
                if field in source_entry:entry[field]=deepcopy(source_entry[field])
            plate=(PUBLIC/'plates'/f'{identifier}.svg').read_bytes()
            entry['reviewFingerprint']=review_fingerprint(entry,plate)
        affected.append(entry)
    for mapping in yaml.safe_load(builder.SEARCH_MAPPINGS_SOURCE.read_text()):
        for identifier in mapping['ids']:
            if identifier not in published:raise ValueError(f'Unknown search target: {identifier}')
            entry=published[identifier]
            if entry not in affected:continue
            if mapping['query'] not in entry.setdefault('tags',[]):entry['tags'].append(mapping['query'])
            if identifier==mapping['ids'][0] and mapping['query'] not in entry.setdefault('priorityTags',[]):entry['priorityTags'].append(mapping['query'])
    builder.merge_review_state(list(published.values()))
    # Verify names and reciprocal relationships on the actual merged snapshot.
    properties=json.loads((ROOT/'schema/entries.schema.json').read_text())['items']['properties']
    builder.validate([{k:v for k,v in e.items() if k in properties} for e in published.values()])
    text_guard=builder.validate_plate_text(new_plates)
    categories=[]
    for category in yaml.safe_load(builder.TAXONOMY_SOURCE.read_text()):
        count=sum(e['category']==category['id'] or category['id'] in e.get('relatedCategories',[]) for e in published.values())
        categories.append({'id':category['id'],'code':category['code'],'name':category['name'],'count':count})
    catalogue.update(entries=list(published.values()),categories=categories,lockingGroups=groups)
    payload=encode(catalogue)
    # Rasterise only the new schematic plates, independently of stale CAD source.
    with tempfile.TemporaryDirectory(prefix='shapelex-locking-',dir=ROOT/'pipeline/output') as temporary:
        stage=Path(temporary);(stage/'public/data').mkdir(parents=True);(stage/'public/plates').mkdir();(stage/'public/cards').mkdir()
        (stage/'pipeline').symlink_to(ROOT/'pipeline',target_is_directory=True)
        (stage/'node_modules').symlink_to(ROOT/'node_modules',target_is_directory=True)
        (stage/'public/data/catalogue.json').write_bytes(payload)
        manifest=PUBLIC/'data/raster-manifest.json'
        if manifest.exists():shutil.copyfile(manifest,stage/'public/data/raster-manifest.json')
        for entry in new_plates:
            svg=builder.plate_svg(entry).encode();ET.fromstring(svg)
            (stage/'public/plates'/f'{entry["id"]}.svg').write_bytes(svg)
            for folder in ('plates','cards'):
                existing=PUBLIC/folder/f'{entry["id"]}.webp'
                if existing.is_file():shutil.copyfile(existing,stage/'public'/folder/existing.name)
        old_root=rasters.ROOT
        try:
            rasters.ROOT=stage
            rasters.export_rasters({e['id'] for e in new_plates})
        finally:rasters.ROOT=old_root
        # A failed rendering step leaves the previous catalogue usable.
        for entry in new_plates:
            identifier=entry['id']
            for folder,suffix in [('plates','svg'),('plates','webp'),('cards','webp')]:
                target=PUBLIC/folder/f'{identifier}.{suffix}'
                write(target,(stage/'public'/folder/f'{identifier}.{suffix}').read_bytes())
        write(manifest,(stage/'public/data/raster-manifest.json').read_bytes())
    provenance_path=PUBLIC/'data/locking-extension.json'
    previous=json.loads(provenance_path.read_text()) if provenance_path.exists() else {}
    baseline=previous.get('baselineCatalogueSha256',sha(before))
    provenance={'schemaVersion':1,'mode':'scoped-schematic-extension','baselineCatalogueSha256':baseline,
                'publishedCatalogueSha256':sha(payload),'newMechanismCount':len(new_plates),'relatedExistingCount':len(members)-len(new_plates),
                'memberIds':[e['id'] for e in members],'groupCount':len(groups),
                'sourceSha256':sha((ROOT/'content/locking-library.yaml').read_bytes()),
                'diagramSourceSha256':sha((ROOT/'scripts/locking_diagrams.py').read_bytes()),
                'textLayoutGuard':text_guard,'contentReview':'pending','tests':'deferred',
                'cadBuild':'Existing published geometry retained. Pending CAD source changes require the normal full build.'}
    coverage_path=PUBLIC/'data/plate-coverage.json'
    coverage=json.loads(coverage_path.read_text())
    coverage.update(entryCount=len(published),counts=dict(Counter(e['illustrationStatus'] for e in published.values())),
                    draftCount=sum(e.get('contentStatus')=='draft-imported' for e in published.values()),
                    lockingExtension={'newMechanismCount':len(new_plates),'textLayoutGuard':text_guard,'tests':'deferred'})
    write(coverage_path,encode(coverage));write(provenance_path,encode(provenance))
    for asset in ('index.html','styles.css','app.js','search.js','manifest.webmanifest','icon.svg'):
        write(PUBLIC/asset,(ROOT/asset).read_bytes())
    # Commit data after its images exist; service worker version is last.
    write(path,payload);write(path.with_suffix('.json.gz'),gzip.compress(payload,compresslevel=9,mtime=0))
    write(PUBLIC/'service-worker.js',builder.service_worker_payload(payload))
    print(f'Published {len(new_plates)} schematic plates and {len(members)} locking members in {len(groups)} groups; {len(published)} unique terms overall.')

if __name__=='__main__':main()
