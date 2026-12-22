# OBD-II AI Vehicle Diagnostics — preparation workstream

Independent preparation workstream (Workstreams A-D) for an AI vehicle diagnostics
project. It is **not** Garage Simulator and **not** `OBD_AUTOMOTIVE_AUDIO`; it does not
merge those projects and does not modify their files. All deliverables are new files
under `OBD_DIAGNOSTICS_PREP/` plus one dedicated workflow
`.github/workflows/obd_diagnostics_prep.yml` on the dedicated branch
`workstream/obd-ai-diagnostics-prep`. No existing shared CI workflow was modified.

## Phase 4 — production activation (latest, 2026-12-22)

Version **4.0.0**. Status: **IMPLEMENTATION COMPLETE / MISSION BLOCKED**.
Phase 4 added multi-provider keyed AI (OpenAI, Google Gemini, Anthropic, Groq,
OpenRouter, custom), API access-token auth, evidence-separated diagnostic
results (confirmed facts / probable causes / unverified hypotheses), bounded
live polling, a 3,768-record DTC KB (36 base preserved; +3,732 reviewed P0xx
generic-range OBDex records), Render/Docker deployment artifacts and a Phase 4
container health workflow. CI job `158028912702`
(run `51167619465`) passed **55 Node tests, 12 Python tests**, architecture/
data validators, live public VIN decode/retrieval and a **94.7 MB** build;
Docker job `158028912451` built and health-checked the container (`4.0.0`).
Public HTTPS deployment, a real keyed/live AI result, physical ELM327/vehicle
reads and physical Android/iPhone validation remain **BLOCKED**. See
[`PHASE_4_FINAL_ACCEPTANCE_REPORT.md`](PHASE_4_FINAL_ACCEPTANCE_REPORT.md),
[`PHASE_4_PRODUCTION_ACTIVATION_REPORT.md`](PHASE_4_PRODUCTION_ACTIVATION_REPORT.md)
and [`phase4/acceptance.json`](phase4/acceptance.json). Earlier Phase 2/3
numbers below remain historical.

Evidence date: 2026-12-22. Status: **IMPLEMENTATION COMPLETE / MISSION
BLOCKED**. The Phase 3 product is the online OBD-II AI diagnostics app in
`OBD_DIAGNOSTICS_PREP/app/` plus the Node product server in
`OBD_DIAGNOSTICS_PREP/app/server.mjs`. Phase 3 added real keyless AI provider
failover (Pollinations Classic `openai-fast` + LLM7.io), dynamic online
knowledge validation/ranking/potential conflicts, bounded adapter reconnect,
ECU timeout/multiple-ECU/partial-response handling, evidence-classified
hypotheses, and a desktop overflow fix. The final CI job (run 51051099537,
job 157623130829, commit `b738b84`) passed **35/35 Node tests, 11 Python
tests**, live public VIN decode/retrieval, and the 54.9 MB build; browser UI
was checked at phone/desktop. Real hardware and a live-AI result remain
**BLOCKED** (no adapter/vehicle; real keyless providers returned HTTP 400/429,
no keyed key), so no simulator or mock result is counted as those tests. See
[`FINAL_ACCEPTANCE_REPORT.md`](FINAL_ACCEPTANCE_REPORT.md).

## Mobile PWA mission — latest status (2026-12-22)

**IMPLEMENTATION COMPLETE; WEB DEPLOYMENT PARTIAL; MISSION INCOMPLETE /
BLOCKED.** The product is now a mobile-first installable PWA with dark/light/
system themes and persistent preferences, an 8-item mobile navigation, Dashboard,
Connect Vehicle, Settings and Diagnostic Testing Dashboard screens, manifest,
Service Worker, generated PNG icons, in-app QR code, opt-in CORS, `/ws/health`
WebSocket health, and real provider-health probes. The 10 original diagnostic
screens and the evidence policy are preserved.

- Implementation commit: `c19d7b4`; CI run `51101772688`, job `157798539297`
  (all steps **PASS**): **47 Node tests, 12 Python tests**, validator/syntax/
  build PASS, live public VIN/retrieval step PASS; live keyless AI **BLOCKED**
  (Pollinations 403 `Missing Turnstile token`; LLM7 429 `quota_exceeded`).
- Public HTTPS app-shell URL (verified phone 440×956 and desktop 1280×800):
  https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/c19d7b4/OBD_DIAGNOSTICS_PREP/app/index.html
  — static preview only; `/api` returns 404 there. The top-level Dockerfile is
  ready for FreeMilk **Publish** or a Docker HTTPS host for the same-origin
  backend; no host account/Publish action was available in this chat.
