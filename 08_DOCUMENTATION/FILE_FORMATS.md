# File formats and conversion policy

## Priority

1. **GLB** — runtime format for the app's 3D viewer, X-Ray and exploded views.
2. **glTF** + `.bin` + textures — editable runtime format.
3. **STEP / STP** — engineering CAD (kept as original).
4. **IGES / IGS** — legacy CAD (kept as original).
5. **OBJ**, **STL**, **FBX**, **BLEND** — accepted originals; converted to GLB
   where the licence allows and the conversion is lossless enough.

## Rules

* **Preserve originals.** A converted GLB never replaces an original STEP/IGES
  file. Record `converted_file_format` and the origin in `metadata.json`.
* **One binary per asset folder.** No copies of the same file in two folders.
* **Identify the format from content** — `glb_parser.py` checks the `glTF` magic
  and container version; STEP files start with `ISO-10303-21;`, STL with `solid`
  (ASCII) or a 80-byte header + uint32 triangle count.
* **Every stored GLB must pass** the container/JSON/accessor checks in
  `07_TOOLS_AND_CONVERSION/GLB_Optimization/glb_parser.py`. The official
  Khronos glTF Validator is the reference for deeper checks.

## Conversion

`07_TOOLS_AND_CONVERSION/CAD_Conversion/convert_to_glb.py` converts STEP, STL,
OBJ, PLY, DAE, OFF and glTF inputs to GLB with `trimesh` (optional dependency,
see `requirements.txt`). It:

* refuses to overwrite the input file or an existing output;
* writes into a separate folder and never touches the original;
* prints a JSON manifest (source format, output size, triangles, bounds, notes);
* states clearly that a converted mesh is **visual geometry only** — dimensions
  and engineering intent are lost unless the source was already a mesh.

CAD-aware conversion (true B-Rep tessellation with units and assembly structure)
needs OpenCascade/FreeCAD (`pythonocc-core` or FreeCAD's `ImportGui`) or Blender
with the STEP importer; both run in the Blender/CAD scripts, not in plain CI.
