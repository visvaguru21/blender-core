"""Check actual Blender pixels, mesh identities and visible feature anchors."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageFilter
import trimesh

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT / 'pipeline/geometry'))
from artifact_identity import render_record_is_current,file_sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path,help='Task-owned geometry evidence directory')
    root = parser.parse_args().root
    manifest = json.loads((root/'manifest.json').read_text())
    geometry = {r['id']:r for r in manifest['entries']}
    renders = {r['id']:r for r in manifest['renders']}
    assert {'stadium','equal-angle','counterbore'} <= set(renders)
    measurements = []
    for name,record in renders.items():
        directory = root/name
        assert render_record_is_current(record,geometry[name],directory),name+': stale evidence'
        assert file_sha256(directory/'final.stl') == record['sourceStlSha256']
        pixels = np.asarray(Image.open(directory/record['image']).convert('RGB')).astype(int)
        mask = Image.open(directory/record['mask']).getchannel('A')
        assert np.array_equal(pixels[0,0],[255,255,255]),name+': background is not white'
        if name in {'stadium','equal-angle'}:
            colors,count = np.unique(pixels[np.asarray(mask)>128],axis=0,return_counts=True)
            fill = colors[np.argmax(count)].tolist()
            assert fill == [255,227,207],(name,fill)
            outline_region = np.asarray(mask.filter(ImageFilter.MaxFilter(5)))>128
            ink = int(np.count_nonzero((pixels.sum(axis=2)<300)&outline_region))
            assert ink>500,(name,'dark outline missing',ink)
            measurements.append({'id':name,'dominantFillRgb':fill,'darkOutlinePixels':ink})
        anchors = json.loads((directory/record['anchors']).read_text())
        focus = anchors.get('namedProjectedAnchors',{}).get('feature_focus')
        if name=='counterbore':
            assert focus,name+': visible feature anchor is missing'
        if focus:
            mesh = trimesh.load_mesh(directory/'final.stl',force='mesh')
            toward = np.asarray(anchors['camera']['direction'],dtype=float)
            toward /= np.linalg.norm(toward)
            point = np.asarray(focus['worldMm'])
            origin = point+toward*max(mesh.extents)*4
            locations,_,_ = mesh.ray.intersects_location([origin],[-toward])
            assert len(locations),name+': anchor ray missed the mesh'
            nearest = locations[np.argmin(np.linalg.norm(locations-origin,axis=1))]
            assert np.linalg.norm(nearest-point)<2e-4,name+': anchor is hidden or off the surface'
    print(json.dumps({'status':'PASS','scope':'three representative Blender views; flat fill, outline, white background and measured visible feature anchor','measurements':measurements},indent=2))


if __name__=='__main__':main()
