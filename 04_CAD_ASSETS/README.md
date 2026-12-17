# 04 — CAD assets

Engineering formats: `STEP/`, `IGES/`, `STL/`, `OBJ/`, `Other_CAD_Formats/`.

Status in release 0.1.0: **empty — no CAD asset with a verified redistribution
licence was found in the sources searched.**

Why: the models found in public catalogues (TraceParts, 3Dfindit, GrabCAD, OEM
portals) are licence-restricted or account-gated, and the Khronos
`2CylinderEngine` / `GearboxAssy` sample models state no licence at all. Nothing
is stored rather than risk an unlicensed copy.

Policy for this folder:

* Only files whose licence explicitly permits redistribution may be committed.
* Keep the original CAD file untouched; convert to GLB into `05_GLB_ASSETS/` and
  record the relationship in `metadata.json` (`converted_file_format`,
  `converted_from`).
* STEP/IGES text files are normalised to LF by `.gitattributes`; STL/OBJ are kept
  byte-for-byte.
