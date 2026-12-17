# Remaining gaps after Phase 5.1

Each gap below names what is missing, how many assets it affects, and what would close it.
A gap is a gap: nothing here is claimed as done.

## Exploded assemblies

| Gap | Count | What would close it |
| --- | --- | --- |
| Complete vehicles whose GLB is a GitHub Release asset, so no exploded record exists | 612 of 709 | download the GLBs (about 1.1 GB) in CI, then re-run `build_all_exploded.py`; the builder only records a vehicle whose file it could read |
| Complete vehicles stored as a single node, so no exploded layout is claimed | 3 (`G3D-MINT-GEN-EV-AI-001`, `G3D-MINT-GEN-SEDAN-AI-001`, `G3D-MINT-GEN-SUV-AI-001`) | a source with the body split into separate parts; the AI-generated GLB has one mesh and one node |
| Mechanically verified assemblies | 0 of 10 systems | a source that documents parent/child relationships between parts of a system, with an evidence URL and date |
| Systems with any evidence-backed component relationship | 0 of 10 | the same evidence; `vehicle_coverage.json` records `fitment_claimed: false` and `mechanical_assembly_claimed: false` for every vehicle and system |

In the viewer, the exploded slider moves only the meshes whose node name matches a component
name in the record (84 of 101 components for `G3D-KHRONOS-CARCONCEPT-001`). Two nodes with
the same name share one offset and the unmatched meshes stay in place. Matching by glTF node
index rather than by name would close this; the loader does not expose the node index.

## Compatibility and fitment

| Gap | Count | What would close it |
| --- | --- | --- |
| Compatibility state A (OEM part number and OEM fitment source) | 0 of 726 | an OEM part number and a source naming the part for a listed vehicle |
| Compatibility state B (source-supported fitment) | 0 of 726 | a source documenting fitment without an OEM part number |
| Components with fitment evidence | 0 of 726 (all state C) | the evidence above; geometry never implies interchangeability |
| Brand-verified vehicles | 0 of 13 vehicle records | an asset whose brand a source verifies |
| Vehicles with any brand-verified asset | 0 (`vehicles_with_brand_verified_assets` in `ASSET_INDEX.json`) | the same |

## Missing part kinds

The discovery scan of the approved SimReady mirror found no candidate at all for these
groups (`reports/phase5/MISSING_PARTS_REPORT.md`):

- AC compressor, condenser, evaporator, blower motor, expansion valve — 0 candidates each;
- wiring harness — 0; EV inverter — 0; CVT transmission — 0; torque converter — 0;
- fasteners — 2 candidates only (`tool_clamp_c01` and `instrument_clamp_a01`), neither
  downloaded, licence and geometry unverified.

Of the 2595 GLB files in the mirror, 2246 are under 171 unclassified prefixes and 22 under
excluded prefixes; the plan maps 327 files. Closing the AC and transmission gaps needs the
prefix map extended for the relevant NVIDIA prefixes, then acquisition through a source
entry with its budget.

## Conversion

| Gap | Count | What would close it |
| --- | --- | --- |
| USD / USDA / USDC / USDZ to GLB | 0 converted; every stored asset is GLB | an OpenUSD (pxr) or USD-capable exporter in CI, with the preservation checklist in `NVIDIA_USD_CONVERSION_REPORT.md` |
| FBX to GLB | not supported | an FBX SDK or a stdlib FBX parser |

A USD conversion would lose the PhysX, MuJoCo and Newton payloads and the articulation
definitions; the report lists what must be preserved and what is recorded as lost.

## Viewer

| Gap | Count | What would close it |
| --- | --- | --- |
| Assets with no preview image | 60 of the first 250 list items (`preview_path` is null) | render a preview from the GLB and store it with the asset |
| The branch URLs of the CDN serve stale copies | 2 routes tested | use a commit-pinned or release URL in shared links; the branch URL cannot be forced to refresh from here |
| The live viewer opens one GLB at a time | — | nothing pending; comparison loads two, each compared at the same scale |

## Data the audit does not re-verify

- A GitHub Release asset is not in the checkout, so its file size, SHA-256 and geometry were
  not re-read; only its recorded metadata and its https `asset_url` were checked.
- A source URL is checked by scheme and host against the approved sources in
  `acquisition_plan.json`. Whether the page is still live is not fetched by the audit; the
  weekly discovery probe is what re-checks a source.
- 612 assets were never opened in the browser (they are Release assets); their metadata,
  preview paths and index entries were checked by the test suite instead.
