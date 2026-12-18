# Phase 5.3 master report — Autonomous Global Vehicle Discovery & 3D Collection

Date: 2026-12-18
Repository: `elikhademi68-sketch/Global-Automotive-3D-Assets` (branch `main`)

This is the hand-written master report for Phase 5.3. Every number below comes from
committed files in the repository (`data/collection/index.json`,
`data/collection/ledger.json`, `assets/vehicles/index.json`,
`reports/phase5_3/COLLECTION_REPORT.md`, `ASSET_INDEX.json`) or from a check run
against the live site and GitHub. The generated
`reports/phase5_3/COLLECTION_REPORT.md` is produced by
`07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py` and is not edited by hand.

## 1. What was built

A repeatable, autonomous pipeline that discovers, verifies, downloads, organises and
indexes **complete automotive vehicles** (photographs and complete-vehicle GLB
models):

- `07_TOOLS_AND_CONVERSION/Collection/vehicle_catalog.json` — curated global
  identity list: manufacturers (id, name, country, region), 75 real vehicle
  generations (manufacturer, brand, model, generation, model years, body style,
  category, fuel, country, region and a Wikimedia Commons search query), the allowed
  image licences (`allowed_image_licences`: CC0, Public domain, CC BY 2.0/3.0/4.0,
  CC BY-SA 2.0/3.0/4.0) and the GLB sources (the repository's complete vehicles in
  `05_GLB_ASSETS/Complete_Vehicles`, and Mint free 3D models GitHub Release
  assets). Identity only is curated: no performance figure, part number or fitment.
- `07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py` — the collector:
  DISCOVER → IDENTIFY → CLASSIFY → VERIFY → DOWNLOAD → DEDUPLICATE → ORGANISE →
  COMMIT → VALIDATE. Modes: `images`, `glbs`, `release-glbs`, `index`, `all`.
  Every batch is bounded (image count/bytes, repository file count/bytes per file,
  release asset count/bytes), resumable (bounded by the ledger, run by run) and keeps
  the ledger and indexes consistent after every run.
- `.github/workflows/collect_vehicles.yml` — runs a bounded batch in GitHub Actions
  on push (script, catalog, workflow), on `schedule` (`23 4 * * *`), and on
  `workflow_dispatch` (inputs `images`, `repo_files`, `release_files`), then runs the
  full test suite and commits `assets data/collection reports/phase5_3`.
- `viewer/index.html` — a new **Vehicles** tab in the existing 3D viewer: global
  vehicle search plus filters (brand, country, category, fuel, model-year start,
  availability), per-vehicle image gallery with attribution and licence, complete GLB
  preview (rotate / zoom / X-ray / exploded / reset / fullscreen), and availability
  labels `images_and_glb` / `images_only` / `glb_only` / `neither`.
- `tests/test_vehicle_collection.py` — integrity tests for catalog, indexes, ledger,
  files, SHA-256, licences, GLB structure and the viewer's Vehicles tab.

## 2. The collection — verified counts

| Measure | Value |
| --- | --- |
| Manufacturers (brands) | 60 |
| Brands | 60 |
| Unique vehicle models | 784 |
| Vehicle generations | 784 |
| Vehicles in the collection | 784 |
| Vehicles from the curated global catalog | 75 |
| Photographs (real, licensed) | 119 |
| Complete GLB models verified | 104 |
| Vehicles with images | 51 |
| Vehicles with a complete GLB | 104 |
| Vehicles with both | 15 |
| Vehicles with neither | 644 |
| Verified complete vehicles | 104 |
| Rejected incomplete models | 0 |
| Image bytes | 30,019,246 (≈ 28.6 MiB) |
| GLB bytes | 41,783,392 (≈ 39.8 MiB) |
| Vehicles with a photograph and no GLB (`images_only`) | 36 |
| Vehicles with a GLB and no photograph (`glb_only`) | 89 |

Notes on the breakdown:

- The 784 vehicles are one entry per model + generation: models, generations and
  vehicles are therefore all 784.
