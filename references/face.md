# Face measurements and section plans

Use the project Python 3.10+ interpreter and the [local launcher](local-tools.md). Both commands run offline. `sections` needs NumPy. `measure` also needs Pillow and OpenCV (`opencv-python-headless` works). To select an environment for these commands alone, set `ANIME_FACE_PYTHON` to its absolute Python executable path. For direct use, replace `$studio face` with the path to `scripts/face.py`. Each output directory must be new.

For a new head, fit paired lid and lip rims at low density. Check closure, oblique gaze and mouth motion before adding rows. On a keyed master, preserve vertex order and the original rig. Treat fitted sections and numeric limits as observations for this character only.

## Read the source art

```powershell
python -B -X utf8 $studio face measure .\front.png --side .\profile.png --out .\marks-v01
```

Use a single upright front portrait with both cheeks and chin visible. Omit `--side` if no true profile exists. On a profile sheet add `--side-crop L T R B` (exclusive right and bottom) and optionally `--facing left` or `right` for the nose direction. A confirmed front row can be supplied with `--hairline-y`, `--brow-y` or `--nose-base-y`. Leave hidden marks missing.

Read `summary.json`, then open the overlays beside `face/face_spec.json` and `eyes/eye_spec.json`. The original reports are in Chinese. Pixel coordinates start at each source's upper left. Check the continuous jaw, lip seam, nose and chin against visible skin. Exclude `visible_span_only` rows, lash tips and inferred lid columns from hard constraints. A circle fit can look good while a traced lid follows hair. Check `eyes/eye_detail.png` even with two detected irises.

Missing landmarks, profile or incomplete eyes yield `incomplete`. Flags and partly inferred lids otherwise yield `review`. With `--strict` either result exits 1 after writing evidence. Invalid inputs and existing destinations exit 2. A successful report still requires visual inspection. Keep unobserved features unresolved or label manual assumptions separately.

## Fit or compare

Use a reviewed plan for symmetric, registered orthographic views with level yaw. For perspective, pitch or asymmetry, check the actual cameras and separate left and right surfaces. Align image scales, crop offsets and heights first. Use one length unit throughout. Let x point right, v down and depth d toward the front. Blender coordinates are `(x, -d, -v)`. Projection is `u0 + scale * (x cos yaw - d sin yaw)` in source columns, with yaw in degrees.

Trace rows in increasing v. Record half-width, depth at the widest point (`center`), facial base (`front`) and skull back. Record the source of estimated depths in the project. A local nose projection can use `ridge` and `radius`. Mark the far skin edge in `far_px` only where a calibrated oblique view shows it. Use the minimum column for positive yaw and the maximum for negative yaw. Reserve independent observations in `check_px`. Use a fixed `p` for a hidden row or omit it. A pure profile cannot determine fullness.

This synthetic `plan.json` checks the file format. Its middle row should recover `p=2`. Replace all values for production.

```json
{
  "views": {
    "turn": {"yaw": -30, "scale": 100, "u0": 200},
    "side": {"yaw": 90, "scale": 100, "u0": 200}
  },
  "grid": [1.2, 4, 141],
  "rows": [
    {"v": -1, "half": 1, "center": 0, "front": 1, "back": -1, "p": 2},
    {"v": 0, "half": 1, "center": 0, "front": 1, "back": -1, "far_px": {"turn": 300}, "check_px": {"side": 100}},
    {"v": 1, "half": 1, "center": 0, "front": 1, "back": -1, "p": 2}
  ]
}
```

```powershell
python -B -X utf8 $studio face sections .\plan.json --out .\fit-v01
python -B -X utf8 $studio face sections .\profile-plan.json --candidates 1.7 2 2.3 --out .\options-v01
```

