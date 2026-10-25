"""Read-only audit of the delivered catalogue and all geometry/render files."""
from pathlib import Path
import sys,json,time,gc,hashlib,math
import numpy as np
import trimesh,yaml
from PIL import Image
ROOT=Path.cwd();OUT=ROOT/'reports/fixes-2026-10-15';sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from artifact_identity import geometry_record_is_current,render_record_is_current,file_sha256
source={e['id']:e for e in yaml.load((ROOT/'content/entries.yaml').read_text(),Loader=yaml.CSafeLoader)}
base=ROOT/'pipeline/output/geometry';manifest=json.loads((base/'manifest.json').read_text());renders={r['id']:r for r in manifest['renders']}
rows=[];start=time.monotonic()
for index,r in enumerate(manifest['entries'],1):
 folder=base/r['id'];errors=[]
 def check(ok,description):
  if not ok:errors.append(description)
 try:
  check(geometry_record_is_current(source[r['id']],r,folder),'geometry source or artifact identity mismatch')
  check(render_record_is_current(renders[r['id']],r,folder),'render source or artifact identity mismatch')
  mesh=trimesh.load_mesh(folder/'final.stl',force='mesh')
  check(not mesh.is_empty and np.isfinite(mesh.vertices).all(),'empty or nonfinite mesh')
  check(mesh.is_winding_consistent,'inconsistent winding')
  check(len(mesh.faces)==r['faceCount'],'face count differs from record')
  check(np.max(np.abs(mesh.bounds-np.array(r['brepBoundsMm'])))<=.02,'bounds drift exceeds 0.02 mm')
  if r['geometryKind']=='open-surface':
   check(not mesh.is_watertight,'open surface was closed')
   check(abs(mesh.area-r['brepSurfaceAreaMm2'])<=max(.1,r['brepSurfaceAreaMm2']*.03),'surface area drift exceeds 3 percent')
  else:
   check(mesh.is_watertight,'solid mesh is not watertight')
   tolerance=.005 if r['variant'] in {'helix','spring','draft-compression-spring','draft-helical-coil'} else .003
   check(math.isfinite(mesh.volume) and mesh.volume>0,'nonpositive or nonfinite signed volume')
   check(abs(mesh.volume-r['brepVolumeMm3'])<=max(2,r['brepVolumeMm3']*tolerance),'volume drift exceeds allowed tolerance')
  for key in ('image','mask','depth','lineart'):
   with Image.open(folder/renders[r['id']][key]) as im:
    im.load();check(im.size==(800,600),key+' dimensions differ from 800x600')
    if key=='mask':check(im.convert('RGBA').getchannel('A').getbbox() is not None,'empty silhouette')
    if key=='depth':check(np.unique(np.asarray(im)).size>1,'empty or uniform depth pass')
    if key=='lineart':check(im.convert('L').getextrema()[0]<100,'missing line-art ink')
 except Exception as error:errors.append(type(error).__name__+': '+str(error))
 rows.append({'id':r['id'],'geometryKind':r['geometryKind'],'stlSha256':r['stlSha256'],'failures':errors})
 del mesh
 if index%100==0 or index==len(manifest['entries']):print('Audited models',index,'/',len(manifest['entries']),flush=True);gc.collect()
rasters=json.loads((ROOT/'public/data/raster-manifest.json').read_text())['entries'];raster_errors=[]
for identifier,r in rasters.items():
 for key,folder,size in [('full','plates',(1600,1200)),('card','cards',(480,360)),('thumbnail','thumbs',(160,120))]:
  path=ROOT/'public'/folder/(identifier+'.webp')
  try:
   with Image.open(path) as im:
    im.load()
    if im.size!=size or im.format!='WEBP':raster_errors.append({'id':identifier,'kind':key,'error':'format or dimensions mismatch'})
   if file_sha256(path)!=r['artifactSha256'][key]:raster_errors.append({'id':identifier,'kind':key,'error':'artifact hash mismatch'})
  except Exception as error:raster_errors.append({'id':identifier,'kind':key,'error':str(error)})
report={'modelsAudited':len(rows),'modelFailures':sum(bool(r['failures']) for r in rows),'rasterFilesAudited':len(rasters)*3,'rasterFailures':raster_errors,'seconds':round(time.monotonic()-start,2),'entries':rows,'scope':'Actual delivered STL topology/measurements, source/render identities, nonempty image passes and raster hashes/sizes. Does not establish every vocabulary feature or physical printability.'}
(OUT/'delivered-artifact-audit.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='entries'},flush=True)

catalogue=json.loads((ROOT/'public/data/catalogue.json').read_text())
downloads=[]
for entry in catalogue['entries']:
 if not entry.get('cadModel'):continue
 record=entry['cadModel'];path=ROOT/'public'/record['file'].removeprefix('./')
 if file_sha256(path)!=record['stlSha256']:downloads.append(entry['id'])
report['publishedDownloadsAudited']=sum(bool(e.get('cadModel')) for e in catalogue['entries'])
report['publishedDownloadFailures']=downloads
report['catalogueSha256']=file_sha256(ROOT/'public/data/catalogue.json')
(OUT/'delivered-artifact-audit.json').write_text(json.dumps(report,indent=2)+'\n')
print({k:v for k,v in report.items() if k!='entries'},flush=True)
if report['modelFailures'] or raster_errors or downloads:raise SystemExit(1)
