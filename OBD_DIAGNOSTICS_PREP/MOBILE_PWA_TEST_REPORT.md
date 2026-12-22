# Mobile PWA Test Report

> **Phase 4 update (2026-12-22, version 4.0.0):** CI job `158028912702` (run
> `51167619465`) passed **55 Node tests / 0 fail**, **12 Python tests**,
> validators, live public VIN decode/retrieval and a **94.7 MB** build (1256
> JSON files, 28 app assets); Docker job `158028912451` passed the container
> health check (`4.0.0`). Browser checks at `b1fd3aef` on raw.githack passed
> phone 440×956 and desktop 1280×800 (overflow 0, 8 mobile-nav destinations,
> Settings with 7 provider options and a memory-only token field, no visible
> errors). Live keyed AI, a public same-origin backend, physical Android/
> iPhone and physical ELM327 remain **BLOCKED**. See
> [PHASE_4_FINAL_ACCEPTANCE_REPORT.md](PHASE_4_FINAL_ACCEPTANCE_REPORT.md)
> and [PHASE_4_MOBILE_VALIDATION_REPORT.md](PHASE_4_MOBILE_VALIDATION_REPORT.md).
> The 47-test mobile PWA snapshot below remains historical evidence.

Mission date: 2026-12-22.
Verified app implementation commit: `c19d7b4aeabdcf0b07e86e0db62e68a81359f4e5`.
Final tool/docs commit on which the exact CI log below was captured:
`3d232ed` (the app code is identical to `c19d7b4`; the tool retries transient
public-provider 503s).
Exact CI run `51110700650`, job `157829939856` (workflow
`OBD diagnostics Phase 2 validation`), conclusion **success**:
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51110700650/job/157829939856
Earlier implementation CI run `51101772688`, job `157798539297` on `c19d7b4`:
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51101772688/job/157798539297
Earlier PWA implementation job: `157764958989` in run `51092219358` on
`0ade03a` (PASS).

## Classification used

**PASS** = a real check executed and succeeded (automated test, build, public
retrieval or browser check). **FAIL** = a real check executed and failed.
**BLOCKED** = required external device/account/provider unavailable.
**UNSUPPORTED** = the current browser/device has no such API (not PASS).
**MOCK PASS** / **SIMULATED PASS** = mock or simulator results; never promoted
to live-device/hardware validation. **NOT RUN** = not executed.

## Exact commands (CI workflow)

```bash
python OBD_DIAGNOSTICS_PREP/tools/validate_app.py
python -m unittest tests.test_diagnostics_app
node --test tests/obd_product/*.test.mjs
# for each OBD_DIAGNOSTICS_PREP/app/**/*.mjs:
node --check "$f"
node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs
node OBD_DIAGNOSTICS_PREP/tools/build_pwa_icons.mjs
node scripts/build-site.js
```

The final job `157829939856` completed every step `success`. Exact excerpts
from that successful CI log:

```
1..47
# tests 47
# pass 47
# fail 0
# cancelled 0
# skipped 0
# todo 0
LIVE VIN DECODE OK: HONDA Accord 2003 from
https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/1HGCM82633A004352?format=json
retrieved 2026-12-22T16:33:14.422Z
LIVE ONLINE RETRIEVAL OK: 2 sources; providers: tavily=skipped, brave=skipped,
duckduckgo=ok, wikipedia=ok, nhtsa-vpic=ok, nhtsa-recalls=ok
LIVE AI RATE-LIMITED (real provider response), waiting 60 s once...
LIVE AI BLOCKED: ... "AI_RATE_LIMITED" ... "provider":"llm7",
"model":"gpt-oss:20b","status":429,"retryAfterSeconds":3600 ...
"quota_exceeded" ...
LIVE AI STATUS: BLOCKED (not claimed as a successful online AI response; no AI
result is fabricated).
LIVE PROVIDER HEALTH CHECK: pollinations-classic=error HTTP 400,
llm7=rate_limited HTTP 429 | knowledge: nhtsa-vpic=ok, nhtsa-recalls=ok,
wikipedia=ok, duckduckgo=ok, tavily=not_configured, brave=not_configured
LIVE PROVIDER HEALTH STATUS: real tiny provider requests were sent; a
rate-limited/blocked provider is reported as such and is not claimed as a
successful AI analysis.
Wrote icon-192.png (192×192, 4850 bytes)
Wrote icon-512.png (512×512, 15791 bytes)
Wrote icon-maskable-512.png (512×512, 14866 bytes)
Wrote apple-touch-icon.png (180×180, 4015 bytes)
Wrote favicon-32.png (32×32, 926 bytes)
Built dist/: 6 page files, 26 app module/style assets, 1238 JSON files, 67.8 MB
Under the 100 MB published-site limit.
```

