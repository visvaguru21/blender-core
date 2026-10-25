"""Nominal spring and flexure shapes; stiffness, fatigue and force are not modeled."""
import math

from build123d import Align, Box, Circle, Compound, Cylinder, Edge, Helix, Plane, Pos, Polygon, Rectangle, Rot, Torus, Wire, extrude, loft, sweep


SPRING_NAMES={'extension-spring','torsion-spring','conical-spring','wave-spring','leaf-spring',
 'constant-force-spring','clock-spring','serpentine-flexure','compliant-mechanism','bistable-mechanism'}
SPRING_VARIANTS={'draft-'+name for name in SPRING_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def require(condition,message):
 if not condition:raise ValueError(message)


def coil(radius,wire,pitch,turns):
 require(radius>wire/2 and pitch>wire and turns>=1,'coil radius, pitch, and turn count must clear the wire')
 height=pitch*turns
 path=Helix(pitch=pitch,height=height,radius=radius)
 tangent=(0,2*math.pi*radius,pitch)
 plane=Plane(origin=(radius,0,0),x_dir=(1,0,0),z_dir=tangent)
 return sweep(plane*Circle(wire/2),path),height


def build_spring(entry,p):
 name=entry['variant'].removeprefix('draft-')
 if name not in SPRING_NAMES:raise ValueError(f'unsupported spring or flexure: {name}')
 if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('spring dimensions must be positive and finite')
 meta={**p,'qualification':'nominal example shape; spring rate, force, stress, fatigue and material response are not modeled'}
 if name in {'extension-spring','torsion-spring'}:
  diameter=p['coil diameter']; wire=p['wire diameter']; pitch=p['pitch']; turns=int(p['turns'])
  spring,height=coil(diameter/2,wire,pitch,turns)
  if name=='extension-spring':
   for z in (-wire*1.5,height+wire*1.5):spring+=Pos(diameter/2,0,z)*Rot(0,90,0)*Torus(wire*1.5,wire*.5)
   return spring,{**meta,'free coil length':height,'end loops':'illustrative toroidal hooks'}
  arm=p['arm length']
  spring+=Pos(diameter/2,-wire*.25,0)*Rot(-90,0,0)*Cylinder(wire/2,arm+wire*.25,align=ZMIN)
  spring+=Pos(diameter/2,wire*.25,height)*Rot(90,0,0)*Cylinder(wire/2,arm+wire*.25,align=ZMIN)
  return spring,{**meta,'coil height':height,'arm length':arm}
 if name=='conical-spring':
  large=p['large diameter']; small=p['small diameter']; wire=p['wire diameter']; turns=int(p['turns']); height=p['spring height']
  require(large>small>wire and turns>=2,'conical spring needs ordered diameters and multiple turns')
  points=[]
  for i in range(turns*40+1):
   u=i/(turns*40);a=u*turns*2*math.pi;radius=(large*(1-u)+small*u)/2
   points.append((radius*math.cos(a),radius*math.sin(a),height*u))
  path=Edge.make_spline(points);profile=Plane(origin=points[0],z_dir=path.tangent_at(0))*Circle(wire/2)
  return sweep(profile,path,is_frenet=True),{**meta,'turn count':turns,'form':'continuous conical helical wire'}
 if name=='wave-spring':
  outer=p['outer diameter']; inner=p['inner diameter']; height=p['wave height']; waves=int(p['wave count'])
  require(outer>inner>0 and waves>=3,'wave spring needs ordered diameters and at least three waves')
  from helical_threads import annular_strip
  strip=p.get('strip thickness',min((outer-inner)/8,height*.25))
  ring=annular_strip(inner/2,outer/2,strip,lambda u:height*.5*(1+math.sin(2*math.pi*waves*u)),segments=192)
  return ring,{**meta,'wave count':waves,'strip thickness':strip,'construction':'continuous faceted sinusoidal annular band'}
 if name=='leaf-spring':
  length=p['leaf length']; width=p['leaf width']; thickness=p['leaf thickness']; camber=p['camber']
  require(camber<length/3,'leaf camber must fit within its span')
  leaves=[]
  for index in range(3):
   factor=1-index*.16
   sections=[]
   for j in range(13):
    x=(j/12-.5)*length*factor;z=camber*(1-(2*x/length)**2)+index*(thickness+.2)
    sections.append(Plane(origin=(x,0,z),x_dir=(0,1,0),z_dir=(1,0,0))*Rectangle(width,thickness))
   leaves.append(loft(sections))
  return Compound(children=leaves),{**meta,'leaf count':len(leaves),'camber cue':camber}
 if name in {'constant-force-spring','clock-spring'}:
  turns=int(p['turns']); band_w=p['band width']; thickness=p['band thickness']; diameter=p['coil diameter']
  require(turns>=2 and thickness<band_w/3,'spiral band needs multiple turns and a thin strip')
  points=[]
  for i in range(turns*48+1):
   u=i/(turns*48);a=u*turns*2*math.pi;radius=diameter/2+u*turns*thickness*2
   points.append((radius*math.cos(a),radius*math.sin(a),0))
  spiral=Edge.make_spline(points)
  if name=='constant-force-spring':
   end=spiral.end_point();tail=Edge.make_line(end,end+spiral.tangent_at(1)*band_w*3)
   path=Wire([spiral,tail])
  else:path=spiral
  profile=Plane(origin=points[0],x_dir=(1,0,0),z_dir=path.tangent_at(0))*Rectangle(thickness,band_w)
  return sweep(profile,path,is_frenet=True),{**meta,'turn count':turns,'band width':band_w,'form':'continuous Archimedean spiral strip; material response unmodeled'}
 if name=='serpentine-flexure':
  width=p['frame width']; length=p['beam length']; beam=p['beam thickness']; count=int(p['leg count']); pitch=p['leg pitch']
  require(count>=2 and count*pitch<width,'serpentine beam legs must fit inside the frame')
  frame=None
  for index in range(count):
   x=(index-(count-1)/2)*pitch
   leg=Pos(x,length/2,0)*block(beam,length,beam)
   frame=leg if frame is None else frame+leg
   if index<count-1:frame+=Pos(x+pitch/2,length-beam/2 if index%2==0 else beam/2,0)*block(pitch+beam,beam,beam)
  return frame,{**meta,'beam leg count':count}
 if name in {'compliant-mechanism','bistable-mechanism'}:
  width=p['frame width']; height=p['frame height']; beam=p['beam thickness']; flex=p['flexure length']
  frame=block(width,beam,beam)+Pos(0,height-beam,0)*block(width,beam,beam)
  frame+=block(beam,height,beam,px=-width/2+beam/2)+block(beam,height,beam,px=width/2-beam/2)
  if name=='compliant-mechanism':
   moving=block(width*.45,beam,beam,py=height/2)
   hinges=block(beam,flex,beam,px=-width*.2,py=height/2-flex/2)+block(beam,flex,beam,px=width*.2,py=height/2-flex/2)
   return frame+moving+hinges,{**meta,'flexure count':2}
  rise=p['arch rise']
  arch=extrude(Polygon((-width*.3,0),(0,rise),(width*.3,0),align=None),amount=beam)
  return frame+Pos(0,beam,0)*arch,{**meta,'arch rise':rise,'state':'one nominal stable pose'}
 raise ValueError(f'no spring builder for {name}')
