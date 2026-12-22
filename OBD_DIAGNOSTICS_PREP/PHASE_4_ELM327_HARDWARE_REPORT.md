# Phase 4 — ELM327 / Hardware Compatibility Report

Version: **4.0.0**. Evidence date: **2026-12-22**.
Verified commit: `879b89db149fd920c1336fadd240863b13ed187b` (CI job
`158028912702`, run `51167619465`).

## Verdict

**Software/protocol compatibility: PASS. Real ELM327/vehicle/ECU validation:
BLOCKED.** No physical adapter, vehicle, ECU or UDS-capable module was
attached in this environment. Simulator and mock-transport results are labelled
**SIMULATED PASS / MOCK PASS** and are never counted as hardware validation.

## Implemented ELM327 and protocol layer

| Area | Implementation (`OBD_DIAGNOSTICS_PREP/app/core/`) | Automated validation |
| --- | --- | --- |
| ELM327 transport/command layer | `elm327.mjs`, `obd2.mjs`: init sequence, AT/ATSP/ATE/ATL/ATS/ATH commands, prompt handling, command queue, timeout, error states; serial baud attempt order 38400/115200/9600/57600 in transports. | **PASS (mock/simulator tests)** |
| ELM327 response parsing | Distinguishes data, `NO DATA`, `?`/errors, `UNABLE TO CONNECT`, `BUS INIT`, `STOPPED`, `SEARCHING`, protocol metadata (`ATH` headers), partial/short payloads, ECU timeout (`TIMEOUT`, 20 ms test). | **PASS** |
| OBD-II services | Mode 01 PIDs + supported bitmap, Mode 02 freeze frames, Mode 03/07/0A stored/pending/permanent DTCs, Mode 04 clear with guard, Mode 06, Mode 09 VIN/CALID/CVN/ECU name. | **PASS (simulator/protocol tests)** |
| CAN / ISO-TP / UDS codecs | 11-bit CAN framing, multi-frame Mode 09/CAN reassembly (`7E8`/`7E9` multiple ECU headers kept separate), ISO-TP single/multi-frame, UDS 0x22 read data by identifier, 0x19 ReadDTCInformation encode/parse with status flags and negative responses. | **PASS (codec tests)** |
| Transport discovery | Web Serial, Web Bluetooth, WebSocket bridge (`wss://` required on HTTPS; `ws://` rejected as mixed content), and the labelled simulator. Unsupported browser APIs return honest UNSUPPORTED errors. | **PASS (MOCK PASS for browser APIs; SIMULATED PASS for simulator)** |
| PID decoding | Public OBD-II formulas and units for supported PIDs (RPM, coolant, speed, MAF, trims, O2, voltage etc.); no invented values on short/unsupported payloads. Default live set includes `03` fuel system status, `05`, `0C`, `0D`, `42` etc. | **PASS** |
| Multiple ECU / errors | `7E8`/`7E9` separate reassembly; malformed vs partial vs unsupported distinguishable; ECU timeout explicit. | **PASS** |
| Mode 04 clear guard | Requires connected state, voltage ≥ 12.0 V, stored/pending DTC non-empty, typed `CLEAR`, pre-clear snapshot, post-clear re-read; no automatic clear; not a repair. | **PASS (SIMULATED PASS)** |
| Live polling | Bounded, non-overlapping poll cycles; stale/old samples are discarded on abrupt loss; no live value is shown as live when the poll failed; polling stops on disconnect. | **PASS (software/simulator)** |
| Container wiring | `STOPSIGNAL SIGTERM`; `HEALTHCHECK` on `/api/health`; server listens on `0.0.0.0:${PORT:-8080}`. | **PASS (CI Docker job `158022746096` at `0398235` and `158028912451` at `879b89d`)** |

## Real connectivity compatibility (not hardware proof)

The app detects browser APIs at runtime and shows `UNSUPPORTED` when absent:

- **Android Chrome/Edge**: Web Serial available when
  `navigator.serial.requestPort` exists (USB/serial ELM327); Web Bluetooth
  available when `navigator.bluetooth.requestDevice` exists (BLE ELM327,
  service UUIDs FFE0/FFF0/18F0, 20-byte writes). Not exercised on a physical
  Android device here.
