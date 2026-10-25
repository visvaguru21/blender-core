"""Distinct deterministic relief and cut motifs on bounded texture coupons."""
import math
import random
import numpy as np
from build123d import (Align, Box, Circle, Cylinder, Ellipse, Plane, Polygon, Pos,
    Rectangle, RegularPolygon, Rot, Sphere, Vertex, extrude, loft)
from pattern_layouts import clipped_cell
from specialty_freeform import fused

ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def build_texture(entry,p):
    n=entry['variant'].removeprefix('draft-');w=p['panel width'];d=p['panel depth'];pitch=p['feature pitch']
    h=p.get('relief height',p.get('groove depth',p.get('cut depth',.8)))
    cut=p.get('cut depth',p.get('groove depth',h));base=max(1.6,2*h)
    if not all(math.isfinite(v) and v>0 for v in p.values()) or pitch>=min(w,d) or cut>=base:raise ValueError('texture dimensions must retain a coupon and visible cells')
    plate=Box(w,d,base,align=ZMIN);clip=Box(w,d,base+h*3,align=ZMIN)
    xs=np.arange(-w/2+pitch/2,w/2,pitch);ys=np.arange(-d/2+pitch/2,d/2,pitch)
    pieces=[];rng=random.Random(52)
    meta={**p,'base thickness':base,'qualification':'deterministic sample motif; no roughness, friction or manufacturing-process qualification'}
    def ridge(x,y,length,width,angle=0,z=None):
        return Pos(x,y,base-.01 if z is None else z)*Rot(0,0,angle)*Box(length,width,h+.01,align=ZMIN)
    if n in {'emboss','deboss','engrave'}:
        # The same E cross-section appears above, below or as narrow engraved strokes.
        sw=pitch*(.14 if n=='engrave' else .35);length=pitch*2
        profile=Pos(-length/2+sw/2,0)*Rectangle(sw,length)
        for y in (-length/2+sw/2,0,length/2-sw/2):profile+=Pos(0,y)*Rectangle(length,sw)
        mark=Pos(0,0,base-cut if n!='emboss' else base-.01)*extrude(profile,amount=(cut+.1 if n!='emboss' else h+.01))
        return (plate+mark if n=='emboss' else plate-mark),meta
    if n in {'straight-knurl','diamond-knurl','diagonal-knurl'}:
        angles=[0] if n=='straight-knurl' else [p.get('angle',45)] if n=='diagonal-knurl' else [45,-45]
        for angle in angles:
            for y in np.arange(-max(w,d),max(w,d),pitch):
                profile=Plane.YZ*Polygon((-pitch*.22,base),(0,base+h),(pitch*.22,base),align=None)
                pieces.append(Rot(0,0,angle)*Pos(-w,y,0)*extrude(profile,amount=w*2))
        return fused([plate,*pieces])&clip,{**meta,'ridge angles':angles}
    if n in {'fluting','reeding','ribbed-texture','line-texture','anti-slip-ribs','brushed-texture'}:
        step=pitch/4 if n=='brushed-texture' else pitch
        for x in np.arange(-w/2+step/2,w/2,step):
            if n=='fluting':pieces.append(Pos(x,-d/2-1,base+pitch*.18)*Rot(-90,0,0)*Cylinder(pitch*.27,d+2,align=ZMIN))
            elif n=='reeding':pieces.append(Pos(x,-d/2,base)*Rot(-90,0,0)*Cylinder(h,d,align=ZMIN))
            else:pieces.append(ridge(x,0,d,step*.18,90,z=base-cut if n=='brushed-texture' else None))
        return (plate-fused(pieces) if n in {'fluting','brushed-texture'} else fused([plate,*pieces])&clip),meta
    if n=='corrugation':
        upper=[(x,base+h*.5*(1+math.sin(x*2*math.pi/pitch))) for x in np.linspace(-w/2,w/2,101)]
        lower=[(x,z-base) for x,z in reversed(upper)]
        profile=Plane.XZ*Polygon(*(upper+lower),align=None)
        return Pos(0,d/2,0)*extrude(profile,amount=d),{**meta,'construction':'continuous constant-thickness sinusoidal sheet'}
    if n in {'stippling','dimpled-texture','hammered-texture','edm-texture','bead-blast-texture'}:
        negative=n!='stippling'
        for x in xs:
            for y in ys:
                jitter=.12*pitch if n in {'hammered-texture','edm-texture','bead-blast-texture'} else 0
                xx=x+rng.uniform(-jitter,jitter);yy=y+rng.uniform(-jitter,jitter)
                rr=(pitch*.3 if n=='hammered-texture' else pitch*.2 if n=='dimpled-texture' else h*.6)
                if n in {'edm-texture','bead-blast-texture'}:rr*=rng.uniform(.6,1.2)
                z=base+rr-cut if negative else base+h-rr
                pieces.append(Pos(xx,yy,z)*Sphere(rr))
        return (plate-fused(pieces) if negative else fused([plate,*pieces])&clip),{**meta,'seed':52}
    if n in {'leather-grain','voronoi-texture'}:
        points=[(x+rng.uniform(-pitch*.22,pitch*.22),y+rng.uniform(-pitch*.22,pitch*.22)) for x in xs for y in ys]
        for seed in points:
            cell=clipped_cell(seed,points,w,d)
            if len(cell)<3:continue
            cx=sum(x for x,y in cell)/len(cell);cy=sum(y for x,y in cell)/len(cell)
            scale=.93 if n=='leather-grain' else .84
            poly=Polygon(*[(cx+(x-cx)*scale,cy+(y-cy)*scale) for x,y in cell],align=None)
            pieces.append(Pos(0,0,base-.01)*extrude(poly,amount=h+.01))
        return fused([plate,*pieces]),{**meta,'seed':52,'cells':len(points)}
    if n=='wood-grain-texture':
        for i in range(1,8):
            rx=i*pitch*.65;ry=i*pitch*.25
            outer=Ellipse(rx,ry);inner=Ellipse(max(.1,rx-h*.2),max(.1,ry-h*.2))
            pieces.append(Pos(-w*.15,0,base-cut)*extrude(outer-inner,amount=cut+.1))
        return plate-fused(pieces),{**meta,'motif':'elliptical growth rings and knot'}
    if n=='perforation':
        holes=[Pos(x,y,-.1)*Cylinder(pitch*.28,base+.2,align=ZMIN) for x in xs for y in ys]
        return plate-fused(holes),{**meta,'openings':'through the full panel thickness'}
    if n=='honeycomb-texture':
        rr=pitch/math.sqrt(3)
        for i in range(-4,5):
            for j in range(-3,4):
                cell=RegularPolygon(rr,6)-RegularPolygon(rr-h*.3,6)
                pieces.append(Pos(i*1.5*rr,(j+i/2)*pitch,base-.01)*extrude(cell,amount=h+.01))
        return fused([plate,*pieces])&clip,meta
    if n in {'checker-plate','basket-weave','waffle-texture'}:
        if n=='waffle-texture':
            pieces=[ridge(x,0,d,h*.5,90) for x in xs]+[ridge(0,y,w,h*.5) for y in ys]
        else:
            for i,x in enumerate(xs):
                for j,y in enumerate(ys):
                    angle=(45 if (i+j)%2==0 else -45) if n=='checker-plate' else (0 if (i+j)%2==0 else 90)
                    pieces.append(ridge(x,y,pitch*.8,pitch*.22,angle))
        return fused([plate,*pieces])&clip,meta
    if n in {'pyramid-texture','hobnail-texture','faceted-texture'}:
        for i,x in enumerate(xs):
            for j,y in enumerate(ys):
                sides=4 if n!='faceted-texture' else 3+(i+j)%3
                profile=RegularPolygon(pitch*.42,sides)
                peak=Vertex(0,0,h) if n!='hobnail-texture' else Pos(0,0,h)*RegularPolygon(pitch*.08,4)
                pieces.append(Pos(x,y,base-.01)*loft([profile,peak],ruled=True))
        return fused([plate,*pieces])&clip,meta
    if n=='scale-texture':
        for j,y in enumerate(ys):
            for x in xs:
                xx=x+(j%2)*pitch/2
                disc=Pos(xx,y,base-.01)*Cylinder(pitch*.47,h+.01,align=ZMIN)
                disc &= Pos(xx,y+pitch*.25,base)*Box(pitch,pitch*.5,h*3)
                pieces.append(disc)
        return fused([plate,*pieces])&clip,meta
    if n in {'concentric-rings','ripple-texture','sunburst','guilloche'}:
        if n=='sunburst':
            count=max(12,int(2*math.pi*min(w,d)/pitch))
            for i in range(count):pieces.append(Rot(0,0,i*360/count)*ridge(w*.25,0,w*.5,h*.3))
        elif n=='guilloche':
            for shift in np.arange(-d/2,d/2,pitch):
                points=[(x,shift+pitch*.35*math.sin(2*math.pi*x/pitch)) for x in np.linspace(-w/2,w/2,81)]
                lower=[(x,y-h*.2) for x,y in reversed(points)]
                pieces.append(Pos(0,0,base-.01)*extrude(Polygon(*(points+lower),align=None),amount=h+.01))
        else:
            for radius in np.arange(pitch/2,min(w,d)/2,pitch):
                profile=Circle(radius+h*.2)-Circle(radius-h*.2)
                pieces.append(Pos(0,0,base-.01)*extrude(profile,amount=h+.01))
        return fused([plate,*pieces])&clip,meta
    raise ValueError('unknown texture '+n)
