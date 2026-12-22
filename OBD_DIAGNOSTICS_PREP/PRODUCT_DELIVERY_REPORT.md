# OBD-II Online AI Diagnostics — Product Delivery Report

Verified implementation commit: `71569d4`.
CI job (passed): https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51041037748/job/157588977585
Workflow: `.github/workflows/obd_diagnostics_prep.yml`.
Browser verification: static module preview at commit `71569d4`
(https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/71569d4/OBD_DIAGNOSTICS_PREP/app/index.html),
phone (440×956) and desktop (1280×800).

**Delivery verdict: implementation delivered and CI-verified on the branch, but
NOT declared COMPLETE under the strict criterion.** Real adapter/vehicle hardware
validation and a real live-AI provider result are still BLOCKED. Nothing below
turns a simulator or mock result into real evidence. Companion reports:
[REAL_AI_VALIDATION.md](REAL_AI_VALIDATION.md),
[REAL_HARDWARE_VALIDATION.md](REAL_HARDWARE_VALIDATION.md),
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md),
[FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md).

## 1. What changed from the old architecture

The old 1,924-line Step 1 page loaded the fixed 37-vehicle preparation files as
vehicle context and had no adapter layer or ECU stream. It was replaced by:

- **Native OBD layer** — `app/core/elm327.mjs` (ELM327 command queue, prompt and
  timeout handling, `ATZ/ATE0/ATL0/ATS0/ATH0/ATSP0`, `ATI/ATRV/ATDPN`, `NO DATA`
  and error states, ISO-TP/CAN reassembly) and `app/core/obd2.mjs` (Mode 01
  support bitmaps and PIDs, Mode 03/07/0A DTCs, Mode 02 freeze frames, Mode 09
  identity, guarded Mode 04 clear).
- **Adapter abstraction** — `app/core/transports.mjs`: Web Serial, Web Bluetooth
  LE, a WebSocket bridge for ELM327 WiFi and a deterministic simulator that is
  labelled `Simulator — not a vehicle` everywhere.
- **Session engine** — `app/core/session.mjs`: connect, ECU identity, supported
  PIDs, live polling/staleness, DTC/freeze-frame reads, local evidence triage,
  online AI/retrieval, guarded clear, recheck, user confirmation tests and
  consent-only local snapshots.
- **Product server** — `app/server.mjs`: serves `dist/`, exposes `/api/health`,
  `/api/vehicle/decode`, `/api/knowledge/search`, `/api/ai/analyze`, security
  headers, traversal protection, body limit, rate limit and provider allowlist.
  Top-level `Dockerfile` runs `npm run build` and serves it on `$PORT`/`0.0.0.0`.
- **10-screen responsive UI** — `app/ui.mjs` + `styles.css`: Connect & Overview,
  Vehicle & ECU Identity, Live Sensors, AI Analysis, Root Cause, 3D Component
  View, Repair Guide, OBD Commands, Post-Repair Recheck and Session Report.
- **Evidence reasoning** — `app/core/analysis.mjs`: local rule-based triage with
  explicit `confidenceBreakdown`/`confidenceLevel`/`confidenceModel:
  local-evidence-v2`; causes stay `possible` unless a user-recorded measured
  value + service limit exists.
- **Server online AI and retrieval** — `app/core/online.mjs`, `server.mjs`:
  keyless Pollinations Classic default + keyed OpenAI-compatible mode, real
  online source retrieval (NHTSA vPIC, NHTSA recalls, Wikipedia, DuckDuckGo;
  optional Tavily/Brave).
- **UDS expansion** — `app/core/uds.mjs`: ISO-TP, 0x22 ReadDataByIdentifier,
  negative/positive decoding, 0x19 ReadDTCInformation codec and UDS DTC status;
  optional probe remains read-only, not auto-sent.
- **Hardware evidence validator** — `tools/validate_hardware_evidence.mjs`:
  rejects simulator evidence, lists missing checks and passes only complete real
  transport/vehicle evidence.

The 10 pages are plain ES modules without a bundler; `scripts/build-site.js`
copies 13 app module/style assets and their HTML shell into `dist/`.

## 2. Fixed vehicle database dependencies removed

The app no longer loads `iran_vehicle_coverage.json`,
`compatibility_evidence_matrix.json`, `asset_intelligence_audit.json` or the old
37-vehicle list. `DATA_PATHS` has no `vehicles`, `matrix` or `coverage` entries;
`validate_app.py` fails if a fixed-database reference returns.