The job API also confirms every step 1–18 succeeded on this run (the "Fail when
a validation step failed" step is skipped as expected). The provider-health
probe records Pollinations Classic HTTP 400 (real provider-side error; a direct
browser POST returned HTTP 403 `Missing Turnstile token`) and LLM7 HTTP 429
`quota_exceeded`; neither is a successful AI diagnosis. The workflow's
generated-report commit step added the generated PWA PNG icons; those icons are
present in the repository.
The site-build-check workflow also passed on `0ade03a` (job `157764958217`,
build 1m16s) after the icon generator/build change.

## Automated test totals

| Suite/check | Status | Result |
| --- | --- | --- |
| Node product tests (`tests/obd_product/*.test.mjs`) | **PASS** | **47 PASS / 0 FAIL** in the product-tests CI step on `c19d7b4` and `0ade03a`. Existing 35 tests preserved; +6 `pwa.test.mjs`, +5 `server_pwa.test.mjs`, +1 `session.test.mjs` reconnect test. |
| Python product tests (`tests.test_diagnostics_app`) | **PASS** | **12 PASS / 0 FAIL** in CI (11 existing + new PWA/mobile-navigation/preferences/CORS/WebSocket test). |
| Architecture validator (`validate_app.py`) | **PASS** | CI step success; now also checks 14 screens, mobile-nav 8 labels, manifest fields/icons, service worker markers, preferences without a stored key. |
| JS module syntax (`node --check` on app `*.mjs`) | **PASS** | CI step success on all app modules; `sw.js`, `theme-init.js`, `vendor/qrcode.js` also parse (classic scripts; vendor is a vendored MIT file). |
| Slim published site build | **PASS** | Exact CI output: `Built dist/: 6 page files, 26 app module/style assets, 1238 JSON files, 67.8 MB`; `Under the 100 MB published-site limit.` |
| Live public VIN decode and online retrieval (CI) | **PASS** | Exact successful job `157829939856`: `LIVE VIN DECODE OK: HONDA Accord 2003` from NHTSA vPIC retrieved `2026-12-22T16:33:14.422Z`; `LIVE ONLINE RETRIEVAL OK: 2 sources` (NHTSA vPIC + NHTSA recalls; DuckDuckGo/Wikipedia/NHTSA providers answered; Tavily/Brave skipped without keys). Real provider 503s are retried a few times and reported BLOCKED if still unavailable. |
| Live keyless AI result | **BLOCKED** | Exact successful CI output: `LIVE AI RATE-LIMITED (real provider response), waiting 60 s once...`; `LIVE AI BLOCKED` with LLM7 HTTP 429 `quota_exceeded`, `retryAfterSeconds:3600`; `LIVE AI STATUS: BLOCKED`. Provider health: `pollinations-classic=error HTTP 400, llm7=rate_limited HTTP 429`. Direct probe: Pollinations `HTTP 403 {"error":"Missing Turnstile token"}`. No AI result fabricated. |
| Real Android Chrome/device install | **BLOCKED** | No physical Android device/Chrome. |
| Real iPhone Safari/Home Screen install | **BLOCKED** | No physical iPhone Safari; only the in-app iOS WebKit WebView was available. |
| Real ELM327/vehicle | **BLOCKED** | No physical adapter/vehicle. Simulator browser run is **SIMULATED PASS** only. |
| PWA install on this preview browser | **UNSUPPORTED** | The in-app WebView reports `navigator.serviceWorker` unsupported; Service Worker status is `UNSUPPORTED`, not PASS. Manifest/icons PASS via HTTPS fetch. |

## New automated coverage

- `pwa.test.mjs` (6 tests): preference normalization/clamping/persistence and
  no stored API key; theme resolution/apply/system; iPhone Safari capability
  rows with honest unsupported APIs and no direct-BLE claim; Android Chrome
  available rows and `wss://` URL building; WebSocket helper unsupported/success/
  failure paths; service-worker registration unsupported/HTTPS-required states.
- `server_pwa.test.mjs` (5 tests): same-origin/default CORS, opt-in allowlist
  and wildcard, OPTIONS preflight and no credentials; health PWA/WebSocket/CORS
  configuration and manifest MIME type; real `/ws/health` WebSocket health frame
  and ping/pong; provider health blocked/rate-limited reporting with real tiny
  requests to fixed provider endpoints; provider health success path.
- `session.test.mjs` (+1 test): automatic reconnect after unexpected loss and no
  automatic reconnect after explicit user disconnect.

## Browser validation (manual, not CI)

Browser: FreeMilk in-app browser on iOS WebKit WebView, raw.githack at
`c19d7b4` (phone 440×956 CSS px, @3x; desktop 1280×800). It is a browser test,
not a physical-device install test.

- **Dashboard (phone, light)**: rendered; no literal `null`; primary
  `Connect Vehicle` button computed style has blue gradient and white text
  (`linear-gradient(135deg, rgb(11,116,201), rgb(43,143,224))`, color
  `rgb(255,255,255)`); horizontal overflow `0`; Mobile navigation shows exactly
  8 required destinations (Dashboard, Connect Vehicle, Live Diagnostics, AI
  Diagnosis, Fault Codes, Vehicle Information, Reports, Settings) in a 4×2 grid.
- **Theme**: light mode applied via `data-theme="light"`, `color-scheme: light`;
  persisted localStorage preferences contain `theme:"light"` and no `apiKey`
  field; dark mode was also used in earlier checks. Light primary button was
  fixed at `c19d7b4` (previous white-on-white issue).
- **Connect Vehicle**: device/browser info, 4 compatibility rows, automatic
  reconnect card, transport cards and all 8 mobile-nav labels rendered.
  Web Serial/Web Bluetooth were marked UNSUPPORTED in this WebView; WebSocket
  available; simulator labelled `Simulator — not a vehicle`.
- **Settings**: theme select, reconnect attempts/delay, API base, AI provider/
  model/base/key fields, install/update/cache buttons, saved sessions, reset
  preferences rendered. The AI key field was empty and no key was stored.
- **Testing Dashboard**: device/browser (iOS/iPadOS, iOS WebKit WebView,
  HTTPS, 440×956@3x, touch, language/platform), API capabilities (Web Serial/
  Bluetooth/Service Worker UNSUPPORTED; WebSocket available), PWA/HTTPS/QR card,
  backend/WebSocket card, AI/knowledge provider cards, adapter/last ECU card,
  self-check results. QR SVG was drawn (width 212, 1 path, from vendored
  `qrcode-generator`); the QR encodes the current raw.githack URL exactly.
- **Self-check over static preview**: HTTPS PASS; PWA manifest and icons PASS
  (4 icon requests returned OK); Service Worker UNSUPPORTED (WebView API);
  Backend health FAIL (HTTP 404 — static preview); WebSocket health FAIL
  (static preview has no product server); AI provider health BLOCKED and Online
  knowledge source health BLOCKED (no backend, no provider call made); Adapter
  connection NOT RUN; Last ECU communication NOT RUN. Nothing is shown as PASS
  when it was not executed.
- **Simulator browser session (SIMULATED PASS)**: Connect Vehicle → Start
  simulator connected: 26 supported PIDs, VIN `S1MULAT0R00000017`, stored P0300,
  live polling; transport label `Simulator (not a vehicle)`. Not hardware
  validation.
- **Reconnect browser check (simulated transport)**: injecting the transport's
  unexpected disconnect left status `disconnected`, vehicle/live cleared,
  `lastDisconnect.canReconnect=true`, `autoReconnect.status="waiting"`; the
  automatic reconnect succeeded on attempt 1 (`lastReconnect.status="ok"`,
  fresh ECU read, VIN/PIDs/live restored, `autoReconnect.status="reconnected"`).
  An explicit user disconnect set `canReconnect=false`, `autoReconnect="idle"`,
  and after a further wait the session stayed disconnected.
- **Desktop 1280×800**: horizontal overflow `0`; rail visible; mobile nav
  `display:none`; light theme; no clipping. Browser found an extra desktop
  `Menu` button (the rail is also visible); it is redundant but not a clipping
  bug and was not treated as a failed criterion.

## Honest limits of this report

- Browser checks are browser/viewport/WebView checks, not physical device tests.
- Service Worker registration and Home Screen install were not verified in Chrome
  or Safari; the in-app WebView reports Service Worker unsupported.
- Backend/provider/WebSocket checks in the browser hit raw.githack (HTTP 404);
  the product-server tests and CI provider-health/live-retrieval steps are the
  backend evidence. A public deployed backend URL was not available in this
  environment.
- Live AI is BLOCKED for provider-side reasons; no AI diagnosis is claimed.
- No real ELM327/vehicle/ECU data exists; the simulator is labelled throughout.
