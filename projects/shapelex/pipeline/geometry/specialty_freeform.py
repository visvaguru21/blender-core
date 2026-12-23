"""Continuous freeform specimens and explicitly faceted cellular solids."""
import math
import numpy as np
from build123d import (Align, Axis, Box, Circle, Compound, Cylinder, Edge, Ellipse,
    Face, Matrix, Plane, Polygon, Pos, Rectangle, RegularPolygon, Rot, Shell, Solid,
    Sphere, Vertex, Wire, extrude, loft, sweep)

ZMIN=(Align.CENTER,Align.CENTER,Align.MIN)


def fused(parts):
    if not parts:raise ValueError('no geometry supplied')
    return parts[0].fuse(*parts[1:]) if len(parts)>1 else parts[0]


def ellipsoid(rx,ry,rz):
    # Split the unit sphere into 8 octants before non-uniform scaling so all
    # six extrema (±rx, ±ry, ±rz) are explicit BREP vertices. This avoids an
    # OpenCascade BRepBndLib::AddOptimal underestimation on single-face
    # rational BSpline ellipsoids on Linux x86_64.
    from build123d import Keep, split
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    parts=[Sphere(1)]
    for pl in (Plane.XY,Plane.YZ,Plane.XZ):
        nxt=[]
        for p in parts:nxt.extend(split(p,pl,keep=Keep.BOTH))
        parts=nxt
    sewer=BRepBuilderAPI_Sewing()
    for p in parts:
        for f in p.faces():
            if str(f.geom_type)=='GeomType.SPHERE':sewer.Add(f.wrapped)
    sewer.Perform()
    return Solid(Shell(sewer.SewedShape())).transform_geometry(
        Matrix([[rx,0,0,0],[0,ry,0,0],[0,0,rz,0],[0,0,0,1]]))


def tube(points,radius,closed=False):
    edge=Edge.make_spline(points,periodic=closed)
    profile=Plane(origin=points[0],z_dir=edge.tangent_at(0))*Circle(radius)
    return sweep(profile,edge,is_frenet=True)


def triangulated_solid(vertices,triangles):
    import trimesh
    mesh=trimesh.Trimesh(vertices=np.asarray(vertices),faces=np.asarray(triangles),process=True)
    mesh.remove_unreferenced_vertices()
    mesh.fix_normals()
    if not mesh.is_watertight:raise ValueError('parametric solid has an open triangulation')
    parts=[]
    for component in mesh.split(only_watertight=True):
        faces=[Face(Wire.make_polygon([tuple(component.vertices[i]) for i in tri],close=True)) for tri in component.faces]
        parts.append(Solid(Shell(faces)))
    if not parts:raise ValueError('triangulation contains no closed solid component')
    return parts[0] if len(parts)==1 else Compound(children=parts)


