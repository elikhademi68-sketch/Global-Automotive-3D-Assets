# Phase 4 Security Audit

Scope: `OBD_DIAGNOSTICS_PREP/app/` (browser app + Node product server),
Phase 4 changes (multi-provider AI runtime, evidence diagnostics, API token
auth, KB expansion), container/deployment files and the Phase 4 workflows, as
of commit `879b89db149fd920c1336fadd240863b13ed187b`
(CI job `158028912702`). This is a code/design review plus automated tests,
not a third-party penetration test. No production Garage/Audio code was
changed by this workstream.

**Audit verdict: PASS for the reviewed software scope — no critical or high
severity finding found. Residual risks are listed below and none is hidden.**

## Phase 4 security checks

| Security check | Result | Evidence / assessment |
| --- | --- | --- |
| API keys never in frontend/static assets/Git | **PASS** | No literal key in app files; `validate_app.py` rejects key-like literals; `providerRegistry` returns only env names/URLs/models, never values; provider tests assert the key string is absent from the registry JSON. Tab key lives in page JavaScript memory only. |
| API keys never in localStorage/preferences/saved sessions/reports | **PASS** | `preferences.mjs` deletes `apiKey`/`aiKey` on normalize/save; `session.saveCurrentSession` stores no key; Node tests assert key absence with a key configured. Phase 4 API access token is also memory-only (new field), never persisted. |
| Keys in server logs / responses / errors | **PASS (with residual)** | Server reads keys only from env/tab header and sends them only in the provider's required header (`Authorization: Bearer`, `x-goog-api-key`, `x-api-key`). Provider responses never echo the key by contract and tests check no key echo. Provider error bodies are truncated/clamped text included in `message`; see residual 5. |
| Keyed provider protocol adapters | **PASS** | OpenAI/Groq/OpenRouter/custom use `Authorization: Bearer`; Gemini uses `x-goog-api-key` on `generateContent`; Anthropic uses `x-api-key` plus `anthropic-version: 2023-06-01`; response shapes are parsed per protocol; mock-upstream tests verify no key echo. |
| Provider selection/failover integrity | **PASS** | `x-ai-provider` is restricted to known provider ids/auto; a missing/invalid provider falls back to OpenAI (default) or `AI_PROVIDER_PRIORITY`; custom hosts require HTTPS, no credentials in URL and host allowlist (`ALLOW_CUSTOM_AI_BASE`/`AI_ALLOWED_HOSTS`); disallowed hosts return an explicit error. |
| Circuit breaker / usage / health state | **PASS (design)** | In-memory maps only; bounded threshold/cooldown env values; open circuits skip providers; no key/vehicle data stored in state; snapshot contains provider ids, statuses, counts, timings and cleaned messages only. |
| API endpoint authentication | **PASS** | When `API_ACCESS_TOKEN`/`OBD_API_TOKEN` is set, all `/api/*` routes require a matching token via `x-obd-token` or `Authorization: Bearer`; comparison uses `timingSafeEqual` on SHA-256 digests; `WWW-Authenticate: Bearer` on 401; CORS preflight OPTIONS stays unauthenticated (204) so browsers can preflight; `/api/health` stays public and reports only `apiAuthConfigured`. |
| Token exposure in responses/logs/browser | **PASS** | The token is never echoed in health JSON; browser keeps the token in tab memory; tests assert the token is not in response text. Token is sent only in headers. |
| CORS / cross-origin | **PASS** | Same-origin by default; cross-origin only for `CORS_ORIGINS` allowlist (or explicit `*`); no credentials/cookies; `Vary: Origin`; preflight allows `x-obd-token` and provider headers. For a cross-origin static preview the user must name the preview origin in `CORS_ORIGINS`. |
| Request/body limits and rate limiting | **PASS** | Body size limit (413), JSON content-type checks (415), 400/502/504 structured errors, per-IP rate limit for AI/knowledge/decode/provider-health (including keyed probes) with `Retry-After`; request id returned in responses; 5xx logs clamp message only. |
| Provider health probes cost/abuse | **PASS (residual)** | `GET /api/health/providers` does not spend keyed keys unless `?probe=keyed`/`?probe=all`; keyless probes send tiny fixed requests. When `API_ACCESS_TOKEN` is set, probes are protected by the same auth check as other `/api/*` routes. Without a token, an unauthenticated caller can spend keyed/free quota — documented residual and deployment decision. |
| SSRF / custom base URL | **PASS** | Custom HTTPS base URL requires host allowlist env; credentials in URL rejected; no redirect-based credential leak protection is claimed; providers are fixed hosts. OpenAI `AI_BASE_URL` also passes the same configured-base check. |
| Static serving / path traversal | **PASS** | Decodes, rejects null bytes, resolves inside the static root and returns 403 for traversal; Node tests cover `..%2fpackage.json`. |
| Security headers / CSP | **PASS** | `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, strict CSP with self origin and named script/style/connect/img allowlists; no `unsafe-eval`; headers verified by tests and container curl. |
| SSE/WebSocket `/ws/health` | **PASS** | `/ws/health` checks origin against same-origin/allowed origins; sends health frame only; answers ping with bounded tiny frames; no adapter/vehicle tunnel or API key is carried. Health data is generic server state only. |
| XSS / DOM injection | **PASS** | Dynamic UI text is inserted with `textContent`/DOM nodes, never `innerHTML`; URLs are built with `encodeURIComponent`; vendored QR generator draws SVG locally. |
| Dependency/supply chain | **PASS (residual)** | Server uses Node built-ins; no npm production dependency; no package-lock needed. Docker base `node:22-slim` is a tag whose CI build resolved to digest `sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e`; the Dockerfile itself pins the tag, not the digest. Actions are major-tag pinned, not SHA-pinned. No third-party scanner was run. |
| Mobile/PWA privacy | **PASS** | Service Worker caches only app shell + generic reference JSON (now includes the 3,768-record generic KB; no vehicle data); `/api/` and `/ws/health` stay live-only; VIN is masked in the top bar and not saved without explicit consent; preferences contain no key; saved history requires consent. |
| Knowledge-base data integrity | **PASS** | KB records are generated by a reviewed script from a CC0 reviewed community database; no keys/vehicle data; every cause is `confirmed:false` and every `confirmed_fault` null; schema and reference validation pass. |
| Deployment/container secrets | **PASS** | No secret values in `Dockerfile`, `render.yaml` (all secret prompts use `sync:false`), workflow files or repository; no `.env` committed; container runs as the non-root `node` user (`USER node`). |
| Logging hygiene | **PASS** | Server logs request id/method/path/status/code/cleaned message; no raw bodies/headers/keys; provider health messages are clamped text; no vehicle data logged by the product server. |

## Residual risks (not hidden)

1. **In-memory provider runtime resets on restart.** Circuit breaker, usage/
   token counters and provider health snapshots are per server process; a
   restart resets them. A database is not required by the current design and
   none is used.
2. **In-memory rate limit uses the first `X-Forwarded-For` value.** Behind a
   public proxy a client able to spoof that header could get extra buckets;
   impact is quota abuse, not data disclosure. Use a trusted-proxy
   configuration or an edge limiter for a public deployment.
3. **API token is optional.** If `API_ACCESS_TOKEN` is not set, `/api/*`
   routes are open (read-only purpose + rate limit, but they can spend a
   configured server AI key). A public deployment with a paid key should set
   `API_ACCESS_TOKEN` and/or an edge limiter. `/api/health` is intentionally
   public and must not be given secrets.
4. **Tab-entered API key and API token live in page JavaScript memory.** Any
   script running on that page (browser extension, future third-party script)
   could read them; the CSP limits scripts to self and the documented
   model-viewer CDN. The key is never persisted by the app.
5. **Provider error bodies are included (clamped) in provider error messages.**
   The key is sent in headers, not the body, and typical provider errors do
   not echo it; however, a provider that included request data in an error
   body could place it into the server response/log message. Messages are
   clamped to 220 characters. Treat provider error bodies as untrusted output.
6. **Custom/OpenAI-compatible base URL trust.** Custom hosts are allowlisted
   by env and must be HTTPS with no credentials; the server sends the key to
   that host. An operator who allowlists a malicious host chooses to share
   the key; redirects are followed by the fetch and could go to another host
   (not restricted by the allowlist). Prefer a provider host you control for
   custom bases.
7. **`window.__obdApp` debug object.** Exposes the in-memory session and
   tab AI settings (including the memory key if set) in the browser console;
   it is not in saved reports or server responses. Documented debug surface.
8. **No user accounts / server-side persistence.** Authentication is a shared
   bearer token, not per-user accounts; no server-side vehicle history exists,
   so no user data is stored server-side. If persistence is added later it
   must add consent and authentication first.
9. **Container/Docker checks were run on a GitHub Actions runner**, not on the
   eventual public host. The host's TLS, firewall and reverse-proxy headers
   (including `X-Forwarded-For`, `Upgrade`/`Connection` for `/ws/health`) must
   be verified after deployment.
10. **Third-party keyless providers** (`pollinations-classic`, `llm7`) are
    contacted directly by the server; their availability/terms/privacy are
    provider-side and were rate-limited/blocked during validation. No user
    data beyond the submitted diagnostic evidence is sent, but the operator
    should review provider data policies before sending sensitive VINs.
11. **Phase 4 KB is a curated generic subset** (3,768 of 9,533 OBDex codes;
    all P0xx generic-range codes with a stated cause + earlier sets); it is
    not an OEM database. No secret/vehicle data is in it.
12. **Stored sessions on the device** use browser localStorage when the user
    explicitly saves; clearing browser storage removes them. They can include
    vehicle identity/live snapshot/DTCs by explicit consent; they contain no
    API key or API token.
13. **No independent penetration test or SAST/dependency scanner was run.**
    This audit is a code/design review plus automated tests (55 Node, 12
    Python), container health checks and browser checks.

## Automated security coverage added in Phase 4

- `tests/obd_product/phase4.test.mjs` (8 tests):
  - API access-token auth: `/api/health` public; `/api/knowledge/search` and
    `/api/vehicle/decode` reject missing/wrong token with 401
    `API_AUTH_REQUIRED`; OPTIONS preflight 204 for same-origin with
    `x-obd-token` allowed; `x-obd-token` and `Authorization: Bearer` accepted;
    token not echoed.
  - Provider catalogue reads only configured env keys and never exposes key
    values.
  - Gemini/Anthropic adapters produce structured provider responses without
    echoing keys.
  - Keyed failover skips an open circuit and records usage/circuit state.
  - Provider health lists configured keyed providers as
    `configured_not_probed` and probes only when requested; no result
    invented.
  - AI validation accepts Phase 4 structured fields and rejects invalid
    severity/types.
  - Diagnostics tests for classification/severity/confidence and
    correlation/freeze/plausibility/decision tree; every cause stays
    unconfirmed.
- Existing tests continue to cover provider health, CORS, WS health, path
  traversal, key non-echo, rate limits, body size, preferences key deletion
  and saved-session key absence.
- CI job `158028912702`: 55 Node PASS / 0 FAIL, 12 Python PASS, architecture
  and schema validators PASS, build 94.7 MB under limit.
- Container job `158028912451`: image build, health JSON version 4.0.0,
  `apiAuthConfigured=false`, PWA/manifest/SW 200, non-root container.

Any secret found in a future log, bundle, report or Git history must be
rotated and removed; no real secret is present in the Phase 4 repository
evidence.
