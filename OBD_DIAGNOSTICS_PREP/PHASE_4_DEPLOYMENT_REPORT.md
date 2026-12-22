# Phase 4 — Deployment Report

Version: **4.0.0**. Evidence date: **2026-12-22**.
Workflow: `.github/workflows/obd_phase4_container.yml` and
`.github/workflows/obd_diagnostics_prep.yml`.
Branch: `workstream/obd-ai-diagnostics-prep` (same final commit pushed to
`phase4/obd-production-activation`).

## Status

| Item | Status | Evidence |
| --- | --- | --- |
| Container image builds | **PASS** | Docker job `158028912451` (run `51167619466`) on `879b89d`; image `obd-ai-diagnostics:ci` built from top-level `Dockerfile`. |
| Container starts and serves health | **PASS (local runner)** | Same job: `CONTAINER HEALTH OK: 4.0.0 apiAuthConfigured=false`. |
| Static app/manifest/service worker served with 200 | **PASS (local runner)** | Same job: HTTP 200 for `OBD_DIAGNOSTICS_PREP/app/index.html`, `manifest.webmanifest`, `sw.js`. |
| Server listens on `0.0.0.0:8080` (`$PORT`) | **PASS** | `ENV PORT=8080`, `ENV HOST=0.0.0.0`, `EXPOSE 8080`; log `OBD-II diagnostics server listening on http://0.0.0.0:8080`. |
| Restart/recovery | **PASS (software)** | `STOPSIGNAL SIGTERM`; server handles graceful signals; Docker restarts rebuild from the image with no persisted state; provider runtime/usage/circuit are in-memory only. |
| Health check | **PASS** | `HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3` calls `GET /api/health` and requires HTTP 200. |
| Same-origin WebSocket `/ws/health` | **PASS (software test)** | CI Node tests open real `/ws/health`, receive a health frame and answer ping. |
| Public HTTPS deployment | **BLOCKED** | No hosting account/Publish button/Render deploy could be performed from this environment. No public same-origin backend URL exists yet. |
| Public URL configured for CORS | **BLOCKED (until deploy)** | Default CORS is same-origin only; cross-origin needs `CORS_ORIGINS`. Once deployed same-origin, no extra origin is needed. |
| Persistent storage where required | **NOT APPLICABLE / IN-MEMORY** | Preferences are browser localStorage (no key); saved history is explicit local consent via localStorage; server provider usage/circuit and rate-limit buckets are in-memory per process only. No server-side database is used. |
| Render blueprint prepared | **PASS (prepared, not deployed)** | `render.yaml`; Docker runtime, `dockerfilePath: ./Dockerfile`, `healthCheckPath: /api/health`, `autoDeployTrigger: "off"`, env values, `sync: false` secrets with no values. |

## Deployment artifacts

### Top-level `Dockerfile` (version 4.0.0)

- Base: `node:22-slim` (CI resolves the pinned digest
  `sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e`).
- Build: `npm run build` (runs the PWA icon generator and the slim
  `dist/` builder; enforces the 100 MB limit).
- Ports/host: `ENV PORT=8080`, `ENV HOST=0.0.0.0`, `EXPOSE 8080`.
- Process: `STOPSIGNAL SIGTERM`; `CMD ["node", "OBD_DIAGNOSTICS_PREP/app/server.mjs"]`.
- Health: `HEALTHCHECK` against `http://127.0.0.1:${PORT:-8080}/api/health`.
- No API key is baked into the image; keys come from the host environment.

### `render.yaml` (prepared Blueprint)

- Service `obd-ai-diagnostics`, runtime `docker`,
  `dockerfilePath: ./Dockerfile`, `healthCheckPath: /api/health`,
  `autoDeployTrigger: "off"`.
- Non-secret env: `PORT=8080`, `HOST=0.0.0.0`,
  `AI_PROVIDER_PRIORITY=openai,gemini,anthropic,groq,openrouter`,
  `AI_KEYLESS_PROVIDERS=pollinations-classic,llm7`.
- Secret prompts (`sync: false`, values NEVER stored in the repo):
  `OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`,
  `OPENROUTER_API_KEY`, `API_ACCESS_TOKEN`, `TAVILY_API_KEY`,
  `BRAVE_SEARCH_API_KEY`, `CORS_ORIGINS`.
- Note: a Render service must be created/approved in the user's Render account;
  the Blueprint alone does not publish it.

### Same-origin serving

