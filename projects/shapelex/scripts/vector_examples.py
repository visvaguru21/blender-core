"""Parameter-driven conceptual diagrams; quantities are illustrative, not CAD evidence."""
import math
from html import escape

BLUE='#335e7a'
ORANGE='#ff7a1a'


def values(entry):return {d['label'].lower():float(d['value']) for d in entry['sampleDims']}


def continuity_vector(entry):
    n=entry['id'];p=values(entry);span=p.get('curve span',40);rise=p.get('rise',10)
    order={'positional-continuity':0,'tangent-continuity':1,'curvature-continuity':2,'g3-continuity':3}.get(n)
    if order is None and n!='curvature-comb':return None
    paths=[]
    def ordinate(x,right):
        u=x/(span/2)
        if order==0:return rise*(.2*u*u+(.3*u if right else 0))
        if order==1:return rise*(.55 if right else .25)*u*u
        if order==2:return rise*(.25*u*u+(.2 if right else .1)*u**3)
        if order==3:return rise*(.25*u*u+.1*u**3+(.1 if right else .04)*u**4)
        return rise*.6*u*u
    for right in (False,True):
        pts=[]
        for i in range(61):
            x=(i/60 if right else i/60-1)*span/2;y=ordinate(x,right)
            pts.append(f'{390+x/span*200:.3f},{270-y/max(rise,1e-9)*100:.3f}')
        paths.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{ORANGE if right else BLUE}" stroke-width="5"/>')
    if n=='curvature-comb':
        # For y=a*x^2, curvature is 2a/(1+(2ax)^2)^(3/2).
        a=rise*.6/(span/2)**2
        for i in range(17):
            x=span*(i/16-.5);y=a*x*x;dy=2*a*x;k=2*a/(1+dy*dy)**1.5
            px=390+x/span*200;py=270-y/rise*100;length=k*span*25
            nx=-dy/math.sqrt(1+dy*dy);ny=1/math.sqrt(1+dy*dy)
            paths.append(f'<path d="M{px:.3f} {py:.3f}l{nx*length:.3f} {-ny*length:.3f}" stroke="{ORANGE}" stroke-width="2"/>')
    else:
        paths.append(f'<circle cx="390" cy="270" r="5" fill="{BLUE}"/><path d="M390 175v130" stroke="#6b7280" stroke-width="1.5" stroke-dasharray="5 5"/><text x="390" y="330" text-anchor="middle" class="dim">G{order} join</text>')
    return ''.join(paths)


def topology_vector(entry):
    n=entry['id'];p=values(entry)
    if n in {'n-gon','quad','face','loop','pole'}:
        count=int(p.get('sides',p.get('boundary sides',p.get('edge count',p.get('edge valence',5)))))
        if count<3 or count>20:raise ValueError('polygon count must be between 3 and 20')
        points=[(390+95*math.cos(-math.pi/2+2*math.pi*i/count),245+75*math.sin(-math.pi/2+2*math.pi*i/count)) for i in range(count)]
        outline=f'<polygon points="{" ".join(f"{x:.3f},{y:.3f}" for x,y in points)}" fill="{"none" if n=="loop" else "#dce2e8"}" stroke="{BLUE}" stroke-width="4"/>'
        if n=='pole':
            outline+=''.join(f'<path d="M390 245L{x:.3f} {y:.3f}" stroke="{BLUE}" stroke-width="3"/>' for x,y in points)
            outline+=f'<circle cx="390" cy="245" r="8" fill="{ORANGE}"/>'
        return outline
    if n=='mesh':
        rows=int(p.get('rows',4));cols=int(p.get('columns',4))
        return ''.join(f'<path d="M{300+i*180/cols:g} 180v135" stroke="{BLUE}" stroke-width="2.5"/>' for i in range(cols+1))+''.join(f'<path d="M300 {180+j*135/rows:g}h180" stroke="{BLUE}" stroke-width="2.5"/>' for j in range(rows+1))
    if n=='nurbs':
        pts=[(300,280),(340,175),(435,310),(480,205)]
        return f'<polyline points="{" ".join(f"{x},{y}" for x,y in pts)}" fill="none" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="6 4"/><path d="M300 280C340 175 435 310 480 205" fill="none" stroke="{BLUE}" stroke-width="5"/>'+''.join(f'<rect x="{x-4}" y="{y-4}" width="8" height="8" fill="{ORANGE}"/>' for x,y in pts)
    if n in {'manifold','non-manifold'}:
        count=int(p.get('incident faces',2))
        faces=[f'<path d="M350 300l80-70 {dx} {dy} -80 70z" fill="{color}" stroke="{BLUE}" stroke-width="3"/>' for dx,dy,color in [(-55,-45,'#dce2e8'),(50,40,'#b8c7d4'),(5,-80,'#ffe1ca')][:count]]
        return ''.join(faces)+f'<path d="M350 300l80-70" stroke="{ORANGE}" stroke-width="6"/>'
    if n=='edge-ring':
        count=int(p.get('edge count',6));s=''
        for i in range(count+1):
            x=300+i*180/count
            s+=f'<path d="M{x:g} 190v110" stroke="{ORANGE if i<count else BLUE}" stroke-width="3"/>'
        return s+f'<path d="M300 190h180m-180 110h180" stroke="{BLUE}" stroke-width="3"/>'
    return None


