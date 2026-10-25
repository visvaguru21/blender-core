"""Illustrative welded joint samples; no weld strength or process model."""
import math

from build123d import Align, Box, Compound, Cylinder, Pos, Polygon, Sphere, Rot, extrude


WELD_NAMES={'square-groove-butt-weld','v-groove-weld','bevel-groove-weld','j-groove-weld','u-groove-weld',
 'plug-weld','slot-weld','spot-weld','seam-weld','stitch-weld','tack-weld','edge-weld','weld-bead',
 'weld-prep-bevel','lap-joint-weld','tee-joint-weld','corner-joint-weld'}
WELD_VARIANTS={'draft-'+name for name in WELD_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def require(condition,message):
 if not condition:raise ValueError(message)


def build_weld(entry,p):
 name=entry['variant'].removeprefix('draft-')
 if name not in WELD_NAMES:raise ValueError(f'unsupported weld example: {name}')
 if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('weld sample dimensions must be positive and finite')
 width=p.get('coupon width',60); depth=p.get('coupon depth',30); thickness=p.get('plate thickness',6)
 size=p.get('weld size',4); length=p.get('weld length',30); count=int(p.get('weld count',4))
 meta={**p,'qualification':'illustrative weld geometry only; no strength, penetration, defect or process prediction'}
 if name in {'square-groove-butt-weld','v-groove-weld','bevel-groove-weld','j-groove-weld','u-groove-weld','weld-prep-bevel'}:
  half=width/2
  left=block(half,depth,thickness,px=-half/2)
  right=block(half,depth,thickness,px=half/2)
  if name=='weld-prep-bevel':
   prep=Pos(0,depth/2,thickness-size)*Rot(90,0,0)*extrude(Polygon((-size,size),(0,0),(0,size),align=None),amount=depth)
   left-=prep
   return Compound(children=[Pos(-.2,0,0)*left,Pos(.2,0,0)*right]),{**meta,'assembly state':'prepared plates separated by 0.4 mm for display'}
  if name=='square-groove-butt-weld':bead=block(size,depth*.6,thickness*.35,pz=thickness-.05)
  elif name in {'v-groove-weld','bevel-groove-weld'}:
   bead=Pos(0,depth*.3,thickness-.05)*Rot(90,0,0)*extrude(Polygon((-size/2,0),(size/2,0),(0,size),align=None),amount=depth*.6)
  elif name=='u-groove-weld':
   bead=Pos(0,depth*.3,thickness-.05)*Rot(90,0,0)*extrude(Polygon((-size/2,0),(-size/2,size*.55),(0,size),(size/2,size*.55),(size/2,0),align=None),amount=depth*.6)
  else:bead=Pos(0,depth*.3,thickness-.05)*Rot(90,0,0)*extrude(Polygon((-size/2,0),(size/2,0),(size/2,size),(0,size*.65),(-size/2,size*.65),align=None),amount=depth*.6)
  return left.fuse(right,bead),{**meta,'groove form':name}
 if name in {'plug-weld','spot-weld','slot-weld','seam-weld','stitch-weld','tack-weld'}:
  first=block(width,depth*.65,thickness,py=-depth*.175)
  second=block(width,depth*.65,thickness,py=depth*.175,pz=thickness)
  if name in {'plug-weld','spot-weld'}:
   n=1 if name=='spot-weld' else count
   beads=[Pos((i-(n-1)/2)*size*2,0,thickness*1.25)*Cylinder(size/2,thickness*.5,align=ZMIN) for i in range(n)]
  elif name=='slot-weld':beads=[Pos(0,0,thickness)*block(size,length*.55,thickness*.35)]
  elif name=='seam-weld':beads=[Pos(0,0,thickness)*block(size,length,thickness*.35)]
  elif name=='stitch-weld':
   bead_len=length/max(1,count*2)
   beads=[Pos(0,(i-(count-1)/2)*length/count,thickness)*block(size,bead_len,thickness*.35) for i in range(count)]
  else:beads=[Pos(0,(i-(count-1)/2)*length/count,thickness)*Sphere(size/2) for i in range(count)]
  return first.fuse(second,*beads),{**meta,'weld segment count':len(beads)}
 if name in {'lap-joint-weld','tee-joint-weld','corner-joint-weld'}:
  base=block(width,depth,thickness)
  if name=='lap-joint-weld':
   upper=Pos(0,depth*.25,thickness)*block(width*.7,depth*.5,thickness)
   bead=Pos(0,0,thickness*2)*block(size,length,size*.45)
  elif name=='tee-joint-weld':
   upper=Pos(0,0,thickness)*block(thickness,width*.7,depth)
   bead=Pos(0,0,thickness)*block(size,length,size*.4)
  else:
   upper=Pos(width/2-thickness/2,0,thickness)*block(thickness,depth*.7,depth)
   bead=Pos(width/2-thickness/2,0,thickness)*block(size,depth*.75,size*.4)
  return base.fuse(upper,bead),meta
 if name in {'edge-weld','weld-bead'}:
  base=block(width,depth,thickness)
  bead=Pos(-length/2,0,thickness)*Rot(0,90,0)*Cylinder(size/2,length,align=ZMIN)
  if name=='edge-weld':bead=Pos(width/2-size/2,0,thickness)*block(size,length,size)
  return base+bead,meta
 raise ValueError(f'no weld builder for {name}')