def gyroid_solid(width,depth,height,pitch,band,resolution=16):
    """Closed marching-tetrahedra approximation of a bounded nodal band.

    The band level is dimensionless; it is not a uniform normal wall offset.
    Padding outside the bounding box closes every cropped cell opening.
    """
    k=2*math.pi/pitch
    limits=np.array([width,depth,height])/2
    steps=np.linspace(-1.12,1.12,resolution+3)
    grid=np.asarray([[[np.array([u,v,w])*limits for w in steps] for v in steps] for u in steps])
    def value(p):
        x,y,z=k*p
        g=math.sin(x)*math.cos(y)+math.sin(y)*math.cos(z)+math.sin(z)*math.cos(x)
        return max(abs(g)-band,*(abs(p)-limits))
    vals=np.asarray([[[value(p) for p in row] for row in plane] for plane in grid])
    offsets=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
    tetrahedra=[(0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6)]
    edges=[(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)]
    vertices=[];triangles=[]
    for i in range(len(steps)-1):
        for j in range(len(steps)-1):
            for q in range(len(steps)-1):
                points=[grid[i+a,j+b,q+c] for a,b,c in offsets]
                values=[vals[i+a,j+b,q+c] for a,b,c in offsets]
                for tet in tetrahedra:
                    crossings=[]
                    for a,b in edges:
                        aa,bb=tet[a],tet[b];fa,fb=values[aa],values[bb]
                        if (fa<0)==(fb<0):continue
                        crossings.append(points[aa]+fa/(fa-fb)*(points[bb]-points[aa]))
                    if len(crossings)<3:continue
                    center=np.mean(crossings,axis=0)
                    normal=np.cross(crossings[1]-crossings[0],crossings[2]-crossings[0])
                    norm=np.linalg.norm(normal)
                    if norm<1e-12:continue
                    normal/=norm
                    axis=crossings[0]-center;axis/=np.linalg.norm(axis)
                    other=np.cross(normal,axis)
                    crossings.sort(key=lambda p:math.atan2(np.dot(p-center,other),np.dot(p-center,axis)))
                    start=len(vertices);vertices.extend(crossings)
                    triangles.extend((start,start+t,start+t+1) for t in range(1,len(crossings)-1))
    return triangulated_solid(vertices,triangles)


def mobius(radius,width,thickness,segments=64):
    vertices=[];triangles=[]
    for i in range(segments):
        a=2*math.pi*i/segments
        radial=np.array([math.cos(a),math.sin(a),0]);z=np.array([0,0,1])
        side=math.cos(a/2)*radial+math.sin(a/2)*z
        normal=-math.sin(a/2)*radial+math.cos(a/2)*z
        center=radius*radial
        for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)):
            vertices.append(center+side*u*width/2+normal*v*thickness/2)
    for i in range(segments):
        for j in range(4):
            k=(j+1)%4
            following=(i+1)*4 if i+1<segments else 0
            shift=0 if i+1<segments else 2
            a=i*4+j;b=i*4+k;c=following+(k+shift)%4;d=following+(j+shift)%4
            triangles.extend([(a,b,c),(a,c,d)])
    return triangulated_solid(vertices,triangles)


