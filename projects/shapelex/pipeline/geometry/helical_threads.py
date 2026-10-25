"""Actual illustrative helical V threads, with explicitly declared truncations.

The radial profile is constant along a rotating extrusion. Its axial section has
60 degree flanks and flat crests/roots. These examples have no standard fit or
tolerance designation; nominal diameter alone does not imply ISO compliance.
"""
import math
from build123d import Align, Axis, Box, Cone, Cylinder, Edge, Face, Helix, Plane, Polygon, Pos, Rectangle, RegularPolygon, Rot, Shell, Solid, Sphere, Wire, extrude, revolve, sweep

THREAD_VARIANTS = {'draft-'+name for name in (
    'tapped-hole','blind-tapped-hole','external-thread','internal-thread',
    'left-hand-thread','threaded-rod')}
THREAD_VARIANTS |= {'draft-'+name for name in (
    'metric-thread','fine-pitch-thread','unified-thread','acme-thread',
    'trapezoidal-thread','square-thread','buttress-thread','tapered-pipe-thread',
    'parallel-pipe-thread','round-thread','multi-start-thread','thread-runout',
    'thread-chamfer',
)}
FASTENER_HEAD_VARIANTS = {'draft-'+name for name in (
    'low-head-cap-screw','pan-head-screw','oval-head-screw','cheese-head-screw',
    'truss-head-screw','flange-head-screw','round-head-screw','carriage-bolt',
)}
THREAD_VARIANTS |= FASTENER_HEAD_VARIANTS
FASTENER_DRIVE_VARIANTS = {'draft-'+name for name in (
    'slotted-drive','phillips-drive','pozidriv-drive','hex-socket-drive',
    'hexalobular-drive','tamper-resistant-hexalobular','square-drive','spanner-drive',
)}
THREAD_VARIANTS |= FASTENER_DRIVE_VARIANTS
FASTENER_WASHER_VARIANTS = {'draft-'+name for name in (
    'split-lock-washer','tooth-lock-washer','belleville-washer','wave-washer','shoulder-washer',
)}
THREAD_VARIANTS |= FASTENER_WASHER_VARIANTS
FASTENER_NUT_VARIANTS = {'draft-'+name for name in (
    'jam-nut','coupling-nut','cap-nut','wing-nut','castle-nut','t-nut',
)}
THREAD_VARIANTS |= FASTENER_NUT_VARIANTS
from fastener_hardware import HARDWARE_VARIANTS, build_hardware
THREAD_VARIANTS |= HARDWARE_VARIANTS


def thread_profile(major_diameter, pitch, radial_depth, crest_fraction=.125, profile_kind='v'):
    if not all(math.isfinite(v) and v > 0 for v in (major_diameter,pitch,radial_depth,crest_fraction)):
        raise ValueError('Thread dimensions must be positive and finite')
    major = major_diameter / 2
    minor = major - radial_depth
    if profile_kind == 'round':
        if minor <= 0 or crest_fraction >= .5:
            raise ValueError('Round thread dimensions cannot form a separated profile')
        points=[]
        for index in range(32):
            phase=index/32
            theta=2*math.pi*phase
            radius=minor+radial_depth*(.5-.5*math.cos(2*math.pi*phase))
            points.append((radius*math.cos(theta),radius*math.sin(theta),0))
        # A fine polygon keeps the rounded crest reproducible through STL
        # tessellation; a periodic spline missed the catalogue volume gate.
        return Face(Wire([Edge.make_line(points[index],points[(index+1)%len(points)])
                          for index in range(len(points))]))
    if profile_kind == 'square':
        flank=radial_depth/pitch
        root_fraction=1-crest_fraction-2*flank
        flank_a=root_fraction+flank
        crest_start=flank_a+crest_fraction
    elif profile_kind == 'buttress':
        flank_rise=radial_depth*math.tan(math.radians(7))/pitch
        flank_fall=radial_depth*math.tan(math.radians(45))/pitch
        root_fraction=1-flank_rise-flank_fall-crest_fraction
        flank_a=root_fraction+flank_rise
        crest_start=flank_a+crest_fraction
    else:
        half_angle={'v':30,'metric':30,'unified':30,'pipe':27.5,'acme':14.5,'trapezoid':15}.get(profile_kind)
        if half_angle is None:
            raise ValueError(f'Unsupported thread profile: {profile_kind}')
        flank=radial_depth/(math.tan(math.radians(90-half_angle))*pitch)
        root_fraction=1-crest_fraction-2*flank
        flank_a=root_fraction+flank
        crest_start=flank_a+crest_fraction
    if minor <= 0 or root_fraction <= 1e-6 or crest_fraction >= .5:
        raise ValueError('Thread depth, pitch and truncations cannot form a separated V profile')
    a = root_fraction * 2 * math.pi
    b = flank_a * 2 * math.pi
    c = crest_start * 2 * math.pi

    def flank(start,end,r0,r1):
        points = []
        count = max(16,math.ceil(math.degrees(end-start)/2))
        for index in range(count+1):
            t = index/count
            theta = start+(end-start)*t
            radius = r0+(r1-r0)*t
            points.append((radius*math.cos(theta),radius*math.sin(theta),0))
        return Edge.make_spline(points)

    wire = Wire([
        Edge.make_circle(minor,start_angle=0,end_angle=math.degrees(a)),
        flank(a,b,minor,major),
        Edge.make_circle(major,start_angle=math.degrees(b),end_angle=math.degrees(c)),
        flank(c,2*math.pi,major,minor),
    ])
    return Face(wire)


