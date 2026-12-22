# Global Automotive 3D Assets

An organised, verifiable database of 3D automotive assets for every vehicle —
built to power interactive 3D vehicle visualisation, X-Ray views, exploded views,
component identification, repair and maintenance guidance, diagnostics and
technical education.

**Honesty first.** Every stored file is traceable to a real source with a recorded
licence. The statistics below are regenerated from the files themselves by
`07_TOOLS_AND_CONVERSION/Validation/validate_repo.py --write`, so they cannot
inflate.

![Validate assets](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/workflows/validate.yml/badge.svg)

## Current library status

<!-- STATS:START -->

| Metric | Value |
| --- | ---: |
| Stored 3D assets | **1446** |
| Complete vehicles | 709 |
| Individual components | 737 |
| CAD assemblies / exploded views | 0 |
| In git tree / GitHub Release assets / external links | 834 / 612 / 0 |
| Total size of stored files | 725,376,916 bytes (about 725.4 MB) |
| Total triangles | 82,127,062 |
| Assets with commercial use permitted | 1446 |
| Licence mix | CC-BY-4.0: 343, CC0-1.0: 1103 |
| Accuracy classes | B: 329, C: 26, D: 1091 |
| Categories populated | 18 |
| Vehicle catalog records | 13 |
| Vehicles with brand-verified assets | 0 |

| Component category | Assets |
| --- | ---: |
| Braking_Components | 38 |
| Chassis_Components | 21 |
| Complete_Vehicles | 709 |
| Cooling_System | 24 |
| Electrical_Components | 29 |
| Engine_Components | 139 |
| Exhaust_System | 24 |
| Exterior_Components | 96 |
| Fasteners_And_Small_Parts | 19 |
| Fuel_System | 16 |
| HVAC_System | 10 |
| Interior_Components | 28 |
| Sensors_And_Electronics | 6 |
| Steering_Components | 18 |
| Suspension_Components | 44 |
| Transmission_Components | 49 |
| Wheels_And_Tires | 170 |
| Workshop_Equipment | 6 |

<!-- STATS:END -->

* Per-asset table (generated): [08_DOCUMENTATION/ASSET_TABLE.md](08_DOCUMENTATION/ASSET_TABLE.md)
* Machine-readable index: [ASSET_INDEX.json](ASSET_INDEX.json)
* Vehicle catalog: [VEHICLE_CATALOG.csv](VEHICLE_CATALOG.csv)
* Last acquisition run (counts of discovered / downloaded / rejected / duplicate / validated): [06_METADATA/Acquisition/acquisition_report.json](06_METADATA/Acquisition/acquisition_report.json)
* Sources, licences and evidence: [06_METADATA/Licensing/license_registry.json](06_METADATA/Licensing/license_registry.json)

### Initial 13 vehicles — status

No brand-verified, redistribution-permitted model exists yet for any of the 13
initial vehicles (BMW X5 2024, Mercedes-Benz E-Class 2024, Toyota Camry 2024,
Hyundai Tucson 2024, Kia Sportage 2024, Porsche Cayenne 2024, Tesla Model Y
2024, Peugeot 206, Peugeot Pars, Samand, Pride, Dena, Shahin). Each has a
generic visual proxy (accuracy class D) and external-only search links. Details:
[`08_DOCUMENTATION/INITIAL_VEHICLES_STATUS.md`](08_DOCUMENTATION/INITIAL_VEHICLES_STATUS.md).

