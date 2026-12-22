# Milestone 1 — Real vehicle GLB source discovery report

Evidence date: 2026-12-21. No 3D asset collection was downloaded in this milestone.
This milestone documents the source registry, licence evidence and coverage gaps; the phase is **not COMPLETE**.

## Counts

- Project vehicles covered by the matrices: **852**
- Sources registered: **23** (direct no-account: 11, account/paid: 11)
- Sources with clear verified licence evidence: **9**; unverified/unknown licence: **14**
- Acquisition-ready sources: **6**
- Discovered candidates (not downloaded): **9**; duplicates detected: **7**
- Real complete vehicle GLBs acquired: **0**; X-Ray Ready real vehicles: **0**
- Project vehicles without a real model: **852** of 852
- Remote check errors recorded: **4** (errors are evidence gaps, not verified assets)

## Source ranking (discovery readiness, not vehicle authenticity)

| Rank | Source | Auth | Complete | Licence | Feasibility | Score | Role |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | NVIDIA SimReady automotive parts (CodePawl GLB mirror) | 2 | 2 | 5 | 5 | 3.35 | generic_component_source |
| 2 | KhronosGroup/glTF-Sample-Assets | 2 | 4 | 4 | 5 | 3.3 | concept_reference |
| 3 | kayquer/car-wheels-tires-low-poly-3d-models | 1 | 2 | 5 | 5 | 3.05 | generic_component_source |
| 4 | Poly Haven 3D models | 1 | 1 | 5 | 5 | 2.8 | workshop_prop_source |
| 5 | GitHub repository search | 3 | 2 | 3 | 3 | 2.75 | real_brand_review_only |
| 6 | kayquer/car-parts-low-poly-3d-models | 1 | 2 | 5 | 5 | 2.75 | generic_component_source |
| 7 | Wikimedia Commons 3D file search | 3 | 2 | 3 | 3 | 2.75 | real_brand_review_only |
| 8 | OpenGameArt | 3 | 2 | 2 | 3 | 2.5 | real_brand_review_only |
| 9 | Hugging Face dataset search | 3 | 2 | 1 | 3 | 2.25 | real_brand_review_only |
| 10 | Mint originals AI-generated vehicles | 1 | 2 | 3 | 5 | 2.25 | generic_proxy_source |
| 11 | ambientCG | 1 | 0 | 5 | 3 | 2.15 | workshop_prop_source |
| 12 | KhronosGroup/glTF-Sample-Models (legacy) | 2 | 2 | 1 | 4 | 2.15 | dynamic_search_source |
| 13 | SketchUp 3D Warehouse | 3 | 2 | 1 | 2 | 2.05 | real_brand_review_only |
| 14 | Blend Swap | 3 | 2 | 1 | 2 | 2.05 | real_brand_review_only |
| 15 | Free3D | 3 | 2 | 1 | 2 | 2.05 | real_brand_review_only |
| 16 | Sketchfab | 3 | 2 | 1 | 2 | 2.05 | real_brand_review_only |
| 17 | 3Dfindit (CADENAS) | 2 | 2 | 2 | 2 | 2.0 | component_cad_review_only |
| 18 | GrabCAD Community | 2 | 2 | 2 | 2 | 2.0 | real_brand_review_only |
| 19 | TraceParts | 2 | 2 | 2 | 2 | 2.0 | component_cad_review_only |
| 20 | OEM press and media portals | 2 | 2 | 1 | 3 | 1.95 | real_brand_review_only |
| 21 | CGTrader | 3 | 2 | 1 | 1 | 1.85 | real_brand_review_only |
| 22 | Hum3D | 3 | 2 | 1 | 1 | 1.85 | real_brand_review_only |
| 23 | TurboSquid | 3 | 2 | 1 | 1 | 1.85 | real_brand_review_only |

## Honest findings

- Khronos CarConcept is a fictional concept car with a full interior and named meshes; it is a concept/X-Ray reference, not a real production vehicle. ToyCar is a toy.
- NVIDIA SimReady and Kayquer are generic/measured component sources, not complete vehicles; Mint originals are AI-generated generic vehicle proxies.
- Poly Haven and ambientCG are props/materials sources, not complete cars.
- GitHub/Hugging Face/Wikimedia Commons searches produce unverified candidates only; no file, per-model licence or interior geometry was inspected in this milestone.
- Account-gated and paid marketplaces (Sketchfab, Free3D, Blend CAD/3D Warehouse, TurboSquid, CGTrader, Hum3D, GrabCAD, TraceParts, 3Dfindit) are review-only until login/licence evidence is recorded.
- OEM press portals were page-checked for 3D/GLB mentions; no public OEM complete-vehicle download URL or licence is claimed unless recorded in `source_discovery.json`.

## Gate

Coverage is not complete: no real brand-specific complete vehicle GLB has been acquired or verified; every project vehicle lacks real internal-part coverage and X-Ray readiness evidence.

Milestone 2 (automated acquisition and conversion) must acquire and inspect real files; the phase stays open.
