# Real Hardware Validation

Verified implementation commit: `71569d4`.
CI job: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51041037748/job/157588977585

**Hardware verdict: BLOCKED.** No physical OBD adapter or vehicle was available
to this build environment. The simulator is explicitly labelled and is never
substituted for a physical hardware test. The real-adapter acceptance test has
not been performed.

## Status table

| Hardware / integration item | Status | Evidence |
| --- | --- | --- |
| ELM327 command queue, prompt detection, timeouts and error classes | **PASS** | Node protocol/transport tests; product server tests; simulator end-to-end test. This is parser/adapter software, not a physical ELM327 test. |
| ELM327 protocol name mapping (J1850, ISO 9141-2, KWP, CAN, J1939) | **PASS** | `describeProtocol` unit tests and parser logic; protocol detection from `ATDPN`. Not verified on physical adapters. |
| Mode 01/02/03/07/09/0A/04 OBD phone layer | **PASS** | Node tests and labelled simulator end-to-end test cover supported bitmaps, PID decode, freeze frames, DTC modes, identity and guarded Mode 04. |
| UDS ISO-TP codec and UDS 0x19 ReadDTCInformation codec | **PASS** | Node test `ISO-TP / UDS codecs...` covers 0x22 ReadDataByIdentifier, positive/negative response and 0x19 codec. No physical UDS probe was run. |
| Simulator end-to-end | **PASS (simulator only)** | Node test `simulator is deterministic...` and browser simulator session: VIN `S1MULAT0R00000017`, 26 supported PIDs, stored P0300, 19 live samples, local triage. It is labelled `Simulator — not a vehicle`. |
| Web Serial transport: connect/write/receive prompt/disconnect | **PASS (mocked browser API)** | Node transport test supplies a real Web Serial-shaped mock port; honest unsupported error is also tested. |
| Web Bluetooth transport: API-absent and bridge URL errors | **PASS (error paths)** | Node transport test; no BLE hardware was available. |
| WebSocket bridge: HTTPS / `ws://` mixed-content rejection and missing URL | **PASS** | Node transport test. A real ELM327 WiFi bridge was not available. |
| Browser support/UI on phone and desktop | **PASS** | raw.githack static checks on commits `6c0877f` / `71569d4`: 10 screens render; no script errors; Web Serial and Web Bluetooth show explicit "Not supported here" in that build browser. |
| Hardware evidence validator | **PASS** | Node tests reject simulator evidence as `INVALID_SIMULATOR`, list missing checks as `INCOMPLETE`, and accept a complete real-transport fixture. The fixture is a test fixture, not vehicle proof. |
| Real USB/serial adapter connection | **BLOCKED** | No adapter attached in this build environment. |
| Real Bluetooth LE adapter connection | **BLOCKED** | No BLE adapter attached. |
| Real WebSocket ELM327 WiFi bridge connection | **BLOCKED** | No bridge/adapter attached. |
| Real vehicle VIN / CALID / CVN / ECU name / protocol read | **BLOCKED** | No vehicle connected; no Mode 09 read from real ECU. |
| Real vehicle supported PID bitmap | **BLOCKED** | No real Mode 01 PID 00 response. |
| Real vehicle stored/pending/permanent DTC read | **BLOCKED** | No real Mode 03/07/0A response. |
| Real vehicle freeze frame (Mode 02) | **BLOCKED** | No real freeze-frame response. |
| Real vehicle live PID samples | **BLOCKED** | No real Mode 01 samples. |
| Real diagnostic services and confirmation of supported services | **BLOCKED** | No physical adapter/vehicle service probing. |
| Guarded Mode 04 clear on a real ECU | **BLOCKED** | No real clear was sent/acknowledged. |
| Real hardware evidence file | **NOT TESTED** | [`validation/hardware_validation_evidence.template.json`](validation/hardware_validation_evidence.template.json) is a template with `status: "not_run"` and null fields; it is not evidence. |

## Procedure and entry criteria

The physical test must follow
[`validation/REAL_HARDWARE_TEST_RUNBOOK.md`](validation/REAL_HARDWARE_TEST_RUNBOOK.md).
It requires a real OBD-II adapter, a vehicle and a browser with the relevant
transport API (Chrome/Edge/Android Chrome for Web Serial; Android Chrome/Edge or
Bluefy for Web Bluetooth; a `wss://` bridge for an ELM327 WiFi adapter). On an
iOS Safari page, Web Serial may be absent and the app says so rather than
pretending an adapter is connected.

It must record at least:

- real transport, adapter identity (`ATI`), `ATDPN` raw/protocol name and voltage;
- ECU Mode 09 identity result (VIN may be null only with an explicit note);
- stored/pending/permanent Mode 03/07/0A statuses (NO DATA is allowed, but must
  be labelled; it is not zero);
- real freeze-frame result;
- at least one real live PID sample;
- real online retrieval and online AI statuses (missing key/offline is recorded,
  not fabricated);
- any clear/recheck and the exported report files;
- `performed: true`, `status: "passed"` and `is_simulator: false`.

The evidence validator in
[`tools/validate_hardware_evidence.mjs`](tools/validate_hardware_evidence.mjs)
must return `PASSED` on the filled evidence file before this report can change
from BLOCKED to PASS. Until then, do not claim ELM327 compatibility,
vehicle-specific support, confirmed faults or a completed hardware test.

## Physical hardware evidence

None yet. Copy the template to `hardware_validation_evidence.json` only after a
real run and fill every field from the real report; never put an API key in the
evidence.
