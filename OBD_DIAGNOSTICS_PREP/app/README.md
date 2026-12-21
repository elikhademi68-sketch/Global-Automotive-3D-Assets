# OBD-II diagnostics app — read-only Step 1 data wiring

`index.html` is the standalone diagnostics page from
`OBD_DIAGNOSTICS_PREP/phase2/IMPLEMENTATION_ROADMAP.md` Step 1: it wires the
Workstream C wireframe screens to the Workstream A-D preparation JSON. It is a
static page with no build step, no adapter API and no remote script.

## Open it

- In FreeMilk, tap **Run**: `npm run build` writes a slim `dist/` (the hub page,
  viewer, garage, diagnostics app and every `.json` data file) and the preview
  serves that, so the upload stays well under the 100 MB published-site limit.
  Preview images, GLBs, photographs and per-asset `metadata.json` files are
  loaded from the repository's `main` branch on raw.githubusercontent.com (as in
  `viewer/index.html`).
- Through raw.githack (same host used for the wireframe review):
  `https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/workstream/obd-ai-diagnostics-prep/OBD_DIAGNOSTICS_PREP/app/index.html`
- Through any static server that serves the repository root:
  `/OBD_DIAGNOSTICS_PREP/app/index.html`.
- `file://` does not allow `fetch` of the JSON files; the app shows an explicit
  "Data load error" card with a Retry button instead of failing silently.

## What is wired (front-end → back-end)

| Screen | Read-only back-end file(s) |
| --- | --- |
| 1 · Vehicle identification | `data/workstream_d/iran_vehicle_coverage.json` (37 records, evidence badges, protocol research), `data/phase2/compatibility_evidence_matrix.json` (37 records, evidence items and gaps, `compatibility_claimed: false`) |
| 2 · OBD connection | `data/workstream_d/iran_vehicle_coverage.json#protocol_research` (generic standards and runtime identification plan); adapter status is honestly "not built" (Step 2) |
| 3 · Live sensors | `data/workstream_c/screen_specs.json` (default PID list), `data/phase2/dtc_relationships.json` (PID labels from `sensor_pids`/`sensor_labels`); no samples, every value "—" |
| 4 · DTC list | `data/workstream_b/dtc_knowledge_base_phase2.json` (454 generic records), `data/phase2/dtc_coverage_report.json` (coverage basis and counts) |
| 5 · Component map | `data/workstream_a/asset_index.json` (priority acquired assets and discovered-only candidates), `data/phase2/asset_intelligence_audit.json` (1,054-asset audit, 16 missing expected components), `ASSET_INDEX.json` (preview paths, read-only) |
| 6 · Fault explanation | `data/workstream_b/dtc_knowledge_base_phase2.json`, `data/phase2/dtc_relationships.json` (sensor/PID, component and procedure links), `data/workstream_b/verification_model.json` (confirmation vocabulary) |
| 7 · Report | the local session plus the KB and vehicle records; JSON / Markdown / Print / Copy summary export |

The page also shows a per-file **Data status** list; a failed file produces an
explicit error card with a Retry button, and screens that need it stay in the
error state.

## Evidence rules kept visible

- Every code marked in the session is labelled "Marked by user — not read from
  an ECU"; the adapter layer is roadmap Step 2.
- Every cause is "Possible cause — not confirmed"; `confirmed_fault` is null in
  the generic KB and no confirmation is offered before Step 6 (recorded test with
  measured value and service limit).
- A discovered candidate is listed under "Not in the library yet" as "Discovered
  only — not downloaded" (`sha256: null`, `validation_status: not_downloaded`)
  and is never counted as acquired.
- Compatibility is never claimed: the matrix reports 0 claims and stored assets
  stay compatibility state C. The component map is labelled "Visual reference
  only — not a fitment or wiring claim".
- An unknown DTC shows the raw code and "No generic explanation is recorded for
  this code" without invented causes or tests.
- VIN is not decoded (decoder not configured), manual selection says "Selected
  by user — not verified by VIN", and report VIN is masked by default.
- No adapter, demo reading or placeholder 3D model is faked in Step 1.

## Validation

```bash
node scripts/build-site.js
python3 OBD_DIAGNOSTICS_PREP/tools/validate_app.py
python3 -m unittest tests.test_diagnostics_app
```

`validate_app.py` uses only the Python standard library and runs in the
dedicated `.github/workflows/obd_diagnostics_prep.yml` workflow, which also runs
`node scripts/build-site.js` and fails if `dist/` would exceed 100 MB. The
validator does not render the page; open the URL above to check the browser
behaviour.

## Not in Step 1

Adapter discovery/connection (Web Serial/Web Bluetooth/DemoDriver), live PID
polling, Mode 02/03/07/0A/04 reads, recorded test confirmation, the 3D
component map and IndexedDB session storage remain roadmap Steps 2-8.
