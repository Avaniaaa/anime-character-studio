"""Ordered secondary-motion chains and transverse constraints for Blender rigs."""
from copy import deepcopy
import json
import math
from collections import Counter

import bpy
import numpy as np
from studio_review import check_keys,count

DRAGON='White Dragon dynamics'
LAYOUT='Studio link layout'


def _kind(c):
    if c.get('family')=='Hair':
        return 'hair'
    if c.get('kind')=='skirt':
        return 'skirt'
    return c.get('kind','other')


def _strength(k):
    if isinstance(k,bool) or not isinstance(k,(int,float)) or not 0<k<=1:
        raise ValueError("Use a finite per-iteration strength in (0,1].")
    return float(k)


def _validate(spec,rig=None):
    if spec.get('version')!=1 or not spec.get('chains') or not isinstance(spec.get('stitches'),list):
        raise ValueError("Expected a version 1 chain and stitch layout.")
    labels={};owners={}
    for c in spec['chains']:
        label=c['label']
        if (not isinstance(label,str) or not label or label in labels or
                not isinstance(c['names'],list) or not c['names']):
            raise ValueError("Each column needs a unique label and an ordered list of bones.")
        labels[label]=c
        for i,name in enumerate(c['names']):
            if not isinstance(name,str) or not name or name in owners:
                raise ValueError('Duplicate or invalid chain bone: '+str(name))
            if rig:
                bone=rig.data.bones.get(name)
                if not bone:
                    raise ValueError('Missing bone: '+name)
                if (LAYOUT in rig.data or c.get('studio_order')) and i and (
                        not bone.parent or bone.parent.name!=c['names'][i-1]):
                    raise ValueError("List each ordinary chain in parent-to-child order: "+label)
            owners[name]=(label,i)
    seen={}
    for j,(a,b,k) in enumerate(spec['stitches']):
        _strength(k)
        pair=tuple(sorted((a,b)))
        if a==b or pair in seen or a not in owners or b not in owners:
            raise ValueError(f"Dangling, duplicate or self link: {a}, {b}.")
        seen[pair]=j
    return labels,owners,seen


def layout(columns):
    """Define ordinary hair or skirt chains by explicitly ordered bone names."""
    rows=[]
    for c in columns:
        check_keys(c,'label kind names','chain')
        if c['kind'] not in ('hair','skirt'):
            raise ValueError('Choose hair or skirt.')
        rows.append(dict(c,studio_order=True))
    spec=dict(version=1,chains=rows,stitches=[])
    _validate(spec)
    return spec


def connect(spec, plans):
    """Return an independent layout, preserving every unspecified field, link and chain."""
    candidate=deepcopy(spec)
    labels,owners,seen=_validate(candidate)
    if not isinstance(plans,list) or not plans:
        raise ValueError('Give at least one ordered layout edit.')
    touched=set()
    for row in plans:
        check_keys(row,'kind columns strengths start closed ragged existing','link plan')
        order=row['columns']
        kind=row['kind']
        if (not isinstance(order,list) or len(order)<2 or len(order)!=len(set(order)) or
                any(c not in labels or _kind(labels[c])!=kind for c in order) or kind not in ('hair','skirt')):
            raise ValueError("Choose distinct existing columns from one hair or skirt family.")
        start=count(row.get('start',0),0,100000)
        strengths=row['strengths']
        closed=row.get('closed',False)
        mode=row.get('existing','reject')
        if (not isinstance(strengths,list) or not strengths or type(closed)!=bool
            or type(row.get('ragged',False))!=bool or mode not in ('reject','replace')
            or (closed and (kind!='skirt' or len(order)<3))):
            raise ValueError('Use a nonempty strength list. Only a skirt with 3+ columns may wrap.')
        neighbors=list(zip(order,order[1:]))
        if closed:
            neighbors.append((order[-1],order[0]))
        used=set()
        for left,right in neighbors:
            a,b=labels[left]['names'],labels[right]['names']
            if min(len(a),len(b))<=start and not row.get('ragged',False):
                raise ValueError('Start row below a column end.')
            for k,raw in enumerate(strengths,start):
                strength=_strength(raw)
                if k>=min(len(a),len(b)):
                    if row.get('ragged'):
                        continue
                    raise ValueError(f'No matching row {k} on {left} / {right}.')
                pair=tuple(sorted((a[k],b[k])))
                if pair in touched:
                    raise ValueError("A connection occurs twice in the requested edit.")
                touched.add(pair);used.add(k)
                if pair in seen:
                    j=seen[pair]
                    if mode!='replace':
                        raise ValueError('Link already exists. Request a deliberate replacement: '+str(pair))
                    old=candidate['stitches'][j]
                    candidate['stitches'][j]=[old[0],old[1],strength]
                else:
                    if mode=='replace':
                        raise ValueError('Cannot replace an absent link: '+str(pair))
                    candidate['stitches'].append([a[k],b[k],strength])
        if len(used)!=len(strengths):
            raise ValueError('One or more requested strength rows have no pair of bones.')
    _validate(candidate)
    return candidate


def _read(rig):
    if rig is None or rig.type!='ARMATURE':
        raise ValueError('Select a scene armature.')
    keys=[key for key in (DRAGON,LAYOUT) if key in rig.data]
    if len(keys)!=1:
        raise ValueError("Expected one rig-owned link layout. Initialize ordinary rigs with explicit columns.")
    prop=keys[0]
    original=bpy.data.texts.get(rig.data[prop])
    if not original:
        raise ValueError('Missing rig-owned text.')
    spec=json.loads(original.as_string())
    _validate(spec,rig)
    return prop,original,spec