| Vehicle | Folder | Brand-verified | Generic proxy |
| --- | --- | ---: | --- |
| BMW X5 2024 | `01_FOREIGN_VEHICLES/BMW/X5/2024` | 0 | compact-suv, luxury-suv |
| Mercedes-Benz E-Class 2024 | `01_FOREIGN_VEHICLES/Mercedes-Benz/E-Class/2024` | 0 | teal-sedan-car |
| Toyota Camry 2024 | `01_FOREIGN_VEHICLES/Toyota/Camry/2024` | 0 | teal-sedan-car |
| Hyundai Tucson 2024 | `01_FOREIGN_VEHICLES/Hyundai/Tucson/2024` | 0 | compact-suv |
| Kia Sportage 2024 | `01_FOREIGN_VEHICLES/Kia/Sportage/2024` | 0 | compact-suv, luxury-suv |
| Porsche Cayenne 2024 | `01_FOREIGN_VEHICLES/Porsche/Cayenne/2024` | 0 | compact-suv, luxury-suv |
| Tesla Model Y 2024 | `01_FOREIGN_VEHICLES/Tesla/Model_Y/2024` | 0 | white-electric-car |
| Peugeot 206 (1998–2012) | `01_FOREIGN_VEHICLES/Peugeot/206/1998-2012` | 0 | sport-hatchback |
| Peugeot Pars | `02_IRAN_MARKET_VEHICLES/Pars_Khodro/Peugeot_Pars/Year_Unspecified` | 0 | teal-sedan-car |
| Samand | `02_IRAN_MARKET_VEHICLES/Iran_Khodro/Samand/Year_Unspecified` | 0 | teal-sedan-car |
| Pride | `02_IRAN_MARKET_VEHICLES/SAIPA/Pride/Year_Unspecified` | 0 | sport-hatchback |
| Dena | `02_IRAN_MARKET_VEHICLES/Iran_Khodro/Dena/Year_Unspecified` | 0 | teal-sedan-car |
| Shahin | `02_IRAN_MARKET_VEHICLES/SAIPA/Shahin/Year_Unspecified` | 0 | teal-sedan-car |

## Repository map

```
Global-Automotive-3D-Assets/
├── README.md  CONTRIBUTING.md  LICENSE  requirements.txt
├── ASSET_INDEX.json         (generated from every metadata.json)
├── VEHICLE_CATALOG.csv      (generated from 06_METADATA/Models)
├── .github/workflows/
│   ├── validate.yml         (validates every push; regenerates index, catalog, README stats)
│   └── acquire.yml          (downloads, converts, deduplicates and integrates new assets)
├── 01_FOREIGN_VEHICLES/<Brand>/<Model>/<Year>/     15 component folders per vehicle
├── 02_IRAN_MARKET_VEHICLES/<Company>/<Model>/<Year or Year_Unspecified>/
├── 03_GENERIC_AUTOMOTIVE_COMPONENTS/<Category>/<AssetFolder>/   (component payload GLBs, canonical)
├── 04_CAD_ASSETS/{STEP,IGES,STL,OBJ,Other_CAD_Formats}/
├── 05_GLB_ASSETS/
│   ├── Complete_Vehicles/<AssetFolder>/   (complete-vehicle payload GLBs, canonical)
│   ├── Individual_Components/README.md    (pointer table to 03)
│   └── Exploded_Views/README.md
├── 06_METADATA/{Acquisition,Brands,Models,Components,Compatibility,Licensing}/
├── 07_TOOLS_AND_CONVERSION/
│   ├── Acquisition/{acquisition_plan.json,acquire_assets.py}
│   ├── Blender_Scripts/  CAD_Conversion/  Discovery/  GLB_Optimization/  Validation/
└── 08_DOCUMENTATION/
```

**One asset, one folder.** Each asset folder holds `metadata.json`, the asset
itself, a `preview.*` image and (for CC BY assets) the attribution text. No
binary is stored twice.

## Where the assets come from

| Source | What it provides | Licence | Attribution |
| --- | --- | --- | --- |
| KhronosGroup/glTF-Sample-Assets | show-car and demo models | CC0 1.0 / CC BY 4.0 (per model) | per asset |
| mintdotgg/free-3d-models (CC0 catalog) | generic AI-generated cars and car parts | CC0 1.0 | not required |
| kayquer / kkyqr low-poly packs (GitHub) | 190 script-built car parts across 31 part types, plus 153 wheel, tyre and wheel+tyre set models | CC0 1.0 | not required |
| NVIDIA SimReady, GLB mirror `codepawl/simready-glb` (catalogued by 2dto3D and COREVIS) | measured car parts at real-world scale | CC BY 4.0 | NVIDIA + CC BY 4.0 |
| vinish.dev car-parts pack | 12 designed car parts at real-world scale | CC BY 4.0 | vinish.dev |
| Poly Haven (polyhaven.com, public API) | workshop, electrical, HVAC and fuel equipment (multimeter, air compressor, bench vice, tool chest, welding cart, generator, power box, cables, air ducts, jerrycan) | CC0 1.0 | not required |

