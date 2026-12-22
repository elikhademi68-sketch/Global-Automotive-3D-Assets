# Phase 3 Test Report

> **Mobile PWA mission update (2026-12-22):** later tests added 12 Node tests
> (47 PASS / 0 FAIL total) and 1 Python test (12 PASS / 0 FAIL total); latest
> implementation `c19d7b4`, CI run `51101772688`, job `157798539297`, all
> steps PASS. See [MOBILE_PWA_TEST_REPORT.md](MOBILE_PWA_TEST_REPORT.md). The
> 35 Node / 11 Python results below are the Phase 3 snapshot and remain
> historical evidence.

Starting commit: `2170d03fe3881c5f014f8dc4de23fce56b59bc77`.
Phase 3 implementation commits: `79da8cb`, `6c3ebf7`, `7cc589d`.
Merge / browser-verified commit: `b738b84`.
CI workflow: `OBD diagnostics Phase 2 validation`
(`.github/workflows/obd_diagnostics_prep.yml`).

**Software test verdict: PASS.** All automated software checks pass and the
browser UI check passes. Live hardware and a live AI result remain **BLOCKED**
(see below); no simulator, mock or simulator-labelled AI output is promoted to a
real-device or live-provider PASS.

## Classification used in this report

| Label | Meaning |
| --- | --- |
| **PASS** | A real check executed and succeeded (automated test, build, public retrieval or browser check). |
| **FAIL** | A real check executed and failed; kept below as history, then fixed and re-run. |
| **BLOCKED** | The check is required but an external dependency is missing (adapter, vehicle, provider key/allowance). |
| **NOT RUN** | Not executed in this environment. |
| **MOCK PASS** | Deterministic mock/stub test passed; it is not a live-provider result. |
| **SIMULATED PASS** | A labelled simulator passed; it is not hardware validation. |

## CI runs and exact results

| Run / job | Commit | Result |
| --- | --- | --- |
| [run 51051099537 / job 157623130829](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829) | `b738b84` | **PASS** — final `validate` job completed `success`; every step (`app_architecture`, Python tests, Node tests, syntax, live retrieval/VIN, build, generated-report commit) succeeded. |
| [run 51049191819 / job 157616671480](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51049191819/job/157616671480) | `6c3ebf7` | **PASS** — Node **35 PASS / 0 FAIL**, Python **11 PASS**, live VIN/retrieval PASS, live AI **BLOCKED** (reported, step still succeeds), build 54.9 MB. |
| [run 51048174303 / job 157613230169](https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51048174303/job/157613230169) | `79da8cb` | **FAIL** — first Phase 3 run: Node suite had **35 tests, 33 pass, 2 fail** (details below). Fixed by `6c3ebf7`. |

The workflow name still says "Phase 2" because it is the same dedicated
workstream workflow; the job now validates the Phase 3 product tests.

## Exact commands executed in CI

```bash
# Product architecture / data / no fixed vehicle database
python OBD_DIAGNOSTICS_PREP/tools/validate_app.py

# Product Python source-wiring tests
python -m unittest tests.test_diagnostics_app

# Product Node tests: protocol, transports, session, server, hardware evidence
node --test tests/obd_product/*.test.mjs

# JavaScript module syntax (every app .mjs)
for f in $(find OBD_DIAGNOSTICS_PREP/app -name '*.mjs' -type f); do
  node --check "$f"
done

# Real public VIN decode, online retrieval and keyless AI attempt
node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs

# Slim published site build and 100 MB limit
node scripts/build-site.js
```

The CI log records the Node tests, Python tests, live retrieval and build in the
job output; the step results above are from the Actions job API.

## Test results by suite

