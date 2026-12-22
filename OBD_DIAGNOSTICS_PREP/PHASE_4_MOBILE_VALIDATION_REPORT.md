# Phase 4 — Mobile Validation Report

Version: **4.0.0**. Evidence date: **2026-12-22**.
Verified app/data commit: `b1fd3aef3c7e8b46f0c75e49ebdfe430c991047a`
(version 4.0.0, 3,768-record KB; validated in CI job `158028912702`).
UI code commit: `0398235` / `879b89d` (the UI changed in `0398235`; no UI
code changed after that).

## Verdict

**Mobile PWA implementation + static-preview browser validation: PASS.
Physical Android/iPhone install and real-device validation: BLOCKED.**
No physical Android or iPhone was available.

## Browser validation executed in this turn (not CI, not physical hardware)

Tool: FreeMilk in-app browser (static mode), raw.githack preview at
`b1fd3aef`:

- Phone 440×956:
  `https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/b1fd3aef/OBD_DIAGNOSTICS_PREP/app/index.html`
  - raw.githack showed its "External Content Notice" interstitial; clicked
    "Open the page".
  - App loaded: title `OBD-II Online AI Diagnostics`; 4 cards on Dashboard;
    horizontal overflow `scrollWidth - innerWidth = 0`; no visible
    `Error`/`Failed`/`not defined` text.
  - Mobile navigation: exactly 8 destinations (`Dashboard`, `Connect Vehicle`,
    `Live Diagnostics`, `AI Diagnosis`, `Fault Codes`, `Vehicle Information`,
    `Reports`, `Settings`).
  - Settings screen opened (`#/settings`): overflow 0; provider `<select>`
    options `keyless, openai, gemini, anthropic, groq, openrouter, custom`;
    "Product server API access token (memory only)" password field present;
    token never persisted; no JS error text.
- Desktop 1280×800:
  same page; title `OBD-II Online AI Diagnostics`; 4 cards; horizontal
  overflow `0`; rail visible (`display: flex`); 8 mobile-nav buttons; Settings
  button visible; no visible error text.
- The browser had no product backend: the static preview's `/api` returns 404
  (as documented in earlier mobile reports); this is a static-preview
  limitation, not a backend failure. The checks above are UI/shell checks only.

Screenshots/saved images: not saved as files in this turn (the browser
returned text/eval results). The previous mobile PWA screenshots remain in
the earlier report history.

## What the Phase 4 mobile UI adds/contains

- Installable PWA (manifest, icons, Service Worker app-shell cache, theme
  init) — existing, still wired; 8-item mobile navigation; themes and
  persistent preferences (never storing an API key).
- Settings now offers keyed providers (OpenAI, Google Gemini, Anthropic, Groq,
  OpenRouter, custom) with provider/model/base fields and a memory-only
  product-server API access token field. The token is sent as `x-obd-token`
  (never persisted, never in reports/saved sessions).
- Online AI settings note explains the product server `API_ACCESS_TOKEN` and
  CORS `CORS_ORIGINS`; static preview can set an HTTPS API base in Settings
  when a separately deployed backend allows the preview origin.
- Provider health list includes keyed provider entries and the Testing
  Dashboard self-check/health buttons call `refreshProviderHealth({ probe:
  'all' })`; status `auth_error` is shown in error styling.
- Real-time screens distinguish live values from stale/unavailable values;
  the poll guard prevents overlapping cycles; abrupt loss clears ephemeral
  identity/live data; reconnect only after unexpected loss (not after
  explicit user disconnect).

## Automated mobile/software validation (CI job `158028912702`, PASS)

- Node suite: **55 pass / 0 fail**, including:
  - PWA prefs/theme/capability rows/WebSocket helper/Service Worker states
    (`pwa.test.mjs`),
  - same-origin/opt-in CORS, manifest MIME, `/ws/health` frame + ping,
    provider-health real probes (`server_pwa.test.mjs`),
  - session simulator, disconnect cleanup, consent save, clear guard, bounded
    live polling, reconnect after abrupt loss, no reconnect after explicit
    disconnect (`session.test.mjs`),
  - Phase 4 API token auth, provider protocol adapters, keyed failover/circuit/
    usage, provider health probing and AI validation shape
    (`phase4.test.mjs`).
- Python suite: **12 pass / 0 fail**; architecture validator PASS; JS syntax
  PASS; build 94.7 MB under 100 MB (`1256` JSON files, `28` app assets).
- Container job `158028912451` (same run family): image built, container
  started, `/api/health` returned 4.0.0, app shell/manifest/service worker
  200, `apiAuthConfigured=false` because no token was set in CI.

## Physical Android/iPhone validation — BLOCKED

No physical Android phone/Chrome, iPhone/Safari, or Home Screen install was
available. Specifically not executed:

- Android Chrome: Web Serial / Web Bluetooth real adapter connection, Service
  Worker registration, Home Screen install, physical-device layout.
- iPhone Safari: Home Screen install, Service Worker registration in Safari,
  `wss://` ELM327 bridge connection, BLE via a BLE-capable browser, real
  adapter/vehicle reads.
- Real device performance of loading the 3,768-record KB (`17,651,798` bytes)
  and the 94.7 MB published site; the static browser check loaded the shell
  with the new UI, but did not exercise a real ECU session or the full KB
  fetch in a phone browser.

## Exact user validation steps for physical devices

1. **Android Chrome**: open the deployed HTTPS URL, wait for "Online",
   Settings → set API base/token if the backend is cross-origin, install via
   Chrome menu → "Add to Home screen"/"Install app", confirm the icon and
   standalone launch. Connect a real ELM327 via Web Serial (USB) or Web
   Bluetooth (BLE); record adapter identity/protocol, read VIN/live/DTCs,
   disconnect and reconnect, and confirm the simulator is labelled as not a
   vehicle.
2. **iPhone Safari**: open the deployed HTTPS URL, Share → "Add to Home
   Screen", launch from the Home Screen. Safari has no Web Serial/Web
   Bluetooth; use a Wi-Fi ELM327 `wss://` bridge (configure in Settings/Connect
   Vehicle) or a BLE-capable browser; confirm `ws://` is rejected on HTTPS.
3. **Both**: verify the Settings token is memory-only (reload clears it),
   saved preferences do not contain `apiKey`, Service Worker status is shown
   honestly, `/api/health` and `/ws/health` work only when the backend is
   actually deployed, and provider-health status reflects real responses.
4. Record device/browser/OS and observed results; do not mark physical
   validation PASS until it actually runs on the device.
