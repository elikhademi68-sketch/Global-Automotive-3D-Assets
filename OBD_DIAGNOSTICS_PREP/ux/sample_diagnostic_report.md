# Diagnostic Report — illustrative sample

> **Illustrative sample only.** The values below are examples for layout review, not a
> real vehicle read. A real report is generated from the local session and carries the
> actual timestamps, raw bytes, adapter identity and evidence refs.

**Report ID:** DR-2026-1218-001
**Generated:** 2026-12-18 10:42 (local)
**App version:** diagnostics-prep 0.1
**Session:** SES-2026-1218-001

## Vehicle

- **Selection mode:** user-selected record (not VIN-verified)
- **Vehicle record:** IKCO Samand (Workstream D record `Samand`)
- **VIN:** masked (`NA0000••••••••••`) — redaction on
- **Evidence:** secondary encyclopedia source with maintenance notice; engine
  candidates include PSA XU7JP/L3, XU7JP4/L4, TU5JP4 and EF7 (not field-verified)
- **Missing fields:** generation, ECU variant, supported protocol (no source recorded)

## Connection

- **Adapter:** ELM327 v2.3 (Web Serial, demo session)
- **Protocol reported by adapter:** ISO 15765-4 CAN, 500 kbit/s
- **OBD standard reported (Mode 01 PID 1C):** 7 (EOBD and OBD-II)
- **Voltage (Mode 01 PID 42):** 12.4 V
- **ECUs responding:** 1
- **Supported PIDs scanned:** 05, 0C, 0D, 10, 11, 42

## DTC summary

| Code | ECU status | Generic description | Freeze frame | Vehicle confirmation |
| --- | --- | --- | --- | --- |
| P0171 | Stored (Mode 03) | System Too Lean (Bank 1) | Saved (Mode 02) | **Not confirmed** |

Pending (Mode 07): none returned. Permanent (Mode 0A): not supported by this ECU (not
treated as OK). Generic OBD-II may not read body/chassis/network codes with this adapter.

## Sensor summary (sample)

| PID | Sensor | Min | Max | Last | Unit | State |
| --- | --- | --- | --- | --- | --- | --- |
| 0C | Engine speed | 780 | 2,450 | 812 | rpm | Supported |
| 05 | Coolant temperature | 82 | 89 | 89 | °C | Supported |
| 0D | Vehicle speed | 0 | 54 | 0 | km/h | Supported |
| 10 | MAF | 3.1 | 21.8 | 3.4 | g/s | Supported |
| 06 | Short-term fuel trim B1 | +4.7 | +14.1 | +12.5 | % | Attention threshold (not a diagnosis) |
| 42 | Control-module voltage | 12.1 | 12.5 | 12.4 | V | Supported |

Sample window: 10:36:10–10:39:52, 1 Hz where supported. Unsupported PIDs are excluded
from graphs and never shown as zero.

## Possible causes (not confirmed)

- Vacuum/intake leak after the MAF sensor — **possible cause, not confirmed**
- Dirty or under-reporting MAF sensor — **possible cause, not confirmed**
- Low fuel pressure from pump, filter or regulator — **possible cause, not confirmed**
- Restricted injector / faulty upstream O2 reading lean — **possible cause, not confirmed**

## Vehicle-verified findings

- **None recorded.** No guided test with a measured value and service limit has been
  recorded in this session.

## Recorded tests

| Code | Test | Measured value | Service limit | Outcome | Recorded at |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | — |

## Evidence & limitations

- **DTC knowledge base:** `OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base.json`
  — generic definition only; `confirmed_fault: null`.
- **Sources:** Wikipedia OBD-II PIDs and On-board diagnostics (secondary, accessed
  2026-12-18); SAE J2012 cited via Wikipedia (standard text not accessed).
- **Not read / unsupported:** pending and permanent DTC modes not supported by this ECU
  in the sample; body/chassis/network codes not read; freeze frames not available for
  pending/permanent.
- **Component map:** visual reference only — no fitment, wiring or mechanical relationship
  is claimed. Generic assets are compatibility state C.
- **Privacy:** VIN masked; no location recorded.

> Diagnostic guidance only. Not a substitute for OEM service information. Possible causes
> are not confirmed faults until verified on this vehicle.
