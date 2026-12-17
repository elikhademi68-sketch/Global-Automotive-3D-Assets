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

## Release 0.1.0 inventory by class

| Class | Assets |
| --- | ---: |
| A | 0 |
| B | 0 |
| C | 3 (the three Khronos glTF sample models) |
| D | 13 (five generic complete vehicles + eight generic components from the Mint CC0 catalog) |
