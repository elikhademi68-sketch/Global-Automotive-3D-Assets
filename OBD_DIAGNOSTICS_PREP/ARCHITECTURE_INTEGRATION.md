# Integration-ready architecture — OBD-II AI Vehicle Diagnostics preparation

Status: integration architecture for the preparation workstream. No backend was changed.
Evidence date: 2026-12-18.

This document ties Workstreams A-D into an implementation-ready architecture. It is
written so a future implementation can read the preparation datasets and existing viewer
data read-only, adding the diagnostic UI without modifying `garage/`,
`OBD_AUTOMOTIVE_AUDIO/`, `.github/workflows/` or the existing viewer files.

## 1. Boundaries and non-goals

In scope for the future diagnostic app:

- Read-only vehicle identification, OBD adapter connection, live PID display, DTC list,
  component map, fault explanation and report export.
- Local session storage, evidence badges and explicit user-recorded test results.
- Runtime ECU/protocol identification instead of hardcoded compatibility tables.

Out of scope for the preparation workstream (and mostly for the first implementation):

- No new backend service, no account system, no cloud sync.
- No ECU programming, coding, adaptation or bidirectional actuator control beyond an
  explicit single Mode 08 request initiated by the user.
- No modification of existing viewer, garage simulator, audio tree, existing data or CI.
- No new 3D acquisition; Workstream A candidates stay discovered-only.
- No claim of OEM fitment, mechanical verification, wiring accuracy or ECU compatibility.

## 2. Module map (proposed future implementation)

```
Diagnostics App (future)
├── ui/                         Workstream C screens (7 routes), shared badges
├── domain/
│   ├── session/                session model, local persistence, report assembly
│   ├── dtc/                    DTC lookup, possible-cause/test planning, confirmations
│   ├── evidence/               evidence labels, verification status vocabulary
│   └── assets/                 read-only adapter over Workstream A + ASSET_INDEX.json
├── adapters/
│   ├── ObdAdapter              transport-independent driver interface
│   ├── Elm327SerialDriver      Web Serial transport (ELM327/STN-compatible AT flow)
│   ├── WebBluetoothDriver      BLE characteristic bridge (optional)
│   ├── NativeBridgeDriver      future iOS/Android wrapper
│   └── DemoDriver              deterministic sample fixture, labelled demo
├── data/                       Workstream A-D JSON (read-only, bundled/embedded)
├── storage/                    IndexedDB/local storage for sessions and logs
└── reports/                    JSON/Markdown/PDF export, VIN redaction
```

Read-only integration with existing data:

| Existing path | How the diagnostics app reads it | Never modified |
| --- | --- | --- |
| `ASSET_INDEX.json` | Asset lookup and existence check; resolve `asset_url` first then raw local path (same rule as the existing viewer). | Yes |
| `data/compatibility/*`, `data/manufacturers/*`, `data/iran_vehicles/*` | Vehicle/evidence context and dealership/manufacturer names. | Yes |
| `data/exploded/*` | Optional reuse of exploded view metadata for visual part selection; no mechanical promotion. | Yes |
| `viewer/index.html` | Reference implementation for Three.js/MeshoptDecoder/scale behavior; no edits required to link or embed. | Yes |
| `garage/`, `OBD_AUTOMOTIVE_AUDIO/` | Not used by the diagnostics preparation workstream. | Yes |
| `.github/workflows/` | Not modified. | Yes |

## 3. Runtime system diagram

