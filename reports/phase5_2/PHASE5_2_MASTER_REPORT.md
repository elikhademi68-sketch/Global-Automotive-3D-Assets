# Phase 5.2 master report — automotive intelligent parts database

Phase 5.2 built the data platform on top of the Phase 5.1 library: a normalized
entity graph, a 14-system taxonomy at the asset level, exploded hierarchies for
every assembly record, a mechanical validation framework with four separate states,
OEM identification records with confidence and provenance, a four-state
compatibility engine with an evidence trail, a bounded and resumable Release-asset
acquisition pipeline with one executed batch, a unified quality audit, schema
versioning with a migration, 95 new automated tests, and a viewer that reads the
new data. No asset was deleted, no asset id or licence was changed, and no
existing validator was weakened.

Every number below is read from the committed documents named beside it; the
summary counts are also in `data/phase5_2/index.json`, written by
`07_TOOLS_AND_CONVERSION/Intelligence/build_phase5_2.py`.

## 1. Executive summary

| Item | Result |
| --- | --- |
| Stored assets | 1435 (unchanged) |
| Complete vehicles / components | 709 / 726 (unchanged) |
| Exploded assembly records | 94 of 709; the other 615 are 612 Release-asset GLBs and 3 single-node GLBs |
| Exploded hierarchy nodes | 1781, max depth 3, 427 component groups, 0 orphan parents, 0 cycles |
| Mechanical systems tracked | 14 (was 10); 726 component assets assigned, 0 unassigned |
| Mechanical validation | STRUCTURALLY_VALID 94, VISUALLY_EXPLODED 94, SEMANTICALLY_CLASSIFIED 94, MECHANICALLY_VERIFIED 0 |
| OEM identifications | 1435 records, all UNKNOWN; 0 OEM part numbers; 0 manufacturer identities |
| Compatibility engine | components A 0 / B 0 / C 726 / D 0; vehicles C 13 |
| Release-asset inventory | 612 assets, 1,166,644,560 bytes expected, all URLs https on an approved host |
| Release-asset downloads | 3 verified (6,522,772 bytes), 609 pending, 0 failed, 1 recorded run |
| Entity graph | 5629 entities, 5692 edges, 14 edge types |
| Unified audit | 0 errors, 0 warnings, 2 info findings over the whole audited dataset |
| Automated tests | 139 (was 44), all passing |
| CI | `validate` and `acquire-release-assets` green |

## 2. Before and after

| Measure | Phase 5.1 | Phase 5.2 |
| --- | --- | --- |
| Stored assets | 1435 | 1435 |
| Exploded assembly records | 94 | 94 (no new record: no new GLB in the tree) |
| Systems tracked | 10 (category level) | 14 (asset level), the 10 category systems kept |
| Component assets with a system | not tracked | 726 of 726 |
| Hierarchy nodes / groups | not tracked | 1781 / 427 |
| Validation states | none | 4 states over 94 assemblies |
| OEM identification records | none | 1435 |
| Compatibility states | A/B/C | A/B/C/D plus score and evidence trail |
| Entity graph | none | 5629 entities / 5692 edges |
| Release assets verified | 0 | 3 |
| Release assets pending | 612 | 609 |
| Quality findings | 0 over the Phase 5.1 checks | 0 errors, 0 warnings, 2 info |
| Tests | 44 | 139 |

## 3. Workstream status

| Workstream | Status | Evidence |
| --- | --- | --- |
| A — Release asset acquisition | Implemented and executed in part | `fetch_release_assets.py`, `acquire_release_assets.yml` run 50183969370 verified 3 GLBs; 609 remain pending (bounded batches) |
| B — Exploded assembly expansion | Implemented; coverage at the technical maximum without downloads | 94 records, 1781 hierarchy nodes, 14 systems, `data/exploded/hierarchies.json` |
| C — Mechanical validation | Implemented | 12 checks over 94 assemblies, 4 states, `data/mechanical/validation.json` |
| D — OEM part identification | Implemented; no part number exists to record | 1435 identification records, all UNKNOWN, `data/oem/identifications.json` |
| E — Vehicle compatibility intelligence | Implemented | 4 states, 726 component + 13 vehicle assessments, rule and score trail, `data/compatibility/engine.json` |
| F — Interactive viewer | Implemented and verified live | 24 new controls/panels, `viewer/index.html`, `LIVE_VIEWER_VERIFICATION.md` |
| Data architecture | Implemented | `data/graph/index.json` + `edges.json`, stable ids, schema versions, one migration |
| Data quality | Implemented | `audit_phase5_2.py`, 0 errors / 0 warnings / 2 info, `DATA_QUALITY_AUDIT.md` |
| Testing and CI | Implemented | 139 tests, `validate.yml` + `acquire.yml` run the 5.2 builder, `acquire_release_assets.yml` for the download |

