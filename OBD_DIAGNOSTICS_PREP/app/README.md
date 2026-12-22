# OBD-II Online AI Diagnostics — product app

This is the full product app under `OBD_DIAGNOSTICS_PREP/app/`. It is a modular
browser app plus a small Node server; it does not load a fixed vehicle database
and it never displays simulator data as a real vehicle read.

## Phase 4 updates (latest, version 4.0.0)

- Multi-provider AI: external keys in `core/providers.mjs`/`server.mjs`
  (OpenAI, Google Gemini, Anthropic, Groq, OpenRouter, custom HTTPS host),
  keyed failover/backoff/circuit breaker/usage/provider-health probes, and
  `x-ai-provider: auto`. Keyless providers remain Pollinations Classic and
  LLM7 with no key.
- Optional product-server API token: set `API_ACCESS_TOKEN`/`OBD_API_TOKEN` on
  the server; enter it in Settings (memory only). It is sent as `x-obd-token`
  or `Authorization: Bearer`; `/api/health` stays public.
- Diagnostic engine: `core/diagnostics.mjs` adds classification, triage
  severity, evidence confidence, related-code correlation, freeze-frame
  interpretation, generic plausibility checks and decision trees. Confirmed
  facts need a user-recorded measured test; AI claims never invent sensor
  readings or confirm a cause without one.
- Live polling is guarded (`_pollBusy`) so cycles cannot overlap; abrupt loss
  clears stale ephemeral data.
- The generic DTC KB is now **3,768 records** (36 base preserved + 3,732
  reviewed OBDex P0xx generic-range codes with stated causes). All causes stay
  `confirmed:false`; every `confirmed_fault` is null.
- Self-check and Testing Dashboard provider-health buttons probe `all`, show
  keyed providers and `auth_error` in error styling.
- After the settings screens were fixed, browser checks at `b1fd3ae` passed on
  raw.githack phone 440×956 and desktop 1280×800 (overflow 0, 8 mobile-nav
  destinations, 7 provider options, memory-only token field). The static
  preview still has no `/api`. Physical device validation and a public backend
  remain **BLOCKED**. See `../PHASE_4_FINAL_ACCEPTANCE_REPORT.md`.

## Mobile PWA additions (latest)

- `manifest.webmanifest`, `sw.js`, `theme-init.js`, `icons/` and
  `vendor/qrcode.js` make it an installable, mobile-first PWA. The Service
  Worker caches the app shell and generic reference JSON only; `/api/` and
  `/ws/health` stay live-only, and cached interface is not live vehicle data.
- Dark/light/system themes and persistent UI preferences are in
  `core/preferences.mjs` (theme, reconnect, install hint, AI provider/model/
  base, API base). The AI key is never stored there: tab memory only.
- `MOBILE_NAV` has the 8 required mobile destinations (Dashboard, Connect
  Vehicle, Live Diagnostics, AI Diagnosis, Fault Codes, Vehicle Information,
  Reports, Settings). The 10 original diagnostic screens remain as `SCREENS`,
  plus Dashboard, Connect Vehicle, Settings and Diagnostic Testing Dashboard
  (14 screens total).
- `core/pwa.mjs` detects browser APIs honestly (unsupported is shown as
  UNSUPPORTED), explains iPhone Safari's lack of Web Serial/Web Bluetooth and
  `wss://` ELM327 bridge options, draws the QR of the current page URL, tests
  WebSocket health and handles Service Worker/update state.
- `core/session.mjs` adds bounded automatic reconnect after unexpected loss
  (default on; attempts 1–5; delay 0–5000 ms; fresh ECU read; explicit user
  disconnect cancels it). `tests/obd_product/pwa.test.mjs`,
  `server_pwa.test.mjs` and `session.test.mjs` cover these paths.
- `server.mjs` adds opt-in CORS via `CORS_ORIGINS` (same-origin by default,
  no credentials), `/api/health/providers` real tiny provider/knowledge probes,
  `/ws/health` health-only WebSocket, `X-Request-Id` and structured 5xx logs
  without bodies/headers/keys.
- Public HTTPS static preview: raw.githack at the commit; the same-origin
  backend must be deployed from the top-level Dockerfile (FreeMilk Publish or a
  Docker host) or entered as the HTTPS API base in Settings. Real Android/
  iPhone install, a live AI result and real adapter/vehicle validation remain
  BLOCKED. See [`../MOBILE_PWA_DELIVERY.md`](../MOBILE_PWA_DELIVERY.md).

## What is implemented

