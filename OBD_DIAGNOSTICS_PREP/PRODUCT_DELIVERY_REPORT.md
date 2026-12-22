# OBD-II Online AI Diagnostics — Product Delivery Report

Verified implementation commit: `121a882` on
`workstream/obd-ai-diagnostics-prep`.
Final CI job (passed): https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51036751526/job/157574405893
Workflow: `.github/workflows/obd_diagnostics_prep.yml`.
Browser verification used the static module preview at commit `6c0877f`:
https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/6c0877f/OBD_DIAGNOSTICS_PREP/app/index.html

Delivery verdict: **implementation delivered and CI-verified on this branch;
NOT yet declared COMPLETE under the real-hardware acceptance rule.** No real
OBD adapter or vehicle was available in this build environment. Everything below
separates what was actually tested from what remains blocked.

## 1. What changed from the old architecture

The old page under `OBD_DIAGNOSTICS_PREP/app/` was a single 1,924-line Step 1
read-only page. It loaded the fixed 37-vehicle preparation files as the vehicle
context and had no adapter, no ECU stream and no server. It was replaced by:

- **Native OBD communication layer**: `core/elm327.mjs` (command queue, prompt
  handling, timeouts, ELM327 init, `ATI`/`ATRV`/`ATDPN`, `NO DATA` and error
  classes, ISO-TP/CAN frame reassembly) and `core/obd2.mjs` (Mode 01 support
  bitmaps and PID reads, Mode 03/07/0A DTCs, Mode 02 freeze frames, Mode 09
  identity, guarded Mode 04 clear).
- **Adapter abstraction**: `core/transports.mjs` with Web Serial, Web Bluetooth
  LE, a WebSocket bridge for ELM327 WiFi adapters, and an explicitly labelled
  simulator. `discoverTransports()` reports real browser capability; unsupported
  transports show an honest state.
- **Connected session engine**: `core/session.mjs` — connect, ECU identity,
  DTC/freeze-frame reads, live polling, stale handling, local triage, online
  AI/retrieval, guarded clear, recheck, explicit confirmation tests and
  consent-only local history.
- **Product server**: `app/server.mjs` — serves `dist/`, exposes `/api/health`,
  `/api/vehicle/decode`, `/api/knowledge/search`, `/api/ai/analyze`, security
  headers, path-traversal protection, body limit, rate limit and provider
  allowlist. A top-level `Dockerfile` runs `npm run build` and starts it on
  `$PORT`/`0.0.0.0`.
- **10-screen responsive UI**: `app/ui.mjs` + `app/styles.css` — Connect &
  Overview, Vehicle & ECU Identity, Live Sensors, AI Analysis, Root Cause,
  3D Component View, Repair Guide, Commands, Post-Repair Recheck, Session
  Report. Desktop has a full rail; mobile has bottom navigation and a drawer.
- **Online clients**: `core/online.mjs` for the browser-to-server API,
  `core/analysis.mjs` for local rule-based triage and AI output validation,
  `core/report.mjs` for the evidence report and Markdown export.

The 10 pages are rendered in the browser without a bundler (plain ES modules);
`scripts/build-site.js` copies the modules and styles into `dist/` (13 app
module/style assets) so the product server serves the same code.

## 2. Fixed vehicle database dependencies removed

The product app no longer loads any of the old fixed-vehicle context files:

- removed from the app: `data/workstream_d/iran_vehicle_coverage.json`,
  `data/phase2/compatibility_evidence_matrix.json`,
  `data/workstream_c/screen_specs.json` and the old 37-car vehicle list;
- removed: `vehicles`, `matrix` and `coverage` entries from `DATA_PATHS`; no
  `vehicleFor()` or `workstream_d` dependency exists in `app/`;
- `validate_app.py` fails if a fixed vehicle database reference returns.

The app still loads only generic reference data, which is not a vehicle profile:

- `data/workstream_b/dtc_knowledge_base_phase2.json` — 454 generic DTC records;
- `data/phase2/dtc_relationships.json` — generic DTC/sensor/component and
  procedure links;
- `data/source_manifest.json` — generic source register;
- `data/workstream_a/asset_index.json` and `ASSET_INDEX.json` — stored visual
  assets for the 3D component view (labelled visual reference only).

Vehicle identity is read at connection time from Mode 09 PID 02 (VIN), PID 04
(CALID), PID 06 (CVN) and PID 0A (ECU name), and protocol from `ATDPN`.
The optional online VIN decode calls NHTSA vPIC and stores the decoded make,
model, year, body, engine and source. Nothing is preloaded as the current
vehicle. On disconnect, identity, DTCs, freeze frames, live samples and local
triage are cleared from memory unless the user has explicitly turned on the
save-consent checkbox; then a local browser snapshot is kept on this device.
No data is sent to the server unless the user presses the online decode,
retrieval or AI action.

