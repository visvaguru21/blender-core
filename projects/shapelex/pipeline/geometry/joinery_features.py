"""Nominal wood and panel joint samples with explicit clearance parameters."""
import math

from build123d import Align, Box, Compound, Cylinder, Pos, Polygon, Rectangle, Rot, extrude


JOINERY_NAMES = {
    'butt-joint','miter-joint','splined-miter-joint','half-lap-joint','cross-lap-joint',
    'end-lap-joint','bridle-joint','mortise-and-tenon-joint','through-mortise-and-tenon',
    'wedged-tenon','loose-tenon-joint','through-dovetail-joint','half-blind-dovetail-joint',
    'sliding-dovetail-joint','box-joint','dado-joint','rabbet-joint','tongue-and-groove-joint',
    'biscuit-joint','dowel-joint','pocket-hole-joint','scarf-joint','bird-s-mouth',
    'dado-and-rabbet-joint','frame-and-panel','breadboard-end','mitered-half-lap',
    'dovetail-key','tusk-tenon','finger-splice','rule-joint','draw-bored-joint',
}
JOINERY_VARIANTS = {'draft-' + name for name in JOINERY_NAMES}
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def block(x, y, z, px=0, py=0, pz=0):
    return Pos(px, py, pz) * Box(x, y, z, align=ZMIN)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_joinery(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if name not in JOINERY_NAMES:raise ValueError('unknown joinery '+name)
    if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('joint dimensions must be positive')
    w=p.get('board width',40);t=p.get('board thickness',12);length=p.get('board length',60)
    jw=p.get('joint width',12);depth=p.get('joint depth',6);c=p.get('fit clearance',.2)
    count=int(p.get('feature count',3));gap=max(t*.6,c*4)
    require(jw+2*c<w and 0<depth<length/2 and c<t/6,'joint feature must leave board material')
    a=block(length,w,t,px=-length/2);b=block(length,w,t,px=length/2)
    extras=[];axis='x'
    meta={**p,'joint type':name,'fit clearance convention':'per side of authored joint features',
          'assembly state':'exploded components; mating motion and physical fit unverified',
          'display separation':gap,'qualification':'illustrative wood joint; wood movement, glue and structural loads are not modeled'}
    if name=='frame-and-panel':
        frame=block(length,w,t)-block(length*.65,w*.55,t+2,pz=-1)
        panel=block(length*.6,w*.5,t*.55,pz=t*.225)
        return Compound(children=[frame,Pos(0,0,t+gap)*panel]),meta
    if name in {'miter-joint','splined-miter-joint','mitered-half-lap'}:
        a=extrude(Polygon((-length,-w/2),(0,-w/2),(-w,w/2),(-length,w/2),align=None),amount=t)
        b=extrude(Polygon((0,-w/2),(0,length-w/2),(-w,length-w/2),(-w,w/2),align=None),amount=t)
        if name=='splined-miter-joint':
            spline=block(jw,t*.35,t*.4,px=-w/2,pz=t*.3)
            slot=block(jw+2*c,t*.35+2*c,t*.4+2*c,px=-w/2,pz=t*.3-c)
            a-=slot;b-=slot;extras=[spline]
        if name=='mitered-half-lap':
            a-=block(w,w,t/2+c,px=-w/2,pz=t/2-c)
            b-=block(w,w,t/2+c,px=-w/2,pz=-c)
    elif name in {'half-lap-joint','end-lap-joint','cross-lap-joint'}:
        if name=='cross-lap-joint':
            a=block(length,w,t);b=block(w,length,t);join=w
            a-=block(join+2*c,w+2,t/2+c,pz=t/2-c)
            b-=block(w+2,join+2*c,t/2+c,pz=-c);axis='z'
        else:
            b=block(length,w,t,px=length/2-depth)
            a-=block(depth+c,w+2,t/2+c,px=-depth/2,pz=t/2-c)
            b-=block(depth+c,w+2,t/2+c,px=-depth/2,pz=-c)
    elif name in {'mortise-and-tenon-joint','through-mortise-and-tenon','bridle-joint','wedged-tenon','loose-tenon-joint','tusk-tenon'}:
        tenon_h=t if name=='bridle-joint' else t*.45
        z=(t-tenon_h)/2
        if name=='through-mortise-and-tenon':b=block(depth,w,t,px=depth/2)
        tenon=block(depth,jw,tenon_h,px=depth/2,pz=z)
        socket=block(depth+c,jw+2*c,tenon_h+2*c,px=depth/2,pz=z-c)
        b-=socket
        if name=='loose-tenon-joint':
            loose=block(depth*2,jw,tenon_h,pz=z)
            a-=block(depth+c,jw+2*c,tenon_h+2*c,px=-depth/2,pz=z-c)
            extras=[loose]
        else:
            if name=='through-mortise-and-tenon':tenon=block(depth+t*.3,jw,tenon_h,px=(depth+t*.3)/2,pz=z)
            a+=tenon
        if name in {'wedged-tenon','tusk-tenon'}:
            key=block(jw*.3,jw*1.3,t*.3,px=depth*.65,pz=z)
            opening=block(jw*.3+2*c,jw*1.3+2*c,t*.3+2*c,px=depth*.65,pz=z-c)
            a-=opening;extras.append(key)
    elif name in {'through-dovetail-joint','half-blind-dovetail-joint','sliding-dovetail-joint','dovetail-key'}:
        tip=jw+depth*.35;tail_h=t*.6 if name=='half-blind-dovetail-joint' else t
        tail=extrude(Polygon((0,-jw/2),(depth,-tip/2),(depth,tip/2),(0,jw/2),align=None),amount=tail_h)
        socket=Pos(0,0,-c)*extrude(Polygon((-c,-jw/2-c),(depth+c,-tip/2-c),(depth+c,tip/2+c),(-c,jw/2+c),align=None),amount=tail_h+2*c)
        b-=socket
        if name=='dovetail-key':a-=Pos(-depth,0,0)*socket;extras=[tail]
        else:a+=tail;axis='z'
        meta['tail tip width']=tip
    elif name in {'box-joint','finger-splice'}:
        require(2<=count<=10 and p.get('feature count',3)==count,'finger count must be an integer in 2..10')
        pitch=w/count
        for i in range(count):
            y=-w/2+(i+.5)*pitch
            if i%2==0:
                a+=block(depth,pitch-2*c,t,px=depth/2,py=y)
                b-=block(depth+c,pitch,t+2,px=depth/2,py=y,pz=-1)
            else:
                a-=block(depth+c,pitch,t+2,px=-depth/2,py=y,pz=-1)
                b+=block(depth,pitch-2*c,t,px=-depth/2,py=y)
    elif name in {'dado-joint','rabbet-joint','dado-and-rabbet-joint'}:
        a=block(length,w,t);y=w/2-jw/2 if name!='dado-joint' else 0
        a-=block(length+2,jw+2*c,depth+c,py=y,pz=t-depth)
        b=block(length*.7,jw,w,py=y,pz=t-depth+c);axis='z'
        if name=='dado-and-rabbet-joint':b-=block(length*.7+2,jw*.5,depth,py=y-jw*.25,pz=t-depth+c)
    elif name=='tongue-and-groove-joint':
        a+=block(depth,w,t*.35,px=depth/2,pz=t*.325)
        b-=block(depth+c,w+2,t*.35+2*c,px=depth/2,pz=t*.325-c)
    elif name in {'biscuit-joint','dowel-joint','draw-bored-joint'}:
        if name=='biscuit-joint':
            from build123d import Ellipse
            insert=Pos(0,0,t*.4)*extrude(Ellipse(depth,jw/2),amount=t*.2)
            pocket=Pos(0,0,t*.4-c)*extrude(Ellipse(depth+c,jw/2+c),amount=t*.2+2*c)
            a-=pocket;b-=pocket;extras=[insert]
        else:
            diameter=min(jw/3,4)
            for y in (-w*.22,w*.22):
                peg=Pos(-depth,y,t/2)*Rot(0,90,0)*Cylinder(diameter/2,depth*2,align=ZMIN)
                hole=Pos(-depth-c,y,t/2)*Rot(0,90,0)*Cylinder(diameter/2+c,depth*2+2*c,align=ZMIN)
                a-=hole;b-=hole;extras.append(peg)
            meta['dowel diameter']=diameter
    elif name=='pocket-hole-joint':
        diameter=p.get('screw diameter',4)
        for y in (-w*.22,w*.22):a-=Pos(-depth*1.5,y,t*.4)*Rot(0,75,0)*Cylinder(diameter/2,depth*3,align=ZMIN)
    elif name=='scarf-joint':
        wedge=Pos(0,w/2,0)*Rot(90,0,0)*extrude(Polygon((0,0),(depth,0),(0,t),align=None),amount=w)
        a+=wedge;b-=wedge+Pos(0,0,c)*wedge
    elif name=="bird-s-mouth":
        notch=Pos(-depth/2,w/2,0)*Rot(90,0,0)*extrude(Polygon((0,0),(depth,0),(depth*.5,depth),align=None),amount=w)
        a-=notch;b=block(depth,w,t,px=-depth/2,pz=-t);axis='bird'
    elif name=='breadboard-end':
        b=block(jw,w,t,px=jw/2)
        for y in (-w*.28,0,w*.28):
            a+=block(depth,jw*.35,t*.4,px=depth/2,py=y,pz=t*.3)
            b-=block(depth+c,jw*.35+2*c,t*.4+2*c,px=depth/2,py=y,pz=t*.3-c)
    elif name=='rule-joint':
        nose=Pos(0,-w/2,t/2)*Rot(-90,0,0)*Cylinder(t/2,w,align=ZMIN)
        socket=Pos(0,-w/2-1,t/2)*Rot(-90,0,0)*Cylinder(t/2+c,w+2,align=ZMIN)
        a+=nose;b-=socket
    elif name!='butt-joint':raise ValueError('unhandled joint '+name)
    offset=(gap/2,0,0) if axis=='x' else (0,0,-(t+gap)/2 if axis=='bird' else (t+gap)/2)
    first=Pos(*[-v for v in offset])*a;second=Pos(*offset)*b
    shown=[first,second]
    for i,part in enumerate(extras):shown.append(Pos(0,0,t+gap*(i+1))*part)
    return Compound(children=shown),meta
