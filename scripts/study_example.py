"""Original diagnostic fixtures for studio.py build. No character assets required."""
from math import sin,cos,tau,pi
from mathutils import Vector
import bpy
import numpy as np
import studio_hair as hair
import studio_face as face
import studio_uv as atlas
import studio_links as links


def head():
    # A demonstration of the output schema from face sections, in millimetres.
    rows=[(-111,6,-12,-8,-16,0),(-105,37,-12,26,-49,0),(-90,64,-11,50,-77,0),
          (-70,80,-10,67,-94,0),(-48,89,-10,76,-104,0),(-25,92,-9,79,-107,0),
          (0,91,-7,76,-106,1),(23,89,-5,75,-101,3),(32,87,-2,76,-95,7),
          (37,84,0,77,-92,10),(42,81,1,78,-87,4),(48,77,5,78,-81,1),
          (63,65,16,78,-61,0),(76,49,34,76,-22,0),(87,30,46,73,7,0),
          (94,13,55,69,39,0),(96,4,58,62,55,0)]
    fit=dict(fields=[],rows=[dict(v=v,half=w,center=c,front=f,back=b,ridge=h,radius=8,p=2.2)
                 for v,w,c,f,b,h in rows])
    return face.head("Cage",fit,eyes=(39.,8.,24.,14.,2.),mouth=(62.,17.,.38,17.),
                     offset=(-.235,0,0),scale=.001)


def lock():
    o=hair.solid(dict(name="Fork",offset=(0,0,0),depths=[.014,.035,.034],
        rows=[[0,.01,.114,.028,.023,.006],[.006,.017,.065,.058,.058,.014,7],
              [0,.022,.025,.059,.059,.017,5]],
        branches=[
            dict(name="Outer",columns=6,rows=[
                [-.037,.025,-.012,.025,.029,.009,6],
                [-.045,.017,-.055,.020,.020,.007,5],
                [-.038,.012,-.086,.009,.011,.003,0],[-.016,.013,-.112,.0016,.0015,.001,7]]),
            dict(name="Inner",columns=6,rows=[
                [.03,.022,-.015,.026,.025,.012,-8],
                [.049,.015,-.054,.018,.020,.006,-18],
                [.045,.016,-.081,.007,.011,.004,-28],
                [.026,.018,-.093,.0016,.0016,.001,-34]])]))
    hair.bend_key(o,'Outer',(-.015,.009,0))
    return o


def cloth():
    # A closed ring of rows, skinned to ordered columns.
    columns=8
    n=columns*4
    mesh=bpy.data.meshes.new("Hem")
    o=bpy.data.objects.new("Hem",mesh)
    bpy.context.scene.collection.objects.link(o)
    def point(col,row):
        radius=.050+row*.014
        a=tau*col/columns
        return (.231+radius*cos(a),radius*sin(a),.085-.056*row)
    verts=[point(i/4,j) for j in range(4)for i in range(n)]
    faces=[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(3)for i in range(n)]
    mesh.from_pydata(verts,[],faces);mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth=True
    for e in mesh.edges:
        e.use_seam=all(v%n==0 for v in e.vertices)
    data=bpy.data.armatures.new('Support')
    rig=bpy.data.objects.new('Support',data)
    bpy.context.scene.collection.objects.link(rig)
    rig.show_in_front=True;data.display_type='STICK'
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    chains=[]
    bpy.ops.object.mode_set(mode='EDIT')
    for i in range(columns):
        chain=dict(label='Panel '+str(i+1),kind='skirt',names=[])
        parent=None
        for j in range(3):
            b=data.edit_bones.new('Panel.%02d.%02d'%(i+1,j+1))
            b.head=point(i,j);b.tail=point(i,j+1)
            if parent:
                b.parent=parent;b.use_connect=True
            parent=b
            chain['names'].append(b.name)
        chains.append(chain)
    bpy.ops.object.mode_set(mode='OBJECT')
    links.apply(rig,[dict(kind='skirt',columns=[c['label']for c in chains],strengths=[.64,.44,.22],closed=True)],columns=chains)
    for b in data.bones:
        o.vertex_groups.new(name=b.name)
    for row in range(4):
        for i in range(n):
            u=i%4/4
            for col,w in [(i//4,1.-u),((i//4+1)%columns,u)]:
                if w>0:
                    name=chains[col]['names'][max(0,row-1)]
                    o.vertex_groups[name].add([row*n+i],w,'REPLACE')
    o.modifiers.new('Drape','ARMATURE').object=rig
    return o


def build():
    scene=bpy.context.scene
    scene.render.engine='CYCLES';scene.cycles.samples=6
    scene.view_settings.view_transform='Standard'
    scene.world=bpy.data.worlds.new("Background")
    if not scene.world.node_tree:
        scene.world.use_nodes=True
    bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs[0].default_value=(.72,.77,.88,1.)
    bg.inputs[1].default_value=.72
    for position,energy in [((-.65,-.80,.93),12.),((.65,.20,.47),9.)]:
        source=bpy.data.lights.new('Softbox','AREA')
        source.size=.67;source.energy=energy
        light=bpy.data.objects.new('Softbox',source)
        scene.collection.objects.link(light)
        light.location=position
        light.rotation_euler=Vector([-x for x in position]).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Studio')
    cam.type='ORTHO';cam.ortho_scale=.77
    camera=bpy.data.objects.new('Studio',cam)
    scene.collection.objects.link(camera);scene.camera=camera
    camera.location=(0.,-2.,0.);camera.rotation_euler=(pi/2,0,0)
    scene.render.resolution_x=1536;scene.render.resolution_y=640
    scene.render.resolution_percentage=100
    a,h,c=head(),lock(),cloth()
    for ob,low,high in [(a,(.78,.6,.54),(.98,.81,.78)),(h,(.21,.20,.66),(.76,.38,.83)),(c,(.14,.53,.49),(.05,.17,.35))]:
        me=ob.data
        attr=me.color_attributes.new(name='Pigment',type='FLOAT_COLOR',domain='POINT')
        for v in me.vertices:
            t=me.attributes['hair_flow'].data[v.index].value if ob==h else min(1.,max(0.,.5-4*v.co.z))
            attr.data[v.index].color=(*[(1-t)*l+t*r for l,r in zip(low,high)],1.)
    atlas.atlas([a,h,c],size=1024,margin_px=10)
    im=atlas.bake_colors([a,h,c],'Atlas','Pigment','Example colors',size=1024,padding=4)
    mat=atlas.material(im,'Atlas','Painted atlas')
    for o in (a,h,c):
        o.data.materials.append(mat)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=a;a.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_distance=.60
                space.region_3d.view_location=(0,0,0)
                space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
                space.region_3d.view_perspective='ORTHO'
                space.shading.color_type='TEXTURE'
                space.overlay.show_floor=False
                space.overlay.show_extras=False
