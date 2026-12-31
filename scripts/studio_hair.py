"""Editable open ribbons and closed forked locks. See references/hair.md."""
import json
from math import isfinite, radians

import bpy
from mathutils import Quaternion, Vector


def _vector(values):
    if len(values) != 3 or not all(isfinite(x) for x in values):
        raise ValueError("Expected three finite coordinates.")
    return Vector(values)


def _span(part):
    n = part.get("columns", 4)
    if type(n) is not int or n < 2:
        raise ValueError("Use at least two quad columns per strip.")
    return n


def _unit(v):
    if v.length < 1e-8:
        raise ValueError("Check for coincident rows, reversed guides or a parallel width axis.")
    return v.normalized()


def solid(spec, collection=None, material=None, *, thickness=.24, edge=.22):
    """Build one closed shell. Thickness is a fraction of row width unless depths are supplied."""
    return ribbon(dict(spec, solid=dict(thickness=thickness, edge=edge)), collection, material)


def _shell(verts, faces, uvs, offsets, regions, groups, progress, flow):
    """Thicken both sides of one forked disk, then close its single oriented perimeter."""
    n = len(verts)
    directed = {}
    for face, region in zip(faces, regions):
        for a, b in zip(face, face[1:] + face[:1]):
            if (b, a) in directed:
                del directed[(b, a)]
            else:
                directed[a, b] = region
    following = dict(directed.keys())
    if len(following) != len(directed):
        raise ValueError("Expected a simple outline. Check branch connectivity.")
    loop = [min(following)]
    for _ in range(len(following)):
        loop.append(following[loop[-1]])
    if loop[0] != loop[-1] or len(set(loop)) != len(following):
        raise ValueError("Fork perimeter is disconnected.")
    lengths = [(verts[a] - verts[b]).length for a,b in zip(loop,loop[1:])]
    if min(lengths) <= 1e-9:
        raise ValueError("Collapsed edge at rim.")
    back = [v-d for v,d in zip(verts,offsets)]
    verts[:] = [v+d for v,d in zip(verts,offsets)] + back
    originals = list(faces)
    faces.extend(tuple(i+n for i in reversed(f)) for f in originals)
    front = [(.02+.46*u, .02+.82*v) for u,v in uvs]
    rear = [(1-u,v) for u,v in front]
    coords = front+rear
    corners = [[coords[i] for i in f] for f in faces]
    regions.extend(regions[:])
    total,dist = sum(lengths),0.
    for a,b,size in zip(loop,loop[1:],lengths):
        u = .02+.96*dist/total
        dist += size
        v = .02+.96*dist/total
        faces.append((b,a,a+n,b+n))
        corners.append([(v,.98),(u,.98),(u,.90),(v,.90)])
        regions.append(directed[a,b])
    for ids in groups.values():
        ids.extend([v+n for v in ids])
    progress.extend(progress[:])
    flow.extend(flow[:])
    return corners


