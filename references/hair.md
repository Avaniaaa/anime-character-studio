# Closed forked locks and open ribbons

If local predicted controls are available, [convert cards and mark true shared rows](hair-motion.md) before building the solid cage. Keep the original indices for review.

Use a fork when a broad lock actually divides. For two locks crossing in projection, call `ribbon` twice and separate them in depth. Preserve clearance for the neck, collar and neighboring locks. Check the rear view, both oblique views and the full tips before adding more rows.

For solid long hair start with `hair.solid(spec, thickness=.24, edge=.22)` and the same row/branch format below. Use a few primary masses with changing sections before adding small tips. Avoid stacking full-width shells just to draw a split. Keep a thin underlying volume where opening the outer locks would expose a hole. Use open ribbons for actual thin sheets.

Mark inferred splits and preserve independent curls. Before shading, check horizontal sections, try a reversible tip edit and inspect the whole rear length in motion for gaps or shoulder contact.

## Solid sections

See [the closed sample](../scripts/study_example.py). The generator builds a front surface, a back surface and one continuous perimeter wall. The split row is shared. The thickness argument is a full center thickness divided by each row width. The edge fraction sets the residual wall thickness on the sides. A stem or branch may supply its own `depths` list of positive absolute full thicknesses, one per row. Width asymmetry, ridge and twist still apply. Use finite narrow ends and add rows near sharp turns.

The saved recipe includes the solid settings. Front, back and perimeter get three separated HairUV charts. `hair_flow` runs 0 at the root, reaches a shared value at the split, then 1 at each tip. `hair_t` remains local to each branch. [Pack selected objects](atlas.md) before sharing a texture. A solid cage can still fold or intersect, especially in extreme bends.

## Section and visibility tests

```json
{"hair":{"objects":["Rear"],"reference_object":"Head","angles":[0,45,-45],
         "samples":49,"columns":513,"require_closed":true,"check_self":true}}
```

Use [review](review.md) in Blender world space with Z up and +Y at the rear. Select base hair meshes only, excluding effect shells, ornaments and duplicated lining. Use the basis by default. `evaluated:true` samples the current pose and viewport modifier stack, including any additional shells. Run separate reviews for animated states. A head reference supplies face width and the chin plane. Alternatively set `reference_width`, `top` and `bottom` in scene units. Without a reference the selected meshes supply the bounds. Use a common range and width when comparing revisions.

The SVG shows four cuts at about 3%, 30%, 53% and 82% downward. Hover a section for its object name. The numerical pass samples a fractional `range` (default approximately 5% to 85%). `min_span` and `threshold` are fractions of reference width, both defaulting to 0.005. The first omits very small projected cuts. The second measures overlapping interior depth between distinct closed contours. `layered` counts projected layering, `overlap` counts interior penetration above the threshold and `deep` uses 5%. Divide frontmost hits by section hits for an occlusion hint. This denominator can include multiple contours of one object. Check obliques before removing hidden support.

Rays without a closed contour do not enter the ratio. A null ratio gives no evidence of separation. Open sheets, tiny features, seams with duplicated indices and self-folds need visual review. `require_closed` checks edge incidence and rejects open or unavailable sampled cuts. `check_self` queries nonadjacent triangles within each mesh. Choose `max_overlap` only for a project-specific limit. These are diagnostics, not universal quality scores. Use [motion links](connections.md) where the intended shape must move together.

## Build an open fork

Save this as `locks.py` in the project and run `python studio.py build --script locks.py --out locks.blend` from the scripts directory with paths adjusted for your project. The recipe also works inside a patch if the object name is unused.

```python
import studio_hair as hair

def build():
    rear = hair.ribbon({
        "name": "Rear", "offset": [0, .03, 0],
        "rows": [[0, 0, .50, .044, .040, .012],
                 [.008, .012, .42, .078, .070, .020, 5],
                 [0, .020, .34, .080, .075, .019, 3]],
        "branches": [
            {"name": "Tip.L", "columns": 4,
             "rows": [[-.046, .024, .27, .042, .034, .013, 7],
                      [-.075, .016, .18, .029, .033, .012, 16],
                      [-.070, .008, .11, .015, .014, .007, 25],
                      [-.040, .004, .06, .002, .002, .001, 28]]},
            {"name": "Tip.R", "columns": 4,
             "rows": [[.044, .016, .27, .029, .032, .013, -8],
                      [.061, .006, .20, .024, .021, .009, -13],
                      [.043, 0, .12, .002, .002, .001, -16]]}
        ]})
    rear.modifiers.new("Smooth preview", "SUBSURF").levels = 2
```

- Each row is `[x, y, z, left, right, ridge, twist_degrees]` in local Blender units. The angle is optional. Give both edges positive distances from the guide. The central rise tapers to zero at the edges. The width axis defaults to +X and follows the guide. Roll is absolute relative to this transported frame. On a downward guide the positive ridge faces +Y. Set `axis` to a different initial width direction for a sideways lock.
- Use `offset` to place the entire lock. Vary Y per row to pass under or over other locks. Omit `branches` for a separate unbranched ribbon. Pass existing Blender objects via `collection=` and `material=` if needed.
- Provide at least two stem rows. The last is the split. List tips in order from negative to positive width. Each takes a contiguous range of the split row's edges. Begin tip rows **below** the split in the same local space. Each tip has at least two quad columns, default four. Choose even counts for a center vertex. Stem columns equal the sum across tips. One split row can feed two or more tips.
- A JSON object loaded with `json.loads(...)` works as the same input. Read the original recipe with `json.loads(rear["hair_recipe"])`. This snapshot preserves guides. After manual edits keep the Blender master authoritative. Regenerate into a new object only.

## Check a local edit

Append this function to the same recipe. Run `python studio.py patch locks.blend --script locks.py --out bent.blend`. Set the new key to zero to restore the base.

```python
def patch():
    import bpy
    key = hair.bend_key(bpy.data.objects["Rear"], "Tip.L", (-.012, .006, 0))
    key.value = 1.0
```

The key starts at zero and displaces the selected tip by the local vector times squared guide progress. Use `Stem` only for an unbranched strip. The shared row stays in the `Stem` vertex group. Each new row belongs to exactly one tip group. Avoid bone names that collide with these selection groups. `hair_t` stores local normalized guide distance on points. `hair_region` is a face integer with stem 1 and tips 2, 3, … in recipe order, including their first faces at the split. Compare regions per object. `HairUV` spans the stem columns and uses row index along the length. Shorter branches end earlier in V.

These are open quad sheets with finite tips. Inspect their intended boundary edges, folded faces and intersections. Add support rows near sharp turns. Check the control mesh and evaluated result separately. Subdivision may soften the fork or move nearby surface points. This helper supplies no collision solving, skinning or synchronized regeneration.

Design references for continuous splits and editable sections include [Tressform](https://github.com/Lynays/tressform) and [HairMesh](https://github.com/riel-gab/hairmesh). This independent Blender implementation requires neither package.