```
[UI screens (Workstream C)]
        │ reads view models / records evidence
        ▼
[Session service] ──► [Evidence service] ──► [Report builder]
        │                      ▲
        │                      │ lookups with evidence labels
        ▼                      │
[Diagnostic engine] ───────────┘
   ├── DTC lookup (Workstream B)
   ├── Vehicle context (Workstream D)
   ├── Asset context (Workstream A + existing ASSET_INDEX.json)
   └── Rule evaluation (no LLM required)
        │
        ▼
[ObdAdapter interface]
   ├── Elm327SerialDriver (Web Serial)
   ├── WebBluetoothDriver (BLE, optional)
   ├── NativeBridgeDriver (future)
   └── DemoDriver (sample fixture)
        │
        ▼
[Vehicle ECU via J1962 connector]
  SAE J1850 PWM / VPW · ISO 9141-2 · ISO 14230-4 KWP2000 · ISO 15765-4 CAN
```

All data is local. No network call is made unless a future feature is explicitly added
and the user opts in (for example a VIN decoder); by default the app works offline.

## 4. Data contracts

### 4.1 Bundled/embedded read-only files

| File | Purpose | Key invariants consumed by the app |
| --- | --- | --- |
| `data/workstream_a/asset_index.json` | Priority assets and discovered candidates | `acquired_assets` have SHA-256 and existing `metadata_path`; `discovered_candidates` have `sha256: null`, `acquisition_status: discovered_only`, `validation_status: not_downloaded`. Counts never treat candidates as acquired. |
| `data/workstream_b/dtc_knowledge_base.json` | Generic DTC KB | `confirmed_fault` is null on every record; every cause has `confirmed: false`; each record has `source_refs`, `evidence_quality`, `verification_status`. |
| `data/workstream_b/verification_model.json` | Evidence and confirmation vocabulary | UI badge labels and confirmation statuses map to these enums. |
| `data/workstream_d/iran_vehicle_coverage.json` | Iran vehicle coverage | `compatibility_claim` is `none` for every vehicle; protocol list is empty unless a per-vehicle evidence ref exists; `protocol_research` holds only candidate generic standards. |
| `data/source_manifest.json` | Shared source register | Every source ref used by another record must exist here with URL/access date/quality. |

The bundling can be a build step or shipped as static JSON under the diagnostics UI.
Loading must not mutate the files, and the UI must not promote or rewrite evidence
states at load time.

### 4.2 Future runtime interfaces (TypeScript-like)

```ts
type EvidenceQuality =
  | "official_repository_asset_readme"
  | "repository_manifest_verified_in_repo"
  | "catalog_declaration_recorded_in_repo"
  | "source_readme_no_licence_statement"
  | "tertiary_encyclopedia_with_citations"
  | "tertiary_encyclopedia_with_maintenance_notice"
  | "secondary_compilation_unverified"
  | "standard_reference_via_secondary_source"
  | "missing_evidence";

type VerificationStatus =
  | "verified_in_repo" | "verified_in_source_at_access_date"
  | "secondary_source_not_field_verified" | "unverified_not_downloaded"
  | "not_verified" | "missing_evidence";

interface AdapterDriver {
  readonly transport: "serial" | "bluetooth" | "native" | "demo";
  connect(onProgress: (step: ProgressStep) => void): Promise<AdapterConnection>;
  disconnect(): Promise<void>;
  isConnected(): boolean;
  /** Read-only allowlist; confirmation required for clearCodes(). */
  query(request: ObdRequest): Promise<ObdResponse>;
  clearCodes(confirmation: ClearConfirmation): Promise<ClearResult>;
}

interface AdapterConnection {
  adapterIdentity?: string;          // e.g. ELM327 version string
  protocolReported?: string | null;  // what the adapter reports; null if unreported
  voltage?: number;                  // source labelled when displayed
  ecuCount: number;
  supportedServices: Record<string, boolean>;
  supportedPids: string[];           // from PID 00/20/40/60/80 bitmaps
}

interface ObdRequest {
  service: string;                   // e.g. "01", "02", "03", "07", "09", "0A"
  pid?: string;                      // hex, e.g. "0C"
  frame?: number;                    // Mode 02 frame
  timeoutMs?: number;
}

interface ObdResponse {
  service: string;
  pid?: string;
  rawBytes: string;                  // hex string, preserved for report
  payload?: Uint8Array;
  notSupported?: boolean;            // true = NRC/NO DATA, never converted to zero
  elapsedMs: number;
  timestamp: string;
}

interface Session {
  id: string;
  createdAt: string;
  vehicle: VehicleContext;
  connection?: ConnectionRecord;
  dtcs: DtcRecord[];
  freezeFrames: FreezeFrameRecord[];
  samples: SensorSample[];
  testResults: TestResult[];
  confirmations: ConfirmationRecord[];
  notes: NoteRecord[];
}

interface VehicleContext {
  mode: "record" | "vin_only" | "unknown";
  recordId?: string;                  // Workstream D vehicle_id
  vin?: string;
  evidenceRefs: string[];
  missingFields: Array<"generation" | "engine" | "ecu" | "protocol">;
}

interface TestResult {
  code: string;
  test: string;
  measuredValue?: number;
  unit?: string;
  serviceLimit?: string;
  outcome: "pass" | "fail" | "inconclusive" | "not_done";
  note?: string;
  recordedAt: string;
}

interface ConfirmationRecord {
  code: string;
  cause: string;
  evidence: "test_result" | "component_measurement" | "repair_verified" | "oem_record";
  recordedAt: string;
  note?: string;
}
```

