"""Exact circular-arc planar regions; one millimetre display extrusion."""
import math
from build123d import Circle, Edge, Face, Pos, Rectangle, Wire, extrude

REGION_NAMES = {'sector','circular-segment','annular-sector','crescent','vesica-piscis','reuleaux-triangle','d-shape','double-d','tombstone-shape'}
REGION_VARIANTS = REGION_NAMES | {'draft-'+name for name in REGION_NAMES}


def sector(radius, angle, segment=False):
    radians = math.radians(angle)
    start = (radius,0,0)
    end = (radius*math.cos(radians),radius*math.sin(radians),0)
    arc = Edge.make_circle(radius,start_angle=0,end_angle=angle)
    edges = [arc,Edge.make_line(end,start)] if segment else [arc,Edge.make_line(end,(0,0,0)),Edge.make_line((0,0,0),start)]
    return Face(Wire(edges))


def build_curved_region(entry,p):
    name = entry['variant'].removeprefix('draft-')
    if name not in REGION_NAMES:
        raise ValueError('Unsupported circular-arc region')
    if not all(math.isfinite(value) and value>0 for value in p.values()):
        raise ValueError('Region dimensions must be positive and finite')
    if name in {'sector','circular-segment','annular-sector'}:
        angle=p['angle']
        if not 0<angle<360:
            raise ValueError('Arc angle must be between zero and 360 degrees')
        radius=p['outer radius'] if name=='annular-sector' else p['radius']
        profile=sector(radius,angle,name=='circular-segment')
        if name=='annular-sector':
            if p['inner radius']>=radius:
                raise ValueError('Annular inner radius must be smaller than outer radius')
            profile=profile-sector(p['inner radius'],angle)
    elif name in {'crescent','vesica-piscis'}:
        radius,offset=p['radius'],p['centre separation']
        if offset>=2*radius:
            raise ValueError('The two circles must intersect')
        left,right=Pos(-offset/2,0)*Circle(radius),Pos(offset/2,0)*Circle(radius)
        profile=left-right if name=='crescent' else left&right
    elif name in {'d-shape','double-d'}:
        radius,flat=p['radius'],p['flat distance from centre']
        if flat>=radius:
            raise ValueError('Flats must cut the circular boundary')
        clip=Rectangle(2*flat,2*radius) if name=='double-d' else Pos((flat-radius)/2,0)*Rectangle(radius+flat,2*radius)
        profile=Circle(radius)&clip
    elif name=='tombstone-shape':
        width,height=p['width'],p['straight height']
        radius=width/2
        rectangle=Pos(0,height/2)*Rectangle(width,height)
        cap=(Pos(0,height)*Circle(radius))&(Pos(0,height+radius/2)*Rectangle(width,radius))
        profile=rectangle+cap
    else:
        width=p['constant width']
        centers=((0,0),(width,0),(width/2,width*math.sqrt(3)/2))
        profile=Pos(*centers[0])*Circle(width)
        for center in centers[1:]:
            profile=profile&(Pos(*center)*Circle(width))
    solid=extrude(profile,amount=1,dir=(0,0,1))
    if not solid.is_valid or len(solid.solids())!=1:
        raise ValueError('Region must be one valid connected solid')
    return solid,{**p,'display extrusion thickness':1.0}
