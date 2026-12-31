"""Local command line for Anime Character Studio. Requires Python 3.10+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SKILLS = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "skills"
CHAR = SKILLS / "character-3d"
MODULES = {"hair_guides": "Convert local HairDeck or CHARM cards into editable solid guides.",
           "face": "Measure artwork or compare fitted and assumed head sections.",
           "spring": "Estimate damped spring inputs or measure signed motion from a CSV.",
           "blind": "Compare matched view manifests in an offline, anonymized viewer."}


def face_python():
    configured = os.environ.get("ANIME_FACE_PYTHON")
    config = HERE.parent / "local.json"
    if not configured and config.is_file():
        configured = json.loads(config.read_text(encoding="utf-8-sig")).get("face_python")
    if configured:
        exe = Path(configured)
        if not exe.is_absolute() or not exe.is_file():
            raise ValueError("Set ANIME_FACE_PYTHON to an existing absolute Python executable.")
        return str(exe)
    return sys.executable


def sha256(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def find_tools():
    config = CHAR / "local.json"
    try:
        local = json.loads(config.read_text(encoding="utf-8-sig"))
        if not isinstance(local, dict):
            local = {}
    except (OSError, ValueError):
        local = {}
    tools = {}
    for name in ("blender", "ffmpeg", "ffprobe"):
        chosen = os.getenv(name.upper() + "_EXE")
        candidates = [chosen] if chosen else [local.get(name), shutil.which(name)]
        tools[name] = next((str(Path(p).resolve()) for p in candidates
                            if isinstance(p, str) and Path(p).is_absolute() and Path(p).is_file()), None)
    return tools


def doctor(tools):
    astra = Path(os.getenv("ASTRA_ROOT") or "E:/Codex/Astra3D")
    optional = {
        "character_forms": CHAR / "scripts" / "forms.py",
        "character_fitting": CHAR / "scripts" / "base_fit.py",
        "character_cli": CHAR / "scripts" / "run.py",
        "base_index": CHAR / "assets" / "bases" / "library.json",
        "astra": astra / "astra.cmd",
    }
    try:
        face = face_python()
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        face = str(exc)
    return {"python": sys.executable, "face_python": face, "tools": tools,
            "optional": {k: str(p) if p.is_file() else None for k, p in optional.items()},
            "scope": "File discovery only. No external jobs or add-ons were started."}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    if sys.argv[1:2] and sys.argv[1] in MODULES:
        name = sys.argv[1]
        exe = face_python() if name == "face" else sys.executable
        return subprocess.call([exe, "-B", "-X", "utf8", str(HERE / (name + ".py")), *sys.argv[2:]])
    actions = parser.add_subparsers(dest="action", required=True)
    for name, summary in MODULES.items():
        actions.add_parser(name, help=summary)
    actions.add_parser("doctor", help="Locate local tools and optional integrations.")
    align = actions.add_parser("align", help="Register reference traces on a model view.", allow_abbrev=False)
    align.add_argument("image", type=Path, help="Original model view PNG")
    align.add_argument("--guide", required=True, type=Path)
    align.add_argument("--out", required=True, type=Path, help="New evidence directory")
    for name, summary in [
        ("build", "Run trusted build() in a new blank scene."),
        ("patch", "Run trusted patch() against a saved file and save a new version."),
        ("audit", "Inspect meshes in a saved file. Pass audit options after the source."),
        ("views", "Render controlled views. Pass view options after the source."),
        ("probe", "Check reversible edits, deformation or a signed vertex trajectory in memory."),
        ("review", "Inspect sections, facial loops, UVs, expression scope and chain connections."),
    ]:
        p = actions.add_parser(name, help=summary, description=summary, allow_abbrev=False)
        if name == "views":
            p.epilog = ("Options: --collection NAME, --focus OBJECT or --box X Y Z SPAN, "
                        "--front DEGREES, --frame N, --size PIXELS, --samples N, "
                        "--views front plus30 minus30 plus45 minus45 plus70 minus70 plus90 minus90 "
                        "rearL rearR back low high, --orbit N, --frames F1 F2 ..., "
                        "--hide NAME (repeatable), --passes color clay wire parts.")
        if name == "probe":
            p.epilog = ("Use --plan checks.json for independent reversible edits or "
                        "--track OBJECT --vertex ID --axis X Y Z --range FIRST LAST [--relative-to OBJECT].")
        if name == "audit":
            p.epilog = "Options: --collection NAME, --baseline OLD.json, --max-influences N."
        if name == "review":
            p.add_argument("--plan", type=Path, required=True, help="JSON choosing hair, face, uv, expressions or dynamics.")
            p.add_argument("--strict", action="store_true", help="Return failure on recorded issues.")
        if name != "build":
            p.add_argument("source", type=Path, help="Saved .blend file")
        if name in ("build", "patch"):
            p.add_argument("--script", type=Path, required=True, help="Reviewed local Python file")
        if name == "patch":
            p.add_argument("--expect", help="Expected source SHA-256")
        p.add_argument("--out", type=Path, required=True,
                       help="Unused directory for views, probe or review. JSON for audit, .blend for edits.")
    args, extra = parser.parse_known_args()
    if extra and args.action not in ("views", "audit", "probe"):
        parser.error(f"Unexpected options {extra}")
    tools = find_tools()
    if args.action == "doctor":
        print(json.dumps(doctor(tools), indent=2))
        return 0
    if args.action == "align":
        from align import align_view
        print(json.dumps(align_view(args.image, args.guide, args.out), indent=2))
        return 0
    if not tools["blender"]:
        parser.error("Provide an absolute BLENDER_EXE path or add Blender to PATH.")
    if args.out.is_symlink() or args.out.exists():
        parser.error(f"Choose a new destination. Already present at {args.out}")
    out = args.out.resolve()
    suffix = {"audit": ".json", "patch": ".blend", "build": ".blend"}.get(args.action)
    if suffix and out.suffix.lower() != suffix:
        parser.error(f"Destination must end in {suffix}")
    cmd = [tools["blender"], "--background", "--factory-startup", "--disable-autoexec",
           "--python-exit-code", "1"]
    if args.action != "build":
        src = args.source.resolve(strict=True)
        if src.suffix.lower() != ".blend" or not src.is_file():
            parser.error("Use a saved .blend file.")
        cmd.append(str(src))
    helper = {"audit": "audit_mesh.py", "views": "views.py", "probe": "probe.py",
              "review": "studio_review.py"}.get(args.action, "edit.py")
    cmd.extend(["--python", str(HERE / helper), "--", "--out", str(out)])
    if args.action == "review":
        cmd.extend(["--plan",str(args.plan.resolve(strict=True))])
        if args.strict:
            cmd.append("--strict")
    if helper == "edit.py":
        script = args.script.resolve(strict=True)
        if script.suffix.lower() != ".py" or not script.is_file():
            parser.error("Provide a trusted .py file.")
        cmd.extend(["--script", str(script), "--action", args.action])
        if args.action == "patch":
            stamp = sha256(src)
            if args.expect and stamp != args.expect.lower():
                parser.error("The source differs from the requested baseline.")
            cmd.extend(["--source", str(src), "--expect", stamp])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    result = subprocess.run(cmd + extra, env=env)
    if result.returncode:
        return result.returncode
    proof = out / (args.action + ".json") if args.action in ("views", "probe", "review") else out
    if not proof.is_file() or proof.stat().st_size == 0:
        parser.error(f"No completed output at {proof}")
    print(json.dumps({"output": str(proof), "sha256": sha256(proof)}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