Invariants:

- `notSupported: true` must render "Not supported by this ECU", never `0`.
- `protocolReported` is copied from the adapter; if absent, render "Not reported by
  adapter", never a guessed protocol or a compatibility claim.
- `confirmations` is only appended by explicit user action after a `TestResult` with a
  measured value and service limit (or a documented component measurement / OEM record).
- Clearing returns a `ClearResult` recorded in the session; `clearCodes` requires a
  `ClearConfirmation` object with user acknowledgement and pre-clear code list.
- `TestResult.outcome === "fail"` alone does not create a `ConfirmationRecord`.

## 5. Adapter abstraction and protocol layer

### 5.1 Connection flow

1. User gesture opens transport; browser permission requested only then.
2. Initialize adapter (e.g. `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATSP0` for an
   ELM327-class adapter; exact sequence lives in the driver, not in UI code).
3. Read adapter identity (`ATI`), voltage (adapter `ATRV` and/or Mode 01 PID 42 where
   supported) and note the source of each value.
4. Auto-detect protocol and record the protocol string the adapter reports (`ATDPN` /
   equivalent). Do not map a protocol string to a vehicle compatibility claim.
5. Probe Mode 01 PID 00/20/40/60/80 support bitmaps; store supported PIDs.
6. Read Mode 01 PID 1C (OBD standard reported by ECU) and Mode 09 PIDs 02/04/06/0A
   where supported; missing answers are recorded as not supported/unavailable, never
   guessed.
7. Poll only PIDs the ECU supports; schedule at configurable rate (default 1 Hz for
   dashboard cards, pause when hidden) with per-request timeout and backpressure.

### 5.2 Supported protocol candidates

From the secondary OBD source (`src-wikipedia-obd` / `src-wikipedia-obd-pids`):
SAE J1850 PWM, SAE J1850 VPW, ISO 9141-2, ISO 14230-4 KWP2000, ISO 15765-4 CAN
(250/500 kbit/s and 29-bit variants). The app probes and displays what the adapter
reports. It does not assert which vehicle supports which protocol; Workstream D
records zero vehicle-specific protocol evidence.

### 5.3 Error taxonomy

`permission_denied`, `no_adapter`, `ignition_off`, `no_response`, `unsupported_protocol`,
`unsupported_pid`, `low_voltage`, `timeout`, `malformed_response`, `adapter_busy`,
`disconnected`, `demo_mode`. Every error surfaces a human message, a retry where
sensible, and never a fabricated value.

### 5.4 Safety guardrails

- Mode 04 clear is the only write action in the first version; it requires the
  confirmation modal and is disabled when voltage is below the configured threshold.
