# Real AI Validation — Phase 3

Starting commit: `2170d03fe3881c5f014f8dc4de23fce56b59bc77`.
Verified Phase 3 implementation commit: `7cc589d`; merge commit: `b738b84`.
Final CI job (PASS, all steps):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829
Keyless-failover evidence CI job (PASS, Node 35/35, live output below):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51049191819/job/157616671480
Workflow: `.github/workflows/obd_diagnostics_prep.yml`.

**Live AI verdict: BLOCKED** — no live AI diagnostic result was returned in
any Phase 3 run (implementation `6c3ebf7`, final `b738b84`).
The real providers were actually contacted and the failure handling worked, but:

- Pollinations Classic returned its own real HTTP 400 for the invalid model alias
  `openai/gpt-6-luna:classic`; the current model-catalog name is `openai-fast`.
- The added real keyless fallback, LLM7.io, returned HTTP 429 with
  `quota_exceeded` (`Your free token allowance has been reached`, retry in
  3600 s).
- The keyed OpenAI-compatible provider could not be called because no provider
  API key is available in this environment.

No AI analysis is fabricated. Unit/integration tests with a mock upstream are
**MOCK PASS**, not live-provider PASS.

## Provider diagnosis and implementation

1. **Official documentation inspected** — current Pollinations Classic docs:
   `https://raw.githubusercontent.com/pollinations/pollinations/master/APIDOCS.md`.
   It documents `POST https://text.pollinations.ai/openai` and the live model
   list `GET https://text.pollinations.ai/models`, which returned
   `name: "openai-fast"`, aliases including `openai`, `gpt-oss`, `gpt-oss-20b`.
   The new Gen docs (`https://gen.pollinations.ai/docs`) say model IDs now use
   `publisher/model` names and require a secret key. The Classic docs still name
   an older model in prose, so runtime catalog values were used instead of
   guessing.
2. **Invalid/deprecated alias removed** — the default keyless request now sends
   the current catalog name `openai-fast`, not the deprecated alias `openai`.
3. **Two real keyless providers with failover** — `pollinations-classic`
   (`openai-fast`) followed by `llm7` (`gpt-3.5` is not assumed; it uses the
   catalog's `gpt-oss:20b`) and an ordered provider list. Order can be selected
   with `AI_KEYLESS_PROVIDERS`; a provider can be disabled with
   `AI_KEYLESS_DISABLE`. A failed provider is recorded and the next is tried; if
   all fail, the error lists every provider failure and no result is invented.
4. **Keyed OpenAI-compatible support preserved** — OpenAI, OpenRouter, Groq and
   a server-allowlisted custom HTTPS host. The key is entered in Settings for
   the tab or set as `AI_API_KEY`; custom hosts need
   `ALLOW_CUSTOM_AI_BASE=1`. A missing key returns `AI_KEY_MISSING`.
5. **Configurable timeout/retry/rate-limit handling** — `AI_TIMEOUT_MS`
   (default 50 s), bounded `AI_MAX_RETRIES` (0–2, default 1) and
   `AI_RETRY_DELAY_MS` (default 250 ms). Rate limits return
   `AI_RATE_LIMITED` with retry information; a 16k prompt limit is enforced on
   compact keyless evidence. Empty/non-JSON/malformed/shape-invalid responses
   return `AI_INVALID_RESPONSE`, never a fallback diagnosis.
6. **Evidence before hypotheses** — the real request contained a labelled
   simulator diagnostic context, DTC `P0300`, live RPM/coolant readings,
   limitations, and real retrieved online sources with URLs/timestamps. The
   transport was labelled simulator because no physical vehicle was available.
   This is not reported as real-vehicle data.

## Status table

| Check | Status | Exact evidence |
| --- | --- | --- |
| Current provider docs/catalog checked | **PASS** | Pollinations docs URL above; `/models` returned `openai-fast`; Gen docs state the model-ID migration and key requirement. |
| Real Pollinations Classic request reaches provider | **PASS** | `live_online_check.mjs` POSTed to `https://text.pollinations.ai/openai` and received HTTP 400 from the real provider. |
| Pollinations model alias fix | **PASS** | Default changed to current catalog name `openai-fast`; no `openai` alias sent by default. |
| Live AI diagnostic result | **BLOCKED** | Pollinations Classic returned HTTP 400 `Invalid model or alias: "openai/gpt-6-luna:classic"`; LLM7 returned 429 `quota_exceeded`. |
| Keyless failover / rate limit | **PASS** | CI printed `LIVE AI RATE-LIMITED (real provider response), waiting 60 s once...` then `LIVE AI BLOCKED`; Node 429 test passes with `retryAfterSeconds` and both provider entries. |
| Keyed provider live call | **BLOCKED / NOT RUN** | No key available; `AI_KEY_MISSING` state and proxy contract tested with a mock provider. |
| Timeout handling | **PASS (MOCK PASS)** | Node test sets `AI_TIMEOUT_MS=25`, aborts the fetch and gets 504 `AI_TIMEOUT`. |
| Malformed/empty/invalid output rejection | **PASS (MOCK PASS)** | Node tests: non-JSON content → 502 `AI_INVALID_RESPONSE`; missing summary/hypotheses shapes rejected; partial PID short data handled separately. |
| Key not echoed, not in report/saved session | **PASS** | Node tests: response text and saved localStorage have no key; server never returns it. |
| Evidence/reference validation and `confirmed` policy | **PASS** | Node test: AI cites an unknown evidence/source → unverified; AI claims confirmed without a user test → forced false; session test enforces the same after `recordConfirmation`. |
| Real online sources supplied to the AI | **PASS** | CI live retrieval returned 2 real sources; the live AI request carried their URLs/timestamps and simulator-labelled ECU evidence. |
| Mock AI reported as real AI | **PASS (honesty)** | Mock tests are labelled mock; live output says `LIVE AI STATUS: BLOCKED`; no mock result is called live. |

## Exact CI evidence

The job printed:

```
LIVE VIN DECODE OK: HONDA Accord 2003 from
https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/1HGCM82633A004352?format=json
retrieved 2026-12-22T11:46:28.714Z
LIVE ONLINE RETRIEVAL OK: 2 sources; providers: tavily=skipped, brave=skipped,
duckduckgo=ok, nhtsa-vpic=ok, wikipedia=ok, nhtsa-recalls=ok
LIVE AI RATE-LIMITED (real provider response), waiting 60 s once...
LIVE AI BLOCKED: ... "AI_RATE_LIMITED" ... "providers": [{"provider":"llm7",
"model":"gpt-oss:20b","status":429,"retryAfterSeconds":3600, ... "quota_exceeded" ...}]
LIVE AI STATUS: BLOCKED (not claimed as a successful online AI response; no AI
result is fabricated).
```

The earlier direct probe also received `402 FREE_LIMIT` from Pollinations
Classic when requests were less than 45 s apart; that is consistent with the
provider's documented limit and was not used as a substitute for CI.

## What is needed for live PASS

Use a real keyed provider key (OpenAI/OpenRouter/Groq) in Settings or set
`AI_API_KEY` on the server and run `node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs`
again; or wait for a free provider allowance and run the keyless check. The
validation must then see a real structured response with provider/model/time,
summary, possible causes, supporting/contradicting evidence, next tests, safety
and source references. Only then replace BLOCKED with PASS; the JS mock tests
remain MOCK PASS.
