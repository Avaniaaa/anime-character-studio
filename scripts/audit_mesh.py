"""Inspect saved Blender mesh data in a background process without saving the scene."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import bpy

SCHEMA = "anime-character-studio/mesh-audit/1"
AREA_EPS = 1e-12
WEIGHT_EPS = 1e-5


def findings(indices):
    count, sample = 0, []
    for index in indices:
        count += 1
        if count <= 12:
            sample.append(index)
    return {"count": count, "sample": sample}


def digests(mesh):
    # Preserve polygon order, winding and corner order. Edge storage order may change on reload.
    topology = hashlib.sha256(struct.pack("<III", len(mesh.vertices), len(mesh.edges), len(mesh.polygons)))
    for face in mesh.polygons:
        topology.update(struct.pack(f"<I{len(face.vertices)}I", len(face.vertices), *face.vertices))
    basis = mesh.shape_keys.reference_key.data if mesh.shape_keys else mesh.vertices
    coords = hashlib.sha256()
    for vertex in basis:
        coords.update(struct.pack("<3f", *vertex.co))
    return topology.hexdigest(), coords.hexdigest()


def collapsed(layer, triangles):
    coords = layer.uv
    for i, triangle in enumerate(triangles):
        a, b, c = (coords[j].vector for j in triangle.loops)
        area = abs((b.x-a.x)*(c.y-a.y) - (b.y-a.y)*(c.x-a.x)) / 2
        if not math.isfinite(area) or area <= AREA_EPS:
            yield i


def skin(obj, modifier, limit):
    info = {"modifier": modifier.name, "mask": modifier.vertex_group,
            "envelopes": modifier.use_bone_envelopes}
    if not modifier.object or modifier.object.type != "ARMATURE":
        return dict(info, status="missing armature")
    info["armature"] = modifier.object.name_full
    if not modifier.use_vertex_groups:
        return dict(info, status="vertex groups disabled")
    bones = {b.name for b in modifier.object.data.bones if b.use_deform}
    active = {g.index for g in obj.vertex_groups if g.name in bones}
    missing, off_sum, over_limit = [], [], []
    max_count = 0
    for vertex in obj.data.vertices:
        weights = [g.weight for g in vertex.groups if g.group in active and g.weight > 0]
        max_count = max(max_count, len(weights))
        if not weights:
            missing.append(vertex.index)
        elif abs(sum(weights) - 1.0) > WEIGHT_EPS:
            off_sum.append(vertex.index)
        if len(weights) > limit:
            over_limit.append(vertex.index)
    return dict(info, status="raw deform groups", max_influences=max_count,
                unweighted_vertices=findings(missing), nonunit_vertices=findings(off_sum),
                over_limit_vertices=findings(over_limit))


def inspect_mesh(obj, limit):
    mesh = obj.data
    if mesh.is_editmode:
        raise ValueError(f"{obj.name_full} is in Edit Mode. Audit an Object Mode copy.")
    topology, coords = digests(mesh)
    edge_uses = [0] * len(mesh.edges)
    for loop in mesh.loops:
        edge_uses[loop.edge_index] += 1
    triangles = mesh.loop_triangles
    tessellation = hashlib.sha256()
    for triangle in triangles:
        tessellation.update(struct.pack("<3I", *triangle.vertices))
    return {
        "triangle_indices_sha256": tessellation.hexdigest(),
        "vertices": len(mesh.vertices), "edges": len(mesh.edges),
        "polygons": len(mesh.polygons), "triangles": len(triangles),
        "topology_sha256": topology, "basis_coordinates_sha256": coords,
        "loose_edges": findings(i for i, n in enumerate(edge_uses) if n == 0),
        "boundary_edges": findings(i for i, n in enumerate(edge_uses) if n == 1),
        "edges_over_two_faces": findings(i for i, n in enumerate(edge_uses) if n > 2),
        "degenerate_triangles": findings(i for i, t in enumerate(triangles)
                                         if not math.isfinite(t.area) or t.area <= AREA_EPS),
        "missing_uv": len(mesh.uv_layers) == 0,
        "collapsed_uv_triangles": {uv.name: findings(collapsed(uv, triangles)) for uv in mesh.uv_layers},
        "shape_keys": [k.name for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else [],
        "material_slots": [slot.material.name_full if slot.material else None for slot in obj.material_slots],
        "skinning": [skin(obj, mod, limit) for mod in obj.modifiers
                     if mod.type == "ARMATURE" and mod.show_render],
    }


def compare(baseline, current):
    old = json.loads(baseline.read_text(encoding="utf-8-sig"))
    if old.get("schema") != SCHEMA or old.get("collection") != current["collection"]:
        raise ValueError("Baseline must use the same report schema and collection scope.")
    before, after = old["meshes"], current["meshes"]
    shared = before.keys() & after.keys()
    changed = {name for name in shared if before[name]["topology_sha256"] != after[name]["topology_sha256"]}
    moved = [name for name in shared - changed
             if before[name]["basis_coordinates_sha256"] != after[name]["basis_coordinates_sha256"]]
    comparable = {name for name in shared - changed if "triangle_indices_sha256" in before[name]}
    tessellated = [name for name in comparable
                   if before[name]["triangle_indices_sha256"] != after[name]["triangle_indices_sha256"]]
    return {"baseline": str(baseline.resolve()), "added": sorted(after.keys() - before.keys()),
            "changed_triangles_same_topology": sorted(tessellated),
            "triangles_unchecked_same_topology": sorted(shared - changed - comparable),
            "removed": sorted(before.keys() - after.keys()), "changed_topology": sorted(changed),
            "changed_basis_same_topology": sorted(moved)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New JSON report path")
    parser.add_argument("--collection", help="Restrict the active scene to this collection and its descendants")
    parser.add_argument("--baseline", type=Path, help="Compare against an earlier audit with the same scope")
    parser.add_argument("--max-influences", type=int, default=4, help="Report vertices exceeding this count")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath or bpy.data.is_dirty:
        parser.error("Open a saved .blend in a fresh background process.")
    if args.max_influences < 1 or args.out.suffix.lower() != ".json":
        parser.error("Use a positive influence limit and a new .json file.")
    if args.out.exists():
        raise FileExistsError(f"Report already exists: {args.out}")
    scene = bpy.context.scene
    objects = scene.objects
    if args.collection is not None:
        choices = [c for c in (scene.collection, *scene.collection.children_recursive) if c.name == args.collection]
        if len(choices) != 1:
            raise ValueError(f"Expected one collection named {args.collection!r} in the active scene.")
        objects = choices[0].all_objects
    meshes = {o.name_full: inspect_mesh(o, args.max_influences) for o in objects if o.type == "MESH"}
    if not meshes:
        raise ValueError("No mesh objects in the selected scope.")
    report = {
        "schema": SCHEMA, "source": bpy.data.filepath, "blender": bpy.app.version_string,
        "scene": scene.name, "collection": args.collection,
        "limits": {"max_influences": args.max_influences, "weight_tolerance": WEIGHT_EPS,
                   "local_triangle_area": AREA_EPS, "uv_triangle_area": AREA_EPS},
        "meshes": meshes,
    }
    if args.baseline:
        report["comparison"] = compare(args.baseline, report)
    text = json.dumps(report, indent=2, allow_nan=False)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(text + "\n")
    print(f"Audited {len(meshes)} mesh objects and {sum(m['triangles'] for m in meshes.values())} triangles.")
    if "comparison" in report:
        print("Baseline changes", {k: len(v) for k, v in report["comparison"].items() if k != "baseline"})
    print("Report", args.out)


if __name__ == "__main__":
    main()
