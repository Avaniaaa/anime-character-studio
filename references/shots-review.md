# Character presentation and review

Use [reversible probes and matched comparisons](acceptance.md) to test protected edits, sample animation, render full turns or prepare anonymous pairs. Include the whole hair length when assessing the rear, with partial close-ups as supplementary evidence.

## Design shots that expose the model

Keep the neutral modeling cameras intact. Create separate delivery cameras on the saved candidate. For each requested shot record the framing, lens or ortho scale, focus, time range, hardest instant, visible success criterion and owner. For a portrait turn, choose the instant when the fringe crosses the far eye. Check whether the eye still reads and whether the hair casts a stable shadow. For a step, watch the sole hold its world position from touchdown through weight transfer.

- **Portrait.** Start at eye height. Set camera distance for the desired facial perspective, then adjust focal length to frame. Keep the ear, jaw and hairline visible for a three-quarter check. Disable depth of field, bloom and motion blur while diagnosing defects.
- **Full figure.** Preserve headpiece, weapon and hem clearance. Use a background value that separates the outer silhouette. A broad key defines cheek planes, fill keeps the far eye readable and a restrained rim can separate similar hair and background values. Check contact shadows under the feet.
- **Moving shot.** Keep scale, screen direction, eyeline, grip hand and pose continuous across cuts. For a turntable, move only the camera or the character and document which. Check the reverse angle for lighting changes and disappearing layers.

## Check the saved revision

Reopen the actual candidate. Match frame, camera, crop and resolution across final color, clay and wireframe. Compare a 360-pixel-wide version of the delivery composition for readability and inspect native-size crops for aliasing, seams and clipping. A vertical reframe tests different framing. Inspect it separately when relevant.

If a cheek looks dented, compare the clay silhouette and wire density, then inspect normals, shadow thresholds and face masks in isolation. Restore the complete look and retest the affected angle and its neighbors. Record the version, time, image region, visible symptom, responsible discipline, protected features and repeatable retest. Keep observations separate from suspected causes.

## Choose the review route

**Native Blender and standalone exports.** Use the checks above locally. A small correction needs only relevant regression checks. For a final showcase, seek independent critique when available and consistent with the brief. Honor any explicit review requirement. Give uninvolved reviewers the agreed constraints, permitted references and clean current evidence. Separate shape and fit, lighting and surface response, and motion and sound when staffing allows. Withhold production commentary and earlier verdicts. Label self-review, name coverage gaps and leave any required independent decision pending if unavailable.

**Astra web and film.** The automated gate requires a trusted scene implementing `window.astra` capture and camera interfaces. A Blender file alone cannot enter it. For a new formal Astra scene, run `.\astra.cmd init --scene iris-turn` once from `E:\Codex\Astra3D`, substituting an unused scene slug. For existing scenes inspect `team status` first. Enroll an older scene only when requested.

1. In `astra-3d-studio\work\<scene>`, preserve the generated nine-column `SHOTLIST.md` header and outer pipes exactly. Write shot content in English. Use unique IDs such as `S01`, ordered non-overlapping seconds and `start <= sample < end`. Implement the cameras and action in scene code. Run `.\astra.cmd team plan --scene iris-turn` after completing the table. A successful plan activates the gate. If the command only created a missing table, fill it and repeat.
2. Review `TEAM.md` and task files. Keep one integrator for shared files. Finish project records before sampling. Run `.\astra.cmd team proof --scene iris-turn --width 1600 --height 900 --fps 24` using the intended settings. Freeze project contents except root `QA.md`. Put later specialist notes under a separate `proof/<scene>-review-<revision>/` outside the project and blind package.
3. Give a fresh, uninvolved reviewer only the current `blind\<ticket>\ticket.json` and each shot's final, clay, wire and phone images. Keep source, comparisons, history and specialist reports private. The local blind review page can export the verdict. Import the reviewer's unmodified file with `.\astra.cmd team review --scene iris-turn --file "$HOME\Downloads\review.json"`. Never self-sign.
4. For `fixes`, read `REWORK.md` and run `.\astra.cmd team rework --scene iris-turn` before editing. Repair, integrate and run `.\astra.cmd team recheck --scene iris-turn`. Inspect the comparison privately and send the new ticket to a fresh reviewer. Changed cameras or shots require a new plan. Edits after approval require a new proof and review.
5. Confirm the exact revision with `.\astra.cmd team status --scene iris-turn`. Only export an enrolled movie or package after approval. Always specify `--scene`. Keep external services off unless authorized.

## Verify delivery

Play the actual export at delivery speed. Inspect contacts, cuts, recovery and loop seams, listen to any soundtrack and check duration, frame count, frame rate and dimensions. For interactive delivery, test the intended controls and device. Report sampled views, playback, audio and independent findings separately. Revisit any visible failure in the affected range and adjacent shots.
