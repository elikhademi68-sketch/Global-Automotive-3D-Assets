# Diagnostic UX Specification — OBD-II AI Vehicle Diagnostics

Status: preparation specification, implementation-ready.
Workstream: C (diagnostic UX). Evidence date: 2026-12-18.
Machine-readable screen contracts: [`../data/workstream_c/screen_specs.json`](../data/workstream_c/screen_specs.json)
Visual reference wireframes: [`diagnostic_flow_wireframes.html`](diagnostic_flow_wireframes.html)

This document specifies the seven requested screens. It does not change any existing
backend, viewer, garage or audio file. It is written to be implemented against the
Workstream A-D datasets and the existing repository data read read-only.

## 1. Product line and scope

The app is a **read-first OBD-II diagnostic assistant**: it reads the vehicle, explains
what the ECU reports, shows possible causes and tests, lets the user record
vehicle-specific evidence, and produces an evidence-labelled report. It never presents a
guess as a confirmed fault, and it never presents a generic or unbranded 3D asset as
vehicle-compatible.

Scope of this UX spec:

1. Vehicle identification.
2. OBD connection.
3. Live sensor dashboard.
4. DTC fault list.
5. Interactive vehicle component map.
6. Fault explanation.
7. Diagnostic report.

Out of scope: an OEM-level scan tool, writing/programming ECUs, actuator tests beyond a
single deliberate Mode 08 request, cloud accounts, payment, and backend changes.

## 2. Non-negotiable UX rules

| Rule | What the UI must do |
| --- | --- |
| Evidence first | Every vehicle record, asset, ECU string, protocol and cause shows its evidence state (source/quality/verification). |
| Possible is not confirmed | Every cause starts with the badge **“Possible cause — not confirmed”**. Confirmation exists only as a vehicle-specific record with a measured value and service limit. |
| Stored DTC is an ECU status, not a verified fault | Stored (Mode 03), pending (Mode 07) and permanent (Mode 0A) are separate chips, never merged into “confirmed faults”. |
| Unsupported is not zero | A PID or mode the ECU does not return reads **“Not supported by this ECU”**, never 0. Stale readings are grey with their age. |
| Discovered is not acquired | Workstream A candidates marked `discovered_only` appear only in a “Not in the library yet” list; they never load as a component-map asset. |
| Visual map is not fitment | The component map carries **“Visual reference only — not a fitment or wiring claim”** permanently near the viewport. |
| Clearing needs confirmation | Mode 04 is behind an explicit modal that says it resets monitors, may erase freeze frames and is not a repair. |
| Privacy by default | VIN and location stay local. Export masks the VIN unless the user turns redaction off. |
| No invented compatibility | An adapter protocol or ECU answer never becomes a make/model fitment claim. Workstream D records keep `compatibility_claim: none`. |

## 3. Screen flow and navigation

```
Vehicle identification
        │  (vehicle context: record, VIN, or Unknown)
        ▼
OBD connection ──► (reconnect from any session screen)
        │  ECU responds + protocol detected
        ▼
Live sensors ──► DTC fault list ──► Fault explanation ──► Diagnostic report
                      │                    │
                      └──► Component map ◄─┘
```

Routes (hash-based, deep-linkable, matching `screen_specs.json`):

| Screen | Route |
| --- | --- |
| Vehicle identification | `#/session/new/vehicle` |
| OBD connection | `#/session/:sessionId/connect` |
| Live sensor dashboard | `#/session/:sessionId/live` |
| DTC fault list | `#/session/:sessionId/codes` |
| Component map | `#/session/:sessionId/map` |
| Fault explanation | `#/session/:sessionId/codes/:code` |
| Diagnostic report | `#/session/:sessionId/report` |

Persistent chrome: top app bar (back, title, session status dot), bottom session tabs
(Live, Codes, Map, Report), evidence legend bottom sheet. A session without a vehicle
context opens the vehicle screen; a tab needing live data before connection links to the
connection screen instead of showing fake data.

