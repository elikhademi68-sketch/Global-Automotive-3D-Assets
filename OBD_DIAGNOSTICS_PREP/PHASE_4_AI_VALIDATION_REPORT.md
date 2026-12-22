# Phase 4 — AI Validation Report

Version: **4.0.0**. Evidence date: **2026-12-22**.
Workflow: `.github/workflows/obd_diagnostics_prep.yml`.
Verified commit: `879b89db149fd920c1336fadd240863b13ed187b` (CI job
`158028912702`, run `51167619465`); generated data commit
`b1fd3aef3c7e8b46f0c75e49ebdfe430c991047a`.

## Verdict

**Implementation/software validation: PASS. Real live AI result: BLOCKED.**
No keyed provider key or free-provider allowance was available in this
environment; real providers were contacted and returned real provider-side
errors. No AI result is fabricated and the mock-upstream tests remain
**MOCK PASS**.

## Real provider configuration implemented

| Provider | Protocol / endpoint | Key | Default model | Status in this validation |
| --- | --- | --- | --- | --- |
| OpenAI | OpenAI Chat Completions JSON object mode; `https://api.openai.com/v1` | `OPENAI_API_KEY` (fallback `AI_API_KEY`) | `gpt-4o-mini` | Contract tested with mock upstream; live **BLOCKED** (no key). |
| Google Gemini | `generateContent` with `responseMimeType: application/json`; `x-goog-api-key`; `https://generativelanguage.googleapis.com/v1beta` | `GEMINI_API_KEY` | `gemini-2.0-flash` | Adapter contract tested with mock upstream; live **BLOCKED** (no key). |
| Anthropic | Messages API with `x-api-key` and `anthropic-version: 2023-06-01`; `https://api.anthropic.com/v1` | `ANTHROPIC_API_KEY` | `claude-3-5-haiku-latest` | Adapter contract tested with mock upstream; live **BLOCKED** (no key). |
| Groq | OpenAI-compatible; `https://api.groq.com/openai/v1` | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | In registry/priority and failover; live **BLOCKED** (no key). |
| OpenRouter | OpenAI-compatible; `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | `openai/gpt-4o-mini` | In registry/priority and failover; live **BLOCKED** (no key). |
| Custom | OpenAI-compatible HTTPS base; host allowlist | `AI_API_KEY` or tab header | configurable | SSRF allowlist tests pass; live **BLOCKED** (no endpoint/key). |
| Pollinations Classic (keyless) | OpenAI-compatible; `https://text.pollinations.ai/openai` | none | `openai-fast` | Real request reached provider; HTTP 400 / direct probe 403 `Missing Turnstile token`; **BLOCKED**. |
| LLM7.io (keyless) | OpenAI-compatible; `https://api.llm7.io/v1/chat/completions` | none | `gpt-oss:20b` | Real request reached provider; HTTP 429 `quota_exceeded`, retry 3600 s; **BLOCKED**. |

## Runtime behaviour (implemented and tested)

- **Priority/failover**: keyed providers are tried in
  `AI_PROVIDER_PRIORITY` order; `x-ai-provider: auto` or a non-empty priority
  enables keyed failover. Keyless providers (`pollinations-classic`, `llm7`)
  remain the fallback when no keyed provider is selected/configured.
- **Exponential backoff / bounded retries**: retries are bounded
  (`AI_MAX_RETRIES` 0–2, default 1; `AI_RETRY_DELAY_MS` default 250 ms,
  capped 2000 ms); rate-limit responses return `AI_RATE_LIMITED` with
  `retryAfterSeconds`.
- **Circuit breaker**: per-provider, in-memory; disabled after
  `AI_CIRCUIT_THRESHOLD` (default 2) failures; reopens half-open after
  `AI_CIRCUIT_COOLDOWN_MS` (default 30 s); rate-limit/block records open the
  circuit until the retry-after/cooldown. Open circuits are skipped, and an
  `AI_CIRCUIT_OPEN` error is reported if all candidates are open.
- **Provider health**: `GET /api/health/providers` reports configured keyed
  providers as `configured_not_probed` and does not spend a key unless
  `?probe=keyed` or `?probe=all`. Probing sends a tiny real JSON request and
  reports actual status (`ok`, `degraded`, `rate_limited`, `blocked`, `error`,
  `timeout`, `auth_error`, `not_configured`, `configured_not_probed`).
  No provider failure is reported as PASS.
- **Usage/structured JSON**: in-memory request/success/failure/rate-limit/
  timeout/invalid-response and token counters plus circuit snapshots are
  returned in provider-health output. `/api/ai/analyze` enforces the structured
  output shape and rejects empty/malformed/shape-invalid JSON with
  `AI_INVALID_RESPONSE`; upstream HTTP errors return `AI_UPSTREAM_ERROR`;
  configured timeout returns `AI_TIMEOUT`.
- **Key handling**: server keys are read only from env; tab keys are read from
  the memory-only `x-ai-key` header. Responses never include key values;
  `providerRegistry`/health never contain key values; saved session/preferences
  never store keys. `AI_KEY_MISSING` is returned when no key is configured for
  the selected keyed provider.

## Diagnostic result semantics

