"""Horizontal sections of hair meshes. Work in Blender world space, Z up."""
from collections import Counter,defaultdict
from math import cos, sin, radians, isfinite
from html import escape
import bpy
import numpy as np

from studio_review import meshes,coords,check_keys,positive,count


def geometry(obj, evaluated=False):
    o=obj
    if evaluated:
        if obj.name not in bpy.context.view_layer.objects:
            raise ValueError("Evaluated mesh excluded from view layer: "+obj.name)
        o=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data=o.data
    m=np.array(o.matrix_world)
    v=coords(data.vertices if evaluated or not data.shape_keys else data.shape_keys.reference_key.data)
    if not len(v) or not len(data.polygons):
        raise ValueError("Empty hair mesh: "+obj.name)
    t=np.empty(3*len(data.loop_triangles),np.int32)
    data.loop_triangles.foreach_get('vertices',t)
    return v@m[:3,:3].T+m[:3,3], t.reshape((-1,3))


def section(p,f,z,owner):
    # A shared mesh edge gives exactly one graph node, even at a painted seam.
    above=p[:,2]>z
    cross=(above[f].sum(1)%3)!=0
    tri=f[cross]
    if not len(tri):
        return []
    sides=np.stack((tri,np.roll(tri,-1,axis=1)),axis=2)
    cut=sides[above[sides[:,:,0]]!=above[sides[:,:,1]]]
    edges,iv=np.unique(np.sort(cut,axis=1),axis=0,return_inverse=True)
    flat=iv.reshape((-1,2))
    lo,hi=p[edges[:,0]],p[edges[:,1]]
    q=lo[:,:2]+(hi[:,:2]-lo[:,:2])*((z-lo[:,2])/(hi[:,2]-lo[:,2]))[:,None]
    near=defaultdict(list)
    for j,(a,b) in enumerate(flat):
        near[a].append(j)
        near[b].append(j)
    todo=set(range(len(flat)))
    names=owner[cross]
    answer=[]
    while todo:
        start=min(todo)
        stack=[start]
        js=[]
        while stack:
            i=stack.pop()
            if i not in todo:
                continue
            todo.remove(i)
            js.append(i)
            for j in flat[i]:
                stack.extend(k for k in near[j] if k in todo)
        ids=np.unique(flat[js])
        seg=q[flat[js]]
        answer.append((int(names[start]),seg,all(len(near[j])==2 for j in ids)))
    return answer


def read_depth(rings,cols,threshold,width):
    seen=Counter()
    hits=Counter()
    if not rings:
        return None,seen,hits
    xx=np.concatenate([s[:,:,0].ravel() for _,s in rings])
    x=np.linspace(xx.min(),xx.max(),cols+2)[1:-1]
    count=np.zeros(cols,int)
    best=np.full(cols,-np.inf)
    owner=np.full(cols,-1)
    spans=[]
    overlap=np.zeros(cols)
    invalid=np.zeros(cols,bool)
    for j,(name,seg) in enumerate(rings):
        a,b=seg[:,0],seg[:,1]
        u,v=np.nonzero((a[:,0,None]>x)!=(b[:,0,None]>x))
        if len(v)==0:
            continue
        depth=a[u,1]+(x[v]-a[u,0])*(b[u,1]-a[u,1])/(b[u,0]-a[u,0])
        widths=np.bincount(v,minlength=cols)
        invalid |= (widths%2!=0)
        ix=np.lexsort((depth,v))
        v=v[ix]
        offset=np.arange(len(v))-np.maximum.accumulate(np.where(np.diff(v,prepend=-1)!=0,np.arange(len(v)),0))
        slice_depth=np.full((cols,int(widths.max())),np.nan)
        slice_depth[v,offset]=depth[ix]
        upper=np.full(cols,-np.inf)
        for left,right in zip(slice_depth[:,::2].T,slice_depth[:,1::2].T):
            for aa,bb,prior in spans:
                if j!=prior:
                    overlap=np.fmax(overlap,np.minimum(right,bb)-np.maximum(left,aa))
            spans.append((left,right,j))
            upper=np.where(right-left>1e-9,np.maximum(upper,right),upper)
        count+=np.isfinite(upper)
        owner[upper>best]=name
        best=np.maximum(upper,best)
        seen[name]+=int(np.sum(np.isfinite(upper)))
    valid=(count>0)&~invalid
    hits.update(owner[valid].tolist())
    return dict(covered=int(valid.sum()),multiple=int(((count>1)&valid).sum()),
                embedded=int(((overlap>threshold*width)&valid).sum()),
                deep=int(((overlap>.05*width)&valid).sum()),
                invalid_columns=int(invalid.sum())),seen,hits