- 36 of the 75 catalog vehicles have real photographs (104 Commons photographs, 2–3
  views each); none of the 75 catalog vehicles has a complete GLB yet.
- The 104 complete GLBs are 95 copied from complete-vehicle records in the
  repository tree (`repository_complete_vehicles`) and 9 downloaded from Mint free
  3D models GitHub Release assets (`mint_free_3d_models`), per the ledger. 89 of them
  are `glb_only` (Kayquer low-poly models); 15 also carry an image (14 Mint previews
  and 1 Khronos glTF Sample Asset, `CC-BY-4.0`).
- Every listed vehicle is a **complete vehicle**: the collector only records a GLB
  that parses, has at least 1 mesh and at least 1000 triangles; engines, wheels,
  spare parts, isolated panels and unrelated industrial records are excluded by the
  `glb_sources` rules (asset-type / name rules in `collect_vehicles.py`).

## 3. Source-by-source statistics

| Source | What was tried | Acquired | Bytes | Rejected / failed |
| --- | --- | --- | --- | --- |
| Wikimedia Commons — photographs | 95 vehicles queried (candidates 108) | 104 photographs | 29,846,220 | licence rejected 4, format rejected 0, duplicate 0, failed 0 |
| Repository complete vehicles — GLB | 809 records considered | 95 GLBs copied | 23,660,408 | skipped existing 106, too large 2, rejected incomplete 0 |
| Mint free 3D models — GitHub Release GLB | 18 release assets considered | 9 GLBs downloaded | 18,122,984 | failed 0, rejected incomplete 0 |

- Wikimedia Commons: MediaWiki API (`generator=search`, `gsrsearch=<query>
  filetype:bitmap`, `gsrnamespace=6`, `prop=imageinfo`, `iiprop=url|sha1|mime|size|
  extmetadata|timestamp|user`, `iiurlwidth=1280`); only files whose
  `extmetadata.LicenseShortName` is in the catalog's `allowed_image_licences` are
  downloaded; at most 2 MiB per photograph; 1280-px thumbnail saved; view classified
  only from title keywords, otherwise `unclassified`.
- Repository complete vehicles: `ASSET_INDEX.json` records with
  `asset_type == complete_vehicle` whose `local_path` is in the tree, ≤ 3 MiB, copied
  with the same SHA-256.
- Mint: complete-vehicle GLBs taken from this repository's GitHub Release assets via
  `fetch_release_assets.download_one`, verified by GLB parse, mesh count, triangle
  count and SHA-256.

Three bounded runs were made (workflow runs of `collect_vehicles.yml`):

| Run | Date | Images | Repository GLBs | Release GLBs | Bytes |
| --- | --- | --- | --- | --- | --- |
| 50188914392 | 2026-12-18 | 24 | 30 | 3 | 18,631,631 |
| 50189975414 | 2026-12-18 | 40 | 40 | 3 | 25,580,079 |
| 50190350995 | 2026-12-18 | 40 | 25 | 3 | 27,417,902 |

By region: Asia 26, Europe 33, Middle East 5, North America 11, World 709.
By country: China 5, Czechia 1, France 5, Germany 10, India 3, Iran 5, Italy 6,
Japan 11, Malaysia 2, Romania 1, Russia 1, South Korea 4, Spain 1, Sweden 3,
United Kingdom 5, United States 11, Vietnam 1, Unknown 709.
By category: passenger_car 535, pickup 108, suv 68, van 50, crossover 8,
sports_car 8, supercar 5, hypercar 2.
By fuel: unknown 676, petrol 51, electric 44, hybrid 7, diesel 6.
The full brand table (60 brands; Mint originals 617, Kayquer 89, Khronos 3, Toyota 4,
Volkswagen 3, and the rest 1–2 each) is in
`reports/phase5_3/COLLECTION_REPORT.md`.

## 4. Licensing and provenance status

- Every photograph records licence, licence URL, author, source page (Commons file
  page), source query, MIME, bytes, SHA-256 and `acquired_on`; every GLB records
  licence, source, source URL, SHA-256, bytes, nodes, meshes and triangles in the
  index, the ledger and the vehicle's `metadata.json`.