- **Native OBD communication layer** — `core/elm327.mjs` (command queue, prompt
  detection, timeouts, ELM327 init, `ATI`/`ATRV`/`ATDPN`, `NO DATA` and error
  classes, ISO-TP/CAN frame reassembly, multiple ECU headers such as `7E8`/`7E9`)
  and `core/obd2.mjs` (Mode 01 support bitmaps and PID reads, Mode 03/07/0A
  DTCs, Mode 02 freeze frames, Mode 09 identity, guarded Mode 04 clear).
  ECU timeouts surface as an explicit `TIMEOUT`; partial/malformed/unsupported
  responses stay distinguishable and are not turned into invented values.
- **Adapter abstraction** — `core/transports.mjs`: Web Serial (USB serial),
  Web Bluetooth LE (ELM327 BLE), a WebSocket bridge for ELM327 WiFi adapters,
  and an explicitly labelled simulator. Discovery reports what the browser
  actually supports. The simulator label is `Simulator (not a vehicle)` and is
  never counted as hardware validation.
- **Reconnection** — `core/session.mjs`: after an unexpected adapter loss the
  session keeps a reconnect target (`lastDisconnect.canReconnect = true`) and
  offers a bounded `reconnect({attempts, delayMs})` (default 2 attempts, 350 ms
  delay; clamped 1–5 / 0–5000 ms). Reconnect does a fresh connect and fresh ECU
  read; it does not restore a stored vehicle profile. An explicit user
  disconnect clears the reconnect target and `canReconnect = false`. Success and
  failure are recorded in `lastReconnect`.
- **ECU discovery and identity** — protocol detection from `ATDPN`, adapter
  identity, voltage, supported PIDs, Mode 09 VIN/CALID/CVN/ECU name. Vehicle
  identity is only what the ECU returns; an online VIN decode is a separate
  request to NHTSA vPIC with its source and retrieval time.
- **Live data stream** — supported default PIDs are polled; values, unit, age,
  staleness and sparkline are shown; `NO DATA` / unsupported is never 0.
- **Diagnostic engine** — `core/analysis.mjs`: local rule-based evidence
  triage, attention thresholds (not diagnoses), ranked possible hypotheses,
  missing evidence, next tests and generic repair guidance. Hypotheses use
  evidence classifications (`CONFIRMED`, `STRONGLY_SUPPORTED`, `POSSIBLE`,
  `INSUFFICIENT_EVIDENCE`), supporting evidence, contradicting evidence,
  confirming tests, gaps and source references; no unsupported numerical
  confidence percentage is shown. Every cause is unconfirmed until a user
  records a measured value and a service limit; the AI cannot self-confirm a
  cause (`validateAiAnalysis` derives classification from supplied evidence
  IDs/user confirmation, strips unknown evidence with a warning and forces
  `confirmed:false` unless a recorded test exists). Clearing a DTC never marks
  a mechanical fault repaired.
- **Online AI reasoning** — `core/online.mjs` + `server.mjs` `/api/ai/analyze`:
  - **Default keyless mode** calls real keyless providers in order:
    Pollinations Classic (`https://text.pollinations.ai/openai`, current
    catalog model `openai-fast`) followed by LLM7.io
    (`https://api.llm7.io/v1/chat/completions`, model `gpt-oss:20b`). Order can
    be selected with `AI_KEYLESS_PROVIDERS` and a provider disabled with
    `AI_KEYLESS_DISABLE`.
  - **Failover and limits**: a failed provider is recorded and the next is
    tried (or retried up to `AI_MAX_RETRIES`, 0–2, default 1, with
    `AI_RETRY_DELAY_MS`, default 250 ms). Rate limits return
    `AI_RATE_LIMITED` with provider failure entries and `retryAfterSeconds`;
    timeouts return `AI_TIMEOUT`; oversized compact evidence returns
    `AI_PROMPT_TOO_LARGE` (16,000-character limit). If all providers fail, the
    error lists every provider failure and no result is invented.
  - **Keyed OpenAI-compatible providers** use an API key from Settings for
    this tab (`x-ai-key`) or server `AI_API_KEY`; OpenAI, OpenRouter, Groq and
    an allowlisted custom HTTPS host are supported (`ALLOW_CUSTOM_AI_BASE=1`
    required for a custom host). Missing keys report `AI_KEY_MISSING`. The
    `x-ai-provider` request header selects keyless or a keyed provider.
  - **Output validation**: the server validates the provider JSON shape; the
    browser validates evidence/classification and source references. Live CI
    reached the real keyless providers but they returned provider-side errors
    (Pollinations Classic HTTP 400 for its own invalid model alias; LLM7 HTTP
    429 `quota_exceeded`), so live AI is recorded as **BLOCKED**; see
    [`../REAL_AI_VALIDATION.md`](../REAL_AI_VALIDATION.md).
