# OBD-II Online AI Diagnostics — Product Delivery Report (Phase 3)

Starting commit: `2170d03fe3881c5f014f8dc4de23fce56b59bc77`.
Phase 3 implementation commits: `79da8cb`, `6c3ebf7`, `7cc589d`.
Final implementation / merge commit: `b738b84`.
Final CI job (PASS, all steps):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829
Test-evidence CI job (PASS, Node 35/35):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51049191819/job/157616671480
Workflow: `.github/workflows/obd_diagnostics_prep.yml` (name still says
"Phase 2 validation"; it is the same dedicated workstream workflow).
Evidence date: 2026-12-22.

**Delivery verdict: IMPLEMENTATION COMPLETE / MISSION BLOCKED.** All software
work is implemented, tested and CI-green. Real physical adapter/vehicle
validation and a genuine live-AI provider result remain **BLOCKED**. Nothing
below turns a simulator or mock result into real evidence. Companion reports:
[PHASE3_IMPLEMENTATION_REPORT.md](PHASE3_IMPLEMENTATION_REPORT.md),
[PHASE3_TEST_REPORT.md](PHASE3_TEST_REPORT.md),
[REAL_AI_VALIDATION.md](REAL_AI_VALIDATION.md),
[ONLINE_KNOWLEDGE_VALIDATION.md](ONLINE_KNOWLEDGE_VALIDATION.md),
[ADVANCED_DIAGNOSTICS_VALIDATION.md](ADVANCED_DIAGNOSTICS_VALIDATION.md),
[REAL_HARDWARE_VALIDATION.md](REAL_HARDWARE_VALIDATION.md),
[SECURITY_AUDIT.md](SECURITY_AUDIT.md),
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md),
[FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md).

## 1. What changed in Phase 3

### Workstream A — Real AI provider integration

- Pollinations Classic default model changed from the deprecated alias `openai`
  to the current live catalog name `openai-fast`; the real HTTP 400
  `Invalid model or alias: "openai/gpt-6-luna:classic"` was reproduced and
  documented.
- Added a second real keyless provider, LLM7.io (`gpt-oss:20b`), after
  Pollinations Classic, with ordered failover. `AI_KEYLESS_PROVIDERS` selects
  the order; `AI_KEYLESS_DISABLE` disables providers.
- Added bounded retries (`AI_MAX_RETRIES` 0–2, default 1),
  `AI_RETRY_DELAY_MS` (default 250 ms, capped 2000 ms), configurable
  `AI_TIMEOUT_MS` (default 50 s), `AI_PROMPT_TOO_LARGE` (16,000-char keyless
  prompt), `AI_RATE_LIMITED` with per-provider failures and
  `retryAfterSeconds`, `AI_TIMEOUT`, `AI_UPSTREAM_ERROR`,
  `AI_INVALID_RESPONSE`, and `AI_KEYLESS_DISABLED`.
- Preserved keyed OpenAI-compatible support (OpenAI/OpenRouter/Groq/custom
  allowlisted HTTPS host) and `AI_KEY_MISSING`; the tab sends
  `x-ai-provider` and its key only in `x-ai-key`.
- Every provider failure is recorded; if all fail, the response lists every
  failure and no AI result is invented. No AI fallback result overwrites local
  triage.
- Live AI verdict: **BLOCKED** (real providers contacted; Pollinations HTTP
  400 alias error and LLM7 HTTP 429 `quota_exceeded`; no keyed call). See
  `REAL_AI_VALIDATION.md`.

### Workstream B — Real online automotive knowledge

`POST /api/knowledge/search` now returns a full evidence pipeline:

- Query classification (`vin_decode`, `dtc_diagnostic`, `vehicle_information`,
  `symptom_diagnostic`, `technical_query`, `general`).
- Vehicle-context resolution without a fixed vehicle database.
- Source discovery from NHTSA vPIC, NHTSA recalls, Wikipedia, DuckDuckGo and
  optional Tavily/Brave; failures are warnings with no invented source.
- Source validation (title, HTTPS non-local URL, provider, parseable
  `retrievedAt`), excerpt extraction, provider reliability and lexical
  relevance levels/bases, reliability-then-relevance ranking.