def thread_solid(major_diameter,pitch,radial_depth,height,lefthand=False,profile_kind='v',starts=1):
    if not math.isfinite(height) or height <= 0:
        raise ValueError('Thread height must be positive and finite')
    if not isinstance(starts,int) or starts < 1 or starts > 4:
        raise ValueError('Thread starts must be an integer from 1 to 4')
    profile = thread_profile(major_diameter,pitch,radial_depth,profile_kind=profile_kind)
    angle = (-1 if lefthand else 1)*360*height/pitch
    solid = Solid.extrude_linear_with_rotation(profile,(0,0,0),(0,0,height),angle)
    for start in range(1,starts):
        additional=Solid.extrude_linear_with_rotation(profile,(0,0,0),(0,0,height),angle)
        solid=solid + Rot(0,0,360*start/starts)*additional
    if not solid.is_valid or len(solid.solids()) != 1:
        raise ValueError('Helical extrusion did not produce one valid solid')
    return solid


def tapered_pipe_thread(major_diameter,pitch,radial_depth,height,taper_reduction):
    """Build a conical pipe core with a swept, taper-following helical ridge."""
    if (not all(math.isfinite(v) and v > 0 for v in
                (major_diameter,pitch,radial_depth,height,taper_reduction))
            or major_diameter/2-radial_depth-taper_reduction <= 0):
        raise ValueError('Tapered thread dimensions must retain a positive core')
    end_margin=pitch*.35
    path_height=height-2*end_margin
    taper_angle=math.degrees(math.atan(taper_reduction/path_height))
    path=Helix(pitch,path_height,
               major_diameter/2-radial_depth/2-.05-taper_reduction*end_margin/height,
               center=(0,0,end_margin),cone_angle=-taper_angle)
    section=Plane(origin=path.start_point(),x_dir=(1,0,0),z_dir=path.tangent_at(0))*Rectangle(
        radial_depth+.1,pitch*.6
    )
    ridge=sweep(section,path,is_frenet=True)
    core=Cone(major_diameter/2-radial_depth+.02,
              major_diameter/2-radial_depth-taper_reduction+.02,height,
              align=(Align.CENTER,Align.CENTER,Align.MIN))
    # The small fuzzy tolerance closes the near-tangent seam between the swept
    # ridge and conical core while retaining a single, watertight BREP.
    solid=core.fuse(ridge,tol=.005)
    if not solid.is_valid or len(solid.solids()) != 1:
        raise ValueError('Tapered helical thread did not produce one valid solid')
    return solid


