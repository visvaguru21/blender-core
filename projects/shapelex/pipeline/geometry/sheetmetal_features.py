"""Nominal formed-sheet examples; bend allowance and springback are not modeled."""
import math

from build123d import Align, Box, Cone, Cylinder, Pos, Polygon, Rot, Sphere, Torus, extrude


SHEET_NAMES={
 'base-flange','edge-flange','bend-sheet-metal','closed-hem','open-hem','teardrop-hem','rolled-hem',
 'jog','louver','lance','sheet-dimple','countersunk-dimple','stiffening-bead','sheet-emboss',
 'extruded-hole-sheet','bend-relief','corner-relief','notch-sheet','tab-sheet','formed-gusset',
 'flat-pattern','lock-seam','contour-flange','miter-flange','cross-break','bridge-lance',
 'card-guide','half-shear','coined-edge','punched-hole',
}
SHEET_VARIANTS={'draft-'+name for name in SHEET_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):
 return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def require(condition,message):
 if not condition: raise ValueError(message)


def build_sheet_feature(entry,p):
 name=entry['variant'].removeprefix('draft-')
 if name not in SHEET_NAMES: raise ValueError(f'unsupported sheet-metal feature: {name}')
 if not all(math.isfinite(v) and v>0 for v in p.values()): raise ValueError('sheet dimensions must be positive and finite')
 w=p.get('sheet width',60.0); length=p.get('sheet length',80.0); t=p.get('thickness',1.2)
 fw=p.get('feature width',14.0); fh=p.get('feature height',8.0); radius=p.get('bend radius',2.0)
 angle=math.radians(p.get('bend angle',90.0)); sheet=block(w,length,t)
 meta={**p,'qualification':'illustrative formed geometry; bend allowance, springback, material and process effects are not modeled'}
 require(fw<w and fh<length and 0<angle<math.pi,'feature and bend dimensions must fit the sheet')

 if name in {'base-flange','edge-flange','bend-sheet-metal','contour-flange','miter-flange'}:
  flange_h=fh
  base=sheet
  side=Pos(w/2-t/2,0,t)*block(t,length*.65,flange_h)
  if name=='contour-flange':
   side+=Pos(-w/2+t/2,0,t)*block(t,length*.65,flange_h)
  if name=='miter-flange':
   end=Pos(0,length/2-t/2,t)*block(w*.65,t,flange_h)
   side+=end
  return base+side,{**meta,'bend angle':math.degrees(angle),'inside radius':radius}
 if name in {'closed-hem','open-hem','teardrop-hem','rolled-hem'}:
  lip_h=fh
  lip=Pos(0,length/2-t/2,t)*block(w,t,lip_h)
  if name=='closed-hem':
   lip+=Pos(0,length/2-t/2,t+lip_h-t)*block(w,t*2,t)
  elif name=='teardrop-hem':
   lip+=Pos(0,length/2-t/2,t+lip_h-t/2)*Rot(0,90,0)*Cylinder(t, w, align=ZMIN)
  elif name=='rolled-hem':
   lip+=Pos(0,length/2-t/2,t+lip_h-t)*Torus(w*.35,t*.6)
  return sheet+lip,{**meta,'hem type':name}
 if name=='jog':
  lower=block(w,length*.65,t,py=-length*.15)
  raised=Pos(0,0,fh)*block(w,length*.65,t,py=length*.15)
  connector=block(w,t,fh,py=0,pz=t)
  return lower+raised+connector,{**meta,'jog offset':fh}
 if name in {'louver','lance','bridge-lance','half-shear'}:
  cut=Pos(0,0,-1)*block(fw,t*1.2,t+2)
  formed=sheet-cut
  flap=Pos(0,0,t)*Rot(0,p.get('bend angle',35),0)*block(fw,t,fh)
  if name=='bridge-lance':
   flap=block(fw+2*t,t,t,pz=t+fh)
   for x in (-fw/2-t*.25,fw/2+t*.25):flap+=block(t,t,fh+t+.05,px=x,pz=t-.05)
  if name=='half-shear': flap=Pos(0,0,t/2)*block(fw,t,fh/2)
  return formed+flap,{**meta,'lance width':fw,'formed height':fh}
 if name in {'sheet-dimple','countersunk-dimple','sheet-emboss'}:
  if name=='countersunk-dimple':
   cut=Pos(0,0,t)*Cone(fw/2,0.2,fh,align=ZMIN)
   return sheet-cut,{**meta,'dimple depth':fh}
  if name=='sheet-dimple':
   dome=Pos(0,0,t-fh/2)*Sphere(fw/2)
   return sheet+dome,{**meta,'dimple diameter':fw}
  boss=Pos(0,0,t)*Cone(fw/2,fw*.22,fh,align=ZMIN)
  return sheet+boss,{**meta,'emboss height':fh}
 if name in {'stiffening-bead','cross-break'}:
  rib=Pos(0,0,t)*Rot(0,90,0)*Cylinder(max(t,radius),w,align=ZMIN)
  if name=='cross-break':
   second=Rot(0,0,90)*rib
   return sheet+rib+second,{**meta,'cross-break height':radius}
  return sheet+rib,{**meta,'bead radius':radius}
 if name=='extruded-hole-sheet':
  hole=p.get('hole diameter',6.0)
  ring=Pos(0,0,t)*Cylinder(hole*.75,fh,align=ZMIN)-Pos(0,0,t-1)*Cylinder(hole/2,fh+2,align=ZMIN)
  return (sheet-Pos(0,0,-1)*Cylinder(hole/2,t+2))+ring,{**meta,'hole diameter':hole,'drawn collar height':fh}
 if name in {'bend-relief','corner-relief','notch-sheet','punched-hole'}:
  cut_w=p.get('cut width',fw)
  if name=='punched-hole': cutter=Pos(0,0,-1)*Cylinder(p.get('hole diameter',6)/2,t+2)
  elif name=='corner-relief': cutter=Pos(-w/2+cut_w/2,length/2-cut_w/2,-1)*block(cut_w,cut_w,t+2)
  elif name=='bend-relief': cutter=Pos(w/2-cut_w/2,length/2-cut_w/2,-1)*block(cut_w,cut_w,t+2)
  else: cutter=Pos(0,length/2-fh/2,-1)*block(cut_w,fh,t+2)
  return sheet-cutter,meta
 if name=='tab-sheet':
  tab=Pos(0,length/2+fh/2-t*.2,0)*block(fw,fh,t)
  return sheet+tab,meta
 if name=='formed-gusset':
  profile=Polygon((0,0),(fw,0),(0,fh),align=None)
  gusset=Pos(-w/2,0,t)*extrude(profile,amount=t)
  return sheet+gusset,{**meta,'gusset angle':math.degrees(math.atan2(fh,fw))}
 if name=='flat-pattern':
  cutline=Pos(0,0,t-.15)*block(w*.8,.25,.2)
  return sheet-cutline,{**meta,'state':'flat blank with a representative bend marker'}
 if name=='lock-seam':
  fold=Pos(0,length/2-t,t)*block(w,t*3,fh*.5)
  hook=Pos(0,length/2-t,t+fh*.5)*block(w,t,fh*.5)
  return sheet+fold+hook,{**meta,'seam state':'closed illustrative interlock'}
 if name=='card-guide':
  rails=block(w,t,fh)+Pos(0,length/2-t/2,t)*block(w,t,fh)
  return sheet+rails,{**meta,'guide spacing':length-2*t}
 if name=='coined-edge':
  bead=Pos(w/2-radius/2,0,t)*block(radius,length*.8,radius)
  return sheet+bead,{**meta,'edge coin height':radius}
 raise ValueError(f'no sheet-metal builder for {name}')
