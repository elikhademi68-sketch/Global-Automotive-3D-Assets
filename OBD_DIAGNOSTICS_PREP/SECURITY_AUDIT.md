# Phase 3 Security Audit

Scope: `OBD_DIAGNOSTICS_PREP/app/` (browser app and Node product server), the
dedicated workflow, and committed OBD files as of Phase 3 implementation
commit `7cc589d` (merged/browser-verified `b738b84`).
No production Garage/Audio code was changed by this workstream.

**Audit verdict: PASS for the reviewed software scope — no critical or high
severity finding found. Low-impact residuals are listed below and none is hidden.**

## Checks

| Security check | Result | Evidence / assessment |
| --- | --- | --- |
| API key exposure in frontend bundle / Git | **PASS** | No real key is committed. Settings stores a user key in tab JavaScript memory only; `x-ai-key` is a request header. `validate_app.py` rejects a literal key-like string in app files; tests use only placeholders (`test-key`, `sk-test-secret-value`). |
| Key in reports / saved history / logs | **PASS** | `session.saveCurrentSession` and `buildReport` contain no token. Node test saves with a key configured and asserts the key is absent from localStorage. The server never echoes the key in its JSON; Node test checks the response text. |
| Server-side credential handling | **PASS** | `AI_API_KEY` is read from `process.env`; a tab key overrides it per request. The key is used only in the upstream `Authorization` header; server does not log request bodies or keys. `AI_KEY_MISSING` is explicit. |
| Base-URL SSRF / credential-in-URL | **PASS** | `configuredAiBase` requires HTTPS, rejects URL username/password and requires a host allowlist (OpenAI/OpenRouter/Groq/Together/DeepSeek/Mistral/Perplexity), unless `ALLOW_CUSTOM_AI_BASE=1`. Node tests cover disallowed host and missing key. |
| Provider failover isolation | **PASS** | Keyless provider failures are recorded per provider and fail over to the next; no AI fallback result is invented. A provider failure cannot overwrite local triage. Retries are bounded (`AI_MAX_RETRIES` 0–2; default 1) and configurable (`AI_TIMEOUT_MS`; default 50 s; `AI_RETRY_DELAY_MS`; default 250 ms, capped 2000 ms). |
| Online knowledge source handling | **PASS** | Returned sources are validated (HTTPS non-local URL, title, provider, parseable retrieval timestamp); invalid sources are marked/warned. Provider failure yields warnings with no invented source. Potential conflicts are reported for verification with source IDs/values and are not auto-resolved. |
| Input validation / injection | **PASS** | VIN regex, year limits, DTC regex, query/body size limits (256 KB), model/base cleaning, JSON parse with 400/413/415/502/504 states. DOM is built with text nodes/createElement, not `innerHTML`. |
| Path traversal / static serving | **PASS** | `serveStatic` decodes, null-byte checks, resolves and requires the path inside the static root; Node test uses `..%2fpackage.json` and expects 403. |
| Security headers / CSP | **PASS** | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, strict CSP with `default-src 'self'`, a named script/style/connect/img allowlist and no `unsafe-eval`. Static test asserts headers/CSP. |
| CORS | **PASS (same-origin design)** | No wildcard CORS or credentialed cross-origin response header; the product page calls its own server. Cross-origin access is not enabled. |
| Rate limiting / request size | **PASS** | In-memory per-IP request limiter for AI/knowledge/decode; tests exercise 429 with `Retry-After`; 270 KB body test returns 413. |
| Sensitive logging | **PASS** | Server logs only a generic failure message if an unexpected error escapes; raw request bodies are not printed. Session command log is in memory only and is not in the saved report. |
| VIN privacy | **PASS** | VIN is read from the ECU, masked in the top bar, shown in the vehicle identity screen and included only in an explicit report or an explicit online decode/AI action. No fixed vehicle profile is loaded. |
| Consent for local history | **PASS** | Save checkbox defaults off. Disconnect clears vehicle identity/live/DTC evidence; a local snapshot is kept only with explicit consent. Node tests cover both paths. |
| Transport security | **PASS** | Keyed AI base must be HTTPS; WebSocket bridge requires `wss://` on an HTTPS page and rejects `ws://` as mixed content; Web Serial/Bluetooth are browser-local APIs. |
| Dependency vulnerabilities | **PASS (no production npm dependencies)** | `package.json` has no dependencies; the Node server uses built-ins only. CI installs only `jsonschema` for Python validation. Docker base is pinned to `node:22-slim`. No package-lock is needed for the no-dependency server. Dependency advisories were not re-scanned by an external scanner; that is a tooling limitation. |

## Low-impact residual risks (not hidden)

1. **Rate-limit key uses the first `X-Forwarded-For` value.** Behind a public
   edge, a client that can supply that header could vary it and get more buckets.
   The server does not store accounts or secrets, so impact is abuse of the
   configured AI quota rather than data disclosure. A trusted-proxy configuration
   or an upstream edge limiter is recommended for a larger deployment.
2. **A tab-entered AI key lives in page JavaScript memory.** It is sent to the
   product server per request and is never persisted by the product, but any script
   running on that page (browser extension or a future third-party CDN script)
   could read it. The CSP allows the documented model-viewer CDN for the 3D screen;
   self-hosting that script would remove that third-party allowance.
3. **The optional server `AI_API_KEY` can be used by requests to the public
   `/api/ai/analyze` endpoint.** The endpoint is read-only in purpose and has a
   per-IP rate limit, but an unauthenticated caller could spend the configured
   key's quota. Do not deploy a high-value secret key without an edge limiter or
   requiring a client key; this is a deployment decision, not a code claim.
4. **`window.__obdApp` is exposed for browser verification.** It exposes the
   current in-memory session/debug object, including the tab AI settings if
   inspected in the console. It is not in the saved report or server response.
5. **CORS is not enabled.** That is intentional same-origin isolation; a future
   separate frontend origin would need an explicit allowlist instead of `*`.
6. **Authentication is not added for the product server.** There are no user
   accounts or server-side vehicle history; online AI/retrieval is request/response
   only. If server-side persistence is added later, it must add consent and
   authentication before storing vehicle data.
7. **GitHub Actions and Docker base supply-chain pinning is tag-level, not digest
   pinning.** The app has no npm production dependencies; the base image and
   actions are pinned to documented major/tag identifiers, not immutable digests.
8. **No independent penetration test or formal threat model was run.** This is a
   code/design audit plus automated tests, not a third-party security
   certification.

## Automated security coverage

- `tests/obd_product/server.test.mjs`: health/static/CSP headers, traversal,
  invalid VIN, provider allowlist, key not echoed, upstream error, body limit,
  rate limit/timeout, environment key.
- `tests/obd_product/session.test.mjs`: saved-session key absence, consent,
  disconnect cleanup and abrupt-loss cleanup.
- `tests/obd_product/protocol.test.mjs`: malformed/partial/no-response parsing,
  timeout, guard and unsupported response handling.
- `tests/test_diagnostics_app.py` and `validate_app.py`: no literal key, no fixed
  vehicle database, app shell and module paths.

Any secret found in a future log, bundle, report or Git history must be rotated
and removed; no real secret is present in the Phase 3 repository evidence.
