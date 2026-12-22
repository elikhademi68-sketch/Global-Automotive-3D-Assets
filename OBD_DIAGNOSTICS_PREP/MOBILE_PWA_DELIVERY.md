# Mobile PWA Delivery — OBD-II AI Diagnostics

> **Phase 4 update (2026-12-22, version 4.0.0):** Phase 4 adds keyed
> providers (OpenAI, Google Gemini, Anthropic, Groq, OpenRouter, custom), a
> memory-only product server API access token field, evidence diagnostics and
> the expanded 3,768-record KB. CI job `158028912702` passed Node **55 PASS /
> 0 FAIL**, Python **12 PASS**, validators, live VIN/retrieval and a 94.7 MB
> build. Browser checks at `b1fd3aef` passed on raw.githack phone 440×956 and
> desktop 1280×800 (overflow 0, 8 mobile-nav destinations, 7 provider
> options, no visible errors). Physical Android/iPhone install, a public
> same-origin backend and a live keyed AI result remain **BLOCKED**. See
> [PHASE_4_FINAL_ACCEPTANCE_REPORT.md](PHASE_4_FINAL_ACCEPTANCE_REPORT.md),
> [PHASE_4_MOBILE_VALIDATION_REPORT.md](PHASE_4_MOBILE_VALIDATION_REPORT.md)
> and [PHASE_4_DEPLOYMENT_REPORT.md](PHASE_4_DEPLOYMENT_REPORT.md). The
> mobile delivery details below remain historical.

Mission date: 2026-12-22.
Previous delivery-report commit at the start of this mission:
`becbd39ec79090f05bc7e6278adafa7b9cefb8f6`.
The branch received concurrent commits while this work ran; the parent of the
first mobile PWA implementation commit (`0ade03a`) is `a70d18d`.
Implementation commits: `0ade03a`, `065be98`, `ebcf6a6`, `c19d7b4`.
Final green CI on `c19d7b4` (run `51101772688`, job `157798539297`):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51101772688/job/157798539297
Final delivery-report commit: the commit that adds this document; its full
hash is in the final response.

## Final status (do not overstate)

| Area | Status | Evidence / boundary |
| --- | --- | --- |
| Implementation | **IMPLEMENTATION COMPLETE** | Mobile-first PWA implemented in `OBD_DIAGNOSTICS_PREP/app/`, CI-green at `c19d7b4`; 10 original diagnostic screens preserved + Dashboard, Connect Vehicle, Settings, Diagnostic Testing Dashboard. |
| Web deployment | **PARTIAL / BLOCKED for the same-origin product backend** | Public HTTPS app-shell URL is live at raw.githack (see below), and the browser loads it. raw.githack has no `/api`; the Node backend is not published there. The repo has a top-level `Dockerfile` ready for FreeMilk **Publish** (Project Details) or any Docker host; I could not press Publish or deploy to a host account from this chat. |
| PWA installability | **MATERIALS PASS, DEVICE INSTALL BLOCKED** | Manifest and all four icon requests passed the in-app self-check over HTTPS. Service Worker is **UNSUPPORTED** in the current iOS WebKit/FreeMilk WebView, so it did not register in that browser. A real Chrome/Safari Home Screen install and Service Worker registration were not performed on a physical Android/iPhone. |
| Android validation | **BLOCKED** | No physical Android device/Android Chrome was available. The app detects Web Serial/Web Bluetooth when the browser exposes them; no Android-only interactive test or Home Screen install was run. |
| iPhone validation | **BLOCKED** | The phone viewport browser check ran in an iOS WebKit WebView, not Safari; no Safari Home Screen install or real iPhone adapter connection was tested. Direct Web Bluetooth/Web Serial is not claimed in Safari. |
| Real AI validation | **BLOCKED** | Real free providers were contacted (CI and direct probe). CI provider health on `3d232ed` (run `51110700650`, job `157829939856`): `pollinations-classic=error HTTP 400`, `llm7=rate_limited HTTP 429`; live AI call: `LIVE AI RATE-LIMITED`, then `LIVE AI BLOCKED` (LLM7 `quota_exceeded`, retry 3600 s). Direct browser probe: Pollinations HTTP 403 `Missing Turnstile token`. No keyed provider key is available. No live AI JSON result is claimed; mocks are labelled. |
| Online knowledge retrieval | **PASS in the product server/CI; BLOCKED in the static preview** | The Node product server tests and CI's live retrieval step passed. In the raw.githack static preview `/api/knowledge/search` returns HTTP 404, so browser retrieval needs the deployed backend or a configured API base. |
| Real hardware validation | **BLOCKED** | No physical ELM327/vehicle was available. Browser simulator session was **SIMULATED PASS** only: 26 PIDs, stored P0300, live polling, automatic reconnect after a simulated loss (attempt 1) and no reconnect after explicit disconnect. It is labelled `Simulator — not a vehicle` and is not hardware validation. |
| Overall mission | **INCOMPLETE / BLOCKED** | Software is complete and CI-green; the public backend, physical Android/iPhone install checks, real adapter/vehicle test and a real live-AI result are still missing. |

