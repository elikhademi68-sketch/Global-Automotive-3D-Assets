# OBD Integration Architecture — Phase 2 technical flow design

Status: Phase 2 design deliverable. No production integration has started.
Evidence date: 2026-12-18.
Builds on `OBD_DIAGNOSTICS_PREP/ARCHITECTURE_INTEGRATION.md` (Phase 1) and the
Phase 2 datasets (`data/phase2/*`, `data/workstream_b/dtc_knowledge_base_phase2.json`).

This document specifies the technical flow for adapter discovery and connection,
ECU identification, protocol detection, DTC reading and clearing, live sensor
acquisition, freeze-frame collection, diagnostic reasoning, evidence-based fault
assessment and diagnostic report generation.

## 1. Design rules

1. **Read-first, local-first.** All diagnostic work happens on the device. No
   cloud call is made unless a future feature is explicitly added and enabled.
2. **Adapter reports, app records.** The protocol, voltage source, supported
   PIDs, VIN, CALID, CVN, ECU name and OBD standard are recorded as raw values
   with their source; the app does not promote them to compatibility claims.
3. **Unsupported is not zero.** `NO DATA`, a negative response or a missing
   service is `not_supported`/`unavailable`, never value 0.
4. **Possible is not confirmed.** A stored DTC is an ECU status; a possible
   cause needs a recorded vehicle-specific test/measurement with a service limit
   before explicit confirmation. Clearing codes is not a repair.
5. **One write action at launch.** Mode 04 clear only, behind explicit
   confirmation and voltage guard. No automatic Mode 08/actuator or reprogramming.
6. **Preserve evidence.** Every request/response, code, freeze frame, test result
   and confirmation carries timestamp, raw bytes where relevant, adapter identity
   and service/PID source.

## 2. Components

```
UI (Workstream C, 7 routes)
  │  view models / user actions
  ▼
DiagnosticSessionService ─────────────► EvidenceService
  │   state machine + session store             │ labels / confirmation rules
  ▼                                             │
ObdAdapter interface ◄── AdapterRegistry         │
  ├── WebSerialElm327Driver                      │
  ├── WebBluetoothDriver (optional)              │
  ├── NativeBridgeDriver (future)                │
  └── DemoDriver (deterministic fixture)         │
  │                                               ▼
  ▼                                      ReportBuilder (JSON/Markdown/PDF)
Vehicle ECU (J1962)
  ├── Mode 01 live data / supported PIDs
  ├── Mode 02 freeze frame
  ├── Mode 03 / 07 / 0A DTC status
  ├── Mode 04 clear (confirmed)
  └── Mode 09 VIN / CALID / CVN / ECU name

Local data (read-only):
  data/phase2/dtc_relationships.json, data/workstream_b/dtc_knowledge_base_phase2.json
  data/workstream_d/iran_vehicle_coverage.json, data/phase2/compatibility_evidence_matrix.json
  data/workstream_a/asset_index.json + existing ASSET_INDEX.json
```

Components and responsibilities:

| Component | Responsibility | Must not |
| --- | --- | --- |
| `AdapterRegistry` | List transports, detect browser/native capability, select driver | Claim a transport is supported if the platform check fails |
| `ObdAdapter` | Open/close transport, send requests, decode frames, return raw response or error | Hide unsupported responses as zero, clear codes without confirmation |
| `ProtocolProbe` | Run initialisation, read adapter identity/voltage, probe PID support bitmaps, record the reported protocol | Map protocol to vehicle compatibility |
| `EcuIdentifier` | Read VIN/CALID/CVN/ECU name/OBD standard via Mode 09 and PID 1C; store raw values | Guess a make/model/year when a PID is unsupported |
| `DtcService` | Read Mode 03/07/0A, decode DTCs, attach status, request freeze frames | Treat stored/pending/permanent as a confirmed fault |
| `FreezeFrameService` | Read Mode 02 frame(s), snapshot PID/DTC/witness data | Treat a snapshot as proof of cause |
| `LiveDataService` | Poll supported PID set, decode values/units, manage staleness and logging | Display unsupported/stale as zero |
| `DiagnosticReasoner` | Look up KB records/procedures, rank possible causes, produce next tests | Auto-confirm a cause, invent a code/test absent from KB |
| `EvidenceService` | Attach evidence quality, source refs, confidence, confirmation statuses | Allow a confirmation without recorded vehicle evidence |
| `ReportBuilder` | Build/export a deterministic report from session | Include claims not present in the session/KB |

## 3. Adapter discovery and connection state machine

States: `idle → transport_selected → permission_granted → adapter_open →
initialised → voltage_checked → protocol_probed → ecu_responded → pids_probed →
ready`, plus `error`, `disconnected`, `demo`.