def sheet(panels,names,path,axis):
    colors=['#2a8093','#c2624f','#7766ae','#b48327','#5a9254','#be6693','#4675c6']
    xz=[s for _,rings in panels for _,s,_ in rings]
    body=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="920" viewBox="0 0 1000 920">',
          '<rect width="1000" height="920" fill="#f1f4f9"/>',
          '<g font-family="sans-serif" fill="#203249"><text x="24" y="41" font-size="23">Hair sections · '+escape(axis)+'</text>',
          '<text x="964" y="42" font-size="15" text-anchor="end">solid = closed   /   dashes = open</text>']
    scale=1.
    center=0.
    if xz:
        data=np.concatenate(xz)
        center=(data[:,:,0].min()+data[:,:,0].max())/2
        depth=max(np.ptp(np.concatenate([s for _,s,_ in rings])[:,:,1]) for _,rings in panels if rings)
        scale=min(758/max(np.ptp(data[:,:,0]),1e-9),148/max(depth,1e-9))
    for i,(z,rings)in enumerate(panels):
        row=163+i*210
        body.append(f'<rect x="17" y="{row-90}" width="966" height="183" rx="14" fill="white"/>')
        body.append(f'<text x="35" y="{row-12}" font-size="18">Z {z:.5g}</text>')
        body.append(f'<text x="35" y="{row+16}" font-size="14">{sum(int(r[2]) for r in rings)} / {len(rings)} closed</text>')
        if not rings:
            continue
        d=np.concatenate([s for _,s,_ in rings])[:,:,1]
        mid=(d.min()+d.max())/2
        for j,(idx,s,closed) in enumerate(rings):
            pts=(s-[center,mid])*[scale,-scale]+[573,row]
            dash='' if closed else ' stroke-dasharray="3,3"'
            lines=''.join(f'M{a:.2f},{b:.2f}L{c:.2f},{e:.2f}' for (a,b),(c,e) in pts)
            body.append(f'<path stroke="{colors[(idx+j)%7]}" stroke-width="2.1" fill="none"{dash} d="{lines}"><title>{escape(names[idx])}</title></path>')
    path.write_text(''.join(body)+'</g></svg>','utf8')


