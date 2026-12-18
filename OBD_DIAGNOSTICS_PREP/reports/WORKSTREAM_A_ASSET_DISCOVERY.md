# Workstream A — Automotive Visual Asset Library report

Workstream: A (visual asset discovery/index).
Evidence date: 2026-12-18.
Dataset: [`../data/workstream_a/asset_index.json`](../data/workstream_a/asset_index.json)
Source register: [`../data/source_manifest.json`](../data/source_manifest.json)
Builder: [`../tools/build_workstream_a_index.py`](../tools/build_workstream_a_index.py)

## What this report is

A diagnostic-focused index of the existing automotive 3D asset library, plus a small set
of newly **discovered** candidates that were not downloaded. It does not run an
acquisition, does not add files to the library and does not claim any compatibility.
All "acquired" records are existing files already validated in this repository; their
fields are copied from committed `metadata.json` files.

## Coverage of existing stored assets

Counts are read from the generated `README.md` status table and `data/components/*.json`
on 2026-12-18.

| Diagnostic group | Repo categories | Stored assets |
| --- | --- | ---: |
| Complete vehicle GLBs | Complete_Vehicles | 709 |
| Engine, ignition and transmission | Engine_Components, Transmission_Components | 188 |
| Sensors, ECU and electrical | Sensors_And_Electronics, Electrical_Components | 35 |
| Fuel and cooling | Fuel_System, Cooling_System | 40 |
| Brake and suspension | Braking_Components, Suspension_Components | 82 |
| **Diagnostic-relevant total** | | **1,054** |

Ignition parts (spark plugs) and air filters live under Engine_Components and are
already counted in the 139 Engine_Components assets that make up the 188
engine/transmission row; they are not double-counted in the fuel/cooling row.

Breakdown by repo category: Complete_Vehicles 709 · Engine_Components 139 ·
Transmission_Components 49 · Sensors_And_Electronics 6 · Fuel_System 16 · Cooling_System 24 ·
Braking_Components 38 · Suspension_Components 44 · Electrical_Components 29. These
categories include ignition parts under Engine_Components (spark plugs) and ECU modules
under both Sensors_And_Electronics (6 Kayquer low-poly levels) and Electrical_Components
(SimReady engine control modules).

The full existing-library per-asset index is **not** pasted into this report. The
builder script scans every `metadata.json` under the listed roots and writes
`asset_index.full.json` (not committed by default) without downloading or re-hashing
anything:

```bash
python3 OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py
```

The script was written for this workstream but could not be executed in this phone
environment; the committed `asset_index.json` is a curated priority index, not script
output.

## Priority acquired records (existing in repo)

These 14 records are copied from real committed metadata. They cover every requested
asset group.

| Asset id | Category | Licence | Class | Compatibility | SHA-256 (first 12) | Validation |
| --- | --- | --- | --- | --- | --- | --- |
| G3D-KHRONOS-CARCONCEPT-001 | Complete_Vehicles | CC-BY-4.0 | C | C | `c272098089d7` | valid |
| G3D-MINT-GEN-SEDAN-AI-001 | Complete_Vehicles | CC0-1.0 | D | C | `6c892347e483` | valid |
| G3D-MINT-COMP-BOXER-ENGINE | Engine_Components | CC0-1.0 | D | C | `1891dd85130f` | valid |
| G3D-SIMREADY-ENGINECOMPONENT-SPARK-PLUG-B01 | Engine_Components (ignition) | CC-BY-4.0 | B | C | `51be65212a12` | valid |
| G3D-KAYQUER-CARPARTS-AIR-FILTER-N1 | Engine_Components | CC0-1.0 | D | C | `d3dbe451bcf9` | valid |
| G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N1 | Sensors_And_Electronics | CC0-1.0 | D | C | `eb7d16f5bbf5` | valid |
| G3D-SIMREADY-ELECTRICALSYSTEM-ENGINE-CONTROL-MODULE-A01 | Electrical_Components | CC-BY-4.0 | B | C | `1fa399f5f02c` | valid |
| G3D-SIMREADY-ELECTRICALSYSTEM-ALTERNATOR-A01 | Electrical_Components | CC-BY-4.0 | B | C | `c17d93426346` | valid |
| G3D-MINT-COMP-CAR-BATTERY | Electrical_Components | CC0-1.0 | D | C | `63eda7819c0c` | valid |
| G3D-KAYQUER-CARPARTS-CLUTCH-N1 | Transmission_Components | CC0-1.0 | D | C | `e14d7a2abbc7` | valid |
| G3D-SIMREADY-FUELSYSTEM-FUEL-INJECTOR-A01 | Fuel_System | CC-BY-4.0 | B | C | `2c63d0694e9b` | valid |
| G3D-SIMREADY-COOLINGSYSTEM-THERMOSTAT-A01 | Cooling_System | CC-BY-4.0 | B | C | `48777284c935` | valid |
| G3D-SIMREADY-BRAKESYSTEM-BRAKE-BOOSTER-A01 | Braking_Components | CC-BY-4.0 | B | C | `52fcab81317a` | valid |
| G3D-SIMREADY-SUSPENSION-COILOVER-FRONT-REMOTERESERVOIR-B01 | Suspension_Components | CC-BY-4.0 | B | C | `038f4a7643e9` | valid |