Probed for candidates but nothing stored yet (counts in
[`06_METADATA/Acquisition/source_probe.json`](06_METADATA/Acquisition/source_probe.json)):
ambientCG (2,062 CC0 materials and 2,959 CC0 3D models), Openverse (CC0 / CC BY
2D images: no OBD-II scanner or ELM327 image found), the Hugging Face dataset
search and the Khronos sample-asset list (157 models, 4 automotive-named).
Sketchfab, TurboSquid, CGTrader, 3D Warehouse, GrabCAD, TraceParts, 3Dfindit and
OEM portals require an account and/or forbid redistributing the files, so they
are recorded as external-only search links on each vehicle record.

## What is *not* in this repository (and why)

* **Brand-verified OEM models** of the 13 initial vehicles — no
  redistribution-permitted, brand-specific file was found, so they are recorded
  as missing with external search links.
* **OEM part numbers and fitment data** — no parts catalogue was searched or
  licensed, so no asset carries one and every stored asset is compatibility
  state C (see `reports/phase5/OEM_CROSS_REFERENCE_REPORT.md`).
* **Engineering CAD (STEP/IGES)** — public CAD catalogues are account-gated or
  redistribution-restricted; nothing was stored (see `04_CAD_ASSETS/README.md`).
* **Cinematic interiors** — only the Khronos concept car has a full interior.
* **A mechanically verified exploded assembly** — the exploded positions are a
  computed radial layout with `mechanical_relationship_claimed: false`.

## NVIDIA assets (Phase 5)

NVIDIA's SimReady set is the one NVIDIA collection that publishes automotive
geometry under a redistribution-permitting licence (CC BY 4.0). The Phase 5
acquisition plan maps the automotive prefixes it had left unclassified —
`engineAssembly_` (V6, V8, V12 and electric engine assemblies),
`wheelAssembly_`, `carFrame_`, `engine_gasket_`, `steering_`, `factory_` and
`hardware_` bolts and brackets, and the automotive service parts inside
`consumable_` (engine and cabin filters, timing and serpentine belts, blade
fuses, bulbs, oil seals, coolant and fuel hoses).

No NVIDIA source is treated as public domain: every SimReady asset is credited
CC BY 4.0 in its own `metadata.json` and in
[`LICENSE-ATTRIBUTION.txt`](LICENSE-ATTRIBUTION.txt). USDCraft-Daily-10K is
Apache 2.0 but holds deformable everyday objects with no vehicle or drivetrain
geometry; SimReady Central's reviewed submissions are robotics and industrial,
and its asset dataset is gated for contributors; the AllSides catalogue,
PhysicalAI-Autonomous-Vehicles and NuRec are non-commercial, gated or sensor
data. Details: [`reports/phase5/NVIDIA_SOURCE_DISCOVERY.md`](reports/phase5/NVIDIA_SOURCE_DISCOVERY.md)
and [`reports/phase5/NVIDIA_LICENCE_AUDIT.md`](reports/phase5/NVIDIA_LICENCE_AUDIT.md).

Every shipped NVIDIA asset is a **measured generic part or assembly** (accuracy
class B): no OEM part number, no fitment and no interchangeability claim, so it
stays compatibility state C. See
[`reports/phase5/PHASE5_MASTER_REPORT.md`](reports/phase5/PHASE5_MASTER_REPORT.md).

## Phase 5 intelligence

`data/` holds the derived Phase 5 intelligence the viewer reads:

| File | What it is |
| --- | --- |
| `data/hierarchy/index.json` | manufacturer → model → generation → year → trim → engine → transmission → categories |
| `data/iran_vehicles/` | 21 Iranian-market vehicle records (identity only where no source is recorded) |
| `data/compatibility/index.json`, `data/compatibility/oem_cross_reference.json` | compatibility states A/B/C and the evidence-checked OEM cross-reference |
| `data/exploded/assemblies.json` | assembly coverage for engine, transmission, suspension, braking, steering, HVAC and electrical |
| `data/discovery/missing_parts_candidates.json` | the SimReady scan for the missing component groups |

Reports: `reports/phase5/`. The viewer adds a hierarchy tree, shareable filter
links, a comparison mode, exploded-view controls and technical / compatibility /
Iranian panels (`reports/phase5/UI_IMPROVEMENTS_REPORT.md`).

## Accuracy classes (short version)

Class reflects engineering fidelity, not render quality: **A** verified
engineering CAD with documented dimensions · **B** manufacturer-grade model ·
**C** detailed visual model · **D** approximate or generic model.
Full definitions: [`08_DOCUMENTATION/ACCURACY_CLASSES.md`](08_DOCUMENTATION/ACCURACY_CLASSES.md).
Every asset's `metadata.json` states its class and the reason.

