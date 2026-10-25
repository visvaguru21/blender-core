"""Deterministic physical pattern coupons with explicit dimensions and seeds."""
import math
import random
from build123d import Align, Box, Circle, Polygon, Pos, Rectangle, Rot, extrude
from fastener_hardware import cylinder,annulus

PATTERN_NAMES=('rectangular-pattern','bolt-circle','pattern-along-path','spiral-pattern',
 'staggered-pattern','hexagonal-pattern','honeycomb-pattern','triangular-grid-pattern',
 'concentric-pattern','radial-fan-pattern','mirror-pattern','rotational-symmetry',
 'voronoi-pattern','scatter-pattern','fill-pattern','checkerboard-pattern',
 'herringbone-pattern','chevron-pattern','brick-bond-pattern','diamond-grid-pattern',
 'slot-array','hole-grid')
PATTERN_VARIANTS={'draft-'+n for n in PATTERN_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def clipped_cell(seed,others,width,height):
    """Bounded Voronoi polygon from perpendicular-bisector half planes."""
    points=[(-width/2,-height/2),(width/2,-height/2),(width/2,height/2),(-width/2,height/2)]
    for other in others:
        if other==seed:continue
        nx,ny=other[0]-seed[0],other[1]-seed[1]
        limit=(other[0]**2+other[1]**2-seed[0]**2-seed[1]**2)/2
        out=[]
        for a,b in zip(points,points[1:]+points[:1]):
            da=nx*a[0]+ny*a[1]-limit;db=nx*b[0]+ny*b[1]-limit
            if da<=0:out.append(a)
            if (da<=0)!=(db<=0):
                t=da/(da-db);out.append((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])))
        points=out
        if not points:break
    return points


