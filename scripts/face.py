"""Measure reference art or evaluate a reviewed face section plan locally."""

import argparse
import contextlib
import io
import json
import math
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text + "\n")


def measure(args):
    from vendor.modelgenerator import eye_analyzer, face_analyzer

    if not args.side and (args.side_crop or args.facing != "auto"):
        raise ValueError("--side-crop and --facing require --side")
    for image in (args.front, args.side):
        if image and not image.is_file():
            raise ValueError(f"Image not found: {image}")
    front = ["--avatar", str(args.front.resolve())]
    opts = []
    if args.side:
        opts += ["--side-img", str(args.side.resolve()), "--facing", args.facing]
    if args.side_crop:
        opts += ["--side-crop", *map(str, args.side_crop)]
    for key in ("hairline", "brow", "nose_base"):
        y = getattr(args, key + "_y")
        if y is not None:
            opts += ["--" + key.replace("_", "-") + "-y", str(y)]

    # A new directory protects the source and all prior evidence, even on retries.
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with contextlib.redirect_stdout(io.StringIO()):
        face_analyzer.main(front + opts + ["--out", str(out / "face")])
        eye_analyzer.main(front + ["--out", str(out / "eyes")])
    face = read(out / "face" / "face_spec.json")
    eyes = read(out / "eyes" / "eye_spec.json")
    gate = face["gate"]
    missing = [side for side in eye_analyzer.SIDES if not eyes[side]["detected"]]
    observed = {side: {lid: eyes[side][lid + "_observed_fraction"] for lid in ("upper", "lower")}
                for side in eye_analyzer.SIDES if side not in missing}
    if gate["missing"] or eyes["status"] != "ok" or missing:
        status = "incomplete"
    elif gate["review"] or eyes["flags"] or any(min(v.values()) < 1 for v in observed.values()):
        status = "review"
    else:
        status = "pass"
    return dict(status=status, front=str(args.front.resolve()),
                side=str(args.side.resolve()) if args.side else None,
                face=gate, profile=face["profile"]["status"],
                cheek_width_px=face["cheek_max_width_px"], mouth_width_px=face["mouth_width_px"],
                eyes=eyes["status"], missing_eyes=missing, eye_flags=eyes["flags"],
                lid_observed_fractions=observed,
                iris_distance_px=eyes["reference_scale"]["center_distance_px"])


def checks(fit):
    # Report each camera separately. A pooled mean can hide a bad profile.
    errors = {}
    for row in fit["rows"]:
        for name, column in row["columns"].items():
            if column.get("mode") == "check":
                errors.setdefault(name, []).append(abs(column["error_px"]))
    return {name: dict(count=len(e), mae_px=sum(e) / len(e), max_abs_px=max(e))
            for name, e in errors.items()}


def sections(args):
    from vendor.reconstruction import sections as solver

    plan = read(args.plan)
    rows = plan["rows"]
    measured = sum(bool(row.get("far_px")) for row in rows)
    if args.candidates:
        if measured:
            raise ValueError("Keep measured far_px. Use --candidates only without oblique observations.")
        if len(set(args.candidates)) < 2 or any(not math.isfinite(p) or p <= 1 for p in args.candidates):
            raise ValueError("Provide at least two distinct finite p values above 1.")
    elif any("p" not in row and not row.get("far_px") for row in rows):
        raise ValueError("Each row needs observed far_px or an explicit p. For assumptions use --candidates.")

    results = []
    for i, p in enumerate(args.candidates or [None], start=1):
        spec = plan if p is None else {**plan, "rows": [dict(row, p=p) for row in rows]}
        fit = solver.solve(spec)
        name = "fit.json" if p is None else f"candidate-{i}.json"
        results.append((name, p, fit))

    args.out.mkdir(parents=True, exist_ok=False)
    reports = []
    for name, p, fit in results:
        save(args.out / name, fit)
        item = dict(file=name, check_views=checks(fit),
                    grid_edges_v=[r["v"] for r in fit["rows"] if r["edge"]])
        if p is not None:
            # A profile alone may give identical contours with very different cheek depths.
            x = [r["half"] / 2 for r in rows]
            v = [r["v"] for r in rows]
            item.update(p=p, depth_at_half_radius=solver.surface(fit, x, v).tolist())
        reports.append(item)
    return dict(status="fit" if measured else "assumed", plan=str(args.plan.resolve()),
                observed_rows=measured, fixed_rows=len(rows) - measured, results=reports)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = cli.add_subparsers(dest="command", required=True)
    m = actions.add_parser("measure", help="Inspect a front portrait and optional true profile.", allow_abbrev=False)
    m.add_argument("front", type=Path)
    m.add_argument("--side", type=Path)
    m.add_argument("--side-crop", type=int, nargs=4, metavar=("L", "T", "R", "B"))
    m.add_argument("--facing", choices=("auto", "left", "right"), default="auto")
    for mark in ("hairline", "brow", "nose-base"):
        m.add_argument("--" + mark + "-y", type=int, help="Confirmed row in the front source image.")
    m.add_argument("--strict", action="store_true", help="Return 1 after saving incomplete or flagged results.")
    s = actions.add_parser("sections", help="Fit observed rows or compare assumptions.", allow_abbrev=False)
    s.add_argument("plan", type=Path)
    s.add_argument("--candidates", type=float, nargs="+", metavar="P",
                   help="Compare uniform p values, replacing all fixed p values. No far_px allowed.")
    for parser in (m, s):
        parser.add_argument("--out", type=Path, required=True, help="New evidence directory.")
    args = cli.parse_args(argv)
    try:
        if args.out.exists() or args.out.is_symlink():
            cli.error(f"Choose a new destination. Already present at {args.out}")
        summary = measure(args) if args.command == "measure" else sections(args)
        save(args.out / "summary.json", summary)
    except ImportError as exc:
        cli.error(f"{exc}. Check this Python environment against references/face.md.")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        cli.error(str(exc))
    brief = summary if args.command == "measure" else {
        key: summary[key] for key in ("status", "observed_rows", "fixed_rows")}
    print(json.dumps(dict(brief, report=str(args.out / "summary.json")), ensure_ascii=False))
    return int(args.command == "measure" and args.strict and summary["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
