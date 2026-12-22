# Global Asset Source Report

Generated: 2026-12-22T10:57:42Z

## Acquisition sources

| Source | URL | Used | Licence/evidence | Models acquired |
| --- | --- | --- | --- | ---: |
| cadusr-obd-car-models | https://github.com/cadusr/obd-car-models | True | Per-model CC licences in catalog.json; README states third-party CC BY / CC BY-SA / CC0 / CC BY-NC / CC BY-NC-SA. | 175 |
| ibnuyahya-pack1 | https://github.com/ibnuyahya/sim-models-pack1 | True | CREDITS.md gives each model's own CC licence, creator and Sketchfab source; README lists Indonesian vehicles. | 37 |
| ibnuyahya-pack2 | https://github.com/ibnuyahya/sim-models-pack2 | True | CREDITS.md gives each model's own CC/MIT/ Apache licence, creator and Sketchfab source; README lists OpenX/global vehicles. | 40 |
| ahnuchen-auto-atlas | https://github.com/ahnuchen/auto-atlas | True | src/data/models.ts declares Tesla Model 3 2018 CC BY 4.0 with Sketchfab source; BMW duplicate/Chery unverified licence not acquired. | 1 |
| kayquer-rally-cars | https://github.com/kayquer/rally-cars-low-poly-3d-models | True | README/LICENSE state CC0 1.0 and explicitly say all cars/brands/names are fictional; classified CONCEPT_VEHICLE. | 89 |

## Automated discovery queries

GitHub repository queries run: **10**.
Hugging Face datasets returned: **2**.
Sketchfab downloadable-car total reported: **None**.
Wikimedia Commons hits: **0**.

## Candidate sources not acquired

- `jeanpx/glb-cars` — candidate_not_acquired: 4 real-brand GLBs (Audi Q7, Lamborghini Gallardo, Chevrolet Corvette ZR1 x2) but repository states no licence.
- `harmasctl/3dmodel-car` — candidate_not_acquired: BMW 1M and BMW M4 F82 GLBs, but no licence file or README licence statement.
- `moizahmad418/aventador-3d-configurator` — candidate_not_acquired: MIT repository licence, but README says model files came from tf3dm.com; per-model asset licence not established.
- `sebastianvasquezechavarria1234/car-showcase-3d-three.js` — candidate_not_acquired: Ford Mustang GT3-77 GLB; no licence stated.
- `Touhid-HZ/shooter-asset-library` — candidate_not_acquired_bulk: CC0 library with 480 generic low-poly vehicles; kept separate from real production vehicles and not bulk-downloaded in this run.

## Source status

- Poly Haven API — checked: models API available; mostly props/environments, no production car catalogue found in this run.
- Poly Pizza — api_key_required_or_not_automated: public site/library investigated; no unauthenticated bulk acquisition adapter added in this run.
- Poly Haven / ambientCG / Blend Swap / CGTrader / TurboSquid / Sketchfab / Free3D / Hum3D / GrabCAD / TraceParts / 3Dfindit / SketchUp 3D Warehouse / OEM portals — reviewed_in_milestone_1_or_candidate_only: licence or login checks required before redistribution; not counted as acquired.
