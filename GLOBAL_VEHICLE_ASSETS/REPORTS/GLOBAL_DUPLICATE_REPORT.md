# Global Duplicate Report

Generated: 2026-12-22T12:25:47Z

- Duplicate records rejected: **2**
- Rejected records (download/conversion/validation): **48**

## Why duplicates are rejected

Deduplication compares SHA-256, source candidate identity and metadata plus geometry
(triangle count and bounding-box dimensions). Filename alone is never enough: two same-model GLBs with
different geometry can both be kept as variants.

| Source | Candidate | Duplicate of | Reason |
| --- | --- | --- | --- |
| github-jeanpx-glb-cars | 2025_chevrolet_corvette_zr1-v1 | real-github-jeanpx-glb-cars-2025-chevrolet-corvette-zr1 | near_identical_geometry_and_identity |
| github-jeanpx-glb-cars | 2025_chevrolet_corvette_zr1 | real-github-jeanpx-glb-cars-2025-chevrolet-corvette-zr1-v1 | near_identical_geometry_and_identity |

## Rejections

- `tevy-dev/ambulance`: download failed: HTTP 404 for https://tevy.dev/models/ambulance/v2/lod0.glb
- `tevy-dev/airstair-truck`: download failed: HTTP 404 for https://tevy.dev/models/airstair-truck/v2/lod0.glb
- `tevy-dev/armoured-scrap-truck`: download failed: HTTP 404 for https://tevy.dev/models/armoured-scrap-truck/v2/lod0.glb
- `tevy-dev/baggage-tractor`: download failed: HTTP 404 for https://tevy.dev/models/baggage-tractor/v2/lod0.glb
- `tevy-dev/burnt-truck-cab`: download failed: HTTP 404 for https://tevy.dev/models/burnt-truck-cab/v2/lod0.glb
- `tevy-dev/cargo-hauler-van`: download failed: HTTP 404 for https://tevy.dev/models/cargo-hauler-van/v2/lod0.glb
- `tevy-dev/city-taxi`: download failed: HTTP 404 for https://tevy.dev/models/city-taxi/v2/lod0.glb
- `tevy-dev/city-bus`: download failed: HTTP 404 for https://tevy.dev/models/city-bus/v2/lod0.glb
- `tevy-dev/cement-mixer-truck`: download failed: HTTP 404 for https://tevy.dev/models/cement-mixer-truck/v2/lod0.glb
- `tevy-dev/concrete-pump-truck`: download failed: HTTP 404 for https://tevy.dev/models/concrete-pump-truck/v2/lod0.glb
- `tevy-dev/classic-coupe`: download failed: HTTP 404 for https://tevy.dev/models/classic-coupe/v2/lod0.glb
- `tevy-dev/covered-freight-wagon`: download failed: HTTP 404 for https://tevy.dev/models/covered-freight-wagon/v2/lod0.glb
- `tevy-dev/cruiser-motorcycle`: download failed: HTTP 404 for https://tevy.dev/models/cruiser-motorcycle/v2/lod0.glb
- `tevy-dev/delivery-van`: download failed: HTTP 404 for https://tevy.dev/models/delivery-van/v2/lod0.glb
- `tevy-dev/dump-truck`: download failed: HTTP 404 for https://tevy.dev/models/dump-truck/v2/lod0.glb
- `tevy-dev/dirt-bike`: download failed: HTTP 404 for https://tevy.dev/models/dirt-bike/v2/lod0.glb
- `tevy-dev/delivery-scooter`: download failed: HTTP 404 for https://tevy.dev/models/delivery-scooter/v2/lod0.glb
- `tevy-dev/electric-gt`: download failed: HTTP 404 for https://tevy.dev/models/electric-gt/v2/lod0.glb
- `tevy-dev/dune-buggy`: download failed: HTTP 404 for https://tevy.dev/models/dune-buggy/v2/lod0.glb
- `tevy-dev/estate-car`: download failed: HTTP 404 for https://tevy.dev/models/estate-car/v2/lod0.glb
- `tevy-dev/electric-kick-scooter`: download failed: HTTP 404 for https://tevy.dev/models/electric-kick-scooter/v2/lod0.glb
- `tevy-dev/farm-tractor`: download failed: HTTP 404 for https://tevy.dev/models/farm-tractor/v2/lod0.glb
- `tevy-dev/family-sedan`: download failed: HTTP 404 for https://tevy.dev/models/family-sedan/v2/lod0.glb
- `tevy-dev/fire-engine`: download failed: HTTP 404 for https://tevy.dev/models/fire-engine/v2/lod0.glb
- `tevy-dev/family-minivan`: download failed: HTTP 404 for https://tevy.dev/models/family-minivan/v2/lod0.glb
- `tevy-dev/formula-car`: download failed: HTTP 404 for https://tevy.dev/models/formula-car/v2/lod0.glb
- `tevy-dev/frontier-wagon-wheel`: download failed: HTTP 404 for https://tevy.dev/models/frontier-wagon-wheel/v2/lod0.glb
- `tevy-dev/forklift`: download failed: HTTP 404 for https://tevy.dev/models/forklift/v2/lod0.glb
- `tevy-dev/fuel-truck`: download failed: HTTP 404 for https://tevy.dev/models/fuel-truck/v2/lod0.glb
- `tevy-dev/garbage-truck`: download failed: HTTP 404 for https://tevy.dev/models/garbage-truck/v2/lod0.glb
- `tevy-dev/grain-trailer`: download failed: HTTP 404 for https://tevy.dev/models/grain-trailer/v2/lod0.glb
- `tevy-dev/hatchback`: download failed: HTTP 404 for https://tevy.dev/models/hatchback/v2/lod0.glb
- `tevy-dev/golf-cart`: download failed: HTTP 404 for https://tevy.dev/models/golf-cart/v2/lod0.glb
- `tevy-dev/haul-truck`: download failed: HTTP 404 for https://tevy.dev/models/haul-truck/v2/lod0.glb
- `tevy-dev/kei-van`: download failed: HTTP 404 for https://tevy.dev/models/kei-van/v2/lod0.glb
- `tevy-dev/muscle-car`: download failed: HTTP 404 for https://tevy.dev/models/muscle-car/v2/lod0.glb
- `tevy-dev/pickup-truck`: download failed: HTTP 404 for https://tevy.dev/models/pickup-truck/v2/lod0.glb
- `tevy-dev/semi-truck`: download failed: HTTP 404 for https://tevy.dev/models/semi-truck/v2/lod0.glb
- `tevy-dev/sport-motorcycle`: download failed: HTTP 404 for https://tevy.dev/models/sport-motorcycle/v2/lod0.glb
- `tevy-dev/rail-tank-wagon`: download failed: HTTP 404 for https://tevy.dev/models/rail-tank-wagon/v2/lod0.glb
- `tevy-dev/suv`: download failed: HTTP 404 for https://tevy.dev/models/suv/v2/lod0.glb
- `tevy-dev/team-truck`: download failed: HTTP 404 for https://tevy.dev/models/team-truck/v2/lod0.glb
- `tevy-dev/tow-truck`: download failed: HTTP 404 for https://tevy.dev/models/tow-truck/v2/lod0.glb
- `tevy-dev/truck-stop-canopy`: download failed: HTTP 404 for https://tevy.dev/models/truck-stop-canopy/v2/lod0.glb
- `tevy-dev/wrecked-sedan`: download failed: HTTP 404 for https://tevy.dev/models/wrecked-sedan/v2/lod0.glb
- `tevy-dev/wrecked-pickup`: download failed: HTTP 404 for https://tevy.dev/models/wrecked-pickup/v2/lod0.glb
- `tevy-dev/yellow-taxi`: download failed: HTTP 404 for https://tevy.dev/models/yellow-taxi/v2/lod0.glb
- `tevy-dev/wrecked-ambulance`: download failed: HTTP 404 for https://tevy.dev/models/wrecked-ambulance/v2/lod0.glb