## 4. Layout and design tokens

Mobile-first single column (360–430 px), two columns from 960 px. Reuse the existing
viewer's dark palette where possible and provide a light high-contrast theme. Suggested
tokens (CSS custom properties):

| Token | Dark value | Use |
| --- | --- | --- |
| `--bg` | `#0b1016` | page background |
| `--panel` | `#121a24` | cards |
| `--line` | `#263449` | dividers / borders |
| `--text` | `#e8eef7` | primary text |
| `--muted` | `#93a3b8` | secondary text |
| `--accent` | `#3da5ff` | actions, focus |
| `--ok` | `#41c98a` | verified/supported |
| `--warn` | `#f0b247` | possible/unconfirmed/missing evidence |
| `--danger` | `#ff6b6b` | errors, clear codes, critical thresholds |

Typography: system UI sans at 14–16 px body, 12 px labels, monospace for codes, VIN,
PIDs and raw bytes. Touch targets at least 44 × 44 px. Cards use 12–14 px radius and
8–12 px spacing. Status is always icon + text, never colour alone. Maximum text line
length ~60 characters; long strings (VIN, PID lists) wrap or scroll.

## 5. Shared components and copy

### 5.1 Evidence badges

Required text + icon variants:

| Badge | Meaning |
| --- | --- |
| Verified in repo | Existing committed repository record (not mechanically verified). |
| Secondary source | Wikipedia/tertiary source; may carry maintenance notice. |
| Missing evidence | No source reviewed for this field. |
| Discovered only | Found in a public source, not downloaded or hashed. |
| Not downloaded | Candidate validation state. |
| Possible cause — not confirmed | Default for every KB cause. |
| Confirmed with vehicle evidence | Only with a recorded vehicle-specific test/measurement. |

### 5.2 Status chips

`Stored by ECU` (Mode 03), `Pending` (Mode 07), `Permanent` (Mode 0A), `Supported`,
`Not supported by this ECU`, `Stale`, `Offline`, `Error`.

### 5.3 Mandatory disclaimer

> Diagnostic guidance only. Not a substitute for OEM service information. Possible causes
> are not confirmed faults until verified on this vehicle.

Place the disclaimer on the fault explanation and report screens, and in the component
map/explanation footer. Do not use it as a substitute for the evidence badges — both are
required.

## 6. Screen specifications

The full component-level contracts (layout, components, data bindings, states, actions,
accessibility, evidence rules and acceptance criteria) are in
`data/workstream_c/screen_specs.json`. The sections below give the implementation intent
and key copy.

### 6.1 Vehicle identification — `#/session/new/vehicle`

- VIN input (17 chars, LTR even in RTL), Paste, and a **Read VIN from ECU** button that is
  disabled until the adapter is connected (Mode 09 PID 02). If a VIN decoder is not
  configured, show the raw VIN and “VIN decoder not configured”.
- Iran-market vehicle search read from
  `OBD_DIAGNOSTICS_PREP/data/workstream_d/iran_vehicle_coverage.json` (`vehicles` and
  `additional_model_evidence`). Records show make/model/group and evidence state;
  missing engine, ECU, protocol and generation fields show “Not recorded”.
- **Unknown vehicle** option: selected by user — not verified by VIN.
- Continue requires a choice (record, VIN-only, or Unknown) and creates the session id.
- Never infer make/model from an empty or malformed VIN.

### 6.2 OBD connection — `#/session/:sessionId/connect`

- Transport selector: Web Serial, Web Bluetooth, Native bridge (future), Demo simulator.
  Unsupported browser transports are disabled with the reason shown.
- Connection stepper, each step reported separately: adapter opened → voltage checked →
  initialized → protocol detected → ECU responds → supported PIDs scanned.
- Status card: adapter identity/firmware, protocol string reported by the adapter,
  voltage (Mode 01 PID 42 or adapter source, labelled), ECU count, VIN read state.
