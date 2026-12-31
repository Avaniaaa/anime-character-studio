"""Optional Blender hair solver. Input in world metres, output local rotation deltas.
No file IO, playback handler, scene edits or dependency outside Blender on import.
See references/hair-motion.md for host integration, scope and units.
"""
from dataclasses import dataclass
import math
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree


def xyz(a, n):
    v = np.asarray(a, dtype=float)
    if v.shape != (n,3) or not np.isfinite(v).all():
        raise ValueError("Expected finite XYZ samples in plan order.")
    return v


def unit(x):
    return x / np.maximum(1.e-12, np.linalg.norm(x, axis=-1, keepdims=True))


def finite(x, low=0., high=math.inf):
    if not math.isfinite(x) or not low <= x <= high:
        raise ValueError(f"Value out of range: {x!r}")
    return float(x)


# These are starting values in inverse seconds, dimensionless, inverse seconds, m/s^2.
# Runtime entries are position constraints with different units.
FILM = {"side": (32., .95, 1.4, 21.), "long": (12.3, .38, .4, 10.)}
PLAY = {"side": (.62, .45, .37, .30, .93, .21),
        "long": (.75, .55, .22, .40, .69, 0.)}


def profile(zone, t):
    """One segment's defaults. Use normalized distance along its movement chain."""
    t = finite(t, 0, 1)
    back, calmed, air, down = FILM[zone]
    a,b,c,d,follow,turn = PLAY[zone]
    return dict(back=back, calmed=calmed, air=air, down=down,
                to_pose=a+(b-a)*t, slowing=c+(d-c)*t, follow=follow, turn=turn,
                straight=0., follows=.5, weight=0., mass=1.,
                radius=.008, limit=8+(16 if zone=="side" else 24)*t)


class Share:
    """A separate velocity graph. Apply once per physical substep, after projection."""
    def __init__(self, names, pairs):
        index = {name:i for i,name in enumerate(names)}
        self.n = len(names)
        if len(index) != self.n:
            raise ValueError("Duplicate endpoint.")
        seen, rows = set(), []
        for a,b,rate in pairs:
            key = frozenset((a,b))
            if a == b or key in seen:
                raise ValueError("Self or duplicate velocity link.")
            seen.add(key)
            rows.append((index[a],index[b],finite(rate)))
        self.edges = rows

    def apply(self, v, dt, blocked=()):
        x = xyz(v, self.n)
        z = x.copy()
        if dt <= 0 or not math.isfinite(dt):
            raise ValueError("Positive dt required.")
        skip = set(blocked)
        edges = [(a,b,k) for a,b,k in self.edges if a not in skip and b not in skip]
        load = np.zeros(self.n)
        for a,b,k in edges:
            load[a] += k
            load[b] += k
        for a,b,k in edges:
            m = max(load[a],load[b])
            if m:
                delta = (x[b]-x[a])*(k*(-math.expm1(-2*m*dt))/(2*m))
                z[a] += delta
                z[b] -= delta
        return z


@dataclass
class Pose:
    heads: object
    ends: object
    axes: object
    capsules: tuple = ()     # (label, a, b, radius, soft) in metres
    surfaces: tuple = ()     # (label, BVHTree) with consistent outward normals
    wind: tuple = (0.,0.,0.)


def capture(rig, names, depsgraph, *, capsules=(), meshes=(), wind=(0.,0.,0.)):
    """Current evaluated pose. Restrict meshes to separate collision proxies."""
    ob = rig.evaluated_get(depsgraph)
    world = ob.matrix_world
    bones = [ob.pose.bones[k] for k in names]
    surfaces = []
    for src in meshes:
        obj = src.evaluated_get(depsgraph)
        mesh = obj.to_mesh()
        try:
            mesh.calc_loop_triangles()
            pts = [obj.matrix_world @ v.co for v in mesh.vertices]
            tris = [tuple(t.vertices) for t in mesh.loop_triangles]
            if not tris or obj.matrix_world.to_3x3().determinant() <= 0:
                raise ValueError("Need nonempty, positive-scale collision surface.")
            surfaces.append((src.name, BVHTree.FromPolygons(pts,tris,all_triangles=True)))
        finally:
            obj.to_mesh_clear()
    return Pose(np.asarray([world @ b.head for b in bones],float),
                np.asarray([world @ b.tail for b in bones],float),
                [(world @ b.matrix).to_quaternion().normalized() for b in bones],
                tuple(capsules),tuple(surfaces),wind)


