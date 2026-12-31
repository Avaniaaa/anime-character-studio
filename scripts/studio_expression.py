"""Shape-key displacement inventory plus evaluated, reversible control scope checks."""
from fnmatch import fnmatchcase
import numpy as np
import bpy
from studio_review import meshes,coords,check_keys,positive
from probe import change,geometry


def _matches(s,pattern):
    return s==pattern or fnmatchcase(s,pattern)


def _groups(obj,patterns):
    names={g.index for g in obj.vertex_groups if any(_matches(g.name,n)for n in patterns)}
    for p in patterns:
        if not any(_matches(g.name,p) for g in obj.vertex_groups):
            raise ValueError(f"Unknown vertex group {p!r} on {obj.name}")
    return np.array([any(g.group in names and g.weight>0 for g in v.groups)
                     for v in obj.data.vertices],dtype=bool)


def _patterns(items):
    if not isinstance(items,list) or not items or any(not isinstance(i,str) or not i for i in items):
        raise ValueError("A region or object selector must be a nonempty list of names or glob patterns.")
    return items


def _select(rule,objs):
    out={}
    for kind in ('allow','protect','require'):
        if kind not in rule:
            continue
        result=[]
        for p in _patterns(rule[kind]):
            names=[obj.name for obj in objs if _matches(obj.name,p)]
            if not names:
                raise ValueError(f"Object selector {p!r} matches nothing in scope.")
            result.append((p,set(names)))
        out[kind]=result
    for flag in ('regions','protected_groups'):
        if flag in rule:
            if not isinstance(rule[flag],dict) or not rule[flag]:
                raise ValueError(f'{flag} must map exact mesh names to group lists.')
            selected={o.name:o for o in objs}
            out[flag]={n:_groups(selected[n],_patterns(gs)) for n,gs in rule[flag].items()}
    return out


def _evaluate(label,changes,selection):
    touched={name for name,(row,mask)in changes.items() if row['moved']}
    bad=[]
    outliers={}
    for pattern,names in selection.get('require',[]):
        if not touched.intersection(names):
            bad.append("Missing movement for "+pattern)
    if 'allow' in selection:
        extras=touched-set.union(*(n for _,n in selection['allow']))
        if extras:
            bad.append("Outside allowed objects: "+', '.join(sorted(extras)))
    for pattern,names in selection.get('protect',[]):
        if touched & names:
            bad.append("Protected objects moved: "+', '.join(sorted(touched & names)))
    for flag in ('regions','protected_groups'):
        for n,permitted in selection.get(flag,{}).items():
            if n not in changes:
                continue
            active=changes[n][1]
            if len(active)!=len(permitted):
                raise ValueError('Region check requires identical evaluated vertex order and count on '+n)
            outside=active & (permitted if flag=='protected_groups' else ~permitted)
            if np.any(outside):
                ids=np.flatnonzero(outside)
                outliers[flag+'/'+n]=dict(count=len(ids),sample=ids[:12])
                bad.append(f"{n}: {len(ids)} unexpected vertices ({flag})")
    return dict(name=label,touched=sorted(touched),outliers=outliers,issues=bad)


def _measure(delta,tol):
    size=np.linalg.norm(delta,axis=1)
    if not np.isfinite(size).all():
        raise ValueError("Nonfinite expression displacement")
    active=size>tol
    peak=float(size.max(initial=0.))
    return dict(moved=int(active.sum()),max_delta=peak,peak_vertex=int(size.argmax()) if peak else None),active


