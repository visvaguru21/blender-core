"""Dimension-bound, zero-thickness surface illustrations.

Smooth patches are sampled B-spline approximations. Periodic surfaces use
explicitly labelled nodal approximations, not a solved minimal-surface claim.
"""
from __future__ import annotations

import math
import numpy as np
from build123d import Compound, Face, Wire

SURFACE_NAMES = {
    'planar-surface', 'cylindrical-surface', 'conical-surface', 'spherical-surface',
    'toroidal-surface', 'developable-surface', 'singly-curved-surface',
    'doubly-curved-surface', 'saddle-surface', 'hyperboloid-surface',
    'surface-of-revolution', 'swept-surface', 'lofted-surface', 'boundary-surface',
    'blend-surface', 'offset-surface', 'minimal-surface', 'gyroid',
    'schwarz-p-surface', 'freeform-surface', 'subdivision-surface', 'faceted-surface',
}
ADDITIONAL_SURFACE_VARIANTS = {'draft-' + name for name in SURFACE_NAMES}


def triangle(a, b, c):
    return Face(Wire.make_polygon([tuple(a), tuple(b), tuple(c)], close=True))


def grid_patch(mapping, count=25):
    grid = [[mapping(u, v) for v in np.linspace(0, 1, count)]
            for u in np.linspace(0, 1, count)]
    return Face.make_surface_from_array_of_points(grid, tol=0.001, min_deg=1, max_deg=3)


def triangulated_grid(grid):
    faces = []
    for i in range(len(grid) - 1):
        for j in range(len(grid[0]) - 1):
            a, b, c, d = grid[i][j], grid[i+1][j], grid[i+1][j+1], grid[i][j+1]
            faces.extend([triangle(a, b, c), triangle(a, c, d)])
    return Compound(children=faces)


def catmull_clark(vertices, quads, iterations):
    """Uniform Catmull–Clark with the standard open-boundary vertex rule."""
    vertices = np.asarray(vertices, dtype=float)
    for _ in range(iterations):
        centers = np.asarray([np.mean(vertices[q], axis=0) for q in quads])
        edges = {}
        incident = [[] for _ in vertices]
        for fi, quad in enumerate(quads):
            for k, a in enumerate(quad):
                incident[a].append(fi)
                key = tuple(sorted((a, quad[(k+1) % 4])))
                edges.setdefault(key, []).append(fi)
        neighbors = [[] for _ in vertices]
        boundary = [[] for _ in vertices]
        for (a, b), fs in edges.items():
            neighbors[a].append(b); neighbors[b].append(a)
            if len(fs) == 1:
                boundary[a].append(b); boundary[b].append(a)
        updated = []
        for i, point in enumerate(vertices):
            if boundary[i]:
                if len(boundary[i]) != 2:
                    raise ValueError('Subdivision control mesh must have manifold boundaries')
                updated.append((6*point + vertices[boundary[i][0]] + vertices[boundary[i][1]])/8)
            else:
                n = len(incident[i])
                f = np.mean(centers[incident[i]], axis=0)
                r = np.mean([(point + vertices[j])/2 for j in neighbors[i]], axis=0)
                updated.append((f + 2*r + (n-3)*point)/n)
        edge_ids = {}
        for (a, b), fs in edges.items():
            edge_ids[a, b] = len(updated)
            updated.append((vertices[a]+vertices[b])/2 if len(fs)==1
                           else (vertices[a]+vertices[b]+centers[fs[0]]+centers[fs[1]])/4)
        center_start = len(updated)
        updated.extend(centers)
        refined = []
        for fi, q in enumerate(quads):
            for k, a in enumerate(q):
                refined.append([a, edge_ids[tuple(sorted((a,q[(k+1)%4])))],
                                center_start+fi, edge_ids[tuple(sorted((q[k-1],a)))]])
        vertices, quads = np.asarray(updated), refined
    return vertices, quads


