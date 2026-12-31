"""Add a non-destructive atlas, transfer base color attributes and inspect UV use in Blender."""
from contextlib import contextmanager
from math import pi
import bpy
import numpy as np
from studio_review import meshes,coords,check_keys,positive,count


def _layer(me,name=None):
    return me.uv_layers.get(name) if name else me.uv_layers.active


def _read(layer):
    a=np.empty(2*len(layer.uv),np.float32)
    layer.uv.foreach_get('vector',a)
    if not np.isfinite(a).all():
        raise ValueError('UVs must be finite: '+layer.name)
    return a.reshape(-1,2).astype(np.float64)


def _objects(objects):
    selected=list(objects)
    if not selected or len(set(selected))!=len(selected):
        raise ValueError("Select distinct editable mesh objects.")
    for o in selected:
        if (o.type!='MESH' or o.mode!='OBJECT' or not o.data.polygons or o.data.users!=1
            or o.library or o.data.library or o.override_library or o.data.override_library):
            raise ValueError("Expected a local, single-user mesh in Object Mode: "+o.name)
    return selected


def _coords(o):
    m=np.array(o.matrix_world)
    data=o.data
    return coords(data.shape_keys.reference_key.data if data.shape_keys else data.vertices)@m[:3,:3].T+m[:3,3]


def _triangle_loops(me):
    tr=np.empty(len(me.loop_triangles)*3,np.int32)
    me.loop_triangles.foreach_get('loops',tr)
    return tr.reshape(-1,3)


def _area(uv):
    ab=uv[:,1]-uv[:,0];ac=uv[:,2]-uv[:,0]
    return (ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])*.5


def _active(o):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=o
    o.select_set(True)


@contextmanager
def _edit():
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        yield
    finally:
        if bpy.context.mode!='OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')


def _require(op):
    if 'FINISHED' not in op:
        raise RuntimeError("Native UV operation failed.")


def atlas(objects, name='Atlas', *, mode='auto', source=None, size=2048,
          margin_px=8, rotate=False, equalize=True):
    """Operate only on temporary topology copies. Commit new UVs after all operators succeed."""
    objects=_objects(objects)
    count(size,64,16384)
    margin=positive(margin_px,True)/size
    if margin>=.25 or not name.strip() or len(name.encode())>63 or '\0' in name:
        raise ValueError("Choose a valid atlas name and pixel margin.")
    ctx=bpy.context
    if ctx.mode!='OBJECT':
        raise ValueError('Finish editing before unwrapping.')
    for opt in (mode,source):
        if isinstance(opt,dict) and set(opt)-{o.name for o in objects}:
            raise ValueError('Atlas option refers to an unselected object.')
    # A recipe can set parent transforms or scale immediately before packing.
    ctx.view_layer.update()
    original=ctx.view_layer.objects.active
    was=list(ctx.selected_objects)
    settings=ctx.scene.tool_settings
    sync=settings.use_uv_select_sync
    temp=[];result=[];created=[]
    try:
        settings.use_uv_select_sync=True
        for o in objects:
            data=o.data
            if data.uv_layers.get(name) or len(data.uv_layers)>=8:
                raise ValueError('Need a free, unused UV name on '+o.name)
            src=source.get(o.name) if isinstance(source,dict) else source
            base=_layer(data,src)
            if src and not base:
                raise ValueError(f"UV source {src} not on {o.name}")
            method=mode.get(o.name,'auto') if isinstance(mode,dict) else mode
            if method=='auto':
                method='copy' if base else ('seams' if any(e.use_seam for e in data.edges) else 'smart')
            if method not in {'copy','smart','seams'} or (method=='copy' and not base):
                raise ValueError("Choose copy with an existing UV, seams, smart or auto.")
            me=bpy.data.meshes.new('Atlas temporary')
            proxy=bpy.data.objects.new('UV proxy',me)
            temp.append((proxy,me))
            ctx.scene.collection.objects.link(proxy)
            me.from_pydata(_coords(o).tolist(),[],[list(f.vertices) for f in data.polygons])
            me.update()
            layer=me.uv_layers.new(name='Layout')
            if method=='copy':
                layer.uv.foreach_set('vector',_read(base).astype('f').ravel())
            else:
                if method=='seams':
                    edges={tuple(sorted(e.vertices)) for e in data.edges if e.use_seam}
                    for e in me.edges:
                        e.use_seam=tuple(sorted(e.vertices)) in edges
                ctx.view_layer.update()
                _active(proxy)
                with _edit():
                    if method=='seams':
                        _require(bpy.ops.uv.unwrap(method='ANGLE_BASED',margin=0.,correct_aspect=False))
                    else:
                        _require(bpy.ops.uv.smart_project(angle_limit=66*pi/180,island_margin=.001,correct_aspect=False))
        bpy.ops.object.select_all(action='DESELECT')
        for proxy,_ in temp:
            proxy.select_set(True)
        ctx.view_layer.objects.active=temp[0][0]
        with _edit():
            if equalize:
                _require(bpy.ops.uv.average_islands_scale())
            _require(bpy.ops.uv.pack_islands(rotate=bool(rotate),margin_method='FRACTION',
                    margin=margin,shape_method='CONVEX',merge_overlap=False))
        for o,(proxy,me) in zip(objects,temp):
            data=o.data
            if (len(data.polygons)!=len(me.polygons) or len(data.loops)!=len(me.loops) or
                any(x.vertex_index!=y.vertex_index for x,y in zip(data.loops,me.loops))):
                raise ValueError('Cannot align UV loops on '+o.name)
            xy=_read(me.uv_layers.active)
            if np.any(abs(_area(xy[_triangle_loops(data)]))<=1e-12):
                raise ValueError("Collapsed UV triangles on "+o.name+". Fix seams or try another mode.")
            if xy.min() < -.00001 or xy.max()>1.00001:
                raise ValueError("Layout extends outside tile 1001 on "+o.name)
            result.append(xy)
        for o,xy in zip(objects,result):
            data=o.data
            old=data.uv_layers.active
            old=old.name if old else None
            render=next((v.name for v in data.uv_layers if v.active_render),None)
            dest=data.uv_layers.new(name=name,do_init=False)
            created.append((data,dest.name))
            if dest.name!=name:
                raise ValueError('Could not create requested atlas layer.')
            dest.uv.foreach_set('vector',xy.astype('f').ravel())
            if old:
                data.uv_layers.active_index=data.uv_layers.find(old)
            if render:
                data.uv_layers[render].active_render=True
            data.update()
    except Exception:
        for data,key in reversed(created):
            data.uv_layers.remove(data.uv_layers[key])
        raise
    finally:
        for proxy,me in temp:
            bpy.data.objects.remove(proxy,do_unlink=True)
            bpy.data.meshes.remove(me)
        settings.use_uv_select_sync=sync
        for ob in was:
            ob.select_set(True)
        ctx.view_layer.objects.active=original
    return name