- Photographs are restricted to the catalog's `allowed_image_licences` (CC0, Public
  domain, CC BY 2.0/3.0/4.0, CC BY-SA 2.0/3.0/4.0). 4 Commons candidates were
  rejected for licence and none was accepted outside that set.
- GLB licences: each repository complete vehicle keeps its own `metadata.json`
  licence (CC0-1.0 or CC-BY-4.0 with attribution text); Mint free 3D models are
  CC0-1.0 dedications; the Khronos glTF Sample Asset is CC-BY-4.0. Source and
  attribution are kept in every `metadata.json`, with the original `source_url` on
  each GLB entry.
- No licence was bypassed and no login was used: Wikimedia Commons was queried
  through its public API, Mint GLBs were downloaded from this repository's own
  GitHub Release assets, and repository records were copied locally from the tree.
- Provenance is preserved per file: the ledger records the run id and date that
  acquired each file, and each directory holds a `metadata.json` with identity,
  availability, licence and source.

## 5. Repository organisation and viewer

- Vehicle tree: `assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/` with
  `images/`, `3d/` and `metadata.json`. The canonical index is
  `data/collection/index.json` (also copied to `assets/vehicles/index.json`); the
  acquisition ledger is `data/collection/ledger.json`.
- Viewer: `viewer/index.html` now has a **Vehicles** tab (4th mode button) with
  search, the six filters, paged list (100 per page, Show more), gallery, GLB
  preview, fullscreen and availability labels; the existing Explorer, Compare and
  Assemblies tabs are unchanged and the earlier compatibility tests still pass.

Live verification of the viewer at commit
`7d26a44d0379308455b18da596e3b6eb8fdb4879`, served through
`https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/7d26a44d0379308455b18da596e3b6eb8fdb4879/viewer/index.html?tab=vehicles`:

- Page opened in the Vehicles tab; `window.__viewerApi` present with
  `selectVehicleRecord`, `loadVehicleGlb`, `getCollection`.
- `#vehiclesPanel` present; count line read **“784 of 784 vehicle(s) — photographs 119,
  complete GLB 104”**; the list rendered from committed `data/collection/index.json`.
- Brand filter Ferrari: count line “2 of 784 vehicle(s)”, list showed the 2 Ferrari
  entries (458 Italia, 488 GTB).
- `selectVehicleRecord('mint-originals-1920s-Boattail-Speedster')` returned
  availability `images_and_glb` with an image and a GLB listed.
- `loadVehicleGlb('kayquer-Rally-convertible-atoleiro')` loaded the committed GLB:
  page status “loaded assets/vehicles/World/Kayquer-low-poly-3D-models/
  Rally-convertible-atoleiro/unspecified/3d/kayquer-Rally-convertible-atoleiro.glb
  (meshopt decoder active)”, 2716 triangles, 11 meshes, license CC0-1.0, badge
  “complete vehicle”, source URL to the original Kayquer model.

## 6. Tests and CI

- `tests/test_vehicle_collection.py` checks: the catalog is well formed; indexes,
  ledger and asset index agree with each other and with the counts; every vehicle’s
  `metadata.json` exists and matches; every photograph exists with the recorded
  SHA-256 and size and a licence in the allowed set plus a Commons source page;
  every GLB exists with the recorded SHA-256 and size, a licence and a source,
  parses as a valid GLB with ≥ 1 mesh and ≥ 1000 triangles and the recorded node
  count; no duplicate SHA-256; source totals in the ledger; viewer Vehicles-tab
  controls and hooks.
- `tests/test_viewer_compatibility.py` still covers the existing tabs and now also
  requires `../data/collection/index.json`.
- `validate.yml` retry path restores `data/collection` and `assets` from
  `origin/main` before `git add`, so a concurrent validate bot commit cannot revert
  a collection commit.
- CI results: the full suite passed on the collector commits
  `11de2ed` (Phase 5.3 pipeline and viewer tests; larger bounded batch),
  `c16e709` (image byte size in the collection index) and `b79f6e6` (daily schedule).
  The `collect` and `validate` workflows both passed on those commits; the
  `validate` failures seen earlier were solely the stale committed index lacking the
  image `bytes` field and were fixed by the bot commit `b201b6c`. No CI failure is
  open at commit `7d26a44`.

