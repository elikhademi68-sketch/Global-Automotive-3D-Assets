# Global Source Health Report

Generated: 2026-12-22T12:31:51Z

## Policy

- HTTP 403, timeouts and rate limits are source-health events, never missing coverage.
- NHTSA vPIC catalog requests use retries and a persistent cache; cached makes/models are preserved.
- Unknown licensing is a separate `UNKNOWN_OR_UNVERIFIED` group and never assumed permitted.
- Catalog cache stats: `{"hits": 1, "misses": 0, "makes_cached": 195, "model_cache_entries": 195}`
- HTTP 403 observed in this run: **True**

## Sources

| Source | Health | 403 observed | Treated as missing | Candidates | Acquired | Rejected | Evidence |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| ibnuyahya-pack1 | ok | False | False | 37 | 37 | 0 | CREDITS.md gives each row's own licence; acquired rows are re-used and not re-downloaded. |
| ibnuyahya-pack2 | ok | False | False | 40 | 40 | 0 | CREDITS.md gives each row's own licence; acquired rows are re-used and not re-downloaded. |
| ahnuchen-auto-atlas | ok | False | False | 1 | 1 | 0 | ahnuchen/auto-atlas src/data/models.ts declares the Tesla Model 3 2018 model CC BY 4.0 and links the Sketchfab source; repository README lists the same model. |
| kayquer-rally-cars | ok | False | False | 89 | 89 | 0 | All 89 are fictional low-poly rally cars; classified CONCEPT_VEHICLE, never counted as real production vehicles. |
| github-jeanpx-glb-cars | ok | False | False | 4 | 3 | 0 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-harmasctl-3dmodel-car | ok | False | False | 2 | 2 | 0 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-sebastianvasquezechavarria1234-car-showcase-3d-three-js | ok | False | False | 1 | 1 | 0 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-moizahmad418-aventador-3d-configurator | ok | False | False | 1 | 1 | 0 | Repository LICENSE is MIT, but README credits tf3dm.com for the model; per-model asset licence is not established, so it stays UNKNOWN_OR_UNVERIFIED. GitHub API license: MIT; LICENSE file(s): LICENSE. |
| github-guoxk-me-car-model | ok | False | False | 1 | 1 | 0 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| github-adambit27-3d-ferrari-spyder-car-model-glb | ok | False | False | 1 | 1 | 0 | Per-asset licence has not been established from a licence file or a README licence statement; kept in UNKNOWN_OR_UNVERIFIED. GitHub API license: none; LICENSE file(s): none. |
| arnayg-redline | ok | False | False | 0 | 0 | 0 | README/tree list real manufacturer low-poly car shapes built in JavaScript; no exported GLB files and no licence statement observed. |
| touhid-shooter-asset-library | ok | False | False | 24 | 24 | 0 | Repository README/LICENSE states CC0; models are generic low-poly game assets, not real production vehicles. |
| tevy-dev | ok | False | False | 50 | 2 | 48 | tevy.dev README: Models CC0 1.0 for any use. |
| khronos-gltf-sample-assets | ok | False | False | 1 | 1 | 0 | Models/ToyCar/LICENSE.md: all model files are CC0-1.0; metadocumentation is CC-BY-4.0; this model is a Toy Car, generic, not a real production vehicle. |
| github-noidex0-fh6-model-tools | ok | False | False | 0 | 0 | 0 | GitHub API license: NOASSERTION; LICENSE files in tree: LICENSE. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-bomberman30-advance3d-for-cardputer-zero | ok | False | False | 0 | 0 | 0 | GitHub API reports repository license MIT; tree contains LICENSE. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-joegaffey-car-model-workbench | ok | False | False | 0 | 0 | 0 | GitHub API reports repository license Apache-2.0; tree contains LICENSE-APACHE, LICENSE-MIT. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-salochi-oth-car-toolkit | ok | False | False | 0 | 0 | 0 | GitHub API reports repository license MIT; tree contains LICENSE. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-koenhendriks-tesla-model-extractor | ok | False | False | 0 | 0 | 0 | GitHub API license: NOASSERTION; LICENSE files in tree: LICENSE. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-kayquer-kit-cidade-lowpoly | ok | False | False | 1 | 1 | 0 | GitHub API reports repository license CC0-1.0; tree contains LICENSE. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-lingziyu186-coder-tidal-drive | ok | False | False | 0 | 0 | 0 | GitHub API license: NOASSERTION; LICENSE files in tree: LICENSE.md, LICENSE_SCOPE.md. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-tiagoagueda-opengfx3d | ok | False | False | 3 | 3 | 0 | GitHub API license: NOASSERTION; LICENSE files in tree: LICENSE. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-lincheoll-3d-card-generator | ok | False | False | 0 | 0 | 0 | GitHub API reports repository license MIT; tree contains LICENSE. Repository-level license is used as per-file evidence for this discovered GLB. |
| github-supercar3d-supercar-3d-asssets | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: advanced/ferrari/Purosangue-2023/license.txt, advanced/lamborghini/lanzador-2023/license.txt, advanced/mclaren/elva-2021/license.txt, basic/bmw/m2/license.txt, basic/bmw/m3/license.txt, basic/bmw/m4/license.txt, basic/bmw/m5/license.txt, basic/ferrari/F1-2019/license.txt, basic/ferrari/P45/license.txt, basic/ferrari/Purosangue-2023/license.txt, basic/ferrari/SF90-2023/license.txt, basic/ferrari/cilindri/license.txt, basic/ferrari/f40/license.txt, basic/ferrari/f430/license.txt, basic/ferrari/f488/license.txt, basic/ferrari/f812/license.txt, basic/ferrari/laferrari/license.txt, basic/ferrari/roma-2020/license.txt, basic/ferrari/sf90/license.txt, basic/ferrari/sp38/license.txt, basic/lamborghini/aventador/license.txt, basic/lamborghini/estoque-2008/license.txt, basic/lamborghini/ferzor/license.txt, basic/lamborghini/gallardo/license.txt, basic/lamborghini/huracan/license.txt, basic/lamborghini/lanzador-2023/license.txt, basic/lamborghini/revuelto/license.txt, basic/lamborghini/temerario/license.txt, basic/lamborghini/urus-2019/license.txt, basic/lamborghini/urus-2025/license.txt, basic/mclaren/570s-2016/license.txt, basic/mclaren/artura-2023/license.txt, basic/mclaren/elva-2021/license.txt, basic/mclaren/f1lm/license.txt, basic/mclaren/gt-2020/license.txt, basic/porsche/nine11/license.txt. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-bagiolanang7890-sketch-supercar-3d-assets | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-abhiraj747singh-geargrab | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-gundlururajasekhar-raja-3d-car-race-game | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-coopercodes-bmwglb | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-hadikachmar-bmwm3glb | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-khushveer007-bmw-m70b50-engine-explorer | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-crimson-coral-x-handtrack-3d-showroom | ok | False | False | 0 | 0 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| github-12goodmorning98-png-stickman-3d-demo | ok | False | False | 1 | 1 | 0 | GitHub API license: none; LICENSE files in tree: none. Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial. |
| nhtsa_vpic | degraded | True | False | 4138 | 0 | 0 | NHTSA vPIC API is used for vehicle catalog metadata only; HTTP 403 is a source-health error, not missing coverage. |
| cadusr-obd-car-models | ok | False | False | 175 | 175 | 0 | Record-level licence evidence preserved from the previous manifest. |

