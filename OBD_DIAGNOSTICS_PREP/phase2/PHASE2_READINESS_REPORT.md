# Phase 2 Readiness Report — OBD-II AI Vehicle Diagnostics Preparation

Generated: 2026-12-18. Evidence date: 2026-12-18.
Workstream branch: `workstream/obd-ai-diagnostics-prep`.
Status: **Phase 2 preparation checks complete; production integration has NOT started.**
The gate is this report plus reviewer acceptance; no production integration work
has been merged or begun.

## Scope and rules

Phase 2 continued only on `workstream/obd-ai-diagnostics-prep`. It did not modify
`garage/`, `OBD_AUTOMOTIVE_AUDIO/`, existing production workflows or unrelated
project files. A dedicated workflow
`.github/workflows/obd_diagnostics_prep.yml` runs the preparation tools and
commits only generated OBD preparation files with `[skip ci]`; it uses a normal
push after rebase, never force-push or reset. Concurrent existing commits on the
branch were preserved.

Evidence rules remain in force: discovered assets are not acquired; generic
causes are possible causes, not confirmed faults; compatibility is not claimed
from vehicle or engine names; unsupported is not zero; clearing is not a repair.

## Task results

| Task | Result | Evidence / artifact |
| --- | --- | --- |
| 1 — Execute validation | PASSED: 12 JSON files against 12 schemas, 10 custom checks, 0 errors, 0 warnings. The first run's only warning (missing `phase2` section in the manifest) was fixed by adding the section; the dedicated workflow re-ran and generated the final 0-warning report. | [`VALIDATION_REPORT.md`](VALIDATION_REPORT.md), [`validation_report.json`](validation_report.json), workflow `.github/workflows/obd_diagnostics_prep.yml` |
| 1 — Builder/validator execution | Phase 1 builder wrote the full index to `/tmp` in CI (not committed); Phase 1 structural validator ran; Phase 2 validator ran. | CI logs in the dedicated workflow |
| 2 — Asset intelligence | All 1,054 diagnostic assets audited: 345 useful for diagnostic illustration (95 primary, 250 supporting), 709 context-only; 0 OEM part numbers / compatible vehicle lists; 8 discovered candidates (1 verified licence, 7 unverified references); 16 expected components missing, 9 present. | [`ASSET_INTELLIGENCE_AUDIT.md`](ASSET_INTELLIGENCE_AUDIT.md), `data/phase2/asset_intelligence_audit.json` |
| 3 — DTC knowledge | Base 36 preserved; expanded to 454 records (+418 OBDex-reviewed generic codes), 10 generic procedures and 454 DTC relationships. Coverage vs 9,533 OBDex reviewed codes: P 390/7,355 (5.30%), B 20/323 (6.19%), C 22/626 (3.51%), U 22/1,229 (1.79%). Every cause `confirmed: false`; every `confirmed_fault: null`. | [`DTC_COVERAGE_REPORT.md`](DTC_COVERAGE_REPORT.md), `data/workstream_b/dtc_knowledge_base_phase2.json`, `data/phase2/dtc_relationships.json`, `data/phase2/dtc_coverage_report.json` |
| 4 — Iranian vehicle compatibility | 37 vehicles in matrix; 11 with any evidence (7 ECU family/calibration, 6 protocol, 1 model-equivalence), 0 compatibility claims. Evidence is explicitly low/medium source confidence with low applicability; Samand/Peugeot/MVM/Pride leads and gaps recorded. | [`COMPATIBILITY_EVIDENCE_MATRIX.md`](COMPATIBILITY_EVIDENCE_MATRIX.md), `data/phase2/compatibility_evidence_matrix.json` |
| 5 — OBD integration architecture | Technical flow designed: adapter discovery/connection state machine, ELM327 init/probe, ECU identification (Mode 09 + PID 1C), protocol detection, DTC read/clear, live sensors, freeze frame, diagnostic reasoning, evidence-based assessment, report export. | [`OBD_INTEGRATION_ARCHITECTURE.md`](OBD_INTEGRATION_ARCHITECTURE.md) |
| 6 — Browser verification | Seven screens rendered at phone (440×956) and desktop (1280×800) via raw.githack. Three usability issues found and fixed: hidden phone tabs, sticky phone frame, non-functional bottom tabs. Verified fixed at `ef2889b`. | [`BROWSER_VERIFICATION_REPORT.md`](BROWSER_VERIFICATION_REPORT.md) |
| Deliverable — implementation roadmap | Gated roadmap from Gate 0 through read-only wiring, adapter, DTC/freeze frame, live data, confirmation, component map, report/privacy, Iran runtime validation and dedicated CI. Production integration not started. | [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md) |

