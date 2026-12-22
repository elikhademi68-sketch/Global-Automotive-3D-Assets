# REAL_VEHICLE_ASSETS

Milestone 2 puts **real, brand-specific car GLB files** in the project. Every
file is downloaded from a real source, its upstream SHA-256 is verified, the
GLB container is parsed, the model is classified and its licence and source are
recorded. No placeholder GLB is created and no model is marked **X-Ray Ready**
in this milestone.

## Layout

```text
REAL_VEHICLE_ASSETS/
├── PASSENGER_CARS/<BRAND>/<MODEL>/<BRAND_MODEL_YEAR_VARIANT>.glb
├── SPORTS_CARS/...
├── SUV_OFFROAD/...
├── ELECTRIC_HYBRID/...
├── CLASSIC_CARS/...
├── COMMERCIAL_VEHICLES/...
├── HEAVY_VEHICLES/...
├── IRAN_MARKET/
│   ├── IMPORTED/<BRAND>/<MODEL>/...
│   ├── IRAN_KHODRO/
│   ├── SAIPA/
│   ├── BAHMAN/
│   ├── KERMAN_MOTOR/
│   └── MODIRAN_KHODRO/
├── PARTIAL_VEHICLE_MODELS/<CATEGORY>/<BRAND>/<MODEL>/...
├── THUMBNAILS/<FILENAME>.jpg
├── MANIFESTS/
│   ├── real_vehicle_manifest.json
│   ├── real_vehicle_index.json
│   ├── acquisition_sources.json
│   ├── vehicles/<vehicle_id>.json
│   └── garage/<asset_id>.json
└── REPORTS/
    ├── MILESTONE_2_REPORT.md
    ├── downloaded_sources.md
    ├── licence_report.json
    ├── coverage_report.json
    ├── quality_report.json
    ├── incomplete_models_report.json
    ├── validation_report.json
    ├── release_asset_manifest.json
    ├── release_upload_files.json
    └── source_inventory.json
```

Files are placed under a category folder; a **Partial Vehicle Model** goes
under `PARTIAL_VEHICLE_MODELS/` and is never counted as Complete. The standard
filename is `BRAND_MODEL_YEAR_VARIANT.glb` (for example
`BMW_M3_1986_E30.glb`); `YEAR_UNKNOWN` or `UNSPECIFIED` is recorded instead of
inventing a year or trim.

## Source and licence policy

- Source: the public [`cadusr/obd-car-models`](https://github.com/cadusr/obd-car-models)
  catalogue of real-brand car GLBs, with each entry's own Sketchfab source page,
  author, licence and SHA-256. Its README states the models are third-party CC
  BY / CC BY-SA / CC0 / CC BY-NC / CC BY-NC-SA models adapted for mobile use.
- Only licences that allow redistribution are acquired: **CC-BY-4.0**,
  **CC-BY-SA-4.0**, **CC0-1.0**, **CC-BY-NC-4.0** and **CC-BY-NC-SA-4.0**.
  The two non-commercial variants are explicitly recorded with
  `commercial_use_allowed: false`; CC BY / CC BY-SA / CC0 allow commercial use.
  Unknown licensing is never assumed permitted.
- CC BY, CC BY-SA and CC BY-NC models keep their attribution; CC BY-SA and
  CC BY-NC-SA also keep their share-alike terms, and CC BY-NC / CC BY-NC-SA are
  non-commercial only. Each record states the licence, licence URL, author and
  original source page. CC0 models do not require attribution.
- A real Sketchfab preview thumbnail is downloaded through the public Sketchfab
  API when available and stored under `THUMBNAILS/`; it is a preview of the
  downloaded model, not a replacement for the GLB.

## Classification

| Class | Meaning |
| --- | --- |
| `A_complete` / Complete Vehicle Model | SHA-256 verified, valid GLB, usable geometry (`>= 1000` triangles) and a plausible car bounding box. |
| `B_partial` / Partial Vehicle Model | Valid real GLB, but too few triangles or an implausible/missing bounding box; stored separately and never counted Complete. |
| `C_rejected` | Corrupt, mismatched, unknown-licence, unsupported or duplicate entry; recorded in `rejected` / `duplicates`, never counted Complete. |

Complete means validated full-car geometry. **X-Ray Ready stays false**: the
interior, engine, gearbox, chassis, suspension, brakes, wheels, cooling,
exhaust and electrical parts are not separated yet. That is Milestone 3 work.

## Storage and GitHub limits

- Every valid GLB and thumbnail is uploaded as a GitHub Release asset; the
  record's `asset_url` is the stable link the viewer and garage use.
- A representative subset is also committed directly under
  `REAL_VEHICLE_ASSETS/` within the inline byte budget (default 45 MiB); larger
  files stay as Release assets, so the repository is not filled with hundreds
  of megabytes of binaries.
- A rerun reuses every valid manifest record (and verifies an inline file's
  SHA-256) and does not download the same GLB again.

## Viewer and Garage

- `viewer/index.html` reads `MANIFESTS/real_vehicle_index.json` in addition to
  `data/collection/index.json`; a real model is listed as `GLB only`, loads via
  `asset_url` first, and shows its real source thumbnail when available.
- `garage/index.html` reads the same index and uses the per-vehicle detail file
  in `MANIFESTS/garage/`. No customization roles are claimed: its
  `supported_feature_count` is `0` until separable mesh roles are verified.
- Neither page claims compatibility or fitment from a name.

## Commands

The GitHub Actions workflow `.github/workflows/real_vehicle_acquisition.yml`
runs the acquisition on pushes to the workstream branch or by manual dispatch:

```bash
python3 07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_real_vehicles.py \
  --release-tag real-vehicle-glb-v1 \
  --existing-release-assets-file /tmp/existing_release_assets.txt
python3 07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_real_acquisition.py --write
python3 -m unittest tests.test_real_vehicle_acquisition -v
```

Use `--inventory-only` to list the upstream licence-eligible candidates and
their total size without downloading a model. `validate_real_acquisition.py`
is the dedicated CI stage for the whole real-vehicle registry.
