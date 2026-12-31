"""Render repeatable orthographic character checks from a saved scene."""
import argparse
import colorsys
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ANGLES = {
    "plus30": (30, 0), "minus30": (-30, 0), "plus70": (70, 0), "minus70": (-70, 0),
    "rearL": (135, 0), "rearR": (-135, 0),
    "front": (0, 0), "plus45": (45, 0), "minus45": (-45, 0),
    "plus90": (90, 0), "minus90": (-90, 0), "back": (180, 0),
    "low": (0, -25), "high": (0, 25),
}
KINDS = {"MESH", "CURVE", "FONT", "SURFACE", "META", "CURVES", "VOLUME", "GREASEPENCIL"}


def bounds(scene, layer, group, focus):
    selected = None
    if group:
        matches = [c for c in (scene.collection, *scene.collection.children_recursive) if c.name == group]
        if len(matches) != 1:
            raise ValueError(f"Expected one scene collection named {group!r}")
        selected = set(matches[0].all_objects)
    for obj in scene.objects:
        if selected is not None and obj not in selected and (obj.type in KINDS or obj.is_instancer):
            obj.hide_render = True
    layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in layer.objects:
        if obj.hide_render or obj.type not in KINDS or (focus and obj.name != focus):
            continue
        ev = obj.evaluated_get(graph)
        points.extend(ev.matrix_world @ Vector(pt) for pt in ev.bound_box)
    if not points:
        raise ValueError("No subject bounds. Check the collection, focus name and active layer.")
    return points


def direction(view, front):
    yaw, elevation = ANGLES[view]
    a, b = math.radians(front + yaw), math.radians(elevation)
    return Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))


def framing(points, box, front, selected):
    if box is not None:
        if not all(map(math.isfinite, box)) or box[3] <= 0:
            raise ValueError("Use finite camera coordinates and a positive span.")
        return Vector(box[:3]), box[3]
    center = Vector((max(c) + min(c)) / 2 for c in zip(*points))
    radius = 0
    # Preserve prior default framing and expand only for additional requested angles.
    for view in dict.fromkeys(["front","plus45","minus45","plus90","minus90","back","low","high",*selected]):
        rot = (-direction(view, front)).to_track_quat("-Z", "Y").inverted()
        for point in points:
            v = rot @ (point - center)
            radius = max(radius, abs(v.x), abs(v.y))
    if radius <= 0 or not math.isfinite(radius):
        raise ValueError("Invalid bounds. Use a nonempty subject.")
    return center, 2.16 * radius


