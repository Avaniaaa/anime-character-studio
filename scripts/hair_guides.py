"""Offline JSON guides for Anime Character Studio. Blender is needed only for build()."""
import argparse
import json
import math
from pathlib import Path


def _values(row, sizes):
    if not isinstance(row, (tuple, list)) or len(row) not in sizes or any(
        type(x) not in (float, int) or not math.isfinite(x) for x in row
    ):
        raise ValueError("Expected a finite numeric row of size " + str(sizes))
    return list(row)


def _index(i, n):
    if type(i) is not int or not 0 <= i < n:
        raise ValueError(f"Index {i!r} outside [0,{n}).")
    return i


def _width_axis(vec, rows):
    a, b = rows[:2]
    t = [b[i] - a[i] for i in range(3)]
    length = math.hypot(*t)
    if length < 1e-8:
        raise ValueError("Coincident root points.")
    t = [v / length for v in t]
    for v in (vec, [1, 0, 0], [0, 1, 0], [0, 0, 1]):
        d = sum(x*y for x, y in zip(t, v))
        normal = [x-d*y for x, y in zip(v, t)]
        size = math.hypot(*normal)
        if size > 1e-6:
            return [v / size for v in normal], v is not vec
    raise ValueError("Invalid width axis.")


def convert(cards, chains=(), *, basis, scale, shift=(0, 0, 0), minimum=0.0002,
            prefix="Lock", forks=(), include=None):
    """Convert a selected list in its original index space. No automatic clustering."""
    _values([scale, minimum], (2,))
    shift = _values(shift, (3,))
    if basis not in ("y-up", "z-up") or min(scale, minimum) <= 0:
        raise ValueError("Supply source basis and positive scale and minimum size.")
    if not isinstance(cards, list) or not cards or not isinstance(chains, (list, tuple)):
        raise ValueError("Expected card list and optional independent chain list.")
    def rotate(v):
        x, y, z = v
        return [x, -z, y] if basis == "y-up" else [x, y, z]

    def point(v):
        return [x * scale + d for x, d in zip(rotate(v), shift)]

    indices = list(range(len(cards))) if include is None else list(include)
    if not indices or len(set(indices)) != len(indices):
        raise ValueError("Choose unique card indices.")
    source, notes = {}, []
    for i in indices:
        card = cards[_index(i, len(cards))]
        raw = card["seq"]
        shape = card.get("shape", "square")
        if shape not in ("square", "triangle") or len(raw) < 2:
            raise ValueError(f"Card {i} needs square/triangle and at least two distinct rows.")
        rows, depths = [], []
        for j, r in enumerate(raw):
            r = _values(r, (5, 8))
            if len(r) != len(raw[0]) or min(r[3:5]) < 0:
                raise ValueError(f"Invalid dimensions or layout on {i}:{j}.")
            pos = point(r[:3])
            if rows and math.dist(pos, rows[-1][:3]) < 1e-8:
                raise ValueError(f"Duplicate guide points {i}:{j}. Clean them first.")
            w, d = r[3]*scale, r[4]*scale
            if min(w, d) < minimum:
                notes.append([i, j, "finite width or thickness floor"])
            half = max(minimum, w)*.5
            # Match triangle's +t/3 and -t/6 centerline extents at the ridge.
            depth = max(minimum, d*(.5 if shape == "triangle" else 1.))
            rows.append(pos + [half, half, d/12 if shape == "triangle" else 0., 0.])
            depths.append(depth)
        v = rotate(raw[0][5:8]) if len(raw[0]) == 8 else [0, 0, 0]
        axis, inferred = _width_axis(v, rows)
        if inferred:
            notes.append([i, 0, "width direction inferred"])
        colors = [_values(c, (3,)) for c in card.get("colors", [])]
        if any(not 0 <= k <= 1 for rgb in colors for k in rgb):
            raise ValueError("Expected sRGB color samples in [0,1].")
        source[i] = dict(name=f"{prefix}.{i:03d}", axis=axis, rows=rows, depths=depths,
                         source_id=i, source_shape=shape, source_srgb=colors,
                         color_range=[0., 1.])

    used, locks = set(), []
    for fork in forks:
        stem_id = fork["stem"]
        base = source[stem_id]
        last = _index(fork["at"], len(base["rows"]))
        if last < 1 or len(fork["tips"]) < 2:
            raise ValueError("Keep at least two upstream rows and two distal branches.")
        combined = dict(base, rows=base["rows"][:last+1], depths=base["depths"][:last+1],
                        branches=[], color_range=[0., _fraction(base, last)])
        members = {stem_id}
        children = set()
        for j, first in fork["tips"]:
            branch = source[j]
            _index(first, len(branch["rows"]))
            if j in children or (j == stem_id and first <= last):
                raise ValueError("Use each tip once and cut below a reused stem.")
            children.add(j)
            members.add(j)
            # Tip frame is transported from the shared parent. Twist is editable per row.
            part = dict(branch, rows=branch["rows"][first:], depths=branch["depths"][first:],
                        name=f"Tip.{j:03d}", columns=4,
                        color_range=[_fraction(branch, max(0, first-1)), 1.])
            del part["axis"]
            combined["branches"].append(part)
        if used & members:
            raise ValueError("Do not build a source card into multiple forks.")
        used.update(members)
        locks.append(combined)
        notes.append([stem_id, last, "shared row replaces upstream overlap, inspect branch rolls"])
    locks.extend(source[i] for i in indices if i not in used)
    guides = []
    for i, chain in enumerate(chains):
        knots = [point(_values(q, (3,))) for q in chain["joints"]]
        if len(knots) < 2 or any(math.dist(a,b) < 1e-8 for a,b in zip(knots,knots[1:])):
            raise ValueError(f"Degenerate spring guide {i}.")
        guides.append(dict(name=f"{prefix}.Guide.{i:03d}", joints=knots,
                           source_stiffness=chain.get("stiffness")))
    return dict(schema="studio.hair/1", basis=basis, scale=scale, shift=shift,
                locks=locks, guides=guides, notes=notes)


