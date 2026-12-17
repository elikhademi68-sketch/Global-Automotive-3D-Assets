# Phase 5.1 — production verification and assembly expansion

Phase 5.1 verified the live viewer against the committed repository, expanded exploded
assembly records, audited every asset, added an automated test suite, and fixed the defects
that the checks found. Nothing was removed, no asset id was changed and no validation rule
was weakened.

Every count in this report is read from the committed data files (`ASSET_INDEX.json`,
`data/exploded/coverage.json`, `data/quality/audit.json`, `data/exploded/assemblies.json`).
Where a fact was checked in a live browser, the section says so and names the commit that
was served.

## Before and after

| Measure | Before Phase 5.1 | After Phase 5.1 |
| --- | --- | --- |
| Stored 3D assets | 1435 | 1435 (unchanged) |
| Complete vehicles | 709 | 709 (unchanged) |
| Individual components | 726 | 726 (unchanged) |
| Exploded assembly records | 1 (`CarConcept`) | 94 |
| Exploded records missing: GLB is a GitHub Release asset | not tracked | 612 |
| Exploded records missing: single-node GLB, nothing to separate | not tracked | 3 |
| Vehicle systems tracked for reusable assemblies | 7 | 10 |
| Mechanically verified assemblies | 0 | 0 (no source documents relationships) |
| Visual exploded assemblies in `assemblies.json` | 1 | 94 |
| Compatibility states A / B / C | 0 / 0 / 726 | 0 / 0 / 726 (unchanged) |
| Data quality findings | not audited | 0 findings across 1435 assets |
| Automated tests | 0 | 44 (all pass in CI) |

The asset count before Phase 5 was 1365; Phase 5 acquisition raised it to 1435. Phase 5.1
acquired no asset, so the count is still 1435.

## 1. Live viewer verification

The deployed viewer was opened in the browser at commit-pinned githack URLs (the branch URL
and `cdn.statically.io` served a cached older copy) and exercised through its test hooks.
Full evidence, including the two viewer defects found and fixed, is in
[`LIVE_VIEWER_VERIFICATION.md`](LIVE_VIEWER_VERIFICATION.md).

What was confirmed live at commit `8b846a2df72208957f46d8c02dfd838d96764b39`:

- the index loads: 1435 assets, 13 vehicle records, 46 manufacturers, 267 hierarchy nodes;
- every data file the viewer fetches exists and loads (`vehicles`, `manufacturers`,
  `compatibility`, `exploded`, `hierarchy`, `iranian`, `components`);
- the compatibility filter, brand, vehicle, category, accuracy and licence filters and the
  search return the counts the data supports (726 components in state C, 0 in A or B);
- comparison of a complete vehicle with a component works and carries the visual-only
  warning;
- a newly built exploded record loads for a Mint vehicle (5 of 5 nodes matched).

## 2. Exploded assembly expansion

`07_TOOLS_AND_CONVERSION/GLB_Optimization/build_all_exploded.py` writes one exploded
assembly record per complete vehicle whose GLB is in this checkout and has more than one
node. Records are built from the GLB's own node hierarchy and node TRS; no geometry is
invented and no relationship is claimed.

| Exploded coverage | Count |
| --- | --- |
| Complete vehicles | 709 |
| Exploded records after this run | 94 |
| Complete vehicles whose GLB is a GitHub Release asset (not in the tree) | 612 |
| Complete vehicles whose GLB has a single node | 3 |
| Complete vehicles whose local file is missing or unreadable | 0 |
| Complete vehicles skipped for a folder name clash | 0 |

The three single-node vehicles (`G3D-MINT-GEN-EV-AI-001`, `G3D-MINT-GEN-SEDAN-AI-001`,
`G3D-MINT-GEN-SUV-AI-001`) are AI-generated bodies stored as one node and one mesh. A single
node has no interior position to move, so no exploded layout is claimed for them; the test
suite re-reads each GLB and fails if such a skip is recorded for a GLB with more than one
reachable node.

`exploded_position` and `exploded_offset` are a computed radial direction from the assembly
centre (offset factor 0.25 of the assembly diagonal), `basis` is
`computed_radial_from_assembly_centre` and `mechanical_relationship_claimed` is false.

System coverage in `data/exploded/vehicle_coverage.json` and
`reports/phase5/ASSEMBLY_COVERAGE_REPORT.md` now names ten systems: engine, transmission,
suspension, steering, chassis, braking, cooling, electrical, body and HVAC. Every system
reports 0 mechanically verified assemblies and 94 visual assemblies; no system is claimed as
a verified assembly because no source in the repository documents the part relationships.

## 3. Automotive data quality audit

`07_TOOLS_AND_CONVERSION/Validation/audit_data_quality.py` audits all 1435 assets and writes
`data/quality/audit.json` and `reports/phase5/DATA_QUALITY_AUDIT.md`.

