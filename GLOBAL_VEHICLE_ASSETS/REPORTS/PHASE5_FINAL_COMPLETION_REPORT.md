# Phase 5 Final Completion Report — Global Vehicle GLB Multi-Source Acquisition

Generated: 2026-12-23T14:10:52Z

- Release URL: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Release tag: `global-vehicle-glb-v5`
- Commit SHA: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`
- CI: `passed` — https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51352006700
- Preview: https://aipetros-car-4nm2--preview.freemilk.app
- Phase 5 CI status: `passed`; phase run complete: **True**; global catalog coverage complete: **False**

## Before and after

- Unique real vehicles with GLB: **776 → 778**
- Complete exterior production vehicles: **165 → 166**
- Partial production vehicles: **611 → 612**
- New manufacturers: **0**; new vehicle models: **2**; new generations and facelifts: **0**
- Generic assets: **136 → 156**; concept assets: **90 → 90**
- Total validated GLBs: **1002 → 1024**
- Total acquired bytes: **2609415724 → 2689591088**
- Commercially permitted assets: **882**; non-commercial assets: **68**; unknown licence assets: **74**
- Failed acquisitions: **4**; remaining missing vehicles: **3772**
- Actual X-Ray Ready vehicles: **0**
- Phase 5 new GLBs: **22** (2 real: 1 complete exterior, 1 partial); new bytes: **80175364**
- Phase 5 quality grades: A=1, B=0, C=9, D=12

## Reconciliation

- Authoritative manifest: `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json`
- Manifest vehicles: **1024**; index: **1024**
- Phase 2 report total_records=427 differs from current manifest 1024; current manifest is authoritative and the new records are Phase 3 additions.
- GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json is the authoritative source of truth for the global vehicle collection.
- REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_manifest.json is the preserved 175-record Milestone 2 baseline and is never rewritten by this pipeline.
- ASSET_INDEX.json / README component library is a separate component inventory, not the global complete-vehicle collection.
- data/collection/index.json, data/vehicles/index.json and data/iran_vehicles/index.json are the separate project catalog/photo collection sources used for catalog matching.
- Old release assets global-vehicle-glb-v1, real-vehicle-glb-v1 and global-vehicle-glb-v2 are preserved and never overwritten; Phase 3 uses a new release tag.
- Phase 5 preserves the previous 1017 records unchanged and adds 22 new GLB records; all earlier release tags are preserved and the new release tag is global-vehicle-glb-v5.

## Real headless-browser rendering test

- Status: **passed**; vehicle: `real-github-rohitnivale-3d-sports-car-2014-lamborghini-veneno-roadster`; asset: `GLOBAL-GITHUB_ROHITNIVALE_3D_SPORTS_CAR-2014_LAMBORGHINI_VENENO_ROADSTER`
- Viewer: loaded=**True**, WebGL context lost=**False**, rendered triangles=**370356**, unique colours=**108**, non-blank pixels=**6170**
- Garage: loaded=**True**, WebGL context lost=**False**, rendered triangles=**386896**, unique colours=**125**, non-blank pixels=**6076**
- Chromium loaded the real Phase 5 release GLB URL through the viewer GLTFLoader and garage GLTFLoader and rendered it; screenshots were saved to /tmp/phase5_browser_viewer.png and /tmp/phase5_browser_garage.png.

## Remaining limitations

- Remaining missing vehicles: 3772 of 4138 catalog entries still have no acquired real GLB; catalog coverage is not complete.
- Vehicle counts are not the success evidence: 22 Phase 5 record(s) carry triangle/mesh-count, bounding-box and strict-check evidence; the rest of the evidence is the per-record strict checks, mechanical completeness and licence records.
- Unknown/unverified licences: 74 assets remain in UNKNOWN_OR_UNVERIFIED; commercial use is never assumed.
- Actual X-Ray Ready vehicles: 0; separated mechanical assembly with rig verification is still required, so no model is marked X-Ray Ready.
- Missing generations/facelifts: 191 potential gaps; 3319 catalog entries lack generation metadata and 4042 lack a model year.
- Blocked/deferred sources: 19 source checks documented (Sketchfab/Poly Pizza/account-gated archives, FBX converter, ArnayG/redline JS shapes, OCTAVE multipart rigs, yassinsolim models not committed, ErfanMo77 1.3 GB bundle deferred, NHTSA catalog-only).
- The KhronosGroup/glTF-Sample-Assets vehicle samples are generic sample assets (never real production vehicles), and no incomplete model is marked Complete.
- No headless renderer is available in the standard-library acquisition pipeline, so generated thumbnails are deterministic metadata cards (SVG), not ray-traced preview renders.
- Archive-derived records keep the archive URL and archive entry; if GitHub removes a release asset, the release copy in its versioned release remains the verified source.
- pedrosoandre/carros GLBs are modified originals (gltf-transform weld/simplify/prune and meshopt compression); the modification notice from LICENSE-3D-MODELS.md is recorded with every carros record, and some cars.json model labels are the source's own descriptive names, not verified OEM trim names.
- Most bulk library cars are single-mesh decimated exports, so strict named body/wheel part checks fail honestly: they count as real production vehicles with GLBs but as Partial production vehicles unless strict Complete exterior checks pass.
- NHTSA vPIC returned 31 error(s) in this run; cached catalog data was retained and HTTP 403 is source health, not missing coverage.
- Headless-browser rendering passed in Chromium for viewer and garage on real-github-rohitnivale-3d-sports-car-2014-lamborghini-veneno-roadster (viewer triangles=370356, garage triangles=386896); it tested a real Phase 5 release GLB, and physical-device mobile rendering remains an external device check.

## Required 10 reports

- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_FINAL_COMPLETION_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_VEHICLE_COVERAGE_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_BRAND_COVERAGE_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_GENERATION_COVERAGE_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_SOURCE_DISCOVERY_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_BULK_ACQUISITION_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_GLB_QUALITY_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_LICENCE_CLASSIFICATION_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_FAILED_ACQUISITION_REPORT.md`
- `GLOBAL_VEHICLE_ASSETS/REPORTS/PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md`

## Evidence

- CI run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51352006700
- Release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Commit SHA: `21b9fcde2a5d298d8a675e96b9f9271bf0d8a8d7`
- Preview: https://aipetros-car-4nm2--preview.freemilk.app
- Browser check JSON: `GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_browser_check.json`
- Machine-readable evidence: `GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase5_report.json`, `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json`, `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json`
