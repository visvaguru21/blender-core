"""Exact planar regions, exported with a one millimetre display extrusion."""
import math
from build123d import Circle, Ellipse, Polygon, Pos, Rectangle, RegularPolygon, extrude

REGULAR_SIDES = {'pentagon':5,'hexagon':6,'heptagon':7,'octagon':8,'decagon':10,'dodecagon':12}
SHAPE_NAMES = {'circle','ellipse','semicircle','quadrant','equilateral-triangle',
               'isosceles-triangle','right-triangle','scalene-triangle','obtuse-triangle',
               'square','rectangle','rhombus','parallelogram','isosceles-trapezoid',
               'right-trapezoid','kite'} | set(REGULAR_SIDES)
SHAPE_VARIANTS = SHAPE_NAMES | {'draft-'+name for name in SHAPE_NAMES}


def build_additional_shape(entry,p):
    name = entry['variant'].removeprefix('draft-')
    if name not in SHAPE_NAMES:
        raise ValueError('Unsupported planar shape')
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError('Planar dimensions must be positive and finite')
    if name in REGULAR_SIDES:
        profile = RegularPolygon(p['circumradius'],REGULAR_SIDES[name])
    elif name == 'circle':
        profile = Circle(p['radius'])
    elif name == 'ellipse':
        if p['major radius'] <= p['minor radius']:
            raise ValueError('The illustrated ellipse needs distinct major and minor axes')
        profile = Ellipse(p['major radius'],p['minor radius'])
    elif name in {'semicircle','quadrant'}:
        r = p['radius']
        clip = Pos(0,r/2)*Rectangle(2*r,r) if name=='semicircle' else Pos(r/2,r/2)*Rectangle(r,r)
        profile = Circle(r)&clip
    elif name == 'square':
        profile = Rectangle(p['side'],p['side'])
    elif name == 'rectangle':
        profile = Rectangle(p['length'],p['width'])
    elif name == 'equilateral-triangle':
        side = p['side']
        profile = Polygon((0,0),(side,0),(side/2,side*math.sqrt(3)/2))
    elif name in {'isosceles-triangle','right-triangle','scalene-triangle','obtuse-triangle'}:
        base,height = p['base'],p['height']
        x = base/2 if name=='isosceles-triangle' else 0 if name=='right-triangle' else -p['overhang'] if name=='obtuse-triangle' else p['apex offset']
        if name=='scalene-triangle':
            lengths = sorted((base,math.hypot(x,height),math.hypot(base-x,height)))
            if not 0 < x < base or min(abs(lengths[i+1]-lengths[i]) for i in range(2)) < 1e-6:
                raise ValueError('The scalene example must have three distinct sides')
        profile = Polygon((0,0),(base,0),(x,height))
    elif name == 'rhombus':
        x,y = p['horizontal diagonal']/2,p['vertical diagonal']/2
        if abs(x-y)<1e-6:
            raise ValueError('This rhombus example excludes the square special case')
        profile = Polygon((-x,0),(0,-y),(x,0),(0,y))
    elif name == 'parallelogram':
        base,height,shear = p['base'],p['height'],p['shear']
        profile = Polygon((0,0),(base,0),(base+shear,height),(shear,height))
    elif name in {'isosceles-trapezoid','right-trapezoid'}:
        base,top,height = p['bottom width'],p['top width'],p['height']
        if top >= base:
            raise ValueError('The trapezoid example needs a shorter upper base')
        offset = (base-top)/2 if name=='isosceles-trapezoid' else 0
        profile = Polygon((0,0),(base,0),(top+offset,height),(offset,height))
    elif name == 'kite':
        half,upper,lower = p['width']/2,p['upper height'],p['lower height']
        profile = Polygon((0,upper),(-half,0),(0,-lower),(half,0))
    else:
        raise ValueError('Unsupported planar shape')
    solid = extrude(profile,amount=1,dir=(0,0,1))
    if not solid.is_valid or len(solid.solids()) != 1:
        raise ValueError('Planar region must be one valid connected solid')
    return solid,{**p,'display extrusion thickness':1.0}
