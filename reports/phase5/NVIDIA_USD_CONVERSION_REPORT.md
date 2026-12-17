# NVIDIA USD conversion report

What conversion between NVIDIA's formats and the viewer's GLB format involves, what was actually
executed, and what a conversion loses.

## Format support

| Format | Role | Handled by | Status |
| --- | --- | --- | --- |
| USD / USDA / USDC | NVIDIA's authoring format for SimReady and USDCraft | OpenUSD (pxr) or a USD-capable glTF exporter | documented, not executed |
| USDZ | Packaged USD; NuRec ships reconstructed scenes in it | OpenUSD, then a glTF exporter | documented, not executed |
| OBJ | Mesh exchange | `CAD_Conversion/convert_to_glb.py` (trimesh) | installed, exercised by CI |
| FBX | DCC exchange format | not supported: no stdlib parser and no FBX SDK | not supported |
| STL | 3D-print and scanned mesh | `CAD_Conversion/convert_to_glb.py` (trimesh) | installed, exercised by CI |
| glTF / GLB | The viewer and storage format | ingested directly by the acquisition pipeline | native |

## What was executed in this phase

- Conversions executed: **0**. Stored assets by original format: GLB: 1434 (of 1434).
- Every NVIDIA asset acquired is already GLB, served by the CodePawl mirror. No USD file was
  downloaded, so no conversion was needed for any stored asset and none is claimed here.
- The USD-only sources were ruled out before conversion became relevant: AllSides and the gated
  PhysicalAI datasets on licence, USDCraft-Daily-10K on holding no automotive geometry.

**No USD to GLB conversion was executed in this phase. Every NVIDIA asset actually acquired is already GLB, served by the CodePawl mirror, so no conversion was needed for any stored asset. The USD-only sources were rejected on licence or on having no automotive geometry before conversion became relevant.**

The toolchain named above (`OpenUSD (pxr) Python API and the usd-core wheel; usdchecker for validation. Not installed in this project's CI, and no shell is available on the device this repository is maintained from.`) is not installed in this
repository's CI, and the project is maintained from a device with no shell. A USD to GLB conversion
is therefore recorded as a documented path with its losses, not as a capability the repository has
demonstrated.

## What a conversion would lose

- USDCraft-Daily-10K: a flattened PhysX stage carries cloth, soft-body and rod deformables, joints, collision geometry and physics materials. A GLB export would keep only the renderable mesh and materials, discarding the physics data that defines the asset.
- SimReady USD packages: each package carries payloads for PhysX, MuJoCo and Newton plus a physics.usda. A GLB export keeps geometry, materials and the node hierarchy and discards the articulated-body and collision definitions.

## The rules the pipeline already enforces for every conversion

These are what the pipeline does for the mesh formats it supports, and what a USD path would have
to do as well:

1. Keep the original source file; never overwrite it with the converted output.
2. Record the original file's SHA-256 and the converted file's SHA-256 separately.
3. Record the conversion software, its version and the conversion settings.
4. Validate the output GLB geometry, its textures and its dimensions before it is stored.
5. Load the result in the viewer before calling it validated.
6. Never count an unconverted source file as a validated GLB.

Steps 2 and 3 have not yet been exercised, because no non-GLB source has been acquired. The fields
exist in the metadata schema and stay empty until one is.

## Preservation checklist for a future conversion

| What must survive | How the pipeline records it |
| --- | --- |
| Geometry | the GLB is re-parsed after conversion; triangle, vertex and mesh counts go into `glb_report` |
| Materials | material count per asset; a material lost in conversion shows as a lower count |
| Textures | texture and image counts plus the embedded flag in `texture_info` |
| Hierarchy | node count and node names; the exploded-view builder reads the real node tree |
| Transformations | node TRS read from the file and never recomputed by `exploded_view_builder.py` |
| Component names | mesh and node names kept exactly as they appear in the file; never renamed |
| Object identifiers | the asset id derives from the source file name and is stable |
| Articulation metadata | not representable in GLB: recorded as lost in the notes of the asset that has it |
