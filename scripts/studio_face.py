"""Build an adjustable, low-density facial cage and inspect the actual opening boundaries."""
import json
from collections import Counter,defaultdict
from math import pi,sin,cos
import numpy as np
import bpy
from vendor.reconstruction.sections import surface


def _size(n,m=2):
    if type(n) is not int or not m<=n<=128:
        raise ValueError("Use integer section counts between the minimum and 128.")
    return n


def head(name, fit, *, eyes, mouth, scale=1., offset=(0,0,0), eye_columns=8,
         lip_columns=8, side_columns=4, back_columns=16, supports=(.48,.78,1.),
         collection=None, material=None):
    """Create a new symmetric cage from a face sections fit. x right, v down, depth forward.

    eyes = (positive cx, v, half width, half height, outer corner lift).
    mouth = (v, half width, resting half gap, full open height).
    The aperture covers four grid rows. Existing objects are never retopologized.
    """
    if not isinstance(name,str) or not name.strip() or '\0' in name or len(name.encode())>63 or name in bpy.data.objects:
        raise ValueError("Choose a new object name up to 63 UTF-8 bytes.")
    cx,cv,rx,ry,lift=map(float,eyes)
    mv,mw,gap,aperture=map(float,mouth)
    if (len(offset)!=3 or not np.isfinite([*eyes,*mouth,*offset,scale,*supports]).all()
            or min(rx,ry,cx,mw,gap,scale)<=0 or gap*2>=aperture):
        raise ValueError("Supply finite positive dimensions and a small resting gap.")
    if len(supports)<2 or supports[-1]!=1 or min(np.diff([0,*supports]))<=0:
        raise ValueError("Use increasing support fractions ending at 1.")
    ec,lc=_size(eye_columns,4),_size(lip_columns,4)
    side,back=_size(side_columns),_size(back_columns,6)
    if lc%2:
        raise ValueError("Use an even lip_columns value.")
    bridge=2
    half=bridge+ec+side
    nc=half*2+back
    if lc//2>=half-2:
        raise ValueError("Too many lip columns.")
    rows=fit['rows']
    h=[r['v']for r in rows]
    widths=[r['half']for r in rows]
    if len(h)<3 or not np.isfinite(h+widths).all() or min(np.diff(h))<=0 or min(widths)<=0:
        raise ValueError("Use a complete fitted profile with increasing v and positive half widths.")
    def width(v):
        return float(np.interp(v,h,widths))
    ex=rx*1.23
    eu=cv-1.52*ry-abs(lift)
    ed=cv+1.52*ry+abs(lift)
    mu=mv-max(.57*mw,.48*aperture)
    md=mv+max(.72*mw,aperture*.95)
    lip_x=mw*1.40
    if not (h[0]<eu<ed<mu<md<h[-1] and cx>ex):
        raise ValueError("Separate the eye and mouth supports inside the fitted profile.")
    if any((eu<=v<=ed and width(v)<=cx+ex) or (mu<=v<=md and width(v)<=lip_x)
           for v in [*h,eu,ed,mu,md]):
        raise ValueError("An aperture reaches a temple or jaw. Check the measured opening width.")
    # Fit-aware longitudinal sampling concentrates new rows only near the openings.
    bands=list(np.linspace(eu,ed,5))+[mu,(mu+mv)*.5,mv,(mv+md)*.5,md]
    levels=sorted(set(bands+[v for v in h if (v<eu or ed<v<mu or v>md) and
                              min(abs(v-t)for t in bands)>.0025*(h[-1]-h[0])]+[h[0],h[-1]]))
    top,lip=levels.index(eu),levels.index(mu)
    bi=half-lc//2
    cuts=[(half+bridge,top,ec,'Eye.L',cx,cv,rx,1),
          (side,top,ec,'Eye.R',-cx,cv,rx,-1),
          (bi,lip,lc,'Mouth',0.,mv,mw,0)]
    parts={};rings={};motions={}
    points=[];idx={};faces=[];corner_uv=[];uv=[]
    # Map a common column sequence to narrower central strips at different heights.
    def eye_layout(w):
        inner,outer=cx-ex,cx+ex
        return np.r_[np.linspace(0,inner,bridge+1),np.linspace(inner,outer,ec+1)[1:],
                     outer+(w-outer)*np.sin(np.linspace(0,pi/2,side+1)[1:])]
    def lip_layout(w):
        return np.r_[np.linspace(0,lip_x,lc//2+1),lip_x+(w-lip_x)*np.sin(np.linspace(0,pi/2,half-lc//2+1)[1:])]
    def profile(v):
        w=width(v)
        if v<eu:
            a=eye_layout(width(eu))/width(eu)
            u=(v-h[0])/(eu-h[0])
            x=w*((1-u)*np.sin(np.linspace(0,pi/2,half+1))+u*a)
        elif v<=ed:
            x=eye_layout(w)
        elif v<mu:
            t=(v-ed)/(mu-ed)
            x=w*((1-t)*eye_layout(width(ed))/width(ed)+t*lip_layout(width(mu))/width(mu))
        elif v<=md:
            x=lip_layout(w)
        else:
            a=lip_layout(width(md))/width(md)
            t=(v-md)/(h[-1]-md)
            x=w*((1-t)*a+t*np.sin(np.linspace(0,pi/2,half+1)))
        x[-1]=w
        return np.r_[-x[:0:-1],x,w*np.cos(np.linspace(0,pi,back+1)[1:-1])]
    def chart(j,v):
        return (.02+.82*j/nc,.02+.96*(h[-1]-v)/(h[-1]-h[0]))
    for r,v in enumerate(levels):
        for j,x in enumerate(profile(v)):
            if any(u<j<u+n and y<r<y+4 for u,y,n,*_ in cuts):
                continue
            idx[r,j]=len(points)
            points.append([x,v,0.,j>half*2])
            uv.append(chart(j,v))
    for r in range(len(levels)-1):
        for j in range(nc):
            if any(u<=j<u+n and y<=r<y+4 for u,y,n,*_ in cuts):
                continue
            seq=[(r,j),(r+1,j),(r+1,j+1),(r,j+1)]
            faces.append([idx[i,b%nc] for i,b in seq])
            corner_uv.append([chart(b,levels[i])for i,b in seq])
    for x0,y,n,label,xcenter,vcenter,span,signed in cuts:
        outer=([idx[y,x0+j] for j in range(n)]+[idx[y+j,x0+n] for j in range(4)]+
               [idx[y+4,x0+n-j]for j in range(n)]+[idx[y+4-j,x0]for j in range(4)])
        per=len(outer);prev=outer
        parts[label]=[]
        for a in supports:
            subs=[]
            for i,base in enumerate(outer):
                angle=(i+2)*2*pi/per
                u=-cos(angle);s=sin(angle);falloff=abs(s)**1.25
                x,v=points[base][:2]
                def rim(key):
                    at=span*u
                    if signed:
                        line=vcenter-lift*u*signed
                        if key.startswith('Blink'):
                            at_v=line+.42*ry*falloff
                        else:
                            at_v=line-ry*(1.07 if s>=0 else -.93)*falloff
                        recess=.065*ry*falloff*a*a
                    else:
                        wide,high,bias,curve={'Open':(1.,.5*aperture,.24*aperture,0.),
                            'Wide':(1.12,.17*aperture,.03*aperture,.06*mw),
                            'Round':(.62,.44*aperture,.16*aperture,0.),
                            'Smile':(1.05,gap,0.,.12*mw)}.get(key,(1.,gap,0.,0.))
                        at*=wide
                        at_v=mv+(bias-(high if s>=0 else -high))*falloff-curve*u*u
                        recess=.035*mw*a*a*falloff
                    return [x+(xcenter+at-x)*a,v+(at_v-v)*a,recess,0]
                neutral=rim('')
                j=len(points);subs.append(j)
                points.append(neutral);parts[label].append(j)
                for key in (['Blink'+label[-2:]] if signed else ['Open','Wide','Round','Smile']):
                    motions.setdefault(key,{})[j]=rim(key)
                uv0=uv[base];uv1=chart(x0+n*(.5+.40*u),rim('')[1])
                uv.append(tuple((1-a)*q+a*w for q,w in zip(uv0,uv1)))
            for j in range(per):
                t=(j+1)%per
                cell=[prev[j],subs[j],subs[t],prev[t]]
                faces.append(cell);corner_uv.append([uv[k] for k in cell])
            prev=subs
        # Ordered left corner, upper contour, right corner, lower contour.
        rings[label]=prev[-2:]+prev[:-2]

    def place(points):
        x,v,d,backside=np.asarray(points,dtype=float).T
        depth=surface(fit,x,v)
        mask=backside>0
        if mask.any():
            depth[mask]=surface(fit,x[mask],v[mask],rear=True)
        co=scale*np.column_stack((x,d-depth,-v))
        if not np.isfinite(co).all():
            raise ValueError('Invalid section or feature coordinates.')
        return co
    xyz=place(points)
    targets={k:place(list(val.values())) for k,val in motions.items()}
    # Small, separately charted crown and chin caps. Preserve quad loops on the face.
    for r,sgn,v0 in [(0,1,.25),(len(levels)-1,-1,.75)]:
        cap=[idx[r,j] for j in range(nc)][::sgn]
        q=xyz[cap,:2]
        bounds=np.ptp(q,axis=0)
        if min(bounds)<=1e-8:
            raise ValueError("Use a small but finite crown and chin section.")
        faces.append(cap)
        local=(q-q.min(0))/bounds
        if sgn<0:
            local[:,0]=1-local[:,0]
        corner_uv.append((local*.115+[.865,v0-.0575]).tolist())
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(xyz.tolist(),[],faces);mesh.update()
    if any(t.area<=1e-12 for t in mesh.loop_triangles):
        bpy.data.meshes.remove(mesh)
        raise ValueError("Degenerate face cage. Check the scale or fit.")
    layer=mesh.uv_layers.new(name="FaceUV")
    for face,coords in zip(mesh.polygons,corner_uv):
        face.use_smooth=True
        for i,co in zip(face.loop_indices,coords):
            layer.uv[i].vector=co
    obj=bpy.data.objects.new(name,mesh);obj.location=offset
    (collection if collection is not None else bpy.context.scene.collection).objects.link(obj)
    if material is not None:
        mesh.materials.append(material)
    for label,ids in parts.items():
        obj.vertex_groups.new(name=label).add(ids,1,'REPLACE')
        obj.vertex_groups.new(name='Rim.'+label).add(rings[label],1,'REPLACE')
    obj['studio_rims']=json.dumps(rings)
    obj['studio_face']=json.dumps(dict(fit=fit,eyes=eyes,mouth=mouth,scale=scale,offset=list(offset),
        eye_columns=ec,lip_columns=lc,side_columns=side,back_columns=back,supports=supports),ensure_ascii=False,allow_nan=False)
    obj.shape_key_add(name='Basis',from_mix=False)
    for key,ids in motions.items():
        block=obj.shape_key_add(name=key,from_mix=False)
        block.value=0.
        for i,co in zip(ids,targets[key]):
            block.data[i].co=co
    return obj


def _boundary_loops(mesh):
    counts=Counter(tuple(sorted(e)) for p in mesh.polygons for e in p.edge_keys)
    neighbors=defaultdict(set)
    for (a,b),k in counts.items():
        if k==1:
            neighbors[a].add(b)
            neighbors[b].add(a)
    pending=set(neighbors)
    loops=[];broken=0
    while pending:
        start=min(pending)
        group=set()
        stack=[start]
        while stack:
            i=stack.pop()
            if i not in pending:
                continue
            pending.remove(i);group.add(i)
            stack.extend(neighbors[i]-group)
        if all(len(neighbors[j])==2 for j in group):
            loops.append(group)
        else:
            broken+=1
    return counts,loops,broken


def inspect(cfg,out,label):
    """Report real boundaries. Run closure checks only on declared ordered rims."""
    from studio_review import check_keys,meshes,coords,positive
    check_keys(cfg,"object rims expected_loops blink_tolerance require_motion max_vertices","face")
    obj,=meshes(dict(objects=[cfg['object']]))
    me=obj.data
    counts,loops,broken=_boundary_loops(me)
    stats=Counter(len(p.vertices)for p in me.polygons)
    kp=me.shape_keys
    basis=coords(kp.reference_key.data if kp else me.vertices)
    rims=cfg.get("rims")
    if rims is None:
        rims=json.loads(obj.get('studio_rims','{}'))
    issues=[]
    over=sum(n>2 for n in counts.values())
    if over or broken:
        issues.append(f"{over} overused edges and {broken} irregular boundaries")
    if 'max_vertices' in cfg and len(basis)>cfg['max_vertices']:
        issues.append("Vertex count exceeds the supplied cage budget")
    if 'expected_loops' in cfg and len(loops)!=cfg['expected_loops']:
        issues.append("Unexpected number of mesh boundaries")
    def separation(p):
        n=len(p)//2
        gap=np.linalg.norm(p[1:n]-p[:n:-1],axis=1)
        return dict(max=float(gap.max()),center=float(gap[(n-1)//2]))
    tol=positive(cfg.get('blink_tolerance',1e-6),True)
    measured={}
    for name,ids in rims.items():
        if (not isinstance(ids,list) or len(ids)<6 or len(ids)%2 or any(type(j)is not int for j in ids)
                or len(set(ids))!=len(ids) or set(ids) not in loops
                or any(counts[tuple(sorted(edge))]!=1 for edge in zip(ids,ids[1:]+ids[:1]))):
            issues.append(name+" no longer matches an ordered opening. Inspect topology.")
            continue
        base=basis[ids]
        motion={}
        for key in ({'Eye.L':['Blink.L'],'Eye.R':['Blink.R'],
                     'Mouth':['Open','Round','Wide','Smile']}.get(name,[])):
            block=kp.key_blocks.get(key) if kp else None
            if block is None:
                if cfg.get('require_motion',False):
                    issues.append("Missing "+key)
                continue
            if not kp.use_relative or block.relative_key!=kp.reference_key or block.vertex_group:
                issues.append(key+' needs an evaluated control test')
                continue
            target=coords(block.data)[ids]
            motion[key]=[separation(base+(target-base)*a)for a in (0,.25,.50,.75,1)]
            if key.startswith('Blink') and (motion[key][-1]['max']>tol or motion[key][0]['center']<=tol):
                issues.append(key+' does not fully open and close at the rim')
            if key=='Open' and motion[key][-1]['center']<=motion[key][0]['center']+tol:
                issues.append('Mouth fails to open')
        measured[name]=dict(points=len(ids),span=np.ptp(base,axis=0),gap=separation(base),motion=motion)
    if cfg.get('require_motion') and set(measured)!={'Eye.L','Eye.R','Mouth'}:
        issues.append("Need all three verified feature rims for the motion check")
    return dict(object=obj.name,vertices=len(basis),face_sides=dict(stats),
                boundary_sizes=sorted(len(x)for x in loops),edges_over_two=over,
                irregular=broken,rims=measured,issues=issues)