## Detailed findings by workstream

### Validation (Task 1)

- 12/12 JSON files validated against their schemas (Phase 1 datasets, Phase 2
  expanded KB, audit, relationships, coverage, compatibility matrix, manifest,
  source manifest, verification model).
- 10/10 custom checks passed: counts, acquired vs discovered separation, DTC
  rules (`confirmed=false`, `confirmed_fault=null`), unique codes, 7 screens and
  data-binding files, 37 vehicle records and evidence refs, 454 relationships vs
  454 KB codes, 1,054 audited assets, compatibility claims 0, coverage counts.
- Earlier errors fixed as genuine defects: builder `/tmp` path relative-print
  error; 10 source entries missing `licence_note`. No evidence was invented.
- Earlier warning: the manifest had no `phase2` section; the section was added and
  the dedicated workflow re-ran validation. The generated `VALIDATION_REPORT.md`
  (0 errors, 0 warnings) is the authoritative run record.

### Asset intelligence (Task 2)

- 1,054 diagnostic assets: Complete_Vehicles 709; Engine_Components 139;
  Transmission_Components 49; Suspension_Components 44; Braking_Components 38;
  Electrical_Components 29; Cooling_System 24; Fuel_System 16;
  Sensors_And_Electronics 6.
- Usefulness: 95 primary visual illustrations for diagnostic components, 250
  supporting visual illustrations, 709 vehicle-context-only assets. The
  “useful” total is 345; this is a name/category heuristic, not accuracy.
- Acquisition split: 442 acquired in the git tree (local file present) and 612
  acquired release assets (metadata + preview in git, GLB via release `asset_url`);
  0 new acquisitions by Phase 2. 8 discovered candidates: 1 with licence verified
  in README (ToyCar), 7 unverified/link-only references (GearboxAssy,
  2CylinderEngine, 5 Sketchfab search links). Candidates are not counted as
  acquired.
- Diagnostic evidence: 0 of 1,054 carry an OEM part number or a documented
  compatible-vehicle list; all are compatibility state C; none has a sensor
  measurement, connector pinout or service-limit record.
- Missing expected components (16): MAF, MAP, O2/lambda, coolant-temperature,
  intake-temperature, throttle-position, knock, crank-position, cam-position,
  wheel-speed and fuel-pressure sensors; ignition coil; TCM; ABS control module;
  idle air control valve; EVAP purge valve.
- Present expected components (9): spark plug, fuel injector, fuel pump,
  thermostat, radiator, alternator, starter, battery, engine control module/unit.

### DTC knowledge (Task 3)

- Base KB 36 records preserved unchanged. Expanded KB 454 records = 36 base + 418
  added from the OBDex reviewed generic database (9,533 reviewed codes, CC0,
  per-code reviewed date and source URLs). OBDex sources were not re-fetched.
- Every record has `confirmed_fault: null`; every possible cause has
  `confirmed: false`. OBDex likelihood (`high`/`medium`/`low`) is stored as a
  separate field; it is not a vehicle confirmation.
- Relationships: 454 DTC relationships, 10 generic procedures with services/PIDs
  and tests. 0 codes lack a sensor/PID mapping; 0 lack related components; 406
  lack a stored component asset example; 36 lack OBDex related codes.
- Coverage is a curated subset, not full 9,533 coverage. This is not a claim of
  OEM completeness; production DTC data still needs OEM service-data review and
  licensed standards text.

### Iran compatibility evidence (Task 4)

- Matrix covers all 37 Workstream D vehicles, ranked by a research priority order
  (not a sales ranking), with `compatibility_claimed: false` on every row.
- 11 vehicles have evidence: Samand, Dena, Dena Plus, Soren, Tara, Pride,
  Peugeot 206, Peugeot Pars, Peugeot 207, Peugeot 407, MVM X22.
- 26 vehicles have no ECU family/calibration or protocol evidence in the reviewed
  sources and are explicitly marked with gaps.
