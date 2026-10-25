"""Nominal edge and corner profile samples for the ShapeLex catalogue."""
import math

from build123d import Align, Box, Compound, Cylinder, Pos, Polygon, Sphere, extrude


EDGE_NAMES={'round','two-distance-chamfer','distance-angle-chamfer','variable-radius-fillet','chord-length-fillet',
 'curvature-continuous-fillet','conic-fillet','elliptical-fillet','ogee','roman-ogee','ovolo','thumbnail-edge',
 'pencil-round','triple-pencil-edge','knife-edge','bead','quirk-bead','dupont-edge','chamfer-and-round',
 'radius-and-step','undercut-edge','hemmed-edge','rolled-edge','break-edge-drawing-note','edge-relief'}
CORNER_NAMES={'sharp-corner','t-bone-relief','corner-relief-hole','rolling-ball-corner-blend',
 'setback-corner-blend','vertex-blend','continuous-curvature-corner','mitered-corner','stepped-corner',
 'corner-gusset','corner-post','corner-bumper','keyed-corner'}
EDGE_VARIANTS={'draft-'+name for name in EDGE_NAMES}
CORNER_VARIANTS={'draft-'+name for name in CORNER_NAMES}
ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def block(x,y,z,px=0,py=0,pz=0):return Pos(px,py,pz)*Box(x,y,z,align=ZMIN)


def edge_profile(width,height,radius,kind,angle=45):
    r=min(radius,width*.45,height*.45)
    pts=[(0,0),(width,0)]
    if kind in {'chamfer','knife','break'}:
        run=min(r/math.tan(math.radians(angle)),height*.8,width*.8)
        pts += [(width,height-run),(width-run,height),(0,height)]
    elif kind in {'bead','quirk','ovolo','thumbnail','pencil','triple','dupont','ogee','roman-ogee','conic','elliptical','step'}:
        if kind=='bead':
            pts += [(width,height-r),(width+r*.35,height-r*.55),(width+r*.35,height-r*.2),(width,height),(0,height)]
        elif kind=='quirk':
            pts += [(width,height-r),(width+r*.25,height-r),(width+r*.25,height-r*.65),(width,height-r*.65),(width,height),(0,height)]
        elif kind in {'ogee','roman-ogee','dupont'}:
            for i in range(1,9):
                t=i/8
                x=width-r*(t*t*(3-2*t))
                y=height-r*(1-t)*(1-t)
                if kind=='roman-ogee':y=height-r*(1-math.sin(t*math.pi/2))
                if kind=='dupont':x=width-r*(t**1.4);y=height-r*((1-t)**1.4)
                pts.append((x,y))
            pts.append((0,height))
        elif kind=='step':
            pts += [(width,height-r),(width-r*.55,height-r),(width-r*.55,height-r*.45),(width-r,height-r*.45),(width-r,height),(0,height)]
        else:
            for i in range(13):
                a=math.pi/2*i/12
                if kind=='elliptical':x,y=width-r+r*math.cos(a),height-r+r*math.sin(a)
                elif kind=='conic':x,y=width-r+r*math.cos(a)**1.3,height-r+r*math.sin(a)**.9
                elif kind=='triple':x,y=width-r+r*math.cos(a),height-r+r*math.sin(a)
                elif kind=='pencil':x,y=width-r+r*math.cos(a),height-r+r*math.sin(a)
                elif kind=='ovolo':x,y=width-r+r*math.cos(a),height-r+r*math.sin(a)
                else:x,y=width-r+r*math.cos(a),height-r+r*math.sin(a)
                pts.append((x,y))
                if kind=='triple' and i in {4,8}:
                    pts.append((x+r*.15,y-r*.15))
            pts.append((0,height))
    elif kind=='undercut':
        pts += [(width,height-r),(width-r*.55,height-r),(width-r*.6,height-r*.35),(width-r,height-r*.35),(width-r,height),(0,height)]
    elif kind=='hem':
        pts += [(width,height-r),(width-r*.45,height-r),(width-r*.45,height-r*.45),(width-r,height-r*.45),(width-r,height),(0,height)]
    elif kind=='rolled':
        pts += [(width,height-r),(width-r*.5,height-r),(width-r*.5,height-r*.5),(width-r,height-r*.5),(width-r,height),(0,height)]
    else:
        for i in range(13):
            a=math.pi/2*i/12
            pts.append((width-r+r*math.cos(a),height-r+r*math.sin(a)))
        pts.append((0,height))
    return Polygon(*pts,align=None)


