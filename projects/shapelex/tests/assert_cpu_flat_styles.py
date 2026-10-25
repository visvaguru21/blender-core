"""Verify actual CPU flat-view fill and continuous measured silhouette ink."""
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageFilter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from artifact_identity import render_record_is_current


def main():
    root=ROOT/'pipeline/output/geometry'
    manifest=json.loads((root/'manifest.json').read_text())
    renders={r['id']:r for r in manifest['renders']}
    measurements=[]
    for entry in manifest['entries']:
        if entry['category'] not in {'section','shape-2d'}:continue
        record=renders[entry['id']]
        directory=root/entry['id']
        assert render_record_is_current(record,entry,directory),entry['id']+': stale render'
        pixels=np.array(Image.open(directory/record['image']).convert('RGB')).astype(int)
        mask=Image.open(directory/record['mask']).getchannel('A')
        covered=np.array(mask)>128
        boundary=covered&(np.array(mask.filter(ImageFilter.MinFilter(3)))<=128)
        ink=(pixels.sum(axis=2)<300)&covered
        reach=np.array(Image.fromarray(ink.astype('uint8')*255).filter(ImageFilter.MaxFilter(5)))>0
        completeness=float(np.count_nonzero(boundary&reach)/np.count_nonzero(boundary))
        colors,count=np.unique(pixels[covered],axis=0,return_counts=True)
        dominant=colors[count.argmax()].tolist()
        assert dominant==[255,227,207],(entry['id'],'incorrect flat fill',dominant)
        assert np.count_nonzero(ink)>500,(entry['id'],'missing dark outline',int(ink.sum()))
        assert completeness>=.99,(entry['id'],'broken silhouette outline',completeness)
        measurements.append({'id':entry['id'],'darkPixels':int(ink.sum()),'silhouetteInkCoverage':completeness,'dominantFillRgb':dominant})
    print(json.dumps({'status':'PASS','scope':'All measured flat sections and 2D shapes','measurements':measurements},indent=2))

if __name__=='__main__':main()