## 7. GitHub storage status

- GitHub reports the repository size as **458,753 KiB (≈ 448 MiB)** (API
  `GET /repos/elikhademi68-sketch/Global-Automotive-3D-Assets`, field `size`), well
  under GitHub's 1 GB recommended repository size.
- `ASSET_INDEX.json` summary (overall repository assets, including earlier phases):
  1,435 assets, 823 downloaded, 612 with external storage; downloaded asset bytes
  **692,448,032 (≈ 660 MiB)**. The 612 Phase 5.2 release-asset complete vehicles
  were acquired with `external_storage` (3 verified by download, 609 still
  pending per `reports/phase5_2/ACQUISITION_REPORT.md`); they are not counted in
  the Phase 5.3 collection.
- Phase 5.3 adds to the repository tree: 119 photographs (30,019,246 bytes) and
  104 GLBs (41,783,392 bytes) plus indexes, metadata and reports — about
  **71.8 MB of verified assets across 3 bounded runs**, committed in the tree, not
  only referenced by URL. Git LFS was not used; the assets are plain files stored in
  the repository.

## 8. Remaining candidates

- Catalog vehicles still without a photograph: **39 of 75** (their Commons queries
  produced only licence-rejected or no usable files in the bounded runs).
- Catalog vehicles with a complete GLB: **0 of 75** — no GLB source in the catalog
  was matched to the curated identities yet.
- Mint free 3D models GitHub Release: 18 release assets considered on the
  `mint-free-3d-models` source → 9 downloaded; **9 remain**.
- Repository complete vehicles: the collector's counter records 809 considered,
  95 copied, 106 already present, 2 too large — the counter includes previously
  recorded derived records (Mint-derived vehicles), so the remaining uncopied
  repository vehicles are those the counter still lists; no candidate was rejected
  as incomplete.
- Vehicles with neither image nor GLB: **644 of 784** (mostly Mint originals that
  have identity records only and catalog vehicles with no photograph yet).
- Rejected incomplete models: 0 — no complete-vehicle rule was weakened or failed.

## 9. Commits of Phase 5.3

| Commit | What it did |
| --- | --- |
| `19120a5` | Phase 5.3 pipeline: catalog, collector, workflow, collection tests |
| `84ff543` | bot: first bounded collection batch |
| `11de2ed` | viewer Vehicles tab and collection tests; larger bounded collect batch |
| `c16e709` | carry the image byte size in the collection index |
| `b201b6c` | bot: second bounded collection batch (with the `bytes` fix) |
| `b79f6e6` | run a bounded collection batch daily (schedule) as well as on catalog or script changes |
| `7d26a44` | bot: third bounded collection batch — verified data state of this report |
| `32ea324` | Phase 5.3 master report (added this file) |

- **Exact verified data commit:** `7d26a44d0379308455b18da596e3b6eb8fdb4879`
- **Master report commit:** `32ea32411cdc3142622392d12a90ff2567f0ce47`
  (`git log -1 -- reports/phase5_3/PHASE5_3_MASTER_REPORT.md` names the head commit
  that last touched this file; the commit that added it is the report commit above).

## 10. Scope notes

- In scope (as requested): complete-vehicle photographs and complete-vehicle GLB
  models, global multi-source discovery, vehicle metadata, real-photo validation,
  GLB validation with SHA-256 and thumbnails, `assets/vehicles/<Region>/<Brand>/<Model>/
  <Generation>/` organisation with canonical ids and index, GitHub storage checks
  and bounded commits, viewer search/filters/gallery/GLB preview/fullscreen, and
  availability distinction.
- Out of scope this phase (as requested): OEM part numbers, mechanical verification,
  fitment, exploded-assembly development; no false claims about stored assets.
- Cosmetic known limitation: accented brand directory names are slugified without
  the accent (`Citro-n`, `Hurac-n`, `koda`); vehicle ids and metadata keep the real
  name.