def build_pattern(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError('Pattern dimensions must be positive and finite')
    width,depth,base_height,feature_height=(p[k] for k in ('plate width','plate depth','plate thickness','feature height'))
    solid=Box(width,depth,base_height,align=ZMIN)
    top=base_height-.01
    pieces=[]
    def raised(profile,x=0,y=0,angle=0):
        pieces.append(Pos(x,y,top)*Rot(0,0,angle)*extrude(profile,amount=feature_height+.01))
    def count(key,minimum=1,maximum=64):
        value=p[key]
        if value!=int(value) or not minimum<=value<=maximum:raise ValueError(f'{key} must be an integer in {minimum}..{maximum}')
        return int(value)
    if name in {'bolt-circle','pattern-along-path','spiral-pattern','radial-fan-pattern','rotational-symmetry'}:
        n=count('repeat count',3);radius=p['path radius'];size=p['element size']
        if radius+size>=min(width,depth)/2:raise ValueError('Radial pattern must fit inside its plate')
        if name=='spiral-pattern':
            turns=p['turns']; angles=[2*math.pi*turns*i/(n-1) for i in range(n)]
            radii=[radius*(.18+.82*i/(n-1)) for i in range(n)]
        else:
            arc=p.get('arc angle',360)
            angles=[math.radians(arc)*i/(n if arc==360 else n-1) for i in range(n)]
            radii=[radius]*n
        for t,r in zip(angles,radii):
            x,y=r*math.cos(t),r*math.sin(t)
            if name=='bolt-circle':
                solid-=Pos(x,y,-1)*cylinder(size,base_height+2)
            elif name=='radial-fan-pattern':
                wedge=Polygon((radius*.2,-size*.2),(radius,-size/2),(radius,size/2),(radius*.2,size*.2),align=None)
                raised(wedge,angle=math.degrees(t))
            elif name=='rotational-symmetry':
                shape=Polygon((-size/2,-size/2),(size/2,-size/2),(size/2,0),(0,0),(0,size/2),(-size/2,size/2),align=None)
                raised(shape,x,y,math.degrees(t))
            else:raised(Circle(size/2),x,y)
    elif name=='concentric-pattern':
        n=count('ring count',2,12);step=p['radial pitch'];band=p['band width']
        if band>=step or n*step+band>min(width,depth)/2-1:raise ValueError('Concentric bands must fit and remain separated')
        for i in range(1,n+1):pieces.append(Pos(0,0,top)*annulus(2*i*step,2*(i*step-band),feature_height+.01))
    elif name=='mirror-pattern':
        size,offset=p['element size'],p['mirror offset']
        if offset<=size/2 or offset+size/2>=width/2 or size>=depth:raise ValueError('Mirror pair must fit on opposite sides of its plane')
        pts=[(-size/2,-size/2),(size/2,-size/2),(size/2,0),(0,0),(0,size/2),(-size/2,size/2)]
        raised(Polygon(*pts,align=None),-offset)
        raised(Polygon(*[(-x,y) for x,y in reversed(pts)],align=None),offset)
    elif name in {'scatter-pattern','voronoi-pattern'}:
        n=count('repeat count',3,40);seed=count('seed',1,1000000);size=p['element size']
        rng=random.Random(seed);points=[]
        for _ in range(n*500):
            point=(rng.uniform(-width/2+size,width/2-size),rng.uniform(-depth/2+size,depth/2-size))
            if all(math.dist(point,q)>size*1.2 for q in points):points.append(point)
            if len(points)==n:break
        if len(points)!=n:raise ValueError('Scatter density exceeds the available area')
        if name=='scatter-pattern':
            for x,y in points:raised(Circle(size/2),x,y)
        else:
            for point in points:
                cell=clipped_cell(point,points,width-2,depth-2)
                # Gaps expose each cell boundary on a continuous backing plate.
                cx=sum(x for x,y in cell)/len(cell);cy=sum(y for x,y in cell)/len(cell)
                raised(Polygon(*[(cx+(x-cx)*.91,cy+(y-cy)*.91) for x,y in cell],align=None))
    else:
        rows,columns=count('rows',2,12),count('columns',2,12)
        pitch,size=p['pitch'],p['element size']
        if size>=pitch:raise ValueError('Pattern elements must be smaller than their pitch')
        if (columns+1)*pitch>width-2 or (rows+1)*pitch>depth-2:
            raise ValueError('Rows and columns must fit inside the coupon margin')
        for row in range(rows):
            for col in range(columns):
                x=(col-(columns-1)/2)*pitch;y=(row-(rows-1)/2)*pitch
                if name in {'staggered-pattern','hexagonal-pattern','honeycomb-pattern','triangular-grid-pattern','brick-bond-pattern'}:
                    x+=(.25 if row%2 else -.25)*pitch
                if name in {'hexagonal-pattern','honeycomb-pattern','triangular-grid-pattern'}:y*=math.sqrt(3)/2
                if name=='hole-grid':solid-=Pos(x,y,-1)*cylinder(size,base_height+2)
                elif name=='slot-array':
                    profile=Rectangle(size*.65,size*.4)+Pos(-size*.325,0)*Circle(size*.2)+Pos(size*.325,0)*Circle(size*.2)
                    solid-=Pos(x,y,-1)*extrude(profile,amount=base_height+2)
                elif name=='checkerboard-pattern':
                    if (row+col)%2==0:raised(Rectangle(pitch*.94,pitch*.94),x,y)
                elif name=='brick-bond-pattern':raised(Rectangle(size,size*.45),x,y)
                elif name=='diamond-grid-pattern':raised(Rectangle(size*.65,size*.65),x,y,45)
                elif name=='herringbone-pattern':
                    # Each pair comprises orthogonal 2:1 planks with their ends
                    # meeting along a staggered diagonal spine.
                    w=size/3
                    pair=Pos(-w/2,-w/2)*Rectangle(2*w,w)+Pos(w,0)*Rectangle(w,2*w)
                    raised(pair,x,y,45)
                elif name=='chevron-pattern':
                    raised(Polygon((-size/2,-size*.1),(0,size*.3),(size/2,-size*.1),
                                   (size/2,size*.1),(0,size*.5),(-size/2,size*.1),align=None),x,y)
                elif name=='honeycomb-pattern':
                    radius=pitch/math.sqrt(3)
                    points=[(radius*math.cos(math.pi/6+i*math.pi/3),radius*math.sin(math.pi/6+i*math.pi/3)) for i in range(6)]
                    cell=Polygon(*points,align=None)-Polygon(*[(a*.88,b*.88) for a,b in points],align=None)
                    raised(cell,x,y)
                elif name=='hexagonal-pattern':
                    raised(Polygon(*[(size/2*math.cos(i*math.pi/3),size/2*math.sin(i*math.pi/3)) for i in range(6)]),x,y)
                elif name=='triangular-grid-pattern':
                    raised(Polygon((-size/2,-size*.2887),(size/2,-size*.2887),(0,size*.5774)),x,y)
                elif name=='fill-pattern':
                    if math.hypot(x,y)+size/2<=min(width,depth)*.36:raised(Circle(size/2),x,y)
                else:raised(Circle(size/2),x,y)
    for piece in pieces:solid+=piece
    return solid,{**p,'pattern profile':name,'randomness':'fixed seed' if name in {'scatter-pattern','voronoi-pattern'} else 'none'}
