#!/usr/bin/env python3
"""Resume model generation, deterministic rendering and static catalogue delivery."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--timeout',type=int,default=180)
    parser.add_argument('--skip-generation',action='store_true')
    args=parser.parse_args()
    if not 1<=args.workers<=8 or args.timeout<1:parser.error('workers must be 1..8 and timeout positive')
    tasks=[]
    if not args.skip_generation:tasks.append(('generate',['pipeline/geometry/generate_batch.py','--workers',str(args.workers),'--timeout',str(args.timeout)]))
    tasks += [('render',['pipeline/geometry/render_batch.py','--workers',str(args.workers),'--timeout',str(args.timeout)]),
              ('schema',['scripts/generate_entry_schema.py']),('catalogue',['scripts/build_catalog.py']),
              ('rasters',['scripts/export_rasters.py','--workers',str(args.workers)]),
              ('inventory',['scripts/implementation_inventory.py']),('editorial-readiness',['scripts/content_readiness.py'])]
    report={'startedAt':datetime.now(timezone.utc).isoformat(),'stages':[],
            'testSuite':'Production build stages only; regression evidence is recorded separately in reports/.'}
    path=ROOT/'pipeline/output/completion-report.json'
    for name,arguments in tasks:
        command=[sys.executable,*arguments];print(f'Stage: {name}',flush=True);start=time.monotonic()
        result=subprocess.run(command,cwd=ROOT,check=False)
        report['stages'].append({'name':name,'command':command,'exitCode':result.returncode,'elapsedSeconds':round(time.monotonic()-start,2)})
        path.write_text(json.dumps(report,indent=2)+'\n')
        if result.returncode:return result.returncode
    report['finishedAt']=datetime.now(timezone.utc).isoformat();path.write_text(json.dumps(report,indent=2)+'\n')
    return 0


if __name__=='__main__':raise SystemExit(main())