## Errors observed

- `nhtsa_vpic`: GULLWING INTERNATIONAL MOTORS, LTD.: invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)
- `nhtsa_vpic`: PHOENIX SPORTS CARS, INC.: invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)
- `nhtsa_vpic`: CREATIVE COACHWORKS INC.: invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)
- `nhtsa_vpic`: WESTFALL MOTORS CORP.: invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)
- `nhtsa_vpic`: SF MOTORS INC.: invalid JSON: Unexpected UTF-8 BOM (decode using utf-8-sig): line 1 column 1 (char 0)
- `nhtsa_vpic`: SHELBY: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/SHELBY?format=json
- `nhtsa_vpic`: FISKER: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/FISKER?format=json
- `nhtsa_vpic`: RIMAC: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/RIMAC?format=json
- `nhtsa_vpic`: ZOOX: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/ZOOX?format=json
- `nhtsa_vpic`: ECOCAR: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/ECOCAR?format=json
- `nhtsa_vpic`: SUPERCAR SYSTEM: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/SUPERCAR%20SYSTEM?format=json
- `nhtsa_vpic`: RUF: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/RUF?format=json
- `nhtsa_vpic`: KINDIG: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/KINDIG?format=json
- `nhtsa_vpic`: SSC NORTH AMERICA: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/SSC%20NORTH%20AMERICA?format=json
- `nhtsa_vpic`: BALLISTIC: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/BALLISTIC?format=json
- `nhtsa_vpic`: MEYERS MANX: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/MEYERS%20MANX?format=json
- `nhtsa_vpic`: 1955 CUSTOM BELAIR: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/1955%20CUSTOM%20BELAIR?format=json
- `nhtsa_vpic`: ELKINGTON: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/ELKINGTON?format=json
- `nhtsa_vpic`: MK SPORTSCARS: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/MK%20SPORTSCARS?format=json
- `nhtsa_vpic`: SHAY REPRODUCTION: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/SHAY%20REPRODUCTION?format=json
- `nhtsa_vpic`: DELOREAN: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/DELOREAN?format=json
- `nhtsa_vpic`: CLENET COACHWORKS: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/CLENET%20COACHWORKS?format=json
- `nhtsa_vpic`: CHECKER: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/CHECKER?format=json
- `nhtsa_vpic`: BERTONE: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/BERTONE?format=json
- `nhtsa_vpic`: CAMELOT: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/CAMELOT?format=json
- `nhtsa_vpic`: ZEEKR: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/ZEEKR?format=json
- `nhtsa_vpic`: BACKDRAFT: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/BACKDRAFT?format=json
- `nhtsa_vpic`: FALCON MOTORS: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/FALCON%20MOTORS?format=json
- `nhtsa_vpic`: MAYHEM AUTOWORKZ: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/MAYHEM%20AUTOWORKZ?format=json
- `nhtsa_vpic`: RENAULT: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/RENAULT?format=json
- `nhtsa_vpic`: HEDLEY STUDIOS: HTTP 403 for https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/HEDLEY%20STUDIOS?format=json

## Rate-limit/retry handling

The pipeline uses bounded retries with backoff, a 7-day response cache for NHTSA makes/models,
and never marks a 403 response as evidence that a model does not exist. Source health is re-checked on every run.
