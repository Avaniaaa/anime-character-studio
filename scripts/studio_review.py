"""Run selected read-only checks on a saved scene, using only Blender's Python."""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import sha256


def check_keys(obj, valid, where):
    if not isinstance(obj,dict) or not obj:
        raise ValueError(f"Expected a nonempty object for {where}.")
    unexpected = set(obj) - set(valid.split())
    if unexpected:
        raise ValueError(f"Unknown {where} option(s): {sorted(unexpected)}")


def meshes(cfg):
    scene = bpy.context.scene
    selected = {}
    specified = False
    for field in ("objects","collections"):
        if field not in cfg:
            continue
        specified = True
        names = cfg[field]
        if not isinstance(names,list) or not names or not all(isinstance(n,str) and n for n in names):
            raise ValueError(f"Specify nonempty lists of exact names in {field}.")
        for name in names:
            if field=="objects":
                obj = scene.objects.get(name)
                if not obj or obj.type!='MESH':
                    raise ValueError(f"Missing scene mesh {name!r}.")
                selected[name]=obj
            else:
                items=[c for c in [scene.collection,*scene.collection.children_recursive] if c.name==name]
                if len(items)!=1:
                    raise ValueError(f"Missing or ambiguous collection {name!r}.")
                group={o.name:o for o in items[0].all_objects if o.type=='MESH'}
                if not group:
                    raise ValueError(f"No mesh in {name!r}.")
                selected.update(group)
    if not specified:
        selected = {o.name:o for o in scene.objects if o.type=='MESH'}
    if not selected:
        raise ValueError("No meshes to inspect.")
    return list(selected.values())


def coords(points):
    data=np.empty(3*len(points),np.float32)
    points.foreach_get('co',data)
    if not np.isfinite(data).all():
        raise ValueError("Nonfinite vertex coordinates.")
    return data.reshape((-1,3)).astype(float)


def json_value(value):
    if isinstance(value,np.generic):
        return value.item()
    if isinstance(value,np.ndarray):
        return value.tolist()
    raise TypeError(type(value).__name__)


def positive(n, allow_zero=False):
    x=float(n)
    if not math.isfinite(x) or x<0 or (not allow_zero and x==0):
        raise ValueError("Expected a finite positive length or proportion.")
    return x


def count(x,low,high):
    if type(x) is not int or not low<=x<=high:
        raise ValueError(f"Expected an integer in [{low},{high}].")
    return x


def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--strict',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Use studio.py review with a saved Blender source.")
    source=Path(bpy.data.filepath)
    stamp=sha256(source)
    data=json.loads(args.plan.read_text('utf-8-sig'), parse_constant=lambda x:float('nan'))
    json.dumps(data,allow_nan=False)
    check_keys(data,"hair face uv expressions dynamics frame","review")
    if not (set(data)-{'frame'}):
        p.error('Select at least one check.')
    scene=bpy.context.scene
    if 'frame' in data:
        scene.frame_set(count(data['frame'],-1048574,1048574))
    bpy.context.view_layer.update()
    from importlib import import_module
    jobs={'hair':'studio_sections','face':'studio_face','uv':'studio_uv',
          'expressions':'studio_expression','dynamics':'studio_links'}
    out=args.out
    out.mkdir(parents=True,exist_ok=False)
    result=dict(source=str(source),sha256=stamp,blender=bpy.app.version_string,scene=scene.name,
                frame=scene.frame_current,plan=data,issues=[])
    for group,module in jobs.items():
        if group not in data:
            continue
        batch=data[group] if isinstance(data[group],list) else [data[group]]
        if not batch:
            raise ValueError('Empty review group: '+group)
        result[group]=[]
        for i,cfg in enumerate(batch,1):
            if not isinstance(cfg,dict):
                raise ValueError('Each check must be an object.')
            label=f'{group}-{i}'
            sample=import_module(module).inspect(cfg,out,label)
            result[group].append(sample)
            for message in sample.get('issues',[]):
                result['issues'].append(f'{label}: {message}')
    if sha256(source)!=stamp:
        raise RuntimeError('Source changed during review.')
    result['passed']=not result['issues']
    with (out/'review.json').open('x',encoding='utf-8') as stream:
        json.dump(result,stream,default=json_value,ensure_ascii=False,indent=2,allow_nan=False)
    print(f"Checked {', '.join(k for k in jobs if k in data)}. {len(result['issues'])} issue(s).")
    if not result['passed'] and args.strict:
        raise RuntimeError("Review failed. Inspect "+str(out/'review.json'))


if __name__=='__main__':
    sys.modules['studio_review']=sys.modules[__name__]
    main()
