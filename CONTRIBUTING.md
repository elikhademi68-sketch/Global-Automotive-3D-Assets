# Contributing to Global-Automotive-3D-Assets

Thank you for helping grow a genuinely usable automotive 3D database. The rules
below exist so that every stored file can be traced to a real source and a known
license.

## Hard rules

1. **Never invent data.** If a field is unknown, leave it `null` and say why in
   `notes`. Do not guess dimensions, polygon counts, generation names or
   licenses. The validator recomputes size, sha256, triangle count and bounds
   from the file itself.
2. **Only store files whose license permits redistribution.** Accepted for
   storage: CC0 1.0, CC BY 4.0, CC BY-SA 4.0, Public Domain, MIT, Apache-2.0
   (for CAD/tooling assets), or an explicit written manufacturer permission.
   Files under "editorial use only", "no redistribution", marketplace licences
   (TurboSquid, CGTrader, Sketchfab Store purchases) or unknown licenses must
   **not** be committed. Record them as `external_link_only` instead.
3. **One asset per folder.** Each asset folder contains:
   - `metadata.json` (required — see field list below)
   - the asset file itself (`.glb`, `.gltf` + `.bin`, `.step`, …)
   - a `preview.(webp|jpg|png|gif)` thumbnail (required for stored assets)
   - `LICENSE-ATTRIBUTION.txt` when the asset is CC BY (copy the
     `attribution_text` there too)
4. **Keep the original file.** Never overwrite an original engineering file
   (STEP/IGES) with a converted GLB. Store the conversion next to it or in
   `05_GLB_ASSETS/` and reference it via `converted_file_format` and
   `converted_from`.
5. **No orphan binaries.** Every `.glb/.gltf/.step/...` file under `01`–`05`
   must be referenced by exactly one `metadata.json` (`local_path`). The
   validator fails on orphans.
6. **File size.** Keep files under 50 MiB (GitHub soft limit), never above
   100 MiB (hard limit). For anything larger, do not commit the binary: store
   it externally (Git LFS, release asset, Zenodo) and record the URL.
7. **Accuracy honesty.** Pick `accuracy_class` strictly (A–D, see
   `08_DOCUMENTATION/ACCURACY_CLASSES.md`). Most visual assets are C or D.
   AI-generated or low-poly proxies are always **D**.

## Folder and naming conventions

* Brand folder: `Upper_Camel_Case` with hyphens kept where the brand uses them
  (`Mercedes-Benz`, `Rolls-Royce`, `Land_Rover` when spaces must go).
* Model folder: brand's own spelling with underscores instead of spaces
  (`X5`, `E-Class`, `Model_Y`, `Peugeot_Pars`).
* Year/generation folder: `2024` when a model year was requested; otherwise
  `Year_Unspecified` (never a guessed year).
* Component folders (vehicle level and `03_GENERIC_AUTOMOTIVE_COMPONENTS`):
  `Upper_Snake_Case` (`Braking_System`, `Engine_Components`).
* Asset folder: `Upper_Camel_Case` describing the part and provenance
  (`Crankshaft_AI`, `Concept_Car_Khronos`).
* Asset file: keeper's original filename, lower-case with hyphens if you must
  rename (`engine-crankshaft.glb`).

## Required `metadata.json` fields

`asset_id`, `asset_type` (`complete_vehicle` | `component` | `cad_assembly` |
`exploded_view`), `brand` (or `"Unbranded"`), `vehicle_model`,
`model_year`, `vehicle_generation`, `component_name`, `component_category`,
`original_file_format`, `converted_file_format`, `source_url`, `download_url`,
`author`, `license_type`, `license_url`, `commercial_use_permitted`,
`attribution_required`, `attribution_text`, `file_size_bytes`,
`polygon_count`, `texture_info`, `units_and_dimensions`, `accuracy_class`,
`accuracy_notes`, `compatibility`, `download_status`, `validation_status`,
`local_path`, `preview_path`, `sha256`, `date_added`, `notes`.

`asset_id` format: `G3D-<SOURCE>-<GROUP>-<NAME>-<NNN>`, upper case, e.g.
`G3D-KHRONOS-CARCONCEPT-001`, `G3D-MINT-COMP-ENG-CRANKSHAFT-001`.

## Workflow

1. Fork and branch (`asset/<brand>-<model>-<component>`).
2. Add the folder and its `metadata.json`; download the file only after
   checking the license on the source page.
3. If the source is a new one, add it to
   `07_TOOLS_AND_CONVERSION/Discovery/sources.json` with its license URL.
4. Run the validators locally:
   ```bash
   python 07_TOOLS_AND_CONVERSION/Validation/validate_repo.py --write
   python 07_TOOLS_AND_CONVERSION/GLB_Optimization/inspect_glb.py 05_GLB_ASSETS --summary
   ```
5. Commit the folder **and** the regenerated `ASSET_INDEX.json`,
   `VEHICLE_CATALOG.csv` and vehicle `README.md` files.
6. Open a pull request. CI re-runs the same validation and must be green.

## Adding a vehicle to the catalog

Create `06_METADATA/Models/<brand>_<model>[_<year>].json` following the existing
records. Required keys: `vehicle_id`, `brand`, `model`, `model_year`, `market`
(`foreign` | `iran`), `folder`, `status`, `brand_verified_asset_ids`,
`generic_proxy_asset_ids`, `components_missing`, `external_only_sources`.
Then run the validator with `--write`: it generates the vehicle folder's
`README.md` and the catalog row.

## Code style

Python 3.10+, standard library first, type hints, no new dependency without
being added to `requirements.txt`. Scripts must exit non-zero on validation
errors and must never modify binaries.
