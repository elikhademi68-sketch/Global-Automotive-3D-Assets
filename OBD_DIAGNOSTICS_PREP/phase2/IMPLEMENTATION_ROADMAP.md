# Implementation Roadmap — OBD-II AI Vehicle Diagnostics

Status: Phase 2 roadmap. Production integration has **not** started. The
readiness gate (Phase 0) must be reviewed and passed first.
Evidence date: 2026-12-18.

The roadmap converts the Phase 1/Phase 2 preparation deliverables into
production work. Each step is independently reviewable, keeps the existing
repository untouched unless the step explicitly adds diagnostic paths, and ends
with an acceptance check. No step may weaken the evidence rules: generic causes
stay possible causes until a vehicle-specific test with a service limit is
recorded; compatibility is never inferred from a name.

## Gate 0 — Phase 2 readiness review (must pass before any production code)

Inputs:
[`PHASE2_READINESS_REPORT.md`](PHASE2_READINESS_REPORT.md),
[`VALIDATION_REPORT.md`](VALIDATION_REPORT.md),
[`ASSET_INTELLIGENCE_AUDIT.md`](ASSET_INTELLIGENCE_AUDIT.md),
[`DTC_COVERAGE_REPORT.md`](DTC_COVERAGE_REPORT.md),
[`COMPATIBILITY_EVIDENCE_MATRIX.md`](COMPATIBILITY_EVIDENCE_MATRIX.md),
[`BROWSER_VERIFICATION_REPORT.md`](BROWSER_VERIFICATION_REPORT.md),
[`OBD_INTEGRATION_ARCHITECTURE.md`](OBD_INTEGRATION_ARCHITECTURE.md).

Exit criteria:
- validation report status PASSED with 0 errors (warnings reviewed);
- all 12 schema checks pass; 10 custom checks pass;
- asset audit covers all 1,054 assets; discovered candidates remain not acquired;
- DTC KB expanded to 454 records with 10 procedures; every confirmed_fault null;
- compatibility matrix has 37 vehicles, 0 compatibility claims, explicit gaps;
- all 7 wireframes rendered at mobile/desktop and reported issues resolved;
- reviewer accepts that ECU/protocol evidence is low/medium applicability only.

## Step 1 — Read-only data wiring (UI shell, no adapter)

Scope: a standalone diagnostics page outside the existing `viewer/index.html`
(or a new `viewer/diagnostics/` folder in a later change) that bundles the
Phase 1/2 JSON read-only and renders:
- vehicle identification with Workstream D records/evidence badges;
- DTC list/explanation from the expanded KB (raw code when unknown);
- component-map system/component list and acquired-asset metadata;
- report skeleton with "no vehicle-verified findings recorded".

Acceptance:
- no existing file changed; no adapter/network;
- every evidence badge/field comes from the data file, not hardcoded;
- schema/data load errors show an explicit error state;
- tests cover unknown DTC, missing evidence, candidate vs acquired asset.

## Step 2 — Adapter layer and connection flow

Scope: `ObdAdapter` interface, `WebSerialElm327Driver`, `DemoDriver`; connection
state machine from `OBD_INTEGRATION_ARCHITECTURE.md`; protocol reported by
adapter; supported-PID bitmaps; voltage guard; error taxonomy/retry.

Acceptance:
- permission denied / no adapter / ignition off / no response / unsupported
  protocol / low voltage each have a distinct state and retry;
- unsupported PIDs are not zero;
- demo mode is labelled demo;
- simulator fixtures cover ELM327 init and malformed/timeout responses;
- clear is not implemented yet.

## Step 3 — ECU identification and protocol report

Scope: Mode 09 PID 02/04/06/0A and Mode 01 PID 1C capture; raw-byte storage;
vehicle context match/mismatch; no compatibility claim; display of Phase 2
matrix evidence leads with source/applicability confidence.

Acceptance:
- missing services/PIDs produce `not_supported`, not empty strings/zeros;
- raw bytes and decoded values saved with timestamp and source;
- a different VIN/record mismatch is shown, not silently overwritten;
- tests verify no name-based compatibility inference.

## Step 4 — DTC reading, freezing and clearing

Scope: Mode 03/07/0A read; Mode 01 PID 01 monitor status; Mode 02 freeze-frame
snapshot; DTC status separation; clear confirmation modal and Mode 04 state
machine; pre/post-clear record.

Acceptance:
- stored/pending/permanent retained separately; unsupported mode shown as such;
- no clear without confirmation; clear disabled below voltage threshold;
- pre-clear snapshot recorded; post-clear read stored;
- permanent codes remain shown until verified gone;
- tests cover multiple statuses of same code, multi-frame response, clear
  failure and confirming that clearing is not a repair.