def drafting_override(entry):
    if entry['category']=='continuity':return continuity_vector(entry)
    if entry['category']=='topology':return topology_vector(entry)
    if entry['category']=='view' and entry['id'] in {'isometric-view','dimetric-view','trimetric-view','perspective-view','orthographic-view','front-view','rear-view','top-view','bottom-view','right-side-view','left-side-view','oblique-view','exploded-view'}:return view_vector(entry)
    return None


def view_vector(entry):
    """Project the same dimensioned rectangular specimen in every view."""
    n=entry['id'];p=values(entry)
    w=p.get('object width',40);d=p.get('object depth',30);h=p.get('object height',20)
    cameras={'front-view':(0,-1,0),'rear-view':(0,1,0),'top-view':(0,0,1),
             'bottom-view':(0,0,-1),'right-side-view':(1,0,0),'left-side-view':(-1,0,0),
             'orthographic-view':(0,-1,0),'dimetric-view':(1,-1,.65),'trimetric-view':(1,-.7,.5)}
    direction=cameras.get(n,(1,-1,1))
    def dot(a,b):return sum(x*y for x,y in zip(a,b))
    def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    def unit(v):
        length=math.sqrt(dot(v,v));return tuple(x/length for x in v)
    toward=unit(direction)
    up_hint=(0,1,0) if abs(toward[2])>.99 else (0,0,1)
    right=unit(cross(up_hint,toward));up=unit(cross(toward,right))
    faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    normals=[(-1,0,0),(1,0,0),(0,-1,0),(0,1,0),(0,0,-1),(0,0,1)]
    models=[]
    if n=='exploded-view':
        gap=p.get('separation',8)
        for z0,z1 in ((0,h/2),(h/2+gap,h+gap)):
            models.append([(x,y,z) for x in (-w/2,w/2) for y in (-d/2,d/2) for z in (z0,z1)])
    else:models=[[(x,y,z) for x in (-w/2,w/2) for y in (-d/2,d/2) for z in (-h/2,h/2)]]
    projected=[]
    for model in models:
        coords=[]
        for point in model:
            x=dot(point,right);y=dot(point,up)
            if n=='perspective-view':
                factor=max(w,d,h)*3/(max(w,d,h)*3-dot(point,toward));x*=factor;y*=factor
            if n=='oblique-view':x=point[0]+point[1]*.5;y=point[2]+point[1]*.5
            coords.append((x,y))
        projected.append(coords)
    all_points=[point for model in projected for point in model]
    x0=min(x for x,y in all_points);x1=max(x for x,y in all_points);y0=min(y for x,y in all_points);y1=max(y for x,y in all_points)
    scale=min(180/max(x1-x0,1e-9),135/max(y1-y0,1e-9))
    def pixel(point):return (390+(point[0]-(x0+x1)/2)*scale,245-(point[1]-(y0+y1)/2)*scale)
    result=[]
    for model in projected:
        if n=='hidden-line':
            for i,a in enumerate(model):
                for j,b in enumerate(model):
                    if j>i and (i^j) in {1,2,4}:
                        aa=pixel(a);bb=pixel(b)
                        result.append(f'<path d="M{aa[0]:.2f} {aa[1]:.2f}L{bb[0]:.2f} {bb[1]:.2f}" stroke="#6b7280" stroke-width="2" stroke-dasharray="5 5"/>')
        for index,(face,normal) in enumerate(zip(faces,normals)):
            if dot(normal,toward)<=0:continue
            coords=[pixel(model[i]) for i in face]
            result.append(f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x,y in coords)}" fill="{["#b8c7d4","#dce2e8","#cad3dc"][index%3]}" stroke="{BLUE}" stroke-width="3"/>')
    if any(word in n for word in ('section','cutaway')):
        # Section annotation is over the known specimen, not a fabricated CAD mesh.
        result.append(f'<path d="M300 245h180" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="8 5"/>')
        for i in range(8):
            x=325+i*14;result.append(f'<path d="M{x} 253l12 18" stroke="{ORANGE}" stroke-width="1.5"/>')
    if n in {'detail-view','removed-section'}:
        result.append(f'<circle cx="455" cy="285" r="22" fill="none" stroke="{ORANGE}" stroke-width="3"/><path d="M470 270l25-25" stroke="{ORANGE}" stroke-width="2"/>')
    if n=='centre-mark':result.append(f'<path d="M375 245h30m-15-15v30" stroke="{ORANGE}" stroke-width="2"/>')
    if n=='cutting-plane-line':result.append(f'<path d="M290 245h200" stroke="{ORANGE}" stroke-width="4" stroke-dasharray="12 4 2 4"/>')
    if n=='break-line':result.append(f'<path d="M375 170v45l-10 12 20 16-20 16 10 12v50" fill="none" stroke="{ORANGE}" stroke-width="3"/>')
    return ''.join(result)
