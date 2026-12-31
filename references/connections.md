# Hair and garment constraints

See [hair velocity sharing](hair-motion.md) for an independent rate graph. Distance links can stay active without velocity sharing. Give reserved crossings and loose ends their own motion.

Decide the movement groups separately from the surface topology. Let several visible tips follow a shared support until the art needs distinct motion. Keep neighboring upper sections together where useful. Preserve independent tips, loose ribbons and crossing locks. A garment may use an open front sheet, a separate rear sheet or a continuous skirt. Only the continuous skirt should wrap across the last-first seam.

## Read the existing layout

```json
{"dynamics":{"rig":"White Dragon Rig"}}
```

Run [review](review.md) on the saved copy before editing. It reads the rig-owned embedded text, checks referenced bones and unique undirected links, and reports chain, segment and link counts, families, row indices, strengths and rest separations in armature units. Check actual column order against the model. `expect_links` and `expect_chains` verify known counts, and `max_distance` is an optional limit in rest space. A `plans` array inside the check reports the proposed number of additions and replacements without saving.

## Edit a layout

Use a trusted [patch](local-tools.md) on a saved, single-user, local rig. The following example adjusts existing pairs on the unmodified White Dragon Studio 2.6 layout. Treat these values as test inputs only.

```python
import bpy
import studio_links as links

def patch():
    rig = bpy.data.objects["White Dragon Rig"]
    plans = [
        {"kind":"hair","columns":["Cascade","Velvet"],
         "strengths":[.23,.19,.14],"existing":"replace"},
        {"kind":"skirt","columns":["Skirt 01","Skirt 02"],
         "start":4,"strengths":[.82,.76,.64],"existing":"replace"}
    ]
    links.apply(rig, plans)
```

- A plan joins **adjacent columns in the stated order** at corresponding zero-based segment indices. `start` defaults to 0. The number of `strengths` sets the affected row count. Values are dimensionless, per projection pass, greater than 0 and at most 1. Omit rows that should not be joined. Existing rows outside the edited range stay unchanged.
- Default plans add new pairs. An existing pair in either direction is rejected. Explicit `existing:"replace"` requires every requested pair to exist. A duplicate within a batch is rejected. `closed:true` is only for at least three skirt columns. For unequal columns, `ragged:true` skips absent ends where some neighbors still have that row. Pair equal indices only where the corresponding heights make sense. Use separate plans with a limited span when heights differ.
- On White Dragon 2.6, the patch creates a second embedded text, preserves the original text and changes only the rig data pointer. Existing actions still contain the old motion. Reopen the candidate, verify both manifests, then run the project's trusted solver for a fresh preview or separate authorized bake. Compare the same poses and wind, including the sleeve and tail controls. Never treat link stiffness as the [spring damping ratio](spring.md).

## Other rigs

For an armature without the White Dragon runtime, first describe the actual parent-to-child bone names. The [example](../scripts/study_example.py) builds a fully skinned, closed skirt strip network. An open hair arrangement might be:

```python
columns = [dict(label=side,kind="hair",names=[side+"."+str(j) for j in (1,2,3)])
           for side in ("Left","Center","Right")]
edits = [dict(kind="hair",columns=["Left","Center","Right"],strengths=[.18,.09])]
links.apply(rig, edits, columns=columns)
```

A new ordinary layout is saved in the rig's `Studio link layout` text. Use `links.read(rig)` to get it. Subsequent edits omit `columns`. For planning in memory, use `links.connect(links.layout(columns), edits)`.

For a solver using named endpoints, call `corrected = links.project(spec, predicted, goals, iterations=1, fixed=())` during a constraint iteration. Supply a dictionary mapping every listed bone name to its predicted XYZ tip and another mapping to the undeformed animated tip, all in the same space. The returned dictionary contains distance corrections relative to this frame's target separations. Corrections are simultaneous and limited at hubs. Re-project longitudinal lengths, limits and collisions in the host solver, then update velocities and write the resulting poses. An ordinary stored layout by itself does not simulate or install a playback handler. The White Dragon solver consumes its own manifest directly. Avoid applying both passes to the same link.

Inspect the contact surfaces through turning, stepping and recovery. Check whether a connector removes separation at the cost of excessive stiffness or motion spreading into unrelated locks. Preserve the original bake and note exactly which solver and take were tested.
