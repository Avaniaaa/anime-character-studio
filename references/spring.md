# Hair rebound and tip measurement

For moving FK targets see [film and runtime profiles](hair-motion.md). The angular frequency in that film model, the effective Hz here and the dimensionless game pose share have separate meanings.

See [chain connections](connections.md) for transverse coupling. Choose the layout before calibrating final trajectories. A rigid body's damping field is not the free oscillator's damping ratio.

Use this after the static shape and attachments are accepted. The read-only commands print JSON. They neither open Blender nor bake a rig. Set `$studio` as in [local tools](local-tools.md).

## Estimate one segment

Specify the reverse amplitude as a fraction and the time from release in whole delivery frames. Use the actual scene FPS, FPS base, quality and held rig multipliers.

```powershell
python -B $studio spring solve --ratio .25 --frames 6 --fps 30 --fps-base 1 --quality final --spring 1 --drag 1
python -B $studio spring solve --ratio .30 --frames 2 --fps 30 --quality preview --peak sampled
```

The first example gives an ideal 2.733 Hz and damping ratio 0.404. White Dragon Studio 2.6 backward Euler gives about 2.811 Hz and 0.342. Both assume a fixed equilibrium, zero release velocity and a free scalar spring. A turn stop usually leaves velocity in the hair.

- Rate is `fps / fps_base`. Preview and Sketch request 60 Hz with two constraint iterations, Standard 90 with three, Final 120 with four. Actual Hz is rate times `max(1, ceil((requested_hz - .0001) / rate))`. At 24 fps the three bake rates are 72, 96 and 120 Hz. Recompute for the delivery bake.
- For N substeps to the target, default `stationary` requires zero velocity at N. Samples N−1 and N tie. The nonnegative damping limit is `cos(pi/N)^N` for N > 2. With `sampled`, N need only be the lowest sampled position. The limit becomes `cos(pi/(N+1))^(N+1)` for N > 1, with N and N+1 tied at that limit. The second example has N = 4 and allows 30% under the sampled definition. These are substep limits. A camera can miss a trough between frames.
- Check `status` and `candidate` before using a result. A null candidate means the definition or timing must change. With zero rebound there is no reverse peak to time. Specify a settling window instead.

## Map back to a copy

Read the evaluated rig's `Spring` and `Drag` for the held interval. The command divides effective frequency and damping ratio by those multipliers to produce `candidate.segment`. Do not overwrite global settings to tune a single lock. Family motion and FK `Spring mix` affect the final pose separately.

In an independent working copy, inspect the selected FK control and the rig's embedded JSON in Blender. This snippet reads the original segment.

```python
import bpy, json
rig = bpy.data.objects["White Dragon Rig"]
fk = bpy.context.active_pose_bone
assert bpy.context.active_object == rig and fk and "WD chain" in fk
key = rig.data.get("White Dragon dynamics", "White Dragon | Dynamics.json")
spec = json.loads(bpy.data.texts[key].as_string())
chain, = (c for c in spec["chains"] if c["label"] == fk["WD chain"])
i = fk["WD segment"] - 1
assert chain["names"][i] == "SIM-" + fk.name[3:]
print(chain["label"], i, {k: chain["params"][k][i] for k in ("frequency", "damping")})
```

For an authorized trial, save one unedited `solve` result as UTF-8 `estimate.json` beside a trusted patch script. For the stock White Dragon Studio 2.6 rig, the third Crest joint is `SIM-Crest.03`, **zero-based index 2**. Verify the label, index, intended bake quality and held settings first. Use a fresh output through [studio patch](local-tools.md#build-or-revise).

```python
def patch():
    import bpy, json, spring
    from pathlib import Path
    path = Path(__file__).with_name("estimate.json")
    estimate = json.loads(path.read_text(encoding="utf-8-sig"))
    spring.apply_segment(bpy.data.objects["White Dragon Rig"], "Crest", 2, estimate)
```

This background helper checks the current scene rate, rig multipliers and estimate. It points the local single-user armature at a new embedded manifest with one frequency and damping pair changed. Both texts get fake users for persistence. Reopen and compare the two manifests and actions. Existing baked motion stays unchanged. Restart preview or request a separate bake to assess movement. Keep the original file for rollback. Preserve the root-to-tip profile and side differences unless deliberately testing them.

## Check a delivered trajectory

The [motion probe](acceptance.md) can sample an evaluated mesh vertex relative to a head bone in a baked scene.

Record the evaluated tip in a stable head or support frame, projected onto a fixed signed axis. Use a separate held pose under the same sustained load to get equilibrium. Export increasing frames to UTF-8 CSV with columns `frame,tip`. Set tolerance from measurement noise in the same units. Trim to one free decay after the last input.

```powershell
python -B $studio spring measure .\crest.csv --fps 30 --equilibrium 55 --tolerance .1
```

Use `--release` only for a known initial extremum at rest. The tool takes the largest excursion on each alternating side outside the noise band, excludes clipped endpoints, and reports the first complete opposing pair. The ratio is the second absolute offset divided by the first. Interval bounds reflect sampled peak ties. A flat, truncated or one-sided trace can yield `no_reliable_pair`. The final in-band run describes only the observed clip. Inspect sparse, noisy, drifting or repeatedly driven traces before interpretation.

Compare baseline and candidate with identical motion, preroll, sampling and camera. Inspect turn stops, head dips and steady wind for maximum offset, recovery, gaps, clipping and eye coverage. A frequency change also changes static deflection under load. Links, inertia, contacts, limits, blends and moving targets can change the result. Accept against the actual sequential bake and visible motion.