- Error states: permission denied, no adapter, ignition off, no ECU response,
  unsupported protocol, low voltage (< 12.0 V sample threshold, configurable; clearing
  codes blocked until voltage recovers).
- Protocol shown is the protocol actually reported; if the adapter does not report it,
  show “Not reported by adapter”. A detected protocol is not a compatibility claim.
- Demo simulator must be permanently labelled “Demo — sample data, not a real vehicle”.

### 6.3 Live sensor dashboard — `#/session/:sessionId/live`

- Pinned metric cards for RPM (0C), coolant temperature (05), vehicle speed (0D), MAF
  (10), intake air temperature (0F), throttle (11), MAP (0B), fuel trims (06/07),
  control-module voltage (42), fuel level (2F), oil temperature (5C) where supported.
- Each card: label, value, unit, PID, age, supported state and sparkline. A PID detail
  bottom sheet shows raw bytes, formula/source and min/max.
- Unsupported PIDs are omitted from graphs and marked “Not supported by this ECU” — never
  zero. Stale cards (> 2 s, configurable) turn grey and show last value time.
- Attention thresholds (e.g. coolant > 105 °C, voltage < 12 V) are labelled “Attention
  threshold — not a diagnosis”.
- Pause/Resume logging; export CSV with timestamp, PID, raw bytes, decoded value, unit,
  session id.

### 6.4 DTC fault list — `#/session/:sessionId/codes`

- Read Mode 03 (stored), Mode 07 (pending) and Mode 0A (permanent) separately; filters
  All / Stored / Pending / Permanent.
- Row: code, generic description, system, status chip, freeze-frame chip, open explain.
  A code absent from the KB shows the raw code and “No generic knowledge-base record
  yet — description not shown”.
- Header shows MIL state and count from Mode 01 PID 01 where supported; a mode that did
  not answer shows “Not supported by this ECU”, not an empty success.
- Freeze frame (Mode 02) attached per code; “No freeze frame stored” when absent.
- Clear DTCs (Mode 04) is a danger action with a confirmation modal listing the session
  vehicle, codes to clear, voltage, and warnings that monitors reset, freeze frames may
  be erased, permanent codes remain until the ECU confirms the repair, and clearing is
  not a repair. Never clear automatically; record pre-clear codes and time.
- Note that generic OBD-II may not read all body/chassis/network codes; that is shown as
  a limitation rather than silently missing.

### 6.5 Interactive vehicle component map — `#/session/:sessionId/map`

- Reuses the existing Three.js viewer/loaders read-only (asset_url first, then raw local
  path; MeshoptDecoder and KHR_mesh_quantization where required; real scale from the
  loaded scene, not raw quantized accessor bounds).
- Vehicle proxy from the selected vehicle record (or Unknown) with accuracy class and
  compatibility state visible: e.g. “Generic sedan proxy · class D · compatibility
  state C · not a fitment claim”.
- System hotspots (engine, ignition, fuel, cooling, transmission, braking, suspension,
  electrical/sensors) read from the Workstream A diagnostic groups and Workstream B
  `related_components`. Hotspot positions are labelled “illustrative position” unless
  the asset metadata documents them.
- DTC markers on hotspots show that the KB associates the system, not that a part failed.
- Component panel: name, category, stored asset id, licence, accuracy class,
  compatibility state, evidence badge, link to fault explanation and asset preview.
  A hotspot with no stored asset shows “No stored visual asset for this component” and
  still opens the system's DTC list. No placeholder model.
- Discovered-only candidates appear only in a “Not in the library yet” list and never
  load as if acquired.
- X-Ray toggle reuses existing viewer behavior where available. A text list fallback is
  always available if WebGL is unavailable or an asset fails to load.

### 6.6 Fault explanation — `#/session/:sessionId/codes/:code`

- Header: code, generic description, ECU status chip, freeze frame chip, generic
  definition/evidence badge.