Generic reference data still loaded (not a vehicle profile):

- `data/workstream_b/dtc_knowledge_base_phase2.json` — 454 generic DTC records;
- `data/phase2/dtc_relationships.json` — generic DTC/sensor/component/procedure
  links;
- `data/source_manifest.json` — source register;
- `data/workstream_a/asset_index.json` and `ASSET_INDEX.json` — stored visual
  assets for the 3D view, labelled visual reference only.

Vehicle identity is read when connected from Mode 09 PIDs 02/04/06/0A and the
protocol from `ATDPN`; optional online VIN decode calls NHTSA vPIC and keeps its
source/timestamp. On disconnect, identity/DTC/freeze/live/local triage clear from
memory unless the user explicitly opted into saving; only then is a browser-local
snapshot kept. No vehicle information is sent to the server except when the user
presses online decode, retrieval or AI.

## 3. Online OBD connection implementation

- **Web Serial** chooses a port, opens baud 38400/115200/9600/57600, reads and
  writes, reports browser API absence and disconnect honestly.
- **Web Bluetooth** chooses a BLE ELM327, locates the FFE0/FFF0/18F0 service,
  subscribes to notifications, writes 20-byte chunks and handles GATT loss.
- **WebSocket bridge** needs `wss://` on an HTTPS page; `ws://` is rejected as
  mixed content.
- **Simulator** is deterministic and labelled as not a vehicle; never counted as
  hardware validation.
- Protocol detection maps `ATDPN` to ISO 9141-2, ISO 14230-4 KWP, ISO 15765-4 CAN
  11/29-bit 500/250 kbps, J1850 and J1939 names. Supported Mode 01 PIDs come
  from the ECU bitmap, not a fixed list.
- Only read requests plus guarded Mode 04 are issued; no actuator/Mode 08/coding/
  programming command exists. Unsupported/NO DATA is shown as such, never zero.
- Live polling stops when hidden/disconnected, keeps sample history bounded
  (120) and marks stale values.

## 4. Online AI data path

- Default keyless mode: the browser sends only compact session evidence to
  `/api/ai/analyze`; the server calls the real Pollinations Classic
  OpenAI-compatible endpoint (model `openai`, no key, 16,000-character prompt
  limit) with a strict JSON system prompt. It serializes keyless requests and
  reports `AI_RATE_LIMITED` (429 with `Retry-After`) or `AI_PROMPT_TOO_LARGE`.
- Keyed modes: OpenAI/OpenRouter/Groq/server-allowlisted custom HTTPS host; the
  key comes from `x-ai-key` (Settings, tab memory) or server `AI_API_KEY`, is
  never echoed and never written to reports/saved sessions. A missing key gives
  `AI_KEY_MISSING`; timeouts give `AI_TIMEOUT`.
- The server validates provider JSON shape; the browser validates evidence and
  source IDs, warns on unknown ones, and forces `confirmed:false` unless a
  user-recorded measured test + service limit exists.
- Local rule-based triage is always displayed separately, labelled not online AI.
- **Live AI result status is BLOCKED**: the real keyless endpoint was reached by
  CI but returned HTTP 400 for its own invalid model alias
  `openai/gpt-6-luna:classic`; no keyed API key was available. No live AI
  result is claimed. Mock-provider tests cover the proxy contract. See
  [REAL_AI_VALIDATION.md](REAL_AI_VALIDATION.md).

## 5. Online knowledge retrieval and evidence rules

`POST /api/knowledge/search` calls real public providers: NHTSA vPIC VIN decode,
NHTSA recalls, Wikipedia, DuckDuckGo and optional Tavily/Brave when keys exist.
Every source includes provider, URL, title, licence note and `retrievedAt`;
failures produce warnings and an empty source list, never invented sources. CI's
real online check passed with 2 sources from NHTSA vPIC and NHTSA recalls, and
Wikipedia/DuckDuckGo/NHTSA providers answered. The default keyless AI is given
those retrieved sources; its live analysis result remains BLOCKED.

## 6. Tests actually run in CI

Job `157588977585` on commit `71569d4` passed:

