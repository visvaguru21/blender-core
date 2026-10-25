#!/usr/bin/env python3
"""Export an editorial handoff without creating or changing approval decisions."""
import csv
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from generate import SUPPORTED
from artifact_identity import write_json_if_changed


def main():
    source=yaml.load((ROOT/'content/entries.yaml').read_text(),Loader=getattr(yaml,'CSafeLoader',yaml.SafeLoader))
    published=json.loads((ROOT/'public/data/catalogue.json').read_text())
    records={e['id']:e for e in published['entries']}
    refs=published.get('referenceLibrary',{}).get('sources',[])
    rows=[]
    for entry in source:
        data=records.get(entry['id'],{});cad=entry['variant'] in SUPPORTED
        draft=entry.get('contentStatus')=='draft-imported'
        approved=not draft or data.get('reviewStatus')=='approved'
        generic=any(d['label'] in {'Illustration scale','Reference span'} for d in entry['sampleDims'])
        action=('generate model' if cad and not data.get('cadModel') else
                'render model' if cad and not data.get('geometryRender') else
                'author sample parameters' if generic else
                'review terminology, dimensions and picture' if not approved else 'none')
        rows.append({'id':entry['id'],'name':entry['name'],'category':entry['category'],
            'sourceKind':'CAD' if cad else 'vector','modelAvailable':bool(data.get('cadModel')),
            'imageAvailable':bool(data.get('geometryRender')) if cad else (ROOT/'public/plates'/f'{entry["id"]}.svg').is_file(),
            'genericParameters':generic,'editorialReviewPending':not approved,
            'reviewFingerprint':data.get('reviewFingerprint'),
            'referenceDocuments':len(entry.get('referenceUrls',[]))+sum(entry['category'] in r['categories'] for r in refs),
            'nextAction':action})
    report={'generatedAt':datetime.now(timezone.utc).isoformat(),
        'scope':'Automated readiness inventory, not expert content approval or a test-suite result.',
        'entries':rows,'summary':{'entries':len(rows),
            'geometryGenerationPending':sum(r['nextAction']=='generate model' for r in rows),
            'geometryRenderingPending':sum(r['nextAction']=='render model' for r in rows),
            'genericParameters':sum(r['genericParameters'] for r in rows),
            'editorialReviewPending':sum(r['editorialReviewPending'] for r in rows)}}
    write_json_if_changed(ROOT/'public/data/review-readiness.json',report)
    with (ROOT/'docs/CONTENT-REVIEW-BACKLOG.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(report['summary'],indent=2))


if __name__=='__main__':main()