- Banner: “Possible causes are not a confirmed diagnosis.”
- Sections: what the ECU reports (status + freeze frame); possible causes (badge
  “Possible cause — not confirmed”, each with a Record evidence action); recommended
  diagnostic tests (purpose, expected result, services/PIDs, Record result form);
  related components (category + stored asset thumbnails, link to map); sources and
  evidence (source refs, evidence quality, verification status); add to report.
- Record result form: measured value, unit, service limit, outcome (pass / fail /
  inconclusive / not done), note, optional evidence image, timestamp. A failed test
  gives “partially verified test only” until the user explicitly confirms the cause
  with evidence. Never auto-confirm.
- Unknown code: show raw code/status, “No generic explanation is recorded for this code.
  Check OEM service data.” Do not invent causes or tests.

### 6.7 Diagnostic report — `#/session/:sessionId/report`

- Sections: report header (id, generated time, app version, session id); vehicle summary
  (VIN masked, selected record, evidence refs, missing fields); connection summary
  (adapter, protocol detected, voltage, ECU count, PID scan); DTC table (code, status,
  description, freeze-frame presence, vehicle confirmation status); sensor summary
  (min/max/last, unit, supported state, sample window); recorded tests (measured value,
  service limit, outcome, who/when); possible causes vs vehicle-verified findings;
  limitations (what was not read/unsupported); privacy/export controls.
- “Vehicle-verified findings” shows “No vehicle-verified findings recorded” unless a
  real test/measurement record exists. Possible causes stay in their own column.
- Export JSON (full trace, raw bytes, timestamps, evidence refs), Markdown, Print/PDF,
  Copy summary. VIN is redacted in share text by default with a clear toggle; location
  is not recorded unless opted in.
- A sample layout is in [`sample_diagnostic_report.md`](sample_diagnostic_report.md)
  (illustrative values, not a real vehicle read).

## 7. Data contracts and bindings

The UI consumes these read-only data sources (no existing file is changed):

| Source | Use | Notes |
| --- | --- | --- |
| `OBD_DIAGNOSTICS_PREP/data/workstream_a/asset_index.json` | Component thumbnails, diagnostic groups, asset licence/accuracy/compatibility | Acquired records reference existing metadata; discovered candidates never load as acquired. |
| `OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base.json` | DTC descriptions, possible causes, tests, related components, sources | `confirmed_fault` is null for every record. |
| `OBD_DIAGNOSTICS_PREP/data/workstream_b/verification_model.json` | Evidence/verification vocabulary, fault confirmation statuses | Defines display wording. |
| `OBD_DIAGNOSTICS_PREP/data/workstream_d/iran_vehicle_coverage.json` | Vehicle search and protocol candidates | `compatibility_claim` is `none` for every vehicle. |
| `ASSET_INDEX.json`, existing `metadata.json`, `data/exploded/*` | Existing asset loading and X-Ray/exploded reuse | Read-only; existing paths unchanged. |
| Runtime adapter (future) | Live PIDs, DTC modes, freeze frame, VIN/CALID/CVN/ECU name, protocol, voltage | Must be implemented later; not part of this preparation workstream. |

Session model (local only, implementation-ready shape):

