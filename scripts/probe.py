"""Evaluate independent edit/reset checks or a signed per-vertex trajectory. Never saves a scene."""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import sha256


def xyz(values):
    if len(values) != 3 or not all(math.isfinite(x) for x in values):
        raise ValueError("Supply three finite numbers.")
    return Vector(values)


def geometry(objects):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    result = {}
    for o in objects:
        ev = o.evaluated_get(graph)
        if o.type != "MESH" or not ev.data.vertices:
            raise ValueError(f"Check an evaluated, nonempty mesh: {o.name}")
        co = np.empty(len(ev.data.vertices) * 3, dtype=np.float32)
        ev.data.vertices.foreach_get("co", co)
        m = np.array(ev.matrix_world)
        points = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        if not np.isfinite(points).all():
            raise ValueError(f"Non-finite geometry: {o.name}")
        result[o.name] = points
    return result


def changes(base, other):
    result = {}
    for name, points in base.items():
        if points.shape != other[name].shape:
            raise ValueError(f"Vertex count changed on {name}. Inspect the topology manually.")
        result[name] = float(np.linalg.norm(other[name] - points, axis=1).max())
    return result


def change(control, op):
    # Return a restore function before applying the individual probe.
    which = [k for k in ("key", "property", "move") if k in op]
    if len(which) != 1:
        raise ValueError("Provide one of key, property or move per edit.")
    if "move" in op:
        start = control.location.copy()
        def apply():
            control.location = start + xyz(op["move"])
        def reset():
            control.location = start
    else:
        v = float(op["value"])
        if not math.isfinite(v):
            raise ValueError("Use a finite value.")
        if "key" in op:
            key = control.data.shape_keys.key_blocks[op["key"]]
            start = key.value
            if not key.slider_min <= v <= key.slider_max:
                raise ValueError(f"Outside the slider limits on {key.name}")
            def apply():
                key.value = v
            def reset():
                key.value = start
        else:
            prop = op["property"]
            start = control[prop]
            if type(start) not in (float, int) or (type(start) is int and not v.is_integer()):
                raise ValueError("Use a numeric property of matching type.")
            def apply():
                control[prop] = type(start)(v)
            def reset():
                control[prop] = start
    return apply, reset


def edits(scene, path):
    plan = json.loads(path.read_text("utf-8-sig"))
    tests = plan["edits"]
    tol = float(plan.get("tolerance", 1e-6))
    if not tests or tol < 0 or not math.isfinite(tol):
        raise ValueError("Provide at least one test and a finite nonnegative tolerance.")
    if "frame" in plan:
        scene.frame_set(int(plan["frame"]))
    objects = bpy.context.view_layer.objects
    results = []
    for op in tests:
        control = objects[op["object"]]
        expected, protected = op["change"], op.get("protect", [])
        if (not isinstance(expected, list) or not expected or not isinstance(protected, list)
                or set(expected).intersection(protected)):
            raise ValueError("Give disjoint change and protect arrays with at least one expected mesh.")
        watch = [objects[n] for n in dict.fromkeys(expected + protected)]
        base = geometry(watch)
        apply, reset = change(control, op)
        try:
            apply()
            control.update_tag()
            dx = changes(base, geometry(watch))
        finally:
            reset()
            control.update_tag()
        recovery = changes(base, geometry(watch))
        ok = (all(dx[n] > tol for n in expected) and all(dx[n] <= tol for n in protected)
              and max(recovery.values()) <= tol)
        results.append(dict(edit=op, max_delta=dx, reset_delta=recovery, passed=ok))
        if max(recovery.values()) > tol:
            break
    return dict(frame=scene.frame_current, tolerance=tol, tests=results,
                passed=len(results) == len(tests) and all(t["passed"] for t in results))


def trajectory(scene, args):
    if args.vertex is None or args.vertex < 0 or not args.axis or not args.range:
        raise ValueError("Specify --vertex ID --axis X Y Z --range FIRST LAST.")
    first, last = args.range
    axis = xyz(args.axis)
    if axis.length < 1e-9 or last <= first or (args.bone and not args.relative_to):
        raise ValueError("Use a nonzero axis, increasing frame range and an armature for --bone.")
    axis.normalize()
    obj = bpy.context.view_layer.objects[args.track]
    ref = bpy.context.view_layer.objects[args.relative_to] if args.relative_to else None
    if obj.type != 'MESH':
        raise ValueError("Track a vertex of a mesh object.")
    count, rows = None, []
    for f in range(first, last + 1):
        scene.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(graph)
        n = len(ev.data.vertices)
        if args.vertex >= n or (count is not None and count != n):
            raise ValueError(f"Check evaluated vertex index and stable topology at frame {f}.")
        count = n
        point = ev.matrix_world @ ev.data.vertices[args.vertex].co
        if ref:
            target = ref.evaluated_get(graph)
            frame = target.matrix_world.copy()
            if args.bone:
                frame = frame @ target.pose.bones[args.bone].matrix
            point = frame.inverted() @ point
        value = point.dot(axis)
        if not math.isfinite(value):
            raise ValueError(f"Non-finite coordinate at frame {f}")
        rows.append([f, value])
    with (args.out / "trace.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["frame", "tip"])
        writer.writerows(rows)
    return dict(passed=True, samples=len(rows), track=obj.name, vertex=args.vertex, axis=list(axis),
                reference=args.relative_to, bone=args.bone, first=first, last=last, trace="trace.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--track")
    group.add_argument("--plan", type=Path)
    parser.add_argument("--axis", type=float, nargs=3)
    parser.add_argument("--range", type=int, nargs=2)
    parser.add_argument("--vertex", type=int)
    parser.add_argument("--relative-to")
    parser.add_argument("--bone")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not bpy.app.background or not bpy.data.filepath:
        parser.error("Use studio.py probe on a saved .blend.")
    if args.plan and any(x is not None for x in (args.vertex,args.axis,args.range,args.relative_to,args.bone)):
        parser.error("Trajectory options belong to --track.")
    src = Path(bpy.data.filepath)
    before = sha256(src)
    scene = bpy.context.scene
    args.out.mkdir(parents=True, exist_ok=False)
    report = edits(scene, args.plan) if args.plan else trajectory(scene, args)
    if before != sha256(src):
        raise RuntimeError("Source changed on disk during evaluation.")
    report.update(sha256=before, blender=bpy.app.version_string,
                  fps=scene.render.fps, fps_base=scene.render.fps_base, units="Blender units in chosen space")
    with (args.out/"probe.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    if not report["passed"]:
        raise RuntimeError(f"Edit contract failed. See {args.out/'probe.json'}")


if __name__ == "__main__":
    main()

