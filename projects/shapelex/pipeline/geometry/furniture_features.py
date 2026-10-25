"""Dimension-bound furniture members, panels and hardware samples."""
import math

from build123d import Align, Box, Compound, Cone, Cylinder, Pos, Polygon, Sphere, Rot, extrude


FURNITURE_NAMES = {
    'straight-leg','tapered-leg','turned-leg','cabriole-leg','splayed-leg','hairpin-leg',
    'trestle-base','sled-base','pedestal-base','bun-foot','ball-and-claw-foot','bracket-foot',
    'apron','stretcher','rail','stile','mullion','muntin','raised-panel','flat-panel',
    'shaker-door','slab-door','beadboard','edge-banding','face-frame','toe-kick',
    'scalloped-apron','spindle','slat','tabletop-overhang','drawer-front','drawer-box',
    'shelf-pin-hole-row','leveling-foot','cleat-french-cleat','corner-block-furniture',
}
FURNITURE_VARIANTS = {'draft-' + name for name in FURNITURE_NAMES}
ZMIN = (Align.CENTER, Align.CENTER, Align.MIN)


def block(x, y, z, px=0, py=0, pz=0):
    return Pos(px, py, pz) * Box(x, y, z, align=ZMIN)


def cylinder(diameter, height, px=0, py=0, pz=0):
    return Pos(px, py, pz) * Cylinder(diameter/2, height, align=ZMIN)