def inspect(cfg,out,label):
    import csv
    check_keys(cfg,"objects collections tolerance inventory rules controls","expressions")
    obs=meshes(cfg)
    tol=positive(cfg.get('tolerance',1e-6),True)
    rules=cfg.get('rules',[])
    controls=cfg.get('controls',[])
    if not rules and not controls and not cfg.get('inventory'):
        raise ValueError("Choose inventory, rules or controls for expression checks.")
    flags='allow protect require regions protected_groups'
    if not isinstance(rules,list) or not isinstance(controls,list) or type(cfg.get('inventory',False))!=bool:
        raise ValueError("Rules and controls take lists. Inventory takes a boolean.")
    issues=[];items=[];checks=[];traces=[]
    index={}
    for obj in obs:
        data=obj.data.shape_keys
        if not data:
            continue
        for key in data.key_blocks:
            if key!=data.reference_key:
                index.setdefault(key.name,[]).append((obj,key))
    match={}
    for i,r in enumerate(rules):
        check_keys(r,'key '+flags,'shape rule')
        matches=[n for n in index if _matches(n,r['key'])]
        if not matches:
            issues.append("Shape key not found: "+r['key'])
        selection=_select(r,obs)
        for n in matches:
            match.setdefault(n,[]).append((i,selection))
    for keyname,pairs in sorted(index.items()):
        if keyname not in match and not cfg.get('inventory'):
            continue
        changes={}
        for obj,key in pairs:
            data=obj.data.shape_keys
            relative=key.relative_key if data.use_relative else data.reference_key
            delta=coords(key.data)-coords(relative.data)
            raw,_=_measure(delta,tol)
            if key.vertex_group:
                g=obj.vertex_groups.get(key.vertex_group)
                if not g:
                    issues.append(f"{obj.name} / {keyname}: missing key mask {key.vertex_group}")
                else:
                    weights=np.array([next((q.weight for q in v.groups if q.group==g.index),0.)for v in obj.data.vertices])
                    delta*=weights[:,None]
            result,active=_measure(delta,tol)
            if not data.use_relative and keyname in match:
                issues.append(f"{obj.name} / {keyname}: use an evaluated probe for absolute keys")
            row=dict(object=obj.name,key=key.name,relative=relative.name,absolute=not data.use_relative,
                     mask=key.vertex_group,muted=bool(key.mute),unmasked=raw['moved'],**result)
            changes[obj.name]=(row,active);items.append(row)
        for i,selection in match.get(keyname,[]):
            c=_evaluate(keyname,changes,selection);c['rule']=i
            checks.append(c)
            issues.extend([keyname+': '+s for s in c['issues']])
    # Secondary effects can be driven by differently named keys, bones or object transforms.
    for op in controls:
        check_keys(op,'object key property move value '+flags,'control test')
        if not op.get('require'):
            raise ValueError("Require an expected mesh so a disconnected control cannot pass silently.")
        spec=_select(op,obs)
        control=bpy.context.view_layer.objects[op['object']]
        if any(o.name not in bpy.context.view_layer.objects for o in obs):
            raise ValueError('Watch a set of meshes included in the active view layer.')
        base=geometry(obs)
        apply,reset=change(control,op)
        try:
            apply();control.update_tag()
            alt=geometry(obs)
        finally:
            reset();control.update_tag()
        final=geometry(obs)
        delta={};reset_error=0.
        for obj in obs:
            n=obj.name
            if base[n].shape!=alt[n].shape or base[n].shape!=final[n].shape:
                raise ValueError("Cannot compare changing topology on "+n)
            if n in spec.get('regions',{}) or n in spec.get('protected_groups',{}):
                if any(m.show_viewport and m.type not in {'ARMATURE','LATTICE','CORRECTIVE_SMOOTH','SMOOTH','CAST','SIMPLE_DEFORM','MESH_DEFORM','SURFACE_DEFORM','DISPLACE','WARP','SHRINKWRAP'} for m in obj.modifiers):
                    raise ValueError('For evaluated groups use stable vertex order without topology modifiers on '+n)
            row,active=_measure(alt[n]-base[n],tol)
            if row['moved']:
                delta[n]=(row,active)
            reset_error=max(reset_error,_measure(final[n]-base[n],tol)[0]['max_delta'])
        title=op['object']+' / '+str(op.get('key',op.get('property','move')))
        c=_evaluate(title,delta,spec)
        c.update(reset_error=reset_error,meshes={n:v[0] for n,v in delta.items()})
        if reset_error>tol:
            c['issues'].append("Restored state differs from baseline")
        issues.extend([title+': '+s for s in c['issues']])
        traces.append(c)
        if reset_error>tol:
            break
    table=out/(label+'.csv')
    with table.open('x',encoding='utf-8-sig',newline='') as csvfile:
        writer=csv.writer(csvfile)
        if items:
            writer.writerow(list(items[0]))
            for r in items:
                writer.writerow([("'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x)for x in r.values()])
        else:
            writer.writerow(['object','key','moved'])
    return dict(tolerance=tol,objects=len(obs),key_names=len(index),inventory=items,checks=checks,
                controls=traces,table=table.name,issues=issues)
