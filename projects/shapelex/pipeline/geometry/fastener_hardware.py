"""Dimension-driven illustrative hardware; manufacturing fits are not implied.

These builders encode the named features rather than a generic stock shape.
Dimensions are illustrative millimetres. Generated artifacts and independent
validation are deliberately separate from registering a source implementation.
"""
import math
from build123d import (Align, Box, Circle, Compound, Cone, Cylinder, Edge, Face,
                      Helix, Plane, Polygon, Pos, RegularPolygon, Rot, Sphere,
                      Torus, Wire, Shell, Solid, extrude, sweep)

HARDWARE_NAMES = (
    'thumb-screw','set-screw','shoulder-screw','self-tapping-screw','wood-screw',
    'machine-screw','eye-bolt','u-bolt','stud-bolt','nylon-insert-lock-nut',
    'knurled-nut','weld-nut','rivet-nut','cage-nut','self-clinching-nut',
    'dowel-pin','spring-pin','cotter-pin','clevis-pin','taper-pin','hitch-pin',
    'external-retaining-ring','internal-retaining-ring','e-clip',
    'heat-set-insert','helical-insert','solid-rivet','blind-rivet',
)
HARDWARE_VARIANTS = {'draft-'+name for name in HARDWARE_NAMES}
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def faceted_round_wire(points,radius,sides=32):
    """Closed planar wire tube with explicit shared rings and capped ends.

    Sampling the authored centreline avoids unstable kernel sweep seams while
    retaining the eye, split legs and spring-wire bends in the exported solid.
    """
    rings=[]
    for i,point in enumerate(points):
        before=points[max(0,i-1)];after=points[min(len(points)-1,i+1)]
        dx,dz=after[0]-before[0],after[2]-before[2];length=math.hypot(dx,dz)
        if length<1e-9:raise ValueError('Wire centreline has a repeated tangent')
        rings.append([(point[0]+radius*math.cos(2*math.pi*j/sides)*dz/length,
                       point[1]+radius*math.sin(2*math.pi*j/sides),
                       point[2]-radius*math.cos(2*math.pi*j/sides)*dx/length) for j in range(sides)])
    faces=[Face(Wire.make_polygon(list(reversed(rings[0])),close=True)),Face(Wire.make_polygon(rings[-1],close=True))]
    for first,second in zip(rings,rings[1:]):
        for j in range(sides):
            k=(j+1)%sides
            for triangle in ((first[j],first[k],second[k]),(first[j],second[k],second[j])):
                faces.append(Face(Wire.make_polygon(triangle,close=True)))
    return Solid(Shell(faces))


def cylinder(diameter, height):
    return Cylinder(diameter/2, height, align=ZMIN)


def annulus(outer, inner, height):
    if not 0 < inner < outer:
        raise ValueError('Annular diameters must leave a positive wall')
    return cylinder(outer,height)-Pos(0,0,-1)*cylinder(inner,height+2)


def hexagon(across,height):
    return extrude(RegularPolygon(across/math.sqrt(3),6),amount=height)


def round_wire(points,diameter):
    """Round wire along an explicitly authored smooth centreline in millimetres."""
    path=Edge.make_spline(points)
    tangent=path.tangent_at(0)
    section=Plane(origin=points[0],z_dir=tangent)*Circle(diameter/2)
    return sweep(section,path,is_frenet=True)


def knurled_body(outer,height,depth,count):
    """Straight knurl made from actual alternating longitudinal crests/roots."""
    if not 0<depth<outer/8 or count!=int(count) or not 8<=count<=96:
        raise ValueError('Knurl requires a shallow depth and 8–96 integer teeth')
    points=[]
    for i in range(int(count)*2):
        angle=math.pi*i/count
        radius=outer/2-(depth if i%2 else 0)
        points.append((radius*math.cos(angle),radius*math.sin(angle)))
    return extrude(Polygon(*points,align=None),amount=height)