def _fraction(lock, index):
    rows = lock["rows"]
    lengths = [math.dist(a[:3], b[:3]) for a, b in zip(rows, rows[1:])]
    return sum(lengths[:index]) / sum(lengths)


def _color(part, t):
    strip = part["source_srgb"]
    start, stop = part["color_range"]
    u = min(len(strip)-1, max(0., (start+t*(stop-start))*len(strip)-.5))
    i = int(u)
    def linear(c):
        return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
    return [linear(a+(b-a)*(u-i)) for a,b in zip(strip[i],strip[min(i+1,len(strip)-1)])]+[1.]


def build(data, *, collection=None, material=None, guides=True):
    """Create closed editable meshes and non-rendering chain guides in a background patch."""
    import bpy
    import studio_hair
    if data.get("schema") != "studio.hair/1":
        raise ValueError("Expected a converted Studio guide file.")
    items = data["locks"] + (data["guides"] if guides else [])
    names = [x["name"] for x in items]
    if len(names) != len(set(names)) or any(n in bpy.data.objects or len(n.encode())>63 for n in names):
        raise ValueError("Use distinct unused names within Blender's limit.")
    col = collection if collection is not None else bpy.context.scene.collection
    made = []
    for spec in data["locks"]:
        obj = studio_hair.solid(spec, collection=col, material=material)
        made.append(obj)
        regions = [spec] + spec.get("branches", [])
        if all(p["source_srgb"] for p in regions):
            mesh = obj.data
            lookup = {obj.vertex_groups["Stem" if p is spec else p["name"]].index:p for p in regions}
            local = mesh.attributes["hair_t"]
            colors = [_color(lookup[v.groups[0].group], local.data[v.index].value) for v in mesh.vertices]
            attr = mesh.color_attributes.new(name="HairColor", type="FLOAT_COLOR", domain="POINT")
            attr.data.foreach_set("color", [c for row in colors for c in row])
    if guides:
        for g in data["guides"]:
            curve = bpy.data.curves.new(g["name"], "CURVE")
            curve.dimensions = "3D"
            line = curve.splines.new("POLY")
            line.points.add(len(g["joints"])-1)
            for p, joint in zip(line.points, g["joints"]):
                p.co = [*joint, 1.]
            obj = bpy.data.objects.new(g["name"], curve)
            obj["source_guide"] = json.dumps(g, allow_nan=False)
            obj.hide_render = True
            col.objects.link(obj)
            made.append(obj)
    return made


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cards", type=Path)
    p.add_argument("--chains", type=Path)
    p.add_argument("--plan", type=Path, help="Reviewed JSON with optional forks and include.")
    p.add_argument("--basis", choices=("z-up", "y-up"), required=True)
    p.add_argument("--scale", type=float, required=True)
    p.add_argument("--shift", nargs=3, type=float, default=(0,0,0))
    p.add_argument("--minimum", type=float, default=.0002)
    p.add_argument("--prefix", default="Lock")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))
    try:
        plan = load(args.plan) if args.plan else {}
        if set(plan) - {"forks", "include"}:
            raise ValueError("Unexpected plan field.")
        data = convert(load(args.cards), load(args.chains) if args.chains else (),
                       basis=args.basis, scale=args.scale, shift=args.shift,
                       minimum=args.minimum, prefix=args.prefix, **plan)
        payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
        with args.out.open("x", encoding="utf-8") as fp:
            fp.write(payload + "\n")
        print(json.dumps(dict(locks=len(data["locks"]), guides=len(data["guides"]),
                              notes=data["notes"]), ensure_ascii=False))
    except (TypeError, KeyError, ValueError, OSError, AttributeError, ArithmeticError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
