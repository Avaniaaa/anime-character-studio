# UVs and flat color transfer

Trace each material to its image, coordinate source and color space. Keep painted coordinates and sharp seams on the editable master. Decide which objects really share one image before packing them on a derived copy. A second coat of coincident triangles may be a shader effect. Opposite-facing lining may need a separate map and identical deformation. Keep those UV sets separate when intentional.

## Create an additional atlas

Use this inside a trusted [build or patch](local-tools.md) recipe. `atlas` uses native Blender UV tools on temporary copies, including object scale, and transfers only the new per-corner UV layer after checking face order. The original layer names, coordinates and active and render choices remain in place if present. When a mesh had no UV, its first new layer can change implicit texture coordinates. Inspect material output on that candidate.

```python
import bpy
import studio_uv as uv

def patch():
    meshes = [bpy.data.objects[n] for n in ("Cage", "Fork", "Hem")]
    uv.atlas(meshes, "LayoutB", mode={"Cage":"copy", "Fork":"copy", "Hem":"seams"},
             source={"Cage":"FaceUV","Fork":"HairUV"}, size=1024, margin_px=10)
    im = uv.bake_colors(meshes,"LayoutB","Pigment","Study B",size=1024,padding=4)
    mat = uv.material(im, "LayoutB", "Base B", unlit=True)
    for obj in meshes:
        obj.data.materials[0] = mat
```

The last assignment is specific to the example. For a real asset preserve unrelated slots and existing shaders. Connect a named UV Map and an image input on a local material copy where authorized. `material` makes a fresh basic material with explicit UV routing. Configure alpha, masks and final lighting separately.

- Pass distinct local single-user meshes in Object Mode. Use one unique layer name. An existing layer with that name, linked mesh or changed loop order stops the recipe. Test in a disposable background scene. Use tile 1001 for this packing route.
- `mode` can be one value or an object-to-mode dictionary. `auto` copies the active or selected map, otherwise unwraps marked seams and uses smart projection on unmarked objects. `copy` retains the original charts as input to a new pack. `seams` unwraps on explicit seams. `smart` is a fallback for props. For heads and hair prefer authored UVs or mark seams first. Avoid projection through the face or across an important motif. The native packer uses a requested pixel margin divided by image size. `equalize=True` averages scale. Rotation defaults off to protect direction. Verify actual padding at the final size.
- `bake_colors` transfers one named linear RGB plus alpha attribute per mesh, POINT or CORNER. It samples the stored base triangulation, encodes RGB into a packed 8-bit sRGB image, keeps straight alpha and dilates nearby empty texels. Keep padding below half the planned gap. It rejects detected overlaps, off-tile charts and values outside 0–1. Use Cycles baking on a copy for procedural node graphs, normals, HDR or the evaluated modifier surface. A packed attribute transfer does not bake a finished toon shader.
- The original `HairUV` has a root-to-tip coordinate. Use the POINT attribute `hair_flow` for dye stops from 0 to 1, independently of atlas placement. After packing, raw atlas V is no longer a global longitudinal parameter.

## Verify

```json
{"uv":{"objects":["Cage","Fork","Hem"],"layer":"Atlas","size":1024,"max_overlap":0}}
```

The [review command](review.md) lists all layers, the render layer, texture nodes, upstream coordinate hints, signed UV areas, out-of-tile corners, degenerate triangles and texel coverage. Use `{"uv":{"inventory":true}}` for layer and material discovery without rasterizing every object into one image. Trace grouped nodes, mapping transforms, visibility and downstream uses in Blender. An image node may be unused in the final material.

The sampled PNG marks covered pixels teal and multiply covered pixels red. Overlap is relative to covered pixel centers. The estimator uses a half-open edge rule and 1/256-texel coordinates. Tiny triangles may miss all centers. `max_unsampled` optionally limits their count per mesh. `max_overlap` is optional because mirrors and intentional duplicate passes can overlap. Use `allow_outside` for intentional tiled coordinates in an inventory. The sampled chart covers only the unit tile. Inspect small details, seams, both sides, color transfer and mipmaps in the actual target renderer.