def diagnostic(scene, layer, kind, center, span):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = kind == "clay"
    scene.world = bpy.data.worlds.new("Diagnostic world")
    scene.world.color = (0.34, 0.36, 0.4)
    scene.render.film_transparent = False
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    mat = bpy.data.materials.new("Diagnostic " + kind)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    link = mat.node_tree.links.new
    output = nodes.new("ShaderNodeOutputMaterial")
    if kind == "parts":
        for obj in scene.objects:
            if obj.type in KINDS:
                hue = int(hashlib.sha256(obj.name.encode()).hexdigest()[:6], 16) / 16777216
                obj.color = (*colorsys.hsv_to_rgb(hue, .86, .86), 1.)
        objinfo = nodes.new("ShaderNodeObjectInfo")
        attr = nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "hair_region"
        shift = nodes.new("ShaderNodeMath")
        shift.operation = "MULTIPLY_ADD"
        link(attr.outputs["Fac"], shift.inputs[0])
        shift.inputs[1].default_value = .382
        shift.inputs[2].default_value = .5
        wrap = nodes.new("ShaderNodeMath")
        wrap.operation = "FRACT"
        link(shift.outputs[0], wrap.inputs[0])
        hue = nodes.new("ShaderNodeHueSaturation")
        link(wrap.outputs[0], hue.inputs["Hue"])
        link(objinfo.outputs["Color"], hue.inputs["Color"])
        shader = nodes.new("ShaderNodeEmission")
        link(hue.outputs[0], shader.inputs["Color"])
    elif kind == "clay":
        light = bpy.data.lights.new("Softbox", "AREA")
        light.size = 1.7 * span
        light.energy = 60 * span * span
        key = bpy.data.objects.new("Softbox", light)
        scene.collection.objects.link(key)
        key.location = center + Vector((-.85, -1.1, 1.35)) * span
        key.rotation_euler = (center - key.location).to_track_quat("-Z", "Y").to_euler()
        shader = nodes.new("ShaderNodeBsdfDiffuse")
        shader.inputs["Color"].default_value = (.58, .58, .58, 1)
    else:
        lines = nodes.new("ShaderNodeWireframe")
        lines.use_pixel_size = True
        lines.inputs["Size"].default_value = 1.0
        mask = nodes.new("ShaderNodeMath")
        mask.operation = "SUBTRACT"
        mask.inputs[0].default_value = 1
        link(lines.outputs[0], mask.inputs[1])
        shader = nodes.new("ShaderNodeEmission")
        link(mask.outputs[0], shader.inputs["Color"])
    link(shader.outputs[0], output.inputs["Surface"])
    layer.material_override = mat


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--out", type=Path, required=True)
    angles = p.add_mutually_exclusive_group()
    angles.add_argument("--views", nargs="+", choices=ANGLES)
    angles.add_argument("--orbit", type=int, help="Equally spaced angles at a fixed height.")
    p.add_argument("--passes", nargs="+", choices=["color", "clay", "wire", "parts"], default=["clay"])
    p.add_argument("--collection")
    p.add_argument("--hide", action="append", default=[], help="Object or collection to omit.")
    crop = p.add_mutually_exclusive_group()
    crop.add_argument("--focus", help="Frame by a single object while showing adjacent geometry.")
    crop.add_argument("--box", type=float, nargs=4, metavar=("X", "Y", "Z", "SPAN"))
    p.add_argument("--front", type=float, default=0, help="Degrees from -Y toward +X")
    frames = p.add_mutually_exclusive_group()
    frames.add_argument("--frame", type=int)
    frames.add_argument("--frames", type=int, nargs="+")
    p.add_argument("--size", type=int, default=640)
    p.add_argument("--samples", type=int, default=8)
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not bpy.app.background or not bpy.data.filepath:
        p.error("Open a saved scene with studio.py views.")
    if args.size < 32 or args.samples < 1 or not math.isfinite(args.front):
        p.error("Use size >= 32, samples >= 1 and a finite front angle.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from studio import sha256
    source = Path(bpy.data.filepath)
    scene, layer = bpy.context.scene, bpy.context.view_layer
    if args.orbit is not None:
        if not 3 <= args.orbit <= 720:
            p.error("Use 3 to 720 orbit views.")
        args.views = [f"orbit{i:03d}" for i in range(args.orbit)]
        ANGLES.update({v: (360 * i / args.orbit, 0) for i, v in enumerate(args.views)})
    args.views = list(dict.fromkeys(args.views or ["front", "plus45", "plus90", "low"]))
    frames = list(dict.fromkeys(args.frames or [args.frame if args.frame is not None else scene.frame_current]))
    sub = 0.0 if args.frames or args.frame is not None else scene.frame_subframe
    hidden = set()
    for name in args.hide:
        matches = [c for c in scene.collection.children_recursive if c.name == name]
        obj = scene.objects.get(name)
        if len(matches) + int(obj is not None) != 1:
            p.error(f"Missing or ambiguous object/collection: {name}")
        hidden.update(matches[0].all_objects if matches else [obj])
    def activate(f):
        scene.frame_set(f, subframe=sub)
        for obj in hidden:
            obj.hide_render = True
        layer.update()
    pts = []
    for f in frames:
        activate(f)
        current = bounds(scene, layer, args.collection, args.focus)
        pts.extend(current)
    center, span = framing(pts, args.box, args.front, args.views)
    activate(frames[0])
    cam = bpy.data.cameras.new("Review")
    cam.type, cam.ortho_scale = "ORTHO", span
    cam.clip_start, cam.clip_end = span * 0.001, span * 100
    camera = bpy.data.objects.new("Review", cam)
    scene.collection.objects.link(camera)
    for marker in scene.timeline_markers:
        if marker.camera:
            marker.camera = None
    scene.camera = camera
    for other in scene.view_layers:
        other.use = other == layer
    r = scene.render
    r.resolution_percentage = 100
    r.resolution_x = r.resolution_y = args.size
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.use_compositing = r.use_sequencer = r.use_border = r.use_multiview = False
    r.use_motion_blur = r.use_freestyle = r.use_stamp = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode, r.image_settings.color_depth = "RGBA", "8"
    r.use_file_extension = True
    scene.cycles.samples = args.samples
    camera_box = [*center, span]
    report = {"source": str(source), "sha256": sha256(source), "scene": scene.name,
              "layer": layer.name, "collection": args.collection, "focus": args.focus,
              "frame": scene.frame_current, "subframe": scene.frame_subframe,
              "front": args.front, "box": camera_box, "size": args.size, "frames": frames,
              "hidden": sorted(args.hide), "fps": r.fps / r.fps_base,
              "cycles_samples": args.samples, "blender": bpy.app.version_string, "images": []}
    args.out.mkdir(parents=True, exist_ok=False)
    r.use_persistent_data = True
    for kind in ("color", "clay", "wire", "parts"):
        if kind not in args.passes:
            continue
        if kind != "color":
            diagnostic(scene, layer, kind, center, span)
        for step, view in enumerate(args.views * len(frames)):
            f = frames[step // len(args.views)]
            if step % len(args.views) == 0:
                activate(f)
                scene.camera = camera
                if args.collection:
                    bounds(scene, layer, args.collection, args.focus)
            offset = direction(view, args.front)
            camera.location = center + offset * (5 * span)
            camera.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
            layer.update()
            prefix = f"f{f:06d}-" if args.frames else ""
            target = args.out / f"{prefix}{kind}-{view}.png"
            r.filepath = str(target)
            status = bpy.ops.render.render(write_still=True, scene=scene.name)
            if "FINISHED" not in status or not target.is_file() or not target.stat().st_size:
                raise RuntimeError(f"Render did not complete for {target}")
            report["images"].append({"file": target.name, "engine": r.engine, "frame": f,
                                     "sha256": sha256(target),
                                     "yaw_elevation": ANGLES[view], "pass": kind,
                                     "camera_world": [list(row) for row in camera.matrix_world]})
    if sha256(source) != report["sha256"]:
        raise RuntimeError("The source changed during capture. Repeat with a stable version.")
    with (args.out / "views.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print("Camera box", *camera_box)


if __name__ == "__main__":
    main()