Full SHA-256 values, source URLs, creators, dimensions/scale notes and metadata paths
are in the dataset. All compatibility states are C (no OEM fitment evidence); no
compatible vehicles are documented for these records. SimReady dimensions are
quantization-space bounds (`quantized_bounds: true`) and must be dequantized before
measuring; SimReady files require `EXT_meshopt_compression`, `EXT_texture_webp` and
`KHR_mesh_quantization`.

## Discovered candidates (not acquired)

| Candidate | Group | Source | Licence status | Format | SHA-256 | Validation |
| --- | --- | --- | --- | --- | --- | --- |
| Toy Car | Complete vehicle | KhronosGroup/glTF-Sample-Assets `Models/ToyCar` | CC0-1.0 (README) | GLB | null | not_downloaded |
| Gearbox Assy | Transmission | KhronosGroup/glTF-Sample-Models 2.0/GearboxAssy | unverified (README has no licence statement) | legacy glTF sample | null | not_downloaded |
| 2 Cylinder Engine | Engine | KhronosGroup/glTF-Sample-Models 2.0/2CylinderEngine | unverified (README has no licence statement) | legacy glTF sample | null | not_downloaded |
| Sketchfab search: engine assembly | Engine/transmission | Sketchfab search link | per-model unverified | varies | null | not_downloaded |
| Sketchfab search: engine control unit ECU | Sensors/ECU | Sketchfab search link | per-model unverified | varies | null | not_downloaded |
| Sketchfab search: mass air flow sensor | Sensors | Sketchfab search link | per-model unverified | varies | null | not_downloaded |
| Sketchfab search: coilover suspension | Suspension | Sketchfab search link | per-model unverified | varies | null | not_downloaded |
| Sketchfab search: brake caliper | Braking | Sketchfab search link | per-model unverified | varies | null | not_downloaded |

None of these was downloaded, hashed or validated. They are not counted in the 1,054
acquired assets. `candidates_acquired_by_this_workstream` is 0; `new_files_downloaded`
is 0.

## Prioritisation

1. Complete vehicles: already stored, validated, reusable. The Khronos concept car has
   97 named parts and pivots for interactive use; the Mint generic sedan is a single-mesh
   proxy. Neither is a production-vehicle or OBD-compatible model.
2. Engine/transmission, ECU/sensors, fuel/ignition/cooling, brake/suspension and
   electrical: the repo already has class B SimReady measured generic parts and class D
   low-poly components. These are the reusable visual illustrations for Workstream C.
3. Missing component groups from the existing library (from
   `reports/phase5/MISSING_ASSETS_REPORT.md`) are still missing, e.g. a dedicated O2
   sensor, MAF sensor, knock sensor, ECT/IAT sensor and wheel-speed sensor model.
   Sketchfab search links are recorded as discovery candidates only.

## Limitations / honesty notes

- No new GLB was downloaded, parsed or hashed by this workstream; validation statuses
  in acquired records are existing repository statuses.
- `data/components/Complete_Vehicles.json` reports `asset_count: 0` in this commit even
  though the README reports 709 complete vehicles under `05_GLB_ASSETS/Complete_Vehicles/`;
  the index uses the README/validate count and the actual metadata tree, and records
  this discrepancy.
- No asset has vehicle compatibility evidence (all state C). The component map in
  Workstream C is visual only.
- The Khronos legacy sample READMEs for GearboxAssy and 2CylinderEngine do not state a
  licence; they must not be treated as CC0/CC BY until checked.
- The full-library builder script has not been executed here; its output will differ in
  record count because it walks all existing metadata files.

## Sources

- `OBD_DIAGNOSTICS_PREP/data/source_manifest.json` (`src-repo-asset-manifest`,
  `src-khronos-carconcept-readme`, `src-khronos-toycar-readme`,
  `src-khronos-sample-models-gearbox-readme`, `src-khronos-sample-models-2cylinder-readme`,
  `src-mint-catalog`, `src-kayquer-repo`, `src-nvidia-simready-codepawl`,
  `src-sketchfab-search`).
- Existing repository metadata files listed in `metadata_path` of each record.