- Browser checks at `c19d7b4`: horizontal overflow 0; 8 mobile destinations;
  light/dark themes; QR SVG drawn; self-check over HTTPS reports manifest/icons
  **PASS**, Service Worker **UNSUPPORTED** in the iOS WebView, backend/WebSocket
  **FAIL** (HTTP 404 static preview), providers **BLOCKED**, adapter **NOT RUN**.
  Simulator browser session: 26 PIDs, P0300, live polling; automatic reconnect
  after simulated loss succeeded on attempt 1; explicit disconnect cleared the
  reconnect target. These are browser/simulator results, not physical Android/
  iPhone or hardware validation.
- **BLOCKED:** a published same-origin backend, physical Android/iPhone Home
  Screen install and Safari/Chrome Service Worker registration, a real
  live-AI result, and real ELM327/vehicle evidence.

The Phase 3 paragraphs below record the earlier Phase 3 snapshot (35 Node/11
Python tests, 10 screens, commit `b738b84`); they remain historical evidence
and are superseded by the mobile PWA counts/status above. See
[`MOBILE_PWA_DELIVERY.md`](MOBILE_PWA_DELIVERY.md),
[`MOBILE_PWA_TEST_REPORT.md`](MOBILE_PWA_TEST_REPORT.md) and
[`MOBILE_CONNECTIVITY_COMPATIBILITY.md`](MOBILE_CONNECTIVITY_COMPATIBILITY.md).

## Read first

- [`MOBILE_PWA_DELIVERY.md`](MOBILE_PWA_DELIVERY.md) — latest delivery report:
  final status by area, public HTTPS URL/QR, Android/iPhone install steps,
  deployment options and remaining blockers.
- [`MOBILE_PWA_TEST_REPORT.md`](MOBILE_PWA_TEST_REPORT.md) — exact commands,
  **47 Node/12 Python** totals, CI job links and phone/desktop browser results.
- [`MOBILE_CONNECTIVITY_COMPATIBILITY.md`](MOBILE_CONNECTIVITY_COMPATIBILITY.md)
  — real Web Serial/Web Bluetooth/WebSocket/platform compatibility and the
  iPhone Safari limits.
- [`FINAL_ACCEPTANCE_REPORT.md`](FINAL_ACCEPTANCE_REPORT.md) — Phase 3
  acceptance criteria with `IMPLEMENTATION COMPLETE / MISSION BLOCKED` (see the
  mobile PWA report for the latest mission status).
- [`PHASE3_IMPLEMENTATION_REPORT.md`](PHASE3_IMPLEMENTATION_REPORT.md),
  [`PHASE3_TEST_REPORT.md`](PHASE3_TEST_REPORT.md) and
  [`PHASE3_EXECUTION_PLAN.md`](PHASE3_EXECUTION_PLAN.md) — Phase 3 changes,
  exact commands, CI runs and PASS/FAIL/BLOCKED evidence.
- [`REAL_AI_VALIDATION.md`](REAL_AI_VALIDATION.md) — real provider diagnosis,
  keyless failover/rate-limit evidence, keyed key status and live AI BLOCKED.
- [`ONLINE_KNOWLEDGE_VALIDATION.md`](ONLINE_KNOWLEDGE_VALIDATION.md) — live
  public VIN decode/retrieval with URLs/timestamps and knowledge validation.
- [`ADVANCED_DIAGNOSTICS_VALIDATION.md`](ADVANCED_DIAGNOSTICS_VALIDATION.md) —
  evidence classifications, UDS 0x19/ISO-TP codec audit, reconnect tests and
  no physical UDS probe.
- [`SECURITY_AUDIT.md`](SECURITY_AUDIT.md) — Phase 3 security review and low
  residuals.
- [`REAL_HARDWARE_VALIDATION.md`](REAL_HARDWARE_VALIDATION.md) — real adapter/
  vehicle status (BLOCKED), hardware evidence validator and runbook.
- [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) — all remaining technical,
  evidence and environment limitations.
- [`PRODUCT_DELIVERY_REPORT.md`](PRODUCT_DELIVERY_REPORT.md) — Phase 3 delivery
  report: what changed, what was tested, what is blocked and release readiness.
- [`phase2/PHASE2_READINESS_REPORT.md`](phase2/PHASE2_READINESS_REPORT.md) —
  Phase 2 readiness gate, what passed, what remains missing and whether
  production integration can start.
- [`phase2/VALIDATION_REPORT.md`](phase2/VALIDATION_REPORT.md) and
  [`phase2/validation_report.json`](phase2/validation_report.json) — schema,
  reference, id and evidence-rule validation.
- [`phase2/ASSET_INTELLIGENCE_AUDIT.md`](phase2/ASSET_INTELLIGENCE_AUDIT.md) —
  audit of all 1,054 diagnostic-relevant stored assets, acquired vs discovered
  vs unverified, missing components and evidence.
