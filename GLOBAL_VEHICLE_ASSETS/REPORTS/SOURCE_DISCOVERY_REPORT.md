# Source Discovery Report

Generated: 2026-12-23T00:36:48Z

## Source families explored

| Family | Sources checked | Outcome |
| --- | --- | --- |
| A. GitHub Repository Mining | GitHub repository search, recursive trees, forks/collections, source repos | Bulk libraries and dynamic candidates acquired/recorded |
| B. Open Game Asset Mining | OpenX Assets, OCTAVE, Nordschleife Racer, open-source simulator repos | OpenX release archive acquired; OCTAVE/Nordschleife documented |
| C. Public 3D Model Archives | Sketchfab, Poly Pizza, Khronos glTF Sample Assets, public licences | Sketchfab-derived bulk libraries acquired; login/API-key archives documented blocked |
| D. Automotive Community Repositories | GitHub vehicle-configurator/modding/simulator repositories | Curated and dynamic repositories checked; real/generic classified with evidence |
| E. Bulk Archive Discovery | GitHub release GLB ZIPs, bulk submodules, multi-car repositories | pedrosoandre/carros 532-car library and OpenX release ZIP processed |

- Raw candidates discovered: **569**
- Curated verified candidates: **1** curated repository candidate(s); bulk library candidates: **531**; release archive candidates: **37**
- Bulk carros candidates: **531**
- OpenX release archive candidates: **37**
- Curated coopercodes candidates: **1**
- Dynamic GitHub candidates: **0**
- GitHub repository queries logged: **21**
- Source health rows: **91**
- Blocked source rows: **19** (documented in the Source health table below; never counted as missing coverage)
Unknown licensing stays in UNKNOWN_OR_UNVERIFIED; commercial use is never assumed.
- Dynamic discovery error: `None`

## Automated search queries

- `bulk GitHub repository queries: pedrosoandre/carros (cars.json + assets), vevalabs/openx-assets (latest release openx-assets-glb.zip), coopercodes/bmwGLB (tree + GLB)` — error: `None` — repositories: pedrosoandre/carros, vevalabs/openx-assets, coopercodes/bmwGLB
- `ferrari glb` — error: `None` — repositories: kaqo2023-design/ferrari_812_gts.glb, Dcode9/apex-gt-photoreal
- `lamborghini glb` — error: `None` — repositories: wprsly/Lamborghini-Huracan-Twin-Turbo-.glb
- `porsche glb` — error: `None` — repositories: GundluruRajasekhar/RAJA-3D-CAR-RACE-GAME
- `bmw glb` — error: `None` — repositories: HadiKachmar/bmwm3glb, khushveer007/bmw-m70b50-engine-explorer
- `mercedes benz glb` — error: `None` — repositories: OBDb/Mercedes-Benz-GLB-250, ZYAN-cyber-debug/mercedes-benz-glb-200
- `audi glb` — error: `None` — repositories: 4H1DSRY/blender-repro-audit, rohitchauhanaz/AudiGLB
- `tesla glb` — error: `None` — repositories: koenhendriks/tesla-model-extractor
- `toyota glb` — error: `None` — repositories: infomelodymaker-star/2018Toyota_LandCruiser_VR-v1, roeannenchiero-oss/toyota_bz4x.glb-2-
- `honda glb` — error: `None` — repositories: Buusted/Glb
- `nissan glb` — error: `None` — repositories: mohanadalsa296-cloud/Nissan.glb, mohanadalsa296-cloud/Niissan.glb
- `mustang glb` — error: `None` — repositories: none
- `corvette glb` — error: `None` — repositories: webnix-technologygroup/coervette-stingray
- `ford glb` — error: `None` — repositories: nicolas-found42/carmodels
- `chevrolet glb` — error: `None` — repositories: none
- `volkswagen glb` — error: `None` — repositories: mohanadalsa296-cloud/Volkswagengolf.glb
- `real car glb` — error: `None` — repositories: m-ahmad-butt/Augmented-Reality-PortfolioCard
- `real vehicle glb` — error: `None` — repositories: none
- `car glb model` — error: `None` — repositories: noidex0/fh6-model-tools, bomberman30/Advance3D-for-Cardputer-Zero
- `vehicle glb model` — error: `None` — repositories: lingziyu186-coder/Tidal-drive
- `car 3d model glb` — error: `None` — repositories: lincheoll/3d-card-generator

