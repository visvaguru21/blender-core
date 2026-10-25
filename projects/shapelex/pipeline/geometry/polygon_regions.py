"""Parametric polygonal catalogue outlines with exact planar boundaries."""
import math
from build123d import Polygon,Pos,Rectangle,extrude

POLYGON_NAMES={'chamfered-rectangle','greek-cross','latin-cross','chevron','arrow','irregular-polygon','star-polygon'}
POLYGON_VARIANTS=POLYGON_NAMES|{'draft-'+name for name in POLYGON_NAMES}


def build_polygon_region(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if name not in POLYGON_NAMES or not all(math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError('Invalid polygon region or dimensions')
    if name=='chamfered-rectangle':
        x,y,c=p['width']/2,p['height']/2,p['corner setback']
        if c>=min(x,y):raise ValueError('Corner setback must retain all four straight sides')
        profile=Polygon((-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c))
    elif name=='greek-cross':
        length,width=p['overall span'],p['arm width']
        if width>=length:raise ValueError('Cross arms need positive extensions')
        profile=Rectangle(length,width)+Rectangle(width,length)
    elif name=='latin-cross':
        height,width,t,bar=p['height'],p['width'],p['arm width'],p['crossbar centre height']
        if not t<width<height or not height/2<bar<height-t/2:
            raise ValueError('Latin cross needs a distinctly longer lower arm')
        profile=Pos(0,height/2)*Rectangle(t,height)+Pos(0,bar)*Rectangle(width,t)
    elif name=='chevron':
        x,y,inset=p['width']/2,p['height'],p['horizontal inset']
        if inset>=x:raise ValueError('Chevron inset must retain both arms')
        inner=x-inset
        profile=Polygon((-x,0),(0,y),(x,0),(inner,0),(0,y*inner/x),(-inner,0),align=None)
    elif name=='arrow':
        length,head,shaft,headwidth=p['length'],p['head length'],p['shaft width'],p['head width']
        if head>=length or shaft>=headwidth:raise ValueError('Arrow needs a narrower shaft and positive shaft length')
        base=length-head
        profile=Polygon((0,-shaft/2),(base,-shaft/2),(base,-headwidth/2),(length,0),(base,headwidth/2),(base,shaft/2),(0,shaft/2),align=None)
    elif name=='irregular-polygon':
        w,h=p['width'],p['height']
        profile=Polygon((0,0),(.8*w,0),(w,.3*h),(.9*w,h),(.4*w,.8*h),(0,.5*h),align=None)
    else:
        outer,inner,n=p['outer radius'],p['inner radius'],p['points']
        if n!=int(n) or n<3 or inner>=outer:raise ValueError('Star needs at least three points and a smaller inner radius')
        profile=Polygon(*[( (outer if i%2==0 else inner)*math.cos(math.pi/2+i*math.pi/n),
                             (outer if i%2==0 else inner)*math.sin(math.pi/2+i*math.pi/n)) for i in range(2*int(n))],align=None)
    solid=extrude(profile,amount=1,dir=(0,0,1))
    if not solid.is_valid or len(solid.solids())!=1:raise ValueError('Outline must enclose one valid connected region')
    return solid,{**p,'display extrusion thickness':1.0}
