"""Illustrative mechanical joints with explicit geometric clearances.

No motion simulation, load capacity, friction coefficient or printability is
inferred from these static, nominal assemblies.
"""
import math
from build123d import Align, Box, Compound, Cylinder, Polygon, Pos, Rot, Sphere, extrude
from fastener_hardware import annulus, cylinder

JOINT_NAMES = {
    'butt-hinge','piano-hinge','living-hinge','print-in-place-hinge','barrel-hinge',
    'pin-hinge','concealed-hinge','strap-hinge','pivot-hinge','butterfly-hinge',
    'friction-hinge','ball-and-socket-joint','revolute-joint','prismatic-joint',
    'cylindrical-joint','clevis-joint','detent','drawer-slide',
    'linear-rail-and-carriage','telescoping-tube','swivel','knuckle-joint',
}
JOINT_VARIANTS = {'draft-'+name for name in JOINT_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def box(x,y,z):return Box(x,y,z,align=ZMIN)


def knuckle_hinge(p, name):
    length,radius,wall,leaf,clearance=(p[k] for k in ('length','barrel radius','leaf thickness','leaf width','clearance'))
    n=int(p['knuckle count']);pin=p['pin diameter'];gap=p['axial gap']
    if n!=p['knuckle count'] or not 3<=n<=15 or n%2!=1:
        raise ValueError('Hinge needs an odd knuckle count between 3 and 15')
    pitch=length/n
    if not 0<clearance<min(wall/2,pin/4) or pin/2+clearance>=radius-wall/2 or gap>=pitch/3 or wall>=radius:
        raise ValueError('Hinge bore, clearances and knuckles must leave material')
    left=Pos(-radius-leaf/2, -radius+wall/2, 0)*box(leaf+radius,wall,length)
    right=Pos(radius+leaf/2, -radius+wall/2, 0)*box(leaf+radius,wall,length)
    if name=='butterfly-hinge':
        # Chamfer the outer corners into the characteristic widening wings.
        for sign in (-1,1):
            wing=Polygon((sign*radius*.5,0),(sign*(radius+leaf),length*.15),
                         (sign*(radius+leaf*.6),length/2),(sign*(radius+leaf),length*.85),
                         (sign*radius*.5,length),align=None)
            # XY profile becomes XZ; thickness extends in -Y.
            shape=Pos(0,-radius+wall,0)*Rot(90,0,0)*extrude(wing,amount=wall)
            if sign<0:left=shape
            else:right=shape
    for i in range(n):
        z=i*pitch+gap/2
        knuckle=Pos(0,0,z)*annulus(2*radius,pin+2*clearance,pitch-gap)
        # Remove the other leaf wherever its barrel segment can rotate.
        sweep_space=Pos(0,0,i*pitch)*cylinder(2*(radius+clearance),pitch)
        if i%2==0:left+=knuckle;right-=sweep_space
        else:right+=knuckle;left-=sweep_space
    hole=p['mount hole diameter']
    if hole>=min(leaf/2,length/5):raise ValueError('Mount holes must fit the hinge leaves')
    for sign in (-1,1):
        for z in (length*.2,length*.8):
            drill=Pos(sign*(radius+leaf*.6),-radius-1,z)*Rot(-90,0,0)*cylinder(hole,wall+2)
            if sign<0:left-=drill
            else:right-=drill
    pin_part=Pos(0,0,-gap)*cylinder(pin,length+2*gap)
    parts=[left,right,pin_part]
    if name in {'print-in-place-hinge','friction-hinge'}:
        # End collars are separate from leaves and connected to the pin only.
        pin_part+=Pos(0,0,-gap-wall)*cylinder(pin+wall,wall)
        pin_part+=Pos(0,0,length+gap)*cylinder(pin+wall,wall)
        parts[-1]=pin_part
    return Compound(children=parts), {'component roles':['left leaf','right leaf','pin'],
                                      'axis':'Z','clearance convention':'radial bore clearance; axial gap per knuckle',
                                      'nominal radial clearance':clearance}


def build_joint(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('Joint dimensions must be positive and finite')
    meta={**p,'joint profile':name,'assembly state':'nominal static position',
          'engineering qualification':'illustrative; motion, friction, loads and manufacturing fit unverified'}
    knuckles={'butt-hinge','piano-hinge','print-in-place-hinge','barrel-hinge','pin-hinge',
              'strap-hinge','butterfly-hinge','friction-hinge','revolute-joint'}
    if name in knuckles:
        shape,details=knuckle_hinge(p,name)
        if name=='friction-hinge':
            details['friction mechanism']='axial collar preload interface; no friction torque prediction'
        return shape,{**meta,**details}
    if name=='living-hinge':
        width,length,thick,web,gap=(p[k] for k in ('leaf width','length','leaf thickness','web thickness','web span'))
        if web>=thick:raise ValueError('Living hinge web must be thinner than its leaves')
        leaves=Pos(-(width+gap)/2,0,0)*box(width,length,thick)+Pos((width+gap)/2,0,0)*box(width,length,thick)
        return leaves+box(gap+0.02,length,web),meta
    if name in {'clevis-joint','knuckle-joint'}:
        r,t,gap,clearance,pin=(p[k] for k in ('eye radius','lug thickness','fork gap','clearance','pin diameter'))
        if pin+2*clearance>=r or gap<=2*clearance or t>=r:raise ValueError('Clevis eye, pin and fork clearances must leave material')
        total=2*t+gap
        lower=annulus(2*r,pin+2*clearance,t)
        upper=Pos(0,0,t+gap)*annulus(2*r,pin+2*clearance,t)
        stem=Pos(-1.5*r,0,0)*box(r,2*r,total)
        # Arms overlap the rear half of each lug; the middle lug extends forward.
        arms=Pos(-r,0,0)*box(r,2*r,t)+Pos(-r,0,t+gap)*box(r,2*r,t)
        fork=stem+arms+lower+upper
        eye=Pos(0,0,t+clearance)*annulus(2*r,pin+2*clearance,gap-2*clearance)
        stem_piece=Pos(r,0,t+clearance)*box(2*r,r,gap-2*clearance)
        stem_piece-=Pos(0,0,t+clearance-1)*cylinder(pin+2*clearance,gap+2)
        eye+=stem_piece
        shaft=Pos(0,0,-clearance)*cylinder(pin,total+2*clearance)
        return Compound(children=[fork,eye,shaft]),{**meta,'axis':'Z','component roles':['fork','eye','pin'],'clearance convention':'per side'}
    if name in {'ball-and-socket-joint','swivel'}:
        r,t,c,stem=(p[k] for k in ('ball radius','socket wall','clearance','stem diameter'))
        if stem>=r or c>=t/2 or t>=r/2:raise ValueError('Socket dimensions must retain a ball and wall')
        outer=r+c+t
        socket=Sphere(outer)-Sphere(r+c)
        socket-=Pos(0,0,r*.35)*box(2*outer+2,2*outer+2,2*outer+2)
        # Lower mounting foot overlaps the spherical shell without entering it.
        socket+=Pos(0,0,-outer-t)*cylinder(r,t*2)
        ball=Sphere(r)+Pos(0,0,r*.7)*cylinder(stem,r)
        if name=='swivel':
            # A swivel is a single-axis bearing, not a ball-and-socket.
            sleeve=annulus(2*outer,stem+2*c,r)
            spindle=Pos(0,0,-t-c)*cylinder(stem,r+2*(t+c))
            spindle+=Pos(0,0,-t-c)*cylinder(stem+2*t,t)
            spindle+=Pos(0,0,r+c)*cylinder(stem+2*t,t)
            return Compound(children=[sleeve,spindle]),{**meta,'axis':'Z','clearance convention':'radial and axial'}
        return Compound(children=[socket,ball]),{**meta,'clearance convention':'radial spherical gap'}
    if name in {'cylindrical-joint','telescoping-tube'}:
        outer,wall,length,c,extension=(p[k] for k in ('outer diameter','wall thickness','length','clearance','extension'))
        inner=outer-2*wall;moving=inner-2*c
        if moving<=2*wall or extension>=length or c>=wall/2:raise ValueError('Nested sleeves need positive walls, overlap and radial clearance')
        sleeve=annulus(outer,inner,length)
        slider=Pos(0,0,extension)*(annulus(moving,moving-2*wall,length) if name=='telescoping-tube' else cylinder(moving,length))
        return Compound(children=[sleeve,slider]),{**meta,'axis':'Z','clearance convention':'radial','overlap length':length-extension}
    if name in {'prismatic-joint','linear-rail-and-carriage','drawer-slide'}:
        length,width,height,wall,c,travel=(p[k] for k in ('rail length','rail width','rail height','wall thickness','clearance','extension'))
        if min(width,height)<=4*wall+4*c or travel>=length/2 or c>=wall/2:raise ValueError('Linear guide needs nested walls and positive overlap')
        if name=='drawer-slide':
            outer=box(length,width,height)-Pos(0,0,wall)*box(length+2,width-2*wall,height)
            middle=Pos(travel,0,wall+c)*(box(length,width-2*(wall+c),height-wall-c)-Pos(0,0,wall)*box(length+2,width-4*wall-2*c,height))
            inner=Pos(2*travel,0,2*(wall+c))*box(length,width-4*(wall+c),height-2*(wall+c))
            return Compound(children=[outer,middle,inner]),{**meta,'axis':'X','component roles':['outer channel','middle channel','inner rail'],'clearance convention':'per side'}
        rail=box(length,width,height)
        carriage_length=p['carriage length']
        if carriage_length>length-travel:raise ValueError('Carriage must retain overlap with the rail')
        carriage=box(carriage_length,width+2*(wall+c),height+2*(wall+c))
        carriage-=Pos(0,0,wall)*box(carriage_length+2,width+2*c,height+2*c)
        # Translate both together so the opening surrounds the centered rail.
        rail=Pos(0,0,wall+c)*rail
        carriage=Pos(travel,0,0)*carriage
        return Compound(children=[rail,carriage]),{**meta,'axis':'X','clearance convention':'per side'}
    if name=='detent':
        length,width,height,r,c=(p[k] for k in ('length','width','height','ball radius','clearance'))
        if 2*(r+c)>=min(width,length) or r>=height:raise ValueError('Detent seat must fit its rail')
        seat_z=height+r*.3
        stock=box(length,width,height)-Pos(0,0,seat_z)*Sphere(r+c)
        ball=Pos(0,0,seat_z)*Sphere(r)
        # Plunger cup shows the spring-loading direction without invented force.
        cup=Pos(0,0,seat_z+r*.5)*annulus(2*(r+c+p['cup wall']),2*(r+c),r*2)
        return Compound(children=[stock,ball,cup]),{**meta,'mechanism':'ball seated in a spherical recess; plunger housing shown','clearance convention':'radial'}
    if name=='pivot-hinge':
        radius,thickness,c,pin,span=(p[k] for k in ('pad radius','pad thickness','clearance','pin diameter','pivot span'))
        if pin+2*c>=radius or span<=3*thickness:raise ValueError('Pivot pads must fit separated coaxial pins')
        pads=[]
        for z in (0,span):
            fixed=Pos(0,0,z)*annulus(2*radius,pin+2*c,thickness)
            rotating=Pos(0,0,z+thickness+c)*cylinder(2*radius,thickness)
            rotating+=Pos(0,0,z)*cylinder(pin,thickness+c+.01)
            pads.extend([fixed,rotating])
        return Compound(children=pads),{**meta,'axis':'Z','component roles':['lower fixed pad','lower pivot','upper fixed pad','upper pivot'],'clearance convention':'radial and axial'}
    if name=='concealed-hinge':
        # Cup and mounting plate connected by two articulated links. This is a
        # static linkage specimen, not a vendor-specific cabinet drilling pattern.
        diameter,depth,wall,c=(p[k] for k in ('cup diameter','cup depth','wall thickness','clearance'))
        link_length,link_width,link_thick=(p[k] for k in ('link length','link width','link thickness'))
        if 2*wall>=depth or link_width>=diameter/3 or c>=link_thick/2:raise ValueError('Concealed hinge linkage must fit the cup')
        cup=cylinder(diameter,depth)-Pos(0,0,wall)*cylinder(diameter-2*wall,depth)
        plate=Pos(link_length,0,0)*box(diameter/2,diameter,wall)
        parts=[cup,plate]
        for sign in (-1,1):
            y=sign*diameter*.25
            z=depth+c
            link=Pos(link_length/2,y,z)*box(link_length+link_width,link_width,link_thick)
            # Pins connect to their bases; links rotate around clearance bores.
            for x,base_z in ((0,wall),(link_length,wall)):
                bore=Pos(x,y,z-1)*cylinder(link_width*.4+2*c,link_thick+2)
                link-=bore
                pin=Pos(x,y,base_z)*cylinder(link_width*.4,z+link_thick-base_z)
                parts.append(pin)
            parts.append(link)
        return Compound(children=parts),{**meta,'mechanism':'two parallel pivoted links, cup and mounting plate; static extended pose','clearance convention':'radial and axial'}
    raise ValueError(f'Unsupported mechanical joint: {name}')