`diagnostics.mjs` (tested by `tests/obd_product/phase4.test.mjs`) separates:

- **Confirmed facts** (`confirmedFacts`) — only hypotheses with
  `classification: CONFIRMED` and a user-recorded measured test; AI-claimed
  confirmation without a user test is downgraded to unconfirmed.
- **Probable causes** (`probableCauses`) — `STRONGLY_SUPPORTED` or `POSSIBLE`
  hypotheses, with evidence-weighted `confidenceScore` (max 0.85 when not
  confirmed; 0.95 when confirmed; capped so supporting evidence cannot exceed
  0.95).
- **Unverified hypotheses** (`unverifiedHypotheses`) — `INSUFFICIENT_EVIDENCE`.
- **Evidence confidence** (`evidence-weighted-v1`) — classification base
  (0.95/0.75/0.45/0.2) plus bounded evidence increments, minus contradictions;
  not a probability.
- **Triage severity** (`triage-severity-v1`) — info/caution/high from system
  and attention; explicitly not an OEM severity rating; safety warnings for
  chassis/body/network codes.
- **Correlation** (`related-code-cluster-v1`) — same-system, same-subsystem,
  shared generic component and OBDex related-code clusters; all
  `confirmed:false`.
- **Freeze frames** — reports only ECU-returned readings, marks a missing
  reading as missing (not zero), and does not infer a cause.
- **Sensor plausibility** (`sensor-plausibility-v1`) — generic heuristics only
  from returned live samples (coolant broad range −40…115 °C, intake
  −40…120 °C, high RPM at near-zero speed, low MAF at RPM, fuel trim range and
  bank difference, voltage < 12 V, flat O2 signals); no check is invented when
  no live numeric samples exist; missing PIDs are not treated as zero.
- **Decision trees** — review → confirming measured test (requires a
  user-recorded test) → repair/recheck; confirmed is false until a measurement
  is recorded.

## Automated validation executed (job `158028912702`, PASS)

| Test | Result |
| --- | --- |
| `phase4.test.mjs` — diagnostics classification/severity/confidence; correlation/freeze/plausibility/decision tree; provider catalogue/key handling; API token auth; Gemini/Anthropic adapters; keyed failover/circuit/usage; keyed provider-health; AI validation shape | **PASS (8 tests)** |
| Full Node suite | **PASS — 55 tests, 55 pass, 0 fail** |
| Full Python suite | **PASS (12 tests)** |
| `validate_app.py` / `validate_workstream.py` / `phase2_validate.py` | **PASS** |
| Live public VIN decode | **PASS** — HONDA Accord 2003, retrieved `2026-12-22T20:56:59.004Z` |
| Live online retrieval | **PASS** — 2 real sources (NHTSA vPIC, NHTSA recalls); Wikipedia/DuckDuckGo/NHTSA answered; Tavily/Brave not configured |
| Live keyed AI | **BLOCKED** — no key available |
| Live keyless AI | **BLOCKED** — real provider errors |

## Exact CI live-AI evidence (real provider responses, no fabrication)

```
LIVE AI RATE-LIMITED (real provider response), waiting 60 s once...
LIVE AI BLOCKED: the real keyless provider returned a real upstream failure:
{"code":"AI_RATE_LIMITED","message":"No configured keyless AI provider
returned a valid analysis; at least one is rate-limited. ...",
"detail":{"providers":[{"provider":"llm7","model":"gpt-oss:20b","status":429,
"retryAfterSeconds":3600,"message":"{\"error\":{\"message\":\"Your free token
allowance has been reached. Please retry in 3600 seconds. ...\",
\"code\":\"quota_exceeded\",\"retry_after\":3600}}"}]}}
LIVE AI STATUS: BLOCKED (not claimed as a successful online AI response; no AI
result is fabricated).
LIVE PROVIDER HEALTH CHECK: pollinations-classic=error HTTP 400,
llm7=rate_limited HTTP 429 | knowledge: nhtsa-vpic=ok, nhtsa-recalls=ok,
wikipedia=ok, duckduckgo=ok, tavily=not_configured, brave=not_configured
```

Direct probe earlier on 2026-12-22: Pollinations Classic returned HTTP 403
`{"error":"Missing Turnstile token"}`; the CI provider-health probe recorded
its real HTTP 400. LLM7 returned 429 `quota_exceeded`.

## Honest limits / what is needed for live AI PASS

- No keyed API key was present in this environment (`OPENAI_API_KEY`,
  `AI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`,
  `OPENROUTER_API_KEY`). Register/set one on the deployed backend (or enter a
  tab key in Settings) and run `node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs`
  against the deployed host / with the key configured.
- Free providers were contacted for real but had provider-side blocks
  (Turnstile / quota). Retrying when their allowance is available is not a
  substitute for a keyed test unless it returns a real structured JSON result.
- Mock upstream tests validate protocol adapters, keyed failover/circuit/usage,
  API auth and validation shapes; they are **MOCK PASS**, not live provider
  PASS.
- The structured diagnostic engine is deterministic software; it does not prove
  a vehicle fault and never confirms a cause without a user-recorded measured
  test. The 3,768-record KB is generic, not vehicle-specific.