## Licences

* **3D assets** keep their own licence: CC0 1.0 or CC BY 4.0 (reproduce the
  `attribution_text` from each `metadata.json`).
* **Tooling** (`.github/`, `07_TOOLS_AND_CONVERSION/`): MIT.
* **Documentation, catalog, metadata**: CC BY 4.0.

See [`LICENSE`](LICENSE) and [`06_METADATA/Licensing/license_registry.json`](06_METADATA/Licensing/license_registry.json).

## Phase 6 — interactive 3D garage

[`garage/index.html`](garage/index.html) is an interactive garage simulator on
one standardised room (12 × 18 × 6 m, Y-up, the vehicle at the origin) with 16
configurations — 4 categories (oil change, automotive electrical, mechanical
repair, tuning) × 4 interior designs that differ only in finish, lighting,
furniture and equipment. It loads a vehicle from the collection and customizes
it live: body paint and finish, roof, mirrors, window tint, headlights,
taillights, interior, wheel and tyre replacement (a real component GLB swapped
in at the vehicle's own mesh), spoiler, bumpers, body kit and exhaust, and
suspension height, with saved builds. Open it through a host that serves the
HTML as a page, for example
`https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/main/garage/index.html`.

The garage room shell and its 39 equipment GLBs are modelled in this repository
(`07_TOOLS_AND_CONVERSION/Garage/generate_garage_glbs.py`, accuracy class D) and
stored in `data/garage_environments/`; the customization options point at
automotive parts already stored here. Data: `data/garage/index.json`,
`equipment.json`, `customization.json`, `vehicles/`. Report:
[`reports/phase6/GARAGE_SIMULATOR_REPORT.md`](reports/phase6/GARAGE_SIMULATOR_REPORT.md).
Shareable links: `garage/index.html?config=<config_id>&vehicle=<asset_id>&nav=<section>`.

## Tools

| Tool | Purpose |
| --- | --- |
| `Validation/validate_repo.py --write` | Validate structure, metadata and every GLB; fill size/SHA-256/triangles/bounds into metadata; regenerate `ASSET_INDEX.json`, `VEHICLE_CATALOG.csv`, `ASSET_TABLE.md`, README stats and each vehicle `README.md` |
| `Acquisition/acquire_assets.py` | Download from the approved sources in `acquisition_plan.json`, verify licence/size/GLB integrity, detect duplicates by SHA-256, convert eligible formats, write metadata + previews + component taxonomy and a run report |
| `GLB_Optimization/glb_parser.py` | Pure-stdlib GLB parser (container, JSON, accessors, triangle count, bounds, size limits) |
| `GLB_Optimization/inspect_glb.py` | CLI that prints a JSON report (or `--summary` line) per GLB |
| `Discovery/discover_assets.py` | Query approved sources from `Discovery/sources.json`, detect licences, build link-only search URLs, optionally HEAD-verify download URLs |
| `CAD_Conversion/convert_to_glb.py` | Convert mesh files to GLB with trimesh, never overwriting originals; refuses B-Rep CAD with an explanation |
| `Blender_Scripts/blender_asset_toolkit.py` | Inside Blender: per-object stats, pivot list, preview render, optimisation re-export |
| `Garage/generate_garage_glbs.py` | Write the garage room shell and the 39 garage equipment GLBs from the part lists in `garage_spec.py` (pure standard library) |
| `Garage/build_garage.py` | Build `data/garage/*`: the 16 configurations on one room, the equipment library, the customization options and the per-vehicle part/score records |
| `Validation/validate_garage.py` | Validate the shared room, every placement, every stored garage GLB, the customization library and the vehicle records; write `data/garage/validation.json` |
| `Garage/discover_garage_assets.py` | List candidate sources for garage architecture and equipment (licence, formats, optional HEAD check); never downloads |

Requirements: Python 3.10+ (validators and acquisition need **only the standard
library**; `requirements.txt` lists the optional trimesh/Pillow stack used for
format conversion).

```bash
# validate everything and refresh the generated files
python3 07_TOOLS_AND_CONVERSION/Validation/validate_repo.py --write

# run the acquisition pipeline (also run by the Acquire assets workflow)
python3 07_TOOLS_AND_CONVERSION/Acquisition/acquire_assets.py

# inspect a single GLB
python3 07_TOOLS_AND_CONVERSION/GLB_Optimization/inspect_glb.py \
  05_GLB_ASSETS/Complete_Vehicles/Concept_Car_Khronos/CarConcept.glb --pretty

# convert a mesh (keeps the original)
python3 07_TOOLS_AND_CONVERSION/CAD_Conversion/convert_to_glb.py model.stl --out-dir converted
```

CI (`.github/workflows/validate.yml`) runs on every push and pull request: it
validates the repository, re-parses every GLB, and on `main` commits the
regenerated index, catalog metadata and vehicle READMEs. The `Acquire assets`
workflow (`.github/workflows/acquire.yml`) runs when the acquisition plan
changes or on manual dispatch, and commits the downloaded assets and their
metadata.

## Using an asset

```js
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const loader = new GLTFLoader();
loader.load('05_GLB_ASSETS/Complete_Vehicles/Concept_Car_Khronos/CarConcept.glb', (gltf) => {
  scene.add(gltf.scene);            // glTF 2.0, Y-up, metres by convention
  // part picking / X-Ray: traverse gltf.scene, read mesh.name, set material.transparent = true
});
```

The Khronos concept car has named, pivoted parts (part picking, doors and hatch
rotate); the other assets are single/few-mesh models and need a part-separation
pass before exploded views.

**Loader note.** The NVIDIA SimReady assets (class B) declare required extensions
`EXT_meshopt_compression`, `KHR_mesh_quantization` and `EXT_texture_webp`: a
viewer needs a meshopt decoder (for example `MeshoptDecoder` in Three.js), and
their accessor bounds are quantization-space integers, not metres. Details:
[`08_DOCUMENTATION/FILE_FORMATS.md`](08_DOCUMENTATION/FILE_FORMATS.md).

## Large files and Git LFS

Files in the git tree stay under GitHub's 50 MiB soft limit (hard limit
100 MiB); no LFS filter is enabled so a plain `git add` works everywhere.
Bulk binaries (the Mint CC0 vehicle catalogue) are **not stored in the tree**:
the acquisition pipeline uploads them as GitHub Release assets and keeps
`metadata.json` + `preview.*` in git, with `asset_url` in the metadata and in
`ASSET_INDEX.json`. The viewer (`viewer/index.html`) and any consumer resolve a
model as `asset_url` first, then `raw.githubusercontent.com/.../<local_path>`.
Evaluation of LFS vs Releases vs external storage:
[`08_DOCUMENTATION/SCALABILITY.md`](08_DOCUMENTATION/SCALABILITY.md).

