#!/usr/bin/env python3
"""Render current measured entries concurrently with isolated, recoverable workers."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import yaml

from artifact_identity import render_record_is_current,write_json_if_changed
from generate_batch import ROOT,OUTPUT,cached,publish_manifest
from batch_runtime import WorkerPool,entries as source_entries,serve

WORKER_POOL=WorkerPool(__file__,OUTPUT/'logs')


def rendered(record):
    try:
        data=json.loads((OUTPUT/record['id']/'render/record.json').read_text())
        return render_record_is_current(data,record,OUTPUT/record['id'])
    except (OSError,ValueError):return False


def execute(entry,timeout):
    start=time.monotonic();log=OUTPUT/'logs'/(entry['id']+'-render.log');log.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=WORKER_POOL.call(entry['id'],timeout)
        log.write_text(result['output']+(result['error'] or ''))
        record=cached(source_entries(ROOT/'content/entries.yaml')[entry['id']])
        ok=result['success'] and record is not None and rendered(record)
        error=None if ok else (result['error'] or result['output'] or 'render is stale')[-3000:]
        state='rendered' if ok else 'failed'
    except subprocess.TimeoutExpired:
        state,error='timeout',f'exceeded {timeout} seconds';log.write_text(error)
    except Exception as exc:
        state,error='failed',f'{type(exc).__name__}: {exc}';log.write_text(error)
    return {'id':entry['id'],'state':state,'elapsedSeconds':round(time.monotonic()-start,2),'error':error,'log':str(log.relative_to(ROOT))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers',type=int,default=3);parser.add_argument('--timeout',type=int,default=180)
    parser.add_argument('--id',action='append',dest='ids');parser.add_argument('--worker-id',help=argparse.SUPPRESS)
    parser.add_argument('--worker-loop',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if not 1<=args.workers<=8 or args.timeout<1:parser.error('workers must be 1..8 and timeout positive')
    if args.worker_loop:
        from render_cpu import render_entry
        def job(identifier):
            entry=source_entries(ROOT/'content/entries.yaml')[identifier];record=cached(entry)
            if record is None:raise ValueError('current CAD geometry is required before rendering')
            if record.get('faceCount',0)>150000:
                from render_blender import render_native
                render_native(record,OUTPUT)
            else:render_entry(record,OUTPUT)
        serve(job)
        return 0
    entries=list(source_entries(ROOT/'content/entries.yaml').values())
    if args.worker_id:
        from render_cpu import render_entry
        entry=next(e for e in entries if e['id']==args.worker_id);record=cached(entry)
        if record is None:raise ValueError('current CAD geometry is required before rendering')
        render_entry(record,OUTPUT)
        return 0
    pending=[];reused=0
    for entry in entries:
        if args.ids and entry['id'] not in args.ids:continue
        record=cached(entry)
        if record:
            if rendered(record):reused+=1
            else:pending.append(entry)
    report={'startedAt':datetime.now(timezone.utc).isoformat(),'selected':len(pending)+reused,'reused':reused,'entries':[]}
    path=OUTPUT/'render-batch-report.json';write_json_if_changed(path,report)
    print(f'{len(pending)} render jobs; {reused} current renders reused',flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        for future in as_completed([executor.submit(execute,entry,args.timeout) for entry in pending]):
            item=future.result();report['entries'].append(item);write_json_if_changed(path,report)
            print(f'[{len(report["entries"])}/{len(pending)}] {item["state"]}: {item["id"]} ({item["elapsedSeconds"]}s)'+(f' {item["error"].splitlines()[-1]}' if item['error'] else ''),flush=True)
    WORKER_POOL.close()
    publish_manifest(entries)
    report['finishedAt']=datetime.now(timezone.utc).isoformat();report['failures']=sum(e['state']!='rendered' for e in report['entries']);write_json_if_changed(path,report)
    return 1 if report['failures'] else 0


if __name__=='__main__':raise SystemExit(main())
