# Global Vehicle Discovery Report

Generated: 2026-12-22T14:41:01Z

- Raw candidates discovered: **252**
- Source checks recorded: **32**
- Phase 2 identified candidates: **44**
- Phase 2 candidates skipped as already present: **208**
- Phase 2 new records acquired: **85**
- New real vehicles: **9**; new generic: **76**; new concept: **0**

## Adapters and sources

- `ibnuyahya-pack1` — existing_vehicle_pack; licence: per_model_known; candidates: 37
- `ibnuyahya-pack2` — existing_vehicle_pack; licence: per_model_known; candidates: 40
- `ahnuchen-auto-atlas` — existing_single_asset; licence: known; candidates: 1
- `kayquer-rally-cars` — fictional_low_poly_pack; licence: known; candidates: 89
- `github-jeanpx-glb-cars` — github_manual_unknown_license; licence: unknown; candidates: 4
- `github-harmasctl-3dmodel-car` — github_manual_unknown_license; licence: unknown; candidates: 2
- `github-sebastianvasquezechavarria1234-car-showcase-3d-three-js` — github_manual_unknown_license; licence: unknown; candidates: 1
- `github-moizahmad418-aventador-3d-configurator` — github_manual_unknown_license; licence: unknown; candidates: 1
- `github-guoxk-me-car-model` — github_manual_unknown_license; licence: unknown; candidates: 1
- `github-adambit27-3d-ferrari-spyder-car-model-glb` — github_manual_unknown_license; licence: unknown; candidates: 1
- `arnayg-redline` — javascript_shape_catalogue; licence: unknown; candidates: 0
- `touhid-shooter-asset-library` — cc0_generic_low_poly_library; licence: known; candidates: 24
- `tevy-dev` — cc0_generic_vehicles; licence: known; candidates: 45
- `khronos-gltf-sample-assets` — cc0_gltf_sample_asset; licence: known; candidates: 1
- `github-noidex0-fh6-model-tools` — github_discovery; licence: unknown; candidates: 0
- `github-bomberman30-advance3d-for-cardputer-zero` — github_discovery; licence: known; candidates: 0
- `github-joegaffey-car-model-workbench` — github_discovery; licence: known; candidates: 0
- `github-salochi-oth-car-toolkit` — github_discovery; licence: known; candidates: 0
- `github-koenhendriks-tesla-model-extractor` — github_discovery; licence: unknown; candidates: 0
- `github-kayquer-kit-cidade-lowpoly` — github_discovery; licence: known; candidates: 1
- `github-lingziyu186-coder-tidal-drive` — github_discovery; licence: unknown; candidates: 0
- `github-tiagoagueda-opengfx3d` — github_discovery; licence: unknown; candidates: 3
- `github-lincheoll-3d-card-generator` — github_discovery; licence: known; candidates: 0
- `github-supercar3d-supercar-3d-asssets` — github_discovery; licence: unknown; candidates: 0
- `github-bagiolanang7890-sketch-supercar-3d-assets` — github_discovery; licence: unknown; candidates: 0
- `github-abhiraj747singh-geargrab` — github_discovery; licence: unknown; candidates: 0
- `github-gundlururajasekhar-raja-3d-car-race-game` — github_discovery; licence: unknown; candidates: 0
- `github-coopercodes-bmwglb` — github_discovery; licence: unknown; candidates: 0
- `github-hadikachmar-bmwm3glb` — github_discovery; licence: unknown; candidates: 0
- `github-khushveer007-bmw-m70b50-engine-explorer` — github_discovery; licence: unknown; candidates: 0
- `github-crimson-coral-x-handtrack-3d-showroom` — github_discovery; licence: unknown; candidates: 0
- `github-12goodmorning98-png-stickman-3d-demo` — github_discovery; licence: unknown; candidates: 1

## Automated search queries logged

- `car glb model` — repositories: 4; error: None
- `vehicle glb model` — repositories: 4; error: None
- `car 3d model glb` — repositories: 1; error: None
- `supercar glb` — repositories: 3; error: None
- `porsche glb` — repositories: 1; error: None
- `bmw glb` — repositories: 4; error: None
- `ferrari glb` — repositories: 2; error: None

## Additional global discovery evidence

- GitHub repository queries in base discovery: **10**
- Hugging Face datasets returned: **2**
- Sketchfab downloadable car total: **None**
- Wikimedia Commons hits: **0**

## Candidate queue and notes

- `ArnayG/redline` — discovered_not_acquired: 53 real manufacturer names are JavaScript shape definitions, not exported GLBs; licence not stated and executing JS geometry builders is not a reliable standard-library conversion.
- `iruizsalinas/tevy` — acquired_via_tevy_dev_catalogue: README says models are CC0 1.0 for any use and assets are published on tevy.dev (not in git); vehicle-like slugs are acquired from the pinned v2 lod0.glb URLs.
- `Touhid-HZ/shooter-asset-library` — acquired_generic_subset: CC0 library; vehicle-like GLBs are acquired as GENERIC_VEHICLE, never counted as real production vehicles.
- `arnayg-redline-notes` — queue: Coverage queue item: converting JavaScript car shapes to verified GLBs needs an evidence-preserving converter; remains a documented gap.
- `tevy-dev` — discovered_and_acquired_subset: All models are CC0 1.0; vehicle-like slugs from the sitemap are acquired with pinned v2 lod0.glb URLs; generic, not real.
- `KhronosGroup/glTF-Sample-Assets` — acquired_single_generic_asset: ToyCar model files are CC0-1.0 per Models/ToyCar/LICENSE.md; generic toy car, not real.
- `github dynamic discovery` — queue: Additional repositories discovered through GitHub search are queued and acquired only when license and vehicle evidence pass; coverage queue remains open.

## Coverage-driven queue

The acquisition queue is driven by catalog coverage gaps: every acquired real make/model removes a
matching catalog entry from the missing list; failed or 403 requests stay in source health, not as
missing coverage. The remaining gap count is reported in `GLOBAL_VEHICLE_MISSING_MODELS.md`.