```
idle
  │ user selects transport, taps Connect
  ▼
transport_selected ──(browser lacks Web Serial/BLE)──► error(unsupported_transport)
  │ request permission on user gesture
  ▼
permission_granted ──(denied)──► error(permission_denied) [Retry]
  │ open port/characteristic
  ▼
adapter_open ──(open failure)──► error(no_adapter)
  │ send reset/init; read adapter version
  ▼
initialised ──(timeout/bad echo)──► error(no_response) [Retry / Demo]
  │ read voltage; compare with guard
  ▼
voltage_checked ──(below threshold)──► warning(low_voltage) [continue reading; block clear]
  │ send protocol auto-detect; read reported protocol
  ▼
protocol_probed ──(unrecognised)──► error(unsupported_protocol) [Retry]
  │ send 0100 (PID support bitmap)
  ▼
ecu_responded ──(no response)──► error(ignition_off / no_response)
  │ read PID 00/20/40/60/80 support bitmaps
  ▼
pids_probed ──► ready
```

Adapter commands (ELM327-compatible driver, not UI code):

1. `ATZ` reset, `ATE0` echo off, `ATL0` linefeeds off, `ATS0` spaces off (or
   keep spaces if driver parses them), `ATH0` headers off (driver may keep
   headers for CAN/ISO parsing as needed).
2. `ATI` adapter identity; `ATRV` adapter voltage (record as `source:
   adapter_atrv`).
3. `ATSP0` auto protocol; after a request, `ATDPN`/`ATDP` reported protocol
   string; store it as `protocolReported` (or `null` if not reported).
4. `0100` and `0120/0140/0160/0180/01A0/01C0` where supported, parse 4-byte
   bitmaps into supported PIDs.
5. `0902` VIN, `0904` CALID, `0906` CVN, `090A` ECU name, `011C` OBD standard
   (all optional per ECU; parse `NO DATA`/NRC as `not_supported`).
6. Mode 02: `0200`? Actually request freeze frame with frame number plus PID
   per SAE J1979 Service 02; driver handles the service-02 frame byte.
7. Mode 03: `03`; Mode 07: `07`; Mode 0A: `0A`; parse multi-frame ISO-TP.
8. Mode 04 clear: `04` only after `ClearConfirmation`, with pre-clear snapshot.

Error taxonomy: `unsupported_transport`, `permission_denied`, `no_adapter`,
`adapter_open_failed`, `init_failed`, `ignition_off`, `no_response`,
`unsupported_protocol`, `unsupported_pid`, `unsupported_service`, `timeout`,
`malformed_response`, `low_voltage`, `adapter_busy`, `disconnected`,
`demo_mode`. Retry policy: one immediate retry on timeout for read-only
requests; no retry loop on clear; backoff on busy; UI shows clear state and
never fabricates a value.

Transport notes: Web Serial is the easiest browser path for an ELM327/STN
adapter; Web Bluetooth depends on BLE characteristics and clone firmware; a
native iOS/Android bridge is future work. Demo mode is deterministic and
labelled "sample data, not a vehicle read".

## 4. ECU identification flow

1. After connection, request Mode 09 PIDs in order: `02` VIN (17 ASCII chars,
   left-padded per table), `04` CALID (16 ASCII chars, multiple messages),
   `06` CVN (4-byte values, multiple), `0A` ECU name (20 ASCII chars), and
   Mode 01 PID `1C` OBD standard value.
2. Store `rawBytes`, decoded ASCII/hex value, supported/not-supported state,
   timestamp and the service/PID source. Do not normalise away null padding.
3. If a user entered a VIN/vehicle record, compare and display match/mismatch
   without overwriting the user's selection automatically.
4. Optionally look up CALID/CVN/ECU-name strings in a future verified local
   index (not built in this phase); absence is `unknown`, not a guess.
5. Vehicle identity in the session is `record`, `vin_only`, `unknown`, or
   `runtime_read`; evidence refs and missing fields remain attached.
6. Show Workstream D engine/ECU/protocol gaps and Phase 2 compatibility matrix
   entries as evidence leads only (`compatibility_claimed: false`).

No make/model/protocol compatibility is inferred from VIN prefix, engine name
or CALID alone. The runtime read becomes evidence for this session; it is not
written back as a general vehicle compatibility fact unless a reviewed source
is added.

## 5. Supported protocol detection

The adapter's protocol auto-detect is run and its reported protocol stored.
Probe order and interpretation:

| Probe result | Recorded state |
| --- | --- |
| `ATDPN`/`ATDP` returns a protocol string | `protocolReported = <string>`, `protocolDetectedBy = adapter` |
| Adapter cannot report a name but `0100` answers | `protocolReported = null`, `protocolDetectedBy = responds_to_request` (not a protocol claim) |
| `0100` fails after auto-detect | try bounded retry; then error `unsupported_protocol`/`no_response` |
| CAN response IDs 7E8h–7EFh observed | note `can_response_ids` with raw frames; do not assert vehicle model compatibility |
| different ECU modules answer | record `ecuCount` and ECU IDs; do not assume all modules are readable by generic OBD |

