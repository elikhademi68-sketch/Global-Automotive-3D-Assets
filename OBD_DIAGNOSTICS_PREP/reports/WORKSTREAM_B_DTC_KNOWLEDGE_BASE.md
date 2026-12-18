# Workstream B — Automotive Fault Knowledge Base report

Workstream: B (DTC knowledge base).
Evidence date: 2026-12-18.
Dataset: [`../data/workstream_b/dtc_knowledge_base.json`](../data/workstream_b/dtc_knowledge_base.json)
Verification model: [`../data/workstream_b/verification_model.json`](../data/workstream_b/verification_model.json)
Source register: [`../data/source_manifest.json`](../data/source_manifest.json)

## What was built

A structured candidate knowledge base of **36 generic DTC records**, each carrying:

- DTC code and standardized generic description.
- Category (P/C/B/U), system and subsystem.
- Related components (with repository component category and any verified example asset
  ids; empty where no stored asset exists).
- Common symptoms.
- Possible causes, each explicitly `confirmed: false`.
- Recommended diagnostic tests with OBD service/PID hints and expected observation.
- Source references, evidence quality and verification status.
- `confirmed_fault: null` on every record.

It is a preparation dataset, not an OEM service manual. Definitions are generic
SAE-style names reproduced from secondary public tables; exact OEM definitions can
differ.

## Coverage

| Category | Count | Codes |
| --- | ---: | --- |
| P (powertrain) | 32 | P0011, P0016, P0101, P0102, P0103, P0113, P0117, P0128, P0130, P0135, P0171, P0172, P0201, P0300, P0301, P0302, P0325, P0335, P0340, P0401, P0420, P0430, P0441, P0442, P0455, P0500, P0507, P0601, P0700, P0715, P0740, P0750 |
| C (chassis) | 2 | C0035, C0040 |
| B (body) | 0 | not yet recorded |
| U (network) | 2 | U0100, U0122 |

Systems covered: engine valvetrain/VVT, engine timing correlation, air/fuel metering,
cooling sensors/thermostat, oxygen sensors/heater, fuel trims, injector circuits,
ignition/misfire, knock/crank/cam sensors, EGR, catalyst efficiency, EVAP purge/leaks,
vehicle speed, idle control, control-module memory, transmission control/speed/TCC/shift
solenoids, CAN network communication, ABS wheel speed.

## Possible causes vs confirmed faults

The verification model
([`../data/workstream_b/verification_model.json`](../data/workstream_b/verification_model.json))
defines the rule and the UI wording:

- A **stored DTC** (Mode 03) only means the ECU set the code; it does not confirm a
  component failure. Pending (Mode 07) and permanent (Mode 0A) are separate ECU
  statuses.
- Every cause in the knowledge base is a **possible cause** with `confirmed: false`.
- `confirmed_fault` is **null** for every generic record — no vehicle-specific
  verification was performed in this workstream.
- The UI may record a vehicle-specific confirmation only from a measured test against a
  service limit, a component measurement, a documented repair with post-repair
  verification, or an OEM service record; clearing codes does not confirm a repair.
- Freeze-frame data (Mode 02) is evidence of conditions, not proof of cause.

## Evidence quality

| Field | Value / meaning |
| --- | --- |
| `evidence_quality` | `standard_definition_secondary` for every record |
| `verification_status` | `generic_definition_only` for every record |
| Source refs | `src-wikipedia-obd`, `src-wikipedia-obd-pids`, `src-sae-j2012-secondary`, `src-sae-j1979-secondary` |
| Official standard text | Not read/purchased; SAE J2012 and J1979 are cited via Wikipedia |
| Generic DTC names | Widely published generic names; must be verified against the current SAE J2012 digital annex and OEM data before production use |

## Gaps and cautions

- No B-body codes, no diesel SCR/DPF/NOx-specific codes, no manufacturer-specific
  P1xxx/P2xxx/P3xxx codes, and no EV/hybrid-specific codes are recorded yet.
- Transmission, ABS and network tests generally require enhanced/OEM diagnostics; generic
  OBD-II may not read C/U codes or transmission live data on every vehicle. Several
  records carry `generic_obd_access` notes saying so.
- PID hints are standard-SA E names from the secondary table (e.g. 0C engine speed,
  05 coolant temperature, 10 MAF, 06/07 fuel trims, 42 control-module voltage); the UI
  must show "not supported" when the ECU does not return one, never zero.
- The expected values in tests are checks to compare with OEM limits, not measured
  results. No test has been run here.
- Every cause list includes "common" candidates (e.g. fuel cap for P0442) without
  promoting them to confirmed faults.
- Structural checks are implemented in `OBD_DIAGNOSTICS_PREP/tools/validate_workstream.py`
  (duplicate codes, `confirmed: false`, `confirmed_fault: null`, required fields). The
  script could not be executed in this phone environment; the JSON files were written
  directly.

## Safety notes

- Record freeze frame and permanent codes before clearing (Mode 04).
- Clearing resets monitors and may erase evidence; it is not a repair.
- Read-only live data collection must not be presented as a diagnosis.
- Real-world vehicle work follows OEM service procedures; this dataset is preparation
  only.
