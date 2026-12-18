# OBD-II AI Vehicle Diagnostics — preparation workstream

Independent preparation workstream (Workstreams A-D) for an AI vehicle diagnostics
project. It is **not** Garage Simulator and **not** `OBD_AUTOMOTIVE_AUDIO`; it does not
merge those projects and does not modify their files. All deliverables are new files
under `OBD_DIAGNOSTICS_PREP/` on the dedicated branch
`workstream/obd-ai-diagnostics-prep`. No shared CI workflow was modified.

Evidence date: 2026-12-18. Status: preparation deliverables complete; runtime app and
OBD adapter layer are not built.

## Read first

- [`ARCHITECTURE_INTEGRATION.md`](ARCHITECTURE_INTEGRATION.md) — integration-ready
  architecture: module map, data contracts, adapter/protocol design, evidence and
  diagnostic reasoning, asset integration, rollout phases and open questions.
- [`reports/EVIDENCE_REPORT.md`](reports/EVIDENCE_REPORT.md) — consolidated evidence
  register, what is verified/repository-record/secondary/missing, conflicts and
  limitations.
- [`WORKSTREAM_MANIFEST.json`](WORKSTREAM_MANIFEST.json) — machine-readable manifest
  of deliverables, counts and verification status.
- [`reports/MERGE_AND_REVIEW_GUIDE.md`](reports/MERGE_AND_REVIEW_GUIDE.md) — review
  order, validation commands, merge strategy and concurrency rules.

## Workstreams and deliverables

| Workstream | Deliverable | Dataset / documents |
| --- | --- | --- |
| A — Automotive Visual Asset Library | Diagnostic priority index of existing stored assets + discovered candidates (not acquired) | [`data/workstream_a/asset_index.json`](data/workstream_a/asset_index.json) · [`reports/WORKSTREAM_A_ASSET_DISCOVERY.md`](reports/WORKSTREAM_A_ASSET_DISCOVERY.md) |
| B — Automotive Fault Knowledge Base | 36 generic DTC records with possible causes, tests, source refs, evidence quality and verification status | [`data/workstream_b/dtc_knowledge_base.json`](data/workstream_b/dtc_knowledge_base.json) · [`data/workstream_b/verification_model.json`](data/workstream_b/verification_model.json) · [`reports/WORKSTREAM_B_DTC_KNOWLEDGE_BASE.md`](reports/WORKSTREAM_B_DTC_KNOWLEDGE_BASE.md) |
| C — Diagnostic UX Specification | Seven implementation-ready screen specs, UX spec, static wireframe deck, sample report; no backend changes | [`data/workstream_c/screen_specs.json`](data/workstream_c/screen_specs.json) · [`ux/DIAGNOSTIC_UX_SPECIFICATION.md`](ux/DIAGNOSTIC_UX_SPECIFICATION.md) · [`ux/diagnostic_flow_wireframes.html`](ux/diagnostic_flow_wireframes.html) · [`ux/sample_diagnostic_report.md`](ux/sample_diagnostic_report.md) · [`reports/WORKSTREAM_C_UX_SPECIFICATION.md`](reports/WORKSTREAM_C_UX_SPECIFICATION.md) |
| D — Iran Vehicle Coverage | 37 vehicle records (24 existing preserved + 13 new), 16 additional model-name entries, generic protocol candidates and runtime identification plan | [`data/workstream_d/iran_vehicle_coverage.json`](data/workstream_d/iran_vehicle_coverage.json) · [`reports/WORKSTREAM_D_IRAN_COVERAGE.md`](reports/WORKSTREAM_D_IRAN_COVERAGE.md) |

Shared: [`data/source_manifest.json`](data/source_manifest.json) (every source ID and
what it supports), [`schemas/`](schemas/) (four JSON schemas),
[`tools/`](tools/) (builder + structural validator, standard library only).

## What the deliverables say (in one table)

| Item | Count / value | Verification |
| --- | --- | --- |
| Diagnostic-relevant stored assets inventoried by count | 1,054 | README status table + data/components counts (existing repository records) |
| Priority acquired asset records in the index (existing in repo) | 14 | Fields copied from committed `metadata.json`; valid GLB status, SHA-256 present |
| Discovered asset candidates | 8 | Not downloaded; SHA-256 null; validation `not_downloaded`; never counted as acquired |
| New assets acquired by this workstream | 0 | none |
| DTC records | 36 (32 P, 2 C, 2 U) | Generic SAE-style definitions from secondary public tables |
| DTCs with a confirmed fault | 0 | `confirmed_fault: null` on every record |
| UX screens specified | 7 | Screen contracts + static wireframes |
| Iran vehicle records | 37 (24 existing + 13 new) | Depends on cited sources; all `compatibility_claim: none` |
| Vehicles with engine evidence | 8 | Wikipedia secondary sources, not field-verified |
| Vehicles with ECU variant evidence | 4 (EF7 calibration-family names only) | Not ECU part numbers; not field-verified |
| Vehicles with protocol evidence | 0 | Runtime identification plan only |

## Honesty rules enforced

- Acquired vs discovered: existing stored assets are marked `acquired_existing_in_repo`;
  candidates are `discovered_only` with null SHA-256 and `validation_status:
  not_downloaded`. Candidates are never counted as acquired.
- Possible vs confirmed: every cause is `confirmed: false`; every KB record has
  `confirmed_fault: null`. Confirmation requires a vehicle-specific test/measurement
  against a service limit (recorded in a future session), not a code being stored or a
  cause being common.
- Evidence labels: every source has a type, URL, accessed date, evidence quality and
  limitations in `data/source_manifest.json`.
- No invented compatibility: Workstream D has `compatibility_claim: none` for every
  vehicle; protocol lists are empty without vehicle-specific evidence; asset
  compatibility state is copied unchanged (all `C`).
- No OEM/standard claim: SAE J2012/J1979 are cited via the public Wikipedia pages; the
  official standard texts were not accessed.
- Wikipedia cautions: pages used for Iran coverage carry maintenance notices
  (unsourced statements / suspected LLM text); the EF4/Runna engine association is
  recorded as conflicting.

## Validation

Standard library only; written for a machine with Python 3.10+:

```bash
python3 OBD_DIAGNOSTICS_PREP/tools/validate_workstream.py
python3 OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py
```

Neither tool could be executed in this phone environment; the committed JSON was
written directly and is not machine-validated here. The existing repository validator
was not modified or rerun.

## Boundaries and Git

- Dedicated branch `workstream/obd-ai-diagnostics-prep` from `main` (`b993987`).
- Only new paths under `OBD_DIAGNOSTICS_PREP/` are added.
- `garage/`, `OBD_AUTOMOTIVE_AUDIO/` and `.github/workflows/` were not modified.
- No `git reset`, `git clean`, force-push or `git add .` was used.
- Workstream commit (if made) stages only the explicit `OBD_DIAGNOSTICS_PREP` path; no
  push or pull request is done automatically.