- **Online technical knowledge retrieval** — `server.mjs`
  `/api/knowledge/search`: query classification (`vin_decode`,
  `dtc_diagnostic`, `vehicle_information`, `symptom_diagnostic`,
  `technical_query`, `general`), real calls to NHTSA vPIC (VIN decode), NHTSA
  recalls, Wikipedia search, DuckDuckGo Instant Answer and optional Tavily /
  Brave when their keys are configured. Every returned source carries a title,
  URL, provider, `retrievedAt`, validation result, excerpt, provider
  reliability and lexical relevance; failures are returned as warnings with an
  empty source list, not invented sources. Different numeric values for the
  same unit in similar snippets are reported as **potential conflicts** with
  source IDs/values and a verify note; they are not resolved automatically.
- **Safe command execution** — `core/obd2.mjs` allows read requests plus Mode
  04 clear only. Clear requires connected adapter, voltage >= 12.0 V, stored or
  pending codes present, explicit user confirmation (type `CLEAR`), records a
  pre-clear snapshot and re-reads afterwards. No actuator, Mode 08, coding or
  programming command is sent. UDS read-only codec (`core/uds.mjs`, including
  ISO-TP, 0x22 and 0x19 ReadDTCInformation) is present; a UDS probe is
  optional and not auto-sent.
- **Product UI** — 10 responsive screens: Adapter Connection & Diagnostics,
  Vehicle Identification, Live Vehicle Data, AI Diagnostic Analysis,
  Recommended Next Actions, 3D Evidence & Component View, Repair Guidance, DTC
  Scanning & OBD Commands, Recheck & Verification, Diagnostic Report. Dark
  responsive layout with desktop rail and mobile bottom navigation; no inline
  data; all user-facing text uses DOM text nodes. Unexpected-disconnect
  reconnect alert/button is shown; hypotheses show evidence classifications and
  supporting/contradicting evidence; settings describe the keyless best-effort
  providers.
- **Session and privacy** — `core/session.mjs`: vehicle identity, DTCs,
  freeze frames and live samples are in memory for the session. Disconnect
  clears ephemeral data. Local save/history happens only with explicit consent
  (`Allow this browser to save…`) and never includes an AI key. The AI key is
  entered in Settings for this tab only, sent in a request header to the app
  server, and never written to saved sessions or reports.

## Run it

### Product server (recommended; needed for online AI and online retrieval)

From the repository root:

```bash
npm run build
node OBD_DIAGNOSTICS_PREP/app/server.mjs
```

Open `http://localhost:8080/OBD_DIAGNOSTICS_PREP/app/`.

Environment for the server:

| Variable | Purpose |
| --- | --- |
| `PORT` | Listen port; default `8080`; server binds `0.0.0.0`. |
| `AI_API_KEY` | Optional OpenAI-compatible key for `/api/ai/analyze`. |
| `AI_BASE_URL` | Optional OpenAI-compatible base URL; default `https://api.openai.com/v1`. |
| `AI_MODEL` | Optional model; default `gpt-4o-mini`. |
| `AI_TIMEOUT_MS` | Optional AI request timeout; default `50000` ms. |
| `AI_MAX_RETRIES` | Optional bounded retries; 0–2, default `1`. |
| `AI_RETRY_DELAY_MS` | Optional retry delay; default `250` ms, capped `2000`. |
| `AI_KEYLESS_PROVIDERS` | Optional comma list of keyless provider ids in order, e.g. `pollinations-classic,llm7`; default both in that order. |
| `AI_KEYLESS_DISABLE` | Optional comma list of keyless provider ids to disable. |
| `ALLOW_CUSTOM_AI_BASE` | Set `1` only if a custom HTTPS AI host must be allowed. |
| `AI_ALLOWED_HOSTS` | Optional comma list of extra allowed AI hosts. |
| `TAVILY_API_KEY` | Optional online search provider. |
| `BRAVE_SEARCH_API_KEY` | Optional online search provider. |

The user can also enter an AI key in **Settings**; it stays in tab memory and
is sent only to this server. Keys are never committed to the repository.

### Static preview limitation

