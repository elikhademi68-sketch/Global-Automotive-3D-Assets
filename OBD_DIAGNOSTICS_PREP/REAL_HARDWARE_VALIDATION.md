# Real Hardware Validation

## Phase 4 update (2026-12-22)

Version **4.0.0**. Software/protocol compatibility **PASS**; real
ELM327/vehicle/ECU validation remains **BLOCKED** (no physical adapter or
vehicle). CI job `158028912702` passed Node **55/55** (parser, CAN/ISO-TP/UDS
codecs, transports, simulator), and Docker job `158028912451` passed the
container health check on the runner. The live-AI result is also BLOCKED
(provider-side). The Phase 4 ELM327/hardware report and the exact physical
validation steps are in
[PHASE_4_ELM327_HARDWARE_REPORT.md](PHASE_4_ELM327_HARDWARE_REPORT.md).
No simulator or mock result is promoted to hardware validation.

## Mobile PWA browser validation (2026-12-22)

Latest implementation commit: `c19d7b4`; CI run `51101772688`, job
`157798539297` — validate **PASS** (all steps). Real hardware remains
**BLOCKED** (no physical ELM327 or vehicle).

What was actually exercised in the browser (FreeMilk iOS WebKit WebView on
raw.githack at phone 440×956 and desktop 1280×800) — **SIMULATED browser
result, not hardware validation**:

- Simulator transport connected: 26 supported PIDs, VIN `S1MULAT0R00000017`,
  stored `P0300`, live polling; labelled `Simulator (not a vehicle)`.
- Unexpected-loss injection: ephemeral vehicle/live cleared, status
  `disconnected`, `canReconnect=true`, automatic reconnect status `waiting`;
  automatic reconnect succeeded on attempt 1 with a fresh ECU read
  (`lastReconnect.status="ok"`, simulator VIN/PIDs/live restored).
- Explicit user disconnect: `canReconnect=false`, `autoReconnect="idle"`, no
  further reconnect after a wait.
- Testing Dashboard self-check: HTTPS **PASS**, manifest/icons **PASS**;
  Service Worker **UNSUPPORTED** in this iOS WebView; backend **FAIL** (HTTP
  404 static preview); WebSocket **FAIL** (static preview); provider health
  **BLOCKED** (no backend); adapter **NOT RUN**; last ECU communication
  **NOT RUN**. No unsupported API was marked PASS.
- Physical Android Chrome/Home Screen install, physical iPhone Safari/Share →
  Add to Home Screen, Service Worker registration and real adapter/vehicle
  evidence were **NOT RUN / BLOCKED**.
- `REAL_HARDWARE_VALIDATION` remains **BLOCKED**; the simulator is never
  counted as real hardware. A real ELM327/vehicle test and validated evidence
  file are still required.

## Phase 3 hardware status (historical)

Starting commit: `2170d03fe3881c5f014f8dc4de23fce56b59bc77`.
Verified implementation commit: `7cc589d`; merge/browser commit: `b738b84`.
Final CI job (PASS, all steps):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829
Test-evidence CI job (PASS, Node 35/35):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51049191819/job/157616671480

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
| UDS ISO-TP codec and UDS 0x19 ReadDTCInformation codec | **PASS (codec tests)** | Node test `ISO-TP / UDS codecs encode and decode single and multi-frame payloads` covers 0x22 ReadDataByIdentifier, positive/negative response, 0x19 request and positive/negative/empty/short parsing. No physical UDS probe was run. |
| ECU timeout and malformed/partial/unsupported responses | **PASS (software)** | Test with a fake no-response transport: `elm.send('ATZ', { timeoutMs: 20 })` rejects with `TIMEOUT`; partial `41 0C 0D` is 3 bytes and `decodePid` returns `null`; malformed `41 0C XY` and unsupported `61 00` stay distinguishable. Not verified on a real adapter. |
| Multiple ECU headers (`7E8` / `7E9`) | **PASS (software)** | Protocol test reassembles two ECU headers into separate payloads and asserts headers `['7E8','7E9']` and their own bytes. Not verified on a real multi-ECU vehicle. |
| Reconnect after abrupt adapter loss | **PASS (software)** | `session.test.mjs`: after unexpected loss `lastDisconnect.canReconnect = true`; `reconnect()` reconnects and rebuilds the ephemeral session from a fresh ECU read with `lastReconnect.status = 'ok'`. Simulator/fake transport only, not a physical adapter drop. |
| No reconnect after explicit user disconnect | **PASS (software)** | Same test: user disconnect clears the reconnect target, `canReconnect = false`, and `reconnect()` rejects. |
| Simulator end-to-end | **PASS (SIMULATED PASS only)** | Node test `simulator is deterministic...` and browser simulator session: VIN `S1MULAT0R00000017`, 26 supported PIDs, stored P0300, 19 live samples, local triage. Labelled `Simulator — not a vehicle`. |
| Web Serial transport: connect/write/receive prompt/disconnect | **PASS (MOCK PASS — mocked browser API)** | Node transport test supplies a Web Serial-shaped mock port; honest unsupported error is also tested. |
| Web Bluetooth transport: API-absent and bridge URL errors | **PASS (error paths only)** | Node transport test; no BLE hardware was available. |
| WebSocket bridge: HTTPS / `ws://` mixed-content rejection and missing URL | **PASS (software)** | Node transport test. A real ELM327 WiFi bridge was not available. |
| Browser support/UI on phone and desktop | **PASS (manual UI check)** | FreeMilk browser on raw.githack at `b738b84`: 10 screens render; no script errors; desktop/phone horizontal overflow 0; Web Serial and Web Bluetooth showed explicit "not supported here" in that build browser. |
| Hardware evidence validator | **PASS** | Node tests reject simulator evidence as `INVALID_SIMULATOR`, list missing checks as `INCOMPLETE`, and accept a complete real-transport fixture. The fixture is a test fixture, not vehicle proof. |
| Real USB/serial adapter connection | **BLOCKED** | No adapter attached in this build environment. |
| Real Bluetooth LE adapter connection | **BLOCKED** | No BLE adapter attached. |
| Real WebSocket ELM327 WiFi bridge connection | **BLOCKED** | No bridge/adapter attached. |
| Real physical adapter-loss and reconnect | **NOT TESTED** | Reconnect was exercised only with fake/mock/simulator transports. |
| Real vehicle VIN / CALID / CVN / ECU name / protocol read | **BLOCKED** | No vehicle connected; no Mode 09 read from a real ECU. |
| Real vehicle supported PID bitmap | **BLOCKED** | No real Mode 01 PID 00 response. |
| Real vehicle stored/pending/permanent DTC read | **BLOCKED** | No real Mode 03/07/0A response. |
| Real vehicle freeze frame (Mode 02) | **BLOCKED** | No real freeze-frame response. |
| Real vehicle live PID samples | **BLOCKED** | No real Mode 01 samples. |
| Real diagnostic services and confirmation of supported services | **BLOCKED** | No physical adapter/vehicle service probing. |
| Live physical UDS probe (0x19 / 0x22) | **BLOCKED** | Codec/tests only; no physical probe was sent. |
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
- any ECU timeout or malformed/partial/unsupported response observed, recorded
  as returned (not converted to zero);
- if multiple ECU headers answer, which ECU/header supplied identity, PIDs and
  codes;
- if the adapter disconnects unexpectedly, the reconnect attempt/result and the
  fresh ECU read; if the user disconnects explicitly, that no reconnect is
  offered;
- real online retrieval and online AI statuses (missing key/offline/provider
  failure is recorded, not fabricated);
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
