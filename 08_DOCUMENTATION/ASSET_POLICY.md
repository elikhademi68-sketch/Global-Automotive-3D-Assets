# Asset sourcing and download policy

## Sources searched for release 0.1.0

| Source | Outcome |
| --- | --- |
| KhronosGroup/glTF-Sample-Assets (GitHub) | 3 automotive models stored: CarConcept (CC BY 4.0), ToyCar (CC0), CesiumMilkTruck (CC BY 4.0) |
| mintdotgg/free-3d-models (GitHub, CC0 catalog of 8,529 models; 646 in "Cars and road vehicles") | 13 models stored: 2 Kenney Car Kit vehicles + 3 AI cars + 8 AI components |
| KhronosGroup/glTF-Sample-Models (archived) | 2CylinderEngine, GearboxAssy, Buggy found, but their README states no licence — **not downloaded** |
| Sketchfab | Search links only (see every vehicle record's `external_only_sources`) |
| TurboSquid | Search links only |
| CGTrader | Search links only |
| 3D Warehouse, GrabCAD, TraceParts, 3Dfindit, COREVIS, OEM portals | Not used for downloads in this pass (account-gated or redistribution-restricted) |

Full per-source notes and licence texts: `06_METADATA/Licensing/license_registry.json`.

## Steps for every discovered asset

1. **Verify the source page exists.** The source URL must open and show the asset.
2. **Verify the download URL** (HTTP 200, correct content type: `model/gltf-binary`
   for GLB, `image/*` for previews). `Discovery/discover_assets.py --verify-remote`
   can check a candidate list.
3. **Download only if redistribution is permitted** by the licence on that page.
   Record the licence, its URL and the required attribution text *before* the
   download.
4. **Check file integrity**: byte size, SHA-256, GLB magic/version/chunk lengths
   (`Validation/validate_repo.py`, `GLB_Optimization/inspect_glb.py`).
5. **Identify the actual format** from the file content, not the extension
   (GLB container, glTF JSON, STL/OBJ/STEP headers).
6. **Inspect the file** (mesh count, triangle count, materials, texture count,
   bounds) and write the numbers into `metadata.json` via the validator.
7. **Generate a preview**: store the source's own preview image when its licence
   covers it (that is what the 16 stored assets do), or render one on a
   workstation with
   `07_TOOLS_AND_CONVERSION/Blender_Scripts/blender_asset_toolkit.py --thumb`.
8. **Place it in the correct brand/model/year/component directory** or in
   `03_GENERIC_AUTOMOTIVE_COMPONENTS/<Category>/`.
9. **Record it in `ASSET_INDEX.json`** (the validator regenerates it from the
   metadata files, so the index can never drift from reality).

## Assets that cannot legally be stored

For these, the repository only stores:

* `source_url` (and, where useful, a search page URL),
* the licence state (`External-Only-Unverified` when no licence is stated),
* access requirements (account, purchase, login),
* a retrievable link (the URL above).

No download URL is made up. No file is copied. No claim is made that the asset
exists in this repository. Today this rule applies to the three Khronos
`glTF-Sample-Models` items (no licence stated) and to every marketplace search
link listed in `06_METADATA/Models/*.json`.

## Storage tiers (Phase 3)

* `repository` — small/medium GLBs live in the git tree (all assets from
  kayquer, Khronos, vinish.dev and the NVIDIA SimReady set).
* `github_release` — bulk sources (the Mint CC0 vehicle catalogue) upload the
  GLB to a GitHub Release asset and keep only `metadata.json`, `preview.*` and
  the attribution text in git. Metadata records `storage`, `release_tag`,
  `asset_url`, `sha256`, `validation_status` and
  `download_status: "external_storage"`. See `08_DOCUMENTATION/SCALABILITY.md`.
* Consumers always resolve a binary as `asset_url` first, then
  `raw.githubusercontent.com/.../<local_path>`.

## Large files

* Files below 50 MiB (GitHub's soft limit): commit normally. The largest file in
  release 0.1.0 is `CarConcept.glb` at 11.2 MiB.
* Files between 50 and 100 MiB: prefer an optimised variant; if unavoidable,
  enable Git LFS for that file only (`git lfs track "path/to/file"`) and document
  it in `metadata.json`.
* Files above 100 MiB (GitHub's hard limit): do **not** commit. Store them as a
  GitHub Release asset or in external storage and keep the URL in `metadata.json`
  with `download_status: external_link_only`.

## Never done here

* No fabricated download links or asset IDs.
* No marketplace purchase files redistributed.
* No invented dimensions, generation names, polygon counts or licences.
* No original CAD file replaced by a converted version.