- **Measured rows.** `grid` gives minimum p, maximum p and sample count. In `fit.json`, inspect `fixed`, `edge`, `profile_excess` and each column's `error_px` and `span_px`. A span below tracing uncertainty offers little evidence. Check each angle and worst error in `summary.json`. Recheck registration and line thickness before changing the mesh.
- **Front and profile only.** For `profile-plan.json`, supply only real views and omit `far_px`. Each explicit candidate applies one p to every row, replacing fixed values in memory. The summary labels these results `assumed` and compares depth at x = half / 2 in row order. Without `--candidates`, give each unobserved row its own p. Equal profile errors can hide different cheek depths. Compare matched three-quarter renders and retain uncertainty.
- **Optional eye planes.** A top-level `eyes` object can map names to entries like `{"cx":0.4,"cv":0,"diameter":0.2,"gap":0.01,"tilt":0,"opening":[[0.2,0,0],[0.4,-0.1,0.1],[0.6,0,0]],"slopes":[0.1,0.2,0.3],"width_px":{"side":4}}`. Each opening row gives x, upper v and lower v. Use increasing x and a complete projected horizontal iris diameter. With occlusion, omit `width_px` and supply one assumed slope. Check `assumed`, `edge`, `tied`, `max_gap`, lid contact and extreme gaze.

For a build with NumPy and the skill's `scripts` directory on its import path, use `from vendor.reconstruction.sections import surface, plane`. Read a fit or candidate JSON and sample `surface(fit, x, v)`, `surface(fit, x, v, rear=True)` or `plane(fit["eyes"][name], x, v)`. Review local nose, lips and orbit depth on the actual mesh.

## Create an editable base from a fit

Inside a trusted [build or patch](local-tools.md) recipe, read a complete head `fit.json` or one section candidate. Include the full crown and chin, a finite width at both ends, and the facial fields. The three-row example above is just a numerical sanity check. The [working cage example](../scripts/study_example.py) includes an original demonstration profile.

```python
def build():
    import json
    from pathlib import Path
    import studio_face
    fit = json.loads(Path(__file__).with_name("fit.json").read_text("utf-8-sig"))
    studio_face.head("Face",fit,eyes=(39,8,24,14,2),mouth=(62,17,.38,17),
                     scale=.001,eye_columns=8,lip_columns=8)
```

Replace the numbers with measurements in the fit's coordinate system. Eyes take positive center x, center v, half width, half height and outer-corner lift. Mouth takes center v, half width, resting half gap and full open center height. `scale` converts to Blender units. `offset` is an XYZ location in Blender units. This symmetric starting cage assumes the character faces -Y. Confirm the centerline, character left (+X) and critical asymmetries against the art.

The cage has quad support rings, small end caps, a FaceUV layer, three true openings and independent Blink.L, Blink.R, Open, Wide, Round and Smile keys. Vary columns to adjust the actual rim count, twice the column count plus eight. Lip columns must be even. Extra support fractions add shaping loops, ending at 1. Tight or overlapping features should be corrected at the measured support layout. Do not densify the whole head to fix one corner. Keep the saved `studio_face` input for reproducibility. Preserve existing rigged topology on other masters.

Inspect the saved cage with `{"face":{"object":"Face","expected_loops":3,"require_motion":true}}`. The [review](review.md) uses declared `studio_rims` or explicit `rims` mapping Eye.L, Eye.R and Mouth to ordered mesh indices from one corner over the upper edge then back along the lower edge. Pairwise separation is measured in local units at five strengths. `blink_tolerance` controls closure. A face without declared rims receives a boundary inventory only unless motion checks were requested. Real eyelid, iris, lash, teeth and inner-mouth assembly is a separate art step. Verify visible exposure and profile depth on the assembled mesh. Keep smile, gaze and vowel motion independently testable.

## Bundled sources

- [ModelGenerator](https://github.com/Cong0707/ModelGenerator/tree/473ca5dd9743d40f6ec7a7d135bde6c120b0adf8/tools) supplies the unmodified face and eye analyzers under its [MIT license](../scripts/vendor/modelgenerator/LICENSE). Character art and assets have separate rights.
- [Blender Anime Reconstruction](https://github.com/cclodty/blender-anime-reconstruction/tree/c4f669bee5eaa0b5641d56f06339e586242f1efb/blender-anime-reconstruction/scripts) supplies the unmodified section solver under its [MIT license](../scripts/vendor/reconstruction/LICENSE).