## 4. Asset acquisition statistics

Source: `data/acquisition/release_inventory.json`, `release_downloads.json`,
`reports/phase5_2/ACQUISITION_REPORT.md`, `REMAINING_DOWNLOADS.md`.

- Release-asset complete vehicles inventoried: **612**; every `asset_url` is https
  on an approved host; expected total **1,166,644,560 bytes** (about 1.09 GiB).
- One bounded run (limit 3 assets, 8 MB budget, concurrency 2, timeout 45 s,
  retries 3) verified three GLBs by size, SHA-256 and GLB parse:
  - `G3D-MINT-VEH-1920S-BOATTAIL-SPEEDSTER` — 2,545,584 bytes, 19,268 triangles;
  - `G3D-MINT-VEH-1920S-ROADSTER-CAR` — 2,207,284 bytes, 19,504 triangles;
  - `G3D-MINT-VEH-1920S-VINTAGE-TOURING-CAR` — 1,769,904 bytes, 19,428 triangles.
- Verified: **3**; pending: **609**; failed: **0**. The verified files are kept as
  a workflow artifact (`release-asset-glbs`, 14 days) and no binary enters git.
- The three verified files are single-node Mint vehicles, so they would be
  `skipped_single_node` for the exploded builder even when downloaded.
- Each run is bounded by the asset limit and the byte budget; a partial file is
  resumed with `Range: bytes=<have>-`; a failed check deletes the file and
  refetches once; a verified record is never overwritten. The local test server
  exercises resume, checksum mismatch, size mismatch, corrupted bytes, HTTP error
  and the asset and byte limits.

## 5. Assembly coverage

Source: `data/exploded/hierarchies.json`, `data/systems/index.json`,
`data/exploded/index.json`, `reports/phase5_2/ASSEMBLY_EXPANSION_REPORT.md`,
`ASSEMBLY_COVERAGE.md`.

| Measure | Value |
| --- | --- |
| Complete vehicles | 709 |
| Exploded records | 94 (every complete vehicle whose GLB is in the tree and has more than one node) |
| Missing: Release-asset GLB | 612 (3 of them now verified by download) |
| Missing: single-node GLB | 3 |
| Hierarchy nodes | 1781 |
| Nodes with a mesh | 1341 |
| Assemblies with at least one parent/child level | 90 |
| Deepest level reached | 3 |
| Assemblies by deepest level | 0: 4, 1: 88, 2: 1, 3: 1 |
| Component groups (root subtree with more than one node) | 427 |
| Orphan parent references | 0 |
| Assemblies with a parent cycle | 0 |
| Systems | 14 (engine, transmission, drivetrain, suspension, steering, braking, electrical, cooling, exhaust, fuel, hvac, body, chassis, fasteners) |
| Component assets assigned | 726 (by category default 698, by subcategory override 28) |
| Drivetrain assets moved out of `Transmission_Components` | 28 (differentials and drive shafts) |
| Vehicle systems in `data/exploded/assemblies.json` | 10 (unchanged shape) |
| Mechanically verified assemblies | 0 |

The 10-system category mapping of Phase 5 is kept in
`data/exploded/assemblies.json` so every existing reader keeps working; the
asset-level taxonomy is `data/systems/index.json`, and the viewer's system filter
reads it.

## 6. Mechanical verification statistics

Source: `data/mechanical/validation.json`, `MECHANICAL_VALIDATION_REPORT.md`.