## Step 5 — Live sensor dashboard and logging

Scope: supported PID polling, default dashboard, PID detail sheet, staleness,
attention thresholds, logging/export CSV/JSON.

Acceptance:
- only supported PIDs polled; unsupported/stale never zero;
- sample age visible; stop polling on hide/disconnect;
- export includes raw bytes, decoded value/unit, timestamp, session id;
- attention thresholds labelled not a diagnosis.

## Step 6 — Evidence-based test recording and confirmation

Scope: test result form (measured value, service limit, outcome, note, image),
per-cause "possible cause — not confirmed" default, explicit confirmation with
evidence, session `ConfirmationRecord`, possible vs vehicle-verified findings.

Acceptance:
- a failed test alone gives only "partially verified test only";
- no confirmation without recorded measured value + service limit (or documented
  measurement/oem record) and explicit user action;
- generic KB `confirmed_fault` remains null;
- report keeps possible and vehicle-verified columns separate.

## Step 7 — Component map integration

Scope: read existing `ASSET_INDEX.json` and metadata read-only; use
`MeshoptDecoder` and `KHR_mesh_quantization`; loaded-scene real scale; only
`acquired_existing_in_repo` assets rendered; discovered-only in separate list;
system hotspots/DTC markers from KB; labels "visual reference only" and state C.

Acceptance:
- no placeholder model; no discovered-only asset loaded as acquired;
- asset failure/WebGL-unavailable fallback text list works;
- no fitment/wiring/mechanical claim; no OEM part number guessed;
- tests verify metadata/licence/accuracy/compatibility display.

## Step 8 — Report export, privacy and local session storage

Scope: deterministic JSON/Markdown/PDF report; VIN redaction; local IndexedDB
session persistence; delete session does not clear vehicle codes; limitations
section lists not-read/unsupported items.

Acceptance:
- report with only DTCs shows zero confirmed findings;
- export JSON has full trace and evidence refs;
- VIN masked by default; location only opt-in;
- no backend/account/cloud required.

## Step 9 — Iranian vehicle runtime validation and field evidence

Scope: run the adapter against prioritized real vehicles (Samand EF7, Dena,
Tara, Runna, Soren, Pride, Tiba, Quick, Shahin, Peugeot 206/Pars/207/407, MVM
X22), record VIN/CALID/CVN/ECU name/PID 1C and the detected protocol as
vehicle-specific evidence; review low/medium leads in the compatibility matrix;
obtain OEM service-data licences for production DTC limits.

Acceptance:
- each field observation has a vehicle, adapter, firmware, date and raw values;
- no compatibility claim is promoted without a reviewed source entry;
- matrix evidence confidence is updated from observation, not names;
- OEM service limits/licensed data are recorded with source/provenance.

## Step 10 — Dedicated CI, governance and release

Scope: keep the dedicated OBD workflow separate from the existing production
workflows; add tests for schema/reference/evidence rules; optional review gate
for generated reports; no shared workflow modifications unless separately
reviewed.

Acceptance:
- all preparation validators pass; production test suite passes;
- existing viewer/garage/audio unaffected;
- release notes state what is visual/generic vs verified vehicle evidence.

## Risks and dependencies

| Risk/dependency | Impact | Mitigation |
| --- | --- | --- |
| Low applicability of Iran ECU/protocol evidence | Misleading compatibility if UI overstates it | Show source/applicability confidence; runtime detection; no compatibility claim |
| OBDex/Wikipedia secondary sources | Generic definitions may differ by OEM | Label generic; require OEM service-data review before production release |
| Adapter clone/firmware variability | Connection failures or wrong protocol strings | Driver error taxonomy, retries, demo fixture, real-vehicle test matrix |
| Missing sensor assets/TCM/ABS components | Component map gaps | Show "no stored visual asset"; plan targeted discovery/validation |
| Existing repo concurrent work | Merge conflicts in shared paths | Keep changes in new diagnostic paths; never touch Garage/Audio/shared CI except dedicated workflow |
| Phone/session local storage limits | Large logs | Sampling/ring buffer, export limit, bounded session size |
| Privacy (VIN) | Data exposure in shares | Local-only default, VIN redaction, opt-in location |

## Definition of done for production

- Read-only diagnostic screens run against real adapters on at least one
  supported vehicle, with error/unsupported paths exercised.
- DTC/freeze-frame/live/clear behavior matches the Phase 2 evidence rules in
  tests and on-device checks.
- No cause is shown confirmed without recorded vehicle evidence.
- Reports are reproducible and redaction works.
- Preparation data and generated reports remain in sync; `phase2_validate.py`
  stays green.
- A reviewer accepts the remaining gaps (OEM data, vehicle-specific protocol,
  missing assets) and the product does not market them as done.
