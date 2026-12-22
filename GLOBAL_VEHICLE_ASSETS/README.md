# GLOBAL_VEHICLE_ASSETS

Phase 2 expansion layer on top of the preserved 175 Milestone 2 real vehicles.
It combines multiple licensed and unverified sources, builds a worldwide vehicle
discovery catalog, and writes the required global reports and Viewer/Garage index.

- Existing `REAL_VEHICLE_ASSETS/` files and metadata are preserved unchanged.
- The previous 342-record global manifest is preserved; Phase 2 writes a snapshot
  `MANIFESTS/global_phase2_previous_manifest.json` and never rewrites old record
  file facts. Old Release assets stay under `global-vehicle-glb-v1` and
  `real-vehicle-glb-v1`.
- New Phase 2 GLBs are uploaded as GitHub Release assets under the NEW versioned
  release `global-vehicle-glb-v2`; the central manifest records each `asset_url`
  and SHA-256. Old releases are never overwritten.
- New assets are not committed directly into the git tree.
- The staged, resumable pipeline is
  `07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase2.py`
  (`discover → identify → license → acquire → convert → dedupe → validate →
  classify → index → release → report → finalize`). Each stage is independently
  executable and idempotent.
- `GENERIC_VEHICLE` and `CONCEPT_VEHICLE` entries are kept separate from real
  production vehicles and never counted as real.
- Real vehicles are `COMPLETE_REAL_VEHICLE` only after strict geometry, body,
  wheels/tires, exterior, texture/material, scale and render-budget checks; all
  other real vehicles are `PARTIAL_REAL_VEHICLE` with their missing checks listed.
- Strict licence groups are `COMMERCIAL_ALLOWED`, `NON_COMMERCIAL_ONLY` and
  `UNKNOWN_OR_UNVERIFIED`. Unknown licensing is never assumed permitted:
  `commercial_use_allowed` and `redistribution_allowed` stay null.
- `x_ray_ready` is false for every entry until parts are actually separated.
- The automated workflow is `.github/workflows/global_vehicle_acquisition.yml`;
  it runs weekly and on dispatch/push, reuses records already present, verifies
  Release assets, validates the registry and runs tests. HTTP 403 from NHTSA vPIC
  is recorded as source health, never as missing coverage.
- Viewer and Garage read `MANIFESTS/global_vehicle_index.json`; Phase 2 adds body
  style, polygon range, quality grade, strict licence group, model/generation
  search, pagination/lazy thumbnails and error/loading status.

## Required reports

- [GLOBAL_VEHICLE_DISCOVERY_REPORT.md](REPORTS/GLOBAL_VEHICLE_DISCOVERY_REPORT.md)
- [GLOBAL_VEHICLE_ACQUISITION_REPORT.md](REPORTS/GLOBAL_VEHICLE_ACQUISITION_REPORT.md)
- [GLOBAL_VEHICLE_COVERAGE_REPORT.md](REPORTS/GLOBAL_VEHICLE_COVERAGE_REPORT.md)
- [GLOBAL_VEHICLE_MISSING_MODELS.md](REPORTS/GLOBAL_VEHICLE_MISSING_MODELS.md)
- [GLOBAL_GLB_QUALITY_REPORT.md](REPORTS/GLOBAL_GLB_QUALITY_REPORT.md)
- [GLOBAL_LICENSE_REPORT.md](REPORTS/GLOBAL_LICENSE_REPORT.md)
- [GLOBAL_DUPLICATE_REPORT.md](REPORTS/GLOBAL_DUPLICATE_REPORT.md)
- [GLOBAL_SOURCE_HEALTH_REPORT.md](REPORTS/GLOBAL_SOURCE_HEALTH_REPORT.md)
- [GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md](REPORTS/GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md)

Machine-readable manifests: `MANIFESTS/global_vehicle_manifest.json`,
`global_vehicle_index.json`, `global_vehicle_catalog.json`,
`global_vehicle_missing.json`, `global_asset_sources.json`,
`global_license_registry.json`, `global_phase2_checkpoint.json` and the Phase 2
stage files; validation: `REPORTS/global_validation_report.json` and
`REPORTS/global_phase2_validation_report.json`.