def build_furniture_feature(entry, p):
    name = entry['variant'].removeprefix('draft-')
    if name not in FURNITURE_NAMES:
        raise ValueError(f'unsupported furniture feature: {name}')
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError('furniture dimensions must be positive and finite')
    width = p.get('member width', p.get('panel width', 12.0))
    depth = p.get('member depth', p.get('panel depth', width))
    height = p.get('member height', p.get('panel height', p.get('length', 60.0)))
    thickness = p.get('thickness', p.get('panel thickness', 4.0))
    meta = {**p, 'example': 'illustrative furniture geometry; joinery strength and material movement are not modeled'}

    if name in {'straight-leg','tapered-leg','turned-leg','cabriole-leg','splayed-leg'}:
        if name == 'straight-leg': return block(width, depth, height), meta
        if name == 'tapered-leg':
            bottom = p.get('foot width', width * 1.6)
            shaft = Pos(0,0,thickness) * block(width, depth, height-thickness)
            foot = block(bottom, bottom, thickness)
            return shaft + foot, {**meta, 'taper': 'stepped nominal taper from foot to shaft'}
        if name == 'turned-leg':
            leg = cylinder(width, height * .35)
            leg += Pos(0,0,height*.3) * cylinder(width*.62, height*.45)
            leg += Pos(0,0,height*.72) * cylinder(width*1.25, height*.12)
            leg += Pos(0,0,height*.82) * cylinder(width*.72, height*.18)
            return leg, meta
        if name == 'cabriole-leg':
            lower = Pos(width*.22,0,0) * block(width*.62, depth*.62, height*.5)
            upper = Pos(-width*.12,0,height*.45) * block(width, depth, height*.55)
            knee = Pos(width*.08,0,height*.42) * Sphere(width*.42)
            return lower + upper + knee, {**meta, 'shape note':'offset knee and curved-foot cue shown as a schematic solid'}
        angle = math.radians(p.get('angle', 8))
        return Rot(0, math.degrees(angle), 0) * block(width, depth, height), {**meta, 'splay angle':math.degrees(angle)}

    if name == 'hairpin-leg':
        rod = max(2.0, thickness)
        leg1 = block(rod, rod, height)
        leg2 = Pos(width-rod,0,0) * block(rod, rod, height)
        return leg1 + leg2 + Pos((width-rod)/2,0,height*.85) * block(width,rod,rod), {**meta, 'wire diameter':rod}
    if name in {'trestle-base','sled-base'}:
        foot = block(width, depth, thickness)
        posts = block(thickness, depth, height*.75, pz=thickness)
        if name == 'trestle-base':
            return foot + posts + Pos(0,0,height*.72) * block(width*.82, depth, thickness), meta
        returns = block(thickness, depth, height)
        return foot + returns + Pos(0,0,height*.8) * block(width, depth, thickness), meta
    if name == 'pedestal-base':
        base = cylinder(width*2, thickness)
        stem = Pos(0,0,thickness-.1) * Cone(width*.7,width*.38,height*.65,align=ZMIN)
        top = Pos(0,0,height*.65+thickness) * cylinder(width*1.1, thickness)
        return base + stem + top, meta
    if name in {'bun-foot','ball-and-claw-foot'}:
        radius = width/2
        ball = Pos(0,0,radius*.7) * Sphere(radius)
        base = cylinder(width*1.2, thickness)
        if name == 'ball-and-claw-foot':
            for index in range(3):
                angle = index*2*math.pi/3
                toe = Pos(radius*math.cos(angle),radius*math.sin(angle),0) * Sphere(radius*.32)
                ball += toe
        return ball + base, meta
    if name == 'bracket-foot':
        upright = block(width, thickness, height)
        shelf = Pos(0,-depth/2+thickness/2,height-thickness) * block(width,depth,thickness)
        support = Pos(0,-depth/2+thickness/2,thickness) * extrude(Polygon((-width/2,0),(width/2,0),(width/2,height-thickness),align=None),amount=depth-thickness)
        return upright + shelf + support, meta

    if name in {'apron','stretcher','rail','stile','mullion','muntin','toe-kick','slat'}:
        if name == 'apron': return block(p.get('panel width',60), thickness, height), meta
        if name == 'stretcher': return block(p.get('member length',60), depth, thickness), meta
        if name == 'rail': return block(p.get('member length',60), depth, thickness), meta
        if name in {'stile','mullion'}: return block(thickness, depth, height), meta
        if name == 'muntin':
            vertical = block(thickness, depth, height)
            horizontal = Rot(0,0,90) * block(thickness, depth, height)
            return vertical + horizontal, meta
        if name == 'toe-kick': return block(p.get('member length',60), depth, height), meta
        return block(p.get('panel width',60), thickness, p.get('member length',60)), meta

    if name in {'raised-panel','flat-panel','shaker-door','slab-door','drawer-front','tabletop-overhang'}:
        panel_w = p.get('panel width',60)
        panel_h = p.get('panel height',height)
        panel_t = p.get('panel thickness',thickness)
        panel = block(panel_w, panel_h, panel_t)
        if name in {'raised-panel','shaker-door'}:
            rail = max(2.0, thickness)
            frame = block(panel_w, rail, panel_t*1.5, py=-panel_h/2+rail/2, pz=panel_t)
            frame += block(panel_w, rail, panel_t*1.5, py=panel_h/2-rail/2, pz=panel_t)
            frame += block(rail, panel_h-2*rail, panel_t*1.5, px=-panel_w/2+rail/2, pz=panel_t)
            frame += block(rail, panel_h-2*rail, panel_t*1.5, px=panel_w/2-rail/2, pz=panel_t)
            panel += frame
        if name == 'tabletop-overhang':
            legs = [Pos(x,y,-height*.6)*block(thickness*2,thickness*2,height*.6)
                    for x in (-panel_w*.38,panel_w*.38) for y in (-panel_h*.38,panel_h*.38)]
            for leg in legs: panel += leg
        return panel, meta

    if name in {'beadboard','edge-banding','face-frame','scalloped-apron'}:
        panel_w = p.get('panel width',60)
        panel_h = p.get('panel height',40)
        panel_t = p.get('panel thickness',thickness)
        if name == 'beadboard':
            board = block(panel_w,panel_h,panel_t)
            count = int(p.get('feature count',6))
            pitch = panel_w/count
            for index in range(1,count):
                groove = Pos(-panel_w/2+index*pitch,0,panel_t-.6) * block(.8,panel_h,.7)
                board -= groove
            return board, {**meta,'board count':count}
        if name == 'edge-banding':
            core=block(panel_w,panel_h,panel_t)
            band=max(1.0,thickness/3)
            core += block(panel_w+2*band,band,panel_t,py=panel_h/2+band/2)
            core += block(panel_w+2*band,band,panel_t,py=-panel_h/2-band/2)
            core += block(band,panel_h,panel_t,px=panel_w/2+band/2)
            core += block(band,panel_h,panel_t,px=-panel_w/2-band/2)
            return core, {**meta,'band thickness':band}
        if name == 'face-frame':
            frame=block(panel_w,panel_h,panel_t)
            frame-=block(panel_w-2*thickness,panel_h-2*thickness,panel_t+2,pz=-1)
            return frame,meta
        outline=Polygon((-panel_w/2,-panel_h/2),(panel_w/2,-panel_h/2),(panel_w/2,panel_h/2),(panel_w*.2,panel_h/2),(0,panel_h*.32),(-panel_w*.2,panel_h/2),(-panel_w/2,panel_h/2),align=None)
        return extrude(outline,amount=panel_t),meta

    if name == 'spindle':
        r=width/2
        shape=cylinder(width,height*.25)
        shape+=Pos(0,0,height*.22)*cylinder(width*.48,height*.25)
        shape+=Pos(0,0,height*.44)*Sphere(r*.75)
        shape+=Pos(0,0,height*.56)*cylinder(width*.45,height*.3)
        shape+=Pos(0,0,height*.82)*cylinder(width*.8,height*.18)
        return shape,meta
    if name == 'drawer-box':
        wall=thickness
        box=block(width,depth,wall)
        box+=block(width,wall,height,pz=wall)
        box+=block(width,wall,height,py=depth-wall,pz=wall)
        box+=block(wall,depth-2*wall,height,px=-width/2+wall,pz=wall)
        box+=block(wall,depth-2*wall,height,px=width/2-wall,pz=wall)
        return box,meta
    if name == 'shelf-pin-hole-row':
        panel=block(thickness,depth,height)
        diameter=p.get('hole diameter',3)
        pitch=p.get('feature pitch',12)
        count=int(p.get('feature count',5))
        for index in range(count):
            z=(index-(count-1)/2)*pitch+height/2
            cutter=Pos(-thickness/2-1,0,z)*Rot(0,90,0)*Cylinder(diameter/2,thickness+2,align=ZMIN)
            panel-=cutter
        return panel,{**meta,'hole count':count,'hole pitch':pitch}
    if name == 'leveling-foot':
        stem=cylinder(p.get('stem diameter',width*.45),height*.7,pz=thickness)
        pad=block(width,depth,thickness)
        return pad+stem,{**meta,'stem diameter':p.get('stem diameter',width*.45)}
    if name == 'cleat-french-cleat':
        angle=math.radians(p.get('angle',45))
        length=p.get('member length',60)
        profile=Polygon((-width/2,0),(width/2,0),(width/2*math.cos(angle),height*math.sin(angle)),(-width/2*math.cos(angle),height*math.sin(angle)),align=None)
        cleat=extrude(profile,amount=thickness)
        return Compound(children=[cleat,Pos(width*1.6,0,0)*Rot(0,180,0)*cleat]),{**meta,'included angle':math.degrees(angle),'sample length':length,'assembly state':'separated complementary cleat profiles'}
    if name == 'corner-block-furniture':
        profile=Polygon((-width/2,-depth/2),(width/2,-depth/2),(-width/2,depth/2),align=None)
        return extrude(profile,amount=height),meta
    raise ValueError(f'no furniture feature builder for {name}')
