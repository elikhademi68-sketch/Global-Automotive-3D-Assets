# Real Connectivity Compatibility Report

> **Phase 4 update (2026-12-22, version 4.0.0):** compatibility rows are
> unchanged; Phase 4 adds a memory-only product server API access token and
> keyed AI provider settings. The static preview
> (raw.githack at `b1fd3aef`) still has no `/api` (404); a same-origin
> backend needs the prepared Dockerfile/Render blueprint published. Phone
> 440×956 and desktop 1280×800 shell checks passed; physical Android/iPhone
> and real ELM327/vehicle validation remain **BLOCKED** (no real hardware).
> See [PHASE_4_MOBILE_VALIDATION_REPORT.md](PHASE_4_MOBILE_VALIDATION_REPORT.md)
> and [PHASE_4_DEPLOYMENT_REPORT.md](PHASE_4_DEPLOYMENT_REPORT.md). Rows
> below remain the Phase 3 compatibility evidence.

Date: 2026-12-22.
Implementation commit: `c19d7b4`; delivery report commit is in the final
response. This report records what each browser/transport actually exposes; an
unsupported API is not a PASS.

## Connection methods and real support

| Method | Android Chrome / Edge | iPhone Safari | Current iOS WebView (FreeMilk preview) | Notes |
| --- | --- | --- | --- | --- |
| Web Serial (USB/serial ELM327) | **Available when the browser exposes `navigator.serial.requestPort`** | **Unsupported** (no Web Serial API) | **Unsupported** in this WebView | App detects the API live; `UNSUPPORTED` is displayed, not PASS. Port baud tries 38400/115200/9600/57600. |
| Web Bluetooth LE (BLE ELM327) | **Available when `navigator.bluetooth.requestDevice` exists** | **Unsupported** in Safari | **Unsupported** in this WebView | Safari direct BLE is not claimed. Use Bluefy (when it actually exposes the API) or a BLE-to-`wss://` bridge. Service UUIDs FFE0/FFF0/18F0; 20-byte writes. |
| Wi-Fi ELM327 via WebSocket bridge | **Available with a user-provided `wss://` bridge** | **Available with a user-provided `wss://` bridge** | **Available (WebSocket API present)** | This is an adapter bridge, separate from the app's `/ws/health` server endpoint. On HTTPS pages, `ws://` is rejected as mixed content. |
| Labelled simulator | **Available** | **Available** | **Available** | `Simulator — not a vehicle`; never counted as hardware. |
| Product backend API | **Needs deployed backend** (Node server / Docker) | **Needs deployed backend** | **BLOCKED in raw.githack preview** (HTTP 404) | Same-origin deployment via Docker/FreeMilk Publish; static preview can set an HTTPS API base in Settings if CORS allows its origin. |
| `wss://<host>/ws/health` | **Available when the backend is deployed with HTTPS/WSS** | **Available when the backend is deployed with HTTPS/WSS** | **Not connected in raw.githack preview** | Server health frames only, not an OBD adapter tunnel. Forward Upgrade/Connection headers at the edge. |

## Connection compatibility screen (in-app)

`Connect Vehicle` shows live `detectPlatform`/`detectCapabilities` results for
this browser, including:

- Web Serial: available/unsupported and the browser requirement;
- Web Bluetooth: available/unsupported and the Safari/BLE-bridge guidance;
- Wi-Fi ELM327 WebSocket bridge: available/needs HTTPS and `wss://` guidance;
- labelled simulator;
- device/OS/browser/HTTPS/secure context/standalone/network/screen;
- automatic reconnect state and reconnect controls.

`Diagnostic Testing Dashboard` shows the same capabilities plus backend and
WebSocket status, provider health and self-check results. It reports
`UNSUPPORTED` for absent APIs and `BLOCKED` when the backend is missing.

## iPhone / Safari compatibility

- **No Web Serial** and **no Web Bluetooth** in iPhone Safari. The app never
  claims direct BLE or direct serial compatibility there.
- **Supported path without browser BLE/serial:** a Wi-Fi ELM327 adapter behind a
  `wss://` WebSocket bridge. Enter that bridge URL in Connect Vehicle.
