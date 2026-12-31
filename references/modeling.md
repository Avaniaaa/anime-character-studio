# Match the character from several angles

## Fix the reference set

Anchor the design to one approved image for identity and expression. Identify the view that controls each disputed feature. For example, use a profile for nose projection and a close-up for the shape of a hair clip. Record the file, crop, orientation, source frame if relevant, and what remains uncertain. Keep a neutral construction face and a separate expression matching the art. Distinguish the character's left from screen left.

- Align crown, pupils, chin, shoulders, pelvis, knees and soles on a common scale. Account for head tilt, gaze, foreshortening and footwear before changing proportions. Use orthographic cameras for construction. For a perspective painting, also reproduce its camera for the final likeness check.
- When references are missing, infer the smallest plausible structure compatible with the known views. If additional reference generation is in scope, keep the same design, palette, expression and camera height. Mark generated sides and backs as hypotheses. One coherent mesh must explain the turn.
- For a complex character, prepare a small indexed working sheet of the head, hair, body, clothing layers and accessories as needed. Show the hidden side of a join with a section or isolated view. Build a formal illustrated manual only when requested. Keep each plate tied to a replaceable source file.

## Select a starting point

Inspect the user's model and licensed local bases first. Compare skull proportions, expression loops, rest pose, joints and scale. Evaluate head, body and rig separately. Retain a clean source. If a base has the wrong structure, build that part explicitly.

For an authorized Tripo or other generated starting mesh, separate parts according to the actual design. Useful inputs include a bare head without hair, a hair shell with both sides, a clothed body and an isolated prop. Align common landmarks. Draw inner rear locks behind the face opening. Check for extra faces, floating labels, painted eyes inside sockets, fused fingers and a missing collar interior. Fit the parts by transforms before reshaping them. Resolve visible seams physically where the motion requires continuity. Keep hair, removable clothing and rigid props separate.

## Shape the head first

For calibrated art use [face measurement and section fitting](face.md). Review locks in the final hair-on view as well as the unobstructed face. Preserve uncertain measurements as missing. Evaluate major errors per angle, including the worst one, before selecting a fit.

1. Draw horizontal sections through the crown, brow, eyelids, cheekbone, nose base, lips, jaw turn and chin. Derive half-widths from the front and front-to-back depth from profiles. Place the center of each section independently. Compare the jaw halfway between ear and chin before moving the chin point.
2. Build continuous loops around eyes and mouth. Shape the orbital rim, lid thickness and eyeball curvature. Place the lower lid and inner corner relative to the actual globe. Check the brow peak, both corners, highest upper lid and lowest lower lid against the drawing. Match the visible iris fraction and gaze after restoring the lashes.
3. Check the bare head in clay from both profiles and below. Follow forehead to nose, lip recess and chin. At three-quarter view check the far eye, near cheek and bridge. A flat socket can read convincingly in front view. Turn the camera past the cheek and watch the overlap change.
4. Restore the hairstyle and color. Compare exposed skin width with the bare face. If only the dressed face looks thin, adjust framing locks first. After reshaping, reproject attached brows, lashes and face markings as necessary. Check that all preserved expressions still close correctly.

## Choose the structure for each lock

Sketch the large flows, turns and garment gaps. Decide which edge is a true split, a crossing in depth or an internal detail. Use [solid forks and ribbons](hair.md) for shared upstream geometry. A silhouette can match while the interior locks occupy the same volume. Check section plots, side coverage and exposed backing during a tip bend. Save paths and branch IDs for rigging.

Map the parting, cap, fringe, cheek locks, side masses and rear fall. Trace both edges of each dominant lock, noting its root, bend, overlap and visible tip. Start with a few broad sections. Vary width, thickness and roll independently along each guide. Preserve negative spaces near the temples and ears. Inspect a top view to find buried roots and sudden twists.

Use editable curves with a shaped bevel or swept mesh sections. Keep the taper finite at the last ring and close the tip deliberately. Establish the outer silhouette and underlayers before adding flyaways. Pass a side light across the fringe to reveal faceting. Recheck the eye line, rear volume, hairline and neck clearance with all locks visible. Attach horns and ornaments to stable roots so hair motion can pass beneath them.

## Construct the body and clothing

Block the rib cage, pelvis, joint centers, palm volumes and foot contacts. Check reach, hand scale, elbow clearance and the support of each heel before adding cuffs. Keep topology available for bending.

Follow each garment edge to a fastening, seam or free end. Prototype one representative cross-section from inner layer to trim. For a split skirt, use open panel rows with independent left and right edges. For a cuff, use a closed ring around the arm with open ends. Add thickness toward the available clearance. Trace the reverse fabric and hem through folds. Keep bands on the actual cloth surface. Inspect both sides of the character and inspect under the layered hem for missing surfaces.

For wings, tails and straps, locate the load-bearing attachment and inspect it from behind. Test a folded and extended pose when motion is in scope. Keep accessories aligned with their supports through the turn.

## Diagnose a mismatch

Lock the frame and camera box across revisions. Use [reference alignment](local-tools.md#compare-a-contour) on a clean view. Choose fixed anchors outside the edited feature. Trace the contour on the approved art and keep at least one angle out of the fit.

| Observation | Next discriminating check |
|---|---|
| Front matches, profile looks flat | Compare section centers and depth with hair hidden. Check facial foreshortening at an intermediate angle. |
| A mark near the mouth survives several expressions | Compare flat base color, clay and material slots. Isolate lip, mouth interior and face geometry for overlap. |
| Dark line persists under the old fringe | Disable baked occlusion, shadow masks and contact geometry separately. Restore each layer before retesting. |
| A change helps one profile and harms the other | Verify mirroring, head yaw, asymmetric ornaments and camera registration. Inspect a top section. |
| A gap appears only while bending | Check opposing weights, modifier order and garment clearance at the preceding frame. |

For unfamiliar failures, consult an applicable modeling reference or public tutorial within the user's research constraints. Test the principle on one local section. If a change fails, check the loaded version, camera and cause before repeating it. Restore the full composition and compare at the intended size.
