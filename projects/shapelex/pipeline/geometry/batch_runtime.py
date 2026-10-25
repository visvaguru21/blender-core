"""Persistent isolated workers with a per-job timeout and recoverable outputs."""
import contextlib
import io
import json
from pathlib import Path
import selectors
import subprocess
import sys
import threading
import time
import traceback
import yaml

_ENTRIES={};_REVISION=None


def source_revision():
    return tuple((p.name,p.stat().st_mtime_ns,p.stat().st_size) for p in sorted(Path(__file__).parent.glob('*.py')))


def entries(path):
    global _ENTRIES,_REVISION
    revision=(str(path),path.stat().st_mtime_ns)
    if revision!=_REVISION:
        loader=getattr(yaml,'CSafeLoader',yaml.SafeLoader)
        _ENTRIES={e['id']:e for e in yaml.load(path.read_text(),Loader=loader)}
        _REVISION=revision
    return _ENTRIES


def serve(handler):
    for line in sys.stdin:
        job=json.loads(line);capture=io.StringIO();identifier=job['id']
        try:
            with contextlib.redirect_stdout(capture):handler(identifier)
            result={'id':identifier,'success':True,'error':None}
        except Exception:
            result={'id':identifier,'success':False,'error':traceback.format_exc()}
        result['output']=capture.getvalue()
        print(json.dumps(result),flush=True)


class WorkerPool:
    def __init__(self,script,log_root):
        self.script=str(Path(script).resolve());self.root=log_root
        self.local=threading.local();self.workers=[];self.lock=threading.Lock()

    def call(self,identifier,timeout):
        worker=getattr(self.local,'worker',None)
        revision=source_revision()
        if worker is not None and worker.poll() is None and getattr(worker,'source_revision',None)!=revision:
            worker.stdin.close()
            try:worker.wait(timeout=5)
            except subprocess.TimeoutExpired:worker.kill();worker.wait()
        if worker is None or worker.poll() is not None:
            self.root.mkdir(parents=True,exist_ok=True)
            errors=(self.root/f'{Path(self.script).stem}-worker-{threading.get_ident()}.log').open('a')
            worker=subprocess.Popen([sys.executable,self.script,'--worker-loop'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=errors,text=True,bufsize=1)
            errors.close();self.local.worker=worker
            worker.source_revision=revision
            with self.lock:self.workers.append(worker)
        worker.stdin.write(json.dumps({'id':identifier})+'\n');worker.stdin.flush()
        deadline=time.monotonic()+timeout
        with selectors.DefaultSelector() as selector:
            selector.register(worker.stdout,selectors.EVENT_READ)
            while True:
                remaining=deadline-time.monotonic()
                if remaining<=0 or not selector.select(remaining):
                    worker.kill();worker.wait();raise subprocess.TimeoutExpired(self.script,timeout)
                line=worker.stdout.readline()
                if not line:raise RuntimeError('isolated worker exited before returning a result')
                try:result=json.loads(line)
                except ValueError:continue
                if result.get('id')==identifier:return result

    def close(self):
        for worker in self.workers:
            if worker.poll() is None:
                worker.stdin.close()
                try:worker.wait(timeout=5)
                except subprocess.TimeoutExpired:worker.kill();worker.wait()
