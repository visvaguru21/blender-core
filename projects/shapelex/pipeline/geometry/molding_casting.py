"""Illustrative molded and cast features; no process simulation is implied."""
import math

from build123d import Align, Box, Compound, Cone, Cylinder, Pos, Polygon, Sphere, Rot, extrude


MOLD_NAMES={'parting-line','parting-surface','uniform-wall-thickness','coring','molded-undercut','side-action',
 'lifter','ejector-pin-mark','gate-vestige','sprue','runner','sink-mark','knit-line','shut-off','overmold',
 'insert-molding','two-shot-molding','mold-texture','riser','core-casting','core-print','pattern-draft',
 'flash','gusset-molded','snap-undercut'}
MOLD_VARIANTS={'draft-'+name for name in MOLD_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def require(condition,message):
 if not condition:raise ValueError(message)


def build_mold_feature(entry,p):
 name=entry['variant'].removeprefix('draft-')
 if name not in MOLD_NAMES:raise ValueError(f'unsupported molding/casting feature: {name}')
 if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('mold sample dimensions must be positive and finite')
 width=p.get('part width',40); depth=p.get('part depth',30); height=p.get('part height',20)
 wall=p.get('wall thickness',2); feature=p.get('feature size',8); amount=p.get('feature amount',4)
 part=block(width,depth,height)
 meta={**p,'qualification':'illustrative feature geometry; mold flow, cooling, shrinkage, strength and casting quality are not modeled'}
 if name in {'parting-line','parting-surface','knit-line','shut-off'}:
  if name=='knit-line':return part-Pos(0,0,height-amount*.05)*block(width*.8,amount*.05,amount*.1),{**meta,'example':'shallow seam cue; no mold-flow simulation'}
  if name=='shut-off':return part-Pos(0,0,height*.5)*Rot(0,0,5)*block(width*.3,depth*.25,height),meta
  half=height/2
  lower=block(width,depth,half)
  upper=Pos(0,0,half+amount)*block(width,depth,half)
  pieces=[lower,upper]
  if name=='parting-surface':pieces.append(Pos(0,0,half+amount*.45)*block(width*1.15,depth,amount*.1))
  return Compound(children=pieces),{**meta,'parting plane':'nominal mid-plane','assembly state':'exploded mold halves','display separation':amount}
 if name in {'uniform-wall-thickness','coring','core-casting'}:
  thickness=wall
  require(2*thickness<min(width,depth) and thickness<height,'wall thickness must leave a core cavity')
  shell=part-Pos(0,0,thickness)*block(width-2*thickness,depth-2*thickness,height-thickness+1)
  if name=='coring':
   core=Pos(0,0,height+amount)*block(width-4*thickness,depth-4*thickness,height*.45)
   return Compound(children=[shell,core]),{**meta,'core clearance':thickness}
  if name=='core-casting':
   core=Pos(0,0,height+amount)*block(width-2*thickness,depth-2*thickness,height*.65)
   return Compound(children=[shell,core]),{**meta,'core material':'separate illustrative insert'}
  return shell,{**meta,'nominal wall thickness':thickness}
 if name in {'molded-undercut','snap-undercut'}:
  body=part
  hook=Pos(0,depth/2,height*.55)*block(width*.5,feature,amount)
  return body+hook,{**meta,'undercut depth':min(feature,amount)}
 if name in {'side-action','lifter'}:
  core=Pos(0,depth/2, height*.45)*block(feature,feature,height*.3)
  slide=Pos(0,depth+feature*2,height*.35)*Rot(p.get('angle',45),0,0)*block(feature*.6,depth*.8,height*.55)
  return Compound(children=[part-core,slide]),{**meta,'side-action angle':p.get('angle',45),'core removal motion':'static exploded core slide'}
 if name=='ejector-pin-mark':
  marks=[]
  for x in (-width*.25,width*.25):
   for y in (-depth*.25,depth*.25):marks.append(Pos(x,y,height)*Cylinder(p.get('radius',2),amount/2,align=ZMIN))
  return part+sum(marks[1:],marks[0]),{**meta,'ejector mark count':len(marks)}
 if name=='gate-vestige':
  gate=Pos(0,depth/2,height-amount/2)*Cylinder(feature/2,amount,align=ZMIN)
  return part+gate,meta
 if name=='sprue':
  sprue=Pos(0,0,height)*Cone(feature*.3,feature,height,align=ZMIN)
  return part+sprue,{**meta,'sprue taper':'larger at feed entrance'}
 if name=='runner':
  trunk=Pos(0,-depth/4,height)*Rot(90,0,0)*Cylinder(feature/2,depth/2,align=ZMIN)
  branches=[Pos(x,depth/8,height)*Rot(90,0,0)*Cylinder(feature/3,depth/2,align=ZMIN) for x in (-width/4,width/4)]
  return part.fuse(trunk,*branches),{**meta,'runner branch count':2}
 if name=='sink-mark':
  dent=Pos(0,0,height+feature/2-amount*.3)*Sphere(feature/2)
  return part-dent,{**meta,'sink depression cue':amount}
 if name in {'overmold','two-shot-molding'}:
  second=Pos(0,0,height*.25)*block(width*.65,depth*.65,height*.75)
  if name=='two-shot-molding':second=Pos(width*.25,0,0)*block(width*.5,depth,height)
  return Compound(children=[part-second,Pos(0,0,height+amount)*second]),{**meta,'molded material regions':2,'assembly state':'exploded second shot above its matching recess'}
 if name=='insert-molding':
  insert=Pos(0,0,-1)*Cylinder(p.get('radius',3),height+2,align=ZMIN)
  return part-insert+Pos(0,0,height*.35)*Cylinder(p.get('radius',3)*.85,height*.3,align=ZMIN),{**meta,'insert diameter':p.get('radius',3)*2}
 if name=='mold-texture':
  textured=part
  pitch=p.get('feature pitch',6)
  for x in (-width/3,0,width/3):
   for y in (-depth/3,0,depth/3):textured+=Pos(x,y,height)*Sphere(min(feature,pitch)*.18)
  return textured,{**meta,'texture cell pitch':pitch}
 if name=='riser':
  return part+Pos(0,0,height)*Cone(feature,feature*.65,amount*2,align=ZMIN),{**meta,'riser height':amount*2}
 if name=='core-print':
  core=Pos(-width*.3,0,height)*block(feature,feature,amount)+Pos(width*.3,0,height)*block(feature,feature,amount)
  return part+core,{**meta,'core support count':2}
 if name=='pattern-draft':
  taper=p.get('draft angle',2)
  top=max(feature,width-2*height*math.tan(math.radians(taper)))
  shape=extrude(Polygon((-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2),align=None),amount=height,taper=taper)
  return shape,{**meta,'draft angle':taper,'top width estimate':top}
 if name=='flash':
  fin=Pos(width/2,0,height*.5)*block(amount,depth*.5,amount/3)
  return part+fin,{**meta,'flash thickness':amount/3}
 if name=='gusset-molded':
  gusset=Pos(-width/2,0,height*.3)*extrude(Polygon((0,0),(feature,0),(0,feature),align=None),amount=depth*.5)
  return part+gusset,meta
 raise ValueError(f'no molding/casting builder for {name}')