## Public HTTPS URL and QR code

Verified public HTTPS app-shell URL at `c19d7b4` (phone and desktop browser
checks):
https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/c19d7b4/OBD_DIAGNOSTICS_PREP/app/index.html

The final commit's equivalent URL is
`https://raw.githack.com/elikhademi68-sketch/Global-Automotive-3D-Assets/<final-commit>/OBD_DIAGNOSTICS_PREP/app/index.html`
and is given in the final response with a QR PNG.

**Important boundary:** that URL serves the static PWA shell. Its Testing
Dashboard self-check reports backend health `unreachable` (HTTP 404), WebSocket
not connected, and AI/knowledge provider health `BLOCKED` because a static
preview has no product server. The cached/offline shell and labelled simulator
work there; live ECU data, online AI and online retrieval need the backend.

The app also draws a QR code for its **current** page URL in
Testing Dashboard (and the in-app SVG was verified: width 212, 1 module path).
Once the app is opened at a published same-origin URL (for example after
FreeMilk **Publish**), that QR encodes the actual published URL without a build
step. The QR is not a claim that the backend is reachable; the dashboard shows
the backend status next to it.

## What is implemented

- **Installable PWA** — `app/manifest.webmanifest` (name, short_name, standalone
  `start_url`/`scope`, 192/512 PNGs, maskable 512, SVG, shortcuts),
  `apple-touch-icon.png` (180), `favicon-32.png`, SVG favicon; generated by
  `tools/build_pwa_icons.mjs` (zlib-only PNG writer, no dependency) and committed
  by CI.
- **Service Worker** — `app/sw.js` (`CACHE_VERSION`, app-shell precache, runtime
  JSON network-first cache fallback, navigation network-first with cached shell,
  `SKIP_WAITING` update flow, `CACHE_STATUS`, `/api/` left live-only). It caches
  the interface and generic reference JSON; it never claims offline live ECU
  diagnostics.
- **Online/offline/update UX** — network pill and offline banner; install
  prompt capture (`beforeinstallprompt`/`appinstalled`) with iPhone Share → Add
  to Home Screen instructions; update-found announcement, `Check for app-shell
  update`, `Reload to use the update`; cache-status button.
- **Persistent preferences** — `core/preferences.mjs` stores only interface
  preferences (theme, auto reconnect, attempts/delay, install-hint dismissal, AI
  provider/model/base, API base). The **AI key is never stored**: `normalizePreferences`
  deletes `apiKey`/`aiKey`, and the key remains tab memory only.
- **Themes** — dark/light/system with `data-theme`, `color-scheme`, theme-color
  meta and a pre-paint `theme-init.js` (no inline script; CSP-safe). Theme and
  preferences are saved on this device; light theme was verified in the browser.
- **Mobile-first navigation** — 8 required mobile destinations in a 4×2 bottom
  grid: Dashboard, Connect Vehicle, Live Diagnostics, AI Diagnosis, Fault Codes,
  Vehicle Information, Reports, Settings. Safe-area padding, 44–48 px touch
  targets, no horizontal overflow; the 10 original diagnostic screens remain in
  the desktop rail and drawer.
- **New screens** — Dashboard (session/evidence/offline/install summary),
  Connect Vehicle (browser compatibility screen), Settings (theme, reconnect,
  PWA/update, AI provider, API base, saved sessions, reset), Diagnostic Testing
  Dashboard (device/browser, capabilities, PWA/HTTPS/QR, backend/WebSocket,
  provider health, adapter/last ECU communication, honest test results).
- **Real OBD paths preserved** — Web Serial, Web Bluetooth LE, WebSocket
  ELM327 bridge and labelled simulator; ELM327 init/ATI/ATDPN/voltage, Mode 09
  identity, supported PIDs, live polling, stored/pending/permanent DTCs, freeze
  frames, multiple ECU headers, disconnect detection, automatic reconnect
  (bounded attempts/delay, fresh ECU read, explicit user disconnect clears the
  target), explicit disconnect.
- **Compatibility screen** — live API detection, not assumptions: iPhone Safari
  shows Web Serial/Web Bluetooth unsupported and recommends a `wss://` ELM327
  bridge; Bluefy/BLE alternatives are explained only when the API is present.