Supported protocol candidates from the generic OBD source: SAE J1850 PWM/VPW,
ISO 9141-2, ISO 14230-4 KWP2000, ISO 15765-4 CAN 250/500 kbit/s and 29-bit
CAN. The UI labels a detected protocol as "reported by adapter for this
session" and never as a vehicle compatibility badge.

## 6. DTC reading and clearing flow

### 6.1 Stored/pending/permanent read

1. Mode 03 (stored): request `03`, parse all 2-byte DTC pairs across ISO-TP
   frames; status `stored`.
2. Mode 07 (pending): request `07`; status `pending`. If unsupported, record
   `pending_supported=false`, not "no pending codes".
3. Mode 0A (permanent): request `0A`; status `permanent`. If unsupported,
   record `permanent_supported=false`.
4. Mode 01 PID 01: MIL state, DTC count and readiness bitmaps where supported;
   store raw bytes and decoded fields; show "not supported" if absent.
5. Deduplicate by `(code, status)`; a code may appear in more than one status
   (e.g. stored and pending) and each status is retained.
6. DTC decoding: parse first two bits of the first byte to P/C/B/U and 14-bit
   number; render 5-character code; preserve raw bytes.
7. KB lookup: if code exists in the Phase 2 KB, attach description, possible
   causes, tests, procedure ids and source refs; if not, show raw code/status
   and "no generic knowledge-base entry", inventing no causes/tests.
8. Generic access limitation: note that body/chassis/network/transmission codes
   may require enhanced/OEM diagnostics; no claim that generic OBD is complete.

### 6.2 Freeze-frame collection (Mode 02)

- On a stored DTC with freeze frame, request Service 02 frame 0 and the standard
  frozen PIDs (or known supported PID set); PID 02 gives the DTC that caused the
  snapshot.
- Store each returned `pid`, `rawBytes`, decoded `value`, `unit`, timestamp and
  frame number; if no snapshot, store `freeze_frame: null` and show "no freeze
  frame stored".
- Freeze frame is evidence of operating conditions at code set, not proof of a
  cause. The UI labels it "captured by ECU when the code set".

### 6.3 Clearing (Mode 04) state machine

```
idle → confirm_open (user op) → confirmed → pre_clear_snapshot → clearing →
post_clear_read → cleared | failed
```

- `confirm_open`: modal shows session vehicle, current stored/pending/permanent
  codes, voltage, permanent-code note and "clearing is not a repair and can
  erase freeze frames".
- `pre_clear_snapshot`: capture time, voltage, codes/status and freeze-frame
  presence before sending `04`.
- Guard: clear disabled if voltage below configured threshold or connection
  stale; no automatic clear.
- `clearing`: send `04`, one attempt only; if timeout, read status/response
  before retry; never send repeatedly.
- `post_clear_read`: read Mode 03/07/0A again and record what remains; permanent
  codes may remain until the ECU verifies the repair.
- `ClearResult` stored in session with pre/post code lists, timestamp, voltage,
  outcome and raw response; UI shows the result, not "fixed".

## 7. Live sensor data acquisition

- PID catalog: use the standard SAE J1979 PID table (service 01) for decoding
  formulas/units; the app stores raw bytes and decoded value with PID, service,
  timestamp and support state. Not all vehicles support all PIDs.
- Selection: default dashboard PIDs (0C RPM, 05 ECT, 0D speed, 10 MAF, 11
  throttle, 0B MAP, 06/07 STFT/LTFT, 42 control voltage) plus PID suggestions
  from the DTC KB `sensor_pids`/procedure pids for the active code(s).
- Scheduling: only poll supported PIDs; default 1 Hz per PID, pause when hidden
  or disconnected; timeout ~1 s per request (driver-specific), backpressure skip
  if adapter busy; never queue unbounded requests.
- Freshness: each sample has `age_ms`; cards stale after a configurable
  threshold (default 2 s) and never show stale/unsupported as zero.
- Logging: in-memory ring buffer + local persistence; export CSV/JSON includes
  timestamp, PID, raw bytes, value, unit, session id and support state.
- Threshold banners (e.g. coolant > 105 °C, control voltage < 12.0 V) are
  labelled "Attention threshold — not a diagnosis" and are configurable, not
  service limits from the KB.

## 8. Diagnostic reasoning and evidence-based fault assessment

Inputs: vehicle context (Workstream D / VIN / unknown), connection and ECU
identity, DTC statuses, freeze frames, live samples, recorded tests, KBS
(Phase 2 expanded KB + relationships) and source register.

Pipeline:

