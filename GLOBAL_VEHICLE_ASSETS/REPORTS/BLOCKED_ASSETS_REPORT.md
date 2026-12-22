# Blocked Assets Report

Generated: 2026-12-22T19:28:58Z

This report lists sources/assets that could not be obtained or verified, with the exact reason. Blocked assets are NOT missing coverage; a missing catalog entry and a blocked source are separate.

- Blocked source rows documented: **14**
- Missing catalog entries with no acquired GLB: **3964** of **4138** (these are unacquired catalog entries, not blocked sources)

## Blocked or inaccessible sources

| Source | Kind | Status | Exact reason / evidence |
| --- | --- | --- | --- |
| nhtsa_vpic | catalog_only_source | blocked_http_403_or_catalog_only | NHTSA vPIC is a catalog metadata source; it does not host downloadable GLBs. HTTP 403 responses are recorded as source health and never as missing coverage. |
| sketchfab | account_gated_asset_library | blocked_login_required | Public Sketchfab API is used for metadata only; downloading the original GLB requires an authenticated session, so models are not counted as acquired. |
| poly-pizza | asset_library | blocked_api_key_required | Bulk models need an API key or manual download; no unauthenticated acquisition adapter exists in this standard-library pipeline. |
| free3d | account_gated_asset_library | blocked_login_and_licence_checks | Account login and per-model licence checks are required before downloading and redistributing. |
| grabcad | account_gated_asset_library | blocked_login_and_licence_checks | Engineer/community CAD downloads need login and often have per-model terms; not acquired. |
| blend-swap | account_gated_asset_library | blocked_login_required | Login is required to download blends; conversion of blends is also outside the stdlib converter. |
| cgtrader-turbosquid | commercial_marketplace | blocked_paid_or_login | Commercial marketplaces require purchase or an account; licence terms are per asset. |
| arnayg-redline-js | javascript_shape_catalogue | blocked_js_geometry_not_exported | 53 real manufacturer names are JavaScript shape definitions; no exported GLB is present and executing the geometry builder is not a reliable standard-library conversion. Remains queued, not counted. |
| tevy-dev-stale-v2 | cc0_generic_source | blocked_stale_urls | Four previously recorded /v2/lod0.glb URLs returned HTTP 404; the current lod0.glb URL pattern was used for the remaining tevy models. Those four rejected stale candidates are not missing coverage. |
| noidex0-fh6-model-tools | converter_tools_no_bundled_models | blocked_external_game_files | The repository converts Forza Horizon 6 car models when the game files are supplied; it contains no bundled model binaries and the game files are not redistributable here. |
| salochi-oth-car-toolkit | converter_tools_no_bundled_models | blocked_external_game_files | The repo contains Blender/Python conversion tools and profiles (4Runner, Tacoma, Baja Bug) but no GLB/glTF/OBJ/STL files are bundled in the tree. |
| joegaffey-car-model-workbench | browser_model_workbench | blocked_no_bundled_model_blobs | The workbench imports/edits user car meshes and stores model versions in its own store; no static model file is present in the repository tree. |
| babylonjs-assets-car | generic_asset_library | blocked_unverified_real_identity | meshes/car.glb exists under the CC BY 4.0 asset library, but the model is a demo car whose make/model/real-production identity is not established; it is not counted as a real production vehicle. |
| fbx-format | unsupported_format | blocked_converter_limitation | The standard-library converter supports GLB, glTF, OBJ and STL only. Binary FBX candidates are queued; no fake GLB is generated from FBX. |

## Known blocked artifacts and limitations

- `ArnayG/redline`: 53 real manufacturer names exist as JavaScript shape definitions, not exported GLBs; no verified GLB conversion is counted.
- Sketchfab original downloads: public API works for metadata/thumbnails, but original GLB downloads require authentication; no model is counted without an unauthenticated download.
- Poly Pizza: bulk acquisition needs an API key; no unauthenticated model is counted.
- Free3D, GrabCAD, Blend Swap, CGTrader, TurboSquid: login/purchase and per-asset licence checks remain external.
- Four stale `tevy.dev/v2/lod0.glb` candidates returned HTTP 404; the now-published `lod0.glb` URL was used for the acquired tevy models and the stale rejections stay in source health, not missing coverage.
- FBX candidates: the stdlib converter does not reliably convert binary FBX; candidates stay queued rather than receiving a fake GLB.
- `noidex0/fh6-model-tools`: conversion tools only; Forza Horizon 6 game files are required and are not bundled/redistributable here.
- `Salochi/oth-car-toolkit`: conversion tools/profiles only; no GLB/glTF/OBJ/STL files are bundled in the tree.
- `joegaffey/car-model-workbench`: browser model editor; no static model blobs in the repository.
- `BabylonJS/Assets` `meshes/car.glb`: CC BY 4.0 generic demo car; real make/model identity is not established, so it is not counted as a real production vehicle.
- `KhronosGroup/glTF-Sample-Assets` `ToyCar`: CC0 generic toy car; already acquired as GENERIC, not counted as real.
- NHTSA vPIC: catalog metadata only; HTTP 403/errors are recorded as source health, never as missing coverage.

## Rejected downloads/conversions recorded in the registry

| Source | Candidate | Status | Reason |
| --- | --- | --- | --- |
| tevy-dev | covered-freight-wagon | download_failed | download failed: HTTP 404 for https://tevy.dev/models/covered-freight-wagon/v2/lod0.glb |
| tevy-dev | frontier-wagon-wheel | download_failed | download failed: HTTP 404 for https://tevy.dev/models/frontier-wagon-wheel/v2/lod0.glb |
| tevy-dev | rail-tank-wagon | download_failed | download failed: HTTP 404 for https://tevy.dev/models/rail-tank-wagon/v2/lod0.glb |
| tevy-dev | truck-stop-canopy | download_failed | download failed: HTTP 404 for https://tevy.dev/models/truck-stop-canopy/v2/lod0.glb |

## Not blocked but still missing

3964 catalog vehicle entries have no acquired real GLB. They are listed in `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_missing.json` and `MISSING_VEHICLE_GENERATIONS_REPORT.md` and are not counted as covered.
