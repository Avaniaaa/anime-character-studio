# Local Blender tools

Use [hair_guides and studio_swing](hair-motion.md) for local card JSON, optional chain guides, velocity sharing, capsule budgets and contact-corrected takes. The conversion command uses Python alone. Motion, geometry and Action creation run in Blender.

Run from the character's project directory. Use the installed skill root or substitute the actual path of this skill. The launcher uses Python 3.10+ with the standard library. Scene commands use Blender's embedded Python. The optional face commands need a Python environment with image packages. Run on trusted local inputs in a new background process. No live editor connection is needed.

```powershell
$skills = if ($env:CODEX_HOME) { Join-Path $env:CODEX_HOME 'skills' } else { Join-Path $HOME '.codex\skills' }
$studio = Join-Path $skills 'anime-character-studio\scripts\studio.py'
$info = python -B -X utf8 $studio doctor | ConvertFrom-Json
$info
```

Use `face measure` and `face sections` for [head fitting](face.md). The face interpreter alone can be selected with `ANIME_FACE_PYTHON` or a trusted machine-specific `local.json` at the skill root with an absolute `face_python` path. The environment takes priority. Without either, the launcher uses its own interpreter. Keep local paths out of portable packages.

The existing `build` and `patch` commands supply the Blender imports `studio_face`, `studio_hair`, `studio_uv` and `studio_links`. Use [review plans and the runnable example](review.md) to check any combination of topology, locks, UVs, shape keys and dynamics on a saved asset. These tools use Blender's bundled Python. See [spring timing](spring.md) and [acceptance](acceptance.md) for trajectories, individual probes, frames, orbit, parts and blind comparisons.

`doctor` checks paths only. Set `BLENDER_EXE` to an absolute executable path for a project that needs a specific version. Otherwise the launcher looks for the installed `character-3d/local.json` setting, then PATH. `ASTRA_ROOT` can point to another local studio. Missing optional entries do not block Blender. A missing base index means no indexed library was found at that location. Do not populate it automatically.

Use a fresh destination for every command. Check the process exit code and expected result before continuing. Variables, scene names and filenames below are examples. Never feed received scripts into a Blender process without reviewing them. Disabling embedded auto-execution does not sandbox an explicitly invoked Python script. Check rigs that depend on scripted drivers separately.

## Build or revise

Write the specific geometry or edit in a trusted project Python module using Blender's `bpy` API. Define `build()` for a blank scene or `patch()` for the supplied file. Each function takes no arguments. The launcher handles loading and saving. Keep imports free of side effects. Resolve assets relative to `__file__`, avoid linked changes to shared materials, and keep exact source object names. Set up a world, lights and the desired rendering engine in a new scene if color checks are needed.

```powershell
python -B -X utf8 $studio build --script .\model.py --out .\model-v01.blend
$src = (Resolve-Path .\model-v01.blend).Path
$stamp = (Get-FileHash -Algorithm SHA256 -LiteralPath $src).Hash
```

For revisions, capture the source hash when selecting the baseline. Inspect it and its current views before writing the edit. Use that same hash when saving the candidate.

```powershell
python -B -X utf8 $studio patch $src --expect $stamp --script .\adjust-fringe.py --out .\model-v02.blend
```

Keep the source, candidate and revision script together. A successful save says nothing about visual fidelity. Reopen and compare. Use selective checks for an existing rig, shared data, custom attributes, animated constraints and external files.

### Optional geometry helpers

When `doctor` locates an installed `character_forms`, the trusted build or patch script can load that directory for access to the local geometry functions. In PowerShell set `$env:CHARACTER_FORMS = $info.optional.character_forms` for that session. This example builds a single test lock with sample units and control points.

```python
import os
import sys
from pathlib import Path

def build():
    sys.path.insert(0, str(Path(os.environ["CHARACTER_FORMS"]).parent))
    from forms import hair_lock
    hair_lock("Fringe.A", [
        (-0.20, 0.00, 1.10, 0.05, 0.030),
        ( 0.12, 0.02, 0.80, 0.16, 0.070),
        ( 0.03, 0.05, 0.50, 0.10, 0.035),
        ( 0.20,-0.12, 0.18, 0.01, 0.004),
    ])
```

Rows run from root to tip as `x, y, z, half-width, half-thickness`. Optional roll in degrees must be present on every row when used. Other helpers include `loft` for cross-sections, `panel` for open cloth and `rings` for closed strips. Inspect their signatures in the installed module before use. Without that module, use native Blender mesh or curve operations.

### Optional facial fitting

When `character_fitting` is available, set `$env:CHARACTER_FIT = $info.optional.character_fitting`. For a new local patch you can use this pattern with a project-specific recipe.

```python
import json
import os
import sys
from pathlib import Path

def patch():
    sys.path.insert(0, str(Path(os.environ["CHARACTER_FIT"]).parent))
    from base_fit import fit_face
    recipe = Path(__file__).with_name("face-fit.json")
    fit_face(json.loads(recipe.read_text(encoding="utf-8-sig")))
```

