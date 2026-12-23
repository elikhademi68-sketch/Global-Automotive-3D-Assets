# Bulk Acquisition Report

Generated: 2026-12-23T00:36:48Z

- Bulk acquisition campaign: **563** new GLBs, **533** real vehicles, **1929081084** bytes (1839.72 MiB)
- Total acquired bytes after Phase 4: **2609415724** (2488.53 MiB)
- Duplicates detected and not counted: **6**
- Failed acquisitions / rejected candidates: **0**

## Bulk sources

- **pedrosoandre/carros** — 532 model catalogue, 57 brands (including Genérico), 1.88 GB declared; README says every model has commercial-use licence (CC BY 4.0, one CC BY-SA 4.0); files at `assets/<id>.glb`; per-model author/source/licence in `cars.json` and `CREDITS.md`.
- **vevalabs/openx-assets** — GitHub release `openx-assets-glb.zip` (19,887,432 bytes, latest release tag 20261015) containing 37 vehicles (24 branded, 13 generic) under MPL-2.0 unless otherwise noted (portions CC BY 4.0).
- **coopercodes/bmwGLB** — single 22,739,084-byte BMW M4 Competition M Package GLB under CC BY 4.0.
- **Broader GitHub dynamic discovery** — checked automatically and acquired any valid new real/generic candidates; candidates that are already present are skipped by source id/candidate id/download URL, and SHA/geometry duplicates are rejected, never counted.

## Phase 4 acquisition by source family

| Source family | New GLBs | Real | Generic | Concept | Bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| bulk_archive_library | 525 | 508 | 17 | 0 | 1865118780 |
| github_curated_repository | 1 | 1 | 0 | 0 | 22739084 |
| github_release_zip | 37 | 24 | 13 | 0 | 41223220 |

## Phase 4 acquisition by source

| Source id | New GLBs added | Real | Failed/rejected | Bytes |
| --- | ---: | ---: | ---: | ---: |
| github-coopercodes-bmwglb | 1 | 1 | 0 | 22739084 |
| github-pedrosoandre-carros | 525 | 508 | 0 | 1865118780 |
| github-vevalabs-openx-assets | 37 | 24 | 0 | 41223220 |

## Release archive extraction and conversion

- Supported archives (ZIP) are downloaded once, their SHA-256 is checked against the GitHub release digest when provided, and only .glb/.gltf/.obj/.stl entries are extracted and validated; unsupported entries are recorded rather than silently discarded.
- GLB files are parsed and structurally validated; glTF/OBJ/STL files are converted to GLB with the standard-library converters; an unsupported format or corrupt file becomes a recorded rejection with its exact reason.
- Generated deterministic metadata-card SVG thumbnails: **563** (recorded on the new Phase 4 records; these are metadata cards, not fake render previews).


## CI verification

- CI status: `pending`; run: not provided; commit: `00949fcdb9d968657f60deb2f229864670a6e8ca`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v4

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51209659716; commit: `00949fcdb9d968657f60deb2f229864670a6e8ca`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v4
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 4 release GLB in Chromium).