def smooth(rotations, amount=.5, *, loop=False, protected=()):
    """One centered 1:2:1 pass on local quaternion deltas. Process each shot separately."""
    q = np.asarray(rotations,float)
    if q.ndim!=3 or q.shape[2]!=4 or not len(q) or not np.isfinite(q).all():
        raise ValueError("Expected [frames,bones,4] finite WXYZ values.")
    if np.min(np.linalg.norm(q,axis=-1)) < 1.e-8:
        raise ValueError("Zero quaternion.")
    q = unit(q)
    alpha = np.broadcast_to(np.asarray(amount,float),(q.shape[1],))
    if not np.isfinite(alpha).all() or np.any((alpha<0)|(alpha>1)):
        raise ValueError("Smoothing weights must be in [0,1].")
    out = q.copy()
    skip = set(protected)
    if not loop:
        skip.update([0,len(q)-1])
    for i,v in enumerate(q):
        if i in skip:
            continue
        a,b = q[i-1],q[(i+1)%len(q)]
        a = np.where((a*v).sum(1,keepdims=True)<0,-a,a)
        b = np.where((b*v).sum(1,keepdims=True)<0,-b,b)
        out[i] = unit(v+alpha[:,None]*.25*(a+b-2*v))
    return continuous(out)


def continuous(q):
    y = np.asarray(q,float).copy()
    for i in range(1,len(y)):
        y[i] *= np.where((y[i]*y[i-1]).sum(1,keepdims=True)<0,-1.,1.)
    return y