- Evidence sources:
  - Samand EF7: Wikipedia IKCO EF page calibration-family names (source
    confidence medium, applicability low); search-snippet service-document title;
    hobDrive changelog snippet for Samand CNG Siemens CI4; AI-overview
    ISO 14230-4/KWP2000 K-line lead (low). Trip-computer PDF leads are unread.
  - Dena, Dena Plus, Soren, Tara: EF7-family calibration names only, medium
    source confidence, low applicability; no protocol evidence.
  - Peugeot 206/207/407: PinoutGuide global Peugeot compatibility table
    (source confidence medium, applicability low; list says not 100% complete;
    last updated 2022-05-11; not Iran-built specific). No ECU family evidence.
  - Peugeot Pars: AI overview K-line ISO 14230-4/KWP2000 / ISO 9141-2 lead (low).
  - MVM X22: AI overview ISO 15765-4 CAN 11-bit 500 kbit/s and Bosch/UAES ECU
    lead; seller/snippet Chery Tiggo 2/3x equivalence lead (all low).
  - Pride: AI overview Siemens/Valeo/Sagem/local ECU variation lead (low);
    no protocol.
- No compatibility is claimed from a name; no vehicle-specific protocol or ECU
  part number was observed. All evidence is low/medium source confidence with
  low applicability, except no high confidence item exists.

### OBD integration architecture (Task 5)

`OBD_INTEGRATION_ARCHITECTURE.md` defines the adapter discovery/connection
state machine, ELM327 init/protocol probe/PID bitmap flow, ECU identity via Mode
09 PID 02/04/06/0A and PID 1C, DTC Mode 03/07/0A read, Mode 02 freeze frame,
Mode 04 clear confirmation/guard state machine, live polling/staleness/logging,
deterministic evidence-based reasoning, and report export. Safety: read-only
until explicit clear, no automatic Mode 08/actuator/reprogramming.

### Browser verification (Task 6)

All 7 wireframes rendered in phone and desktop via raw.githack. Three usability
issues found and fixed (phone tab strip hidden screens 5–7; phone frame stayed
sticky; bottom tab bar looked interactive but did nothing). Verified at commit
`ef2889b`: 7 tabs wrap, phone computed `position: static`, no horizontal
overflow, bottom tab click switches panel. Details, screenshots and minor
accessibility observations (no roving arrow keys; capture-overlay heading blur)
are in `BROWSER_VERIFICATION_REPORT.md`.

## What is still missing (honest gaps)

1. **No actual OBD adapter or vehicle read yet.** No live VIN/CALID/CVN/ECU
   name/PID 1C/protocol observation; all Iran vehicle compatibility evidence
   remains secondary/low-applicability. Adapter layer is future work.
2. **No OEM service-data review/licence.** Generic DTC names and tests are
   candidates; OBDex/Wikipedia/Scribd/etc sources are secondary. OEM-specific
   definitions and service limits must be licensed/verified before production.
3. **No official SAE J2012/J1979 standard text accessed.**
4. **Coverage gaps:** 16 expected diagnostic components have no stored asset;
   406 DTCs have no component asset example; 36 have no OBDex related code; only
   5.30% of reviewed OBDex P codes etc are covered by the curated expanded KB.
5. **Iran vehicle evidence gaps:** 26 of 37 vehicles have no ECU/protocol
   evidence; evidence for the other 11 is low applicability; Peugeot table is
   global, not Iran-built ECU calibration; EF4/Runna conflict remains.
6. **No adapter, live session or test-confirmation code yet.** Roadmap Step 1
   read-only data wiring is implemented in `OBD_DIAGNOSTICS_PREP/app/index.html`
   (the seven screens read the committed preparation JSON; no adapter, no live
   values, no confirmation); Steps 2-10 are still future work.
7. **Screenshot note:** phone heading first line appears blurred from the mobile
   capture overlay; DOM shows normal header layout, not a page bug.

## Readiness decision

All Phase 2 preparation checks have been run and the preparation deliverables
are in place. The evidence supports starting production integration **only after
this report and the roadmap Gate 0 are reviewed and accepted** — and then only
read-first implementation (data wiring, adapter/demo layer, evidence-labelled
UI). Do not market or treat any vehicle as OBD-compatible or any cause as
confirmed until a real vehicle read/test with a service limit is recorded and
reviewed. If the release requirement demands verified vehicle-specific
protocol/ECU evidence before any code is written, that evidence is still missing
and should be obtained first.