## 3. How the online OBD connection is implemented

- **Web Serial** (`WebSerialTransport`): user chooses a serial port; opens the
  selected baud rate (38400 default, also 115200/9600/57600), reads with a
  `TextDecoder` loop, writes with a writer, handles cancellation/disconnect and
  reports a clear error when the browser has no Web Serial API.
- **Web Bluetooth LE** (`WebBluetoothTransport`): user chooses an ELM327 BLE
  adapter; finds the known FFE0/FFF0/18F0 service, subscribes to notifications,
  writes commands in 20-byte chunks and handles `gattserverdisconnected`.
- **WebSocket bridge** (`WebSocketBridgeTransport`): for an ELM327 WiFi adapter
  behind a bridge. Requires `wss://` on an HTTPS page and rejects `ws://` as mixed
  content.
- **Simulator** (`SimulatorTransport`): deterministic ELM327/vehicle simulator
  which is labelled `Simulator (not a vehicle)` everywhere. It is not hardware
  validation.
- The ELM327 command layer serializes commands, waits for `>`, returns explicit
  `NO DATA` / timeout / `UNABLE TO CONNECT` / `CAN ERROR` / `?` states, runs
  `ATZ`, `ATE0`, `ATL0`, `ATS0`, `ATH0`, `ATSP0`, `ATI`, `ATRV`, `ATDPN`, and
  maps protocol codes to ISO 9141-2, ISO 14230-4 KWP, ISO 15765-4 CAN, J1850 and
  J1939 names.
- **ECU discovery**: Mode 09 identity plus the reported protocol and PID bitmap;
  the app does not claim to have discovered modules it did not ask. An optional
  read-only UDS ISO-TP codec/probe path exists (`core/uds.mjs`, DID F190) and is
  labelled "codec ready; not probed in this session" when not executed.
- **Live stream**: only PIDs listed by the Mode 01 support bitmap are polled;
  `NO DATA` / unsupported is marked, never zero; each sample has an age and goes
  stale. Polling stops on hide/disconnect and polls only sequentially.
- **DTCs/freeze frames**: Mode 03 stored, Mode 07 pending and Mode 0A permanent
  are kept separate; `NO DATA` is `supported: null`, not an empty code list.
  Freeze frame Mode 02 is read for stored codes (limit 3 in this product) and is
  shown as evidence, not proof of cause.
- **Safe commands**: read requests only, plus Mode 04 clear. Clear is blocked
  unless connected, voltage >= 12.0 V, stored/pending codes exist and the user
  typed `CLEAR`. It records a pre-clear snapshot, reads again afterwards, keeps
  permanent codes, and never marks the vehicle repaired. No actuator, Mode 08,
  coding or ECU programming command is issued.

## 4. How the online AI analyses data

`core/online.mjs` sends the session evidence to the product server
`POST /api/ai/analyze`. `server.mjs` calls an OpenAI-compatible
`/chat/completions` endpoint with a fixed system prompt that requires:

- only supplied evidence IDs and sources may be cited; no vehicle, sensor,
  measurement or source may be invented;
- stored/pending/permanent DTC status is not a confirmed component failure;
- a hypothesis starts `confirmed:false`; `confirmed:true` requires a
  user-recorded measured test with a service limit;
- possible causes are ranked as hypotheses with gaps and a confirming/next test;
- simulator data is labelled simulator; Mode 04 only runs within the guard;
- insufficient evidence must be stated, not guessed.

Evidence passed to the AI is built in `analysis.mjs` from the adapter/protocol/
voltage, ECU identity, supported PIDs, DTCs, freeze frames, live statistics and
local triage. It does not include a fixed vehicle profile.

The browser validates the returned JSON (`validateAiAnalysis`): evidence IDs must
exist in the evidence index, an AI-claimed `confirmed:true` without a matching
user-recorded value and service limit is forced back to `false` with a warning,
AI-cited sources not in the retrieved source set are marked unverified, and the
result is labelled provider/model/time. The local rule-based triage is shown
separately and is not called online AI.

AI credentials: the server reads `AI_API_KEY` (optional `AI_BASE_URL` /
`AI_MODEL`) from its environment; the user can also enter an OpenAI-compatible
key in Settings for the tab. The key stays in tab memory, is sent only to this
server in `x-ai-key`, is never written to reports or saved sessions, and the
server never echoes it. If no key is present, the app reports `AI_KEY_MISSING`;
it does not fabricate an AI result. Custom base URLs are limited to an allowlist
unless `ALLOW_CUSTOM_AI_BASE=1` is set, and HTTPS is required.

