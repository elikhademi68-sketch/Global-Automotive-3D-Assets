# Global Automotive 3D Assets

An organised, verifiable database of 3D automotive assets for every vehicle —
built to power interactive 3D vehicle visualisation, X-Ray views, exploded views,
component identification, repair and maintenance guidance, diagnostics and
technical education.

**Honesty first.** Every stored file is traceable to a real source with a recorded
licence. Counts in this README are regenerated from the files themselves by
`07_TOOLS_AND_CONVERSION/Validation/validate_repo.py`, so they cannot inflate.

![Validate assets](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/workflows/validate.yml/badge.svg)

## Release 0.1.0 — actual content

| Metric | Value |
| --- | ---: |
| Stored 3D assets | **16** |
| Complete vehicles | 8 |
| Individual components | 8 |
| GLB files (runtime format) | 16 |
| CAD files (STEP / IGES / STL / OBJ) | 0 |
| Brands with a stored asset | 0 (all stored assets are unbranded) |
| **Brand-verified** manufacturer models | **0** |
| Assets with commercial use permitted | 16 |
| Assets under CC0 1.0 | 14 |
| Assets under CC BY 4.0 | 2 |
| Assets passing GLB validation | 16 of 16 |
| Total size of stored files | 39,787,240 bytes (≈ 39.8 MB) |
| Total triangles of stored files | 536,769 |
| Assets available through external links only | 0 files stored (39 search links recorded) |
| Vehicles in the catalog | 13 |
| Accuracy class A / B / C / D | 0 / 0 / 3 / 13 |

Machine-readable: [`ASSET_INDEX.json`](ASSET_INDEX.json) · [`VEHICLE_CATALOG.csv`](VEHICLE_CATALOG.csv)

### Stored assets

| Asset id | What it is | Format | Accuracy | Licence | Size | Triangles |
| --- | --- | --- | :---: | --- | ---: | ---: |
| `G3D-KHRONOS-CARCONCEPT-001` | Khronos "CarConcept" concept car (complete, material variants) | GLB | C | CC BY 4.0 | 11.78 MB | 213,347 |
| `G3D-KHRONOS-TOYCAR-001` | Khronos "ToyCar" (complete, clearcoat/transmission demo) | GLB | C | CC0 | 5.42 MB | 108,936 |
| `G3D-KHRONOS-MILKTRUCK-001` | Cesium Milk Truck (complete, animated, core glTF 2.0) | GLB | C | CC BY 4.0 | 370 KB | 2,856 |
| `G3D-MINT-GEN-SUV-AI-001` | Compact SUV (generic, AI-generated) | GLB | D | CC0 | 1.7 MB | 19,024 |
| `G3D-MINT-GEN-SUV-LOWPOLY-001` | Luxury SUV (Kenney Car Kit, low-poly) | GLB | D | CC0 | 184 KB | 2,086 |
| `G3D-MINT-GEN-SEDAN-AI-001` | Teal Sedan Car (generic, AI-generated) | GLB | D | CC0 | 1.9 MB | 19,112 |
| `G3D-MINT-GEN-HATCH-LOWPOLY-001` | Sport Hatchback (Kenney Car Kit, low-poly) | GLB | D | CC0 | 205 KB | 2,088 |
| `G3D-MINT-GEN-EV-AI-001` | White Electric Car (generic, AI-generated) | GLB | D | CC0 | 1.5 MB | 18,812 |
| `G3D-MINT-COMP-ENG-CRANKSHAFT-001` | Engine crankshaft | GLB | D | CC0 | 1.4 MB | 18,616 |
| `G3D-MINT-COMP-ENG-V8BLOCK-001` | V8 engine block | GLB | D | CC0 | 2.0 MB | 18,718 |
| `G3D-MINT-COMP-ENG-PISTON-001` | Engine piston assembly | GLB | D | CC0 | 1.3 MB | 18,976 |
| `G3D-MINT-COMP-TRANS-GEARBOX-001` | Gearbox / transmission | GLB | D | CC0 | 2.6 MB | 18,882 |
| `G3D-MINT-COMP-BRAKE-DISC-001` | Brake disc and caliper | GLB | D | CC0 | 2.0 MB | 18,724 |
| `G3D-MINT-COMP-SUSP-ASSY-001` | Suspension assembly | GLB | D | CC0 | 2.1 MB | 18,858 |
| `G3D-MINT-COMP-WHEEL-ALLOY-001` | Alloy wheel rim | GLB | D | CC0 | 2.3 MB | 18,926 |
| `G3D-MINT-COMP-CHASSIS-EV-001` | Electric-car chassis | GLB | D | CC0 | 2.1 MB | 18,808 |