The server serves the app shell, manifest, service worker and JSON data from
the same origin as `/api/*` and `/ws/health`. The static pages from `dist/`
remain reachable at `/OBD_DIAGNOSTICS_PREP/app/index.html` when the repo root
is the static root (no `dist` dir in the image unless built; in the container
the build writes `dist/` and the server uses it).

## API and environment configuration

| Variable | Purpose |
| --- | --- |
| `PORT`, `HOST` | Listen port/address (defaults 8080 / 0.0.0.0). |
| `API_ACCESS_TOKEN` / `OBD_API_TOKEN` | Optional bearer token protecting all `/api/*` routes except `/api/health`. Send `x-obd-token` or `Authorization: Bearer`. `/api/health` stays public. |
| `AI_PROVIDER_PRIORITY` | Comma-separated keyed provider order, e.g. `openai,gemini,anthropic,groq,openrouter`. An `auto` provider header or non-empty priority enables keyed failover. |
| `AI_CIRCUIT_THRESHOLD` (1–10, default 2) / `AI_CIRCUIT_COOLDOWN_MS` (100–3600000, default 30000) | Circuit breaker threshold and cooldown. |
| `OPENAI_API_KEY` / `AI_API_KEY`, `OPENAI_MODEL` / `AI_MODEL` | OpenAI key/model (legacy `AI_API_KEY` supported). |
| `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` | Keyed providers; servers send the key in the provider's required header. |
| `ALLOW_CUSTOM_AI_BASE` / `AI_ALLOWED_HOSTS` | Allow a custom OpenAI-compatible HTTPS base URL. |
| `AI_KEYLESS_PROVIDERS`, `AI_KEYLESS_DISABLE` | Order/disable keyless providers (`pollinations-classic`, `llm7`). |
| `CORS_ORIGINS` | Opt-in cross-origin allowlist; default is same-origin only. |
| `TAVILY_API_KEY`, `BRAVE_SEARCH_API_KEY` | Optional online knowledge providers (unconfigured by default). |

## Exact CI evidence

Validate job (`158028912702`, run `51167619465`, commit `879b89d` with
generated data `b1fd3aef3c7e8b46f0c75e49ebdfe430c991047a`), conclusion
**success**:

```
Built dist/: 6 page files, 28 app module/style assets, 1256 JSON files, 94.7 MB
Under the 100 MB published-site limit.
```

Docker job (`158028912451`, run `51167619466`, commit `879b89d`), conclusion
**success** (container built with the 454-record KB still present at that
commit's tree; the final tree contains the 3,768-record KB and was validated
by `158028912702` at 94.7 MB):

```
#12 Built dist/: 6 page files, 28 app module/style assets, 1256 JSON files, 76.6 MB
CONTAINER HEALTH OK: 4.0.0 apiAuthConfigured=false
HTTP/1.1 200 OK   (OBD_DIAGNOSTICS_PREP/app/index.html)
HTTP/1.1 200 OK   (OBD_DIAGNOSTICS_PREP/app/manifest.webmanifest)
HTTP/1.1 200 OK   (OBD_DIAGNOSTICS_PREP/app/sw.js)
OBD-II diagnostics server listening on http://0.0.0.0:8080
```

The final reports commit triggers both workflows again on the 3,768-record
tree; the result is recorded in the final acceptance report/response.

## Exact deployment steps still needed (user action)

1. **FreeMilk Publish**: open Project Details → Publish. The top-level
   `Dockerfile` is built on Cloud Build and served on Cloud Run; set
   `API_ACCESS_TOKEN` and provider keys with `set_api_key` before publishing
   (API keys are only injected on publish). Public URL format:
   `https://<slug>.freemilk.app`.
2. **Or Render**: create a new Blueprint from this repository, confirm the
   Blueprint's secret prompts (`sync: false`) for provider keys, API token and
   CORS, then deploy and record the HTTPS URL.
3. After deployment, set `CORS_ORIGINS` only if a separate frontend origin is
   used; the same-origin app needs no cross-origin rule.
4. Run the live checks against the deployed host:

```bash
curl -fsS https://<deployed-host>/api/health
curl -fsS -X POST https://<deployed-host>/api/health/providers?probe=keyed \
  -H "x-obd-token: <API_ACCESS_TOKEN>"
# and a real analysis with a configured provider key:
curl -fsS -X POST https://<deployed-host>/api/ai/analyze \
  -H "content-type: application/json" -H "x-obd-token: <API_ACCESS_TOKEN>" \
  -d '{"query":"P0300 misfire","dtcs":["P0300"],"x-ai-provider":"openai"}'
```

No key was registered through `set_api_key` because this chat's app key flow
is only for a server app and no key values are available here; the server
reads keys from the host environment at publish time.