| State | Assemblies | Meaning |
| --- | --- | --- |
| STRUCTURALLY_VALID | 94 | required fields, hierarchy, transforms, ids, mesh references and node identity all hold |
| VISUALLY_EXPLODED | 94 | a radial exploded layout exists (at least two nodes) |
| SEMANTICALLY_CLASSIFIED | 94 | at least one component name matched the system keyword table |
| MECHANICALLY_VERIFIED | 0 | needs a mechanical claim plus a parent-edge evidence record with URL and date |

- Checks R1–R10 pass for all 94 assemblies; R11 (completeness) and R12 (mechanical
  evidence) are `not_verifiable` for all 94.
- Node identity against the source GLB: **high** confidence for all 94 (node
  index, name and mesh index read from the GLB).
- Semantic classification: 1488 of 1781 components matched a system keyword
  (body 1281, electrical 179, braking 14, steering 11, chassis 1, drivetrain 1,
  engine 1); 293 unmatched, recorded as unclassified rather than guessed.
- Info findings (not defects) are counted per assembly: coincident pivots (a
  shared world position), and components with neither a mesh nor a child.
- Completeness is `not_verifiable`: no source states the part list a vehicle must
  contain, so no assembly is called complete or incomplete.

## 7. OEM identification statistics

Source: `data/oem/identifications.json`, `data/oem/index.json`,
`OEM_IDENTIFICATION_REPORT.md`.

| Measure | Value |
| --- | --- |
| Assets with an identification record | 1435 |
| CONFIRMED / HIGH_CONFIDENCE / POSSIBLE / UNKNOWN | 0 / 0 / 0 / 1435 |
| Assets with an OEM part number | 0 |
| Assets with a manufacturer identity | 0 |
| Assets with a vehicle application | 0 |
| Accepted cross-reference entries | 0 |

Every record carries its source (`metadata.json`), evidence text, confidence,
verification status, recorded date (the asset's own `date_added`, never a build
timestamp) and null fields where nothing is known. The brand field is recorded as
`Unbranded`, which states that the source names no brand, so the manufacturer and
part number stay null. No part number was invented and none was inferred from a
name or from geometry.

## 8. Compatibility statistics

Source: `data/compatibility/engine.json`, `COMPATIBILITY_INTELLIGENCE_REPORT.md`.

| State | Components | Vehicles |
| --- | --- | --- |
| A — verified compatible | 0 | 0 |
| B — evidence-supported | 0 | 0 |
| C — insufficient evidence | 726 | 13 |
| D — verified incompatible | 0 | 0 |

- The engine's A/B/C counts equal the Phase 5 compatibility index (0 / 0 / 726).
- Every component assessment carries a decision rule, a confidence score and an
  evidence trail; every state C assessment records that no accepted entry exists
  and that its candidate vehicles are category coverage only.
- Confidence score: 10 for every component (base of state C, no manufacturer
  identity bonus); the formula is `base(state) + 5 with a manufacturer identity`,
  capped at 100.
- Rules E1–E7 include the two constraints: visual similarity never raises a state
  (E6) and missing evidence is never read as compatibility (E5). State D needs an
  entry in `incompatibility_evidence.json` with URL and date; the drop is empty, so
  D is 0 and no vehicle is called incompatible.

## 9. Viewer improvements

Source: `VIEWER_IMPROVEMENTS.md`, `LIVE_VIEWER_VERIFICATION.md`.

- New: entity kind badges (complete vehicle / individual component / exploded
  assembly), the 14-system filter, search by manufacturer, vehicle and year,
  interactive component tree (101 rows for the concept car, indented by level),
  select / hide / show / isolate / reset transforms / reset camera, component
  metadata panel, OEM identification panel, compatibility engine panel with the
  rule-by-rule trail, data confidence panel and missing-data explanations.
- The exploded slider now matches by the glTF parser's node association
  (`assoc.nodes`) and falls back to name-plus-occurrence; the live page reports
  `matchMethod: gltf_node_index`.
- Original transforms are kept at load and restored by Reset transforms, so an
  offset never accumulates.
- Live checks are recorded at commit `98301a7`; the last commit of the phase
  changes only the wording of the assembly counter.

## 10. Data quality findings

Source: `data/quality/audit_phase5_2.json`, `DATA_QUALITY_AUDIT.md`.