- **BLE alternatives investigated:** Bluefy (an iOS browser that may expose Web
  Bluetooth; the app feature-detects `navigator.bluetooth` and does not assume
  it) or a BLE-to-`wss://` bridge. No BLE bridge is bundled here; it remains
  external user infrastructure.
- **Install/Service Worker:** use Safari itself for Share → Add to Home Screen.
  The current FreeMilk in-app WebView (also iOS WebKit) reported Service Worker
  unsupported, so it is not used as evidence of Safari installation.

## Android compatibility

- Android Chrome/Edge may expose Web Serial and Web Bluetooth; the app enables
  those transport cards only when the browser exposes the corresponding API.
- Wi-Fi ELM327 via `wss://` and the labelled simulator are also available.
- No physical Android Chrome/device was available for this mission; Android
  validation remains **BLOCKED**.

## Adapter layer behavior (software-tested, not hardware-validated)

- ELM327 initialization/AT handling, prompt detection, `ATI`, `ATRV`, `ATDPN`,
  voltage and protocol names; Mode 09 identity; supported PID bitmap; Mode 01
  live polling; Mode 03/07/0A DTCs; Mode 02 freeze frames; multiple ECU
  headers `7E8`/`7E9`; explicit ECU timeout, malformed/partial/unsupported
  responses; guarded Mode 04 clear.
- Unexpected transport loss: Web Serial read-loop end, Web Bluetooth
  `gattserverdisconnected`, WebSocket close and simulator state event all feed
  the session disconnect handler.
- Automatic reconnect: bounded attempts 1–5 and delay 0–5000 ms (default 2 /
  350 ms), fresh connect and fresh ECU read; no stored vehicle profile restore.
  Browser check on the simulator: waiting → reconnected on attempt 1. Explicit
  user disconnect cancels it and clears `canReconnect`; verified in browser and
  Node tests.
- Reconnect is not an adapter test and does not make the simulator real
  hardware. Real ELM327/vehicle/ECU/PID/DTC evidence is **BLOCKED**.

## Backend and transport configuration

- Node server binds `0.0.0.0:$PORT`; routes: `/api/health`,
  `/api/health/providers`, `/api/vehicle/decode`, `/api/knowledge/search`,
  `/api/ai/analyze`; WebSocket `/ws/health`.
- CORS: same-origin by default; cross-origin requires `CORS_ORIGINS` (comma
  list or `*`). No cookies/credentials; `Access-Control-Allow-Headers` includes
  `x-ai-key`; `Vary: Origin`; OPTIONS returns 204 with allow-methods/headers.
  No wildcard credentials.
- HTTPS/WSS: terminate TLS at a reverse proxy and forward WebSocket Upgrade.
  On an `https:` page, use `wss://`; the app rejects `ws://` bridge URLs.
- Keys: AI key from Settings is held in tab JavaScript memory and sent in
  `x-ai-key` to the product server; server `AI_API_KEY` is environment-only.
  Keys are never echoed or stored in reports/saved sessions/preferences.
- Public deployment: the static app-shell preview at raw.githack has no `/api`;
  the Node backend must be published (top-level Dockerfile / FreeMilk Publish or
  any Docker HTTPS host) for `/api` and `/ws/health` to be reachable. Public
  backend deployment remains **BLOCKED** in this environment because no host
  account/Publish action was available.

## Real-device acceptance still required

1. Android Chrome physical device: install the PWA, check Service Worker
   registration, standalone mode and offline shell, then connect a supported
   Web Serial/Web Bluetooth/Wi-Fi bridge adapter and record evidence.
2. iPhone Safari physical device: Share → Add to Home Screen, open standalone,
   check Service Worker registration and safe areas, then connect a Wi-Fi ELM327
   through a `wss://` bridge (or Bluefy/BLE bridge when the API is exposed).
3. A real ELM327 adapter and vehicle: record `ATI`, `ATDPN`, voltage, Mode 09
   identity, supported PIDs, DTCs, freeze frame, live samples, reconnect loss
   and guarded Mode 04 clear. Copy the hardware evidence template and validate
   it before marking hardware validation PASS.