def spherical_cap(radius,height,z0=0):
    if not all(math.isfinite(v) and v > 0 for v in (radius,height)):
        raise ValueError('Head cap radius and height must be positive and finite')
    sphere_radius=(radius*radius+height*height)/(2*height)
    sphere_center=z0+height-sphere_radius
    sphere=Pos(0,0,sphere_center)*Sphere(sphere_radius)
    clip=Pos(0,0,z0)*Box(2*radius,2*radius,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
    return sphere & clip


def build_fastener_head(entry,p):
    """Reusable dimension-bound head profiles for common screw forms."""
    name=entry['variant'].removeprefix('draft-')
    required=('nominal diameter','shank length','head diameter','head height')
    if any(key not in p for key in required) or not all(
        math.isfinite(p[key]) and p[key] > 0 for key in p
    ):
        raise ValueError(f'{entry["id"]}: screw head dimensions must be positive and finite')
    diameter,length,head_diameter,head_height=(p[key] for key in required)
    if head_diameter <= diameter:
        raise ValueError(f'{entry["id"]}: head diameter must exceed the shank diameter')
    head_radius=head_diameter/2
    if name=='carriage-bolt':
        neck_width,neck_height=p['neck width'],p['neck height']
        if neck_width <= diameter or neck_height >= head_height:
            raise ValueError('Carriage bolt neck must exceed the shank and fit below its head')
        neck=Pos(0,0,-neck_height)*Box(
            neck_width,neck_width,neck_height,align=(Align.CENTER,Align.CENTER,Align.MIN)
        )
        shank=Pos(0,0,-neck_height)*Cylinder(
            diameter/2,length,align=(Align.CENTER,Align.CENTER,Align.MAX)
        )
        head=spherical_cap(head_radius,head_height)
        solid=neck+shank+head
        return solid,{**p,'head profile':'domed','neck width':neck_width}

    shank=Cylinder(diameter/2,length,align=(Align.CENTER,Align.CENTER,Align.MAX))
    if name in {'low-head-cap-screw','cheese-head-screw'}:
        head=Cylinder(head_radius,head_height,align=(Align.CENTER,Align.CENTER,Align.MIN))
    elif name=='flange-head-screw':
        flange_diameter,flange_thickness=p['flange diameter'],p['flange thickness']
        if flange_diameter <= head_diameter or flange_thickness >= head_height:
            raise ValueError('Flange must be wider than the head and fit beneath it')
        flange=Cylinder(flange_diameter/2,flange_thickness,align=(Align.CENTER,Align.CENTER,Align.MIN))
        upper=Pos(0,0,flange_thickness)*Cylinder(
            head_radius,head_height-flange_thickness,align=(Align.CENTER,Align.CENTER,Align.MIN)
        )
        head=flange+upper
    elif name=='round-head-screw':
        head=spherical_cap(head_radius,head_height)
    elif name in {'pan-head-screw','truss-head-screw'}:
        wall=max(.45,head_height*.35)
        cap_height=head_height-wall
        if cap_height <= 0:
            raise ValueError('Domed screw head needs positive crown height')
        wall_solid=Cylinder(head_radius,wall,align=(Align.CENTER,Align.CENTER,Align.MIN))
        crown=Pos(0,0,wall)*spherical_cap(head_radius,cap_height)
        head=wall_solid+crown
    elif name=='oval-head-screw':
        countersink_height=p['countersink height']
        if countersink_height <= 0 or countersink_height >= head_height:
            raise ValueError('Oval head countersink must fit within its total head height')
        countersink=Cone(diameter/2,head_radius,countersink_height,
                         align=(Align.CENTER,Align.CENTER,Align.MIN))
        crown=Pos(0,0,countersink_height)*spherical_cap(head_radius,head_height-countersink_height)
        head=countersink+crown
    else:
        raise ValueError(f'Unsupported screw-head profile: {name}')
    return shank+head,{**p,'head profile':name}


def build_fastener_drive(entry,p):
    """Build actual recessed drive geometry in a dimensioned screw head."""
    name=entry['variant'].removeprefix('draft-')
    diameter,height=p['head diameter'],p['head height']
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError(f'{entry["id"]}: drive dimensions must be positive and finite')
    depth=p['recess depth']
    if depth >= height:
        raise ValueError(f'{entry["id"]}: drive recess must retain a head floor')
    start=height-depth
    head=Cylinder(diameter/2,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
    if name=='slotted-drive':
        length,width=p['slot length'],p['slot width']
        if math.hypot(length,width) >= diameter or width >= length:
            raise ValueError('Screw slot must fit inside the head face')
        cutter=Pos(0,0,start)*Box(length,width,depth+.1,align=(Align.CENTER,Align.CENTER,Align.MIN))
    elif name in {'phillips-drive','pozidriv-drive'}:
        arm_length,arm_width=p['drive length'],p['drive width']
        if math.hypot(arm_length,arm_width) >= diameter or arm_width >= arm_length:
            raise ValueError('Cross drive arms must fit inside the head face')
        l,w=arm_length/2,arm_width/2
        points=[(-l,-w),(-w,-w),(-w,-l),(w,-l),(w,-w),(l,-w),
                (l,w),(w,w),(w,l),(-w,l),(-w,w),(-l,w)]
        bottom_scale=.55 if name=='phillips-drive' else .9
        bottom=Wire.make_polygon([(x*bottom_scale,y*bottom_scale,start) for x,y in points],close=True)
        top=Wire.make_polygon([(x,y,height+.1) for x,y in points],close=True)
        cutter=Solid.make_loft([bottom,top],ruled=True)
        if name=='pozidriv-drive':
            auxiliary=Rot(0,0,45)*(
                Box(arm_length*.58,arm_width*.55,depth*.48,
                    align=(Align.CENTER,Align.CENTER,Align.MIN))
                + Box(arm_width*.55,arm_length*.58,depth*.48,
                      align=(Align.CENTER,Align.CENTER,Align.MIN))
            )
            cutter+=Pos(0,0,height-depth*.48)*auxiliary
    elif name=='hex-socket-drive':
        across=p['socket across flats']
        if across*2/math.sqrt(3) >= diameter:
            raise ValueError('Drive socket must fit inside the head')
        profile=RegularPolygon(across/math.sqrt(3),6)
        cutter=Pos(0,0,start)*extrude(profile,amount=depth+.1)
    elif name in {'hexalobular-drive','tamper-resistant-hexalobular'}:
        outer=p['drive diameter']/2
        if outer*2 >= diameter:
            raise ValueError('Hexalobular drive must fit inside the head')
        points=[]
        # Smooth six-lobe illustrative profile, shared by regular and pinned
        # variants. No proprietary driver fit or standard tolerance is implied.
        for index in range(192):
            angle=2*math.pi*index/192
            radius=outer*(.89+.11*math.cos(6*angle))
            points.append((radius*math.cos(angle),radius*math.sin(angle)))
        cutter=Pos(0,0,start)*extrude(Polygon(*points),amount=depth+.1)
    elif name=='square-drive':
        width=p['drive width']
        if width*math.sqrt(2) >= diameter:
            raise ValueError('Square drive must fit inside the head')
        cutter=Pos(0,0,start)*Box(width,width,depth+.1,align=(Align.CENTER,Align.CENTER,Align.MIN))
    elif name=='spanner-drive':
        hole_diameter,spacing=p['hole diameter'],p['hole spacing']
        if spacing+hole_diameter >= diameter or spacing<=hole_diameter:
            raise ValueError('Spanner holes must fit inside the head face')
        cutter=Pos(-spacing/2,0,start)*Cylinder(hole_diameter/2,depth+.1,align=(Align.CENTER,Align.CENTER,Align.MIN))
        cutter+=Pos(spacing/2,0,start)*Cylinder(hole_diameter/2,depth+.1,align=(Align.CENTER,Align.CENTER,Align.MIN))
    else:
        raise ValueError(f'Unsupported screw drive: {name}')
    solid=head-cutter
    if name=='tamper-resistant-hexalobular':
        post_diameter=p['post diameter']
        if post_diameter >= p['drive diameter']*.78:
            raise ValueError('Security post must fit inside the socket recess')
        post=Pos(0,0,start)*Cylinder(post_diameter/2,depth,align=(Align.CENTER,Align.CENTER,Align.MIN))
        solid+=post
    if not solid.is_valid or len(solid.solids()) != 1:
        raise ValueError('Drive head did not produce one valid solid')
    return solid,{**p,'drive profile':name}


def annular_strip(inner_radius, outer_radius, thickness, height_at, *,
                  start_angle=0.0, sweep_angle=2*math.pi, closed=True, segments=192):
    """Sew a dimensioned annular strip from explicit triangular BREP faces.

    height_at maps the angular fraction to the bottom surface's Z coordinate.
    Circumferential sampling is explicit; this is a faceted approximation,
    not a claim of an analytic helical or sinusoidal BREP surface.
    """
    sections=[]
    count=segments if closed else segments+1
    for index in range(count):
        fraction=index/segments
        angle=start_angle+sweep_angle*fraction
        z=height_at(fraction)
        c,s=math.cos(angle),math.sin(angle)
        sections.append([(inner_radius*c,inner_radius*s,z),
                         (outer_radius*c,outer_radius*s,z),
                         (outer_radius*c,outer_radius*s,z+thickness),
                         (inner_radius*c,inner_radius*s,z+thickness)])
    faces=[]
    def triangle(a,b,c):
        faces.append(Face(Wire.make_polygon([a,b,c],close=True)))
    for index in range(segments):
        a=sections[index]; b=sections[(index+1)%count]
        for edge in range(4):
            nxt=(edge+1)%4
            triangle(a[edge],b[edge],b[nxt])
            triangle(a[edge],b[nxt],a[nxt])
    if not closed:
        a,b=sections[0],sections[-1]
        triangle(a[0],a[1],a[2]);triangle(a[0],a[2],a[3])
        triangle(b[2],b[1],b[0]);triangle(b[3],b[2],b[0])
    return Solid(Shell(faces))


def build_fastener_washer(entry,p):
    """Build dimension-bound spring, toothed, and shouldered washers."""
    name=entry['variant'].removeprefix('draft-')
    outer,inner,thickness=p['outer diameter'],p['inner diameter'],p['thickness']
    if not all(math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError('Washer dimensions must be positive and finite')
    if inner >= outer or thickness >= outer/2:
        raise ValueError(f'{entry["id"]}: washer bore and thickness must fit the outside diameter')
    zmin=(Align.CENTER,Align.CENTER,Align.MIN)
    if name=='split-lock-washer':
        gap,rise=p['split gap'],p['end rise']
        if gap>=inner:
            raise ValueError('Split gap must fit the washer bore')
        # Gap is the chord between the end faces at the inner radius.
        missing_angle=2*math.asin(gap/inner)
        solid=annular_strip(inner/2,outer/2,thickness,lambda t: rise*t,
                            start_angle=missing_angle/2,
                            sweep_angle=2*math.pi-missing_angle,closed=False)
    elif name=='tooth-lock-washer':
        teeth=int(p['tooth count'])
        height=p['tooth height']
        root=outer/2-height
        if teeth!=p['tooth count'] or not 4<=teeth<=96 or root<=inner/2:
            raise ValueError('Lock washer teeth must leave a positive annular root')
        points=[]
        for index in range(teeth*2):
            angle=2*math.pi*index/(teeth*2)
            radius=outer/2 if index%2==0 else root
            points.append((radius*math.cos(angle),radius*math.sin(angle)))
        face=Polygon(*points,align=None)
        solid=extrude(face,amount=thickness)-Cylinder(inner/2,thickness+2,align=zmin)
    elif name=='belleville-washer':
        dish_height=p['dish height']
        # Revolve the entire radial band. Thickness is axial sheet thickness;
        # dish height is the rise from the outer edge to the bore edge.
        profile=Face(Wire.make_polygon([
            (inner/2,0,dish_height),(outer/2,0,0),
            (outer/2,0,thickness),(inner/2,0,dish_height+thickness)
        ],close=True))
        solid=revolve(profile,axis=Axis.Z)
    elif name=='wave-washer':
        waves=int(p['wave count'])
        height=p['wave height']
        if waves!=p['wave count'] or not 3<=waves<=24:
            raise ValueError('Wave count must be an integer between 3 and 24')
        # Full annular band follows the wave, including both bore and rim.
        solid=annular_strip(inner/2,outer/2,thickness,
                            lambda t: height/2*(1-math.cos(2*math.pi*waves*t)),
                            segments=max(192,waves*48))
    elif name=='shoulder-washer':
        sleeve_diameter=p['sleeve diameter']
        sleeve_length=p['sleeve length']
        if sleeve_diameter<=inner or sleeve_diameter>=outer or sleeve_length<=thickness:
            raise ValueError('Shoulder sleeve must fit the flange and extend beyond its thickness')
        flange=Cylinder(outer/2,thickness,align=zmin)
        sleeve=Cylinder(sleeve_diameter/2,sleeve_length,align=zmin)
        bore=Cylinder(inner/2,sleeve_length+2,align=zmin)
        solid=(flange+sleeve)-bore
    else:
        raise ValueError(f'Unsupported washer profile: {name}')
    if not solid.is_valid or len(solid.solids())!=1:
        raise ValueError('Washer profile did not produce one valid solid')
    return solid,{**p,'washer profile':name,
                  'surface construction': ('sampled annular strip' if name in {'wave-washer','split-lock-washer'} else 'analytic'),
                  'thickness convention':'axial'}


def build_fastener_nut(entry,p):
    """Build illustrative, dimension-bound specialty nut bodies and bores."""
    name=entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(value) and value>0 for value in p.values()):
        raise ValueError(f'{entry["id"]}: nut dimensions must be positive and finite')
    bore_diameter=p['bore diameter']
    if name in {'jam-nut','coupling-nut','castle-nut','cap-nut'}:
        across=p['across flats']
        height=(p['thickness'] if name=='jam-nut' else
                p['length'] if name=='coupling-nut' else
                p['body height'] if name=='cap-nut' else p['nut height'])
        if bore_diameter>=across*.7:
            raise ValueError('Nut bore must retain a material wall inside the hex body')
        body=extrude(RegularPolygon(across/math.sqrt(3),6),amount=height)
        if name=='cap-nut':
            dome_height=p['cap height']
            if dome_height>=across/2:
                raise ValueError('Cap nut dome must fit above its hex body')
            cap=Pos(0,0,height)*spherical_cap(across/math.sqrt(3),dome_height)
            shell=body+cap
            blind_depth=height+dome_height-p['cap wall thickness']
            if blind_depth<=0:
                raise ValueError('Cap wall must leave a blind bore inside the dome')
            cutter=Cylinder(bore_diameter/2,blind_depth+0.01,
                             align=(Align.CENTER,Align.CENTER,Align.MIN))
            solid=shell-cutter
        elif name=='castle-nut':
            slots=int(p['slot count'])
            slot_width,slot_depth=p['slot width'],p['slot depth']
            if slots!=p['slot count'] or not 4<=slots<=12 or slot_width>=across/3 or slot_depth>=height:
                raise ValueError('Castle slots must fit the nut crown')
            radius=across/math.sqrt(3)
            cutter=None
            for index in range(slots):
                angle=360*index/slots
                slot_inner=bore_diameter/2-.1
                slot_outer=radius+.1
                slot=Rot(0,0,angle)*Pos((slot_inner+slot_outer)/2,0,height-slot_depth)*Box(
                    slot_outer-slot_inner,slot_width,slot_depth+.02,
                    align=(Align.CENTER,Align.CENTER,Align.MIN))
                cutter=slot if cutter is None else cutter+slot
            body=body-cutter
            solid=body-Cylinder(bore_diameter/2,height+2,align=(Align.CENTER,Align.CENTER,Align.MIN))
        else:
            solid=body-Cylinder(bore_diameter/2,height+2,align=(Align.CENTER,Align.CENTER,Align.MIN))
    elif name=='wing-nut':
        body_diameter,body_height=p['body diameter'],p['body height']
        span,width,wing_thickness=(p['wing span'],p['wing width'],p['wing thickness'])
        if bore_diameter>=body_diameter*.7 or span<=body_diameter or wing_thickness>=body_height:
            raise ValueError('Wing nut body, bore, and wings must nest')
        body=Cylinder(body_diameter/2,body_height,align=(Align.CENTER,Align.CENTER,Align.MIN))
        root=body_diameter/2*.78
        tip=span/2
        wing=Polygon((root,-width*.32),(tip-width*.55,-width/2),
                     (tip,0),(tip-width*.55,width/2),(root,width*.32),align=None)
        wings=extrude(wing,amount=wing_thickness)
        wings+=Rot(0,0,180)*extrude(wing,amount=wing_thickness)
        shell=body+Pos(0,0,(body_height-wing_thickness)/2)*wings
        solid=shell-Cylinder(bore_diameter/2,body_height+2,align=(Align.CENTER,Align.CENTER,Align.MIN))
    elif name=='t-nut':
        flange_diameter,flange_thickness=(p['flange diameter'],p['flange thickness'])
        barrel_diameter,barrel_length=(p['barrel diameter'],p['barrel length'])
        if bore_diameter>=barrel_diameter*.7 or barrel_diameter>=flange_diameter or barrel_length<=0:
            raise ValueError('T-nut barrel and bore must fit inside the flange')
        flange=Cylinder(flange_diameter/2,flange_thickness,align=(Align.CENTER,Align.CENTER,Align.MIN))
        barrel=Pos(0,0,flange_thickness)*Cylinder(
            barrel_diameter/2,barrel_length,align=(Align.CENTER,Align.CENTER,Align.MIN))
        solid=flange+barrel
        prong_length=p['prong length']
        if prong_length>=flange_diameter/3:
            raise ValueError('T-nut prongs must fit below the flange')
        for index in range(4):
            angle=90*index
            prong=Rot(0,0,angle)*Pos(flange_diameter*.39,0,-prong_length)*Box(
                prong_length,flange_thickness*.65,prong_length+0.02,
                align=(Align.CENTER,Align.CENTER,Align.MIN))
            solid+=prong
        cutter=Pos(0,0,-prong_length-1)*Cylinder(
            bore_diameter/2,flange_thickness+barrel_length+prong_length+2,
            align=(Align.CENTER,Align.CENTER,Align.MIN))
        solid=solid-cutter
    else:
        raise ValueError(f'Unsupported specialty nut: {name}')
    if not solid.is_valid or len(solid.solids())!=1:
        raise ValueError('Nut profile did not produce one valid solid')
    return solid,{**p,'nut profile':name,'bore is illustrative and unthreaded':True}


def thread_area(major_diameter,pitch,radial_depth,crest_fraction=.125):
    major,minor = major_diameter/2,major_diameter/2-radial_depth
    flank = radial_depth/(math.sqrt(3)*pitch)
    root = 1-crest_fraction-2*flank
    return math.pi*(root*minor**2+crest_fraction*major**2
                    +2*flank*(minor**2+minor*major+major**2)/3)


def tapped_coupon(p,blind=False):
    width,depth,thickness = p['plate width'],p['plate height'],p['plate thickness']
    major,pitch,h = p['major diameter'],p['pitch'],p['radial thread depth']
    if not all(math.isfinite(v) and v > 0 for v in p.values()) or major >= min(width,depth):
        raise ValueError('Tapped-hole dimensions must retain positive plate ligaments')
    stock = Box(width,depth,thickness,align=(Align.CENTER,Align.CENTER,Align.MIN))
    if blind:
        level = p['hole depth']
        if level >= thickness:
            raise ValueError('Blind thread must retain a floor')
        cutter = Pos(0,0,thickness-level)*thread_solid(major,pitch,h,level+pitch)
    else:
        cutter = Pos(0,0,-pitch)*thread_solid(major,pitch,h,thickness+2*pitch)
    return stock-cutter


def build_thread(entry,p):
    if entry['variant'] in HARDWARE_VARIANTS:
        return build_hardware(entry,p)
    name = entry['variant'].removeprefix('draft-')
    if entry['variant'] in FASTENER_DRIVE_VARIANTS:
        return build_fastener_drive(entry,p)
    if entry['variant'] in FASTENER_WASHER_VARIANTS:
        return build_fastener_washer(entry,p)
    if entry['variant'] in FASTENER_NUT_VARIANTS:
        return build_fastener_nut(entry,p)
    if entry['variant'] in FASTENER_HEAD_VARIANTS:
        return build_fastener_head(entry,p)
    profile_kinds={
        'metric-thread':'metric','fine-pitch-thread':'metric','unified-thread':'unified',
        'acme-thread':'acme','trapezoidal-thread':'trapezoid','square-thread':'square',
        'buttress-thread':'buttress','tapered-pipe-thread':'pipe',
        'parallel-pipe-thread':'pipe','round-thread':'round','multi-start-thread':'v',
        'thread-runout':'v','thread-chamfer':'v',
    }
    if name in profile_kinds:
        major,pitch,depth,height=(p[key] for key in ('major diameter','pitch','radial thread depth','length'))
        if not all(math.isfinite(v) and v > 0 for v in (major,pitch,depth,height)):
            raise ValueError('Thread dimensions must be positive and finite')
        starts=2 if name=='multi-start-thread' else 1
        minor=major/2-depth
        if name=='thread-chamfer':
            chamfer=p['chamfer length']
            if not math.isfinite(chamfer) or chamfer <= 0 or chamfer >= height:
                raise ValueError('Chamfer length must fit within thread length')
            core = Cone(minor,major/2,chamfer,align=(Align.CENTER,Align.CENTER,Align.MIN))
            core += Pos(0,0,chamfer-.05)*Cylinder(minor+.04,height-chamfer+.05,align=(Align.CENTER,Align.CENTER,Align.MIN))
            threaded = Pos(0,0,chamfer)*thread_solid(
                major,pitch,depth,height-chamfer,profile_kind=profile_kinds[name]
            )
            return core+threaded,{**p,'profile kind':profile_kinds[name],'starts':starts}
        if name=='tapered-pipe-thread':
            taper=p['taper reduction']
            solid=tapered_pipe_thread(major,pitch,depth,height,taper)
            return solid,{**p,'profile kind':profile_kinds[name],'starts':starts,
                          'taper diameter reduction':2*taper}
        solid=thread_solid(major,pitch,depth,height,profile_kind=profile_kinds[name],starts=starts)
        if name=='thread-runout':
            # End treatments apply to a supported screw body, so include the
            # cylindrical core before trimming the helical crest envelope.
            solid = solid + Cylinder(minor+.04,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
        if name=='thread-runout':
            runout=p['runout length']
            if not math.isfinite(runout) or runout <= 0 or runout*2 >= height:
                raise ValueError('Runout length must fit at both thread ends')
            core=Cylinder(minor+.04,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
            active=Pos(0,0,runout)*thread_solid(
                major,pitch,depth,height-2*runout,profile_kind=profile_kinds[name]
            )
            solid=core.fuse(active,tol=.005)
        return solid,{**p,'profile kind':profile_kinds[name],'starts':starts}
    if name in {'tapped-hole','blind-tapped-hole'}:
        return tapped_coupon(p,name=='blind-tapped-hole'),p
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError('Thread dimensions must be positive and finite')
    major,pitch,depth,height = (p[key] for key in ('major diameter','pitch','radial thread depth','length'))
    if name == 'internal-thread':
        if p['outer diameter'] <= major:
            raise ValueError('Internal thread must retain a surrounding wall')
        body = Cylinder(p['outer diameter']/2,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
        cutter = Pos(0,0,-pitch)*thread_solid(major,pitch,depth,height+2*pitch)
        return body-cutter,p
    return thread_solid(major,pitch,depth,height,name=='left-hand-thread'),p