```ts
type EvidenceBadge =
  | "verified_in_repo" | "secondary_source" | "missing_evidence"
  | "discovered_only" | "not_downloaded" | "possible_unconfirmed"
  | "confirmed_with_vehicle_evidence";

type DtcStatus = "stored" | "pending" | "permanent";

interface Session {
  id: string;
  createdAt: string;
  vehicle: {
    mode: "record" | "vin_only" | "unknown";
    recordId?: string;          // Workstream D vehicle_id
    vin?: string;
    evidenceRefs: string[];
    missingFields: string[];    // e.g. ["generation","engine","ecu","protocol"]
  };
  connection?: {
    transport: "serial" | "bluetooth" | "native" | "demo";
    adapterIdentity?: string;
    protocolReported?: string;  // what the adapter reports; null if unreported
    obdStandardPid1C?: string;  // Mode 01 PID 1C value as reported
    voltage?: number;
    supportedPids: string[];
  };
  dtcs: Array<{
    code: string;
    status: DtcStatus;
    freezeFrame?: Record<string, { raw: string; value: number; unit: string }>;
  }>;
  sensorSamples: Array<{
    timestamp: string; pid: string; raw: string; value: number | null; unit: string;
  }>;
  tests: Array<{
    code: string; test: string; measuredValue?: number; unit?: string;
    serviceLimit?: string; outcome: "pass" | "fail" | "inconclusive" | "not_done";
    note?: string; recordedAt: string;
  }>;
  confirmations: Array<{
    code: string; cause: string; confirmedAt: string;
    evidence: "test_result" | "component_measurement" | "repair_verified" | "oem_record";
    note?: string;
  }>;
}
```

Rendering rules: `value` null means not supported/not read, not zero; `protocolReported`
is shown as reported by the adapter, never converted into a vehicle compatibility score;
`confirmations` is empty by default and only populated by explicit user action backed by a
recorded test/measurement.

## 8. Accessibility and localization

- WCAG 2.1 AA contrast. Status always has text + icon (not colour-only). Focus rings
  visible. Minimum 44 px targets. Screen-reader labels on icon buttons; live step status
  uses `aria-live="polite"`; error banners use `role="alert"`; modal focus trap with
  Escape to close and Cancel first.
- Sparklines have a tabular alternative; `prefers-reduced-motion` disables animations.
- English and Persian (`fa`, RTL): mirror layout and icons where appropriate; keep VIN,
  DTC codes, PIDs, raw bytes and numbers LTR with `dir="ltr"`. Translate UI copy only;
  never translate/alter raw ECU bytes or SAE definitions silently.
- Numbers use locale formatting but raw bytes and PIDs stay hexadecimal monospace.

## 9. Acceptance criteria (per screen)

1. **Vehicle**: session can be set up with record, VIN or Unknown; evidence and missing
   fields are visible; no make/model guessed from an empty/invalid VIN.
2. **Connection**: permission, init, protocol and ECU-response outcomes are separate;
   unsupported transports show a reason; demo mode is labelled demo; failure leaves the
   session usable offline with retry.
3. **Live**: every card shows PID, unit, age and supported state; unsupported/stale
   values never show 0; CSV export includes raw bytes and decoded values.
4. **Codes**: stored/pending/permanent are separate; unknown code shows raw code and no
   KB claim; no code is cleared without the explicit modal; limitations are shown.
5. **Map**: loads only stored assets with licence/accuracy/compatibility state; DTC
   markers are labelled associated, not confirmed; no asset/WebGL still usable via list.
6. **Explanation**: causes default to unconfirmed; a recorded test needs measured value
   and service limit; confirmation requires explicit action; unknown code invents
   nothing; sources/evidence are shown.
7. **Report**: report shows zero confirmed faults without recorded tests; recorded test
   appears in recorded tests and (only after confirmation) in vehicle-verified findings;
   export JSON includes full trace and respects VIN redaction.

## 10. Implementation notes / gaps

- The adapter layer, session store and report exporter are future implementation work;
  this workstream only specifies them.
- Workstream A's priority index covers 14 existing assets; the full existing library
  index is generated by `OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py` when
  run on a machine with Python.
- Workstream B is a candidate knowledge base: generic code names, possible causes and
  test guidance need OEM service-data review before production release. No DTC is
  marked confirmed.
- Workstream D has zero vehicle-specific protocol evidence and only EF7-family ECU
  calibration-family names from a Wikipedia article with a maintenance notice. The UI
  must rely on runtime identification (VIN, CALID, CVN, ECU name, PID 1C) rather than
  hardcoded compatibility tables.
- The visual reference HTML is a static wireframe deck; it does not connect to an
  adapter and must not be presented as a live diagnostic tool.