| Suite / check | Status | Evidence |
| --- | --- | --- |
| `tests/obd_product/protocol.test.mjs` (8 tests) | **PASS** | PID formulas/units, PID bitmaps, ELM327 text parsing (data/NO DATA/error/protocol), multi-frame Mode 09/CAN reassembly and `7E8`/`7E9` multiple ECU headers, ISO-TP/UDS 0x22/0x19 codecs, simulator end-to-end, ECU timeout (`TIMEOUT`, 20 ms) and malformed/partial/unsupported parsing, Mode 04 clear guard. |
| `tests/obd_product/transports.test.mjs` (6 tests) | **PASS (MOCK PASS for browser APIs)** | Discovery, Web Serial mock connect/write/prompt/disconnect and absent-API error, Web Bluetooth absent-API and missing-bridge errors, WebSocket mixed-content rejection, labelled simulator. |
| `tests/obd_product/session.test.mjs` (8 tests) | **PASS (SIMULATED PASS where the simulator is the transport)** | Session reads identity/DTC/freeze/live from the labelled simulator; disconnect clears ephemeral data; consent-only save; online AI failure is explicit and local triage kept; `confirmed=true` requires a recorded test; guarded Mode 04 clear; bounded live polling/abrupt-loss cleanup; **reconnect after abrupt loss and no reconnect after an explicit user disconnect**; on-request VIN decode/retrieval. |
| `tests/obd_product/server.test.mjs` (10 tests) | **PASS (MOCK PASS for mock upstream)** | Health without key echo; static/security headers/traversal; NHTSA vPIC VIN validation; online knowledge retrieval metadata/failure honesty; server keyed AI non-echo/shape; invalid JSON/upstream HTTP/body limits; keyless Pollinations endpoint contract; keyless provider rate-limit/failover and keyed timeout; knowledge classification/validation/ranking/potential conflict; `AI_API_KEY` health; plus the Phase 3 file paths. |
| `tests/obd_product/hardware_evidence.test.mjs` (3 tests) | **PASS** | Rejects simulator evidence, lists missing real checks, accepts a complete real-transport fixture (test fixture only, not vehicle proof). |
| **Node total** | **35 PASS / 0 FAIL** | Confirmed in CI run 51049191819 (job 157616671480) and by the passing final job 157623130829 on `b738b84`. |
| `tests/test_diagnostics_app.py` | **11 PASS / 0 FAIL** | CI Python test step in both passing runs; source wiring and required modules. |
| `validate_app.py` | **PASS** | Architecture, data bindings, 10 screens, evidence labels, no fixed vehicle DB, no literal key, Dockerfile. |
| `node --check` on app `.mjs` | **PASS** | CI syntax step on every app module. |
| Build (`node scripts/build-site.js`) | **PASS** | 54.9 MB, under the 100 MB limit; 6 pages, 13 app module/style assets, 1,215 JSON files. |
| Browser UI check | **PASS (UI only)** | Manual in the FreeMilk browser against raw.githack at `b738b84`; not part of GitHub Actions. Details below. |
| Real adapter/vehicle test | **BLOCKED** | No physical adapter or vehicle in this environment; not performed. |
| Live keyed AI call | **BLOCKED / NOT RUN** | No provider key available. |
| Live keyless AI result | **BLOCKED** | Real providers reached; provider-side failure/quota (details in `REAL_AI_VALIDATION.md`). |

## First-run failures and fixes (kept for history)

The first Phase 3 CI run (`79da8cb`, run 51048174303, job 157613230169) ran the
Node suite with 35 tests: **33 pass, 2 fail**.

1. `tests/obd_product/protocol.test.mjs:157` — expected the parsed partial
   payload to have **4** bytes, but the real response `41 0C 0D` contains service
   + PID + **one** data byte, so the actual length is **3**. The test was
   corrected to expect 3 bytes and to assert that decoding the incomplete RPM
   payload returns `value: null` instead of inventing a value.
2. `tests/obd_product/server.test.mjs:314` — expected the conflict unit
   `'°C'`, but the conflict map key had been lowercased, giving `'°c'`. The
   implementation now uses the display unit from the first item (`items[0].unit`),
   so a potential conflict reports `'°C'` while still comparing values by a
   case-normalized key.

After those fixes, run 51049191819 (job 157616671480, commit `6c3ebf7`) passed
**35/35 Node tests, 0 failures** and every other `validate` step. The later CSS
fix (`7cc589d`) did not change any test or module behaviour; the final job
157623130829 on `b738b84` passed all steps again.

## Live external checks (exact CI output)

From job 157616671480 (run 51049191819), which also ran in the same form on the
final job:

```
LIVE VIN DECODE OK: HONDA Accord 2003 from
https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/1HGCM82633A004352?format=json
retrieved 2026-12-22T11:46:28.714Z
LIVE ONLINE RETRIEVAL OK: 2 sources; providers: tavily=skipped, brave=skipped,
duckduckgo=ok, nhtsa-vpic=ok, wikipedia=ok, nhtsa-recalls=ok
LIVE AI RATE-LIMITED (real provider response), waiting 60 s once...
LIVE AI BLOCKED: ... "AI_RATE_LIMITED" ... "provider":"llm7",
"model":"gpt-oss:20b","status":429,"retryAfterSeconds":3600 ...
"quota_exceeded" ...
LIVE AI STATUS: BLOCKED (not claimed as a successful online AI response; no AI
result is fabricated).
```

- **Online VIN decode: PASS** — real NHTSA vPIC response for the sample VIN.
- **Online knowledge retrieval: PASS** — 2 real sources with URLs and retrieval
  timestamps; provider status list recorded.
- **Keyless AI: BLOCKED** — Pollinations Classic returned its own HTTP 400 for an
  invalid model alias; LLM7 returned HTTP 429 `quota_exceeded` with retry in
  3600 s. The validation script now records `LIVE AI BLOCKED` instead of claiming
  success.
- **Keyed AI: NOT RUN** — no provider key was present.

The direct probe before CI also saw HTTP 402 `FREE_LIMIT` from Pollinations when
requests were less than 45 s apart; that is the provider's documented
rate-limit behaviour, not a diagnostic result.

## Browser validation (manual, `b738b84`)

Verified with the FreeMilk in-app browser on the published static preview
(`raw.githack.com/.../b738b84/OBD_DIAGNOSTICS_PREP/app/index.html`). This is a
manual browser check in this chat, not a GitHub Actions browser test.

- **Desktop 1280×800: PASS (UI)** — `scrollWidth - innerWidth = 0`; top bar
  `x = 252`, `width = 1028`, `right = 1280`; the Settings button is visible;
  the right-hand cards and top bar are no longer clipped.
- **Phone 440×956: PASS (UI)** — horizontal overflow `0`; the `.rail` sidebar is
  `display: none`; 6 mobile-nav buttons are present; the Settings button is
  visible; the AI Analysis screen rendered without clipping.
- **Screenshots**:
  - `/scratchpad/screenshots/phase-3-obd-diagnostics-desktop-home-after-overflow-fix.jpg`
  - `/scratchpad/screenshots/phase-3-obd-diagnostics-phone-ai-screen-after-overflow-fix.jpg`
  - Before the CSS fix: `/scratchpad/screenshots/phase-3-obd-diagnostics-desktop-home.jpg`
- Before `7cc589d`, raw.githack at earlier commits showed clipped right-hand
  cards/top bar on desktop; the CSS fix (`html/body/.app` width/overflow,
  `.main-wrap`/`.topbar`/`.title` wrapping and `min-width:0`, and `.grid > *` /
  `.card` / `.kv` wrapping) removed it. No UI redesign was made.

No script errors were reported in those checks. The browser was not able to
expose Web Serial or Web Bluetooth in that build browser, so those transports
showed their explicit "not supported here" state; this is a browser result, not a
hardware test.

## Explicit mock / simulator / live separation

- The mock Web Serial/Bluetooth/WebSocket provider and Node mock-upstream server
  tests are **MOCK PASS** / unit-level pass; they are not live-provider or
  hardware results.
- The deterministic simulator session is **SIMULATED PASS**; it is labelled
  `Simulator — not a vehicle` and is never counted as hardware validation.
- The real NHTSA vPIC VIN decode and real public retrieval are **LIVE PASS**.
- The live AI diagnostic result is **BLOCKED**, not PASS.
- Real ELM327/vehicle/ECU/UDS hardware is **BLOCKED**, not PASS.

## Remaining work

1. Connect a real OBD-II adapter and vehicle, run
   `validation/REAL_HARDWARE_TEST_RUNBOOK.md`, and record/validate a real
   `hardware_validation_evidence.json` (see `REAL_HARDWARE_VALIDATION.md`).
2. Make a real keyed AI call with a provider key, or re-run the keyless check
   when a free provider is available; record the real provider/model/response and
   update `REAL_AI_VALIDATION.md`.
3. Run a live UDS probe only on a vehicle/ECU that supports it, with explicit
   confirmation (see `ADVANCED_DIAGNOSTICS_VALIDATION.md`).
