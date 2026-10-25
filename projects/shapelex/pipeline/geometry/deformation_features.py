"""Illustrative geometric deformation and transform samples."""
import math

from build123d import Align, Box, Compound, Cylinder, Pos, Polygon, Rectangle, Sphere, Rot, extrude, loft


DEFORMATION_NAMES={'translation','rotation','uniform-scale','non-uniform-scale','reflection','bend-deformations',
 'shear','flare','bulge','pinch','wave-deformation','lattice-deformation','morph','flatten',
 'wrap-around-cylinder','deform-along-curve','inflate','smooth','displacement','array-deform'}
DEFORMATION_VARIANTS={'draft-'+name for name in DEFORMATION_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def require(condition,message):
 if not condition:raise ValueError(message)


def build_deformation(entry,p):
 name=entry['variant'].removeprefix('draft-')
 if name not in DEFORMATION_NAMES:raise ValueError(f'unsupported deformation example: {name}')
 if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('deformation dimensions must be positive and finite')
 w=p.get('width',40.0); d=p.get('depth',24.0); h=p.get('height',20.0); amount=p.get('deformation amount',6.0)
 source=block(w,d,h)
 meta={**p,'example':'nominal before/after geometry; no continuous mesh warp or material response is inferred'}
 if name=='translation':return Compound(children=[source,Pos(w+amount,0,0)*source]),{**meta,'translation vector':[w+amount,0,0],'display convention':'before and after separated by one source width plus the supplied amount'}
 if name=='rotation':return Compound(children=[source,Pos(w*1.6,0,0)*Rot(0,0,p.get('angle',45))*source]),{**meta,'rotation angle':p.get('angle',45)}
 if name=='uniform-scale':return Compound(children=[source,Pos(w*1.25,0,0)*Box(w*1.4,d*1.4,h*1.4,align=ZMIN)]),{**meta,'scale factor':1.4}
 if name=='non-uniform-scale':return Compound(children=[source,Pos(w*1.5,0,0)*block(w*1.5,d*.8,h*1.2)]),{**meta,'scale factors':[1.5,.8,1.2]}
 if name=='reflection':return Compound(children=[Pos(-w*.7,0,0)*source,Pos(w*.7,0,0)*source]),{**meta,'mirror plane':'YZ'}
 if name=='bend-deformations':
  sections=[Pos(x,0,h*math.sin(math.pi*(x+w/2)/w)*.5)*Box(w/8,d,h/2) for x in (-w*.4,-w*.2,0,w*.2,w*.4)]
  return Compound(children=sections),{**meta,'bend amplitude':h*.5}
 if name=='shear':
  profile=Polygon((-w/2,0),(w/2,amount),(w/2,amount+h),(-w/2,h),align=None)
  return extrude(profile,amount=d),{**meta,'shear offset':amount}
 if name=='flare':
  shape=loft([Rectangle(w*.65,d*.65),Pos(0,0,h)*Rectangle(w,d)])
  return shape,meta
 if name=='bulge':return source+Pos(0,0,h)*Sphere(amount),{**meta,'bulge radius':amount}
 if name=='pinch':
  sections=[Rectangle(w,d),Pos(0,0,h)*Rectangle(w*.5,d*.5),Pos(0,0,h*1.5)*Rectangle(w,d)]
  return loft(sections),{**meta,'waist scale':.5}
 if name=='wave-deformation':
  pts=[(-w/2,0),(w/2,0)]
  pts += [(w/2-w*i/32,h*.3+amount*.5*(1+math.sin(4*math.pi*i/32))) for i in range(33)]
  return extrude(Polygon(*pts,align=None),amount=d),{**meta,'wave amplitude':amount*.5,'wave count':2}
 if name=='lattice-deformation':
  beam=max(1.0,p.get('beam thickness',2.0)); shape=block(w,d,beam)
  for i in range(1,4):
   x=-w/2+i*w/4; y=-d/2+i*d/4
   shape+=Pos(x,0,beam)*block(beam,d,h)
   shape+=Pos(0,y,beam+h/2)*block(w,beam,h)
  return shape,{**meta,'lattice cells':3}
 if name=='morph':
  target=block(w*.65,d*1.25,h*1.2)
  return Compound(children=[source,Pos(w*1.2,0,0)*target]),{**meta,'target dimensions':[w*.65,d*1.25,h*1.2]}
 if name=='flatten':return Compound(children=[source,Pos(w*1.2,0,0)*block(w,d,h*.35)]),{**meta,'flattened height':h*.35}
 if name=='wrap-around-cylinder':
  radius=p.get('radius',12.0); wall=p.get('wall thickness',2.0)
  require(radius>wall,'wrap radius must exceed wall thickness')
  return Cylinder(radius, h, align=ZMIN)-Cylinder(radius-wall,h+2,align=ZMIN),{**meta,'wrap radius':radius}
 if name=='deform-along-curve':
  sections=[Pos(x,h*.4*math.sin(math.pi*(x+w/2)/w),0)*Box(w/10,d,h/2) for x in (-w*.4,-w*.2,0,w*.2,w*.4)]
  return Compound(children=sections),{**meta,'path':'sinusoidal centerline'}
 if name=='inflate':return Sphere(p.get('radius',min(w,d,h)/2)),{**meta,'inflated radius':p.get('radius',min(w,d,h)/2)}
 if name=='smooth':
  shape=block(w,d,h)+Pos(0,0,h/2)*Sphere(min(w,d,h)*.22)
  return shape,{**meta,'smoothing':'rounded envelope approximation; no subdivision mesh is produced'}
 if name=='displacement':
  shape=block(w,d,h)
  for x in (-w/3,0,w/3):
   for y in (-d/3,d/3):shape+=Pos(x,y,h)*Sphere(amount*.35)
  return shape,{**meta,'displacement sample count':6}
 if name=='array-deform':
  count=int(p.get('element count',6)); require(count>=3,'array deformation needs at least three elements')
  elements=[]
  for i in range(count):
   angle=360*i/count
   elements.append(Rot(0,0,angle)*Pos(w*.6,0,0)*block(w*.18,d*.18,h))
  return Compound(children=elements),{**meta,'element count':count,'angular increment':360/count}
 raise ValueError(f'no deformation builder for {name}')