- Potential numeric conflict detection for the same unit in similar snippets
  with source IDs/values and a verify note; not resolved automatically; the
  display unit keeps its form (`°C`) while grouping is case-normalized.
- Response includes `classification`, ranked validated/annotated sources,
  `sourceQuality`, `conflicts`, providers and warnings.
- Live result: **PASS** — real NHTSA vPIC VIN decode and 2 real sources with
  URLs/timestamps. See `ONLINE_KNOWLEDGE_VALIDATION.md`.

### Workstream C — Real OBD-II adapter integration

- ELM327 parser/transport/session layers retained; audited request encoding,
  response parsing, PID/DTC decoding and transport boundaries.
- Added bounded `reconnect({attempts, delayMs})` after an unexpected adapter
  loss: previous transport reconnected, fresh ECU read, `lastReconnect`
  recorded, `reconnected`/`reconnect-failed` events; explicit user disconnect
  clears the reconnect target (`canReconnect = false`).
- Added tests for ECU `TIMEOUT` (20 ms), malformed/partial/unsupported
  responses (3-byte partial RPM payload with `decodePid` null), and multiple
  ECU headers (`7E8`/`7E9`) reassembled separately without inventing bytes.
- Kept Web Serial, Web Bluetooth, WebSocket bridge and labelled simulator
  separate; physical adapter/vehicle test remains **BLOCKED**.
  See `REAL_HARDWARE_VALIDATION.md`.

### Workstream D — Advanced diagnostics engine

- Replaced unsupported numerical confidence percentages with evidence
  classifications: `CONFIRMED`, `STRONGLY_SUPPORTED`, `POSSIBLE`,
  `INSUFFICIENT_EVIDENCE`.
- Each hypothesis carries supporting evidence, contradicting evidence (or an
  explicit empty list), next tests, source references and a classification
  basis; no-record/no-cause branches are explicitly `INSUFFICIENT_EVIDENCE`.
- `validateAiAnalysis` derives classification from supplied evidence IDs and
  user confirmation, strips unknown evidence IDs with a warning, warns on AI
  self-confirmed hypotheses without a recorded test, and marks AI-cited unknown
  sources as unverified.
- Only a user-recorded measured test with a service limit (`confirmed:true`
  only when `confirmsFault === true`, finite value, non-empty `serviceLimit`,
  matching DTC when present) sets `CONFIRMED`; reports show classification
  instead of percentages.
- Stored/pending/permanent DTCs remain ECU statuses, not confirmed faults.
- UDS 0x19 ReadDTCInformation / ISO-TP codec audited and covered by tests
  (0x22, 0x19 request/positive/negative/empty/short/other positive
  subfunctions); read-only, no physical UDS probe claimed. Live UDS probe is
  **BLOCKED**.
- Mode 04 clear guard (connected, voltage >= 12.0 V, stored/pending code
  present, typed `CLEAR`, pre-clear snapshot, post-clear read) retained;
  simulator-only evidence, no auto clear and no repair claim.
- See `ADVANCED_DIAGNOSTICS_VALIDATION.md`.

### Workstream E — Live diagnostic UX

- Kept the 10 required screens and their titles/nav labels:
  1 Adapter Connection & Diagnostics, 2 Vehicle Identification, 3 Live Vehicle
  Data, 4 AI Diagnostic Analysis, 5 Recommended Next Actions, 6 3D Evidence &
  Component View, 7 Repair Guidance, 8 DTC Scanning & OBD Commands,
  9 Recheck & Verification, 10 Diagnostic Report.
- Hypotheses render evidence classification badges, supporting/contradicting
  evidence and source references instead of confidence percentages.
- Added a reconnect alert/button after an unexpected disconnect; an explicit
  user disconnect does not offer reconnect.
- Keyless settings note explains the free best-effort providers and failover
  order; keyed providers and tab-memory key behavior remain.
- Fixed desktop horizontal overflow (no redesign) in `app/styles.css`
  (`html`/`body`/`.app` width/overflow, `.main-wrap`, wrapping top bar/title,
  `min-width:0`/`overflow-wrap` on grid children, cards and key/value rows).
