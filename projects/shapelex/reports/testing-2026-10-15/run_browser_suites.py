import json,os,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
root=Path.cwd();out=root/'reports/testing-2026-10-15'
env={**os.environ,'SHAPELEX_URL':'http://127.0.0.1:4174/'}
rows=[]
for name,script,timeout in [('portable-fonts','tests/browser_portable_fonts.mjs',180),('browser-main','tests/browser_quality.mjs',240),('browser-routes','tests/browser_routes_quality.mjs',480),('browser-offline','tests/browser_offline_quality.mjs',300)]:
 start=time.monotonic();command=['node',script]
 with (out/(name+'.log')).open('w') as log:
  try:result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout);code=result.returncode
  except subprocess.TimeoutExpired:code=124;log.write('\nTEST RUNNER: exceeded bounded suite timeout.\n')
 row={'name':name,'command':command,'exitCode':code,'seconds':round(time.monotonic()-start,2),'log':str(out/(name+'.log'))};rows.append(row)
 (out/'browser-suite-results.json').write_text(json.dumps({'updatedAt':datetime.now(timezone.utc).isoformat(),'results':rows},indent=2)+'\n')
 print(name,code,row['seconds'],flush=True)