def build_hardware(entry,p):
    from helical_threads import thread_solid,tapered_pipe_thread,spherical_cap
    name=entry['variant'].removeprefix('draft-')
    if name not in HARDWARE_NAMES:
        raise ValueError(f'Unsupported fastener hardware {name}')
    if not p or not all(math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError(f'{name}: dimensions must be positive and finite')
    metadata={'hardware profile':name,'dimension source':'illustrative sample'}

    if name in {'dowel-pin','spring-pin','clevis-pin','taper-pin'}:
        diameter,length=p['diameter'],p['length']
        if name=='taper-pin':
            small=p['small diameter']
            if small>=diameter: raise ValueError('Taper pin needs a smaller tip diameter')
            solid=Cone(diameter/2,small/2,length,align=ZMIN)
        elif name=='spring-pin':
            inner,gap=p['bore diameter'],p['slot width']
            if gap>=inner: raise ValueError('Spring pin slot must fit the bore')
            solid=annulus(diameter,inner,length)
            # Cut all the way through the radial wall into the bore.
            slit=Pos(diameter/2,0,-1)*Box(diameter,gap,length+2,align=ZMIN)
            solid-=slit
        elif name=='clevis-pin':
            head,height,hole,offset=(p[k] for k in ('head diameter','head height','cross hole diameter','cross hole offset'))
            if head<=diameter or hole>=diameter or not hole/2<offset<length-hole/2:
                raise ValueError('Clevis head and cross hole must fit the pin')
            solid=cylinder(diameter,length)+Pos(0,0,length)*cylinder(head,height)
            drill=Pos(-diameter,0,offset)*Rot(0,90,0)*cylinder(hole,2*diameter)
            solid-=drill
        else:
            end=p['end chamfer']
            if end>=min(diameter/2,length/2): raise ValueError('End chamfers must retain a pin body')
            solid=Cone(diameter/2-end,diameter/2,end,align=ZMIN)
            solid+=Pos(0,0,end)*cylinder(diameter,length-2*end)
            solid+=Pos(0,0,length-end)*Cone(diameter/2,diameter/2-end,end,align=ZMIN)

    elif name in {'cotter-pin','hitch-pin'}:
        wire,length,eye=(p[k] for k in ('wire diameter','leg length','eye radius'))
        if eye<=wire*1.5 or length<eye*4:
            raise ValueError('Wire pin needs an open eye and sufficient leg length')
        if name=='cotter-pin':
            half=wire*.6
            def neck(t):
                u=1-t
                return (u**3*half+3*u*u*t*half+3*u*t*t*eye+t**3*eye,
                        3*u*u*t*eye*.6+3*u*t*t*eye*.4+t**3*eye)
            right=[neck(i/24) for i in range(25)]
            points=[(half,0,-length)]+[(x,0,z) for x,z in right]
            points += [(eye*math.cos(math.pi*i/48),0,eye+eye*math.sin(math.pi*i/48)) for i in range(1,49)]
            points += [(-x,0,z) for x,z in reversed(right[:-1])]+[(-half,0,-length+2*wire)]
        else:
            straight=Edge.make_line((0,0,-length),(0,0,length*.5))
            head=Edge.make_three_point_arc((0,0,length*.5),(eye,0,length*.5+eye),(2*eye,0,length*.5))
            leg=Edge.make_spline([(2*eye,0,length*.5),(2*eye,0,length*.1),(wire*1.3,0,-length*.12),(eye*1.2,0,-length*.5)],tangents=[(0,0,-1),(1,0,-1)])
            points=[tuple(straight.start_point()),tuple(straight.end_point())]
            points += [tuple(head.position_at(i/48)) for i in range(1,49)]
            points += [tuple(leg.position_at(i/64)) for i in range(1,65)]
        solid=faceted_round_wire(points,wire/2)
        metadata['wire section']='32-sided round-wire approximation with continuous closed skin'

    elif name in {'solid-rivet','blind-rivet'}:
        d,length,hd,hh=(p[k] for k in ('shank diameter','shank length','head diameter','head height'))
        if hd<=d: raise ValueError('Rivet head must exceed its shank')
        shank=cylinder(d,length)
        head=Pos(0,0,length)*spherical_cap(hd/2,hh)
        if name=='solid-rivet':
            solid=shank+head
        else:
            md,extension=p['mandrel diameter'],p['mandrel extension']
            if md>=d*.7: raise ValueError('Blind rivet needs a tubular body wall')
            bore=Pos(0,0,-1)*cylinder(md+.15,length+hh+2)
            body=(shank+head)-bore
            mandrel=Pos(0,0,-md*.3)*cylinder(md,length+hh+extension)
            bulb=Pos(0,0,-md*.65)*Sphere(md*.65)
            solid=Compound(children=[body,mandrel+bulb])
            metadata['component roles']=['tubular rivet body','pull mandrel']

    elif name in {'knurled-nut','heat-set-insert'}:
        outer,bore,height,depth,count=(p[k] for k in ('outer diameter','bore diameter','length','knurl depth','knurl count'))
        if bore>=outer-2*depth: raise ValueError('Knurl roots must retain the bore wall')
        body=knurled_body(outer,height,depth,count)
        if name=='heat-set-insert':
            band=p['groove width']
            if band>=height/3: raise ValueError('Insert groove must leave knurled end bands')
            groove=Pos(0,0,(height-band)/2)*annulus(outer+1,outer-2*depth,band)
            body-=groove
        solid=body-Pos(0,0,-1)*cylinder(bore,height+2)
        metadata['bore is illustrative and unthreaded']=True

    elif name in {'nylon-insert-lock-nut','weld-nut','rivet-nut','cage-nut','self-clinching-nut'}:
        bore=p['bore diameter']
        if name in {'nylon-insert-lock-nut','weld-nut','cage-nut'}:
            across,height=p['across flats'],p['body height']
            if bore>=across*.7: raise ValueError('Nut bore must retain a body wall')
            if name=='nylon-insert-lock-nut':
                collar=p['collar height']; inset=p['insert thickness']
                if inset>= (across-bore)/2 or collar>=height: raise ValueError('Lock ring must fit the collar')
                metal=hexagon(across,height)
                metal+=Pos(0,0,height)*annulus(across,bore+2*inset,collar)
                metal-=Pos(0,0,-1)*cylinder(bore,height+2)
                insert=Pos(0,0,height+.02)*annulus(bore+2*inset-.04,bore,collar-.04)
                solid=Compound(children=[metal,insert])
                metadata['component roles']=['metal nut','locking insert']
            elif name=='weld-nut':
                projection=p['projection height']
                solid=Box(across,across,height,align=ZMIN)
                for x in (-across*.32,across*.32):
                    for y in (-across*.32,across*.32):
                        solid+=Pos(x,y,-projection)*Cone(projection/2,projection,projection+.02,align=ZMIN)
                solid-=Pos(0,0,-projection-1)*cylinder(bore,height+projection+2)
            else:
                wall,clearance=p['cage thickness'],p['clearance']
                inner=across+2*clearance; outer=inner+2*wall
                nut=Box(across,across,height,align=ZMIN)-Pos(0,0,-1)*cylinder(bore,height+2)
                # Floating nut is intentionally separate from its surrounding cage.
                cage=Pos(0,0,-wall-clearance)*Box(outer,outer,wall,align=ZMIN)
                cage-=Pos(0,0,-wall-clearance-1)*cylinder(bore+2*clearance,wall+2)
                for side in (-1,1):
                    cage+=Pos(side*(inner+wall)/2,0,-clearance)*Box(wall,outer,height+2*clearance,align=ZMIN)
                    cage+=Pos(side*(inner/2-wall/2),0,height+clearance)*Box(2*wall,outer,wall,align=ZMIN)
                solid=Compound(children=[nut,cage])
                metadata['component roles']=['floating square nut','retaining cage']
                metadata['clearance convention']='per side'
        else:
            outer,length,flange,ft=(p[k] for k in ('outer diameter','length','flange diameter','flange thickness'))
            if not bore<outer<flange or ft>=length: raise ValueError('Nut sleeve, bore and flange must nest')
            body=cylinder(outer,length)+Pos(0,0,length)*cylinder(flange,ft)
            if name=='self-clinching-nut':
                depth,width=p['undercut depth'],p['undercut width']
                if depth*2>=outer-bore or width>=length: raise ValueError('Clinch undercut must retain wall and body')
                body-=Pos(0,0,length-width)*annulus(outer+1,outer-2*depth,width)
            solid=body-Pos(0,0,-1)*cylinder(bore,length+ft+2)
        metadata['bore is illustrative and unthreaded']=True

    elif name in {'external-retaining-ring','internal-retaining-ring','e-clip'}:
        outer,inner,thickness,gap=(p[k] for k in ('ring diameter','inner diameter','thickness','gap width'))
        if gap>=inner: raise ValueError('Retaining ring opening must fit the bore')
        solid=annulus(outer,inner,thickness)
        solid-=Pos(outer/2,0,-1)*Box(outer,gap,thickness+2,align=ZMIN)
        if name=='e-clip':
            shaft=p['shaft diameter']
            if shaft>=inner: raise ValueError('E-clip fingers must project inside the root opening')
            radial=(inner-shaft)/2+.2
            for angle in (90,180,270):
                finger=Rot(0,0,angle)*Pos((shaft+inner)/4,0,0)*Box(radial,thickness*2.5,thickness,align=ZMIN)
                solid+=finger
            solid-=Pos(0,0,-1)*cylinder(shaft,thickness+2)
        else:
            ear,hole=p['ear diameter'],p['plier hole diameter']
            if hole>=ear or ear>outer-inner: raise ValueError('Plier holes must fit within retaining ears')
            r=(outer+inner)/4
            y=gap/2+ear*.4
            if y>=r: raise ValueError('Ears must fit around the opening')
            x=math.sqrt(r*r-y*y)
            # Inward/outward offset distinguishes the two installation types.
            x+=ear*.2*(1 if name=='external-retaining-ring' else -1)
            for sign in (-1,1):
                solid+=Pos(x,sign*y,0)*cylinder(ear,thickness)
                solid-=Pos(x,sign*y,-1)*cylinder(hole,thickness+2)

    elif name=='helical-insert':
        diameter,pitch,turns,wire=(p[k] for k in ('mean diameter','pitch','turns','wire diagonal'))
        if wire>=pitch or wire>=diameter/3: raise ValueError('Insert turns need separated diamond wire')
        path=Helix(pitch,pitch*turns,diameter/2)
        profile=Plane(origin=(diameter/2,0,0),z_dir=path.tangent_at(0))*Polygon(
            (-wire/2,0),(0,-wire/2),(wire/2,0),(0,wire/2))
        solid=sweep(profile,path,is_frenet=True)
        metadata['wire section']='diamond'

    else:
        # Threaded screw/bolt forms share the measured helical V-thread builder.
        d,pitch,depth,length=(p[k] for k in ('nominal diameter','pitch','radial thread depth','shank length'))
        if length<pitch*2: raise ValueError('Threaded shank needs at least two turns')
        def threaded(height): return thread_solid(d,pitch,depth,height)
        if name=='u-bolt':
            spacing,plain=p['leg spacing'],p['plain leg length']
            if spacing<=2*d: raise ValueError('U-bolt bend must clear the rod diameter')
            r=spacing/2
            path=Wire([Edge.make_line((-r,0,plain),(-r,0,0)),
                       Edge.make_three_point_arc((-r,0,0),(0,0,-r),(r,0,0)),
                       Edge.make_line((r,0,0),(r,0,plain))])
            section=Plane(origin=(-r,0,plain),z_dir=(0,0,-1))*Circle(d/2-depth*.15)
            solid=sweep(section,path,is_frenet=True)
            for x in (-r,r): solid+=Pos(x,0,plain-.02)*threaded(length)
        elif name=='eye-bolt':
            radius,wire=p['eye radius'],p['eye wire diameter']
            if radius<=wire: raise ValueError('Eye bolt must retain an open eye')
            solid=threaded(length)
            solid+=Pos(0,0,length+radius-wire*.25)*Rot(90,0,0)*Torus(radius,wire/2)
        elif name=='stud-bolt':
            end=p['threaded end length']
            if 2*end>=length: raise ValueError('Stud needs a plain central section')
            lower=threaded(end)
            middle=Pos(0,0,end-.05)*cylinder(d,length-2*end+.1)
            upper=Pos(0,0,length-end)*threaded(end)
            solid=lower.fuse(middle,upper,tol=.005)
        elif name=='set-screw':
            across,cut_depth=p['socket across flats'],p['socket depth']
            if across*2/math.sqrt(3)>=d-2*depth or cut_depth>=length:
                raise ValueError('Set-screw socket must fit inside the thread root')
            solid=threaded(length)-Pos(0,0,length-cut_depth)*hexagon(across,cut_depth+.1)
        elif name=='shoulder-screw':
            shoulder,sl,head,hh=(p[k] for k in ('shoulder diameter','shoulder length','head diameter','head height'))
            if not d<shoulder<head: raise ValueError('Screw head, shoulder and thread must step down')
            solid=threaded(length)
            solid+=Pos(0,0,length-.01)*cylinder(shoulder,sl+.01)
            solid+=Pos(0,0,length+sl)*cylinder(head,hh)
            socket=Pos(0,0,length+sl+hh*.5)*hexagon(d*.55,hh)
            solid-=socket
        else:
            head,hh=p['head diameter'],p['head height']
            if head<=d: raise ValueError('Screw head must exceed the shank diameter')
            if name in {'wood-screw','self-tapping-screw'}:
                taper=p['tip radius reduction']
                if taper>=d/2-depth: raise ValueError('Taper must retain a positive thread core')
                # Clip a real constant-pitch helical thread to its conical tip
                # envelope. This avoids a nearly tangent swept-ridge/core union.
                shank=threaded(length)&Cone(d/2-taper,d/2,length,align=ZMIN)
                metadata['taper construction']='constant-pitch helix clipped to a conical envelope; illustrative thread form'
                if name=='wood-screw':
                    cap=Cone(d/2,head/2,hh,align=ZMIN)
                else:
                    cap=cylinder(head,hh*.4)+Pos(0,0,hh*.4)*spherical_cap(head/2,hh*.6)
                    flute=Pos(d*.35,0,-.1)*Box(d*.4,d*.3,pitch*1.8,align=ZMIN)
                    shank-=flute
            else:
                shank=threaded(length)
                cap=(knurled_body(head,hh,p['knurl depth'],p['knurl count'])
                     if name=='thumb-screw' else cylinder(head,hh))
            solid=shank+Pos(0,0,length)*cap
            if name!='thumb-screw':
                slot=Pos(0,0,length+hh*.55)*Box(head*.7,d*.22,hh,align=ZMIN)
                solid-=slot
    return solid,{**p,**metadata}
