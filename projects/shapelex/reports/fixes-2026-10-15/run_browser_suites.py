"""Record each browser suite independently so an earlier failure cannot hide later checks."""
import json,os,subprocess,time
from pathlib import Path
root=Path(__file__).resolve().parents[2]
out=Path(__file__).resolve().parent
rows=[]
env={**os.environ,'SHAPELEX_URL':'http://127.0.0.1:4174/','SHAPELEX_TEST_OUTPUT':str(out/'browser')}
for name in ('portable_fonts','quality','routes_quality','offline_quality','responsive_quality','accessibility_controls','image_delivery'):
 script=root/'tests'/('browser_'+name+'.mjs');start=time.monotonic()
 with (out/('browser-'+name+'.log')).open('w') as stream:
  result=subprocess.run(['node',str(script)],cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT)
 rows.append({'suite':name,'exitCode':result.returncode,'seconds':round(time.monotonic()-start,2),'log':'browser-'+name+'.log'})
 (out/'browser-suite-results.json').write_text(json.dumps(rows,indent=2)+'\n')
 print(rows[-1],flush=True)
raise SystemExit(0 if all(r['exitCode']==0 for r in rows) else 1)