## 5. Online technical knowledge retrieval

`POST /api/knowledge/search` in the server calls real public providers:
NHTSA vPIC VIN decode, NHTSA recalls by decoded make/model/year, Wikipedia
search, DuckDuckGo Instant Answer, and optional Tavily/Brave when their keys are
configured. Every returned source includes a title, URL, provider, retrieval
timestamp and licence note; provider failures are returned as warnings with no
invented source. If everything fails, the response has `online:false`,
`sources:[]`, warnings and an explicit UI state. This is real online retrieval,
not a stored compatibility database.

## 6. Protocols and tests actually exercised

### Executed in CI (job 157574405893, commit 121a882)

- **Node product tests: 27 passed, 0 failed** (`node --test tests/obd_product/*.test.mjs`).
  They cover: OBD Mode 01 PID formulas and units; unsupported/short data;
  supported PID bitmaps; DTC 2-byte encode/decode; ELM327 text parsing for
  data/NO DATA/unable-to-connect/?/protocol/voltage; Mode 09 multi-frame VIN;
  CAN header ISO-TP reassembly; Mode 02 freeze frame and support bitmap;
  Mode 03/07/0A; Mode 04 clear guard and confirmation; ISO-TP/UDS codec and
  negative responses; Web Serial connect/write/receive/disconnect; Web Bluetooth
  unsupported and bridge URL errors; WebSocket mixed-content rejection;
  simulator end-to-end init/PID/DTC/identity/freeze frame; session read,
  disconnect cleanup, consent-only save, recheck, confirmation, Mode 04 guard,
  online AI failure and invalid confirmation handling, polling stability with
  bounded samples, abrupt transport loss cleanup, online VIN/knowledge calls;
  server health, static files, security headers, path traversal, VIN validation,
  online retrieval with provider URLs/times, failure honesty, AI key handling,
  output validation, upstream errors, body size and environment key handling.
- **Python tests: 11 tests passed** (`python -m unittest tests.test_diagnostics_app`),
  covering the product module shell, 10 screens, absence of a fixed vehicle
  database dependency, adapter/transports, OBD/UDS modules, session lifecycle,
  server endpoints/key handling, evidence labels, site-module build and the
  architecture validator.
- **Architecture validator** (`OBD_DIAGNOSTICS_PREP/tools/validate_app.py`):
  passed; it checks required product files, generic reference paths, 10 screens,
  evidence labels, server capabilities, transports, session wiring, removal of
  fixed vehicle database references, no literal API key, module shell and
  Dockerfile.
- **JavaScript syntax check** (`node --check` on every `OBD_DIAGNOSTICS_PREP/app/*.mjs`):
  passed.
- **Live public online retrieval / VIN decode** (`tools/live_online_check.mjs`):
  passed. It started the product server and made real network requests:
  - VIN `1HGCM82633A004352` decoded by NHTSA vPIC to **HONDA Accord 2003**
    (retrieved `2026-12-22T10:42:03.704Z`), with the vPIC URL recorded.
  - Online knowledge retrieval returned **2 sources** from the real providers
    `nhtsa-vpic=ok`, `nhtsa-recalls=ok`, `wikipedia=ok`, `duckduckgo=ok`;
    `tavily=skipped`, `brave=skipped` because their keys are not set.
- **Slim published site build**: passed; 6 page files, 13 app module/style
  assets, 1,214 JSON files, 54.4 MB, under the 100 MB limit.
- **Browser verification on raw.githack (static preview, commit 6c0877f)**:
  phone (440×956) and desktop (1280×800) rendered all 10 screens with no
  uncaught script error. The labelled simulator connected (VIN
  `S1MULAT0R00000017`, 26 supported PIDs, stored P0300, 19 live samples,
  local triage shown). Live dashboard, AI local triage, Root Cause, visual
  component view, Commands, Recheck and Report rendered. The static preview
  cannot reach `/api/*`, so it showed "Product server unreachable" and no live
  AI/key; this is honest static-preview state, not a server failure.
  Screenshots: `/scratchpad/screenshots/live-sensor-dashboard-with-labelled-simulator-connected.jpg`
  and `/scratchpad/screenshots/obd-diagnostics-desktop-home-with-the-full-rail-navigation.jpg`.
- **Live AI provider call**: **SKIPPED in CI** because `AI_API_KEY` is not set on
  the runner (`LIVE AI SKIPPED` printed by `live_online_check.mjs`). The server's
  `AI_KEY_MISSING` response, allowlist, key non-echo and AI response validation
  paths are tested with a mock provider. This is not a live-provider validation.

### What was NOT exercised