class Hair:
    """Parent-first SIM bones, animated FK frame, ordered segment profiles and named edges."""
    def __init__(self, names, parents, profiles, *, velocity=(), distances=(),
                 push_speed=2.5, probes=1):
        self.names = tuple(names)
        self.n = n = len(names)
        self.share = Share(names,velocity)
        self.parent = tuple(parents)
        if not n or len(parents)!=n or len(profiles)!=n or any(
                type(p)!=int or p < -1 or p >= i for i,p in enumerate(parents)):
            raise ValueError("Supply one profile and an earlier parent index (-1 at roots) per bone.")
        self.probes = probes
        if type(probes)!=int or not 1<=probes<=16:
            raise ValueError("Choose 1..16 contact samples per segment.")
        self.speed = finite(push_speed)
        fields = {}
        for key in profile("side",0):
            high = 179.9 if key=="limit" else 1. if key in (
                "slowing","follow","turn","to_pose","straight","follows") else math.inf
            fields[key] = np.array([finite(d[key],0.,high) for d in profiles])
        if np.any(fields["mass"]<=0) or np.any(fields["to_pose"]>=1) or np.any(fields["straight"]>=1):
            raise ValueError("Use positive mass and shares below 1.")
        self.p = fields
        self.edges = []
        load = np.zeros(n)
        seen = set()
        for a,b,w in distances:
            i,j = self.names.index(a),self.names.index(b)
            key = frozenset((i,j))
            if i==j or key in seen:
                raise ValueError("Self or duplicate distance link.")
            seen.add(key)
            self.edges.append((i,j,finite(w,0,1)))
            load[[i,j]] += w
        self.edges = [(i,j,w/max(1.,load[i],load[j])) for i,j,w in self.edges]

    def reset(self, reference, start):
        """Use an upright neutral frame as reference even if the shot starts tilted."""
        self.up = [q.inverted() @ Vector((0,0,1)) for q in reference.axes]
        self.x = xyz(start.ends,self.n).copy()
        self.v = np.zeros_like(self.x)
        self.last = start

    def _fk(self, f, *, target=None, rotation=None):
        """Project onto the incoming parent-relative FK, or forward-evaluate local WXYZ."""
        a = xyz(f.heads,self.n)
        b = xyz(f.ends,self.n)
        pivots = np.empty_like(a)
        tips = np.empty_like(a)
        world = []
        local = []
        for i,j in enumerate(self.parent):
            prior = Quaternion() if j<0 else world[j]
            h = Vector(a[i]) if j<0 else Vector(pivots[j])+prior @ Vector(a[i]-a[j])
            axis = prior @ f.axes[i]
            base = prior @ Vector(b[i]-a[i])
            if base.length<1.e-8:
                raise ValueError("Zero segment: "+self.names[i])
            if target is None:
                swing = axis @ Quaternion(rotation[i]) @ axis.inverted()
            else:
                ray = Vector(target[i])-h
                swing = base.rotation_difference(ray) if ray.length>1.e-9 else Quaternion()
            swing.normalize()
            if swing.w < 0:
                swing.negate()
            limit = math.radians(self.p["limit"][i])
            if swing.angle>limit:
                swing = Quaternion().slerp(swing,limit/swing.angle)
            pivots[i] = h
            tips[i] = h+swing @ base
            world.append(swing @ prior)
            local.append(tuple(axis.inverted() @ swing @ axis))
        return pivots,tips,np.asarray(local)

    def _links(self, x, goal):
        dx = np.zeros_like(x)
        for a,b,w in self.edges:
            d = x[b]-x[a]
            l = np.linalg.norm(d)
            g = goal[b]-goal[a]
            part = .5*w*(l-np.linalg.norm(g))*unit(d if l>1.e-12 else g)
            dx[a] += part
            dx[b] -= part
        return x+dx

    def _contacts(self, f, heads, tips, *, final=False):
        hard, soft = np.zeros_like(tips),np.zeros_like(tips)
        worst = {}
        if not f.capsules and not (final and f.surfaces):
            return hard,soft,worst
        for i,(h,t) in enumerate(zip(heads,tips)):
            r = self.p["radius"][i]
            if r<=0:
                continue
            for step in range(1,self.probes+1):
                u = step/self.probes
                pt = h+(t-h)*u
                def push(label, normal, depth, gentle):
                    if depth<=1.e-8:
                        return
                    worst[i,label] = max(depth,worst.get((i,label),0.))
                    dest = soft if gentle else hard
                    length = np.linalg.norm(normal)
                    if length>1.e-10:
                        # Take the deepest demand per type, not a sum over neighboring capsules.
                        dist = depth/max(.5,u)
                        if np.linalg.norm(dest[i]) < dist:
                            dest[i] = np.asarray(normal)*dist/length
                for name,a,b,radius,gentle in f.capsules:
                    a = np.asarray(a,float)
                    d = np.asarray(b,float)-a
                    center = a+np.clip((pt-a)@d/max(d@d,1.e-12),0,1)*d
                    v = pt-center
                    length = np.linalg.norm(v)
                    if length<1.e-10:
                        v = np.asarray(f.ends[i])-center
                    push(name,v,r+finite(radius)-length,gentle)
                if final:
                    for label,tree in f.surfaces:
                        pos,normal,_,dist = tree.find_nearest(Vector(pt))
                        if pos is None:
                            continue
                        # Local signed distance. Only reliable for consistently oriented surfaces.
                        v = pt-np.asarray(pos)
                        sign = 1. if v@np.asarray(normal)>=0 else -1.
                        push(label,normal,r-sign*dist,False)
        return hard,soft,worst

    def _game_follow(self, f):
        # Transfer a fraction of each chain root's rigid delta before computing pose velocity.
        result = []
        root = []
        for i,j in enumerate(self.parent):
            k = i if j<0 else root[j]
            root.append(k)
            q = f.axes[k] @ self.last.axes[k].inverted()
            rot = Quaternion().slerp(q,float(self.p["turn"][i]))
            offset = Vector(self.x[i]-self.last.heads[k])
            move = Vector(f.heads[k]-self.last.heads[k])*float(self.p["follow"][i])
            result.append(tuple(move+rot @ offset-offset))
        return np.asarray(result)

    def _game_constraints(self, x, f, h, passes):
        def gain(value):
            a = value/(1.-value)*(30*h)**2/passes
            return a/(1.+a)
        g = gain(self.p["to_pose"])
        x += (f.ends-x)*g[:,None]
        straight = gain(self.p["straight"])
        for i,j in enumerate(self.parent):
            if j<0 or straight[i]==0:
                continue
            k = self.parent[j]
            parent_dir = x[j]-(x[k] if k>=0 else f.heads[j])
            length = np.linalg.norm(f.ends[i]-f.heads[i])
            delta = (x[j]+unit(parent_dir)*length-x[i])*straight[i]
            frac = self.p["mass"][j]/(self.p["mass"][j]+self.p["mass"][i])
            x[i] += delta*frac
            x[j] -= delta*(1-frac)

    def step(self, f, dt, *, mode="film", passes=4):
        """Advance one substep. Caller supplies a fresh FK frame at this time."""
        if mode not in ("film","game") or type(passes)!=int or not 1<=passes<=64:
            raise ValueError("Choose film or game and 1..64 passes.")
        h = finite(dt,1.e-7)
        if mode=="game" and not math.isclose(h,.008,abs_tol=1.e-9):
            raise ValueError("Use a fixed 8 ms accumulator in game mode.")
        p = self.p
        goal = xyz(f.ends,self.n)
        delta = goal-self.last.ends
        wind = np.broadcast_to(np.asarray(f.wind,float),goal.shape)
        shift = np.zeros_like(goal)
        if mode=="film":
            angular = p["back"][:,None]
            c = 2*p["calmed"][:,None]*angular
            lean = np.asarray([tuple(q @ up) for q,up in zip(f.axes,self.up)])-[0.,0.,1.]
            force = (goal-self.x)*angular**2+(delta/h)*c+lean*p["down"][:,None]+wind
            velocity = (self.v+h*force)/(1+h*(c+p["air"][:,None])+h*h*angular**2)
        else:
            shift = self._game_follow(f)
            carry = (delta-shift)*p["follows"][:,None]/h
            velocity = carry+(self.v-carry)*(1-p["slowing"][:,None])**(30*h)
            velocity += h*(wind-p["weight"][:,None]*[0.,0.,9.81])
        origin = self.x+shift
        x = origin+velocity*h
        budget = np.full(self.n,self.speed*h)
        collision = np.zeros_like(x)
        touched = set()
        for _ in range(passes):
            if mode=="game":
                self._game_constraints(x,f,h,passes)
            x = self._links(x,goal)
            pivots,x,rot = self._fk(f,target=x)
            hard,soft,hits = self._contacts(f,pivots,x)
            if not hits:
                continue
            touched.update(i for i,_ in hits)
            # One budget across all contacts and iterations of this substep.
            dist = np.linalg.norm(soft,axis=1)
            used = np.minimum(budget,dist)
            budget -= used
            proposal = x+hard+unit(soft)*used[:,None]
            _,adjusted,rot = self._fk(f,target=proposal)
            collision += adjusted-x
            x = adjusted
        # Do not feed separation impulses back as new spring velocity.
        v = (x-origin-collision)/h
        normal = unit(collision)
        v -= np.minimum(0.,(v*normal).sum(1,keepdims=True))*normal
        self.v = self.share.apply(v,h,touched)
        self.x,self.last = x,f
        return rot

    def finish(self, f, q, *, passes=3, frame_dt=1/60):
        """Post-filter reprojection. Return residual depths in metres, never mask failures."""
        if type(passes)!=int or not 1<=passes<=64:
            raise ValueError("Use 1..64 repair iterations.")
        pivots,tips,local = self._fk(f,rotation=q)
        remaining = np.full(self.n,self.speed*finite(frame_dt,1.e-7))
        best = None
        for attempt in range(passes+1):
            hard,soft,errors = self._contacts(f,pivots,tips,final=True)
            score = (max(errors.values(),default=0.),sum(errors.values()))
            if best is None or score<best[0]:
                best = (score,local,tips,errors)
            if not errors or attempt==passes:
                break
            # Recheck after angular limits. Bound large pushes from a dubious nearest normal.
            used = np.minimum(remaining,np.linalg.norm(soft,axis=1))
            remaining -= used
            push = hard+unit(soft)*used[:,None]
            size = np.linalg.norm(push,axis=1,keepdims=True)
            margin = np.maximum(.001,2*self.p["radius"][:,None])
            target = self._links(tips+unit(push)*np.minimum(size,margin),f.ends)
            pivots,tips,local = self._fk(f,target=target)
        _,rot,x,hits = best
        return rot,x,[dict(bone=self.names[i],collider=label,depth_mm=1000*error)
                      for (i,label),error in hits.items()]

    def bake(self, sample, reference, first, last, fps, *, substeps=4, passes=4,
             preroll=0, loop=False, smoothing=0., protected=(), repairs=3, final_sample=None):
        """sample(frame) reads FK at fractional frames. final_sample may add evaluated BVHs."""
        if any(type(v)!=int for v in (first,last,preroll,substeps)) or first>last or (
                preroll<0 or substeps<1 or substeps>64):
            raise ValueError("Invalid inclusive clip, substep count or preroll.")
        rate = finite(fps,1.e-5)
        count = last-first+1
        def source(t):
            return sample(first+(t-first)%count if loop else max(first,t))
        start = first-preroll
        self.reset(reference,source(start))
        rot = []
        for frame in range(start,last+1):
            if frame==start:
                q = self._fk(self.last,target=self.x)[2]
            else:
                for k in range(1,substeps+1):
                    f = source(frame-1+k/substeps)
                    q = self.step(f,1/(rate*substeps),passes=passes)
            if frame>=first:
                rot.append(q)
        raw = continuous(rot)
        clean = smooth(raw,smoothing,loop=loop,protected=[p-first for p in protected])
        result, tips, unresolved, checked = [],[],[],[]
        for idx,q in enumerate(clean):
            frame = first+idx
            f = (final_sample or sample)(frame)
            if f.capsules or f.surfaces:
                checked.append(frame)
            repaired,x,hits = self.finish(f,q,passes=repairs,frame_dt=1./rate)
            result.append(repaired)
            tips.append(x)
            if hits:
                unresolved.append(dict(frame=frame,contacts=hits))
        return dict(first=first,fps=rate,names=self.names,raw=raw,filtered=clean,
                    rotations=continuous(result),tips=np.array(tips),unresolved=unresolved,
                    contacts_sampled=checked)