## Viewer

[`viewer/index.html`](viewer/index.html) is a Three.js viewer that loads
`ASSET_INDEX.json` plus the Phase 4 intelligence files under [`data/`](data/)
(vehicles, manufacturers, components, compatibility, exploded views). It filters
by manufacturer, vehicle model, production year, component category, accuracy,
licence and compatibility state, searches component names, vehicle models and
OEM part numbers (no OEM part number is recorded yet, so that search reports no
records), opens a vehicle's compatible generic components per category,
integrates `MeshoptDecoder` (so the quantized SimReady assets load), reads the
real scale from the loaded scene (`Box3`) rather than the raw accessor bounds,
offers an X-Ray opacity slider, highlights a picked part and slides an
exploded view from `06_METADATA/Exploded_Views`. Open it through a host that
serves the HTML as a page, for example
`https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/main/viewer/index.html`
(raw.githack shows an "External Content Notice" once; press "Open the page").
jsDelivr serves the HTML as plain text, so it is not a viewer URL. The viewer
features are listed in [`reports/phase4/VIEWER_IMPROVEMENTS.md`](reports/phase4/VIEWER_IMPROVEMENTS.md)
and [`reports/phase5/UI_IMPROVEMENTS_REPORT.md`](reports/phase5/UI_IMPROVEMENTS_REPORT.md).
Shareable filter links: `?brand=`, `?vehicle=`, `?year=`, `?category=`,
`?accuracy=`, `?licence=`, `?compat=`, `?part=`, `?asset=`, `?tab=`
(they combine, and the URL updates as the filters change).

## Publishing the site

