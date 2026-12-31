# Acceptance and reversible edits

For a saved character, use [review](review.md) for regional shape-key rules, controller side effects, clipping diagnostics, UV coverage and layout links. Use the probes below for single reversible edits and trajectories.

Use the launcher in [local tools](local-tools.md) and new output folders. Choose checks for the requested use. Keep master files, approval records and previous comparisons intact. State exactly what was inspected.

## Look from the intended angles

Match the approved three views. Add obliques, pitch and a full-length rear view where relevant. Use identical framing, lighting, world, exposure, pose, environment and budget. Inspect face and neck under the hair and expressions between poses. Include shoulder contacts and the entire sweep of long hair.

```powershell
$opts = @('--orbit','8','--frames','1','7','10','--size','640','--samples','8','--passes','color','parts')
python -B -X utf8 $studio views .\first.blend --out .\first-views @opts
$box = (Get-Content .\first-views\views.json -Raw | ConvertFrom-Json).box
python -B -X utf8 $studio views .\second.blend --out .\second-views --box @box @opts
```

- Replace the orbit with `--views front plus30 minus30 plus45 minus45 plus70 minus70 plus90 minus90 rearL rearR back low high` for targeted angles. Replace the frames with `--frame 1` for a single pose. Check for clipping on every frame. If necessary define a shared larger `--box X Y Z SPAN` and recapture both.
- Repeat `--hide NAME` for objects or collections to uncover a face or isolate overlaps. Use the same selection in both captures.
- Use `clay` to inspect volume. The `parts` diagnostic distinguishes objects and the face attribute `hair_region` on generated [ribbons](hair.md). Colors are diagnostic and can change between revisions. Compare the same visual regions even on different topologies. Look at where locks disappear, separate and rejoin. Check occlusion of costume details under the actual material.
- Orbit frames sample viewing direction. Test actual movement on a separately animated or baked copy, including the transitions between inspected frames. Check contacts, gaps, silhouette jumps, facial drift and recovery. Visual review and editable geometry both matter.

## Try a local edit

Set real object names in a UTF-8 plan. Each test temporarily varies one shape key, numeric object property or local location, then restores it. Watch evaluated meshes in the active view layer with stable vertex order. Choose a meaningful tolerance in world-space Blender units.

```json
{"frame":1,"tolerance":0.000001,"edits":[
  {"object":"Rear","key":"Bend.Tip.L","value":1,"change":["Rear"],"protect":["Crossing","Fan"]},
  {"object":"Fan","move":[0.003,0,0],"change":["Fan"],"protect":["Rear"]}
]}
```

```powershell
python -B -X utf8 $studio probe .\candidate.blend --plan .\edits.json --out .\edit-check
```

For an expression, substitute an entry such as `{"object":"Face","property":"Open","value":1,"change":["Mouth"],"protect":["Rear"]}`. Inspect `probe.json` for displacement on every expected mesh, protected mesh and restored state. The helper runs without saving. It cannot detect unwanted edits elsewhere inside a changing mesh, material changes or broken animation channels. Check shared seams, unselected branches, action curves, exports and saved controls separately. Where maintenance matters, ask a fresh operator to make one real bounded change on a copy, reopen it and verify protected features and motion.

## Measure movement

```powershell
python -B -X utf8 $studio probe .\baked.blend --track Rear --vertex 44 --axis 1 0 0 --range 1 60 --relative-to Rig --bone Head --out .\motion-check
```

Use a stable evaluated vertex and signed axis in the selected reference space. Omit the bone for object space or both reference options for world space. The recorded vertex count alone cannot prove vertex identity. Read `trace.csv` with [spring measure](spring.md), using the effective scene rate (fps divided by fps_base) and a separately established equilibrium in the same coordinates.

## Compare without disclosing the method

```powershell
python -B -X utf8 $studio blind .\first-views .\second-views --out .\comparison
```

The launcher checks image hashes, matching recorded camera matrices, frame rates, frames, passes and capture settings. It removes PNG text, time and EXIF chunks from public copies. Verify lighting, subject registration, color management, budgets, reference provenance and visible identifying marks yourself. Check exposure before rendering a full set. For unlit geometry use clay and parts.

Use a new review context with no production history. Give the reviewer only the `review` folder, the agreed references, criteria and [blind review instructions](blind-review.md). Do not forward the full discussion or earlier verdicts. Keep `key.json`, source manifests and generation logs outside the packet. Check for prior knowledge of the candidates or preferences. If isolation is unavailable, label the comparison accordingly.

Record each verdict and rationale before revealing the mapping. A `same_image_files: true` result indicates matching anonymized PNG files across the full set. Check individual pairs too. Preserve ties and insufficient evidence. A verdict concerns the supplied views only. Confirm transfer to another character separately.