- [`phase2/DTC_COVERAGE_REPORT.md`](phase2/DTC_COVERAGE_REPORT.md) — expanded
  454-record DTC KB and coverage against 9,533 OBDex reviewed generic codes.
- [`phase2/COMPATIBILITY_EVIDENCE_MATRIX.md`](phase2/COMPATIBILITY_EVIDENCE_MATRIX.md) —
  Iran vehicle ECU/protocol evidence matrix with explicit confidence and gaps.
- [`phase2/OBD_INTEGRATION_ARCHITECTURE.md`](phase2/OBD_INTEGRATION_ARCHITECTURE.md) —
  technical flow for adapter discovery/connection, ECU identification, protocol
  detection, DTC read/clear, live data, freeze frame, reasoning and report.
- [`phase2/IMPLEMENTATION_ROADMAP.md`](phase2/IMPLEMENTATION_ROADMAP.md) —
  gated implementation roadmap (production integration not started).
- [`phase2/BROWSER_VERIFICATION_REPORT.md`](phase2/BROWSER_VERIFICATION_REPORT.md) —
  phone/desktop rendering of the seven wireframes and fixes.
- [`ARCHITECTURE_INTEGRATION.md`](ARCHITECTURE_INTEGRATION.md) — integration-ready
  architecture: module map, data contracts, adapter/protocol design, evidence and
  diagnostic reasoning, asset integration, rollout phases and open questions.
- [`app/index.html`](app/index.html) and [`app/README.md`](app/README.md) — the
  online AI OBD diagnostics product: adapter discovery/connection (Web Serial,
  Web Bluetooth, WebSocket bridge, labelled simulator), ECU/protocol/VIN
  identification, live PID stream, DTC/freeze-frame reads, guarded Mode 04
  clear, local evidence triage, online AI reasoning and online technical
  retrieval, 10 responsive UI screens, reports and consent-only local history.
  No fixed vehicle database; vehicle identity comes from the connected ECU.
  Validate with `python3 OBD_DIAGNOSTICS_PREP/tools/validate_app.py`,
  `python3 -m unittest tests.test_diagnostics_app` and
  `node --test tests/obd_product/*.test.mjs`.
- [`validation/REAL_HARDWARE_TEST_RUNBOOK.md`](validation/REAL_HARDWARE_TEST_RUNBOOK.md)
  — real adapter/vehicle test procedure, pass criteria and an evidence
  template. Hardware validation has not yet been performed in this environment.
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
what it supports), [`schemas/`](schemas/) (four Phase 1 + five Phase 2 + three
meta JSON schemas), [`tools/`](tools/) (Phase 1 builder/validator + Phase 2
validation/audit/DTC/compatibility tools; standard library only, jsonschema for
Phase 2 validation in CI).

## Phase 2 deliverables

| Deliverable | Dataset / report |
| --- | --- |
| Validation (12 JSON files, 12 schemas, 10 custom checks) | [`phase2/VALIDATION_REPORT.md`](phase2/VALIDATION_REPORT.md) · [`phase2/validation_report.json`](phase2/validation_report.json) |
| Asset intelligence audit (1,054 assets; 345 useful, 709 context only; 0 OEM part numbers) | [`phase2/ASSET_INTELLIGENCE_AUDIT.md`](phase2/ASSET_INTELLIGENCE_AUDIT.md) · [`data/phase2/asset_intelligence_audit.json`](data/phase2/asset_intelligence_audit.json) |
| DTC expansion (454 records, 418 added; 10 procedures; every confirmed_fault null) | [`phase2/DTC_COVERAGE_REPORT.md`](phase2/DTC_COVERAGE_REPORT.md) · [`data/workstream_b/dtc_knowledge_base_phase2.json`](data/workstream_b/dtc_knowledge_base_phase2.json) · [`data/phase2/dtc_relationships.json`](data/phase2/dtc_relationships.json) · [`data/phase2/dtc_coverage_report.json`](data/phase2/dtc_coverage_report.json) |
| Iran compatibility evidence matrix (37 vehicles; 11 with any evidence; 0 compatibility claims) | [`phase2/COMPATIBILITY_EVIDENCE_MATRIX.md`](phase2/COMPATIBILITY_EVIDENCE_MATRIX.md) · [`data/phase2/compatibility_evidence_matrix.json`](data/phase2/compatibility_evidence_matrix.json) |
| OBD integration architecture (adapter, ECU ID, protocol, DTC, live, freeze frame, reasoning, report) | [`phase2/OBD_INTEGRATION_ARCHITECTURE.md`](phase2/OBD_INTEGRATION_ARCHITECTURE.md) |
| Implementation roadmap (gated; production integration not started) | [`phase2/IMPLEMENTATION_ROADMAP.md`](phase2/IMPLEMENTATION_ROADMAP.md) |
| Browser verification (7 screens, phone + desktop; 2 mobile issues fixed) | [`phase2/BROWSER_VERIFICATION_REPORT.md`](phase2/BROWSER_VERIFICATION_REPORT.md) |
| Phase 2 readiness report | [`phase2/PHASE2_READINESS_REPORT.md`](phase2/PHASE2_READINESS_REPORT.md) |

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

