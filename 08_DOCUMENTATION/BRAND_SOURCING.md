# Brand-specific vehicle sourcing (Phase 3, Task 4)

Priority brands: BMW, Mercedes-Benz, Toyota, Hyundai, Kia, Peugeot, Iran Khodro,
SAIPA, Pars Khodro.

## What was searched

* **GitHub repository search** (automated probe, `06_METADATA/Acquisition/source_probe.json`
  section `github_brand_search`): for each brand, query `<brand> 3d model glb`,
  top 8 repositories by stars, with their declared repository licence.
  Result: one BMW repository (a Three.js showroom viewer) with **no declared
  licence**, and no repository at all for the other eight brands.
* **The approved permissive catalogues** used in Phases 1–3 (Khronos sample
  assets, Mint CC0 catalogue, kayquer packs, NVIDIA SimReady, vinish.dev): the
  stored models are **unbranded** — the pack descriptions explicitly state
  "generic designs with no real brands", and no model in them is a BMW, Toyota,
  Iran Khodro, SAIPA or Pars Khodro product.
* **Sketchfab / CGTrader / TurboSquid**: brand-specific models exist there, but
  downloads require an account and the licences (CC-BY-NC, Store, royalty-free)
  do not permit redistribution of the files. They stay as external-only search
  links on the 13 vehicle records.

## Result

**0 manufacturer-verified models were found with redistribution permission.** No
generic model was reclassified as manufacturer-verified; every stored asset and
generic proxy keeps `brand: "Unbranded"` and its accuracy class D, C or B.

## What is required to change this

1. A written redistribution licence from the manufacturer (press / after-sales /
   heritage department) or from a studio commissioned by it, naming the 3D file and
   the allowed use.
2. Or a model published by the manufacturer itself under CC BY / CC0 (for example
   in an open-data programme), with the licence page kept in the asset metadata.
3. When such a file is obtained, it goes into
   `01_FOREIGN_VEHICLES/<Brand>/<Model>/<Year>/<Component>/` (or
   `02_IRAN_MARKET_VEHICLES/...`), `brand_verified_asset_ids` in the vehicle
   record is updated, and the accuracy class reflects the documented evidence
   (A only with engineering dimensions, B for manufacturer-grade data).
