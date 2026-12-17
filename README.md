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
| Stored 3D assets | **1428** |
| Complete vehicles | 709 |
| Individual components | 719 |
| CAD assemblies / exploded views | 0 |
| In git tree / GitHub Release assets / external links | 816 / 612 / 0 |
| Total size of stored files | 620,822,620 bytes (about 620.8 MB) |
| Total triangles | 71,570,660 |
| Assets with commercial use permitted | 1428 |
| Licence mix | CC-BY-4.0: 336, CC0-1.0: 1092 |
| Accuracy classes | B: 322, C: 15, D: 1091 |
| Categories populated | 17 |
| Vehicle catalog records | 13 |
| Vehicles with brand-verified assets | 0 |

| Component category | Assets |
| --- | ---: |
| Braking_Components | 38 |
| Chassis_Components | 20 |
| Complete_Vehicles | 709 |
| Cooling_System | 23 |
| Electrical_Components | 27 |
| Engine_Components | 137 |
| Exhaust_System | 24 |
| Exterior_Components | 96 |
| Fasteners_And_Small_Parts | 19 |
| Fuel_System | 15 |
| HVAC_System | 8 |
| Interior_Components | 28 |
| Sensors_And_Electronics | 6 |
| Steering_Components | 15 |
| Suspension_Components | 44 |
| Transmission_Components | 49 |
| Wheels_And_Tires | 170 |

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

Searched but not stored (logged with reasons in the licence registry): Sketchfab,
TurboSquid, CGTrader, 3D Warehouse, GrabCAD, TraceParts, 3Dfindit, OEM portals.
Their terms require an account and/or forbid redistributing the files, so they
are recorded as external-only search links on each vehicle record.

## What is *not* in this repository (and why)

* **Brand-verified OEM models** of the 13 initial vehicles — no
  redistribution-permitted, brand-specific file was found, so they are recorded
  as missing with external search links.
* **Engineering CAD (STEP/IGES)** — public CAD catalogues are account-gated or
  redistribution-restricted; nothing was stored (see `04_CAD_ASSETS/README.md`).
* **Exploded-view GLBs** — not authored yet (`05_GLB_ASSETS/Exploded_Views/README.md`).
* **Cinematic interiors** — only the Khronos concept car has a full interior.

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
jsDelivr serves the HTML as plain text, so it is not a viewer URL. The Phase 4
viewer features are listed in [`reports/phase4/VIEWER_IMPROVEMENTS.md`](reports/phase4/VIEWER_IMPROVEMENTS.md).

## Next steps

1. Obtain redistribution licences for the 13 initial vehicles (OEM press /
   after-sales or licensed studios) — the only route to class A/B *vehicle* data.
2. Author exploded-view GLBs (named nodes + exploded positions) from the
   concept car, then from newly licensed models.
3. Add fastener, HVAC and body-structure components (categories still empty).
4. Add CAD (STEP) assemblies once a redistribution-permitted source is found.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how to add assets.