def build_edge(entry,p):
    name=entry['variant'].removeprefix('draft-')
    kind=name
    width=p.get('coupon width',30.0); height=p.get('coupon height',20.0); length=p.get('coupon length',60.0)
    radius=p.get('radius',p.get('edge size',3.0)); angle=p.get('angle',45.0)
    if not all(math.isfinite(v) and v>0 for v in (width,height,length,radius,angle)):
        raise ValueError('edge coupon dimensions must be positive and finite')
    kinds={'two-distance-chamfer':'chamfer','distance-angle-chamfer':'chamfer','knife-edge':'knife',
      'break-edge-drawing-note':'break','chamfer-and-round':'conic','radius-and-step':'step',
      'undercut-edge':'undercut','hemmed-edge':'hem','rolled-edge':'rolled'}
    profile=edge_profile(width,height,radius,kinds.get(name,name),angle)
    solid=extrude(profile,amount=length)
    meta={**p,'profile':name,'example':'sample edge cross-section; exact machining path and strength are not modeled'}
    if name=='chamfer-and-round':
        round_part=extrude(edge_profile(width*.72,height*.72,radius*.5,'round'),amount=length)
        return Compound(children=[solid,Pos(width+2*radius,0,0)*round_part]),meta
    if name=='variable-radius-fillet':meta['radius samples']=[radius*.5,radius,radius*1.5]
    if name=='curvature-continuous-fillet':meta['continuity target']='smooth profile approximation; curvature continuity not numerically certified'
    if name=='chord-length-fillet':meta['chord length']=radius*1.4
    return solid,meta


def build_corner(entry,p):
    name=entry['variant'].removeprefix('draft-')
    width=p.get('corner width',40.0); depth=p.get('corner depth',40.0); height=p.get('corner height',20.0)
    radius=p.get('radius',p.get('relief radius',3.0)); size=p.get('feature size',8.0)
    if not all(math.isfinite(v) and v>0 for v in (width,depth,height,radius,size)):
        raise ValueError('corner sample dimensions must be positive and finite')
    stock=block(width,depth,height)
    meta={**p,'corner treatment':name,'example':'nominal corner geometry; stress concentration and tool access are not analyzed'}
    if name=='sharp-corner':return stock,meta
    if name in {'t-bone-relief','corner-relief-hole'}:
        cutter=Pos(width/2-size/2,depth/2-size/2,-1)*Cylinder(radius,height+2,align=ZMIN)
        if name=='t-bone-relief':cutter+=Pos(width/2-size/2,depth/2-size/2,-1)*block(size,size,height+2)
        return stock-cutter,meta
    if name in {'rolling-ball-corner-blend','setback-corner-blend','vertex-blend','continuous-curvature-corner'}:
        ball=Pos(width/2-radius,depth/2-radius,height-radius)*Sphere(radius)
        if name=='setback-corner-blend':ball=Pos(width/2-radius*1.25,depth/2-radius*1.25,height-radius)*Sphere(radius*.8)
        if name=='continuous-curvature-corner':meta['curvature']='smooth spherical approximation; continuity not measured'
        return stock+ball,meta
    if name=='mitered-corner':
        gap=p.get('display gap',.2)
        first=extrude(Polygon((-width/2,-depth/2),(width/2,-depth/2),(width/2,-depth/2+size),(-width/2+size,-depth/2+size),align=None),amount=height)
        second=extrude(Polygon((-width/2,-depth/2),(-width/2+size,-depth/2+size),(-width/2+size,depth/2),(-width/2,depth/2),align=None),amount=height)
        return Compound(children=[Pos(0,-gap/2,0)*first,Pos(-gap/2,0,0)*second]),{**meta,'display gap':gap,'joint':'complementary 45 degree miter; separated display'}
    if name=='stepped-corner':
        notch=Pos(width/2-size/2,depth/2-size/2,height/2)*block(size,size,height)
        return stock-notch,meta
    if name=='corner-gusset':
        gusset=extrude(Polygon((0,0),(size,0),(0,size),align=None),amount=height)
        return stock+Pos(-width/2,-depth/2,0)*gusset,meta
    if name=='corner-post':
        post=block(size,size,height*1.4)
        return stock+post,meta
    if name=='corner-bumper':
        bumper=Pos(width/2-radius,depth/2-radius,height)*Sphere(radius)
        return stock+bumper,meta
    if name=='keyed-corner':
        key=Pos(width/2-size/2,depth/2-size/2,height/2)*block(size,size/2,size/2)
        return stock+key,meta
    raise ValueError(f'no corner builder for {name}')
