# OBD-II Online AI Diagnostics — product app

This is the full product app under `OBD_DIAGNOSTICS_PREP/app/`. It replaced the
old Step 1 read-only preparation page. It is a modular browser app plus a small
Node server; it does not load a fixed vehicle database and it does not display
simulator data as a real vehicle read.

## What is implemented

- **Native OBD communication layer** — `core/elm327.mjs` (command queue, prompt
  detection, timeouts, ELM327 init, `ATI`/`ATRV`/`ATDPN`, `NO DATA` and error
  classes, ISO-TP/CAN frame reassembly) and `core/obd2.mjs` (Mode 01 support
  bitmaps and PID reads, Mode 03/07/0A DTCs, Mode 02 freeze frames, Mode 09
  identity, guarded Mode 04 clear).
- **Adapter abstraction** — `core/transports.mjs`: Web Serial (USB serial),
  Web Bluetooth LE (ELM327 BLE), a WebSocket bridge for ELM327 WiFi adapters,
  and an explicitly labelled simulator. Discovery reports what the browser
  actually supports. The simulator label is `Simulator (not a vehicle)` and is
  never counted as hardware validation.
- **ECU discovery and identity** — protocol detection from `ATDPN`, adapter
  identity, voltage, supported PIDs, Mode 09 VIN/CALID/CVN/ECU name. Vehicle
  identity is only what the ECU returns; an online VIN decode is a separate
  request to NHTSA vPIC with its source and retrieval time.
- **Live data stream** — supported default PIDs are polled; values, unit, age,
  staleness and sparkline are shown; `NO DATA` / unsupported is never 0.
- **Diagnostic engine** — `core/analysis.mjs`: local rule-based evidence
  triage, attention thresholds (not diagnoses), ranked possible hypotheses,
  missing evidence, next tests and generic repair guidance. Every cause is
  `possible` until a user records a measured value and service limit. Clearing
  a DTC never marks a mechanical fault repaired.
- **Online AI reasoning** — `core/online.mjs` + `server.mjs` `/api/ai/analyze`:
  the default **keyless** mode calls the real Pollinations Classic
  OpenAI-compatible endpoint (`model: openai`) with a compact evidence summary,
  no key and explicit rate-limit/best-effort limits. Keyed OpenAI-compatible
  providers use an API key from Settings or `AI_API_KEY`; missing keys report
  `AI_KEY_MISSING`, timeouts `AI_TIMEOUT`, rate limits `AI_RATE_LIMITED`,
  oversized evidence `AI_PROMPT_TOO_LARGE`. The server validates the provider
  output shape; the browser validates evidence references and forces
  `confirmed` back to false unless a user-recorded test exists. No result is
  invented when a provider fails. The live CI check reached the real keyless
  endpoint but the provider currently returned HTTP 400 for its own invalid
  model alias, so live AI is recorded as BLOCKED; see
  [`../REAL_AI_VALIDATION.md`](../REAL_AI_VALIDATION.md).
- **Online technical knowledge retrieval** — `server.mjs`
  `/api/knowledge/search`: real calls to NHTSA vPIC (VIN decode), NHTSA recalls,
  Wikipedia search, DuckDuckGo Instant Answer and optional Tavily / Brave when
  their keys are configured. Every returned source carries a title, URL,
  provider and `retrievedAt`; failures are returned as warnings with an empty
  source list, not invented sources.
- **Safe command execution** — `core/obd2.mjs` allows read requests plus Mode
  04 clear only. Clear requires connected adapter, voltage >= 12.0 V, stored or
  pending codes present, explicit user confirmation (type `CLEAR`), records a
  pre-clear snapshot and re-reads afterwards. No actuator, Mode 08, coding or
  programming command is sent. UDS read-only codec (`core/uds.mjs`) is present;
  a UDS probe is optional and not auto-sent.
- **Product UI** — 10 responsive screens: Connect & Overview, Vehicle & ECU
  Identity, Live Sensors, AI Analysis, Root Cause, 3D Component View, Repair
  Guide, OBD Commands, Post-Repair Recheck, Session Report. Dark responsive
  layout with desktop rail and mobile bottom navigation; no inline data; all
  user-facing text uses DOM text nodes.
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

Open `http://localhost:8080/OBD_DIAGNOSTICS_PREP/app/`. On FreeMilk, Run builds
the top-level `Dockerfile` and serves the same server from `dist/`.

Environment for the server:

| Variable | Purpose |
| --- | --- |
| `PORT` | Listen port; default `8080`; server binds `0.0.0.0`. |
| `AI_API_KEY` | Optional OpenAI-compatible key for `/api/ai/analyze`. |
| `AI_BASE_URL` | Optional OpenAI-compatible base URL; default `https://api.openai.com/v1`. |
| `AI_MODEL` | Optional model; default `gpt-4o-mini`. |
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
- `Not supported by this ECU` / `NO DATA` is not zero; stale values are marked.
- `Visual reference only — not a fitment or wiring claim` is always shown in
  the 3D view.
- `Simulator — not a vehicle` is shown for a simulator session; it is never
  counted as hardware validation.
- `Clearing a DTC is not a repair`; permanent codes may remain; a recheck does
  not by itself mark a repair.
- Online sources show provider, URL and retrieval time; failures say so.
- Online AI shows provider, model, time and limitations; key missing is
  explicit; AI cannot self-confirm a cause.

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
the network; it is not a vehicle or adapter test and it prints `LIVE AI SKIPPED`
when `AI_API_KEY` is absent.

`validate_app.py` checks architecture wiring and generic reference files.
`tests/obd_product/` covers protocol decoding, transports, session lifecycle,
consent/clear/recheck and server endpoint behaviour with deterministic stubs;
`tests/test_diagnostics_app.py` checks the source wiring. Server tests use a
mock upstream and are not live provider tests. Real hardware validation needs
a real OBD adapter and vehicle; see
[`../validation/REAL_HARDWARE_TEST_RUNBOOK.md`](../validation/REAL_HARDWARE_TEST_RUNBOOK.md).

## Real-hardware state

No real OBD adapter or vehicle was available in this build environment. The
product was validated with automated tests and the labelled simulator, not a
real hardware read. A real-hardware test must be performed on a device with a
real adapter before hardware validation can be marked complete. Do not replace
that test with a simulator run.