Every stored GLB was parsed by the CI workflow (container, JSON chunk, accessor
references, bounds); all 16 report `validation_status: "valid"` with zero
warnings. SHA-256 hashes, sizes, triangle counts, mesh names and bounds are
stored in each asset's `metadata.json` under `glb_report`. The concept car is
the richest asset: 97 meshes, 29 materials, 15 textures, 101 nodes.

### Initial 13 vehicles — status

All 13 have **0 brand-verified assets** and **15 of 15 components missing**. Each
vehicle has a generic visual proxy (accuracy class D) for UI prototyping and
external-only search links. Details:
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
├── README.md                CONTRIBUTING.md      LICENSE
├── ASSET_INDEX.json         (generated from every metadata.json)
├── VEHICLE_CATALOG.csv      (generated from 06_METADATA/Models)
├── requirements.txt
├── .github/workflows/validate.yml
├── 01_FOREIGN_VEHICLES/<Brand>/<Model>/<Year>/     15 component folders per vehicle
├── 02_IRAN_MARKET_VEHICLES/<Company>/<Model>/<Year or Year_Unspecified>/
├── 03_GENERIC_AUTOMOTIVE_COMPONENTS/<Category>/<AssetFolder>/   (payload GLBs, canonical)
├── 04_CAD_ASSETS/{STEP,IGES,STL,OBJ,Other_CAD_Formats}/         (empty in 0.1.0)
├── 05_GLB_ASSETS/
│   ├── Complete_Vehicles/<AssetFolder>/   (payload GLBs, canonical)
│   ├── Individual_Components/README.md    (pointer table to 03)
│   └── Exploded_Views/README.md           (empty in 0.1.0)
├── 06_METADATA/{Brands,Models,Components,Compatibility,Licensing}/
├── 07_TOOLS_AND_CONVERSION/{Blender_Scripts,CAD_Conversion,Discovery,GLB_Optimization,Validation}/
└── 08_DOCUMENTATION/
```

**One asset, one folder.** Each asset folder holds `metadata.json`, the asset
itself, a `preview.*` image and (for CC BY assets) the attribution text. No
binary is stored twice.

## What is *not* in this repository (and why)

* **Brand-verified BMW / Mercedes-Benz / Toyota / Tesla / Porsche / Hyundai / Kia /
  Peugeot / IKCO / SAIPA / Pars Khodro models:** no redistribution-permitted,
  brand-specific file was found in the sources searched. Guessing or
  re-uploading marketplace models would be a licence violation, so these are
  recorded as missing with external-only search links.
* **CAD (STEP/IGES):** the public CAD catalogues are account-gated or
  redistribution-restricted, and the Khronos `glTF-Sample-Models` CAD assemblies
  state no licence. Nothing was stored (see `04_CAD_ASSETS/README.md`).
* **Exploded-view GLBs:** none authored yet (see `05_GLB_ASSETS/Exploded_Views/README.md`).
* **Interior models:** only the Khronos concept car has an interior; every other
  stored GLB is exterior-only.

## Accuracy classes (short version)

Class reflects engineering fidelity, not render quality: **A** verified engineering
CAD with documented dimensions · **B** manufacturer-grade model · **C** detailed
visual model · **D** approximate or generic model.
Full definitions: [`08_DOCUMENTATION/ACCURACY_CLASSES.md`](08_DOCUMENTATION/ACCURACY_CLASSES.md).

Stored in 0.1.0: 3 class C, 13 class D (all AI-generated or low-poly generic
models; their bounding-box scale is normalised and is **not** real-world size).

## Licences

* **3D assets** keep their own licence: CC0 1.0 (14 assets) or CC BY 4.0 (2 assets
  — reproduce the `attribution_text` from each `metadata.json`).
* **Tooling** (`.github/`, `07_TOOLS_AND_CONVERSION/`): MIT.
* **Documentation, catalog, metadata:** CC BY 4.0.

See [`LICENSE`](LICENSE) and [`06_METADATA/Licensing/license_registry.json`](06_METADATA/Licensing/license_registry.json).

## Tools

| Tool | Purpose |
| --- | --- |
| `Validation/validate_repo.py --write` | Validate structure, metadata and every GLB; fill size/SHA-256/triangles/bounds into metadata; regenerate `ASSET_INDEX.json`, `VEHICLE_CATALOG.csv` and each vehicle `README.md` |
| `GLB_Optimization/glb_parser.py` | Pure-stdlib GLB parser (container, JSON, accessors, triangle count, bounds, size limits) |
| `GLB_Optimization/inspect_glb.py` | CLI that prints a JSON report (or `--summary` line) per GLB |
| `Discovery/discover_assets.py` | Query the approved sources from `Discovery/sources.json`, detect licences, build link-only search URLs, optionally HEAD-verify download URLs |
| `CAD_Conversion/convert_to_glb.py` | Convert mesh files to GLB with trimesh, never overwriting originals; refuses B-Rep CAD with an explanation |
| `Blender_Scripts/blender_asset_toolkit.py` | Inside Blender: per-object stats, pivot list, preview render, optimisation re-export |

Requirements: Python 3.10+ (validators and discovery need **only the standard
library**; `requirements.txt` lists the optional trimesh/Pillow stack).

```bash
# validate everything and refresh the generated files
python3 07_TOOLS_AND_CONVERSION/Validation/validate_repo.py --write

