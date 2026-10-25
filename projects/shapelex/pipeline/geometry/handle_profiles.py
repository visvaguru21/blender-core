"""Illustrative handle and grip geometries driven by explicit millimetre samples."""
import math
from build123d import (Align, Box, Circle, Compound, Cylinder, Edge, Ellipse, Plane,
                      Polygon, Pos, Rot, Sphere, Wire, extrude, loft, sweep)
from fastener_hardware import cylinder,knurled_body,round_wire

HANDLE_NAMES=('d-handle','bar-pull','t-handle','l-handle','round-knob','lobed-knob',
              'wing-knob','fluted-knob','knurled-knob','mushroom-knob','ball-knob',
              'cup-pull','flush-pull','finger-pull','lever-handle','crank-handle',
              'ergonomic-grip','finger-grooves','rope-handle','tab-handle',
              'folding-handle','grab-bar')
HANDLE_VARIANTS={'draft-'+n for n in HANDLE_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z):return Box(x,y,z,align=ZMIN)


def build_handle(entry,p):
    from helical_threads import spherical_cap
    name=entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError('Handle dimensions must be positive and finite')
    metadata={'handle profile':name,'dimension source':'illustrative sample'}
    if name in {'round-knob','lobed-knob','wing-knob','fluted-knob','knurled-knob','mushroom-knob','ball-knob'}:
        d,h,stem,sh=(p[k] for k in ('head diameter','head height','stem diameter','stem height'))
        if stem>=d:raise ValueError('Knob stem must be narrower than the head')
        if name=='ball-knob':
            # Diameter determines sphere height; do not invent an independent height.
            if h!=d:raise ValueError('Ball knob head height must equal its diameter')
            head=Pos(0,0,h/2)*Sphere(d/2)
        elif name=='mushroom-knob':head=spherical_cap(d/2,h)
        elif name=='knurled-knob':head=knurled_body(d,h,p['knurl depth'],p['knurl count'])
        elif name=='lobed-knob':
            count,depth=int(p['lobe count']),p['lobe depth']
            if count!=p['lobe count'] or not 3<=count<=12 or depth>=(d-stem)/2:
                raise ValueError('Lobes must leave the central knob body')
            pts=[]
            for i in range(240):
                t=2*math.pi*i/240;r=d/2-depth/2*(1-math.cos(count*t))
                pts.append((r*math.cos(t),r*math.sin(t)))
            head=extrude(Polygon(*pts,align=None),amount=h)
        elif name=='wing-knob':
            width=p['wing width']
            if width>=d:raise ValueError('Wing width must fit the knob span')
            head=extrude(Polygon((-d/2,0),(-d*.36,-width/2),(0,-width*.28),
                                  (d*.36,-width/2),(d/2,0),(d*.36,width/2),
                                  (0,width*.28),(-d*.36,width/2),align=None),amount=h)
        else:
            head=cylinder(d,h)
            if name=='fluted-knob':
                count,flute=int(p['flute count']),p['flute radius']
                if count!=p['flute count'] or not 4<=count<=24 or flute>=(d-stem)/4:
                    raise ValueError('Flutes must retain the knob core')
                for i in range(count):
                    t=2*math.pi*i/count
                    head-=Pos(d/2*math.cos(t),d/2*math.sin(t),-.1)*cylinder(flute*2,h+.2)
        # Small overlap seats the spherical underside on the stem.
        offset=sh-(min(stem*.3,h*.1) if name=='ball-knob' else .02)
        solid=cylinder(stem,sh)+Pos(0,0,offset)*head
    elif name in {'bar-pull','grab-bar','t-handle','l-handle','lever-handle','crank-handle'}:
        length,diameter,height=(p[k] for k in ('bar length','bar diameter','stand height'))
        if diameter>=min(length/3,height):raise ValueError('Handle bar must clear its supports')
        if name in {'bar-pull','grab-bar'}:
            spacing=p['post spacing']
            if not diameter<spacing<length-diameter:raise ValueError('Posts must fit beneath the bar')
            solid=Pos(-length/2,0,height)*Rot(0,90,0)*cylinder(diameter,length)
            for x in (-spacing/2,spacing/2):
                solid+=Pos(x,0,0)*cylinder(diameter,height)
                if name=='grab-bar':solid+=Pos(x,0,0)*cylinder(p['mount diameter'],p['mount thickness'])
        elif name in {'t-handle','l-handle','lever-handle'}:
            start=-length/2 if name=='t-handle' else -diameter/2
            solid=cylinder(diameter,height)
            solid+=Pos(start,0,height)*Rot(0,90,0)*cylinder(diameter,length)
            if name=='lever-handle':solid+=cylinder(p['rose diameter'],p['rose thickness'])
        else:
            arm=Pos(length/2,0,0)*block(length+diameter,diameter,diameter)
            arm+=cylinder(diameter,height)
            grip=Pos(length,0,diameter+.3)*cylinder(diameter*.9,height)
            solid=Compound(children=[arm,grip])
            metadata['component roles']=['crank arm','rotating hand grip']
    elif name=='d-handle':
        span,rise,band,depth=(p[k] for k in ('span','rise','band width','depth'))
        if band>=min(span,rise)/4:raise ValueError('D handle band must leave an opening')
        def outline(s,r):
            pts=[(-s/2,-r/2),(0,-r/2)]
            for i in range(1,97):
                t=-math.pi/2+math.pi*i/96;pts.append((s/2*math.cos(t),r/2*math.sin(t)))
            pts.append((-s/2,r/2));return Polygon(*pts,align=None)
        solid=extrude(outline(span,rise),amount=depth)-Pos(0,0,-1)*extrude(outline(span-2*band,rise-2*band),amount=depth+2)
    elif name=='rope-handle':
        span,rise,d=(p[k] for k in ('span','rise','rope diameter'))
        if d>=min(span,rise)/4:raise ValueError('Rope must leave a usable loop')
        radius=span/2;leg=rise-radius
        if leg<=0:raise ValueError('semicircular rope-handle crown requires rise greater than half its span')
        path=Wire([Edge.make_line((-radius,0,0),(-radius,0,leg)),
                   Edge.make_three_point_arc((-radius,0,leg),(0,0,rise),(radius,0,leg)),
                   Edge.make_line((radius,0,leg),(radius,0,0))])
        solid=sweep(Plane(origin=(-radius,0,0),z_dir=(0,0,1))*Circle(d/2),path,is_frenet=True)
        metadata['span convention']='between end centrelines'
        metadata['construction']='semicircular crown with tangent straight legs'
    elif name=='cup-pull':
        radius,wall=p['radius'],p['wall thickness']
        if wall>=radius/4:raise ValueError('Cup wall must leave finger space')
        shell=Sphere(radius)-Sphere(radius-wall)
        clip=Pos(0,radius/2,0)*block(radius*2,radius,radius)
        shell &= clip
        back=Pos(0,-wall/2,0)*block(radius*2,wall,radius)
        solid=shell+back
    elif name=='flush-pull':
        width,depth,height,wall=(p[k] for k in ('width','depth','height','wall thickness'))
        if 2*wall>=min(width,depth) or wall>=height:raise ValueError('Flush pull must retain a floor and rim')
        solid=block(width,depth,height)-Pos(0,0,wall)*block(width-2*wall,depth-2*wall,height)
        lip=Pos(0,(depth-wall*3)/2,height-wall)*block(width,wall*3,wall)
        solid+=lip
    elif name=='finger-pull':
        length,depth,height,wall=(p[k] for k in ('length','depth','height','wall thickness'))
        if wall*2>=min(depth,height):raise ValueError('Finger profile must retain an open hook')
        solid=block(length,depth,height)
        solid-=Pos(0,-wall,wall)*block(length+2,depth,height-2*wall)
    elif name=='ergonomic-grip':
        length,width,depth,waist=(p[k] for k in ('length','width','depth','waist width'))
        if waist>=width:raise ValueError('Grip waist must be narrower than its palm swell')
        profiles=[]
        for fraction,scale in ((0,.7),(.15,waist/width),(.45,1),(.7,.9),(1,.7)):
            profiles.append(Pos(0,0,length*fraction)*Ellipse(width*scale/2,depth*scale/2))
        solid=loft(profiles)
    elif name=='finger-grooves':
        length,width,height,radius,count=(p[k] for k in ('length','width','height','groove radius','groove count'))
        if count!=int(count) or not 2<=count<=6 or radius>=height:
            raise ValueError('Finger grooves must retain a continuous grip body')
        count=int(count);spacing=length/(count+1)
        if 2*radius>spacing:raise ValueError('Finger grooves must be separated')
        solid=block(length,width,height)
        for i in range(count):
            x=-length/2+spacing*(i+1)
            cut=Pos(x,-width,height+radius*.35)*Rot(-90,0,0)*cylinder(2*radius,2*width)
            solid-=cut
    elif name=='tab-handle':
        length,width,thick,hole=(p[k] for k in ('length','width','thickness','hole diameter'))
        if hole>=width*.7 or length<=width:raise ValueError('Tab hole must fit near the free end')
        solid=block(length,width,thick)
        solid-=Pos(length/2-width/2,0,-1)*cylinder(hole,thick+2)
    elif name=='folding-handle':
        span,height,d,foot,clearance=(p[k] for k in ('span','height','bar diameter','foot width','pivot clearance'))
        if d>=min(height,span)/4 or foot<=d:raise ValueError('Folding handle needs clear pivots')
        handle=Pos(-span/2,0,height)*Rot(0,90,0)*cylinder(d,span)
        feet=[]
        for x in (-span/2,span/2):
            handle+=Pos(x,0,d)*cylinder(d,height-d)
            handle+=Pos(x,-foot/2, d)*Rot(-90,0,0)*cylinder(d*.6,foot)
            support=Pos(x,0,0)*block(foot,foot,d*2)
            opening=Pos(x,0,d*.4)*block(foot+1,d+2*clearance,d*2)
            support-=opening
            # Y-axis holes receive the handle's cross-pin, with diametral clearance.
            support-=Pos(x,-foot,d)*Rot(-90,0,0)*cylinder(d*.6+2*clearance,foot*2)
            feet.append(support)
        solid=Compound(children=[handle,*feet])
        metadata['component roles']=['folding bail','left mount','right mount']
    else:raise ValueError(f'Unknown handle {name}')
    return solid,{**p,**metadata}
