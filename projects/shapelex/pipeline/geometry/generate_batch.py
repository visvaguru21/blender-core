#!/usr/bin/env python3
"""Bounded parallel CAD generation with per-entry recovery and recorded failures.

Only the coordinator writes the aggregate manifest; workers publish atomic,
independent entry artifacts. Failed exports never replace previous evidence.
"""
from __future__ import annotations

import argparse
import fcntl
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

import yaml
from artifact_identity import geometry_record_is_current, write_json_if_changed
from generate import ROOT, OUTPUT, SUPPORTED, measure_and_export, valid_render_records
from batch_runtime import WorkerPool,entries as source_entries,serve
from geometry_manifest import build_manifest

WORKER_POOL=WorkerPool(__file__,OUTPUT/'logs')


def cached(entry):
    path=OUTPUT/entry['id']/'geometry.json'
    try:
        record=json.loads(path.read_text())
        return record if geometry_record_is_current(entry,record,path.parent) else None
    except (OSError,ValueError):return None


def execute(entry,timeout):
    start=time.monotonic()
    log=OUTPUT/'logs'/(entry['id']+'.log')
    log.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=WORKER_POOL.call(entry['id'],timeout)
        log.write_text(result['output']+(result['error'] or ''))
        current=source_entries(ROOT/'content/entries.yaml')[entry['id']]
        record=cached(current) if result['success'] else None
        state='generated' if record else 'failed'
        error=None if record else (result['error'] or result['output'] or 'worker output is stale')[-3500:]
    except subprocess.TimeoutExpired as exc:
        def decode(value):return value.decode(errors='replace') if isinstance(value,bytes) else value or ''
        log.write_text(decode(exc.stdout)+decode(exc.stderr)+'\nWorker exceeded its time limit.\n')
        state,error='timeout',f'exceeded {timeout} seconds'
    except Exception as exc:
        state,error='failed',f'{type(exc).__name__}: {exc}';log.write_text(error)
    return {'id':entry['id'],'category':entry['category'],'state':state,
            'elapsedSeconds':round(time.monotonic()-start,2),'log':str(log.relative_to(ROOT)),
            'error':error}


def _publish_manifest(entries):
    entries=yaml.safe_load((ROOT/'content/entries.yaml').read_text())
    path=OUTPUT/'manifest.json'
    try:old=json.loads(path.read_text())
    except (OSError,ValueError):old={}
    records=[]
    for entry in entries:
        if entry['variant'] in SUPPORTED:
            record=cached(entry)
            if record:records.append(record)
    records.sort(key=lambda item:item['id'])
    recovered={r['id']:r for r in old.get('renders',[])}
    for record in records:
        try:render=json.loads((OUTPUT/record['id']/'render/record.json').read_text())
        except (OSError,ValueError):continue
        if render.get('id')==record['id']:recovered[record['id']]=render
    renders=valid_render_records(recovered,records,OUTPUT)
    manifest=build_manifest(entries,records,list(renders.values()),SUPPORTED,old.get('renderSettings'))
    write_json_if_changed(path,manifest)
    return len(records)


def publish_manifest(entries):
    OUTPUT.mkdir(parents=True,exist_ok=True)
    with (OUTPUT/'.manifest.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        return _publish_manifest(entries)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--timeout',type=int,default=180)
    parser.add_argument('--id',action='append',dest='ids')
    parser.add_argument('--category',action='append',dest='categories')
    parser.add_argument('--worker-id',help=argparse.SUPPRESS)
    parser.add_argument('--worker-loop',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if not 1<=args.workers<=8 or args.timeout<1:parser.error('workers must be 1..8 and timeout positive')
    if args.worker_loop:
        serve(lambda identifier:measure_and_export(source_entries(ROOT/'content/entries.yaml')[identifier],OUTPUT/identifier))
        return 0
    entries=list(source_entries(ROOT/'content/entries.yaml').values())
    if args.worker_id:
        entry=next((e for e in entries if e['id']==args.worker_id),None)
        if entry is None or entry['variant'] not in SUPPORTED:parser.error('unknown CAD entry')
        measure_and_export(entry,OUTPUT/entry['id'])
        return 0
    chosen=[e for e in entries if e['variant'] in SUPPORTED and
            (not args.ids or e['id'] in args.ids) and (not args.categories or e['category'] in args.categories)]
    missing=set(args.ids or ())-{e['id'] for e in chosen}
    if missing:parser.error('unknown CAD entries: '+', '.join(sorted(missing)))
    pending=[e for e in chosen if not cached(e)]
    report={'startedAt':datetime.now(timezone.utc).isoformat(),'workers':args.workers,
            'timeoutSeconds':args.timeout,'selected':len(chosen),'reused':len(chosen)-len(pending),'entries':[]}
    report_path=OUTPUT/'batch-report.json'
    write_json_if_changed(report_path,report)
    print(f'{len(pending)} pending; {report["reused"]} current entries reused',flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        tasks={executor.submit(execute,e,args.timeout):e for e in pending}
        for future in as_completed(tasks):
            result=future.result(); report['entries'].append(result)
            write_json_if_changed(report_path,report)
            progress=len(report['entries'])
            print(f'[{progress}/{len(pending)}] {result["state"]}: {result["id"]} ({result["elapsedSeconds"]}s)'+
                  (f' {result["error"].splitlines()[-1]}' if result['error'] else ''),flush=True)
    WORKER_POOL.close()
    count=publish_manifest(entries)
    report['finishedAt']=datetime.now(timezone.utc).isoformat()
    report['currentGeometryRecords']=count
    report['failures']=sum(r['state']!='generated' for r in report['entries'])
    write_json_if_changed(report_path,report)
    print(f'{count} current CAD records; {report["failures"]} failed entries',flush=True)
    return 1 if report['failures'] else 0


if __name__=='__main__':raise SystemExit(main())