- **No real OBD adapter or vehicle was read.** No hardware validation test was
  performed; no VIN/CALID/CVN/ECU read, DTC, freeze frame or live sample came
  from a real vehicle in this build. All simulator readings are labelled
  simulator and are not hardware validation.
- Web Serial and Web Bluetooth actual hardware paths are implemented and their
  connect/unsupported/error paths are tested, but the build browser had neither
  API available, so a physical adapter was not exercised.
- No real ECU-specific UDS probe or UDS live command was run; only the ISO-TP/UDS
  codec was tested.
- A live AI provider call was not run (no `AI_API_KEY` here); the stub tested the
  proxy contract, not a real model's diagnostic quality.
- No measurement against an OEM service limit exists; generic causes remain
  unconfirmed.
- No high-volume/multi-hour load test was run. The automated stability test runs
  130 simulator poll cycles and checks bounded history and abrupt-loss cleanup.

## 7. Real vehicle test status

**Not performed — this is a remaining acceptance blocker.** No OBD adapter or
vehicle was available to this build environment. The procedure, acceptance
criteria and an unfilled evidence template are in:

- [`validation/REAL_HARDWARE_TEST_RUNBOOK.md`](validation/REAL_HARDWARE_TEST_RUNBOOK.md)
- [`validation/hardware_validation_evidence.template.json`](validation/hardware_validation_evidence.template.json)

The template is explicitly not evidence until a real run is recorded. The
product report from a simulator session says `simulator_only`, and a report with
no real session says `no_real_connection`.

## 8. Which features are actually operational

Operational in CI / static-preview verification:

- 10-screen responsive UI, navigation, reference loading, README/architecture
  boundary labels, report rendering, JSON/Markdown report builders;
- labelled simulator end-to-end: ELM327 init, supported PIDs, Mode 09 identity,
  Mode 01 live stream, Mode 02 freeze frame, Mode 03/07/0A DTCs, Mode 04 clear
  and recheck;
- local rule-based triage, possible-cause ranking, evidence index, gaps and
  repair guidance from the generic KB;
- consent-only local save, ephemeral clear on disconnect and abrupt-loss cleanup;
- product server health/static/API routing, security headers, rate limit, body
  size limit, VIN validation and provider failure states;
- real public online retrieval and NHTSA vPIC VIN decode (`live_online_check`);
- server AI proxy contract with a mock provider and explicit key-missing state.

Implemented but not verified on hardware:

- real Web Serial / Web Bluetooth / WebSocket bridge adapter connection;
- real ECU Mode 09/PID/DTC/freeze-frame/live reads through those transports;
- optional read-only UDS probe;
- a live AI provider call.

## 9. Remaining limitations and honest gaps

1. **Real-hardware validation is outstanding.** This is why the product is not
   declared COMPLETE under the stated rule. Run the runbook with a real adapter
   and vehicle, record the evidence and do not count the simulator as hardware.
2. **Live AI provider call is unverified here** because no AI key was available
   on the CI runner; enter a key in Settings or set `AI_API_KEY` on the deployed
   server and verify the real provider result.
3. Generic DTC knowledge has 454 curated codes out of 9,533 OBDex reviewed
   codes; it is a subset, not OEM completeness. OEM service limits and official
   SAE text were not reviewed/licensed.
4. 16 expected diagnostic components have no stored asset; 406 DTCs have no
   component asset example; 36 have no OBDex related code. The 3D component map
   is explicitly a visual reference, not a fault-location or fitment claim.
5. Iran-market vehicle evidence remains secondary/low-applicability; no fixed
   vehicle database is used or claimed to be compatible.
6. Browser support: Web Serial is Chrome/Edge/Android Chrome; Web Bluetooth is
   Android Chrome/Edge/Bluefy; iOS Safari needs a WebSocket bridge or compatible
   browser. A `ws://` bridge on an HTTPS page is rejected as mixed content.
7. The static preview alone has no `/api/*` server; Run/Docker is needed for
   online AI and retrieval.
8. NHTSA/Wikipedia/DuckDuckGo availability depends on the network; results are
   labelled with provider/URL/retrieval time and missing sources are reported as
   missing, not invented.
9. The product makes no compatibility claim from names, no cause confirmed from
   a stored code, and no repair confirmed from a clear. No OEM-specific
   mechanical measurements were taken.

## 10. Release readiness

**Ready for hardware-validation and live-key validation on branch
`workstream/obd-ai-diagnostics-prep`; not yet release-final under the strict
real-hardware criterion.** CI is green for the implementation and public online
retrieval/VIN paths, the server and UI are testable, and the remaining work is
not hidden: real adapter/vehicle test, live AI key/provider check, and review of
the runbook. Until those are recorded, do not market the product as verified on
a real vehicle or claim that every diagnostic cause is confirmed.