Use a JSON object with `face` set to the actual head mesh name and `landmarks` containing `eye`, `mouth` and `nose` as world-space XYZ arrays. This helper expects Z up, the face toward negative Y and the measured eye on the positive X side of the face. Adjust one measured feature first. Width, height and distance factors such as `jaw_width`, `eye_width` and `eye_distance` are neutral at 1. Offsets such as `nose_depth` and `eye_level` are neutral at 0 and scaled to head height. List additional affected mesh names under `also` only if they should receive the same warp.

This helper can change every shape key on those meshes and move rest bones whose names contain `eye`. If a protected rig or expression must stay identical, use a different local edit. Inspect the new file in neutral, blink and profile before accepting it.

## Inspect meshes

```powershell
python -B -X utf8 $studio audit $src --out .\audit-v01.json --collection Character
python -B -X utf8 $studio audit .\model-v02.blend --out .\audit-v02.json --collection Character --baseline .\audit-v01.json --max-influences 4
```

Omit `--collection` to inspect every mesh in the active scene, including hidden ones. The audit reads original mesh data in Object Mode. Read the findings and sample indices. Resolve collapsed UVs, invalid faces and unexpected holes in context. An open sleeve can have intentional boundary edges. The default four influences is a reporting threshold. Check the actual target budget. Raw deform-group weights ignore masks and envelope effects.

Baseline comparison matches object names and compares counts, ordered polygon indices, derived triangle indices and basis coordinates. Vertex motion can flip the diagonal Blender chooses inside a quad. Check `changed_triangles_same_topology` before relying on identical triangle order for a bake or export. Confirm the actual exporter result separately. A rename appears as removal and addition. A matching topology fingerprint cannot certify spatial correspondence or rule out changed UVs, transforms, modifiers, rigs or materials. Compare these separately and inspect evaluated poses.

## Capture matching views

```powershell
python -B -X utf8 $studio views $src --out .\check-v01 --collection Character --focus Head --frame 1 --size 768 --samples 8 --views front plus45 minus45 plus90 minus90 low high back --passes color clay wire
$check = Get-Content -LiteralPath .\check-v01\views.json -Raw | ConvertFrom-Json
$box = $check.box
python -B -X utf8 $studio views .\model-v02.blend --out .\check-v02 --collection Character --box @box --frame 1 --size 768 --samples 8 --views front plus45 minus45 plus90 minus90 low high back --passes color clay wire
```

- Omit `--focus` to frame the selected geometry together. A focus object sets the framing while neighbors remain visible. `--box X Y Z SPAN` reuses the saved center and square world-space span. Keep the same frame, front, sample settings, size and lighting across checks.
- Blender Z is up. The default front camera is on negative Y. Positive yaw moves toward positive X. Use `--front 180` for a subject facing positive Y. High and low views elevate the camera by +25 or -25 degrees. Confirm the orientation from an asymmetric feature.
- `--collection` hides other geometry where possible and retains scene lights. Use a clean character collection. Check framing manually for instancing, linked assets, hidden collections, render-only effects or view-dependent geometry.
- Color uses the scene renderer with the review camera. Clay and wire use Cycles material overrides. Wire shows rendered triangles, including triangulation inside quads. Check editable edge loops in Object Mode or Edit Mode separately. The sample setting applies to Cycles. These square diagnostic views bypass the compositor and sequencer. Render the actual delivery camera and effects separately.
- `views.json` is written after the complete capture and stores the source hash and camera matrices. Open the images. If a helper fails midway, inspect the log and use a fresh directory for the corrected attempt.

## Compare a contour

Create a JSON guide from an actual matched pair. Coordinates are pixels from the upper left. Each named pair contains a reference point followed by a measured render point. Supply at least two well-separated fixed anchors. Prefer three or more to expose a bad fit. Reserve separate landmarks for checking. Provide traces as ordered polylines in the reference image's coordinates.

```json
{
  "reference": "approved-front.png, uncropped",
  "size": [768, 768],
  "anchors": {
    "earA": [[115, 329], [121, 330]],
    "earB": [[650, 329], [656, 330]],
    "nose": [[382, 419], [388, 420]]
  },
  "checks": {"chin": [[382, 558], [391, 563]]},
  "traces": {"jaw": [[195, 422], [266, 504], [382, 558], [490, 504], [566, 422]]}
}
```

```powershell
python -B -X utf8 $studio align .\check-v01\clay-front.png --guide .\front-v01.json --out .\fit-v01
```

Enter the exact PNG dimensions under `size`. Open `overlay.svg` and inspect `offsets.json`. Cyan traces and rings locate the projected reference. Orange points locate the measured model. The tool fits a single translation, uniform scale and rotation. It relies on supplied measurements. Two anchors can fit perfectly even with a poor landmark choice. Keep reference points fixed across revisions and measure the current model points afresh. A 2D match still needs an oblique depth check.