- **Node: 32/32 PASS, 0 FAIL** — PID formulas/units; unsupported/short data;
  support bitmaps; DTC encode/decode; ELM327 text parsing (data/NO DATA/
  unable/voltage/protocol); Mode 09 VIN and CAN/ISO-TP reassembly; Mode 02
  freeze frames and bitmap; Mode 03/07/0A; Mode 04 guard/confirm; ISO-TP/UDS
  0x22 and 0x19; Web Serial mock connect/write/receive/disconnect; Web
  Bluetooth unsupported/bridge URL errors; WebSocket mixed content; simulator
  end-to-end; session read/cleanup/consent/recheck/confirmation/clear/online AI
  failure/invalid confirmed=true; **live polling stability over 130 cycles with
  bounded 120-sample history and abrupt adapter-loss cleanup**; keyless provider
  contract and rate-limit handling; keyed timeout (`AI_TIMEOUT`); server
  health/static/security/traversal/VIN/retrieval/AI key non-echo/output shape/
  upstream errors/body size/env key; **hardware evidence validator (3 tests:
  simulator rejected, incomplete listed, complete fixture accepted)**.
- **Python: 11 tests PASS, 0 FAIL** (`test_diagnostics_app.py`).
- **Architecture validator: PASS** (`validate_app.py`): product files, generic
  reference paths, 10 screens, evidence labels, server/transports/session
  wiring, no fixed vehicle DB, no literal API key, module shell, Dockerfile.
- **JavaScript syntax: PASS** (`node --check` on all app `.mjs`).
- **Live public VIN decode/retrieval: PASS** — HONDA Accord 2003 decoded via
  NHTSA vPIC at 2026-12-22T11:04:13.588Z; 2 real sources (NHTSA vPIC + NHTSA
  recalls); DuckDuckGo/Wikipedia/NHTSA providers answered; Tavily/Brave skipped
  without keys.
- **Live keyless AI: BLOCKED** — real provider reached, HTTP 400 invalid model
  alias; CI printed `LIVE AI BLOCKED` and `LIVE AI STATUS: BLOCKED`.
- **Build: PASS** — 6 pages, 13 app module/style assets, 1,215 JSON files,
  54.9 MB under the 100 MB limit.
- **Browser check: PASS (UI only)** — 10 screens at phone/desktop on raw.githack;
  no script errors; simulator connected in browser and showed VIN/PID/DTC/live/
  local triage; static preview honestly showed server unreachable/no adapter;
  Web Serial and Web Bluetooth were not available in that build browser.
- **Real adapter/vehicle test: BLOCKED** — not performed; no adapter/vehicle.

## 7. Real hardware test

Not performed. See [REAL_HARDWARE_VALIDATION.md](REAL_HARDWARE_VALIDATION.md)
and the [real hardware runbook](validation/REAL_HARDWARE_TEST_RUNBOOK.md). The
unfilled [evidence template](validation/hardware_validation_evidence.template.json)
is `not_run`; it is not evidence. The simulator is never counted as hardware.

## 8. What is genuinely operational

- 10-screen responsive UI, navigation, reference loading, evidence labels,
  reports, JSON/Markdown export builders.
- Labelled simulator: ELM327 init, PIDs, Mode 09 identity, live stream,
  freeze frames, DTC modes, Mode 04 clear, recheck, consent save, abrupt-loss
  cleanup.
- Local triage: evidence index, possible-cause ranking with confidence
  breakdown, gaps, next tests and repair guidance.
- Product server: health, static/security/traversal, VIN decode and online
  retrieval with real providers, AI proxy validation, key-missing/timeout/rate-
  limit behavior, body limit and provider allowlist.
- Real online retrieval and NHTSA vPIC VIN decode.
- Hardware evidence validator.

Implemented but not verified on physical equipment: real Web Serial/Bluetooth/
WebSocket ELM327 connections, ECU/PID/DTC/freeze/live reads, live UDS probe and
real Mode 04 clear. Live AI call is not verified (BLOCKED above).

## 9. Remaining limitations

See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md). Key gaps: no physical
adapter/vehicle, live AI provider blocked/no keyed key, generic DTC subset
(454/9,533) and no licensed OEM standards, secondary Iran evidence with 0
compatibility claims, visual-only 3D mapping with 16 missing expected
components, browser API limits and static-preview server needs, and a bounded
rather than large-scale load test.

## 10. Release readiness

The product implementation is CI-green and ready for hardware/live-provider
acceptance on `workstream/obd-ai-diagnostics-prep`. It is **not release-final
under the strict criterion**: run the real-adapter/vehicle test and record real
evidence, make a real live-AI call with a keyed key or after the keyless
provider fixes its alias, then rerun CI and update
[FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md). Do not market the
product as verified on a specific vehicle or claim a confirmed fault/repair until
that evidence exists.
