"""Estimate a White Dragon spring or measure a signed tip trace. The CLI is read-only."""
import argparse
import csv
import json
import math
from pathlib import Path


PRESETS = {"preview": (60, 2), "sketch": (60, 2), "standard": (90, 3), "final": (120, 4)}


def positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Expected a finite positive value.")
    return value


def limit(n):
    """Largest rebound with v[n] = 0 and nonnegative damping."""
    return math.cos(math.pi / n) ** n if n > 2 else 0.0


def compensate(n, ratio, hz, spring, drag, peak):
    # Backward Euler pole r exp(i theta). For a sampled trough at n,
    # theta = pi/(n+t), 0 <= t <= 1. Then -x[n]/x[0] = r**n (A+B*r).
    # Nonnegative drag requires r <= cos(theta). At t=0, v[n]=0.
    maximum = limit(n if peak == "stationary" else n + 1)
    if maximum == 0 or (ratio > maximum and not math.isclose(ratio, maximum, rel_tol=1e-13)):
        return None
    t = 0.0 if peak == "stationary" else 0.5
    if peak == "sampled" and math.isclose(ratio, maximum, rel_tol=1e-13):
        t = 1.0
    while True:
        theta = math.pi / (n + t)
        c, s = math.cos(theta), math.sin(theta)
        a, b = math.sin((1 - t) * theta) / s, math.sin(t * theta) / s
        # Prefer an isolated sampled trough. Move towards the later tie
        # only if the midpoint cannot supply the requested amplitude.
        if t in (0, 1) or c ** n * (a + b * c) >= ratio:
            break
        t = (t + 1) / 2

    if t == 0:
        r = ratio ** (1 / n)
    elif t == 1:
        r = c
    else:
        # Invert the monotonic amplitude in log space.
        target = math.log(ratio)
        lo, hi = target / n, math.log(c)
        for _ in range(60):
            mid = (lo + hi) / 2
            if n * mid + math.log(a + b * math.exp(mid)) < target:
                lo = mid
            else:
                hi = mid
        r = math.exp((lo + hi) / 2)
    decay = max(0.0, c - r)  # roundoff at zero physical damping
    scale = math.hypot(decay, s)
    frequency, damping = hz * scale / (math.tau * r), decay / scale
    trough = [n - 1, n] if t == 0 else [n, n + 1] if t == 1 else [n]
    return {"effective_hz": frequency, "effective_zeta": damping,
            "segment": {"frequency": frequency / spring, "damping": damping / drag},
            "minimum_steps": trough}


def solve(args, rate):
    if not 0 <= args.ratio < 1 or args.frames <= 0:
        raise ValueError("Use 0 <= ratio < 1 and a positive whole frame count.")
    steps, iterations = PRESETS[args.quality]
    sub = max(1, math.ceil((steps - 0.0001) / rate))
    hz, n = rate * sub, args.frames * sub
    out = {"scope": "free scalar spring, fixed goal, release from rest",
           "quality": args.quality, "nominal_hz": steps, "iterations": iterations,
           "substeps": sub, "solver_hz": hz, "steps_to_peak": n,
           "spring": args.spring, "drag": args.drag, "peak": args.peak,
           "ratio": args.ratio, "frames": args.frames,
           "limits": {"stationary": limit(n), "sampled": limit(n + 1)}}
    if args.ratio == 0:
        return {**out, "status": "no_reverse_peak", "candidate": None,
                "reason": "Zero overshoot gives no peak time. Choose a settling time instead."}
    loss = -math.log(args.ratio)
    scale = math.hypot(math.pi, loss)
    out["ideal"] = {"effective_hz": scale * rate / (math.tau * args.frames),
                    "effective_zeta": loss / scale}
    out["candidate"] = compensate(n, args.ratio, hz, args.spring, args.drag, args.peak)
    if out["candidate"] is None:
        out["status"] = "outside_requested_limit"
        if args.peak == "stationary" and compensate(n, args.ratio, hz, args.spring, args.drag, "sampled"):
            out["alternative"] = "Use --peak sampled if a sampled minimum suffices."
        else:
            out["alternative"] = "Increase time or actual substeps, or lower the ratio."
    else:
        out["status"] = "estimate"
    return out