def ribbon(spec, collection=None, material=None):
    """Add a stem and optional sibling tips. The last stem row is the shared fork."""
    recipe = json.dumps(spec, ensure_ascii=False, allow_nan=False)
    name = spec["name"]
    tips = spec.get("branches", [])
    labels = ["Stem", *(p["name"] for p in tips)]
    if any(not s.strip() or len(s.encode()) > 63 or "\0" in s for s in [name, *labels]):
        raise ValueError("Use nonempty names up to 63 UTF-8 bytes.")
    if name in bpy.data.objects or len(set(labels)) != len(labels):
        raise ValueError("Choose a new object name and unique branch names. Stem is reserved.")
    if len(tips) == 1 or len(spec["rows"]) < 2:
        raise ValueError("Supply at least two stem rows and either zero or multiple branches.")
    if any("branches" in p for p in tips):
        raise ValueError("Only one fork row per ribbon is supported.")
    n = sum(map(_span, tips)) if tips else _span(spec)
    if "columns" in spec and _span(spec) != n:
        raise ValueError("Stem columns must equal the sum of branch columns.")
    offset = _vector(spec.get("offset", [0, 0, 0]))
    axis = _vector(spec.get("axis", [1, 0, 0]))
    shell = spec.get("solid")
    if shell is not None:
        if not isinstance(shell, dict) or set(shell) - {"thickness", "edge"}:
            raise ValueError("solid takes thickness and edge fields.")
        ratio, edge = float(shell.get("thickness",.24)), float(shell.get("edge",.22))
        if not (isfinite(ratio) and ratio>0 and 0<edge<=1):
            raise ValueError("Positive thickness and edge in (0,1] required.")
    verts, faces, uv, progress, regions, offsets, lengths = [], [], [], [], [], [], []
    groups = {}
    last = len(spec["rows"]) - 1
    end = last + max((len(p["rows"]) for p in tips), default=0)

    def strip(part, label, count, start=0, shared=None):
        rows = part["rows"]
        if not rows:
            raise ValueError("Each tip needs a row below the fork.")
        guide = [_vector(r[:3]) for r in rows]
        if shared is None:
            prev, tangent, side = [], None, axis
        else:
            fork, tangent, side, baseline = shared
            prev = fork[start:start + count + 1]
            guide.insert(0, (baseline[start] + baseline[start + count]) * .5)
        steps = [b - a for a, b in zip(guide, guide[1:])]
        total = sum(d.length for d in steps)
        lengths.append(total)
        depths = part.get("depths")
        if depths is not None and (shell is None or len(depths)!=len(rows)
                                  or any(not isfinite(v) or v<=0 for v in depths)):
            raise ValueError("Provide one positive full center depth per solid row.")
        dirs = [_unit(d) for d in steps]
        first, distance = len(verts), 0.0
        for i, row in enumerate(rows):
            if len(row) not in (6, 7) or not all(map(isfinite, row)) or min(row[3:5]) <= 0:
                raise ValueError("Use [x,y,z,left,right,ridge,optional_twist] with positive widths.")
            j = i + int(shared is not None)
            if j:
                distance += steps[j - 1].length
            direction = _unit(sum(dirs[max(j - 1, 0):j + 1], Vector()))
            if tangent is not None:
                if tangent.dot(direction) < -.99999:
                    raise ValueError("Add intermediate rows around the turn.")
                side = tangent.rotation_difference(direction) @ side
            tangent = direction
            side = _unit(side - tangent * side.dot(tangent))
            width = Quaternion(tangent, radians(row[6] if len(row) == 7 else 0)) @ side
            normal = width.cross(tangent)
            base, ids = [], []
            for k in range(count + 1):
                u = 2 * k / count - 1
                base.append(guide[j] + width * u * (row[3] if u < 0 else row[4]))
                ids.append(len(verts))
                verts.append(base[-1] + normal * (row[5] * (1 - u * u)))
                if shell is not None:
                    thick = depths[i] if depths is not None else (row[3]+row[4])*ratio
                    offsets.append(normal * (.5*thick*(edge+(1.-edge)*max(0.,1.-u*u)**.5)))
                uv.append(((start + k) / n, (j + (last if shared else 0)) / end))
                progress.append(distance / total)
            if prev:
                faces.extend((prev[k], prev[k+1], ids[k+1], ids[k]) for k in range(count))
                regions.extend([len(groups) + 1] * count)
            prev = ids
        groups[label] = list(range(first, len(verts)))
        return prev, tangent, side, base

    fork = strip(spec, "Stem", n)
    start = 0
    for branch in tips:
        strip(branch, branch["name"], _span(branch), start, fork)
        start += _span(branch)

    # Across the seam all tips share the same V. Every tip still reaches the final dye stop.
    split = lengths[0]/(lengths[0]+max(lengths[1:], default=0.))
    stem = set(groups["Stem"])
    flow = [t*split if i in stem else split+(1.-split)*t for i,t in enumerate(progress)]
    if shell is not None:
        chart = [(u,f) for (u,_),f in zip(uv,flow)]
        corners = _shell(verts,faces,chart,offsets,regions,groups,progress,flow)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    if any(t.area <= 1e-12 for t in mesh.loop_triangles):
        bpy.data.meshes.remove(mesh)
        raise ValueError("Collapsed face. Check widths and distances between rows.")
    for face in mesh.polygons:
        face.use_smooth = True
    layer = mesh.uv_layers.new(name="HairUV")
    if shell is None:
        for loop in mesh.loops:
            layer.uv[loop.index].vector = uv[loop.vertex_index]
    else:
        for face, coords in zip(mesh.polygons, corners):
            for index, co in zip(face.loop_indices, coords):
                layer.uv[index].vector = co
        # Retain seam intent for native unwrap and subsequent independent atlas copies.
        edges = {tuple(sorted(e.vertices)): e for e in mesh.edges}
        half = len(verts)//2
        rim = [f for f in faces if min(f)<half<=max(f)]
        for b,a,c,d in rim:
            edges[tuple(sorted((a,b)))].use_seam = True
            edges[tuple(sorted((c,d)))].use_seam = True
        a = rim[0][1]
        edges[a,a+half].use_seam = True
    mesh.attributes.new("hair_t", "FLOAT", "POINT").data.foreach_set("value", progress)
    mesh.attributes.new("hair_flow", "FLOAT", "POINT").data.foreach_set("value", flow)
    mesh.attributes.new("hair_region", "INT", "FACE").data.foreach_set("value", regions)
    if material is not None:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = offset
    obj["hair_recipe"] = recipe
    for label, indices in groups.items():
        obj.vertex_groups.new(name=label).add(indices, 1.0, 'REPLACE')
    (collection if collection is not None else bpy.context.scene.collection).objects.link(obj)
    return obj


def bend_key(obj, branch, offset):
    """Add a reversible local displacement on one independent tip or an unbranched stem."""
    delta = _vector(offset)
    spec = json.loads(obj["hair_recipe"])
    allowed = [p["name"] for p in spec.get("branches", [])] or ["Stem"]
    mesh = obj.data
    if branch not in allowed or mesh.users != 1 or mesh.is_editmode:
        raise ValueError("Choose an independent tip on a single-user mesh in Object Mode.")
    group = obj.vertex_groups[branch].index
    t = mesh.attributes["hair_t"].data
    if mesh.shape_keys and not mesh.shape_keys.use_relative:
        raise ValueError("Expected relative shape keys.")
    if not mesh.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    key = obj.shape_key_add(name="Bend." + branch, from_mix=False)
    for v in mesh.vertices:
        if any(g.group == group and g.weight > 0 for g in v.groups):
            key.data[v.index].co += delta * t[v.index].value ** 2
    key.value = 0
    return key
