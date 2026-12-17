# Accuracy classes

Every asset's `metadata.json` carries `accuracy_class` (A, B, C or D) and an
`accuracy_notes` sentence. The class describes **engineering fidelity**, never
"how good the render looks". A beautiful render can still be class D.

| Class | Meaning | Typical evidence | Safe for |
| --- | --- | --- | --- |
| **A** | Verified engineering CAD with documented dimensions | OEM/supplier CAD, DATASHEET dimensions, STEP/IGES with real units, part numbers | Measurements, clearance checks, repair procedure illustration |
| **B** | Manufacturer-grade or highly detailed 3D model | Detailed scan or CAD-derived mesh with plausible real scale, e.g. OEM visualisation mesh | Illustrative repair/education, close-up X-Ray visuals, with a "not for measurement" caveat |
| **C** | Detailed visual 3D model | Showcase/game-quality model with correct proportions, no dimensional documentation | Product visuals, UI, exploded views, education (labelled as illustrative) |
| **D** | Approximate or generic model | Low-poly kit, AI-generated mesh, generic stand-in, normalised scale | Prototyping, placeholders, layout tests, early UI work |

## Rules

1. No asset may be class A or B without a recorded source that documents
   dimensions or an engineering origin. "Looks detailed" is not evidence.
2. Assets whose bounding-box scale is normalised (as in the Mint catalog, where
   models are fitted to roughly 1.9 m on the longest axis) are always **D** and
   their `units_and_dimensions.note` says so.
3. AI-generated geometry is always **D**.
4. Visual similarity is not accuracy: a generic SUV is not a BMW X5, a generic
   sedan is not a Peugeot Pars, and the Chinese-market or Iranian-market
   vehicles in this catalog have **no** brand-verified model at all.

## Inventory by class (after the 2026-12-17 acquisition runs)

| Class | Assets | Where they come from |
| --- | ---: | --- |
| A | 0 | none |
| B | 253 | NVIDIA SimReady car parts (2dto3D / COREVIS catalogue, GLB mirror codepawl/simready-glb) |
| C | 15 | 3 Khronos glTF sample models + 12 vinish.dev car parts |
| D | 390 | 343 kayquer/kkyqr low-poly parts and wheels, 47 Mint catalog models (including the Kenney Car Kit vehicles) |

Total stored: 658 assets (8 complete vehicles, 650 components).

Counts are regenerated into the README statistics block by `validate_repo.py --write`
and the component taxonomy by `acquire_assets.py`; the per-asset class and reason
live in each asset's `metadata.json`.
