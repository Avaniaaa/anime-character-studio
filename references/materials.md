# Materials and anime shading

Use the [UV atlas tools](atlas.md) to plan maps and sample actual coverage. Inspect the active image inputs on the character. Iris color may come from an atlas labeled for hair or body. Check whether two coplanar surfaces are intentional effect passes or opposite-wound lining before merging or baking.

## Establish a comparison

Use the approved art for color. Sample midtones, shadows and highlights separately inside each region. Record the Blender render engine, display transform, exposure, world, key direction and camera. Render one close crop and the intended viewing distance. If every surface shifts together, check color management and lighting before repainting. Compare a flat base-color pass with the lit result to isolate the cause.

## Protect texture detail

1. Trace the active material output through node groups to each image, UV map and channel. Check other objects using the material before editing it. For conventional PNG textures, use sRGB for painted color and Non-Color for masks, roughness and normal data. Respect the source encoding for custom maps.
2. Inspect each used UV layer on the evaluated mesh with an oriented, numbered checker. Look for collapsed triangles, unintended overlap, mirrored lettering, uneven texel density and seam stretch. Inspect the interior of projected triangles where the source crosses an eye, hair gap or background. Even correct corner samples can enclose the wrong color.
3. Preserve painted coordinates. For lace, embroidery or horn bands that need independent resolution, unwrap a continuous strip on a second layer. In Blender, route a named UV Map node to its texture. Verify which channel becomes `TEXCOORD_1` after glTF export. Give trim masks priority where they replace old skin or cloth regions. Inspect each channel alone and repair related roughness, normal and occlusion maps when removing a painted artifact.
4. Extend edge colors into atlas padding, generate mipmaps and check thin details on light and dark backgrounds. Match straight or premultiplied alpha to the compositor. Recheck ambient occlusion after moving bangs, collars or jewelry. A shadow remaining at the old position can mimic a second seam.

## Build the look in layers

- **Light bands.** In Blender, prototype a controllable two-tone ramp with separate shadow hue, softness and highlight masks. Use a shading path supported by the chosen renderer. A custom game shader can drive the ramp from the normalized normal and light dot product. Smooth the boundary over at least the local pixel footprint using screen derivatives where available. Attenuate directional highlights under cover. Keep a little sky fill and ground bounce in shadow.
- **Face.** Share a skin palette across head, neck and hands. Keep makeup separate where practical. Check for baked blush or catchlights before adding another layer. Anchor chin and fringe masks to the head or skin UVs. Protect iris and lash detail. Tilt the head and watch for a stationary neck stripe or a duplicate mouth line.
- **Hair.** Shape highlights along individual locks. Break the band at overlaps, suppress it in cavities and preserve tone in pale hair. If the art calls for visible lashes through bangs, first check the actual gaps. For an optional shader effect, project the view ray into a head-local eye region, limit the reveal to selected front locks and fade it out toward profile. Check both eyes during a blink and from behind.
- **Fabric.** Trace the lining, fold, seam and exposed reverse of each panel. Where fabric and body share one surface, keep opaque depth and blend shaded lining with fiber color using a painted mask. Reduce the visible lining at grazing angles. Anchor zones to UVs or rest attributes so the pattern survives knee bends. With a separate underlayer, test actual transparency on outer panels. Inspect overlapping folds from both sides during a turn. If sorting pops, examine depth writes, backfaces and draw order before changing opacity.
- **Ink.** Use silhouette, depth and deliberate material boundaries to place lines. Suppress false neck outlines while preserving the chin and collar. Scale line width and weave detail by projected size. Check slow motion at delivery resolution for crawling lashes, disappearing strands and moire.

## Verify the handoff

Repeat the same pose under key light and shade, then check backlight if relevant. Restore the full costume and inspect the weakest angle. For a game asset, load the export in the target renderer. Document each texture's purpose, UV layer, channel packing, alpha mode, color encoding and any shader logic that must be rebuilt. Deliver the editable Blender material and requested textures with relative or packed dependencies. Label any target preview that still uses a substitute shader.