- **Backend** — `/api/health`, `/api/health/providers` (real tiny provider and
  public knowledge probes), `/api/vehicle/decode`, `/api/knowledge/search`,
  `/api/ai/analyze`, `/ws/health` (minimal RFC 6455 WebSocket health frames),
  opt-in CORS via `CORS_ORIGINS` (same-origin by default; `*` allowed only when
  configured; no credentials), `X-Request-Id`, structured 5xx error logging with
  no bodies/headers/keys.
- **AI provider behavior** — keyless failover Pollinations Classic
  (`openai-fast`) → LLM7.io (`gpt-oss:20b`) preserved; Turnstile 403 and quota
  429 are classified explicitly; bounded retries/timeouts/rate limits; keyed
  OpenAI-compatible support preserved; using a key in the tab asks first and
  keeps it in memory only.

## Android installation instructions

Real Android validation status: **BLOCKED** (no physical Android device/Chrome in
this environment). The steps to perform and record are:

1. Open the **published HTTPS URL** (same-origin app with backend) in Android
   Chrome. Do not use a `localhost` URL from the phone unless the backend is
   reachable from the phone.
2. Wait for the app to load; open the Chrome menu (⋮) and choose **Install app**
   / **Add to Home screen**, or use **Settings → Install app** if Chrome offers
   the in-app prompt. Confirm **Install**.
3. Open the installed icon: it should open standalone (no address bar). Check
   Settings → PWA install/updates and Testing Dashboard: HTTPS PASS, manifest
   icons PASS, Service Worker PASS, standalone/install state recorded.
4. Connect an adapter using the method Android Chrome actually exposes:
   Web Bluetooth LE (Android Chrome/Edge), Web Serial (Chrome/Edge), Wi-Fi
   ELM327 through a `wss://` bridge, or the clearly labelled simulator.
5. Record the real adapter/vehicle evidence; a Chrome headless/emulated check is
   not a physical Android install result.

## iPhone installation instructions

Real iPhone validation status: **BLOCKED** (no physical iPhone Safari/Home Screen
install in this environment; only an iOS WebKit WebView browser check was run).

1. Open the **published HTTPS URL** in iPhone **Safari** (not an in-app browser;
   the current FreeMilk in-app WebView does not expose Service Worker here).
2. Tap the Share button → **Add to Home Screen** → confirm **Add**. Safari's
   `beforeinstallprompt` does not exist, so the app shows the Share instructions.
3. Open the Home Screen icon. It should run standalone with safe-area layout.
4. OBD connection on iPhone: Safari has **no Web Serial and no Web Bluetooth**.
   Use a Wi-Fi ELM327 adapter behind a **`wss://` WebSocket bridge**; for BLE,
   use Bluefy (when `navigator.bluetooth` is actually exposed) or a BLE-to-`wss://`
   bridge. The app never claims direct BLE compatibility in Safari.
5. Check Settings → server API base if the static app is served separately from
   the backend (must be HTTPS and allowed by `CORS_ORIGINS` on the backend).
6. Record the Safari/Home Screen install and real adapter evidence; the in-app
   WebView check is not an iPhone Safari install result.

## Deployment options

### Same-origin product server (preferred; also enables WSS)

FreeMilk **Publish** in Project Details builds the top-level `Dockerfile` and
serves the app + `/api/*` + `/ws/health` at one public HTTPS URL. The Docker
build generates the PWA PNG icons and the slim `dist/`; the server binds
`0.0.0.0:$PORT` (default 8080).

Manual Docker host:

```bash
docker build -t obd-diagnostics .
docker run --rm -p 8080:8080 \
  -e AI_API_KEY=... \
  -e CORS_ORIGINS=https://your-static-frontend.example \
  -e PORT=8080 obd-diagnostics
```

- Set `AI_API_KEY` (or enter a key in Settings for one tab) for keyed providers;
  keyless mode needs no key.
- Set `CORS_ORIGINS` only when a different origin serves the frontend; the
  same-origin deployment needs none. Do not enable credentials; none are used.
- Forward WebSocket Upgrade/Connection headers at the HTTPS edge so
  `wss://<host>/ws/health` works. The WebSocket is server health only, not an
  OBD adapter bridge.
- Run the real ELM327 bridge separately for an ELM327 WiFi adapter; its URL is
  entered in Connect Vehicle (must be `wss://` on HTTPS).

### Static PWA on raw.githack + separate backend

Open the static app over HTTPS, then **Settings → Product server API base**
enter the deployed HTTPS backend URL. The backend must allow this page origin in
`CORS_ORIGINS` (for example `https://raw.githack.com`). The app reads the API
base from persistent UI preferences and sends WS to
`wss://<backend-host>/ws/health` when the backend is same-origin; for a separate
backend the current test WebSocket helper targets the page origin, so use the
same-origin published URL for the complete WS check. This static bridge is a
workaround, not a claim that raw.githack runs the Node server.