def action(rig, clip, name, *, stage="rotations"):
    """Store an unattached Blender slotted Action for dedicated neutral SIM channels only."""
    import bpy
    if name in bpy.data.actions or not name or len(name.encode())>63:
        raise ValueError("Choose a new short action name.")
    if stage not in ("raw","filtered","rotations"):
        raise ValueError("Unknown clip stage.")
    curves = continuous(clip[stage])
    labels = clip["names"]
    if curves.shape!=(len(curves),len(labels),4) or not np.isfinite(curves).all():
        raise ValueError("Invalid rotation data.")
    paths = []
    for key in labels:
        b = rig.pose.bones[key]
        if b.rotation_mode!="QUATERNION" or b.constraints or b.bone.inherit_scale!="FULL":
            raise ValueError(f"{key}: expected an unconstrained quaternion SIM helper.")
        paths.append(b.path_from_id("rotation_quaternion"))
    take = bpy.data.actions.new(name)
    try:
        slot = take.slots.new('OBJECT',rig.name)
        strip = take.layers.new("Hair").strips.new(type='KEYFRAME')
        bag = strip.channelbag(slot,ensure=True)
        for i,path in enumerate(paths):
            for j in range(4):
                fc = bag.fcurves.new(data_path=path,index=j)
                fc.keyframe_points.add(len(curves))
                for k,point in enumerate(fc.keyframe_points):
                    point.co = (clip["first"]+k, float(curves[k,i,j]))
                    point.interpolation = "LINEAR"
                fc.update()
        take.use_fake_user = True
        take["sampled_contact_frames"] = len(clip["contacts_sampled"])
        take["unresolved_frames"] = len(clip["unresolved"]) if stage=="rotations" else -1
        take["clip_stage"] = stage
        return take
    except Exception:
        bpy.data.actions.remove(take)
        raise


