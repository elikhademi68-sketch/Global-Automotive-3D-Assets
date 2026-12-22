# Global Duplicate Report

Generated: 2026-12-22T14:41:01Z

- Duplicate records rejected: **1**
- Rejected records (download/conversion/validation): **4**

## Why duplicates are rejected

Deduplication compares SHA-256, source candidate identity and metadata plus geometry
(triangle count and bounding-box dimensions). Filename alone is never enough: two same-model GLBs with
different geometry can both be kept as variants.

| Source | Candidate | Duplicate of | Reason |
| --- | --- | --- | --- |
| github-jeanpx-glb-cars | 2025_chevrolet_corvette_zr1 | real-github-jeanpx-glb-cars-2025-chevrolet-corvette-zr1-v1 | near_identical_geometry_and_identity |

## Rejections

- `tevy-dev/covered-freight-wagon`: download failed: HTTP 404 for https://tevy.dev/models/covered-freight-wagon/v2/lod0.glb
- `tevy-dev/frontier-wagon-wheel`: download failed: HTTP 404 for https://tevy.dev/models/frontier-wagon-wheel/v2/lod0.glb
- `tevy-dev/rail-tank-wagon`: download failed: HTTP 404 for https://tevy.dev/models/rail-tank-wagon/v2/lod0.glb
- `tevy-dev/truck-stop-canopy`: download failed: HTTP 404 for https://tevy.dev/models/truck-stop-canopy/v2/lod0.glb