def apply(rig, plans, *, columns=None):
    """Author an embedded layout in a trusted build/patch. No action, bake or handler changes."""
    if (not bpy.app.background or not rig or rig.type!='ARMATURE'
            or bpy.context.scene.objects.get(rig.name)!=rig or rig.library or rig.data.library
            or rig.override_library or rig.data.override_library or rig.data.users!=1 or rig.mode=='EDIT'):
        raise ValueError("Use a local single-user scene armature outside Edit Mode in a background job.")
    if columns is not None:
        if DRAGON in rig.data or LAYOUT in rig.data:
            raise ValueError('This rig already has a layout. Edit its declared chains instead.')
        prop,original,spec=LAYOUT,None,layout(columns)
    else:
        prop,original,spec=_read(rig)
        if original.library or original.filepath:
            raise ValueError('Edit a local embedded layout on a working copy.')
        if prop==DRAGON and not bpy.data.filepath:
            raise ValueError('Use a saved White Dragon source in a patch.')
    changed=connect(spec,plans)
    _validate(changed,rig)
    if changed==spec:
        raise ValueError('All selected connections already have those values.')
    payload=json.dumps(changed,ensure_ascii=False,allow_nan=False)
    doc=bpy.data.texts.new('Studio | Links.json' if prop==LAYOUT else 'White Dragon | Links trial.json')
    doc.write(payload)
    doc.use_fake_user=True
    if original:
        original.use_fake_user=True
    rig.data[prop]=doc.name
    return doc.name


def read(rig):
    return _read(rig)[2]


def project(spec, predicted, goals, *, iterations=1, fixed=()):
    """One synchronous distance-constraint pass for an existing solver with named world-space tips."""
    _,owners,_=_validate(spec)
    names=list(owners);index={v:i for i,v in enumerate(names)}
    xyz=np.array([predicted[n] for n in names],float)
    target=np.array([goals[n]for n in names],float)
    if xyz.shape!=target.shape or xyz.shape!=(len(names),3) or not (
            np.isfinite(xyz).all() and np.isfinite(target).all()):
        raise ValueError("Provide finite XYZ per endpoint in one coordinate space.")
    if set(fixed)-set(names):
        raise ValueError('Unknown fixed endpoint.')
    movable=np.array([n not in fixed for n in names],float)
    pairs=np.array([[index[a],index[b]] for a,b,_ in spec['stitches']],int).reshape(-1,2)
    a,b=pairs.T
    goal=target[b]-target[a]
    norm=lambda v:np.linalg.norm(v,axis=1)
    rest=norm(goal)
    k=np.array([s[2] for s in spec['stitches']])
    for _ in range(count(iterations,1,64)):
        d=xyz[b]-xyz[a]
        length=norm(d)
        axis=d/np.maximum(length,1e-12)[:,None]
        coincident=length<=1e-12
        axis[coincident]=goal[coincident]/np.maximum(rest[coincident],1e-12)[:,None]
        correction=axis*((length-rest)*k/np.maximum(1.,movable[a]+movable[b]))[:,None]
        # Cap simultaneous corrections for a high-valence hub. Re-project lengths in the host solver.
        load=np.zeros(len(names))
        np.add.at(load,a,k);np.add.at(load,b,k)
        correction/=np.maximum(1.,np.maximum(load[a],load[b]))[:,None]
        np.add.at(xyz,a,correction*movable[a,None])
        np.add.at(xyz,b,-correction*movable[b,None])
    return dict(zip(names,xyz.tolist()))


def inspect(cfg,out,label):
    check_keys(cfg,'rig expect_links expect_chains plans max_distance','dynamics')
    rig=bpy.context.scene.objects.get(cfg['rig'])
    prop,txt,spec=_read(rig)
    labels,owners,seen=_validate(spec,rig)
    rows=[];issues=[];kinds=Counter()
    limit=positive_distance(cfg.get('max_distance'))
    for a,b,k in spec['stitches']:
        l,i=owners[a];r,j=owners[b]
        kind=_kind(labels[l]) if _kind(labels[l])==_kind(labels[r]) else 'mixed'
        kinds[kind]+=1
        distance=(rig.data.bones[a].tail_local-rig.data.bones[b].tail_local).length
        if limit and distance>limit:
            issues.append(f'{a} / {b} exceeds rest separation limit')
        rows.append(dict(kind=kind,left=l,right=r,indices=[i,j],strength=k,rest_distance=distance))
    if 'expect_links' in cfg and len(rows)!=cfg['expect_links']:
        issues.append('Unexpected link count')
    if 'expect_chains' in cfg and len(labels)!=cfg['expect_chains']:
        issues.append('Unexpected chain count')
    proposal=None
    if 'plans'in cfg:
        trial=connect(spec,cfg['plans'])
        proposal=dict(added=len(trial['stitches'])-len(rows),changed=sum(
            a!=b for a,b in zip(trial['stitches'],spec['stitches'])))
    return dict(rig=rig.name,property=prop,layout=txt.name,chains=len(labels),segments=len(owners),
                links=len(rows),kinds=dict(kinds),connections=rows,proposal=proposal,issues=issues)


def positive_distance(value):
    if value is None:
        return None
    if not math.isfinite(value) or value<=0:
        raise ValueError('Specify a positive rest distance in armature space.')
    return float(value)
