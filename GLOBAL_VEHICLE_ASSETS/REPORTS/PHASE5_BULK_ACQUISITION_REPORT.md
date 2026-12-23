# Phase 5 Bulk Acquisition Report

Generated: 2026-12-23T14:09:46Z

- Phase 5 acquisition campaign: **22** new GLBs, **2** real vehicles, **80175364** bytes (76.46 MiB)
- Total acquired bytes after Phase 5: **2689591088** (2564.99 MiB)
- Duplicates detected and not counted: **0**
- Failed acquisitions / rejected candidates: **0**

## Bulk sources

- **pedrosoandre/carros** — 532 model catalogue (531 candidates), 57 brands (including Genérico), 1.88 GB declared; README says every model has a commercial-use licence (CC BY 4.0, one CC BY-SA 4.0); files at `assets/<id>.glb`; per-model author/source/licence in `cars.json` and `CREDITS.md`. Checked again this run; already-acquired candidates are skipped by source id/candidate id/download URL.
- **vevalabs/openx-assets** — GitHub release `openx-assets-glb.zip` (19,887,432 bytes, latest release tag 20261015) containing 37 vehicles (24 branded, 13 generic) under MPL-2.0 unless otherwise noted (portions CC BY 4.0). Checked again this run; already-acquired candidates are skipped.
- **coopercodes/bmwGLB** — single 22,739,084-byte BMW M4 Competition M Package GLB under CC BY 4.0. Checked again this run; the record is already present.
- **KhronosGroup/glTF-Sample-Assets** — glTF sample vehicle models (CesiumMilkTruck, CarConcept, ToyCar); licence read per model from `Models/<model>/README.md`; recorded as generic assets, never counted as real production vehicles. A sample whose GLB download URL was already acquired in an earlier phase (the ToyCar GLB) is skipped as already present, not downloaded or counted again.
- **Broader GitHub dynamic discovery** — checked automatically with new Phase 5 queries and acquired any valid new real/generic candidates; candidates that are already present are skipped by source id/candidate id/download URL, and SHA/geometry duplicates are rejected, never counted.

## Phase 5 acquisition by source family

| Source family | New GLBs | Real | Generic | Concept | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| github_dynamic_discovery | 20 | 2 | 18 | 0 | 68026696 |
| github_sample_assets_library | 2 | 0 | 2 | 0 | 12148668 |

## Phase 5 acquisition by source

| Source id | New GLBs added | Real | Failed/rejected | Bytes |
| --- | ---: | ---: | ---: | ---: |
| github-elikhademi68-sketch-global-automotive-3d-assets | 4 | 0 | 0 | 975900 |
| github-emreasni-collab-traffic-chaos-assets | 3 | 0 | 0 | 706292 |
| github-eraofjavascript-sports-car-3d-model | 1 | 0 | 0 | 8381016 |
| github-khronos-gltf-sample-assets | 2 | 0 | 0 | 12148668 |
| github-lsk12345-free-glb-3d-destruction-models | 1 | 0 | 0 | 32952 |
| github-lukebuss-rocket88 | 4 | 0 | 0 | 5311768 |
| github-nhunguyendev-threejs-3d-models-gltf-loader | 1 | 0 | 0 | 6952452 |
| github-rohitnivale-3d-sports-car | 2 | 2 | 0 | 38171872 |
| github-sameerabit-godot-vehicle-models | 1 | 0 | 0 | 6348312 |
| github-satheeshks10-3d-car-animation-with-three-js | 1 | 0 | 0 | 745664 |
| github-shadowx29-threejs-3d-model-viewer | 1 | 0 | 0 | 126756 |
| github-viktorvelizarov-custom-cars-3d | 1 | 0 | 0 | 273712 |

## Release archive extraction and conversion

- Supported archives (ZIP) are downloaded once, their SHA-256 is checked against the GitHub release digest when provided, and only .glb/.gltf/.obj/.stl entries are extracted and validated; unsupported entries are recorded rather than silently discarded.
- GLB files are parsed and structurally validated; glTF/OBJ/STL files are converted to GLB with the standard-library converters; an unsupported format or corrupt file becomes a recorded rejection with its exact reason.
- Generated deterministic metadata-card SVG thumbnails: **22** (recorded on the new Phase 5 records; these are metadata cards, not fake render previews).


## CI verification

- CI status: `pending`; run: not provided; commit: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51352006700; commit: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).
