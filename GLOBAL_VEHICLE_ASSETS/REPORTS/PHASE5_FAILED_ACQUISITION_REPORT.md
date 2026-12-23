# Failed Acquisition Report — Phase 5

Generated: 2026-12-23T13:45:42Z

Nothing unsupported or unavailable is silently discarded: failed acquisitions are not silently discarded either and keep their exact reason. A failed acquisition is not counted as an acquired GLB; blocked/deferred sources are not counted as missing vehicles.

- Failed acquisitions total (all recorded rejections): **4**; download failures: **4**
- Phase 5 rejected/failed: **0**; Phase 5 download failures: **0**
- Duplicate rejections: **13** (Phase 5: 6)

## Phase 5 failed or rejected candidates

No Phase 5 candidate failed download/conversion/validation in this run.

## Phase 5 duplicate candidates

| Source | Candidate | Duplicate of | Reason |
| --- | --- | --- | --- |
| github-pedrosoandre-carros | renault-duster | real-renault-duster | near_identical_geometry_and_identity |
| github-pedrosoandre-carros | land-rover-range-rover-velar | real-landrover-range-rover-velar | near_identical_geometry_and_identity |
| github-pedrosoandre-carros | mitsubishi-l200 | real-mitsubishi-l200 | near_identical_geometry_and_identity |
| github-pedrosoandre-carros | ford-edge | real-ford-edge | near_identical_geometry_and_identity |
| github-pedrosoandre-carros | chevrolet-celta | real-gm-celta | near_identical_geometry_and_identity |
| github-pedrosoandre-carros | renault-kwid | real-renault-kwid | near_identical_geometry_and_identity |

## Blocked or deferred sources (exact reasons)

| Source | Status | Reason |
| --- | --- | --- |
| nhtsa_vpic | blocked_http_403_or_catalog_only | NHTSA vPIC is a catalog metadata source; it does not host downloadable GLBs. HTTP 403 responses are recorded as source health and never as missing coverage. |
| sketchfab | blocked_login_required | Public Sketchfab API is used for metadata only; downloading the original GLB requires an authenticated session, so models are not counted as acquired. |
| poly-pizza | blocked_api_key_required | Bulk models need an API key or manual download; no unauthenticated acquisition adapter exists in this standard-library pipeline. |
| free3d | blocked_login_and_licence_checks | Account login and per-model licence checks are required before downloading and redistributing. |
| grabcad | blocked_login_and_licence_checks | Engineer/community CAD downloads need login and often have per-model terms; not acquired. |
| blend-swap | blocked_login_required | Login is required to download blends; conversion of blends is also outside the stdlib converter. |
| cgtrader-turbosquid | blocked_paid_or_login | Commercial marketplaces require purchase or an account; licence terms are per asset. |
| arnayg-redline-js | blocked_js_geometry_not_exported | 53 real manufacturer names are JavaScript shape definitions; no exported GLB is present and executing the geometry builder is not a reliable standard-library conversion. Remains queued, not counted. |
| tevy-dev-stale-v2 | blocked_stale_urls | Four previously recorded /v2/lod0.glb URLs returned HTTP 404; the current lod0.glb URL pattern was used for the remaining tevy models. Those four rejected stale candidates are not missing coverage. |
| noidex0-fh6-model-tools | blocked_external_game_files | The repository converts Forza Horizon 6 car models when the game files are supplied; it contains no bundled model binaries and the game files are not redistributable here. |
| salochi-oth-car-toolkit | blocked_external_game_files | The repo contains Blender/Python conversion tools and profiles (4Runner, Tacoma, Baja Bug) but no GLB/glTF/OBJ/STL files are bundled in the tree. |
| joegaffey-car-model-workbench | blocked_no_bundled_model_blobs | The workbench imports/edits user car meshes and stores model versions in its own store; no static model file is present in the repository tree. |
| babylonjs-assets-car | blocked_unverified_real_identity | meshes/car.glb exists under the CC BY 4.0 asset library, but the model is a demo car whose make/model/real-production identity is not established; it is not counted as a real production vehicle. |
| fbx-format | blocked_converter_limitation | The standard-library converter supports GLB, glTF, OBJ and STL only. Binary FBX candidates are queued; no fake GLB is generated from FBX. |
| erfanmo77-gltf-research-scenes | deferred_oversized_release_bundle | Release v1.4.0 gltf_research_scenes_glb.zip is 1,324,979,446 bytes (61 GLBs / 31 scenes); its two real production vehicle scenes (bmw-m6 CC0-1.0 and pontiac-gto CC0-1.0) were identified but the 1.3 GB aggregate bundle is deferred from this run and not counted as acquired. |
| robdegeorge-octave | blocked_multipart_no_single_complete_glb | OCTAVE ships the Jeep TJ and BMW 330i ZHP as multiple part GLBs (body.glb, door_front_left.glb, hood.glb, trunk.glb, wheel_*.glb) plus rig.json; there is no single complete vehicle GLB, and part GLBs are not counted as complete vehicles. |
| yassinsolim-nordschleife-racer | blocked_models_not_committed | The repository is the engine source only; its 9 real-car GLB models are third-party Sketchfab meshes loaded at runtime by the live site and are not committed in the repository, so no model is counted as acquired. |
| sketchfab-poly-pizza-etc | blocked_login_or_api_key | Sketchfab original downloads require authentication; Poly Pizza bulk API needs a key; Free3D/GrabCAD/Blend Swap/CGTrader/TurboSquid need login or purchase. Public metadata only is not counted as acquired. |
| nvidia-simready | blocked_login_or_licence_checks | NVIDIA SimReady asset downloads require an account and per-asset licence checking; no unauthenticated bulk repository was found in this run. |

## Recorded prior rejections kept as source health

- `tevy-dev/covered-freight-wagon` — download failed: HTTP 404 for https://tevy.dev/models/covered-freight-wagon/v2/lod0.glb
- `tevy-dev/frontier-wagon-wheel` — download failed: HTTP 404 for https://tevy.dev/models/frontier-wagon-wheel/v2/lod0.glb
- `tevy-dev/rail-tank-wagon` — download failed: HTTP 404 for https://tevy.dev/models/rail-tank-wagon/v2/lod0.glb
- `tevy-dev/truck-stop-canopy` — download failed: HTTP 404 for https://tevy.dev/models/truck-stop-canopy/v2/lod0.glb

## CI verification

- CI status: `pending`; run: not provided; commit: `b90459d333ee793ea0f1b4e5daff07c6f6f3ef07`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51347108309; commit: `b90459d333ee793ea0f1b4e5daff07c6f6f3ef07`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v5
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).
