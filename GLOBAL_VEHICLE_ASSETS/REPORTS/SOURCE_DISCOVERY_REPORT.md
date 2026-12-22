# Source Discovery Report

Generated: 2026-12-22T19:18:42Z

## Phase 3 discovery execution

- Raw candidates discovered: **6**
- Curated verified candidates: **5**
- Dynamic GitHub candidates: **1**
- Source checks/source-health rows: **55**
- GitHub repository queries logged: **8**
- Blocked source rows documented: **14**
- Dynamic discovery error: `None`

Discovery is automated: curated repository adapters were verified from their trees, README/LICENSE text and model pages; broader GitHub repository search ran for real vehicle GLB/glTF/OBJ/STL candidates. Discovery does not stop on unknown licensing: those candidates are kept and marked UNKNOWN_OR_UNVERIFIED.

## Queries and repositories

- Query `car glb model` — error: `None` — repositories: noidex0/fh6-model-tools, bomberman30/Advance3D-for-Cardputer-Zero, joegaffey/car-model-workbench
- Query `vehicle glb model` — error: `None` — repositories: koenhendriks/tesla-model-extractor, lingziyu186-coder/Tidal-drive
- Query `car 3d model glb` — error: `None` — repositories: lincheoll/3d-card-generator
- Query `supercar glb` — error: `None` — repositories: supercar3d/supercar_3D_asssets, bagiolanang7890-sketch/supercar-3d-assets, abhiraj747singh/GearGrab
- Query `ferrari glb` — error: `None` — repositories: kaqo2023-design/ferrari_812_gts.glb, Dcode9/apex-gt-photoreal
- Query `lamborghini glb` — error: `None` — repositories: wprsly/Lamborghini-Huracan-Twin-Turbo-.glb, akshaygadadharan/apex-loop-racing
- Query `porsche glb` — error: `None` — repositories: GundluruRajasekhar/RAJA-3D-CAR-RACE-GAME
- Query `bmw glb` — error: `None` — repositories: coopercodes/bmwGLB, HadiKachmar/bmwm3glb, khushveer007/bmw-m70b50-engine-explorer, Crimson-Coral-X/handtrack-3d-showroom

## Source health and candidates

