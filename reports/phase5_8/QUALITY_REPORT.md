# Quality report (Phase 5.8, generated)

Generated from `data/collection/ledger.json` and `data/collection/mapping.json`.
A GLB only enters the collection after it parses as a valid GLB with at least one mesh
and at least 1000 triangles; the counts below are the values recorded in the ledger.

## Verification of every acquired vehicle

| Vehicle | GLB validation | Nodes | Meshes | Triangles | Materials | Textures | Embedded images | Stored photographs | SHA-256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| volkswagen-passat-b8 | valid (parsed) | 45 | 2 | 3344 | 2 | 2 | 2 | 3 | 7109ae0e7c7e999d211c317a301964c7cd462e5e182128e1c2ef3fc9915c5728 |
| lamborghini-aventador-lp700-4 | valid (parsed) | 164 | 101 | 1037826 | 35 | 0 | 0 | 3 | 3613676b7d75edbd4b5fcaab740487d534bc50e38f1b4d8577f7989431ccce4d |
| tesla-model-3 | valid (parsed) | 287 | 162 | 345710 |  |  |  | 3 | 093aa601ff9e8cdef7046da551cbb7de4f9a35b3023c94e55462f7d21fca8456 |
| bmw-m3-e30 | valid (parsed) | 50 | 26 | 74922 |  |  |  | 3 | 4806a9b24954a784efc349b6b2ab2b0c347f3802422f1baf1054f45e44a933d1 |

`not recorded` (an empty cell) means the ledger row was written before Phase 5.8 added
the materials / textures / images counters; it is not a zero.

## Complete GLB collection quality

| Measure | Value |
| --- | --- |
| Complete GLBs with a parsed triangle count | 185 |
| Smallest triangle count | 1028 |
| Median triangle count | 3870 |
| Largest triangle count | 1037826 |
| Complete GLBs under 1000 triangles | 0 |
| Partial vehicle models (outside the collection) | 9 |
| Rejected incomplete models | 1 |

## Preview images

- Stored photographs: **369** (real Commons photographs 282, model preview images 87).
- A GLB taken from a source that ships its own preview image stores that image with the
  model's licence; otherwise no preview is claimed.
- The viewer's Vehicles tab shows a model with its own GLB even when it has no photograph.