def _raster(tri, size):
    """Yield pixel-center samples once per primitive, with consistent half-open shared edges."""
    if not len(tri):return
    a=np.rint(tri*(size*256)).astype(np.int64)
    lo=np.clip((a.min(axis=1)+127)//256,0,size)
    hi=np.clip((a.max(axis=1)+128)//256,0,size)
    widths=hi-lo
    pixels=widths[:,0]*widths[:,1]
    ends=np.cumsum(pixels)
    # Integer edge functions plus the top-left rule avoid counting shared boundaries twice.
    for start in range(0,int(ends[-1]),192000):
        seq=np.arange(start,min(start+192000,int(ends[-1])))
        ids=np.searchsorted(ends,seq,side='right')
        local=seq-(ends[ids]-pixels[ids])
        x=lo[ids,0]+local%widths[ids,0]
        y=lo[ids,1]+local//widths[ids,0]
        X=x*256+128; Y=y*256+128
        ar=a[ids]
        ds=np.roll(ar,-1,axis=1)-ar
        dx,dy=ds[:,:,0],ds[:,:,1]
        val=dx*(Y[:,None]-ar[:,:,1])-dy*(X[:,None]-ar[:,:,0])
        area=val.sum(1)
        sign=np.sign(area)[:,None]
        edge=(dy*sign>0)|((dy==0)&(dx*sign<0))
        keep=((val*sign>0)|((val==0)&edge)).all(1)&(area!=0)
        if np.any(keep):
            yield ids[keep],y[keep]*size+x[keep],val[keep][:,[1,2,0]]/area[keep,None]


def _padding(img,mask,gap):
    for _ in range(gap):
        new=mask.copy()
        for dst,src in ((np.s_[1:,:],np.s_[:-1,:]),(np.s_[:-1,:],np.s_[1:,:]),
                        (np.s_[:,1:],np.s_[:,:-1]),(np.s_[:,:-1],np.s_[:,1:])):
            hit=mask[src]&~new[dst]
            img[dst][hit]=img[src][hit]
            new[dst][hit]=True
        mask=new


def _image(name,colors,path=None):
    h,w=colors.shape[:2]
    if path is None:
        # Blender's byte-backed image.pixels takes stored values. Color attributes
        # are linear. Encode RGB once before the shader's sRGB decode, leaving alpha straight.
        for plane in range(3):
            v=colors[:,:,plane].clip(0,1)
            colors[:,:,plane]=np.where(v<=.0031308,12.92*v,1.055*v**(1./2.4)-.055)
    im=bpy.data.images.new(name,w,h,alpha=True,float_buffer=False)
    im.colorspace_settings.name='sRGB'
    im.alpha_mode='STRAIGHT'
    im.pixels.foreach_set(np.ascontiguousarray(colors,dtype=np.float32).ravel())
    im.update()
    if path:
        im.filepath_raw=str(path)
        im.file_format='PNG'
        im.save()
        bpy.data.images.remove(im)
    else:
        im.pack()
        return im


def bake_colors(objects, layer, attribute, image_name, *, size=1024, padding=4):
    """Transfer linear POINT/CORNER color attributes to one packed sRGB image in a new atlas."""
    objects=_objects(objects)
    count(size,64,4096);count(padding,0,64)
    if image_name in bpy.data.images or not image_name or len(image_name.encode())>63:
        raise ValueError("Choose a new packed image name.")
    img=np.zeros((size*size,4),np.float32)
    used=np.zeros(size*size,bool)
    for o in objects:
        me=o.data
        attr=me.color_attributes.get(attribute)
        dest=me.uv_layers.get(layer)
        if not attr or not dest or attr.domain not in {'POINT','CORNER'}:
            raise ValueError(f'{o.name} needs UV {layer} and POINT or CORNER color {attribute}.')
        co=np.empty(len(attr.data)*4,np.float32)
        attr.data.foreach_get('color',co)
        co=co.reshape(-1,4)
        if not np.isfinite(co).all() or co.min()<-1e-5 or co.max()>1.00001:
            raise ValueError('Use finite 0–1 linear colors for an 8-bit base texture.')
        loops=_triangle_loops(me)
        uv=_read(dest)
        if uv.min()<-1e-6 or uv.max()>1.000001 or np.any(abs(_area(uv[loops]))<=1e-12):
            raise ValueError('A base atlas needs in-tile, noncollapsed triangles.')
        if attr.domain=='POINT':
            indices=np.empty(len(me.loops),np.int32)
            me.loops.foreach_get("vertex_index",indices)
            co=co[indices]
        visited=False
        for ids,pix,bary in _raster(uv[loops],size):
            if used[pix].any() or len(np.unique(pix))!=len(pix):
                raise ValueError('UV overlap during transfer. Split stacked islands or use separate images.')
            img[pix]=np.einsum('ij,ijk->ik',bary,co[loops[ids]])
            used[pix]=True
            visited=True
        if not visited:
            raise ValueError(f'No covered texels on {o.name}. Increase resolution.')
    rgba=img.reshape(size,size,4)
    _padding(rgba,used.reshape(size,size),padding)
    return _image(image_name,rgba)


def material(image, layer, name, *, unlit=False):
    """Return a new material. The caller chooses which slots to assign on a derivative."""
    if name in bpy.data.materials:
        raise ValueError('Material exists: '+name)
    mat=bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    uv=tree.nodes.new('ShaderNodeUVMap');uv.uv_map=layer
    tex=tree.nodes.new('ShaderNodeTexImage');tex.image=image
    paint=tree.nodes.new('ShaderNodeEmission' if unlit else 'ShaderNodeBsdfPrincipled')
    out=tree.nodes.new('ShaderNodeOutputMaterial')
    uv.location=(-670,30);tex.location=(-450,30);paint.location=(-90,30);out.location=(225,30)
    tree.links.new(uv.outputs['UV'],tex.inputs['Vector'])
    tree.links.new(tex.outputs['Color'],paint.inputs['Color' if unlit else 'Base Color'])
    tree.links.new(paint.outputs[0],out.inputs['Surface'])
    return mat


def _texture_uses(mat):
    """Follow local shader links. Node groups are reported explicitly when the source is ambiguous."""
    if not mat or not mat.node_tree:
        return []
    found=[]
    def scan(tree,stack):
        if tree.name_full in stack:
            return
        for node in tree.nodes:
            if node.type=='GROUP' and node.node_tree:
                scan(node.node_tree,stack+[tree.name_full])
            if node.type!='TEX_IMAGE':
                continue
            img=node.image
            upstream=[]
            visited=set()
            def visit(socket):
                for link in socket.links:
                    n=link.from_node
                    if n in visited:
                        continue
                    visited.add(n)
                    if n.type=='UVMAP':
                        upstream.append(n.uv_map or '<render UV>')
                    elif n.type=='TEX_COORD':
                        upstream.append('<render UV>' if link.from_socket.name=='UV' else '<'+link.from_socket.name+'>')
                    elif n.type in ('GROUP','GROUP_INPUT','ATTRIBUTE','VERTEX_COLOR'):
                        upstream.append('<'+n.type+'>')
                    else:
                        for port in n.inputs:
                            visit(port)
            visit(node.inputs['Vector'])
            if not node.inputs['Vector'].is_linked:
                upstream.append('<render UV>')
            found.append(dict(material=mat.name,node=node.name,tree=tree.name,image=img.name if img else None,
                dimensions=list(img.size)if img else None,colorspace=img.colorspace_settings.name if img else None,
                packed=bool(img and img.packed_file),coordinates=upstream or ['<inspect vector>'],
                linked=any(s.is_linked for s in node.outputs)))
    scan(mat.node_tree,[])
    return found


def inspect(cfg,out,label):
    check_keys(cfg,'objects collections layer inventory size max_overlap allow_outside max_unsampled','uv')
    for flag in ('inventory','allow_outside'):
        if flag in cfg and type(cfg[flag])!=bool:
            raise ValueError('Use a boolean for '+flag)
    objects=meshes(cfg)
    size=count(cfg.get('size',512),64,2048)
    check=not cfg.get('inventory',False)
    requested=cfg.get('layer')
    if not check and ('max_overlap' in cfg or 'max_unsampled' in cfg):
        raise ValueError("A pixel overlap limit needs the atlas sampling pass.")
    rows=[];issues=[];missing=[];total=np.zeros(size*size,np.int32)
    for o in objects:
        me=o.data
        layer=_layer(me,requested)
        names=[x.name for x in me.uv_layers]
        active=next((u.name for u in me.uv_layers if u.active_render),None)
        uses=[r for slot in o.material_slots for r in _texture_uses(slot.material)]
        invalid={uv for r in uses if r['linked'] for uv in r['coordinates'] if
                 (uv=='<render UV>' and not active) or (not uv.startswith('<') and uv not in names)}
        if invalid:
            issues.append(f'{o.name}: check texture UV names {sorted(invalid)}')
        row=dict(object=o.name,layers=names,render_uv=active,images=uses)
        rows.append(row)
        if not layer:
            missing.append(o.name)
            continue
        xy=_read(layer)
        if not len(xy):
            issues.append(o.name+': UV layer has no face corners')
            continue
        tr=_triangle_loops(me)
        coords_uv=xy[tr]
        area=_area(coords_uv)
        collapsed=int(np.sum(abs(area)<=1e-12))
        outside=int(((xy.min(1)<-1e-6)|(xy.max(1)>1+1e-6)).sum())
        row.update(layer=layer.name,triangles=len(tr),mirrored=int((area<0).sum()),collapsed=collapsed,
                   outside=outside,area_sum=float(abs(area).sum()),bounds=[xy.min(0),xy.max(0)])
        if collapsed:
            issues.append(f'{o.name}: {collapsed} collapsed UV triangles')
        if outside and not cfg.get('allow_outside'):
            issues.append(f'{o.name}: {outside} UV corners outside tile 1001')
        if not check:
            continue
        if np.max(abs(xy))>100:
            raise ValueError('Use a single tile near the origin or inventory mode.')
        before=int((total>0).sum())
        sampled=np.zeros(len(tr),bool)
        for ids,pix,_ in _raster(coords_uv,size):
            sampled[ids]=True
            np.add.at(total,pix,1)
        row['added_texels']=int((total>0).sum())-before
        row['unsampled_triangles']=int((~sampled).sum())
        if 'max_unsampled' in cfg and row['unsampled_triangles']>count(cfg['max_unsampled'],0,2**31):
            issues.append(o.name+': more triangles than allowed have no sampled pixel center')
    if missing:
        issues.append(f"{len(missing)} mesh(es) without requested UV. See missing.")
    atlas_report=None
    if check:
        covered=int((total>0).sum())
        overlap=int((total>1).sum())
        ratio=overlap/covered if covered else None
        if not covered:
            issues.append('No covered texels.')
        if 'max_overlap' in cfg:
            limit=positive(cfg['max_overlap'],True)
            if limit>1:
                raise ValueError('Specify a 0–1 overlap fraction.')
            if ratio is not None and ratio>limit:
                issues.append("UV overlap exceeds selected limit")
        chart=out/(label+'.png')
        colors=np.array([[.06,.08,.13,1.],[.19,.74,.73,1.],[1.,.25,.17,1.]],np.float32)
        _image(label,colors[np.minimum(total,2)].reshape(size,size,4),chart)
        atlas_report=dict(size=size,covered_texels=covered,coverage=covered/size**2,
                          overlap_texels=overlap,overlap=ratio,chart=chart.name)
    return dict(meshes=rows,missing=missing,atlas=atlas_report,issues=issues)
