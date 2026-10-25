"""Illustrative FDM geometry cues; no slicer path or print qualification."""
import math

from build123d import Align, Box, Compound, Cone, Cylinder, Pos, Polygon, Rectangle, Rot, Sphere, extrude


PRINT_NAMES={'overhang','overhang-angle','self-supporting-angle','bridge','bottom-chamfer','overhang-chamfer',
 'sacrificial-layer','mouse-ears','brim','raft','tree-support','grid-support','print-in-place-clearance',
 'tolerance-gap','split-part-dovetail','alignment-pegs','seam-line','fuzzy-skin','gyroid-infill',
 'honeycomb-infill','grid-infill','cubic-infill','vase-mode-shell','arch-bridge','chamfered-hole-top',
 'layer-line-orientation'}
PRINT_VARIANTS={'draft-'+name for name in PRINT_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def require(condition,message):
 if not condition:raise ValueError(message)


def build_print_feature(entry,p):
 name=entry['variant'].removeprefix('draft-')
 if name not in PRINT_NAMES:raise ValueError(f'unsupported additive-manufacturing feature: {name}')
 if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('print sample dimensions must be positive and finite')
 width=p.get('part width',40); depth=p.get('part depth',30); height=p.get('part height',24)
 line=p.get('line width',0.45); layer=p.get('layer height',0.2); amount=p.get('feature amount',6)
 part=block(width,depth,height)
 meta={**p,'qualification':'visual geometry only; no slicer behavior, support removal, fit or material performance is asserted'}
 if name in {'overhang','overhang-angle','self-supporting-angle','overhang-chamfer'}:
  angle=math.radians(p.get('angle',45))
  shift=height*math.tan(angle)
  sections=[Pos(-shift/2,0,0)*Rectangle(width*.45,depth*.5),Pos(shift/2,0,height)*Rectangle(width*.45,depth*.5)]
  return extrude(Polygon((-width*.3,0),(width*.3,0),(width*.3+shift,height),(-width*.3+shift,height),align=None),amount=depth*.5),{**meta,'illustrated overhang angle':math.degrees(angle)}
 if name=='bridge':
  supports=block(line*3,depth*.3,height,px=-width/2+line*1.5)+block(line*3,depth*.3,height,px=width/2-line*1.5)
  span=block(width-line*4,line,layer,py=0,pz=height)
  return supports+span,{**meta,'bridge span':width-line*3,'unsupported distance':width-line*3}
 if name in {'bottom-chamfer','chamfered-hole-top'}:
  if name=='bottom-chamfer':
   base=block(width,depth,height)
   wedge=extrude(Polygon((-width/2,0),(-width/2+amount,0),(-width/2,amount),align=None),amount=depth)
   return base-Pos(0,-depth/2,0)*wedge,{**meta,'chamfer size':amount}
  hole=Pos(0,0,-1)*Cylinder(p.get('hole diameter',8)/2,height+2)
  countersink=Pos(0,0,height-amount)*extrude(Polygon((0,0),(amount*1.5,0),(0,amount),align=None),amount=1)
  return part-hole-countersink,{**meta,'hole diameter':p.get('hole diameter',8)}
 if name in {'sacrificial-layer','raft','brim','mouse-ears'}:
  footprint=block(width,depth,layer)
  if name=='brim':
   outside=block(width+2*amount,depth+2*amount,layer)
   inside=block(width,depth,layer+1,pz=-.5)
   return part+(outside-inside),{**meta,'brim width':amount}
  if name=='mouse-ears':
   ears=[]
   for x in (-width/2,width/2):
    for y in (-depth/2,depth/2):ears.append(Pos(x,y,0)*Cylinder(amount,layer,align=ZMIN))
   return part.fuse(*ears),{**meta,'ear count':4}
  if name=='raft':
   raft=block(width+2*amount,depth+2*amount,layer*3)
   for x in range(-int(width/2),int(width/2),max(1,int(line*4))):raft-=Pos(x,0,-1)*block(line,depth+2*amount,layer*3+2)
   return Compound(children=[Pos(0,0,layer*4)*part,raft]),{**meta,'raft layers':3,'display gap':layer}
  return part+Pos(0,0,-layer)*footprint,{**meta,'sacrificial thickness':layer}
 if name in {'tree-support','grid-support'}:
  support_height=height*.75
  if name=='grid-support':
   support=block(width*.7,line, support_height,pz=-support_height)
   for y in (-depth*.2,0,depth*.2):support+=Pos(0,y,-support_height)*block(width*.7,line,support_height)
  else:
   from specialty_freeform import tube
   support=Pos(0,0,-support_height)*Cone(line*3,line*2,support_height*.65,align=ZMIN)
   for x,y in ((-width*.25,-depth*.2),(width*.25,-depth*.2),(-width*.2,depth*.2),(width*.2,depth*.2)):
    support+=tube([(0,0,-support_height*.45),(x,y,-max(layer,line*2))],line*.9)
  return Compound(children=[part,support]),{**meta,'support height':support_height}
 if name in {'print-in-place-clearance','tolerance-gap','split-part-dovetail','alignment-pegs'}:
  clearance=p.get('clearance',0.3)
  if name=='print-in-place-clearance':
   outer=block(width*.65,depth*.65,height)
   moving=block(width*.4,depth*.4,height*.7,pz=layer)
   cavity=block(width*.4+2*clearance,depth*.4+2*clearance,height+1,pz=layer-clearance)
   return Compound(children=[outer-cavity,moving]),{**meta,'clearance per side':clearance}
  if name=='tolerance-gap':
   pieces=[block(width*.25,depth,height,px=(i-1.5)*width*.28) for i in range(4)]
   return Compound(children=pieces),{**meta,'gap sample':clearance}
  if name=='split-part-dovetail':
   left=block(width/2,depth,height,px=-width/4); right=block(width/2,depth,height,px=width/4)
   key=Pos(0,0,height*.35)*extrude(Polygon((-amount/2,0),(amount/2,0),(amount*.7,depth*.3),(-amount*.7,depth*.3),align=None),amount=height*.3)
   socket=key+Pos(clearance,0,0)*key+Pos(-clearance,0,0)*key
   left-=socket;right-=socket
   return Compound(children=[Pos(-clearance,0,0)*left,Pos(clearance,0,0)*right,Pos(0,0,height+amount)*key]),{**meta,'split clearance':clearance,'assembly state':'exploded key above complementary socket'}
  body=block(width,depth,height)
  peg=Pos(0,0,height)*Cylinder(amount/2,height*.25,align=ZMIN)
  return body+peg,{**meta,'peg diameter':amount}
 if name in {'gyroid-infill','honeycomb-infill','grid-infill','cubic-infill'}:
  shell=block(width,depth,height)-Pos(0,0,layer)*block(width-2*line,depth-2*line,height-2*layer)
  ribs=[]
  pitch=p.get('infill pitch',6)
  for x in range(-int(width/2),int(width/2),max(1,int(pitch))):
   ribs.append(block(line,depth-2*line,height-2*layer,px=x,pz=layer))
  for y in range(-int(depth/2),int(depth/2),max(1,int(pitch))):
   ribs.append(block(width-2*line,line,height-2*layer,py=y,pz=layer))
  if name in {'gyroid-infill','cubic-infill'}:
   ribs.extend([Rot(0,0,45)*block(width*.65,line,height*.65,pz=height*.15),Rot(0,0,-45)*block(width*.65,line,height*.65,pz=height*.15)])
  if name=='gyroid-infill':
   from specialty_freeform import gyroid_solid
   interior=gyroid_solid(min(width,pitch*2),min(depth,pitch*2),min(height,pitch*2),pitch,line*math.pi/pitch)
   return interior,{**meta,'pattern':name,'construction':'closed faceted nodal gyroid band; cropped two-cell specimen'}
  if name=='honeycomb-infill':
   from build123d import RegularPolygon
   from specialty_freeform import fused
   cells=[];rr=pitch/math.sqrt(3)
   for i in range(-3,4):
    for j in range(-3,4):cells.append(Pos(i*rr*1.5,(j+i/2)*pitch,layer)*extrude(RegularPolygon(rr,6)-RegularPolygon(rr-line,6),amount=height-layer))
   return fused(cells)&block(width,depth,height),{**meta,'pattern':name}
  continuous=shell.fuse(*ribs)
  return continuous,{**meta,'infill pitch':pitch,'pattern':name}
 if name=='vase-mode-shell':
  wall=p.get('wall thickness',line)
  shell=block(width,depth,height)-Pos(0,0,layer)*block(width-2*wall,depth-2*wall,height)
  return shell,{**meta,'wall thickness':wall,'top state':'open single wall approximation'}
 if name=='seam-line':
  return part-Pos(width/2-line/2,0,height/2)*block(line,depth+1,height),{**meta,'seam position':'one vertical face'}
 if name=='fuzzy-skin':
  shape=part
  count=int(p.get('feature count',8))
  for i in range(count):
   x=-width/2+(i+.5)*width/count
   for y in (-depth/2,depth/2):shape+=Pos(x,y,height/2)*Sphere(line*1.2)
  return shape,{**meta,'surface point count':count*2,'texture amplitude':line}
 if name=='arch-bridge':
  rise=p.get('arch rise',height*.5)
  arch=extrude(Polygon((-width/2,0),(width/2,0),(0,rise),align=None),amount=depth*.35)
  feet=block(line*3,depth*.35,height*.2,px=-width/2+line,pz=-height*.2)+block(line*3,depth*.35,height*.2,px=width/2-line,pz=-height*.2)
  return arch+feet,{**meta,'arch rise':rise}
 if name=='layer-line-orientation':
  count=int(height/max(layer,.05)); count=max(2,min(80,count))
  model=block(width,depth,height)
  for index in range(count):
   z=(index+.5)*height/count
   model-=Pos(0,0,z)*block(width+1,line*.25,.04)
  return model,{**meta,'visible layer bands':count,'layer height example':layer}
 raise ValueError(f'no additive-manufacturing builder for {name}')
