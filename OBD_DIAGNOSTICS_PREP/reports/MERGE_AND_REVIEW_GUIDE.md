# Merge and review guide

Branch: `workstream/obd-ai-diagnostics-prep` (created from `main` at `b993987` at the
start of this workstream).
Scope: **only** `OBD_DIAGNOSTICS_PREP/`.

Note on concurrent work: while this workstream was prepared, other work advanced
`main` and this branch already contains later concurrent commits (its tip before this
workstream's commit was `acfb521`, a merge of main). This workstream did not merge,
rebase, reset or push; it adds new files on top of the branch. When merging later,
rebase or merge this branch onto the then-current `main` and preserve all concurrent
commits.

## Concurrency and Git rules followed

- Dedicated branch used; no `git reset`, `git clean`, force-push or `git add .`.
- `garage/` and `OBD_AUTOMOTIVE_AUDIO/` paths were not modified.
- `.github/workflows/` (shared CI) was not modified.
- No existing repository file was modified; all deliverables are new files under
  `OBD_DIAGNOSTICS_PREP/`.
- The commit (when made) stages only the explicit `OBD_DIAGNOSTICS_PREP` path, so any
  concurrent changes outside it remain in the working tree untouched.
- The branch was created from the existing `main` tip (`b993987`); this branch is not
  pushed and no pull request is open.

## Files in this workstream

```
OBD_DIAGNOSTICS_PREP/
├── README.md
├── ARCHITECTURE_INTEGRATION.md
├── WORKSTREAM_MANIFEST.json
├── data/
│   ├── source_manifest.json
│   ├── workstream_a/asset_index.json
│   ├── workstream_b/dtc_knowledge_base.json
│   ├── workstream_b/verification_model.json
│   ├── workstream_c/screen_specs.json
│   └── workstream_d/iran_vehicle_coverage.json
├── schemas/
│   ├── workstream_a_asset_index.schema.json
│   ├── workstream_b_dtc_kb.schema.json
│   ├── workstream_c_screen_specs.schema.json
│   └── workstream_d_iran_vehicles.schema.json
├── tools/
│   ├── build_workstream_a_index.py
│   └── validate_workstream.py
├── ux/
│   ├── DIAGNOSTIC_UX_SPECIFICATION.md
│   ├── diagnostic_flow_wireframes.html
│   └── sample_diagnostic_report.md
└── reports/
    ├── WORKSTREAM_A_ASSET_DISCOVERY.md
    ├── WORKSTREAM_B_DTC_KNOWLEDGE_BASE.md
    ├── WORKSTREAM_C_UX_SPECIFICATION.md
    ├── WORKSTREAM_D_IRAN_COVERAGE.md
    ├── EVIDENCE_REPORT.md
    └── MERGE_AND_REVIEW_GUIDE.md
```

## Review order

1. `README.md` — scope, boundaries and statuses.
2. `reports/EVIDENCE_REPORT.md` — evidence register, limits and conflicts.
3. `data/source_manifest.json` and `data/workstream_b/verification_model.json` —
   shared evidence vocabulary.
4. Workstream reports A-D and their datasets.
5. `ux/DIAGNOSTIC_UX_SPECIFICATION.md` and the HTML wireframe deck.
6. `ARCHITECTURE_INTEGRATION.md` — integration-ready architecture.

## Checks to run before merge (on a machine with a shell)

```bash
# 1. Confirm only this workstream changed
git diff --stat main...HEAD -- . ':(exclude)OBD_DIAGNOSTICS_PREP'
# expected: no output (nothing outside OBD_DIAGNOSTICS_PREP changed on this branch)

# 2. Structural validator (standard library only)
python3 OBD_DIAGNOSTICS_PREP/tools/validate_workstream.py

# 3. Optional: build the full existing-asset index from metadata.json files
python3 OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py
# writes data/workstream_a/asset_index.full.json (not committed by default)

# 4. Existing repository validator (unchanged by this workstream)
python3 07_TOOLS_AND_CONVERSION/Validation/validate_repo.py
```

Note: the tools could not be executed in this phone environment; the committed JSON was
written directly and has not been machine-validated here.

## Merge strategy

- Squash or rebase the branch on `main`; keep the merge to new files under
  `OBD_DIAGNOSTICS_PREP/` only.
- Do not modify shared CI during merge. If validation is wanted in CI, add a dedicated
  workflow in a separate change (not part of this workstream).
- If `main` has moved (e.g. the in-progress roadmap item for exploded assemblies or
  other concurrent work), rebase only this branch's commit; no existing file in this
  workstream conflicts with existing paths.
- After merge, the future implementation work (adapter layer, session store, viewer
  integration) can consume the datasets read-only and the architecture document without
  changing this preparation folder.

## Known limitations to carry into review

- No network downloads of candidate assets; 8 candidates are discovered-only.
- No OBD hardware read; Workstream C implementation is future work.
- Workstream B definitions are generic/secondary; no confirmed faults.
- Workstream D has zero vehicle-specific protocol evidence; EF7 ECU calibration names
  are secondary and not field-verified.
- Full-library builder script and structural validator were not run here.
- HTML wireframe deck was not browser-rendered/checked here.
