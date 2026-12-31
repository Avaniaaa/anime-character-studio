# Rigging, animation and runtime verification

Use [expression scope checks](review.md) on both shape keys and their controls. For secondary motion use [chain links](connections.md) to separate longitudinal response, root coupling, free tips and open or wrapped garment panels. Retain unweighted helper bones used by constraints, pose controls and motion transfer.

For secondary motion use [spring timing](spring.md). Compare signed motion of evaluated surface points in a stable support frame with [trajectory probes](acceptance.md). Keep the baked baseline until contact, equilibrium and visual timing are checked.

## Establish a bind reference

Use the approved neutral mesh or the user's existing rig for animation-only work. Record units, forward and up axes, rest matrices, bone hierarchy, face controls, active constraints, modifier order and action ranges. Save an editable master. On meshes with shape keys, transferred weights or vertex caches, compare vertex counts and ordered face indices with the bind reference before applying data by index. Rebuild the mapping if topology changed. Keep export baking, decimation and triangulation on a derivative. When a bake or engine depends on specific diagonals, freeze the triangulation on that derivative and verify the exported index buffer after any shape edit.

## Bind and stress-test

1. Check existing pivots against the actual shoulders, elbows, wrists, hips, knees, ankles, eyes and jaw. Reuse a sound rig. For a new Blender rig, fit the control system to the character's asymmetry and separate animation controls from deform bones. Check pole targets and limb twist near extension.
2. Transfer initial weights to close-fitting garments. Give suspended panels, sleeves, tails and locks their own chains where they move independently. Attach lining and trim to the correct panel. Keep horns and rigid ornaments stable. Check both sides of each split seam during a bend. Match opposing weight gradients before considering a mesh edit.
3. Inspect deform groups for missing weights, distant influences and leakage across limbs. Limit influences to the target budget when required, then normalize and recheck the silhouette. Test arm elevation, elbow flexion, high step, crouch, torso twist and the hardest requested pose. Measure seam separation in world units against the resting gap. For a held prop, track the grip relative to the hand and the far tip through transitions.

## Test the face in combinations

Fix the head and camera. Aim at an off-center target, sweep each blink through quarter steps, hold closed, reopen and compare pupil positions relative to the eye corners. Combine with a smile and head turn. Look for exposed sclera, floating lashes, drifting catchlights and temples pulled inward. If the eyes look flat, hide painted details and inspect eyelid depth from below.

Test closed lips, a wide vowel and a rounded vowel, including intermediate shapes. Separate jaw rotation, lip seal, corner motion and tongue placement. Keep upper teeth with the skull and lower teeth with the jaw. Check inside the mouth and at profile for exposed cavities, a painted second lip line or chin collapse. Verify the actual shape key names and ranges expected by the target.

## Animate from contact outward

- Mark events in seconds, including support changes, weight transfer, hand contact and recovery. Separate camera motion from body turns. Resolve contradictory views of reference footage into one spatial performance. Start with pelvis and feet, then spine, hands, gaze and expression.
- For an in-place runtime cycle, advance phase by measured ground travel divided by the distance of one complete stride. Choose a single source for world displacement. Measure foot drift during planted intervals and blend foot IK at contact and release. Test starts, stops and interrupted turns. Compare loop pose and velocity at the wrap and omit duplicate end frames in playback.
- Drive primary motion at the roots. Stagger reversals along strand length and let the ends settle. Anchor skirts at the waist, accommodate lifted legs and leave the hem free to trail. Evaluate simulations sequentially with preroll. When switching from baked motion to springs, transfer pose and velocity, release old morph weights and avoid applying both drivers to the same motion.
- For a problem visible only in motion, repeat the same relative view with the neutral mesh. If the issue clears, inspect drivers, interpolation, weights and evaluation order. Check the preceding and following frames and sample between keys where a fast prop or fold crosses the body.

## Round-trip a demanding excerpt

Export a short combination such as blink, raised arm and skirt turn before committing to a full bake. With an existing Maya or AdvancedSkeleton rig, sample evaluated deform transforms on an isolated copy. Verify unit conversion, parent spaces, IK/FK continuity and finger reset on clip changes. Preserve the source constraints.

Reopen the export in a clean scene and test the requested runtime separately when available. Check scale, root trajectory, joint orientation, morph mapping, materials, attachment positions, loop boundaries and compression error at the fingertips or prop tip. Compare an unsimplified import if drift appears. Play the finished clip at speed, then inspect suspect intervals slowly. Report the exact exported file, tested reader, frame ranges, largest measured deviations and any features confined to the authoring scene.
