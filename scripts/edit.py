"""Run one trusted scene function in a disposable background Blender process."""
import argparse
from pathlib import Path
import runpy
import sys

import bpy


def main():
    if not bpy.app.background:
        raise RuntimeError("Start through studio.py in a separate background process.")
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--script", type=Path, required=True)
    p.add_argument("--action", choices=("build", "patch"), required=True)
    p.add_argument("--source", type=Path)
    p.add_argument("--expect")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from studio import sha256
    target = args.out
    if target.suffix.lower() != ".blend" or target.exists() or target.is_symlink():
        raise ValueError("Provide an unused .blend destination.")

    def check_source():
        if args.action == "patch":
            if not bpy.data.filepath or Path(bpy.data.filepath).resolve() != args.source:
                raise RuntimeError("The open file differs from the requested source.")
            if sha256(args.source) != args.expect:
                raise RuntimeError("The source changed. Review the latest saved version.")
        elif bpy.data.filepath:
            raise RuntimeError("A build must start in a new file.")

    check_source()
    if args.action == "build":
        bpy.ops.wm.read_factory_settings(use_empty=True)
    sys.path.insert(0, str(args.script.parent))
    namespace = runpy.run_path(str(args.script), run_name="character_recipe")
    entry = namespace.get(args.action)
    if not callable(entry):
        raise ValueError(f"Define {args.action}() in the supplied script.")
    entry()
    bpy.context.view_layer.update()
    check_source()
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    status = bpy.ops.wm.save_as_mainfile(filepath=str(target), copy=True, relative_remap=True)
    if "FINISHED" not in status:
        raise RuntimeError("Blender did not finish saving the candidate.")


if __name__ == "__main__":
    main()