Executed in the dedicated GitHub Actions workflow
[`.github/workflows/obd_diagnostics_prep.yml`](../.github/workflows/obd_diagnostics_prep.yml)
(Python 3.10+, `jsonschema` installed for schema checks):

```bash
# Phase 1: builder (writes /tmp, not committed) and structural validator
python3 OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py --output /tmp/asset_index.full.json
python3 OBD_DIAGNOSTICS_PREP/tools/validate_workstream.py

# Phase 2: asset audit, DTC expansion, compatibility matrix, schema/reference validation
python3 OBD_DIAGNOSTICS_PREP/tools/phase2_audit_assets.py
python3 OBD_DIAGNOSTICS_PREP/tools/phase2_expand_dtc.py --obdex .phase2_cache/obdex_generic.min.json
python3 OBD_DIAGNOSTICS_PREP/tools/phase2_build_compatibility_matrix.py
python3 OBD_DIAGNOSTICS_PREP/tools/phase2_validate.py

# OBD product architecture, Python tests, Node tests, syntax and live online retrieval/VIN decode
python3 OBD_DIAGNOSTICS_PREP/tools/validate_app.py
python3 -m unittest tests.test_diagnostics_app
node --test tests/obd_product/*.test.mjs
node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs
node scripts/build-site.js
```

The final Phase 3 CI run (job `157623130829` in
[run 51051099537](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537),
commit `b738b84`) passed every step: **35/35 Node tests, 0 Node failures, 11
Python tests** (including the architecture validator), JavaScript syntax check,
live public NHTSA vPIC VIN decode and live public online retrieval
(DuckDuckGo, NHTSA vPIC, NHTSA recalls, Wikipedia), and the slim site build
(54.9 MB under the 100 MB limit). The implementation run (job `157616671480`
in [run 51049191819](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51049191819),
commit `6c3ebf7`) printed the exact live evidence: NHTSA vPIC decoded HONDA
Accord 2003, 2 real sources were retrieved, and the real keyless AI providers
returned HTTP 400 (Pollinations Classic invalid model alias) and HTTP 429
(`quota_exceeded`, LLM7.io), so live AI is **BLOCKED** (`LIVE AI BLOCKED`) and
no AI result is fabricated. The first Phase 3 run (`79da8cb`, run 51048174303,
job 157613230169) had 33 pass / 2 fail (partial payload length and conflict
unit case); both were fixed in `6c3ebf7` and re-ran green. The keyed proxy
contract, key-missing, timeout, rate-limit/failover and
output-validation paths pass in unit tests with mock upstreams. The full
statuses and remaining hardware/live-AI blockers are in
[FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md),
[PHASE3_TEST_REPORT.md](PHASE3_TEST_REPORT.md),
[REAL_AI_VALIDATION.md](REAL_AI_VALIDATION.md),
[ONLINE_KNOWLEDGE_VALIDATION.md](ONLINE_KNOWLEDGE_VALIDATION.md),
[ADVANCED_DIAGNOSTICS_VALIDATION.md](ADVANCED_DIAGNOSTICS_VALIDATION.md),
[REAL_HARDWARE_VALIDATION.md](REAL_HARDWARE_VALIDATION.md) and
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). The workflow name still says
"OBD diagnostics Phase 2 validation"; it is the same dedicated workstream
workflow.

The Phase 2 validation run passed with 12/12 schema checks, 0 errors and 0 warnings
(the first run's only warning was the missing `phase2` section in the manifest;
it was added and the workflow re-ran). The existing repository validator
(`validate_repo.py`) was not
modified or rerun. The workflow commits only generated files under
`OBD_DIAGNOSTICS_PREP/phase2`, `OBD_DIAGNOSTICS_PREP/data/phase2` and the
expanded KB, with `[skip ci]` in its commit message.

## Boundaries and Git

- Dedicated branch `workstream/obd-ai-diagnostics-prep`; concurrent commits were
  preserved; no `git reset`, `git clean`, force-push or `git add .` was used.
- New paths are under `OBD_DIAGNOSTICS_PREP/` plus the dedicated workflow
  `.github/workflows/obd_diagnostics_prep.yml`; existing workflows were not
  modified.
- `garage/` and `OBD_AUTOMOTIVE_AUDIO/` paths were not modified by this
  workstream (audio commits on the branch come from concurrent work and were
  preserved).
- The dedicated workflow stages only the explicit generated OBD paths and uses a
  rebase before a normal push; it never force-pushes.
- No pull request is opened automatically; production integration is gated on
  the Phase 2 readiness review.
