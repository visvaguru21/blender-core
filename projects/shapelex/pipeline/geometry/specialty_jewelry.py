"""Illustrative jewelry construction with separated stones and metal regions."""
import math
from build123d import (Align, Axis, Box, Compound, Cylinder, Plane, Polygon, Pos,
    RegularPolygon, Rot, Sphere, Torus, Vertex, extrude, loft, revolve)
from specialty_freeform import fused

ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def ring(outer,inner,width):
    return Cylinder(outer,width)-Cylinder(inner,width+2)


def stone_shape(diameter,height):
    return loft([Vertex(0,0,0),Pos(0,0,height*.55)*RegularPolygon(diameter/2,16),
                 Pos(0,0,height)*RegularPolygon(diameter*.28,16)],ruled=True)


def build_jewelry(entry,p):
    name=entry['variant'].removeprefix('draft-')
    d=p.get('diameter',18);wire=p.get('wire diameter',1.4);h=p.get('height',5);sd=p.get('stone diameter',7);r=d/2
    if not all(math.isfinite(v) and v>0 for v in p.values()) or wire>=r or sd>=d:raise ValueError('jewelry dimensions must leave a band and setting')
    meta={**p,'qualification':'illustrative geometry; gemstone retention, durability and physical sizing are unqualified'}
    band=Rot(90,0,0)*ring(r,r-wire,wire*2)
    if name=='shank':return band,meta
    if name=='comfort-fit-band':return Rot(90,0,0)*Torus(r-wire/2,wire/2),{**meta,'band section':'rounded inside and outside'}
    if name=='knife-edge-band':
        profile=Plane.XZ*Polygon((r-wire,-h/2),(r,0),(r-wire,h/2),(r-wire*1.15,h*.3),(r-wire*1.15,-h*.3),align=None)
        return Rot(90,0,0)*revolve(profile,axis=Axis.Z),meta
    if name=='cabochon':
        caph=sd*.4;sr=((sd/2)**2+caph*caph)/(2*caph)
        dome=Pos(0,0,caph-sr)*Sphere(sr)
        return dome & Pos(0,0,caph/2)*Box(sd*2,sd*2,caph),{**meta,'dome height':caph,'base':'flat'}
    if name=='brilliant-cut':return stone_shape(sd,h),{**meta,'facets':'illustrative 16-sided crown and pavilion; no commercial cut grade'}
    if name=='signet-face':return fused([band,Pos(0,0,r-wire)*Box(sd*1.4,sd,wire*2,align=ZMIN)]),meta
    if name=='jump-ring':
        torus=Torus(r-wire/2,wire/2)
        return torus-Pos(r,0,0)*Box(wire*3,wire*.55,wire*3),{**meta,'opening':wire*.55}
    if name=='bail':
        body=ring(r*.55,r*.55-wire,h*.5)
        eye=Pos(0,-r*.55,0)*Torus(wire*1.4,wire*.5)
        return fused([body,eye]),meta
    if name=='lobster-clasp':
        major=r*.7;gap=wire*3
        body=Torus(major,wire*.75)-Pos(major,0,0)*Box(wire*4,gap,wire*4)
        eye=Pos(-major-wire,0,0)*Torus(wire*1.2,wire*.5)
        body=fused([body,eye])
        gate=Pos(major,-gap*.4,0)*Rot(-90,0,0)*Cylinder(wire*.42,gap*.8,align=ZMIN)
        return Compound(children=[body,gate]),{**meta,'components':['clasp body','pivoting gate; static pose']}
    if name=='toggle-clasp':
        loop=Pos(-r*.9,0,0)*Torus(r*.55,wire*.5)
        bar=Pos(r*.9,-r*.75,0)*Rot(-90,0,0)*Cylinder(wire*.5,r*1.5,align=ZMIN)
        return Compound(children=[loop,bar]),{**meta,'assembly state':'separated toggle and receiving ring'}
    if name=='filigree':
        from build123d import Circle
        outline=Circle(sd*.65+wire/2)-Circle(sd*.65-wire/2)
        for i in range(6):
            a=i*math.pi/3
            loop=Circle(sd*.25+wire/2)-Circle(sd*.25-wire/2)
            outline+=Pos(math.cos(a)*sd*.4,math.sin(a)*sd*.4)*loop
        return extrude(outline,amount=wire),{**meta,'ornament':'six interlinked scroll loops in flat square-section wire'}
    if name=='milgrain':
        beads=[Pos(r*math.cos(i*math.pi/16),0,r*math.sin(i*math.pi/16))*Sphere(wire*.3) for i in range(32)]
        return fused([band,*beads]),{**meta,'bead count':32,'mesh tolerance':.0005,'mesh angular tolerance':.03}
    if name=='gallery':
        lower=Pos(0,0,0)*Torus(sd*.34,wire*.32)
        upper=Pos(0,0,h)*Torus(sd*.5,wire*.32)
        bars=[]
        from specialty_freeform import tube
        for i in range(6):
            a=i*math.pi/3
            bars.append(tube([(sd*.34*math.cos(a),sd*.34*math.sin(a),0),(sd*.5*math.cos(a),sd*.5*math.sin(a),h)],wire*.26))
        return fused([lower,upper,*bars]),{**meta,'gallery':'open basket beneath the stone'}
    if name in {'prong-setting','head-setting','tension-setting','channel-setting','pave-setting','flush-setting'}:
        z=r-wire*.35
        metal=band
        gems=[];cutters=[]
        if name in {'channel-setting','pave-setting'}:
            count=3 if name=='channel-setting' else 5
            for i in range(count):
                x=(i-(count-1)/2)*sd*1.12
                local=stone_shape(sd,h*.6)
                gems.append(Pos(x,0,z)*local)
                cutters.append(Pos(x,0,z)*local.scale(1.04))
            base=Pos(0,0,z)*Box(count*sd*1.2,sd*1.5,wire*1.8,align=ZMIN)
            rails=[Pos(0,y,z)*Box(count*sd*1.2,wire,wire*2.5,align=ZMIN) for y in (-sd*.65,sd*.65)]
            metal=fused([metal,base,*rails])
        else:
            local=stone_shape(sd,h);gems=[Pos(0,0,z)*local];cutters=[Pos(0,0,z)*local.scale(1.04)]
            if name=='flush-setting':metal=fused([metal,Pos(0,0,z)*Box(sd*1.4,sd*1.4,h,align=ZMIN)])
            elif name=='tension-setting':
                metal=metal-Pos(0,0,z+sd/2)*Box(sd*.9,d*2,sd*2)
                metal=fused([metal,*[Pos(sign*sd*.53,0,z+h*.5)*Sphere(wire) for sign in (-1,1)]])
            else:
                z=r+wire+.1
                local=stone_shape(sd,h);gems=[Pos(0,0,z)*local];cutters=[Pos(0,0,z)*local.scale(1.04)]
                gallery=Pos(0,0,r)*ring(sd*.58,sd*.35,wire*2.5)
                seat=Pos(0,0,r-wire)*Box(sd*1.1,wire*2,wire*2,align=ZMIN)
                prongs=[]
                for i in range(4 if name=='prong-setting' else 6):
                    a=2*math.pi*i/(4 if name=='prong-setting' else 6)
                    x=sd*.47*math.cos(a);y=sd*.47*math.sin(a)
                    prongs += [Pos(x,y,r+wire)*Cylinder(wire*.35,h*.85,align=ZMIN)]
                metal=fused([metal,seat,gallery,*prongs])
        for cutter in cutters:metal-=cutter
        return Compound(children=[metal,*gems]),{**meta,'stone count':len(gems),'display clearance':'4% enlarged stone cutter; illustrative separation only'}
    raise ValueError('unknown jewelry feature '+name)
