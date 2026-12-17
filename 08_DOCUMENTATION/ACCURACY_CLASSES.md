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

## Inventory by class

Class counts are regenerated into the README statistics block
(`validate_repo.py --write`) and the component taxonomy
(`acquire_assets.py`); the per-asset class and reason live in each
`metadata.json`. What the classes map to today:

| Class | Source type |
| --- | --- |
| A | none (no verified engineering CAD with documented dimensions has been acquired) |
| B | NVIDIA SimReady car-part and HVAC-vent assets (quantized + meshopt, real-world scale) |
| C | the 3 Khronos glTF sample models and the 12 vinish.dev car parts |
| D | kayquer/kkyqr low-poly car-part, wheel and rally-car packs; Mint CC0 cars and car parts (AI-generated and Kenney kit models) |

Counts are regenerated into the README statistics block by `validate_repo.py --write`
and the component taxonomy by `acquire_assets.py`; the per-asset class and reason
live in each asset's `metadata.json`.