def from_layout(rig, spec, zones, *, velocity=(), overrides=None, **options):
    """Build only requested hair chains. Use named SIM links for between-chain parents."""
    chains = [c for c in spec["chains"] if c["label"] in zones]
    if {c["label"] for c in chains} != set(zones):
        raise ValueError("One or more movement zones are missing.")
    names = [n for c in chains for n in c["names"]]
    lookup = {n:i for i,n in enumerate(names)}
    fields = set(profile("side",0))
    if set(overrides or {})-set(names):
        raise ValueError("Unknown per-segment override.")
    parents, profiles = [],[]
    for chain in chains:
        label = chain["label"]
        if chain.get("family","Hair") != "Hair" or chain.get("kind")=="skirt":
            raise ValueError("Select hair chains only.")
        row = chain["names"]
        for i,n in enumerate(row):
            bone = rig.data.bones[n]
            parent = bone.parent
            while parent and parent.name not in lookup:
                parent = parent.parent
            index = -1 if not parent else lookup[parent.name]
            if i and index!=lookup[row[i-1]]:
                raise ValueError("Check bone ancestry: "+n)
            parents.append(index)
            params = profile(zones[label],i/max(1,len(row)-1))
            for field in ("limit","radius"):
                if field in chain.get("params",{}):
                    params[field] = chain["params"][field][i]
            extra = (overrides or {}).get(n,{})
            if set(extra)-fields:
                raise ValueError("Unknown profile override for "+n)
            profiles.append(dict(params,**extra))
    links = [(a,b,w) for a,b,w in spec.get("stitches",[]) if a in lookup and b in lookup]
    return Hair(names,parents,profiles,velocity=velocity,distances=links,**options)