### Environment variables

`PORT`, `HOST`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`, `AI_TIMEOUT_MS`,
`AI_MAX_RETRIES`, `AI_RETRY_DELAY_MS`, `AI_KEYLESS_PROVIDERS`,
`AI_KEYLESS_DISABLE`, `ALLOW_CUSTOM_AI_BASE`, `AI_ALLOWED_HOSTS`,
`TAVILY_API_KEY`, `BRAVE_SEARCH_API_KEY`, `CORS_ORIGINS`.
No API key is ever baked into a file; no vehicle data is stored server-side.

## Remaining blockers to MISSION COMPLETE

1. Publish the top-level Docker server (FreeMilk Publish or a Docker host) and
   confirm the same-origin public HTTPS URL, `/api/health`, `/api/health/providers`,
   `/api/knowledge/search` and `wss://<host>/ws/health` work from external
   mobile networks (the static raw.githack preview has no backend).
2. Install and open the PWA on a physical Android Chrome device; record Service
   Worker registration, standalone mode, offline shell and the APK/Home Screen
   install result.
3. Install and open the PWA on a physical iPhone in **Safari**; record Safari
   (not in-app WebView) Service Worker registration, Share → Add to Home Screen,
   standalone mode and safe areas.
4. Obtain a real live-AI result: a provider key (OpenAI/OpenRouter/Groq) or a
   free provider when its Turnstile/quota is available. Pollinations Classic
   currently returns HTTP 403 `Missing Turnstile token` to server-side keyless
   calls; LLM7 returns HTTP 429 `quota_exceeded` (retry 3600 s). Keyless calls
   from a browser may carry a Turnstile token; the app's current server-side
   keyless path records the blocked state honestly.
5. Connect a real ELM327 adapter and vehicle; follow the real-hardware runbook
   and record actual ECU/PID/DTC/live evidence. The browser simulator session
   (26 PIDs, P0300, live polling, auto reconnect) is **SIMULATED PASS**, not
   hardware validation.
6. Re-run the final CI workflow after any evidence update and link the final job.

## CI and test evidence (verified before this report commit)

- `c19d7b4` — validate job **PASS** (all steps), run `51101772688`, job
  `157798539297`: Node tests 47 PASS / 0 FAIL; Python tests 12 PASS / 0 FAIL;
  validator PASS; JS syntax PASS; live public VIN/retrieval PASS; live keyless AI
  BLOCKED (recorded, not fabricated); slim build PASS under 100 MB.
- `3d232ed` — final tool/docs commit with the exact captured CI log: validate
  job **PASS**, run `51110700650`, job `157829939856`. Exact output: 47 Node
  tests pass / 0 fail; `LIVE VIN DECODE OK: HONDA Accord 2003` retrieved
  `2026-12-22T16:33:14.422Z`; `LIVE ONLINE RETRIEVAL OK: 2 sources` (NHTSA
  vPIC + NHTSA recalls; DuckDuckGo/Wikipedia/NHTSA providers answered;
  Tavily/Brave skipped); `LIVE AI RATE-LIMITED`, then `LIVE AI BLOCKED`
  (LLM7 HTTP 429 `quota_exceeded`, retry 3600 s); `LIVE PROVIDER HEALTH
  CHECK: pollinations-classic=error HTTP 400, llm7=rate_limited HTTP 429 |
  knowledge: nhtsa-vpic=ok, nhtsa-recalls=ok, wikipedia=ok, duckduckgo=ok,
  tavily=not_configured, brave=not_configured`; build `dist/`: 6 page files,
  26 app module/style assets, 1238 JSON files, **67.8 MB** under the 100 MB
  limit.
- `0ade03a` — validate job PASS, run `51092219358`, job `157764958989`.
- Browser checks: phone 440×956 and desktop 1280×800 on raw.githack at
  `c19d7b4`: horizontal overflow 0; 8 mobile-nav buttons and desktop rail; light
  and dark themes; QR SVG drawn; simulator connect (26 PIDs, P0300, live) and
  auto-reconnect after simulated loss; explicit disconnect cleared reconnect.
  The current browser was an iOS WebKit in-app WebView: Service Worker
  `UNSUPPORTED` and backend HTTP 404 are reported as such. These are browser
  checks, not physical Android/iPhone install validation.

See [MOBILE_PWA_TEST_REPORT.md](MOBILE_PWA_TEST_REPORT.md),
[MOBILE_CONNECTIVITY_COMPATIBILITY.md](MOBILE_CONNECTIVITY_COMPATIBILITY.md),
[REAL_AI_VALIDATION.md](REAL_AI_VALIDATION.md),
[REAL_HARDWARE_VALIDATION.md](REAL_HARDWARE_VALIDATION.md) and
[KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