- Mode 08 actuator requests are not automatic; if added later they require a single
  explicit user action, parked vehicle warning and a record of the request in the
  session.
- Polling stops on disconnect and when the page is hidden; no permanent continuous
  polling without user visibility.
- The app warns "Read-only session. Keep the vehicle parked."; it never instructs the
  user to drive for a test.

## 6. Diagnostic reasoning and evidence layer

```
DTC from Mode 03/07/0A
        │
        ▼
KB lookup (code → generic record or unknown)
        │
        ├── no record → "No generic explanation recorded; check OEM service data"
        │
        ▼
Display ECU status + freeze frame (conditions, not proof)
        │
        ▼
List possible causes (all confirmed=false) + tests
        │
        ▼
User runs test → records measured value + service limit + outcome
        │
        ├── fail → "partially verified test only"
        ├── pass → no confirmation of a cause
        └── explicit user confirmation with evidence → session ConfirmationRecord
```

Rules:

- The generic KB's `confirmed_fault` is always null; vehicle confirmations live in the
  session.
- A cause confirmation requires a `ConfirmationRecord` backed by a `TestResult` or
  documented measurement, not a button press alone.
- If an AI layer is added later for explanation wording, it must be retrieval-grounded
  on Workstream B records and show source refs/evidence quality. It must not create
  new DTC/cause/test facts or convert possible causes to confirmed faults.
- The knowledge base is candidate data: a production release needs OEM service-data
  review; the UI shows `evidence_quality` and `verification_status` accordingly.

## 7. Asset integration (component map)

- Read `OBD_DIAGNOSTICS_PREP/data/workstream_a/asset_index.json` first for diagnostic
  groups and priority assets; for any other stored asset use `ASSET_INDEX.json` and its
  metadata, read-only.
- Loading rule (same as existing viewer): use `asset_url` if present, else raw
  `local_path`; include `MeshoptDecoder` and support `KHR_mesh_quantization`; use
  `Box3` real world scale from the loaded scene rather than raw accessor bounds.
- Show `licence`, `accuracy_class`, `compatibility_state`, and `discovered only` vs
  `acquired existing` clearly.
- Only `acquired_existing_in_repo` records may be rendered in the map. Discovered-only
  candidates appear in a "Not in the library yet" list. No placeholder model.
- DTC markers are KB associations (`related_components[].component_category`), never a
  part-failure or fitment claim. No hotspot position is presented as measured unless
  the metadata states it.
- Existing `data/exploded/*` may be reused only as visual layout; the existing label
  `computed_radial_from_assembly_centre` and `mechanical_relationship_claimed: false`
  must remain visible where relevant.

## 8. Iran vehicle coverage and runtime identification

- The vehicle screen offers the Workstream D records (37) and their additional model
  names; it labels every field with evidence state and shows missing generation,
  engine, ECU and protocol.
- No protocol/ECU claim is derived from make/model/year. Runtime identification reads
  VIN, CALID, CVN, ECU name and OBD standard (PID 1C) and stores the raw values.
- A manual selection is labelled "Selected by user — not verified by VIN".
- Compatibility remains `none`; the map is visual reference only.
- A future VIN decoder is optional; if not configured, the raw VIN is shown with
  "VIN decoder not configured". If added, its source must be shown and labelled local
  or remote; no auto-send without consent.

## 9. UI integration with the existing repository

- Routes and screen contracts are in `data/workstream_c/screen_specs.json` and
  `ux/DIAGNOSTIC_UX_SPECIFICATION.md`.
- The future UI can be a standalone page that reuses existing viewer code/loaders
  without editing `viewer/index.html`; for example `viewer/diagnostics/` can be added
  later as a new folder, but this preparation workstream did not create it.
- The UI never modifies `garage/` or `OBD_AUTOMOTIVE_AUDIO/`; no shared CI workflow
  changed.