- Browser check at `b738b84`: desktop 1280×800 and phone 440×956, overflow 0,
  settings visible, 6 mobile-nav buttons, screens rendered. See
  `PHASE3_TEST_REPORT.md`.

### Workstream F — Security and reliability

- Preserved API-key non-echo/absence in reports/saved sessions, server key
  handling, HTTPS/allowlist validation, path traversal protection, CSP/security
  headers, same-origin design, body limit and per-IP rate limiting.
- New failover paths do not invent AI fallbacks; provider failures and retry
  information are explicit.
- Knowledge sources are validated before display and potential conflicts are
  reported for verification, not resolved silently.
- No npm production dependency was added; the server uses Node built-ins only.
- No critical/high finding in the reviewed scope; residuals documented in
  `SECURITY_AUDIT.md` (XFF spoofability for the rate-limit key, tab key in JS
  memory, public server-key quota on `/api/ai/analyze`, `window.__obdApp`
  exposure, no CORS, no product auth, tag-level supply-chain pinning, no
  independent pentest).

## 2. Files changed in Phase 3

| File | Change |
| --- | --- |
| `OBD_DIAGNOSTICS_PREP/app/core/analysis.mjs` | Evidence classifications, supporting/contradicting evidence, source references, classification counts/order; AI validation derives classification, strips unknown evidence, warns on self-confirmation/unverified sources. |
| `OBD_DIAGNOSTICS_PREP/app/core/session.mjs` | Reconnect target/lifecycle (`reconnect`, `canReconnect`, `lastReconnect`), fresh ECU read rebuild, confirmation classification update. |
| `OBD_DIAGNOSTICS_PREP/app/core/report.mjs` | Markdown reports use classification/supporting/contradicting evidence instead of confidence percentages. |
| `OBD_DIAGNOSTICS_PREP/app/core/online.mjs` | Sends `x-ai-provider` from the tab token. |
| `OBD_DIAGNOSTICS_PREP/app/server.mjs` | Keyless provider list/failover/retries/timeout/rate-limit handling, `openai-fast` model, knowledge classification/validation/ranking/conflicts, AI prompt schema without numeric confidence, health/keyless state. |
| `OBD_DIAGNOSTICS_PREP/app/ui.mjs` | Reconnect UI, classification rendering, keyless settings notes. |
| `OBD_DIAGNOSTICS_PREP/app/styles.css` | Desktop horizontal overflow fix. |
| `OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs` | Accepts any `keyless-*` provider; records a real rate-limit/upstream failure as `LIVE AI BLOCKED`. |
| `tests/obd_product/protocol.test.mjs` | ECU timeout/malformed/partial/unsupported tests; multiple ECU-header reassembly; 0x19 codec tests. |
| `tests/obd_product/session.test.mjs` | Reconnect lifecycle test. |
| `tests/obd_product/server.test.mjs` | Keyless provider/no-key contract, rate-limit/failover/timeout, knowledge classification/validation/ranking/conflict tests. |

Phase 3 reports added/updated: `PHASE3_EXECUTION_PLAN.md`,
`PHASE3_IMPLEMENTATION_REPORT.md`, `PHASE3_TEST_REPORT.md`,
`REAL_AI_VALIDATION.md`, `ONLINE_KNOWLEDGE_VALIDATION.md`,
`ADVANCED_DIAGNOSTICS_VALIDATION.md`, `REAL_HARDWARE_VALIDATION.md`,
`SECURITY_AUDIT.md`, `KNOWN_LIMITATIONS.md`,
`FINAL_ACCEPTANCE_REPORT.md`, `PRODUCT_DELIVERY_REPORT.md`, `README.md`,
`app/README.md`.

## 3. Fixed vehicle database dependencies removed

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

Vehicle identity is read from Mode 09 PIDs 02/04/06/0A and the protocol from
`ATDPN`; an optional online VIN decode calls NHTSA vPIC and keeps its
source/timestamp. On disconnect, identity/DTC/freeze/live/local triage clear
from memory unless the user explicitly opted into saving; only then is a
browser-local snapshot kept. No vehicle information is sent to the server except
when the user presses online decode, retrieval or AI.