def nodal_patch(name, cell_size, resolution):
    """Marching tetrahedra with a consistent six-tetrahedron cube split.

Shared lattice edges interpolate identically. Each triangle is oriented toward
increasing field value. The cropped periodic cell is deliberately open.
    """
    def field(point):
        x, y, z = 2*math.pi*np.asarray(point)/cell_size
        if name == 'gyroid':
            return math.sin(x)*math.cos(y)+math.sin(y)*math.cos(z)+math.sin(z)*math.cos(x)
        return math.cos(x)+math.cos(y)+math.cos(z)

    def gradient(point):
        x, y, z = 2*math.pi*np.asarray(point)/cell_size
        if name == 'gyroid':
            return np.array([math.cos(x)*math.cos(y)-math.sin(z)*math.sin(x),
                             math.cos(y)*math.cos(z)-math.sin(x)*math.sin(y),
                             math.cos(z)*math.cos(x)-math.sin(y)*math.sin(z)])
        return -np.sin([x,y,z])

    # Offset the crop slightly from symmetry planes to avoid vertices on level 0.
    coords = np.linspace(-0.473*cell_size, 0.527*cell_size, resolution+1)
    points = {(i,j,k):np.array([x,y,z]) for i,x in enumerate(coords)
              for j,y in enumerate(coords) for k,z in enumerate(coords)}
    values = {key:field(point) for key,point in points.items()}
    offsets = [(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
    tets = [(0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6)]
    faces = []
    for i in range(resolution):
        for j in range(resolution):
            for k in range(resolution):
                keys = [(i+a,j+b,k+c) for a,b,c in offsets]
                for tet in tets:
                    crossing = []
                    for a,b in ((0,1),(0,2),(0,3),(1,2),(1,3),(2,3)):
                        ka,kb = sorted((keys[tet[a]],keys[tet[b]]))
                        fa,fb = values[ka],values[kb]
                        if (fa < 0) != (fb < 0):
                            crossing.append(points[ka]+fa/(fa-fb)*(points[kb]-points[ka]))
                    if len(crossing) < 3:
                        continue
                    center = np.mean(crossing,axis=0)
                    normal = gradient(center); normal /= np.linalg.norm(normal)
                    axis = crossing[0]-center; axis /= np.linalg.norm(axis)
                    other = np.cross(normal,axis)
                    crossing.sort(key=lambda q: math.atan2(np.dot(q-center,other),np.dot(q-center,axis)))
                    for t in range(1,len(crossing)-1):
                        a,b,c = crossing[0],crossing[t],crossing[t+1]
                        if np.linalg.norm(np.cross(b-a,c-a)) < cell_size**2*1e-12:
                            continue
                        if np.dot(np.cross(b-a,c-a),normal)<0:b,c=c,b
                        faces.append(triangle(a,b,c))
    return Compound(children=faces), len(faces)


def build_additional_surface(entry, p):
    name = entry['variant'].removeprefix('draft-')
    if not all(math.isfinite(v) and v > 0 for v in p.values()):
        raise ValueError('Surface dimensions must be positive and finite')
    meta = {**p, 'surface kind':name, 'thickness':0,
            'construction':'sampled B-spline patch; approximation tolerance 0.001 mm'}
    if name in {'gyroid','schwarz-p-surface'}:
        n = int(p['cell subdivisions'])
        if n != p['cell subdivisions'] or not 8 <= n <= 32:
            raise ValueError('Cell subdivisions must be an integer from 8 to 32')
        shape, count = nodal_patch(name,p['cell size'],n)
        return shape, {**meta,'construction':'triangulated nodal level-set approximation; not an exact minimal surface',
                       'triangle count':count,'crop origin in cell units':-0.473}
    if name in {'cylindrical-surface','conical-surface','singly-curved-surface','developable-surface'}:
        r,h,angle = p['radius'],p['height'],math.radians(p['sweep angle'])
        if angle >= 2*math.pi:raise ValueError('Open angular patch requires sweep below 360 degrees')
        end = p.get('top radius',r)
        mapping = lambda u,v: ((r+(end-r)*v)*math.cos(angle*(u-.5)),
                               (r+(end-r)*v)*math.sin(angle*(u-.5)),h*v)
        if name in {'developable-surface','singly-curved-surface'}:
            meta['example']='cylindrical developable patch; zero Gaussian curvature'
    elif name in {'spherical-surface','doubly-curved-surface'}:
        r = p['radius']; a = math.radians(p['longitude span']); b = math.radians(p['latitude span'])
        if a>=2*math.pi or b>=math.pi:raise ValueError('Spherical patch must omit seam and poles')
        mapping=lambda u,v:(r*math.cos(b*(v-.5))*math.cos(a*(u-.5)),
                            r*math.cos(b*(v-.5))*math.sin(a*(u-.5)),r*math.sin(b*(v-.5)))
    elif name == 'toroidal-surface':
        r,t = p['major radius'],p['tube radius']; a=math.radians(p['sweep angle']); b=math.radians(p['tube angle'])
        if t>=r or max(a,b)>=2*math.pi:raise ValueError('Toroidal patch needs major radius greater than tube radius and open angular spans')
        mapping=lambda u,v:((r+t*math.cos(b*(v-.5)))*math.cos(a*(u-.5)),
                            (r+t*math.cos(b*(v-.5)))*math.sin(a*(u-.5)),t*math.sin(b*(v-.5)))
    elif name in {'hyperboloid-surface','surface-of-revolution','minimal-surface'}:
        r,h = p['waist radius'],p['height']; angle=math.radians(p['sweep angle'])
        if angle>=2*math.pi:raise ValueError('Revolved patch must have an open angular span')
        def mapping(u,v):
            z=h*(v-.5)
            if name=='hyperboloid-surface':radius=r*math.sqrt(1+(2*z/h)**2)
            elif name=='minimal-surface':radius=r*math.cosh(z/r)
            else:radius=r+p['radial rise']*math.sin(math.pi*v)**2
            return radius*math.cos(angle*(u-.5)),radius*math.sin(angle*(u-.5)),z
        if name=='minimal-surface':
            if h/r>5:raise ValueError('Catenoid sample height must not exceed five waist radii')
            meta['example']='catenoid; analytic minimal-surface equation sampled to B-spline'
    elif name == 'swept-surface':
        r,w,angle=p['path radius'],p['section width'],math.radians(p['sweep angle'])
        if w>=2*r or angle>=2*math.pi:raise ValueError('Swept strip must avoid the path center and seam')
        mapping=lambda u,v:((r+w*(v-.5))*math.cos(angle*(u-.5)),
                            (r+w*(v-.5))*math.sin(angle*(u-.5)),p['rise']*u)
    elif name == 'lofted-surface':
        w0,w1,h,shift=(p[k] for k in ('lower width','upper width','height','offset'))
        mapping=lambda u,v:((w0+(w1-w0)*v)*(u-.5)+shift*v,
                            p['bow']*math.sin(math.pi*u)*v,h*v)
        meta['construction']='ruled interpolation between a straight and a curved section'
    else:
        w,d = p['width'],p['depth']; rise=p.get('rise',0)
        def mapping(u,v):
            x,y=w*(u-.5),d*(v-.5)
            if name=='planar-surface':z=0
            elif name=='saddle-surface':z=4*rise*x*y/(w*d)
            elif name=='boundary-surface':
                # Coons patch: four sinusoidal edges meet at zero-height corners.
                z=rise*((1-v)*math.sin(math.pi*u)-v*math.sin(math.pi*u)
                        +(1-u)*math.sin(math.pi*v)-u*math.sin(math.pi*v))
            elif name=='blend-surface':z=rise*(6*u**5-15*u**4+10*u**3)
            elif name=='offset-surface':
                z=rise*((2*x/w)**2+(2*y/d)**2)
                normal=np.array([-8*rise*x/w**2,-8*rise*y/d**2,1.0])
                return tuple(np.array([x,y,z])+p['normal offset']*normal/np.linalg.norm(normal))
            else:z=rise*(math.sin(math.pi*u)*math.sin(math.pi*v)+.25*math.sin(2*math.pi*u)*math.sin(math.pi*v))
            return x,y,z
        if name=='faceted-surface':
            grid=[[mapping(u,v) for v in np.linspace(0,1,5)] for u in np.linspace(0,1,5)]
            return triangulated_grid(grid),{**meta,'construction':'32 planar triangular facets'}
        if name=='subdivision-surface':
            n=int(p['subdivision levels'])
            if n!=p['subdivision levels'] or not 1<=n<=3:raise ValueError('Subdivision levels must be 1, 2 or 3')
            vertices=[mapping(u,v) for u in np.linspace(0,1,4) for v in np.linspace(0,1,4)]
            quads=[[4*i+j,4*(i+1)+j,4*(i+1)+j+1,4*i+j+1] for i in range(3) for j in range(3)]
            vertices,quads=catmull_clark(vertices,quads,n)
            faces=[]
            for a,b,c,d in quads:faces.extend([triangle(vertices[a],vertices[b],vertices[c]),triangle(vertices[a],vertices[c],vertices[d])])
            return Compound(children=faces),{**meta,'construction':'Catmull-Clark finite subdivision mesh; triangulated, not limit surface','quad count':len(quads)}
        if name=='blend-surface':meta['example']='quintic transition with zero end slope and second derivative'
        if name=='offset-surface':meta['example']='constant normal offset from a paraboloid patch'
    return grid_patch(mapping),meta