- **iPhone Safari**: no Web Serial and no Web Bluetooth API; use a
  user-provided `wss://` Wi-Fi ELM327 bridge, or an app/browser that really
  exposes the BLE API (e.g. Bluefy when it does), or a BLE-to-`wss://` bridge.
  Not exercised on a physical iPhone here.
- **Wi-Fi ELM327**: requires a WebSocket-to-serial bridge URL; on HTTPS pages
  `wss://` is required (mixed-content check is tested).
- **Simulator**: deterministic, labelled `Simulator — not a vehicle`; used only
  for tests/demo.

## Exact CI evidence (validate job `158028912702`)

```
ok 12 - PID decoders use the public OBD-II formulas and do not invent values
ok 13 - supported PID bitmaps round-trip and use the documented bit order
ok 14 - ELM327 text parser distinguishes data, NO DATA, errors and protocol metadata
ok 15 - multi-frame Mode 09 VIN and CAN framed payloads reassemble without inventing bytes
ok 16 - ISO-TP / UDS codecs encode and decode single and multi-frame payloads
ok 17 - simulator adapter speaks ELM327 and OBD-II end to end
ok 18 - ELM327 reports an ECU timeout explicitly and keeps malformed responses distinguishable
ok 19 - clear guard blocks low voltage, missing confirmation and empty DTC lists
ok 41 - session reads identity, DTCs, live data and freeze frames from the labelled simulator
ok 46 - live polling stays bounded over repeated cycles and an abrupt transport loss clears ephemeral data
ok 51 - Web Serial transport reports an honest unsupported error when the browser API is absent
ok 52 - Web Serial transport connects, writes a command, receives a prompt and disconnects
ok 53 - Web Bluetooth transport is honest when unsupported and gives a clear error for a missing bridge URL
ok 54 - WebSocket bridge rejects ws:// on an HTTPS page as mixed content
ok 55 - simulator is deterministic enough for integration tests and is not a hardware claim
# tests 55 / pass 55 / fail 0
```

Mode 04 clear and freeze-frame handling are also covered by
`session.test.mjs` and `phase4.test.mjs`. The hardware-evidence validator
(`tools/validate_hardware_evidence.mjs`) rejects simulator evidence, lists
every missing real-device check, and accepts a complete real-transport test
fixture — which is a fixture, not vehicle proof.

## Hardware evidence status

`OBD_DIAGNOSTICS_PREP/validation/hardware_validation_evidence.template.json`
is still `not_run`; no real `hardware_validation_evidence.json` exists.
Hardware validation is **BLOCKED**.

## Exact physical validation steps (not performed here)

1. Use a real ELM327 adapter (USB/serial, BLE, or Wi-Fi bridge) and a 12 V
   vehicle/ECU; keep the vehicle in a safe stationary state.
2. On Android Chrome (or a desktop Chrome/Edge with Web Serial): connect the
   adapter, record adapter identity/protocol (`ATI`, `ATDPN`), read VIN/CALID/CVN
   and ECU name via Mode 09, read supported PIDs and live PIDs in Mode 01,
   read stored/pending/permanent DTCs (03/07/0A), freeze frame (02), and, only
   where supported, Mode 06 results. Record real values with timestamps.
3. On iPhone Safari, use a `wss://` bridge (or BLE-capable browser) and repeat
   the same reads; Service Worker/Home Screen install must be checked on the
   physical browser.
4. Do not issue Mode 04 clear on a vehicle without the owner's confirmation;
   if tested, follow the clear guard (≥ 12.0 V, typed CLEAR, snapshot).
5. Save the real evidence to
   `OBD_DIAGNOSTICS_PREP/validation/hardware_validation_evidence.json` with
   `performed: true`, real transport kind, adapter identity, protocol raw,
   battery voltage, ECU Mode 09 VIN source, DTC modes, live samples and report
   files; validate with
   `node OBD_DIAGNOSTICS_PREP/tools/validate_hardware_evidence.mjs` and update
   `REAL_HARDWARE_VALIDATION.md`.
6. Optional UDS probe: only on a vehicle/module known to support UDS, with
   explicit confirmation; never send writes/clears without OEM procedure.

Until then, all real-adapter/ECU/DTC/live claims remain **BLOCKED** and the
simulator is not counted as hardware validation.