## 4. Online OBD connection implementation

- **Web Serial** chooses a port, opens baud 38400/115200/9600/57600, reads and
  writes, and reports browser API absence and disconnect honestly.
- **Web Bluetooth** chooses a BLE ELM327, locates the FFE0/FFF0/18F0 service,
  subscribes to notifications, writes 20-byte chunks and handles GATT loss.
- **WebSocket bridge** needs `wss://` on an HTTPS page; `ws://` is rejected as
  mixed content.
- **Simulator** is deterministic and labelled as not a vehicle; never counted
  as hardware validation.
- Protocol detection maps `ATDPN` to ISO 9141-2, ISO 14230-4 KWP, ISO 15765-4
  CAN 11/29-bit 500/250 kbps, J1850 and J1939 names. Supported Mode 01 PIDs
  come from the ECU bitmap, not a fixed list.
- Only read requests plus guarded Mode 04 are issued; no actuator/Mode 08/
  coding/programming command exists. Unsupported/NO DATA is shown as such,
  never zero.
- Live polling stops when hidden/disconnected, keeps sample history bounded
  (120) and marks stale values.
- Reconnect after unexpected loss is bounded (1–5 attempts, default 2, 350 ms
  delay, capped 5000 ms); it does a fresh connect and fresh ECU read; an
  explicit user disconnect clears the reconnect target.

## 5. Online AI data path

- Default keyless mode: the browser sends compact session evidence to
  `/api/ai/analyze`; the server calls Pollinations Classic
  (`https://text.pollinations.ai/openai`, model `openai-fast`, no key,
  16,000-character prompt limit) then LLM7.io
  (`https://api.llm7.io/v1/chat/completions`, model `gpt-oss:20b`, no key) in
  order. Failures are recorded per provider; rate limits return
  `AI_RATE_LIMITED` with `retryAfterSeconds`; timeouts return `AI_TIMEOUT`;
  empty/invalid JSON or invalid shape returns `AI_INVALID_RESPONSE`; all
  providers failing returns `AI_UPSTREAM_ERROR` with every provider failure.
- Keyed modes: OpenAI/OpenRouter/Groq/allowlisted custom HTTPS host; the key
  comes from `x-ai-key` (Settings, tab memory) or server `AI_API_KEY`, is
  never echoed and never written to reports/saved sessions. Missing key gives
  `AI_KEY_MISSING`; timeouts give `AI_TIMEOUT`.
- The server validates provider JSON shape; the browser validates evidence
  and source IDs, warns on unknown ones, and forces `confirmed:false` unless a
  user-recorded measured test + service limit exists. The AI's prompt asks for
  evidence classifications/supporting/contradicting evidence, not numerical
  confidence.
- Local rule-based triage is always displayed separately, labelled not online
  AI.
- **Live AI result status is BLOCKED**: the real keyless endpoint was reached
  by CI but Pollinations Classic returned HTTP 400 for its own invalid model
  alias `openai/gpt-6-luna:classic`, and LLM7 returned HTTP 429
  `quota_exceeded` with retry after 3600 s; no keyed API key was available.
  No live AI result is claimed. Mock-provider tests cover the proxy contract.
  See `REAL_AI_VALIDATION.md`.

## 6. Online knowledge retrieval and evidence rules

`POST /api/knowledge/search` calls real public providers: NHTSA vPIC VIN
decode, NHTSA recalls, Wikipedia, DuckDuckGo and optional Tavily/Brave when
keys exist. Every source includes provider, URL, title, licence note,
`retrievedAt`, validation, excerpt, reliability and relevance; failures produce
warnings and an empty source list, never invented sources. CI's real online
check passed with 2 sources from NHTSA vPIC and NHTSA recalls, and
Wikipedia/DuckDuckGo/NHTSA providers answered. Potential conflicts are reported
for verification; they are not resolved facts. The default keyless AI is given
those retrieved sources; its live analysis result remains BLOCKED.

## 7. Tests actually run in CI