Audited: 1435 assets, 1435 metadata files, 823 local files, 726 component
records, 94 exploded assemblies, 94 mechanical validations, 1435 OEM
identifications, 726 compatibility assessments, 13 vehicle records, 13 vehicle
assessments, 5692 graph edges, 726 system assignments, 612 release inventory
records, 12 provenance sources.

| Severity | Findings |
| --- | --- |
| error | 0 |
| warning | 0 |
| info | 2 (no OEM part number is recorded; no vehicle has a state A component) |

One audit defect was fixed during the phase: the vehicle check read a top-level
`compatibility_state` that a vehicle record does not carry (it is
`compatible_components.state`), which produced 13 false warnings. After the fix
the audit reports 0 warnings.

## 11. Test results

- 139 tests in 8 modules (was 44 in 4): `test_asset_integrity`,
  `test_metadata_consistency`, `test_viewer_compatibility`,
  `test_assembly_structure`, plus new `test_acquisition_release` (local HTTP
  server with Range, resume, checksum, size, corruption, limits),
  `test_phase5_2_platform` (systems, hierarchies, graph, schemas),
  `test_mechanical_validation`, `test_oem_identification`,
  `test_compatibility_engine` (including rule fixtures), `test_schema_migrations`
  (v1.0 → v1.1 migration, idempotency, unknown versions) and
  `test_viewer_phase5_2`.
- CI: `validate` passed on `73eeee9`, `60e3a22`, `8a05b97`, `58b6dfbf`; the
  `acquire-release-assets` workflow passed on `8a05b97`.

## 12. Remaining technical limitations

- 609 Release-asset GLBs are not verified yet; each run is bounded (3 assets,
  8 MB by default), so finishing them takes several dispatched runs.
- The 3 verified Mint vehicles are single-node GLBs: no exploded layout is
  possible for them.
- `MECHANICALLY_VERIFIED` is 0: no source documents the parent/child
  relationships of a system with an evidence URL and date.
- Completeness is `not_verifiable`: no reference part list exists.
- No OEM part number, manufacturer identity, fitment statement or incompatibility
  entry exists; states A, B and D are therefore 0, and the vehicle state is C.
- The viewer's exploded slider moves mesh objects, not glTF node groups: a node
  with several primitives moves each primitive by the same offset (109 mesh
  objects over 101 nodes for the concept car).
- The parent/child tree walks glTF scene-graph edges; a mechanical joint needs a
  source document.

## 13. External dependencies

- **GitHub Release assets** (`assets-mint-vehicles-2026-12`): the 609 pending GLBs
  live there; the workflow downloads them with the repository's own release URLs.
- **An OEM parts catalogue** (or a licensed service document) is needed to record
  an OEM part number, a fitment statement or an incompatibility; no catalogue was
  searched or licensed, so the cross-reference and incompatibility drops are
  empty on purpose.
- **A source document** (a workshop manual or a supplier drawing) is needed for a
  mechanically verified assembly.

## 14. Commits and CI

- Last verified code/data commit of the phase before this report:
  **`58b6dfbf1c31ecd9113b2de890eea4c630b503e1`** (viewer counter wording); the
  data commit before it is **`98301a71812f27102643c001e0799c60b0ac11a2`**
  (three verified Release-asset downloads).
- `validate` workflow on `58b6dfbf`: **passed**. The bot commit that regenerates
  the data on top of it carries no workflow run of its own (GitHub does not start
  a run for a push made with the workflow token).
- This report and the other hand-written files of `reports/phase5_2/` are added
  in the commit immediately after `58b6dfbf`; that commit's SHA is reported in the
  chat answer.

## 15. Roadmap priorities

| Priority | Item | State |
| --- | --- | --- |
| 1 | Verify the remaining 609 Release-asset GLBs in bounded runs | in progress |
| 2 | Export the comparison table as CSV or Markdown (ticket open) | pending |
| 3 | Show the NVIDIA source audit in the viewer (ticket open) | pending |
| 4 | Add a verified OEM cross-reference entry (needs a licensed catalogue) | blocked on external data |
| 5 | Mechanical evidence for a system assembly (needs a source document) | blocked on external data |

Roadmap changes this turn: the parent/child assembly walk ticket is done (the
viewer walks, selects and highlights the nodes of a loaded exploded assembly);
the exploded-assemblies-for-every-vehicle ticket stays in progress because 609
Release assets remain.