def bake_scene(plan, rig, scene, first, last, rest, *, capsules=None, meshes=(), wind=None, **opts):
    """Sample a candidate scene. The caller supplies world-space capsules and an upright rest frame."""
    import bpy
    if scene != bpy.context.scene or scene.objects.get(rig.name)!=rig:
        raise ValueError("Use the active scene and its rig.")
    if abs(scene.unit_settings.scale_length-1)>1.e-6:
        raise ValueError("Convert to metre scene units before using bake_scene.")
    current, sub = scene.frame_current,scene.frame_subframe
    def get(t, final=False):
        lo = math.floor(t)
        scene.frame_set(lo,subframe=t-lo)
        graph = bpy.context.evaluated_depsgraph_get()
        ob = rig.evaluated_get(graph)
        if any(abs(v-1.)>1.e-5 for v in ob.matrix_world.to_scale()):
            raise ValueError("Apply rig scale on a working copy before capture.")
        for key in plan.names:
            pb = ob.pose.bones[key]
            if (pb.rotation_mode!="QUATERNION" or pb.constraints or
                abs(abs(pb.rotation_quaternion.w)-1.)>1.e-6 or
                Vector(tuple(pb.rotation_quaternion)[1:]).length>1.e-5 or
                any(abs(v-1.)>1.e-5 for v in pb.matrix.to_scale())):
                raise ValueError("Need neutral unconstrained SIM channels during FK capture: "+key)
        return capture(rig,plan.names,graph,
                       capsules=capsules(ob,t) if capsules else (),
                       meshes=meshes if final else (),
                       wind=wind(t) if wind else (0.,0.,0.))
    try:
        rate = scene.render.fps/scene.render.fps_base
        return plan.bake(get,get(rest),first,last,rate,final_sample=lambda t:get(t,True),**opts)
    finally:
        scene.frame_set(current,subframe=sub)


def compare(clip, bone, axis, *, start=None, stop=None):
    """Local twist-free swing projection, signed degrees, within a chosen free-rebound window."""
    idx = clip["names"].index(bone)
    direction = np.asarray(axis,float)
    if direction.shape!=(3,) or not np.isfinite(direction).all() or np.linalg.norm(direction)<1.e-8:
        raise ValueError("Pick a signed local measurement axis.")
    i = 0 if start is None else start-clip["first"]
    j = len(clip["raw"]) if stop is None else stop-clip["first"]+1
    if not 0<=i<j<=len(clip["raw"]):
        raise ValueError("Use an inclusive frame range inside the shot.")
    out = {}
    for key in ("raw","filtered","rotations"):
        q = clip[key][i:j,idx]
        q = q*np.where(q[:,0:1]<0,-1.,1.)
        half = np.arctan2(np.linalg.norm(q[:,1:],axis=1),q[:,0])
        trace = np.degrees(2*half)*(unit(q[:,1:]) @ unit(direction))
        k = int(np.argmax(np.abs(trace)))
        out[key] = dict(peak_degrees=float(trace[k]),peak_frame=clip["first"]+i+k,
                        final_degrees=float(trace[-1]),
                        third_difference_rms_deg=float(np.mean(np.diff(trace,n=3)**2)**.5)
                        if len(trace)>=4 else None)
    out["clip_frames"] = len(clip["raw"])
    out["contact_frames"] = len(clip["contacts_sampled"])
    out["unresolved_frames"] = len(clip["unresolved"])
    out["max_depth_mm"] = max((c["depth_mm"] for r in clip["unresolved"]
                               for c in r["contacts"]), default=0.) if out["contact_frames"] else None
    return out


def shortlist(candidates, *, peak_range, peak_frames, max_depth_mm, max_residual_frames=0):
    """Filter same-clip candidate measurements using explicit project requirements."""
    passed = []
    for label, report in candidates.items():
        obs = report["rotations"]
        if (report["contact_frames"]==report["clip_frames"] and report["max_depth_mm"] is not None and report["max_depth_mm"] <= max_depth_mm
                and report["unresolved_frames"] <= max_residual_frames
                and peak_range[0] <= obs["peak_degrees"] <= peak_range[1]
                and peak_frames[0] <= obs["peak_frame"] <= peak_frames[1]
                and obs["third_difference_rms_deg"] is not None):
            passed.append(label)
    return sorted(passed, key=lambda k: candidates[k]["rotations"]["third_difference_rms_deg"])