Final job `157623130829` on commit `b738b84` passed every step; the
implementation job `157616671480` on commit `6c3ebf7` passed:

- **Node: 35/35 PASS, 0 FAIL** (`node --test tests/obd_product/*.test.mjs`) —
  PID formulas/units; unsupported/short data; support bitmaps; DTC
  encode/decode; ELM327 text parsing (data/NO DATA/unable/voltage/protocol);
  ECU timeout and malformed/partial/unsupported responses; multiple ECU
  headers `7E8`/`7E9`; Mode 09 VIN and CAN/ISO-TP reassembly; Mode 02 freeze
  frames and bitmap; Mode 03/07/0A; Mode 04 guard/confirm; ISO-TP/UDS 0x22 and
  0x19; Web Serial mock connect/write/receive/disconnect; Web Bluetooth
  unsupported/bridge URL errors; WebSocket mixed content; simulator
  end-to-end; session read/cleanup/consent/recheck/confirmation/clear/online
  AI failure/invalid confirmed=true/reconnect after abrupt loss vs user
  disconnect; bounded live polling/history and abrupt adapter-loss cleanup;
  keyless provider contract and rate-limit handling; keyed timeout
  (`AI_TIMEOUT`); server health/static/security/traversal/VIN/retrieval/AI key
  non-echo/output shape/upstream errors/body size/env key; knowledge
  classification/validation/ranking/potential conflict; hardware evidence
  validator (3 tests: simulator rejected, incomplete listed, complete fixture
  accepted).
- **Python: 11 PASS / 0 FAIL** (`test_diagnostics_app.py`).
- **Architecture validator: PASS** (`validate_app.py`): product files, generic
  reference paths, 10 screens, evidence labels, server/transports/session
  wiring, no fixed vehicle DB, no literal API key, module shell, Dockerfile.
- **JavaScript syntax: PASS** (`node --check` on all app `.mjs`).
- **Live public VIN decode/retrieval: PASS** — HONDA Accord 2003 decoded via
  NHTSA vPIC at `2026-12-22T11:46:28.714Z`; 2 real sources (NHTSA vPIC + NHTSA
  recalls); DuckDuckGo/Wikipedia/NHTSA providers answered; Tavily/Brave skipped
  without keys.
- **Live keyless AI: BLOCKED** — real providers reached; Pollinations HTTP 400
  invalid model alias; LLM7 HTTP 429 `quota_exceeded`; CI printed
  `LIVE AI BLOCKED` and `LIVE AI STATUS: BLOCKED`.
- **Build: PASS** — 6 pages, 13 app module/style assets, 1,215 JSON files,
  54.9 MB under the 100 MB limit.
- **Browser check: PASS (UI only)** — 10 screens at phone 440×956 and desktop
  1280×800 on raw.githack at `b738b84`; overflow 0; no script errors;
  simulator session labelled; Web Serial/Bluetooth explicitly unsupported in
  that build browser.
- **Real adapter/vehicle test: BLOCKED** — not performed; no adapter/vehicle.

The first Phase 3 CI run (`79da8cb`, run 51048174303, job 157613230169) had
**33 pass / 2 fail** (partial payload length and conflict unit case); both
were fixed in `6c3ebf7` and the suite re-ran 35/35 PASS. Exact commands and
history are in `PHASE3_TEST_REPORT.md`.

## 8. Real hardware test

Not performed. See `REAL_HARDWARE_VALIDATION.md` and the
[real hardware runbook](validation/REAL_HARDWARE_TEST_RUNBOOK.md). The unfilled
[evidence template](validation/hardware_validation_evidence.template.json) is
`not_run`; it is not evidence. The simulator is never counted as hardware.

## 9. What is genuinely operational

- 10-screen responsive UI, navigation, reference loading, evidence
  labels/classifications, reports, JSON/Markdown export builders.
- Labelled simulator: ELM327 init, PIDs, Mode 09 identity, live stream,
  freeze frames, DTC modes, Mode 04 clear, recheck, consent save, abrupt-loss
  cleanup, reconnect.