def apply_segment(rig, label, index, estimate):
    """For a trusted background patch only. Index is zero-based. Never bake here."""
    import bpy

    scene = bpy.context.scene
    if (not bpy.app.background or not bpy.data.filepath or rig is None or rig.type != "ARMATURE"
            or scene.objects.get(rig.name) != rig or rig.library or rig.data.library
            or rig.override_library or rig.data.override_library or rig.data.users != 1):
        raise ValueError("Use a local single-user rig in a saved background patch.")
    if type(index) is not int or index < 0 or not isinstance(label, str) or not label:
        raise ValueError("Specify the exact chain label and a zero-based integer index.")
    if not isinstance(estimate, dict) or estimate.get("status") != "estimate":
        raise ValueError("Pass a feasible spring solve JSON result.")
    rate = scene.render.fps / scene.render.fps_base
    try:
        args = argparse.Namespace(**estimate)
        if (type(args.frames) is not int or args.peak not in ("stationary", "sampled")
                or not math.isclose(args.fps, rate, rel_tol=1e-7)
                or not math.isclose(positive(args.spring), rig["Spring"], rel_tol=1e-6)
                or not math.isclose(positive(args.drag), rig["Drag"], rel_tol=1e-6)):
            raise ValueError("Check scene frame rate and held Spring / Drag values.")
        checked = solve(args, args.fps)
        values = checked["candidate"]["segment"]
        if (args.candidate != checked["candidate"] or args.substeps != checked["substeps"]
                or not all(math.isfinite(x) for x in values.values())):
            raise ValueError("Regenerate the unedited solve result.")
    except (TypeError, KeyError, AttributeError, ArithmeticError) as exc:
        raise ValueError("Incomplete or invalid solve result or rig.") from exc

    prop = "White Dragon dynamics"
    original = bpy.data.texts.get(rig.data.get(prop, "White Dragon | Dynamics.json"))
    if not original or original.library or original.filepath:
        raise ValueError("Expected an embedded local dynamics manifest.")
    spec = json.loads(original.as_string())
    chain, = (c for c in spec["chains"] if c["label"] == label)
    names, params = chain["names"], chain["params"]
    if (spec.get("version") != 1 or index >= len(names) or names[index] not in rig.data.bones
            or any(len(params[k]) != len(names) for k in values)):
        raise ValueError("Check manifest version, chain length and segment bone.")
    if all(params[k][index] == val for k, val in values.items()):
        raise ValueError("The requested segment already has these values.")
    for k, val in values.items():
        params[k][index] = val
    payload = json.dumps(spec, allow_nan=False, ensure_ascii=False)
    copied = bpy.data.texts.new("White Dragon | Dynamics trial.json")
    copied.write(payload)
    copied.use_fake_user = original.use_fake_user = True
    rig.data[prop] = copied.name
    return copied.name


def read_trace(path, equilibrium):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp)
        if not {"frame", "tip"}.issubset(reader.fieldnames or ()):
            raise ValueError("CSV requires frame,tip columns.")
        for row in reader:
            frame = float(row["frame"] or "")
            offset = float(row["tip"] or "") - equilibrium
            if not math.isfinite(frame) or not math.isfinite(offset) or (rows and frame <= rows[-1][0]):
                raise ValueError("Use finite tip and frame values with strictly increasing frames.")
            rows.append((frame, offset))
    if not rows:
        raise ValueError("Empty trace.")
    return rows


def measure(args, rate):
    tol = args.tolerance
    if tol < 0 or not math.isfinite(tol):
        raise ValueError("Tolerance must be finite and nonnegative.")
    rows = read_trace(args.trace, args.equilibrium)
    # Pick the largest excursion on each side between sign changes.
    # A cut-in or cut-off extremum cannot establish a peak.
    lobes = []
    last_above = -1
    for i, (_, x) in enumerate(rows):
        if abs(x) <= tol:
            continue
        last_above = i
        if not lobes or (x > 0) != (lobes[-1][2] > 0):
            lobes.append([i, i, x])
        elif abs(x) > abs(lobes[-1][2]):
            lobes[-1] = [i, i, x]
        elif x == lobes[-1][2]:
            lobes[-1][1] = i
    peaks = [{"frames": [rows[i][0], rows[j][0]], "offset": x}
             for i, j, x in lobes if (i > 0 or args.release) and j < len(rows) - 1]
    tail = rows[last_above + 1:]
    out = {"equilibrium": args.equilibrium, "tolerance": tol, "release": args.release,
           "samples": len(rows), "max_abs_offset": max(abs(x) for _, x in rows),
           "final_offset": rows[-1][1], "tail_in_band_samples": len(tail),
           "tail_in_band_from_frame": tail[0][0] if tail else None, "peaks": peaks,
           "ratio": None, "interval_frames": None, "interval_seconds": None}
    if len(peaks) < 2:
        return {**out, "status": "no_reliable_pair"}
    first, second = peaks[:2]
    span = [second["frames"][0] - first["frames"][1],
            second["frames"][1] - first["frames"][0]]
    return {**out, "status": "measured", "ratio": abs(second["offset"] / first["offset"]),
            "interval_frames": span, "interval_seconds": [d / rate for d in span]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    subs = parser.add_subparsers(required=True)
    p = subs.add_parser("solve", help="Estimate effective and per-segment values.", allow_abbrev=False)
    m = subs.add_parser("measure", help="Read signed tip samples relative to a fixed rest point.", allow_abbrev=False)
    for sub in (p, m):
        sub.add_argument("--fps", type=positive, required=True, help="Scene render.fps")
        sub.add_argument("--fps-base", type=positive, default=1., help="Scene render.fps_base")
    p.set_defaults(run=solve)
    p.add_argument("--ratio", type=float, required=True, help="Reverse peak fraction, e.g. 0.25")
    p.add_argument("--frames", type=int, required=True, help="Whole delivery frames to reverse peak")
    p.add_argument("--quality", type=str.lower, choices=PRESETS, default="final")
    p.add_argument("--spring", type=positive, default=1., help="Current global Spring multiplier")
    p.add_argument("--drag", type=positive, default=1., help="Current global Drag multiplier")
    p.add_argument("--peak", choices=("stationary", "sampled"), default="stationary",
                   help="Require zero velocity at step N, or a minimum sample at N")
    m.set_defaults(run=measure)
    m.add_argument("trace", type=Path, help="CSV with frame,tip columns")
    m.add_argument("--equilibrium", type=float, required=True, help="Stable tip coordinate")
    m.add_argument("--tolerance", type=float, required=True, help="Noise band in tip units")
    m.add_argument("--release", action="store_true", help="First sample is a known release from rest")
    args = parser.parse_args(argv)
    try:
        rate = positive(args.fps / args.fps_base)
        print(json.dumps({"fps": rate, **args.run(args, rate)}, allow_nan=False, indent=2))
    except (OSError, ArithmeticError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