| Source | Kind | Health | Candidates | Acquired | Error/evidence |
| --- | --- | --- | ---: | ---: | --- |
| ibnuyahya-pack1 | existing_vehicle_pack | ok | 37 | 37 | CREDITS.md gives each row's own licence; acquired rows are re-used and not re-downloaded. |
| ibnuyahya-pack2 | existing_vehicle_pack | ok | 40 | 40 | CREDITS.md gives each row's own licence; acquired rows are re-used and not re-downloaded. |
| ahnuchen-auto-atlas | existing_single_asset | ok | 1 | 1 | ahnuchen/auto-atlas src/data/models.ts declares the Tesla Model 3 2018 model CC BY 4.0 and links the Sketchfab source; repository README lists the same model. |
| kayquer-rally-cars | fictional_low_poly_pack | ok | 89 | 89 | All 89 are fictional low-poly rally cars; classified CONCEPT_VEHICLE, never counted as real production vehicles. |
| github-jeanpx-glb-cars | github_manual_unknown_license | ok | 4 | 3 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-harmasctl-3dmodel-car | github_manual_unknown_license | ok | 2 | 2 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-sebastianvasquezechavarria1234-car-showcase-3d-three-js | github_manual_unknown_license | ok | 1 | 1 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-moizahmad418-aventador-3d-configurator | github_manual_unknown_license | ok | 1 | 1 | Repository LICENSE is MIT, but README credits tf3dm.com for the model; per-model asset licence is not established, so it stays UNKNOWN_OR_UNVERIFIED. GitHub API license: MIT; LICENSE file(s): LICENSE. |
| github-guoxk-me-car-model | github_manual_unknown_license | ok | 1 | 1 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-adambit27-3d-ferrari-spyder-car-model-glb | github_manual_unknown_license | ok | 1 | 1 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| arnayg-redline | javascript_shape_catalogue | ok | 0 | 0 | README/tree list real manufacturer low-poly car shapes built in JavaScript; no exported GLB files and no licence statement observed. |
| touhid-shooter-asset-library | cc0_generic_low_poly_library | ok | 24 | 24 | Repository README/LICENSE states CC0; models are generic low-poly game assets, not real production vehicles. |
| tevy-dev | cc0_generic_vehicles | ok | 45 | 46 | tevy.dev README: Models CC0 1.0 for any use. |
| khronos-gltf-sample-assets | cc0_gltf_sample_asset | ok | 1 | 1 | Models/ToyCar/LICENSE.md: all model files are CC0-1.0; metadocumentation is CC-BY-4.0; this model is a Toy Car, generic, not a real production vehicle. |
| github-noidex0-fh6-model-tools | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: NOASSERTION; licence files in tree: LICENSE. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-bomberman30-advance3d-for-cardputer-zero | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-joegaffey-car-model-workbench | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence Apache-2.0; tree contains LICENSE-APACHE, LICENSE-MIT; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-salochi-oth-car-toolkit | github_discovery | ok | 0 | 0 | GitHub API reports repository license MIT; tree contains LICENSE. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-koenhendriks-tesla-model-extractor | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: NOASSERTION; licence files in tree: LICENSE. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-kayquer-kit-cidade-lowpoly | github_discovery | ok | 1 | 1 | GitHub API reports repository license CC0-1.0; tree contains LICENSE. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-lingziyu186-coder-tidal-drive | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: NOASSERTION; licence files in tree: LICENSE.md, LICENSE_SCOPE.md. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-tiagoagueda-opengfx3d | github_discovery | ok | 3 | 3 | GitHub API license: NOASSERTION; LICENSE files in tree: LICENSE. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-lincheoll-3d-card-generator | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-supercar3d-supercar-3d-asssets | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: advanced/ferrari/Purosangue-2023/license.txt, advanced/lamborghini/lanzador-2023/license.txt, advanced/mclaren/elva-2021/license.txt, basic/bmw/m2/license.txt, basic/bmw/m3/license.txt, basic/bmw/m4/license.txt, basic/bmw/m5/license.txt, basic/ferrari/F1-2019/license.txt, basic/ferrari/P45/license.txt, basic/ferrari/Purosangue-2023/license.txt, basic/ferrari/SF90-2023/license.txt, basic/ferrari/cilindri/license.txt, basic/ferrari/f40/license.txt, basic/ferrari/f430/license.txt, basic/ferrari/f488/license.txt, basic/ferrari/f812/license.txt, basic/ferrari/laferrari/license.txt, basic/ferrari/roma-2020/license.txt, basic/ferrari/sf90/license.txt, basic/ferrari/sp38/license.txt, basic/lamborghini/aventador/license.txt, basic/lamborghini/estoque-2008/license.txt, basic/lamborghini/ferzor/license.txt, basic/lamborghini/gallardo/license.txt, basic/lamborghini/huracan/license.txt, basic/lamborghini/lanzador-2023/license.txt, basic/lamborghini/revuelto/license.txt, basic/lamborghini/temerario/license.txt, basic/lamborghini/urus-2019/license.txt, basic/lamborghini/urus-2025/license.txt, basic/mclaren/570s-2016/license.txt, basic/mclaren/artura-2023/license.txt, basic/mclaren/elva-2021/license.txt, basic/mclaren/f1lm/license.txt, basic/mclaren/gt-2020/license.txt, basic/porsche/nine11/license.txt. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-bagiolanang7890-sketch-supercar-3d-assets | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-abhiraj747singh-geargrab | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-gundlururajasekhar-raja-3d-car-race-game | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-coopercodes-bmwglb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-hadikachmar-bmwm3glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-khushveer007-bmw-m70b50-engine-explorer | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-crimson-coral-x-handtrack-3d-showroom | github_discovery | ok | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-12goodmorning98-png-stickman-3d-demo | github_discovery | ok | 1 | 1 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| nhtsa_vpic | catalog_only_source | blocked_http_403_or_catalog_only | 0 | 0 | NHTSA vPIC is a catalog metadata source; it does not host downloadable GLBs. HTTP 403 responses are recorded as source health and never as missing coverage. |
| cadusr-obd-car-models | existing_manifest_source | ok | 175 | 175 | Record-level licence evidence preserved from the previous manifest. |
| github-mrdoob-threejs | github_explicit_real_model | ok | 1 | 1 | three.js LICENSE (MIT) https://github.com/mrdoob/three.js/blob/dev/LICENSE covers the repository; examples/webgl_materials_car.html explicitly says 'Ferrari 458 Italia model by vicent091036' and credits the Sketchfab model. Per-model licence is not separately stated, so the repository MIT licence is the recorded evidence. |
| github-esmailkeyhan24-car-showroom-3d | github_manual_unknown_license | ok | 3 | 3 | No repository LICENSE and no model licence file for model/207; the repository README describes a virtual car showroom with GLTF models but states no per-asset licence. Recorded as UNKNOWN_OR_UNVERIFIED; commercial use is not assumed. |
| github-crazycompanyinc-nexus-3d-showcase | github_stated_cc_attribution_vehicle | ok | 1 | 1 | index.html footer says 'Models from Sketchfab (CC Attribution)' and the CTA says 'All Models Free on Sketchfab' and 'Download the models directly from Sketchfab (CC Attribution)'. The exact CC-BY version and per-model Sketchfab source page are not linked for skyline.glb; recorded as CC-BY-4.0 with attribution required. |
| github-kaqo2023-design-ferrari-812-gts-glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-dcode9-apex-gt-photoreal | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-wprsly-lamborghini-huracan-twin-turbo-glb | github_phase3_discovery | degraded | 0 | 0 | repository tree could not be read |
| github-akshaygadadharan-apex-loop-racing | github_phase3_discovery | ok | 1 | 1 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| sketchfab | account_gated_asset_library | blocked_login_required | 0 | 0 | Public Sketchfab API is used for metadata only; downloading the original GLB requires an authenticated session, so models are not counted as acquired. |
| poly-pizza | asset_library | blocked_api_key_required | 0 | 0 | Bulk models need an API key or manual download; no unauthenticated acquisition adapter exists in this standard-library pipeline. |
| free3d | account_gated_asset_library | blocked_login_and_licence_checks | 0 | 0 | Account login and per-model licence checks are required before downloading and redistributing. |
| grabcad | account_gated_asset_library | blocked_login_and_licence_checks | 0 | 0 | Engineer/community CAD downloads need login and often have per-model terms; not acquired. |
| blend-swap | account_gated_asset_library | blocked_login_required | 0 | 0 | Login is required to download blends; conversion of blends is also outside the stdlib converter. |
| cgtrader-turbosquid | commercial_marketplace | blocked_paid_or_login | 0 | 0 | Commercial marketplaces require purchase or an account; licence terms are per asset. |
| arnayg-redline-js | javascript_shape_catalogue | blocked_js_geometry_not_exported | 0 | 0 | 53 real manufacturer names are JavaScript shape definitions; no exported GLB is present and executing the geometry builder is not a reliable standard-library conversion. Remains queued, not counted. |
| tevy-dev-stale-v2 | cc0_generic_source | blocked_stale_urls | 0 | 0 | Four previously recorded /v2/lod0.glb URLs returned HTTP 404; the current lod0.glb URL pattern was used for the remaining tevy models. Those four rejected stale candidates are not missing coverage. |
| noidex0-fh6-model-tools | converter_tools_no_bundled_models | blocked_external_game_files | 0 | 0 | The repository converts Forza Horizon 6 car models when the game files are supplied; it contains no bundled model binaries and the game files are not redistributable here. |
| salochi-oth-car-toolkit | converter_tools_no_bundled_models | blocked_external_game_files | 0 | 0 | The repo contains Blender/Python conversion tools and profiles (4Runner, Tacoma, Baja Bug) but no GLB/glTF/OBJ/STL files are bundled in the tree. |
| joegaffey-car-model-workbench | browser_model_workbench | blocked_no_bundled_model_blobs | 0 | 0 | The workbench imports/edits user car meshes and stores model versions in its own store; no static model file is present in the repository tree. |
| babylonjs-assets-car | generic_asset_library | blocked_unverified_real_identity | 0 | 0 | meshes/car.glb exists under the CC BY 4.0 asset library, but the model is a demo car whose make/model/real-production identity is not established; it is not counted as a real production vehicle. |
| khronos-toycar | generic_sample_asset | generic_not_real | 0 | 0 | CC0 ToyCar is a generic toy car, not a real production vehicle; the generic ToyCar GLB was already acquired and classified as GENERIC, never inflating real coverage. |
| fbx-format | unsupported_format | blocked_converter_limitation | 0 | 0 | The standard-library converter supports GLB, glTF, OBJ and STL only. Binary FBX candidates are queued; no fake GLB is generated from FBX. |

Unknown licensing is never assumed permitted. Sources blocked by login, API key, unavailable game files, missing conversion support or unverified real identity are listed in BLOCKED_ASSETS_REPORT.md; they are not treated as missing coverage.