| Audit check | Result |
| --- | --- |
| Assets audited | 1435 |
| metadata.json read | 1435 |
| Repository files hashed | 823 |
| File hashes matched | 823 of 823 |
| Duplicate SHA-256 groups | 0 |
| Assets with at least one finding | 0 |
| Findings in total | 0 |

The audit checks duplicates, required and empty metadata fields, id and SHA agreement,
category and subcategory validity, asset type against category, component record presence,
licence in the allowed set, attribution flag against licence and attribution text, the
commercial-use flag, https and host of every source URL against the approved sources,
validation status, failed or rejected runs, local file presence, size and SHA-256 against
the file on disk, https `asset_url` for release assets and provenance in the intelligence
index. It reports and never edits an asset, a licence or an id.

## 4. Automated testing

`tests/` holds four standard-library unittest modules (44 tests):

- `test_asset_integrity.py` — index and metadata agreement, required keys, allowed values,
  stored files, release asset URLs, SHA-256 format, attribution text, the 100 MiB size cap;
- `test_metadata_consistency.py` — intelligence files, component records, compatibility
  counts, hierarchy, assemblies, vehicle coverage, exploded coverage, Iranian catalog;
- `test_viewer_compatibility.py` — every fetched path exists, meshopt support, controls,
  test hooks, URL parameters, search fields, visual-only warning, previews;
- `test_assembly_structure.py` — exploded record schema, source GLB agreement, computed
  layout basis, parent and hierarchy resolution, coverage of every complete vehicle.

CI runs `python -m unittest discover -s tests -v` after the generators and validators.
`github_checks` reported the `validate` workflow passing on `dc3f11d`, `b3800be` and
`6d4454e`. The bot commit `8b846a2` (the regenerated records) has no check run of its own,
because GitHub does not start a workflow for a push made with the workflow token. Re-running
the builders on `6d4454e` produced `1bc555e`, which only rewrites the coverage files to their
steady state: 94 records already present, 0 built, 612 Release assets, 3 single-node skips.

## 5. Defects found and fixed

| Defect | Where | Fix |
| --- | --- | --- |
| The viewer counted a compatibility state for all 1435 assets instead of the 726 components | `viewer/index.html` | state read from the component record only; a complete vehicle has none |
| The asset list rendered all 1435 items at once | `viewer/index.html` | 250 per page with a "Show more" control |
| List items had no preview image | `viewer/index.html` | lazy 44 px thumbnail and a preview in the loaded-asset HUD |
| The exploded coverage builder and the audit treated `storage: null` as a release asset | `07_TOOLS_AND_CONVERSION/GLB_Optimization/build_all_exploded.py`, `07_TOOLS_AND_CONVERSION/Validation/audit_data_quality.py` | in-tree means `download_status == "downloaded"` |
| The viewer printed "state C" for a complete vehicle in the compare table and the metadata panel | `viewer/index.html` | "not applicable (complete vehicle)" in compare; null in the metadata panel |
| A test compared the last character of the hierarchy list's string form with the component id | `tests/test_assembly_structure.py` | compare the last element |
| `validate_intelligence.py` required exactly seven systems | `07_TOOLS_AND_CONVERSION/Intelligence/validate_intelligence.py` | requires the ten systems and rejects duplicates |
| The report said "seven systems" | `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py` | names all ten |

Both the exploded coverage builder and the audit script were wrong in the same way: an
in-tree asset stores `storage: null`, so testing for the string `repository` treated seven
in-tree complete vehicles as Release assets. The build failed on the new coverage test that
caught it, the condition was fixed, and the regenerated coverage now reads 612 Release
assets, 3 single-node skips and 94 records.

## 6. What is verified and what is not

Verified in CI (each run's log, and the committed output files):

- all 44 tests pass; the intelligence validators, `validate_repo.py --write`,
  `inspect_glb.py --summary`, `audit_data_quality.py` and `build_all_exploded.py` run clean;
- the committed coverage files match the counts in this report.

Verified in a live browser at the commits named above: index load, filters, search,
comparison, previews, paging, exploded load for a Mint vehicle.

Not verified here:

- the 612 complete vehicles stored as GitHub Release assets have no exploded record: their
  GLB is not in the checkout and was not downloaded (about 1.1 GB in CI);
- the viewer's exploded slider moves only the meshes whose node name matches a component
  name in the record (84 of 101 components for `CarConcept`); unmatched meshes stay in
  place, and nodes with a repeated name share one offset;
- whether each source page is still live: the audit checks the scheme and host of a source
  URL, not the page; the weekly discovery probe re-checks sources;
- no asset has an OEM part number or fitment evidence, so compatibility states A and B stay
  at 0, and no vehicle has a brand-verified asset.

What can be checked next is listed in [`REMAINING_GAPS.md`](REMAINING_GAPS.md).