- Local triage: evidence index, evidence-classified hypotheses with
  supporting/contradicting evidence, gaps, next tests and repair guidance.
- Product server: health, static/security/traversal, VIN decode and online
  retrieval with real providers, knowledge validation/ranking/conflict
  detection, AI proxy with real keyless failover/retries/timeouts/key-missing
  behavior, body limit and provider allowlist.
- Real online retrieval and NHTSA vPIC VIN decode.
- Hardware evidence validator.

Implemented but not verified on physical equipment: real Web Serial/Bluetooth/
WebSocket ELM327 connections, physical reconnect after adapter loss, ECU/PID/
DTC/freeze/live reads, live UDS probe and real Mode 04 clear. Live AI call is
not verified (BLOCKED above).

## 10. Remaining limitations

See `KNOWN_LIMITATIONS.md`. Key gaps: no physical adapter/vehicle, live AI
provider blocked/no keyed key, reconnect tested only on fake/mock/simulator
transports, generic DTC subset (454/9,533) and no licensed OEM standards,
secondary Iran evidence with 0 compatibility claims, visual-only 3D mapping
with 16 missing expected components, browser API limits/static-preview server
needs, heuristic/lexical knowledge classification and conflict detection, and
a bounded rather than large-scale load test.

## 11. Release readiness

The product implementation is CI-green and ready for hardware/live-provider
acceptance on `workstream/obd-ai-diagnostics-prep`. It is **not release-final
under the strict criterion**: run the real-adapter/vehicle test and record real
evidence, make a real live-AI call with a keyed key or after a keyless provider
responds successfully, then rerun CI and update
[FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md). Do not market the
product as verified on a specific vehicle or claim a confirmed fault/repair
until that evidence exists.

## 12. Final status

**IMPLEMENTATION COMPLETE / MISSION BLOCKED.**

- Implementation: complete, committed, pushed; final CI run
  51051099537 / job 157623130829 passed.
- Real hardware: **BLOCKED** (no adapter/vehicle; evidence template `not_run`).
- Live AI: **BLOCKED** (provider-side failure/quota; no keyed key).
- Online knowledge retrieval/VIN decode: **PASS** (real public sources).
- Security audit: **PASS** for the reviewed scope (no critical/high; low
  residuals documented).
- Tests: **35/35 Node PASS, 11/11 Python PASS**, validator/syntax/build PASS.

## 13. Exact physical validation steps

1. Use a real OBD-II adapter and a vehicle (or bench ECU) with the needed
   protocol; connect via Chrome/Edge/Android Chrome Web Serial, Web Bluetooth
   (Android Chrome/Edge/Bluefy) or a `wss://` ELM327 WiFi bridge.
2. Open the product app with the product server running (`npm run build`;
   `node OBD_DIAGNOSTICS_PREP/app/server.mjs`), or the deployed product URL.
3. Follow `validation/REAL_HARDWARE_TEST_RUNBOOK.md`: record adapter identity
   (`ATI`), `ATDPN`, voltage, Mode 09 identity (VIN/CALID/CVN/ECU name),
   Mode 01 supported PIDs, stored/pending/permanent DTCs, freeze frame, at
   least one live PID sample, and any ECU timeout/malformed/partial/
   unsupported response as returned.
4. If the adapter drops unexpectedly, test the reconnect button and record the
   reconnect result/fresh ECU read; explicitly disconnect and confirm no
   reconnect is offered.
5. Run an online decode/retrieval/AI action only with user consent and record
   the provider/model/URL/timestamps and any failure. For a live AI result, use
   a real key in Settings or set `AI_API_KEY` on the server.
6. Export the report and copy the evidence template to
   `hardware_validation_evidence.json`; fill every field from the real run and
   run `node OBD_DIAGNOSTICS_PREP/tools/validate_hardware_evidence.mjs` until
   it returns `PASSED`.
7. Update `REAL_HARDWARE_VALIDATION.md` and `REAL_AI_VALIDATION.md` with the
   real evidence, commit and push, and verify CI (job `validate`) is green.
8. Only then change the overall status to
   `IMPLEMENTATION COMPLETE / MISSION COMPLETE`.