# inspect a single GLB
python3 07_TOOLS_AND_CONVERSION/GLB_Optimization/inspect_glb.py \
  05_GLB_ASSETS/Complete_Vehicles/Concept_Car_Khronos/CarConcept.glb --pretty

# look for new candidates (writes 07_TOOLS_AND_CONVERSION/Discovery/out/candidates.json)
python3 07_TOOLS_AND_CONVERSION/Discovery/discover_assets.py --verify-remote

# convert a mesh (keeps the original)
python3 07_TOOLS_AND_CONVERSION/CAD_Conversion/convert_to_glb.py model.stl --out-dir converted
```

CI (`.github/workflows/validate.yml`) runs on every push and pull request: it
validates the repository, re-parses every GLB, and on `main` commits the
regenerated index, catalog metadata and vehicle READMEs.

## Using an asset

```js
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const loader = new GLTFLoader();
loader.load('05_GLB_ASSETS/Complete_Vehicles/Concept_Car_Khronos/CarConcept.glb', (gltf) => {
  scene.add(gltf.scene);            // glTF 2.0, Y-up, metres by convention
  // part picking / X-Ray: traverse gltf.scene, read mesh.name, set material.transparent = true
});
```

For X-Ray and exploded views, start from the Khronos concept car: its meshes are
named and pivoted as separate parts (part picks, doors and hatch can rotate).
The Mint assets are single visual groups and need a part-separation pass first.

## Large files and Git LFS

All 16 files are under GitHub's 50 MiB soft limit (largest: 11.2 MiB), so no LFS
filter is enabled — a plain `git add` works everywhere. For a future file over
50 MiB, follow [`08_DOCUMENTATION/ASSET_POLICY.md`](08_DOCUMENTATION/ASSET_POLICY.md) → "Large files" (LFS for that file only, or a release asset above 100 MiB).

## Next steps

1. Obtain redistribution licences for the 13 initial vehicles (OEM press /
   after-sales or licensed studios) — the only route to class A/B data.
2. Add brand-specific vehicles as they are licensed, one asset folder at a time,
   with `validate_repo.py --write`.
3. Author exploded-view GLBs (named nodes + exploded positions) from the
   concept car, then from newly licensed models.
4. Fill the empty component categories (Electrical, Body, Sensors, Fasteners) and
   add CAD (STEP) assemblies once a redistribution-permitted source is found.

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for how to add assets.
