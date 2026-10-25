"""Snap, retention and mating features with explicit sample dimensions.

These are static geometric examples, not elastic or thermal process models.
"""
import math
from build123d import Align, Box, Compound, Cylinder, Polygon, Pos, Rot, Sphere, Torus, extrude
from fastener_hardware import annulus,cylinder

RETENTION_NAMES={
 'cantilever-snap-fit','annular-snap-fit','torsional-snap-fit','u-shaped-snap-fit',
 'latch','catch','lip-and-groove-joint','tongue-and-groove-joint-enclosure',
 'interlocking-tabs','crush-ribs','heat-stake','energy-director','retention-bump',
 'push-on-clip','spring-clip','cam-lock',
}
RETENTION_VARIANTS={'draft-'+n for n in RETENTION_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)
def box(x,y,z):return Box(x,y,z,align=ZMIN)


def build_retention(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('Retention dimensions must be positive and finite')
    meta={**p,'retention profile':name,'qualification':'illustrative nominal geometry; elastic deflection, forces and process behavior unverified'}
    if name in {'cantilever-snap-fit','torsional-snap-fit','u-shaped-snap-fit','latch'}:
        length,width,t,hook,base,stand=(p[k] for k in ('arm length','arm width','arm thickness','hook height','base thickness','stand height'))
        if width>=length/2 or hook>=length/4 or t>=stand/2:raise ValueError('Snap arm requires a slender beam and an under-arm gap')
        support=box(width*3,width*4,base)
        if name=='u-shaped-snap-fit':
            spacing=width*2
            support+=Pos(0,-spacing/2,base)*box(t,width,stand+t)
            beam1=Pos(length/2,-spacing/2,base+stand)*box(length,width,t)
            beam2=Pos(length/2,spacing/2,base+stand)*box(length,width,t)
            bridge=Pos(length-t/2,0,base+stand)*box(t,spacing+width,t)
            free_x=0
            hook_piece=Pos(free_x+hook/2,spacing/2,base+stand+t)*box(hook,width,hook)
            solid=support+beam1+beam2+bridge+hook_piece
            meta['load path']='one anchored limb, end bridge, returning free limb with hook'
        elif name=='torsional-snap-fit':
            axis_z=base+stand
            span=width*3
            for y in (-span/2,span/2):support+=Pos(0,y,base)*box(width,t,stand+t)
            torsion=Pos(0,-span/2,axis_z)*Rot(-90,0,0)*cylinder(t,span)
            lever=Pos(length/2,0,axis_z-t/2)*box(length,width,t)
            hook_piece=Pos(length-hook/2,0,axis_z+t/2)*box(hook,width,hook)
            solid=support+torsion+lever+hook_piece
            meta['load path']='lever rotates about transverse torsion bar held by two supports'
        else:
            support+=Pos(0,0,base)*box(t,width,stand+t)
            beam=Pos(length/2,0,base+stand)*box(length,width,t)
            # A triangular lead-in ramp and a vertical retention face.
            embed=min(.05,t*.05)
            profile=Polygon((length-hook,0),(length,hook+embed),(length,0),align=None)
            catch=Pos(0,width/2,base+stand+t-embed)*Rot(90,0,0)*extrude(profile,amount=width)
            solid=support+beam+catch
            if name=='latch':solid+=Pos(length*.5,0,base+stand+t)*box(width,width,t)
            meta['load path']='fixed root and flexible cantilever with a ramped retention hook'
        return solid,meta
    if name=='catch':
        w,d,t,overhang,h=(p[k] for k in ('width','depth','wall thickness','overhang','height'))
        if overhang>=d or 2*t>=h:raise ValueError('Catch must leave an undercut beneath its lip')
        solid=box(w,d,t)+Pos(0,d/2-t/2,t)*box(w,t,h-t)
        solid+=Pos(0,d/2-overhang/2,h-t)*box(w,overhang,t)
        return solid,meta
    if name=='annular-snap-fit':
        d,h,wall,bead,c=(p[k] for k in ('plug diameter','length','wall thickness','bead radius','clearance'))
        if bead>=wall or c>=bead/2 or h<=6*bead:raise ValueError('Annular snap requires a bead, retaining walls and radial clearance')
        plug=cylinder(d,h)
        plug+=Pos(0,0,h*.55)*Torus(d/2,bead)
        cap=annulus(d+2*(wall+bead+c),d+2*c,h)
        cap-=Pos(0,0,h*.55-bead-c)*cylinder(d+2*(bead+c),2*(bead+c))
        return Compound(children=[plug,cap]),{**meta,'clearance convention':'radial at plug and retaining bead','assembly state':'seated; insertion deflection not modeled'}
    if name in {'lip-and-groove-joint','tongue-and-groove-joint-enclosure'}:
        w,d,t,lip,engagement,c=(p[k] for k in ('width','depth','wall thickness','tongue thickness','engagement','clearance'))
        if min(w,d)<=4*t+2*lip+4*c or lip>=t or c>=lip/2:raise ValueError('Mating lips and grooves must retain surrounding walls')
        if name=='lip-and-groove-joint':
            base=box(w,d,t)
            ring=box(w-2*t,d-2*t,engagement)-box(w-2*(t+lip),d-2*(t+lip),engagement+1)
            base+=Pos(0,0,t)*ring
            cover=Pos(0,0,t+c)*box(w,d,engagement+t)
            groove=box(w-2*t+2*c,d-2*t+2*c,engagement+c)-box(w-2*(t+lip)-2*c,d-2*(t+lip)-2*c,engagement+c+1)
            cover-=Pos(0,0,t+c-.01)*groove
            # Central cavity prevents the cover from filling the inner tray.
            cover-=Pos(0,0,t+c-.01)*box(w-2*(t+lip)-2*c,d-2*(t+lip)-2*c,engagement)
        else:
            base=box(w,d,t)+Pos(0,0,t)*box(w,lip,engagement)
            cover=Pos(0,0,t+c)*box(w,d,engagement+t)
            cover-=Pos(0,0,t+c-.01)*box(w+2,lip+2*c,engagement+c)
        return Compound(children=[base,cover]),{**meta,'clearance convention':'per side at tongue and groove'}
    if name=='interlocking-tabs':
        width,length,t,n,c=(p[k] for k in ('width','length','thickness','tab count','clearance'))
        if n!=int(n) or not 2<=n<=12 or c>=width/(8*n):raise ValueError('Interlocking tabs need integer repeats and narrow clearance')
        n=int(n);pitch=width/n;overlap=length/4
        left=Pos(-length/2-overlap/2,0,0)*box(length-overlap,width,t)
        right=Pos(length/2+overlap/2,0,0)*box(length-overlap,width,t)
        for i in range(n):
            y=-width/2+(i+.5)*pitch
            if i%2==0:left+=Pos(0,y,0)*box(2*overlap,pitch-c,t)
            else:right+=Pos(0,y,0)*box(2*overlap,pitch-c,t)
        return Compound(children=[left,right]),{**meta,'clearance convention':'lateral gap between neighboring tabs'}
    if name=='crush-ribs':
        d,h,rib,n=(p[k] for k in ('post diameter','length','rib height','rib count'))
        if n!=int(n) or not 3<=n<=16 or rib>=d/8:raise ValueError('Crush ribs must be shallow and separated')
        solid=cylinder(d,h)
        for i in range(int(n)):
            profile=Polygon((d/2-rib, -rib),(d/2+rib,0),(d/2-rib,rib),align=None)
            solid+=Rot(0,0,360*i/n)*extrude(profile,amount=h)
        return solid,{**meta,'example':'undeformed sacrificial axial ribs; compression not simulated'}
    if name=='heat-stake':
        d,h,head,t,c=(p[k] for k in ('post diameter','post height','head diameter','plate thickness','clearance'))
        if head<=d+2*c or h<=t+2*c:raise ValueError('Staked head must overlap the clearance hole and retain plate thickness')
        base=box(head*2,head*2,t)+Pos(0,0,t)*cylinder(d,h)
        # A simple formed button head illustrates the final state only.
        base+=Pos(0,0,t+h)*cylinder(head,t/2)
        plate=Pos(0,0,2*t+c)*box(head*2,head*2,h-t-2*c)
        plate-=Pos(0,0,2*t)*cylinder(d+2*c,h)
        return Compound(children=[base,plate]),{**meta,'example':'formed stake head; no heating, material flow or process prediction','clearance convention':'radial at post; axial below formed head'}
    if name=='energy-director':
        length,width,t,height=(p[k] for k in ('length','width','base thickness','ridge height'))
        if 2*height>=width:raise ValueError('Triangular energy director must fit the welding land')
        profile=Polygon((-height,0),(height,0),(0,height),align=None)
        ridge=Pos(0,length/2,t)*Rot(90,0,0)*extrude(profile,amount=length)
        return box(width,length,t)+ridge,{**meta,'example':'triangular ultrasonic welding ridge before collapse'}
    if name=='retention-bump':
        length,width,t,r=(p[k] for k in ('length','width','thickness','bump radius'))
        if 2*r>=min(length,width):raise ValueError('Retention bump must fit its panel')
        cap=Pos(0,0,t)*Sphere(r)-Pos(0,0,t-2*r)*box(2*r+2,2*r+2,2*r)
        return box(length,width,t)+cap,{**meta,'example':'hemispherical local interference feature; mating deflection not modeled'}
    if name in {'push-on-clip','spring-clip'}:
        outer,inner,t,gap=(p[k] for k in ('outer diameter','inner diameter','thickness','opening'))
        if inner>=outer-2*t or gap>=inner or t>=inner/3:raise ValueError('Spring clip requires retained ring material and an opening')
        ring=annulus(outer,inner,t)
        if name=='spring-clip':
            ring-=Pos(outer/2,0,-1)*box(outer,gap,t+2)
            # Two tangential return lips flank the open mouth.
            for y in (-gap/2-t/2,gap/2+t/2):ring+=Pos(outer/2-t,y,0)*box(t*2,t,t)
        else:
            count=6;root=inner/2;tip=root-gap
            if tip<=t:raise ValueError('Push-on fingers must leave a central opening')
            for i in range(count):
                profile=Polygon((root+t,-t),(root+t,t),(tip,0),align=None)
                ring+=Rot(0,0,360*i/count)*extrude(profile,amount=t)
        return ring,{**meta,'example':'unloaded spring clip; elastic response not modeled'}
    if name=='cam-lock':
        r,e,pin,t,c=(p[k] for k in ('cam radius','eccentricity','pin diameter','thickness','clearance'))
        if e+pin/2+c>=r or c>=pin/4:raise ValueError('Eccentric pivot must lie inside the cam with clearance')
        cam=Pos(e,0,0)*cylinder(2*r,t)-Pos(0,0,-1)*cylinder(pin+2*c,t+2)
        shaft=Pos(0,0,-t/2)*cylinder(pin,2*t)
        follower=Pos(e+r+c+t/2,0,0)*box(t,2*r,t)
        return Compound(children=[cam,shaft,follower]),{**meta,'axis':'Z at origin; cam center offset in X','clearance convention':'radial pivot gap and cam/follower gap'}
    raise ValueError(f'Unsupported retention feature {name}')