1. **Normalise observation:** DTC status, raw bytes, freeze frame, sensor values
   and test results each keep source/timestamp/evidence.
2. **KB lookup:** find generic record and procedure(s); attach `source_refs`,
   `evidence_quality`, `verification_status`; no record = unknown code.
3. **Candidate causes:** list all KB `possible_causes` with `confirmed: false`,
   OBDex likelihood where available and component categories. Rank by KB
   evidence and whether related live data/PIDs are supported; ranking is a
   triage hint, not a diagnosis.
4. **Test planning:** select the KB procedure tests whose PIDs/services are
   supported; show unsupported tests as "not available through this adapter".
   Every test expects a measured value compared with an OEM service limit.
5. **Evidence capture:** user records measured value, unit, service limit,
   outcome (pass/fail/inconclusive/not done), note, optional image and time.
   A failed test gives "partially verified test only"; it does not confirm a
   cause automatically.
6. **Confirmation:** only an explicit user action with a recorded test/measurement
   (or documented component measurement / repair verification / OEM record)
   creates a session `ConfirmationRecord`; generic KB `confirmed_fault` stays
   null. The UI keeps possible causes and vehicle-verified findings separate.
7. **Optional AI layer (later):** retrieval-grounded wording only over Phase 2
   KB/source entries; it must not create new DTC facts, service limits or
   confirmations; it must show evidence/source labels and remain local/opt-in.

Confidence model: `source_confidence` and `applicability_confidence` from the
compatibility matrix; evidence quality/verification status from the KB/source
register; each displayed cause/test carries the badge. No confidence score is
computed from an unsupported sensor value or a vehicle name.

## 9. Report generation

Report sections: header (report id, session id, generated time, app version),
vehicle context (VIN masked by default, record/vin_only/unknown/runtime_read,
evidence refs, missing fields), connection (adapter identity, protocol reported,
voltage source, ECU count, supported PIDs scan), DTC table (code, status,
description/evidence, freeze frame present, vehicle confirmation status), sensor
summary (min/max/last, unit, supported state, sample window), recorded tests
(measured value, service limit, outcome, timestamp/recorder), possible causes
vs vehicle-verified findings, limitations (not read/unsupported), sources and
evidence, privacy/export controls.

Determinism: `ReportBuilder` derives the report only from the local session and
committed read-only datasets; repeated export of the same session produces the
same content (aside from export timestamp). JSON export is the full trace;
Markdown/PDF are renderings of that model. VIN is masked in share text by
default; location is never recorded unless opted in. The report disclaimer is
mandatory: diagnostic guidance only, not a substitute for OEM service
information; possible causes are not confirmed until verified on this vehicle.

## 10. Screen-to-flow mapping

| Screen | Flow/data |
| --- | --- |
| Vehicle identification | Vehicle context from Workstream D/VIN/unknown; optional Mode 09 PID 02 after connection |
| OBD connection | State machine above; adapter identity/protocol/voltage/PID bitmaps |
| Live sensor dashboard | LiveDataService supported PID polling, staleness, export |
| DTC fault list | Mode 03/07/0A + Mode 01 PID 01 + Mode 02; clear state machine |
| Component map | Workstream A index + existing ASSET_INDEX/metadata + KB related components; visual only |
| Fault explanation | Phase 2 KB + relationships/procedures + user test results/confirmations |
| Diagnostic report | ReportBuilder deterministic export, redaction and limitations |

## 11. Security, privacy, reliability

- Local-only default; no account/cloud. Any future remote feature must opt in
  and show what is sent (VIN, data) before sending.
- Adapter command allowlist; only Mode 04 write at launch and only with explicit
  confirmation; no Mode 08/actuator automatic requests; no ECU programming.
- Request timeout and cancellation; disconnect/stale detection; no infinite
  polling; stop when page hidden; session persists locally.
- No secrets stored in the repository; OBDex/Wikipedia/source URLs are public.
- Limits: unsupported services/PIDs are `not_supported`; generic adapter clones
  can fail K-line/CAN timing; the app records failures and never fabricates
  results. No production diagnostic claim is made without a review of this
  Phase 2 evidence and real vehicle verification.

## 12. Open decisions before production integration

1. First transport: Web Serial vs Web Bluetooth vs native bridge.
2. Adapter firmware/chip support matrix (ELM327 v1.5/v2.1 clones, STN).
3. Default polled PIDs and sampling/logging limits on low-memory devices.
4. Whether a local VIN decoder is added and its source/licence.
5. Production DTC KB licensing/review (OEM service data vs OBDex/Wikipedia).
6. How runtime ECU/VIN reads are stored (session-only vs a reviewed evidence
   file that requires a source entry and review).
7. Real-vehicle validation plan for Iranian vehicles; no compatibility claim
   until then.

Production integration is intentionally not started: the Phase 2 readiness
report and review gate must pass first.