def inspect(cfg,out,label):
    check_keys(cfg,"objects collections evaluated reference_width reference_object top bottom samples columns threshold min_span angles range max_overlap require_closed check_self","hair")
    for flag in ('evaluated','require_closed','check_self'):
        if flag in cfg and type(cfg[flag])!=bool:
            raise ValueError('Use a boolean for '+flag)
    obs=meshes(cfg)
    names=[o.name for o in obs]
    use=cfg.get('evaluated',False)
    pv,faces,owners=[],[],[]
    topology={};issues=[]
    start=0
    for idx,o in enumerate(obs):
        p,t=geometry(o,use)
        edges=np.sort(np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),axis=1)
        _,multiplicity=np.unique(edges,axis=0,return_counts=True)
        tri=p[t]
        volume=float(np.einsum('ij,ij->i',tri[:,0],np.cross(tri[:,1],tri[:,2])).sum()/6)
        audit=dict(boundaries=int((multiplicity==1).sum()),overused=int((multiplicity>2).sum()),
                   signed_volume=volume if np.all(multiplicity==2) else None)
        if cfg.get('require_closed') and not np.all(multiplicity==2):
            issues.append(o.name+': geometry has open or overused edges')
        if cfg.get('check_self'):
            from mathutils.bvhtree import BVHTree
            tree=BVHTree.FromPolygons(p,t,all_triangles=True)
            collisions=[(a,b) for a,b in tree.overlap(tree) if a<b and not set(t[a]).intersection(t[b])]
            audit.update(intersections=len(collisions),sample=collisions[:10])
            if collisions:
                issues.append(o.name+': non-adjacent triangles intersect')
        topology[o.name]=audit
        pv.append(p)
        faces.append(t+start)
        owners.extend([idx]*len(t))
        start+=len(p)
    p=np.concatenate(pv)
    f=np.concatenate(faces)
    owner=np.array(owners)
    if 'reference_object' in cfg and 'reference_width' in cfg:
        raise ValueError('Select reference_object or reference_width.')
    if 'reference_object' in cfg:
        ref=meshes(dict(objects=[cfg['reference_object']]))[0]
        head=geometry(ref,use)[0]
        width=positive(np.ptp(head[:,0]))
        top=float(head[:,2].min())
    else:
        width=positive(cfg.get('reference_width',np.ptp(p[:,0])))
        top=float(p[:,2].max())
    top=float(cfg.get('top',top))
    bottom=float(cfg.get('bottom',p[:,2].min()))
    if not isfinite(top+bottom) or top<=bottom:
        raise ValueError("Use a finite top Z above bottom Z.")
    ns=count(cfg.get('samples',49),1,501)
    cols=count(cfg.get('columns',513),9,4097)
    low,high=cfg.get('range',[.05217,.84917])
    if not 0<=low<high<=1:
        raise ValueError('range is an increasing pair of fractions in [0,1].')
    levels=np.linspace(low,high,ns) if ns>1 else [(low+high)/2]
    threshold=positive(cfg.get('threshold',.005),True)
    minspan=width*positive(cfg.get('min_span',.005),True)
    angles=cfg.get('angles',[0])
    if not isinstance(angles,list) or not angles or len(angles)>36 or not all(isfinite(x) for x in angles):
        raise ValueError("Supply 1–36 finite rear view angles.")
    views=[]
    a=p[f,2].min(1)
    b=p[f,2].max(1)
    def cut(frac):
        z=top+(bottom-top)*frac
        active=(a<=z)&(b>z)
        return z,section(p,f[active],z,owner[active])
    layers=[cut(t)for t in levels]
    panels=[cut(t)for t in [.0321,.2951,.5263,.8167]]
    for i,ang in enumerate(angles):
        totals=Counter();seen=Counter();hits=Counter()
        rad=radians(ang)
        matrix=np.array([[cos(rad),sin(rad)],[-sin(rad),cos(rad)]])
        def rotate(rings):
            large=[]
            for idx,seg,closed in rings:
                pts=seg@matrix
                if np.ptp(pts.reshape((-1,2)),axis=0).max()>=minspan:
                    large.append((idx,pts,closed))
            return large
        records=[]
        for z,rings in layers:
            large=rotate(rings)
            closed=[(idx,s) for idx,s,solid in large if solid]
            row=dict(z=z,closed=len(closed),open=len(large)-len(closed))
            d,s,h=read_depth(closed,cols,threshold,width)
            if d:
                row.update(d)
                totals.update(d);seen.update(s);hits.update(h)
            records.append(row)
        rays=totals['covered']
        frac=totals['embedded']/rays if rays else None
        opened=sum(r['open'] for r in records)
        if cfg.get('require_closed') and (opened or not rays):
            issues.append(f"{ang} degrees: missing closed sections or {opened} open cuts")
        if 'max_overlap'in cfg:
            limit=positive(cfg['max_overlap'],True)
            if limit>1:
                raise ValueError('Use a 0–1 overlap fraction.')
            if frac is None or frac>limit:
                issues.append(f"{ang} degrees: overlap unavailable or above {limit}")
        chart=out/f'{label}-{i+1}.svg'
        sheet([(z,rotate(r))for z,r in panels],names,chart,f'rear {ang:g} degrees')
        views.append(dict(degrees=ang,chart=chart.name,valid_rows=sum(r.get('covered',0)>0 for r in records),
                          open_sections=opened,covered=rays,overlap=frac,layered=totals['multiple']/rays if rays else None,
                          deep=totals['deep']/rays if rays else None,
                          visibility={names[k]:dict(frontmost=hits[k],section_hits=n)for k,n in seen.items()},rows=records))
    return dict(objects=names,topology=topology,width=width,top=top,bottom=bottom,threshold=threshold,
                sample_count=ns,columns=cols,evaluated=use,views=views,issues=issues)
