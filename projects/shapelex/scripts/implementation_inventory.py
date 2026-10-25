#!/usr/bin/env python3
"""Report source implementation and artifact state without building or testing.

Geometry support means a generator is registered, not that it has passed QA.
Vector candidates are deliberately not counted as completed CAD models.
"""
from collections import Counter,defaultdict
import csv
import json
from pathlib import Path
import sys
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from generate import SUPPORTED
from artifact_identity import geometry_record_is_current,render_record_is_current

VECTOR_CATEGORIES={'curve','dimension-gdt','view','topology','continuity'}
TERM_SPECIFIC_VECTOR_CATEGORIES={'curve','topology','continuity','dimension-gdt','view'}


def inventory():
    entries=yaml.safe_load((ROOT/'content/entries.yaml').read_text())
    manifest=json.loads((ROOT/'pipeline/output/geometry/manifest.json').read_text())
    records={r['id']:r for r in manifest['entries']}
    renders={r['id']:r for r in manifest.get('renders',[])}
    try:last_batch=json.loads((ROOT/'pipeline/output/geometry/batch-report.json').read_text())
    except (OSError,ValueError):last_batch={}
    attempts={r['id']:r for r in last_batch.get('entries',[])}
    rows=[]
    for entry in entries:
        name=entry['id'];record=records.get(name)
        supported=entry['variant'] in SUPPORTED
        current=bool(record and geometry_record_is_current(entry,record,ROOT/'pipeline/output/geometry'/name))
        current_render=bool(current and name in renders and render_record_is_current(renders[name],record,ROOT/'pipeline/output/geometry'/name))
        if current:
            state='generated-current-source'
        elif record:
            state='source-changed-regeneration-pending'
        elif supported and attempts.get(name,{}).get('state') in {'failed','timeout'}:
            state='generation-failed'
        elif supported:
            state='implemented-generation-pending'
        elif entry['category']=='locking' and entry.get('lockingDiagram'):
            state='vector-diagram-implemented-review-pending'
        elif entry['category'] in VECTOR_CATEGORIES:
            state='term-specific-vector-source-implemented-review-pending'
        else:
            state='geometry-implementation-pending'
        rows.append({'id':name,'name':entry['name'],'category':entry['category'],
                     'variant':entry['variant'],'implementationState':state,
                     'illustrationSourceState':(
                         'covered-by-existing-family-renderer' if supported else
                         'term-specific-implemented-content-review-pending'
                         if entry['category'] in TERM_SPECIFIC_VECTOR_CATEGORIES else
                         'mechanism-schematic-implemented-review-pending'
                         if entry['category']=='locking' and entry.get('lockingDiagram') else
                         'vector-diagram-implementation-or-audit-pending'
                         if entry['category'] in VECTOR_CATEGORIES else
                         'covered-by-existing-family-renderer'
                     ),
                     'geometryRegistered':supported,'generatedRecordExists':bool(record),
                     'renderRecordExists':name in renders,
                     'currentGeometry':current,'currentRender':current_render,
                     'generationError':attempts.get(name,{}).get('error') if not current else None,
                     'contentReviewPending':entry.get('contentStatus')=='draft-imported',
                     'genericDimensions':any(d['label'] in {'Illustration scale','Reference span'} for d in entry['sampleDims'])})
    groups=defaultdict(list)
    for row in rows:groups[row['category']].append(row)
    counts=Counter(r['implementationState'] for r in rows)
    illustration_counts=Counter(r['illustrationSourceState'] for r in rows)
    result={'mode':'source-and-artifact-inventory-no-test-suite-run',
            'plan':'3d-shape-vocabulary-library-IMPLEMENTATION-PLAN-v2.md',
            'catalogueEntries':len(entries),'categories':len(groups),
            'registeredGeometryImplementations':sum(r['geometryRegistered'] for r in rows),
            'generatedGeometryRecords':len(records),'counts':dict(counts),
            'currentGeometryRecords':sum(r['currentGeometry'] for r in rows),
            'currentRenderRecords':sum(r['currentRender'] for r in rows),
            'genericDimensionEntries':sum(r['genericDimensions'] for r in rows),
            'importedDrafts':sum(r['contentReviewPending'] for r in rows),
            'termSpecificIllustrations':illustration_counts['term-specific-implemented-content-review-pending'],
            'vectorIllustrationCounts':dict(illustration_counts),
            'tests':'Production exports and renders enforce artifact-integrity checks; full regression results are recorded separately in reports/.',
            'optionalExcluded':['AI styling','remote identification backend','public hosting'],
            'entries':rows}
    out=ROOT/'pipeline/output/implementation-inventory.json'
    out.write_text(json.dumps(result,indent=2)+'\n')
    with (ROOT/'docs/IMPLEMENTATION-BACKLOG.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    text=['# Current implementation inventory','',
          'Generated by `npm run implementation:inventory`. This inspects source registration and existing manifests; it does not generate geometry, run tests, or approve content.','',
          f'- Catalogue: {len(entries):,} terms in {len(groups)} categories.',
          f'- Registered geometry implementations: {result["registeredGeometryImplementations"]:,}.',
          f'- Entries with a generic “Illustration scale” or “Reference span” dimension: {result["genericDimensionEntries"]:,}.',
          f'- Generated geometry records in the current manifest: {len(records):,}.',
          f'- Current geometry records with matching artifact hashes: {result["currentGeometryRecords"]:,}.',
          f'- Current complete render records: {result["currentRenderRecords"]:,}.',
          f'- Imported content drafts awaiting review: {result["importedDrafts"]:,}.',
          f'- Term-specific vector illustrations implemented: {result["termSpecificIllustrations"]:,} (draft review pending).',
          f'- Vector diagram implementation/audit still pending: {illustration_counts["vector-diagram-implementation-or-audit-pending"]:,}.',
          f'- New locking schematics implemented: {counts["vector-diagram-implemented-review-pending"]}.',
          '- Regression evidence is recorded in reports/. Source implementation alone is not proof of geometric correctness.',
          '', '| Category | Entries | Geometry source registered | Existing geometry records | Vector work/audit pending | Geometry implementation pending |',
          '|---|---:|---:|---:|---:|---:|']
    for category,rs in sorted(groups.items()):
        text.append(f'| {category} | {len(rs)} | {sum(r["geometryRegistered"] for r in rs)} | {sum(r["generatedRecordExists"] for r in rs)} | {sum(r["illustrationSourceState"]=="vector-diagram-implementation-or-audit-pending" for r in rs)} | {sum(r["implementationState"]=="geometry-implementation-pending" for r in rs)} |')
    missing_models=result['registeredGeometryImplementations']-result['currentGeometryRecords']
    missing_images=result['registeredGeometryImplementations']-result['currentRenderRecords']
    text+=['','## Remaining work','',
           f'- CAD production: {missing_models} models and {missing_images} complete render sets still pending.' if missing_models or missing_images else '- CAD production: all registered models and render sets are current.',
           '- Review imported terminology, dimensions and illustrations. Keep imported drafts unapproved until reviewed.',
           '- Review the 143 locking mechanism schematics and the term-specific vector illustrations.',
           '- Re-run geometry, UI, offline and release checks after changes.',
           '', 'Local delivery satisfies the selected deployment option. AI styling, a remote backend and public hosting are optional and are not counted as required implementation gaps.',
           '', 'See `IMPLEMENTATION-BACKLOG.csv` for every entry and `pipeline/output/implementation-inventory.json` for machine-readable state.']
    (ROOT/'docs/IMPLEMENTATION-INVENTORY.md').write_text('\n'.join(text)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='entries'},indent=2))

if __name__=='__main__':inventory()