- Shareable state is in the URL hash only for routes/session id; VIN is not placed in
  a shareable URL unless the user chooses to share it.

## 10. Storage, privacy and reporting

- Local persistence via IndexedDB (or an equivalent privacy-preserving local store);
  session schema versioned. No account/cloud by default.
- Every sample stores timestamp, PID, raw bytes, decoded value/unit and source; every
  test stores measured value, service limit, outcome, timestamp and optional note.
- Report exports: JSON (full trace), Markdown (readable), Print/PDF. VIN masked in
  share text by default; location never recorded unless opted in.
- `ReportBuilder` is deterministic from the local session; it must list not-read /
  unsupported items explicitly and never imply they are OK.
- Deleting a session is local and explicit; the app never clears vehicle DTCs as a
  side-effect of deleting a session.

## 11. Testing strategy (future)

1. **Data contract tests:** validate preparation JSON against `schemas/*.schema.json`;
   run `tools/validate_workstream.py` (checks acquired vs discovered, cause
   confirmation, seven screens, D-case evidence refs).
2. **PID decoding unit tests:** Mode 01/PID formula fixtures from the official SAE
   table; unsupported (`NO DATA`) handled as null/unsupported, never zero.
3. **Adapter simulator fixtures:** recorded raw responses for supported/unsupported
   PIDs, protocol strings, freeze frames, stored/pending/permanent DTCs, low-voltage
   and permission-denied/error paths. Demo mode must be visibly demo.
4. **Evidence tests:** no cause confirmed without test result + service limit +
   explicit user confirmation; generic KB `confirmed_fault` stays null; report shows
   zero confirmed findings by default.
5. **Asset tests:** only `acquired_existing_in_repo` records load; discovered-only
   never load; MeshoptDecoder/quantized bounds handled via loaded scene scale.
6. **UX tests:** acceptance criteria in `screen_specs.json`; mobile 360 px, desktop
   960 px, Persian RTL, screen-reader labels, reduced motion, VIN redaction.
7. **Regression:** existing repository validator (`validate_repo.py`) unchanged and
   passing; `garage/`, audio and shared workflows untouched.

## 12. Rollout phases (implementation plan, not built here)

1. **Data wiring:** bundle the preparation JSON read-only; render evidence badges and
   vehicle search; no adapter.
2. **Adapter layer:** Web Serial ELM327/STN driver + demo fixture; connection screen
   and live dashboard; read-only PIDs, voltage, protocol report.
3. **DTC/code and explanation screens:** Mode 03/07/0A/02, KB lookup, possible
   causes/tests, test result recording, explicit confirmation logic.
4. **Component map:** read existing asset index/metadata read-only, reuse viewer
   loaders, map hotspots and discovered-only separation.
5. **Report and privacy:** JSON/Markdown/PDF export, VIN redaction, local session
   persistence.
6. **Iran runtime identification:** VIN/CALID/CVN/ECU name/PID 1C capture and storage,
   optional VIN decoder, no compatibility claims.

Each phase can ship independently and merges only new diagnostic paths. Existing
viewer, garage, audio and shared workflows must remain untouched.

## 13. Open questions / assumptions

- Which adapter chips (ELM327 v1.5/v2.1 clones, STN) must be supported at launch? The
  driver design assumes an ELM327-compatible AT interface and graceful degradation.
- Which platform transport is first: Web Serial (browser) or native bridge (iOS)?
  Web Serial is the simplest browser path but has browser-support limits; native bridge
  is future work.
- Which OBD PIDs should be default-pinned? The spec proposes RPM, coolant, speed, MAF,
  throttle and control voltage; others depend on supported bitmaps.
- A production DTC knowledge base needs licensed OEM data or a standards license;
  this preparation dataset is secondary-only and candidate-grade.
- No compatibility or ECU/protocol support claim is made for any vehicle until a
  runtime scan or a documented source exists.