def build_freeform(entry,p):
    name=entry['variant'].removeprefix('draft-')
    span=p.get('span',40);h=p.get('height',20);r=p.get('radius',8);pitch=p.get('pitch',8);t=p.get('thickness',1.5)
    if not all(math.isfinite(v) and v>0 for v in p.values()):raise ValueError('freeform parameters must be positive')
    if name in {'shell-organic','mobius-strip','voronoi-shell'} and t>=r:raise ValueError('thickness must leave the intended opening')
    if name in {'gyroid-lattice','honeycomb-lattice','parametric-fin-wall'} and t>=pitch/2:raise ValueError('thickness must be below half the cell pitch')
    meta={**p,'qualification':'illustrative CAD specimen; structural performance and physical manufacturing are unverified'}
    if name=='pebble-form':return ellipsoid(r,r*.72,r*.42),meta
    if name=='blob-form':return fused([Pos(x,y,z)*ellipsoid(r,r*.8,r*.75) for x,y,z in [(-r*.45,0,0),(r*.5,0,r*.2),(0,r*.5,-r*.1)]]),meta
    if name in {'teardrop-solid','bulb-form','inflated-form','leaf-form'}:
        profiles=[]
        for z,scale in ((0,.12),(.15,.8),(.4,1),(.65,.8),(.85,.4),(1,.015)):
            if name=='bulb-form':scale=.25 if z>.8 else scale
            profiles.append(Pos(0,0,h*z)*Ellipse(r*scale,r*scale*(.22 if name=='leaf-form' else .75)))
        return loft(profiles),meta
    if name=='melted-form':
        lobes=[Pos((i-2)*r*.5,math.sin(i)*r*.2,0)*Sphere(r*(.65+.06*i)) for i in range(5)]
        return fused(lobes)&Pos(0,0,r)*Box(r*6,r*4,r*2),{**meta,'construction':'fused spherical lobes with a flat puddle base'}
    if name=='shell-organic':
        shell=ellipsoid(r,r*.8,h*.5)-ellipsoid(r-t,(r-t)*.8,h*.5-t)
        return shell-Pos(0,0,h*.4)*Box(4*r,4*r,h,align=ZMIN),{**meta,'opening':'upper cut; finite wall shell'}
    if name=='twisted-prism':return Solid.extrude_linear_with_rotation(Rectangle(span*.45,span*.35).face(),(0,0,0),(0,0,h),90),{**meta,'twist angle':90}
    if name=='mobius-strip':return mobius(r,pitch,t),{**meta,'half twists':1,'construction':'closed faceted thickening of a Mobius center surface'}
    if name=='trefoil-knot':
        vertices=[];triangles=[];segments=128;sides=16
        centers=[]
        for i in range(segments):
            a=2*math.pi*i/segments
            centers.append(np.array([span/6*(2+math.cos(3*a))*math.cos(2*a),span/6*(2+math.cos(3*a))*math.sin(2*a),h*.25*math.sin(3*a)]))
        for i,center in enumerate(centers):
            tangent=centers[(i+1)%segments]-centers[(i-1)%segments];tangent/=np.linalg.norm(tangent)
            normal=np.cross(tangent,[0,0,1]);normal/=np.linalg.norm(normal);other=np.cross(tangent,normal)
            for j in range(sides):
                a=2*math.pi*j/sides;vertices.append(center+t*.5*(normal*math.cos(a)+other*math.sin(a)))
        for i in range(segments):
            for j in range(sides):
                a=i*sides+j;b=i*sides+(j+1)%sides;c=((i+1)%segments)*sides+(j+1)%sides;d=((i+1)%segments)*sides+j
                triangles.extend([(a,b,c),(a,c,d)])
        return triangulated_solid(vertices,triangles),{**meta,'construction':'closed faceted tube along a periodic trefoil centerline','path samples':segments,'cross-section sides':sides}
    if name in {'wave-form','ribbon-form','swoosh-form','splined-contour-solid'}:
        sections=[]
        for i in range(49):
            a=i/48;z=h*.2*math.sin(2*math.pi*a)
            scale=math.sin(math.pi*a)*.8+.2 if name=='swoosh-form' else 1
            section=Plane(origin=((a-.5)*span,0,z),x_dir=(0,1,0),z_dir=(1,0,0))*Rectangle(pitch*scale,t)
            sections.append(section)
        return loft(sections,ruled=True),{**meta,'construction':'continuous ruled ribbon through 49 sampled sections'}
    if name=='gyroid-lattice':
        band=t*math.pi/pitch
        return gyroid_solid(span,span,h,pitch,band),{**meta,'construction':'closed faceted nodal gyroid band','band level':band,'uniform wall thickness':False}
    if name=='strut-lattice':
        beams=[]
        for a in (-span/2,0,span/2):
            for b in (-span/2,0,span/2):
                beams.append(Pos(a,b,h/2)*Box(t,t,h))
        for z in (0,h/2,h):
            for a in (-span/2,0,span/2):
                beams.extend([Pos(a,0,z)*Box(t,span+t,t),Pos(0,a,z)*Box(span+t,t,t)])
        return fused(beams),{**meta,'network':'three-dimensional orthogonal struts'}
    if name=='honeycomb-lattice':
        cells=[];rr=pitch/math.sqrt(3)
        for i in range(-2,3):
            for j in range(-2,3):
                cell=RegularPolygon(rr,6)-RegularPolygon(rr-t,6)
                cells.append(Pos(i*rr*1.5,(j+i/2)*pitch,0)*extrude(cell,amount=h))
        return fused(cells)&Box(span,span,h,align=ZMIN),meta
    if name=='voronoi-shell':
        from scipy.spatial import SphericalVoronoi
        points=[]
        for i in range(16):
            z=1-2*(i+.5)/16;a=i*math.pi*(3-math.sqrt(5));s=math.sqrt(1-z*z)
            points.append((r*s*math.cos(a),r*s*math.sin(a),r*z))
        sv=SphericalVoronoi(points,radius=r);sv.sort_vertices_of_regions()
        shell=Sphere(r)-Sphere(r-t)
        for seed,region in zip(points,sv.regions):
            normal=np.asarray(seed)/r
            xdir=np.cross(normal,[0,0,1]);xdir/=np.linalg.norm(xdir);ydir=np.cross(normal,xdir)
            polygon=[(float(np.dot(sv.vertices[v]-seed,xdir))*.65,float(np.dot(sv.vertices[v]-seed,ydir))*.65) for v in region]
            plane=Plane(origin=tuple(normal*(r-2*t)),x_dir=tuple(xdir),z_dir=tuple(normal))
            shell-=extrude(plane*Polygon(*polygon,align=None),amount=r*2)
        return shell,{**meta,'cells':16,'construction':'spherical shell with projected Voronoi-cell apertures'}
    if name=='topology-optimized-form':
        pts=[(-span/2,0,0),(0,0,h),(span/2,0,0)]
        legs=[tube([pts[0],pts[1]],t),tube([pts[1],pts[2]],t),tube([pts[0],pts[2]],t*.65)]
        pads=[Pos(x,0,0)*Box(pitch,pitch,t,align=ZMIN) for x in (-span/2,span/2)]
        return fused(legs+pads),{**meta,'construction':'topology-inspired load-path specimen; no optimization was executed'}
    if name=='parametric-fin-wall':
        base=Box(span,span,t,align=ZMIN)
        fins=[Pos(0,y,t)*Box(span,t,h,align=ZMIN) for y in np.arange(-span/2+t,span/2,pitch)]
        return fused([base,*fins]),meta
    if name=='faceted-gem-form':return loft([Vertex(0,0,0),Pos(0,0,h*.55)*RegularPolygon(r,12),Pos(0,0,h)*RegularPolygon(r*.5,12)],ruled=True),meta
    if name=='terrain-form':
        # One continuous height field; shared top vertices and a closed base.
        n=9;vertices=[];triangles=[]
        for i in range(n):
            for j in range(n):
                x=span*(i/(n-1)-.5);y=span*(j/(n-1)-.5)
                z=t+h*.35*(1+math.sin(x/pitch)*math.cos(y/pitch))
                vertices.append((x,y,z))
        for i in range(n-1):
            for j in range(n-1):
                a=i*n+j;b=(i+1)*n+j;c=b+1;d=a+1;triangles.extend([(a,b,c),(a,c,d)])
        rim=[i*n for i in range(n)]+[(n-1)*n+j for j in range(1,n)]+[i*n+n-1 for i in range(n-2,-1,-1)]+[j for j in range(n-2,0,-1)]
        bottom=[]
        for top in rim:bottom.append(len(vertices));vertices.append((*vertices[top][:2],0))
        for i,a in enumerate(rim):
            j=(i+1)%len(rim);b=rim[j];c=bottom[j];d=bottom[i];triangles.extend([(a,b,c),(a,c,d)])
        center=len(vertices);vertices.append((0,0,0))
        triangles.extend((center,bottom[(i+1)%len(bottom)],bottom[i]) for i in range(len(bottom)))
        return triangulated_solid(vertices,triangles),{**meta,'construction':'closed faceted height field'}
    if name=='kinetic-panel':
        panel_depth=min(span*.5,pitch*.35/math.sin(math.radians(12)))
        return Compound(children=[Pos((i-2)*pitch,0,0)*Rot(0,0,(-1)**i*12)*Box(pitch*.5,panel_depth,t) for i in range(5)]),{**meta,'motion':'static separated panel elements'}
    raise ValueError('unknown freeform '+name)
