# Mobile PWA Test Report

Mission date: 2026-12-22.
Verified implementation commit: `c19d7b4aeabdcf0b07e86e0db62e68a81359f4e5`.
CI run `51101772688`, job `157798539297` (workflow
`OBD diagnostics Phase 2 validation`):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51101772688/job/157798539297
Earlier PWA implementation job: `157764958989` in run `51092219358` on
`0ade03a` (PASS); initial CSS/browser fix job was `157798539297` on
`c19d7b4`.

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

The final job `157798539297` completed every step `success` (job API checked:
steps 1–18 succeeded; step 19 "Fail when..." was skipped as expected). The
workflow's generated-report commit step added the generated PWA PNG icons to the
branch; those icons are present at `c19d7b4`.
The site-build-check workflow also passed on `0ade03a` (job `157764958217`,
build 1m16s) after the icon generator/build change.

## Automated test totals

| Suite/check | Status | Result |
| --- | --- | --- |
| Node product tests (`tests/obd_product/*.test.mjs`) | **PASS** | **47 PASS / 0 FAIL** in the product-tests CI step on `c19d7b4` and `0ade03a`. Existing 35 tests preserved; +6 `pwa.test.mjs`, +5 `server_pwa.test.mjs`, +1 `session.test.mjs` reconnect test. |
| Python product tests (`tests.test_diagnostics_app`) | **PASS** | **12 PASS / 0 FAIL** in CI (11 existing + new PWA/mobile-navigation/preferences/CORS/WebSocket test). |
| Architecture validator (`validate_app.py`) | **PASS** | CI step success; now also checks 14 screens, mobile-nav 8 labels, manifest fields/icons, service worker markers, preferences without a stored key. |
| JS module syntax (`node --check` on app `*.mjs`) | **PASS** | CI step success on all app modules; `sw.js`, `theme-init.js`, `vendor/qrcode.js` also parse (classic scripts; vendor is a vendored MIT file). |
| Slim published site build | **PASS** | CI step success; build under the 100 MB limit; includes app modules, CSS, manifest, service worker, icons, vendor script and generic reference JSON. |
| Live public VIN decode and online retrieval (CI) | **PASS** | Step `Verify live public online retrieval and VIN decode` completed success in job `157798539297`; provider health step now prints real keyless provider statuses (the exact log is private to the repo admin, so this report cites the job step result and the direct probe output below). |
| Live keyless AI result | **BLOCKED** | No successful live AI JSON result. Direct provider responses: Pollinations Classic `HTTP 403 {"error":"Missing Turnstile token"}`; LLM7 `HTTP 429 {"error":{"message":"Your free token allowance has been reached. Please retry in 3600 seconds...","code":"quota_exceeded","retry_after":3600}}`. No AI result fabricated. |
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
