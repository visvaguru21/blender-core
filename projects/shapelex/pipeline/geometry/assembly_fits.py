"""Fits and locating joints; nominal geometry and tolerance limits stay separate."""
import math
from build123d import Align, Box, Compound, Cylinder, Polygon, Pos, Rot, Sphere, extrude
from fastener_hardware import annulus, cylinder

FIT_NAMES={'press-fit','clearance-fit','transition-fit','slip-fit','friction-fit',
           'keyed-fit','alignment-pins','tab-and-slot','dovetail-slide',
           'bayonet-mount','threaded-joint','magnetic-joint'}
FIT_VARIANTS={'draft-'+n for n in FIT_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def box(x,y,z):return Box(x,y,z,align=ZMIN)


def tolerance_limits(p,name):
    hole_min,hole_max,shaft_min,shaft_max=(p[k] for k in ('hole minimum','hole maximum','shaft minimum','shaft maximum'))
    if hole_max<hole_min or shaft_max<shaft_min:raise ValueError('Minimum fit limits must not exceed maximum limits')
    minimum=hole_min-shaft_max;maximum=hole_max-shaft_min
    if name in {'press-fit','friction-fit'} and maximum>=0:
        raise ValueError('Interference-fit illustration requires interference across the complete tolerance range')
    if name in {'clearance-fit','slip-fit'} and minimum<=0:
        raise ValueError('Clearance-fit illustration requires positive clearance across the complete tolerance range')
    if name=='transition-fit' and not minimum<0<maximum:
        raise ValueError('Transition-fit limits must allow both clearance and interference')
    return {'minimum diametral clearance':minimum,'maximum diametral clearance':maximum,
            'hole nominal diameter':(hole_min+hole_max)/2,'shaft nominal diameter':(shaft_min+shaft_max)/2,
            'fit classification':'transition' if minimum<0<maximum else 'interference' if maximum<0 else 'clearance',
            'limits source':'illustrative authored limits; no ISO or ANSI fit class assigned'}


def build_fit(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('Fit sample dimensions must be positive and finite')
    meta={**p,'fit profile':name,'qualification':'nominal illustration; physical retention and assembly forces unverified'}
    if name in {'press-fit','clearance-fit','transition-fit','slip-fit','friction-fit'}:
        limits=tolerance_limits(p,name)
        outer,height,length,gap=(p[k] for k in ('sleeve diameter','sleeve length','shaft length','display gap'))
        if outer<=p['hole maximum']+2:raise ValueError('Fit sleeve must retain a visible wall')
        sleeve=annulus(outer,limits['hole nominal diameter'],height)
        shaft=Pos(0,0,height+gap)*cylinder(limits['shaft nominal diameter'],length)
        return Compound(children=[sleeve,shaft]),{**meta,**limits,'assembly state':'exploded along Z to avoid depicting rigid interpenetration','component roles':['sleeve','shaft'],'clearance convention':'diametral tolerance limits'}
    if name=='keyed-fit':
        d,length,c,flat=(p[k] for k in ('diameter','length','clearance','flat depth'))
        if flat>=d/2 or c>=flat/2:raise ValueError('D-flat must leave a shaft and keyed clearance')
        shaft=cylinder(d,length)-Pos(d/2-flat+(d+2)/2,0,-1)*box(d+2,d+2,length+2)
        # The mating opening is enlarged in radius and at the flat separately.
        opening=cylinder(d+2*c,length)-Pos(d/2-flat+c+(d+2)/2,0,-1)*box(d+2,d+2,length+2)
        sleeve=cylinder(p['sleeve diameter'],length)-opening
        if p['sleeve diameter']<=d+2*c+2:raise ValueError('Keyed sleeve needs a wall outside the socket')
        shaft=Pos(0,0,p['extension'])*shaft
        return Compound(children=[sleeve,shaft]),{**meta,'axis':'Z','clearance convention':'radial at arc; normal at flat'}
    if name=='alignment-pins':
        w,d,t,pin,c,spacing,gap=(p[k] for k in ('plate width','plate depth','plate thickness','pin diameter','clearance','pin spacing','display gap'))
        if spacing+pin+2*c>=w or pin+2*c>=d or gap>=t:raise ValueError('Alignment pins must fit the plates and retain engaged length')
        base=box(w,d,t);lid=Pos(0,0,t+gap)*box(w,d,t)
        for x in (-spacing/2,spacing/2):
            base+=Pos(x,0,t)*cylinder(pin,t)
            lid-=Pos(x,0,t+gap-1)*cylinder(pin+2*c,t+2)
        return Compound(children=[base,lid]),{**meta,'clearance convention':'radial','component roles':['plate with pins','locating plate']}
    if name=='tab-and-slot':
        w,d,t,tw,tl,c=(p[k] for k in ('plate width','plate depth','plate thickness','tab width','tab length','clearance'))
        if tw+2*c>=w or tl<=t or c>=t/2:raise ValueError('Tab must fit its slot and extend through the plate')
        receiver=box(w,d,t)-Pos(0,0,-1)*box(tw+2*c,t+2*c,t+2)
        tab=Pos(0,0,-tl/2)*box(tw,t,tl)
        tab+=Pos(0,0,-tl/2-t)*box(w,t,t+.01)
        return Compound(children=[receiver,tab]),{**meta,'clearance convention':'per side of rectangular slot'}
    if name=='dovetail-slide':
        root,top,h,length,wall,c=(p[k] for k in ('root width','tip width','tail height','length','wall thickness','clearance'))
        if top<=root or c>=wall/2:raise ValueError('Dovetail must widen into the socket and retain a socket wall')
        # Sketch XY, then rotate: extrusion is along -Y; sketch height becomes Z.
        profile=Polygon((-root/2,0),(root/2,0),(top/2,h),(-top/2,h),align=None)
        cutter_profile=Polygon((-root/2-c,-c),(root/2+c,-c),(top/2+c,h+c),(-top/2-c,h+c),align=None)
        tail=Pos(0,length/2,wall+c)*Rot(90,0,0)*extrude(profile,amount=length)
        socket=box(top+2*(wall+c),length,h+2*(wall+c))
        cutter=Pos(0,length/2+1,wall+c)*Rot(90,0,0)*extrude(cutter_profile,amount=length+2)
        socket-=cutter
        # Open the narrow throat through the top rather than trapping the tail.
        # In this orientation the wider end is at the top, so the throat is below.
        socket-=Pos(0,0,-1)*box(root+2*c,length+2,wall+1)
        tail=Pos(0,p['extension'],0)*tail
        return Compound(children=[socket,tail]),{**meta,'axis':'Y','clearance convention':'horizontal side and vertical end offsets; not a normal-offset tolerance'}
    if name=='bayonet-mount':
        d,wall,h,c,pin,slot_height,angle=(p[k] for k in ('plug diameter','wall thickness','length','clearance','pin diameter','slot height','turn angle'))
        if not 15<=angle<=80 or pin+2*c>=slot_height or slot_height>=h/2 or c>=wall/2:raise ValueError('Bayonet channels must retain a sleeve wall and fit their pins')
        outer=d+2*c+2*wall
        sleeve=annulus(outer,d+2*c,h)
        plug=cylinder(d,h)
        pin_z=h-slot_height
        for degrees in (0,180):
            # Vertical insertion channel, then tangential turn channel. A sector
            # cut makes the latter follow the circular wall rather than a box.
            slot=Rot(0,0,degrees)*Pos(outer/2,0,pin_z)*box(outer,pin+2*c,slot_height+1)
            sleeve-=slot
            steps=24
            sweep=math.radians(angle)
            inner_r=d/2-1;outer_r=outer/2+1
            pts=[(outer_r*math.cos(sweep*i/steps),outer_r*math.sin(sweep*i/steps)) for i in range(steps+1)]
            pts += [(inner_r*math.cos(sweep*i/steps),inner_r*math.sin(sweep*i/steps)) for i in reversed(range(steps+1))]
            channel=Rot(0,0,degrees)*Pos(0,0,pin_z-(pin/2+c))*extrude(Polygon(*pts,align=None),amount=pin+2*c)
            sleeve-=channel
            peg=Rot(0,0,degrees+angle*.6)*Pos(d/2-pin/2,0,pin_z)*Rot(0,90,0)*cylinder(pin,wall+c+pin/2)
            plug+=peg
        return Compound(children=[sleeve,plug]),{**meta,'assembly state':'pins partway along the turn channel','clearance convention':'radial plug gap and per-side pin-channel gap'}
    if name=='threaded-joint':
        from helical_threads import thread_solid
        d,pitch,depth,length,c,wall=(p[k] for k in ('major diameter','pitch','thread depth','length','clearance','wall thickness'))
        if c>=min(depth/3,pitch/8) or wall<=depth or depth>=d/4:raise ValueError('Threaded pair must retain thread engagement and a nut wall')
        male=thread_solid(d,pitch,depth,length)
        # Cut a matched helical negative with a radial allowance. No fictional
        # smooth cylindrical hole is used as an internal thread.
        cutter=thread_solid(d+2*c,pitch,depth,length)
        female=cylinder(d+2*wall,length)-cutter
        male=Pos(0,0,length+p['display gap'])*male
        return Compound(children=[female,male]),{**meta,'assembly state':'exploded along Z','clearance convention':'radial thread allowance; flank fit not certified'}
    if name=='magnetic-joint':
        w,d,t,md,mh,c,gap=(p[k] for k in ('plate width','plate depth','plate thickness','magnet diameter','magnet thickness','clearance','gap'))
        if md+2*c>=min(w,d) or mh+c>=t:raise ValueError('Magnet pockets need a bottom and side wall')
        bottom=box(w,d,t)-Pos(0,0,t-mh-c)*cylinder(md+2*c,mh+c+1)
        lower_magnet=Pos(0,0,t-mh)*cylinder(md,mh)
        upper=Pos(0,0,t+gap)*box(w,d,t)-Pos(0,0,t+gap-1)*cylinder(md+2*c,mh+c+1)
        upper_magnet=Pos(0,0,t+gap)*cylinder(md,mh)
        return Compound(children=[bottom,lower_magnet,upper,upper_magnet]),{**meta,'component roles':['lower plate','lower magnet','upper plate','upper magnet'],'magnetic force':'not predicted','clearance convention':'radial pocket clearance and axial pocket depth allowance'}
    raise ValueError(f'Unsupported fit illustration {name}')
