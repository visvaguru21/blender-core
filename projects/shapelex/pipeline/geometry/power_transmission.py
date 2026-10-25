"""Illustrative power-transmission parts; tooth contact and motion are unqualified."""
import math

from build123d import Align, Box, Compound, Cone, Cylinder, Pos, Polygon, RegularPolygon, Sphere, Torus, Rot, Solid, extrude


POWER_NAMES = {
    'shaft-shoulder','woodruff-key','gib-head-key','splined-shaft','involute-spline','serration',
    'tapered-shaft','helical-gear','herringbone-gear','bevel-gear','spiral-bevel-gear','miter-gear',
    'worm','worm-wheel','internal-gear','planetary-gear-set','ratchet-and-pawl','sprocket',
    'v-belt-pulley','timing-pulley','flat-pulley','idler-pulley','plate-cam','eccentric','crank',
    'flywheel','jaw-coupling','universal-joint','geneva-drive',
}
POWER_VARIANTS = {'draft-' + name for name in POWER_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def cylinder(diameter,height,x=0,y=0,z=0):
    return Pos(x,y,z)*Cylinder(diameter/2,height,align=ZMIN)


def block(x,y,z,px=0,py=0,pz=0):
    return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def gear_profile(teeth,module,thickness,phase=0):
    if teeth < 8 or teeth > 80 or module <= 0 or thickness <= 0:
        raise ValueError('gear needs 8–80 teeth and positive module and thickness')
    root=module*(teeth/2-1.25)
    outer=module*(teeth/2+1)
    if root<=module: raise ValueError('gear root diameter must remain positive')
    points=[]
    for tooth in range(teeth):
        center=2*math.pi*tooth/teeth+phase
        tooth_points=[]
        for frac,radius in ((-.5,root),(-.25,root),(-.15,outer),(.15,outer),(.25,root),(.5,root)):
            angle=center+frac*2*math.pi/teeth
            tooth_points.append((radius*math.cos(angle),radius*math.sin(angle)))
        points.extend(tooth_points if tooth == 0 else tooth_points[1:])
    return Polygon(*points,align=None)


def gear(teeth,module,thickness,phase=0):
    return extrude(gear_profile(teeth,module,thickness,phase),amount=thickness)


def _build_power_transmission(entry,p):
    name=entry['variant'].removeprefix('draft-')
    if name not in POWER_NAMES: raise ValueError(f'unsupported power-transmission feature: {name}')
    if not all(math.isfinite(v) and v>0 for v in p.values()): raise ValueError('dimensions must be positive and finite')
    diameter=p.get('diameter',p.get('outer diameter',30.0))
    length=p.get('shaft length',p.get('part length',30.0))
    module=p.get('module',2.0)
    teeth=int(p.get('tooth count',p.get('teeth',20)))
    thickness=p.get('face width',p.get('thickness',8.0))
    meta={**p,'qualification':'illustrative nominal geometry; tooth contact, strength, backlash, lubrication and motion are not modeled'}

    if name=='shaft-shoulder':
        small=p.get('small diameter',diameter*.7); shoulder=p.get('shoulder diameter',diameter*1.3)
        return cylinder(small,length*.35)+Pos(0,0,length*.35)*cylinder(shoulder,length*.3)+Pos(0,0,length*.65)*cylinder(small,length*.35),meta
    if name in {'woodruff-key','gib-head-key'}:
        shaft=cylinder(diameter,length)
        key_w=p.get('key width',diameter*.25); key_l=p.get('key length',length*.35)
        if name=='woodruff-key': key=Pos(0,0,length*.35)*Cylinder(key_w/2,key_l,align=ZMIN)
        else:
            outline=Polygon((-key_w/2,0),(key_w/2,0),(key_w*.35,key_l),(-key_w*.35,key_l),align=None)
            key=Pos(0,0,length*.35)*extrude(outline,amount=key_w*.35)
        key=Pos(diameter/2,0,0)*key
        return Compound(children=[shaft-key,Pos(diameter,0,0)*key]),{**meta,'assembly state':'key displayed radially outside its matching shaft recess'}
    if name in {'splined-shaft','involute-spline','serration'}:
        count=int(p.get('tooth count',p.get('spline count',12)))
        root=cylinder(diameter,length)
        depth=p.get('tooth depth',1.5)
        for i in range(count):
            rib=Pos(0,0,0)*Rot(0,0,360*i/count)*block(depth,diameter*math.pi/count*.65,length,px=diameter/2-depth/2)
            root+=rib
        return root,{**meta,'spline or serration count':count}
    if name in {'tapered-shaft','bevel-gear','spiral-bevel-gear','miter-gear'}:
        small=p.get('small diameter',diameter*.55)
        cone=Cone(diameter/2,small/2,length if name=='tapered-shaft' else thickness,align=ZMIN)
        if name=='tapered-shaft': return cone,meta
        return cone+gear(max(8,teeth),module,thickness),{**meta,'nominal tooth count':teeth}
    if name in {'helical-gear','herringbone-gear'}:
        angle=p.get('helix angle',20)
        twist=math.degrees(thickness*math.tan(math.radians(angle))/(module*teeth/2))
        profile=gear_profile(teeth,module,thickness).face()
        if name=='helical-gear':shape=Solid.extrude_linear_with_rotation(profile,(0,0,0),(0,0,thickness),twist)
        else:
            lower=Solid.extrude_linear_with_rotation(profile,(0,0,0),(0,0,thickness/2),twist/2)
            upper=Pos(0,0,thickness/2)*Rot(0,0,twist/2)*Solid.extrude_linear_with_rotation(profile,(0,0,0),(0,0,thickness/2),-twist/2)
            shape=lower+upper
        return shape,{**meta,'helix angle':angle,'tooth form':'continuous helical extrusion of simplified polygonal teeth; involute contact not qualified'}
    if name=='worm':
        from helical_threads import thread_solid
        pitch=p.get('pitch',4.0)
        return thread_solid(diameter,pitch,min(pitch*.3,diameter*.1),length,profile_kind='trapezoid'),{**meta,'ridge form':'continuous helical trapezoidal thread; mating contact unqualified'}
    if name=='worm-wheel':
        wheel=gear(teeth,module,thickness)
        bore=cylinder(p.get('bore diameter',module*3),thickness+2,z=-1)
        return wheel-bore,{**meta,'nominal worm contact': 'unverified'}
    if name=='internal-gear':
        outer=module*(teeth/2+3)
        ring=cylinder(outer*2,thickness)-Pos(0,0,-1)*gear(teeth,module,thickness+2)
        return ring,{**meta,'internal tooth count':teeth,'tooth form':'internal complement of simplified polygonal teeth'}
    if name=='planetary-gear-set':
        sun_n=int(p.get('sun teeth',12)); planet_n=int(p.get('planet teeth',12)); count=int(p.get('planet count',3))
        sun=gear(sun_n,module,thickness)
        orbit=module*(sun_n+planet_n)/2
        planets=[]
        for i in range(count):
            angle=2*math.pi*i/count
            planets.append(Pos(orbit*math.cos(angle),orbit*math.sin(angle),thickness+module)*gear(planet_n,module,thickness))
        ring_r=module*(sun_n+2*planet_n)/2
        ring=cylinder((ring_r+module*3)*2,thickness)-Pos(0,0,-1)*gear(sun_n+2*planet_n,module,thickness+2)
        return Compound(children=[sun,ring,*planets]),{**meta,'planet count':count,'center distance':orbit,'assembly state':'planets exploded axially; mesh engagement unqualified'}
    if name in {'ratchet-and-pawl','sprocket'}:
        count=int(p.get('tooth count',p.get('teeth',16)))
        wheel=gear(count,module if name=='sprocket' else p.get('module',1.6),thickness)
        if name=='sprocket':
            wheel-=cylinder(p.get('bore diameter',8),thickness+2,z=-1)
            return wheel,{**meta,'chain pitch':p.get('pitch',9.525),'tooth count':count}
        outer=module*(count/2+1);plen=module*count*.38
        pawl=Pos(outer+module,0,thickness/2)*extrude(Polygon((0,0),(plen,thickness*.25),(plen,-thickness*.25),align=None),amount=thickness*.3)
        return Compound(children=[wheel,pawl]),{**meta,'ratchet tooth count':count,'assembly state':'pawl disengaged for display'}
    if name in {'v-belt-pulley','timing-pulley','flat-pulley','idler-pulley'}:
        width=p.get('face width',12.0); outer=cylinder(diameter,width)
        bore=p.get('bore diameter',8.0)
        if name=='v-belt-pulley':
            groove=Torus(diameter*.43,2.0)
            outer-=Pos(0,0,width*.55)*groove
        elif name=='timing-pulley':
            count=int(p.get('tooth count',20)); root_d=diameter-2*min(2.0,p.get('pitch',2.0))
            outer=cylinder(root_d,width)
            for i in range(count):
                a=2*math.pi*i/count
                outer+=Pos((diameter/2-1.1)*math.cos(a),(diameter/2-1.1)*math.sin(a),0)*cylinder(2.2,width)
        elif name=='idler-pulley':
            outer+=Pos(0,0,width*.25)*cylinder(diameter*1.1,width*.5)
        return outer-cylinder(bore,width+2,z=-1),{**meta,'pulley type':name}
    if name in {'plate-cam','eccentric'}:
        eccentricity=p.get('eccentricity',4.0)
        cam=Pos(eccentricity,0,0)*Cylinder(diameter/2,thickness,align=ZMIN)
        if name=='plate-cam':
            lobe=Pos(-diameter*.18,diameter*.12,thickness*.35)*Sphere(diameter*.3)
            cam+=lobe
        return cam,{**meta,'eccentricity':eccentricity}
    if name=='crank':
        shaft=cylinder(p.get('shaft diameter',10),length)
        arm=Pos(diameter*.45,0,length*.75)*block(diameter,thickness,thickness)
        pin=Pos(diameter*.9,0,length*.75)*cylinder(p.get('pin diameter',8),thickness)
        return shaft+arm+pin,meta
    if name=='flywheel':
        wheel=cylinder(diameter,thickness)-cylinder(p.get('bore diameter',10),thickness+2,z=-1)
        hub=Pos(0,0,thickness)*cylinder(diameter*.3,thickness*.5)
        return wheel+hub,meta
    if name=='jaw-coupling':
        d=p.get('coupling diameter',diameter)
        hub_a=cylinder(d,thickness)-cylinder(p.get('bore diameter',8),thickness+2,z=-1)
        for i in range(3):hub_a+=Rot(0,0,120*i)*block(d*.2,d*.16,2,px=d*.3,pz=thickness-.05)
        spacer=Pos(0,0,thickness+4)*cylinder(d*.72,2)
        hub_b=Pos(0,0,thickness*2+12)*Rot(180,0,60)*hub_a
        return Compound(children=[hub_a,hub_b,spacer]),{**meta,'assembly parts':3,'assembly state':'exploded jaws and central spider'}
    if name=='universal-joint':
        d=p.get('shaft diameter',10)
        yoke1=block(d*2,d,d*2)-block(d,d+2,d*1.5,pz=d*.6)
        yoke2=Pos(0,0,d*5)*Rot(0,p.get('angle',30),90)*yoke1
        spider=block(d*2,d*.45,d*.45,pz=d*3)+Rot(0,0,90)*block(d*2,d*.45,d*.45,pz=d*3)
        return Compound(children=[yoke1,yoke2,spider]),{**meta,'operating angle':p.get('angle',30),'assembly state':'exploded forks and cross; motion unqualified'}
    if name=='geneva-drive':
        slots=int(p.get('slot count',4)); wheel_r=diameter/2
        wheel=cylinder(diameter,thickness)
        for i in range(slots):
            cutter=Rot(0,0,360*i/slots)*Pos(wheel_r*.8,0,-1)*block(wheel_r*.9,max(2,module),thickness+2)
            wheel-=cutter
        center=wheel_r*2.1
        driver=Pos(center,0,0)*cylinder(wheel_r,thickness)
        pin=Pos(center-wheel_r*.25,0,thickness-.05)*cylinder(module,thickness*.5)
        return Compound(children=[wheel,driver+pin]),{**meta,'slot count':slots,'assembly state':'separated slotted wheel and drive pin'}
    raise ValueError(f'no power-transmission builder for {name}')


def build_power_transmission(entry,p):
    shape,meta=_build_power_transmission(entry,p)
    if entry['id'] in {'helical-gear','herringbone-gear','worm'}:
        # Helical faces need explicit export tolerances; premeshing alone can
        # be replaced by the STL writer's relative deflection settings.
        meta.update({'mesh tolerance':.0005,'mesh angular tolerance':.03})
    return shape,meta