## Source health

| Source | Kind | Health | Candidates found | Acquired | Evidence |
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
| github-supercar3d-supercar-3d-asssets | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: advanced/ferrari/Purosangue-2023/license.txt, advanced/lamborghini/lanzador-2023/license.txt, advanced/mclaren/elva-2021/license.txt, basic/bmw/m2/license.txt, basic/bmw/m3/license.txt, basic |
| github-bagiolanang7890-sketch-supercar-3d-assets | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-abhiraj747singh-geargrab | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-gundlururajasekhar-raja-3d-car-race-game | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-coopercodes-bmwglb | github_curated_real_vehicle_glb | ok | 1 | 1 | coopercodes/bmwGLB README: '"BMW M4 Competition M Package" by SR.T Performance is licensed under Creative Commons Attribution (http://creativecommons.org/licenses/by/4.0/). The README and Sketchfab source URL are the licence evidence. |
| github-hadikachmar-bmwm3glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-khushveer007-bmw-m70b50-engine-explorer | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-crimson-coral-x-handtrack-3d-showroom | github_discovery | ok | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-12goodmorning98-png-stickman-3d-demo | github_discovery | ok | 1 | 1 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| nhtsa_vpic | catalog_only_source | blocked_http_403_or_catalog_only | 0 | 0 | NHTSA vPIC is a catalog metadata source; it does not host downloadable GLBs. HTTP 403 responses are recorded as source health and never as missing coverage. |
| cadusr-obd-car-models | existing_manifest_source | ok | 175 | 175 | Record-level licence evidence preserved from the previous manifest. |
| github-mrdoob-threejs | github_explicit_real_model | ok | 0 | 1 | three.js LICENSE (MIT) https://github.com/mrdoob/three.js/blob/dev/LICENSE covers the repository; examples/webgl_materials_car.html explicitly says 'Ferrari 458 Italia model by vicent091036' and credits the Sketchfab model. Per-model licenc |
| github-esmailkeyhan24-car-showroom-3d | github_manual_unknown_license | ok | 0 | 3 | No repository LICENSE and no model licence file for model/207; the repository README describes a virtual car showroom with GLTF models but states no per-asset licence. Recorded as UNKNOWN_OR_UNVERIFIED; commercial use is not assumed. |
| github-crazycompanyinc-nexus-3d-showcase | github_stated_cc_attribution_vehicle | ok | 0 | 1 | index.html footer says 'Models from Sketchfab (CC Attribution)' and the CTA says 'All Models Free on Sketchfab' and 'Download the models directly from Sketchfab (CC Attribution)'. The exact CC-BY version and per-model Sketchfab source page  |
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
| github-obdb-mercedes-benz-glb-250 | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence CC-BY-SA-4.0; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-zyan-cyber-debug-mercedes-benz-glb-200 | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-4h1dsry-blender-repro-audit | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-rohitchauhanaz-audiglb | github_phase3_discovery | degraded | 0 | 0 | repository tree could not be read |
| github-infomelodymaker-star-2018toyota-landcruiser-vr-v1 | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-roeannenchiero-oss-toyota-bz4x-glb-2 | github_phase3_discovery | degraded | 0 | 0 | repository tree could not be read |
| github-buusted-glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-mohanadalsa296-cloud-nissan-glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-mohanadalsa296-cloud-niissan-glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-manashwebdev-mustang | github_phase3_discovery | ok | 1 | 1 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-webnix-technologygroup-coervette-stingray | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-nicolas-found42-carmodels | github_phase3_discovery | degraded | 0 | 0 | repository tree could not be read |
| github-mohanadalsa296-cloud-volkswagengolf-glb | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-m-ahmad-butt-augmented-reality-portfoliocard | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-rendercodeninja-automotive-configurator | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-jaagrav-raycast-vehicle-engine | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-octopodas-carkit | github_phase3_discovery | ok | 2 | 2 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-teogopk-playing-cards-object-detection | github_phase3_discovery | degraded | 0 | 0 | repository tree could not be read |
| github-leadingindiaai-real-time-multiple-object-detection | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-prcoder-1-atari-sxegs-cartridge | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: NOASSERTION; licence files in tree: LICENSE.md. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-cekuhnen-slipstream | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-tdecker91-card3d | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE, addons/card_3d/LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-emmittpajerski7779-virtual-card-usdt-multimodal-3d-gaming-asset-pipelines-vcc | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-ashwin8332-carhub | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-metasongi-automotive-factory-twin-world | github_phase3_discovery | ok | 1 | 1 | GitHub API repository licence MIT; tree contains LICENSE; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-jaronkbragg7337-spectral-gt-rs | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API licence: NOASSERTION; licence files in tree: LICENSE. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-minaryhub-wind-tunnel-3d | github_phase3_discovery | ok | 1 | 1 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-coffeeeeffoc-carding-car-assets | github_phase3_discovery | ok | 4 | 1 | GitHub API licence: none; licence files in tree: none. Per-asset licence not verified; kept in UNKNOWN_OR_UNVERIFIED and commercial use is never assumed. |
| github-zuujis-cc0-free-game-assets-cars | github_phase3_discovery | ok_candidate_only_no_vehicle_file_matched | 0 | 0 | GitHub API repository licence CC0-1.0; tree contains LICENSE, LICENSE.txt; persisted per-file evidence. Repository-level licence covers this file and is recorded; any per-model author credit is kept in the record. |
| github-pedrosoandre-carros | github_bulk_real_vehicle_library | ok | 531 | 525 | pedrosoandre/carros README and LICENSE-3D-MODELS.md: the 3D models are CC BY 4.0 (one is CC BY-SA 4.0), filtered through the Sketchfab Data API to licences that allow commercial use and derivative works; CREDITS.md/cars.json carry per-model |
| github-vevalabs-openx-assets | github_release_glb_archive | ok | 37 | 37 | vevalabs/openx-assets README.adoc: all contents including simulation assets are distributed under MPL-2.0 unless otherwise noted; portions of 3D assets are derived from CC BY 4.0. LICENSES/MPL-2.0.txt, LICENSES/CC-BY-4.0.txt and REUSE.toml  |
| erfanmo77-gltf-research-scenes | github_release_zip_scene_bundle | deferred_oversized_release_bundle | 0 | 0 | Release v1.4.0 gltf_research_scenes_glb.zip is 1,324,979,446 bytes (61 GLBs / 31 scenes); its two real production vehicle scenes (bmw-m6 CC0-1.0 and pontiac-gto CC0-1.0) were identified but the 1.3 GB aggregate bundle is deferred from this  |
| robdegeorge-octave | multipart_rigged_vehicle_glbs | blocked_multipart_no_single_complete_glb | 0 | 0 | OCTAVE ships the Jeep TJ and BMW 330i ZHP as multiple part GLBs (body.glb, door_front_left.glb, hood.glb, trunk.glb, wheel_*.glb) plus rig.json; there is no single complete vehicle GLB, and part GLBs are not counted as complete vehicles. |
| yassinsolim-nordschleife-racer | open_source_racing_game | blocked_models_not_committed | 0 | 0 | The repository is the engine source only; its 9 real-car GLB models are third-party Sketchfab meshes loaded at runtime by the live site and are not committed in the repository, so no model is counted as acquired. |
| sketchfab-poly-pizza-etc | public_3d_model_archives | blocked_login_or_api_key | 0 | 0 | Sketchfab original downloads require authentication; Poly Pizza bulk API needs a key; Free3D/GrabCAD/Blend Swap/CGTrader/TurboSquid need login or purchase. Public metadata only is not counted as acquired. |
| nvidia-simready | open_simulation_asset_library | blocked_login_or_licence_checks | 0 | 0 | NVIDIA SimReady asset downloads require an account and per-asset licence checking; no unauthenticated bulk repository was found in this run. |

Unknown licensing is never assumed permitted. Blocked/deferred sources are documented in FAILED_ACQUISITION_REPORT.md and are not counted as missing vehicles.

## CI verification

- CI status: `pending`; run: not provided; commit: `00949fcdb9d968657f60deb2f229864670a6e8ca`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v4

## CI verification

- CI status: `passed`; run: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51209659716; commit: `00949fcdb9d968657f60deb2f229864670a6e8ca`; release: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/tag/global-vehicle-glb-v4
- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 4 release GLB in Chromium).