A static-only preview (for example raw.githack or a plain file server) shows
the UI and reads the generic reference JSON, but `/api/*` is absent. Online AI
and online retrieval then report that the product server is unreachable; the
local triage and the labelled simulator still work. Web Serial and Web
Bluetooth also require a browser that exposes those APIs (Chrome, Edge or
Android Chrome for Web Serial; Android Chrome, Edge or Bluefy for Web
Bluetooth); iOS Safari needs a WebSocket bridge or another browser.

## Generic reference data (not a vehicle database)

`core/datasets.mjs` loads only:

- `../data/workstream_b/dtc_knowledge_base_phase2.json` — 454 generic DTC
  records, every possible cause unconfirmed.
- `../data/phase2/dtc_relationships.json` — generic DTC/sensor/component and
  procedure links.
- `../data/source_manifest.json` — source register for generic references.
- `../data/workstream_a/asset_index.json` and `../../ASSET_INDEX.json` — stored
  visual assets for the 3D component view (visual reference only).

There is no `vehicles`, `matrix` or `coverage` preparation dependency in the
app: no 37-car fixed vehicle profile is loaded as current vehicle data.

## Evidence rules kept visible

- Vehicle identity comes from the ECU; no preloaded make/model/year.
- `Possible cause — not confirmed` is shown on every hypothesis until a user
  records a measured test with a service limit.
- Hypotheses use `CONFIRMED`, `STRONGLY_SUPPORTED`, `POSSIBLE` or
  `INSUFFICIENT_EVIDENCE` with supporting/contradicting evidence and source
  references; no unsupported confidence percentages.
- `Not supported by this ECU` / `NO DATA` is not zero; stale values are marked.
- `Visual reference only — not a fitment or wiring claim` is always shown in
  the 3D view.
- `Simulator — not a vehicle` is shown for a simulator session; it is never
  counted as hardware validation.
- `Clearing a DTC is not a repair`; permanent codes may remain; a recheck does
  not by itself mark a repair.
- Online sources show provider, URL, retrieval time, validation, reliability
  and relevance; failures say so and potential conflicts are shown for
  verification, not resolved automatically.
- Online AI shows provider, model, time and limitations; key missing is
  explicit; AI cannot self-confirm a cause.
- A reconnect after an unexpected adapter loss rebuilds the ephemeral session
  from a fresh ECU read; an explicit user disconnect clears the reconnect
  target.

## Validation

```bash
python3 OBD_DIAGNOSTICS_PREP/tools/validate_app.py
python3 -m unittest tests.test_diagnostics_app
node --test tests/obd_product/*.test.mjs
node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs
node scripts/build-site.js
```

`live_online_check.mjs` starts the product server in-process and verifies the
real public NHTSA vPIC VIN decode and online technical retrieval providers over
the network; it is not a vehicle or adapter test. It records a real keyless AI
rate-limit/provider failure as `LIVE AI BLOCKED` rather than claiming a
successful response.

`validate_app.py` checks architecture wiring and generic reference files.
`tests/obd_product/` covers protocol decoding, transports, session lifecycle,
reconnect, evidence classification, consent/clear/recheck, knowledge
classification/validation/ranking/conflicts, PWA preferences/capabilities/
WebSocket helper, CORS/WS/provider health and server endpoint behaviour.
`tests/test_diagnostics_app.py` checks the source wiring, manifest/SW/mobile
navigation and validator. Node tests use a mock upstream and are not live
provider tests: **47 Node PASS / 0 FAIL, 12 Python PASS** in CI job
`157798539297` (run `51101772688`, `c19d7b4`); the live retrieval step passed
and live keyless AI is **BLOCKED** (Pollinations 403 Turnstile; LLM7 429
quota), so no live AI result is claimed. The slim build passes under 100 MB.
Real hardware validation needs a real OBD adapter and vehicle; see
[`../validation/REAL_HARDWARE_TEST_RUNBOOK.md`](../validation/REAL_HARDWARE_TEST_RUNBOOK.md).

## Real-hardware state

No real OBD adapter or vehicle was available in this build environment. The
product was validated with automated tests and the labelled simulator, not a
real hardware read. A real-hardware test must be performed on a device with a
real adapter before hardware validation can be marked complete. Do not replace
that test with a simulator run.

## Live-AI state

Live keyless AI is **BLOCKED**: Pollinations Classic returned HTTP 400 for its
own invalid model alias, and LLM7.io returned HTTP 429 `quota_exceeded` (retry
in 3600 s). No keyed provider key was available. See
[`../REAL_AI_VALIDATION.md`](../REAL_AI_VALIDATION.md) for the exact evidence.