`npm run build` writes a slim `dist/` (the home page, viewer, garage, diagnostics
app, wireframes and the JSON data files the pages fetch) for the published site;
it is about 40 MB, far under FreeMilk's 100 MB / 2,000-file published-site
limits, because GLBs, preview images, photographs, audio and per-asset
`metadata.json` files are loaded from this repository's `main` branch on
raw.githubusercontent.com. The build script fails if `dist/` would ever exceed
100 MB. `dist/` is ignored by git; run `node scripts/build-site.js` locally to
inspect it. Those binary payloads, `assets/`, `OBD_AUTOMOTIVE_AUDIO/` and
`metadata.json` are also ignored by `.gitignore` and `export-ignore` in
`.gitattributes` (they stay tracked in git; asset workflows use `git add -f`), so
the source upload stays under 2,000 files and 50 MB even before the build step.
The 64 generated audio spectrogram PNGs (32.4 MB) are not stored: they are
rendered on demand by `acquire_sounds.py --verify-existing` (see
`OBD_AUTOMOTIVE_AUDIO/19_SPECTROGRAMS/README.md`).

## Real vehicle GLB collection (Milestone 2)

`REAL_VEHICLE_ASSETS/` holds real-brand vehicle GLBs acquired from the public
`cadusr/obd-car-models` catalogue, with the upstream SHA-256 verified, the GLB
parsed and each model classified as complete or partial. Licences are restricted
to CC BY / CC BY-SA / CC0 / CC BY-NC / CC BY-NC-SA; non-commercial variants
record `commercial_use_allowed: false`. Every file and thumbnail is a GitHub Release asset
with `asset_url` recorded, and a representative subset is committed inline.
The viewer and garage both read
[`REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_index.json`](REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_index.json);
no model is marked X-Ray Ready yet. See
[`REAL_VEHICLE_ASSETS/README.md`](REAL_VEHICLE_ASSETS/README.md) and
[`REAL_VEHICLE_ASSETS/REPORTS/MILESTONE_2_REPORT.md`](REAL_VEHICLE_ASSETS/REPORTS/MILESTONE_2_REPORT.md).

## Global vehicle GLB expansion — Phase 2

[`GLOBAL_VEHICLE_ASSETS/`](GLOBAL_VEHICLE_ASSETS/README.md) expands the vehicle
collection from multiple licensed and unverified sources while preserving the
175 Milestone 2 records and the previous `global-vehicle-glb-v1` release. Phase 2
uses a staged pipeline (`discover → identify → license → acquire → convert →
dedupe → validate → classify → index → release → report`) in
[`acquire_global_vehicles_phase2.py`](07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase2.py).
New assets go to the NEW Release `global-vehicle-glb-v2`; old releases are not
overwritten. Only downloaded and validated GLBs are counted; Complete is claimed
only after strict geometry/part/texture checks. Unknown licensing is kept in the
strict `UNKNOWN_OR_UNVERIFIED` group and never assumed permitted. The combined
index drives the Viewer and Garage Phase 2 filters (body style, polygon range,
quality grade, strict licence group, plus manufacturer/model/generation/year).
The weekly workflow `.github/workflows/global_vehicle_acquisition.yml` runs the
pipeline, verifies Release assets, validates the registry, runs tests and
records the required reports:
[discovery](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_DISCOVERY_REPORT.md),
[coverage](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_COVERAGE_REPORT.md),
[missing models](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_MISSING_MODELS.md),
[sources](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ASSET_SOURCE_REPORT.md),
[GLB quality](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_GLB_QUALITY_REPORT.md),
[licences](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_LICENSE_REPORT.md),
[acquisition](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_ACQUISITION_REPORT.md),
[duplicates](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_DUPLICATE_REPORT.md),
[source health](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_SOURCE_HEALTH_REPORT.md) and
[Phase 2 final](GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md).

## Next steps

1. Obtain redistribution licences for the 13 initial vehicles (OEM press /
   after-sales or licensed studios) — the only route to class A/B *vehicle* data.
2. Add a licensed OEM parts catalogue (or manufacturer service document) so the
   compatibility engine can record real OEM part numbers and fitment and move
   assets to state A or B. The engine and the viewer badge already read such a
   drop (`07_TOOLS_AND_CONVERSION/Intelligence/oem_cross_reference.json`).
3. Fill the component groups no approved source has: AC compressor, condenser,
   evaporator, blower motor, expansion valve, CVT, torque converter, wiring
   harness and EV inverter
   (`reports/phase5/MISSING_ASSETS_REPORT.md`).
4. Add USD conversion (OpenUSD to GLB) to the pipeline, recording what the
   conversion loses, and read the SimReady joint graph so an assembly can be
   promoted to mechanically verified.
5. Add CAD (STEP) assemblies once a redistribution-permitted source is found.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how to add assets.
