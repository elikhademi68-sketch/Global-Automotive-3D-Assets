# Real AI Validation

Verified implementation commit: `71569d4`.
CI job (passed): https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51041037748/job/157588977585

**Live AI verdict: BLOCKED.** The real keyless provider endpoint was reached
over the network, but returned its own HTTP 400 because its model alias is
currently invalid. No AI analysis was fabricated. The keyed provider could not
be called because no provider API key is available in this environment.

## Status table

| Check | Status | Evidence |
| --- | --- | --- |
| Keyless Pollinations Classic endpoint reached from the product server | **PASS** | CI `live_online_check.mjs` started the product server and POSTed real evidence to `https://text.pollinations.ai/openai`; the real provider answered. |
| Live keyless AI diagnostic response | **BLOCKED** | Real provider returned HTTP 400: `Invalid model or alias: "openai/gpt-6-luna:classic"` at 2026-12-22T11:04:15.227Z. No AI JSON result exists, so none is claimed. |
| Keyed OpenAI-compatible provider live call | **BLOCKED / NOT TESTED** | No `AI_API_KEY` and no tab key on the CI runner. `AI_KEY_MISSING` is returned on request when the keyed mode has no key. |
| Server AI proxy contract (mock provider) | **PASS** | Node test `online AI uses the server key, never echoes it and enforces provider output shape`; Node test `online AI reports invalid upstream JSON, upstream HTTP errors and oversized bodies`; server test `server reads AI_API_KEY from the environment and reports it in health`. These are explicitly mock-upstream tests, not live-provider results. |
| Missing-key handling | **PASS** | No-key keyed request returns HTTP 503 `AI_KEY_MISSING`; session/UI label `key_missing`; no invented result. |
| Timeout handling | **PASS** | Node test with `AI_TIMEOUT_MS=25` and an aborted fetch returns HTTP 504 `AI_TIMEOUT`; browser UI has the error state. |
| Rate-limit handling | **PASS** | Node test with a real 402/429 response and `Retry-After` returns HTTP 429 `AI_RATE_LIMITED` with `retryAfterSeconds` and provider label; UI displays the rate-limit message. |
| Oversized evidence body | **PASS** | Node test with a 270 KB body returns HTTP 413 `BODY_TOO_LARGE`. |
| Provider response shape validation | **PASS** | Non-JSON content returns HTTP 502 `AI_INVALID_RESPONSE`; missing `summary`/`hypotheses` fails `validateAiObject`. |
| Key not echoed / never stored in history | **PASS** | Server test checks the response text does not contain the key; session test saves a report with a key configured and asserts the key is absent from saved history. |
| Evidence references and `confirmed` policy | **PASS** | `validateAiAnalysis` filters unknown evidence IDs and sources, warns, and forces `confirmed:true` back to false when no user-recorded measured test/service limit exists; Node test covers that warning. |
| Real retrieved diagnostic inputs supplied to AI | **PASS** | `live_online_check.mjs` retrieved 2 real sources (NHTSA vPIC URL and NHTSA recalls URL) and sent them as `knowledgeSources` with the evidence request. Sources are real; no mock source is reported. |
| Live diagnostic analysis using retrieved inputs | **BLOCKED** | Because the keyless model alias was rejected by the real provider, no real AI analysis over those inputs was returned. |
| Mocked AI reported as real AI | **PASS (no misreporting)** | Every mock test says "mock provider" and the live CI output says `LIVE AI STATUS: BLOCKED`; no mock result is labelled as a real provider result. |

## Exact live-provider evidence from CI

`live_online_check.mjs` printed:

```
LIVE AI BLOCKED: the real keyless provider returned a real upstream failure:
{"code":"AI_UPSTREAM_ERROR","message":"The keyless AI provider returned HTTP 400.",
 "detail":{"status":400,"message":"{\"success\":false,\"error\":{\"message\":\"Invalid model or alias: \\\"openai/gpt-6-luna:classic\\\". Must be a valid model name or alias.\",\"code\":\"BAD_REQUEST\",\"timestamp\":\"2026-12-22T11:04:15.227Z\"},\"status\":400}"}}
LIVE AI STATUS: BLOCKED (not claimed as a successful online AI response; no AI result is fabricated).
```

A direct browser probe of the same provider also returned `402 FREE_LIMIT`
("1 reply every 45 seconds per network", `Retry-After: 37`) between attempts,
so the server's rate-limit branch has a real-provider response behind it too.
That probe is not a substitute for the CI evidence above.

## How online AI is implemented

- Default provider in Settings: **Keyless — Pollinations Classic (real, free,
  rate-limited)**. It sends compact evidence plus a strict JSON system prompt to
  `https://text.pollinations.ai/openai` with model `openai`; no key is sent.
- Keyed options: OpenAI, OpenRouter, Groq or a server-allowlisted custom
  OpenAI-compatible host. The key is entered in Settings for the tab or set as
  `AI_API_KEY` on the server; custom base hosts require `ALLOW_CUSTOM_AI_BASE=1`.
- The browser sends evidence to `/api/ai/analyze`; the server validates the
  provider response shape. The browser then checks evidence/source references and
  enforces `confirmed:false` unless a user-recorded measured value + service
  limit exists. Every hypothesis stays a possible cause otherwise.

## What must be done to turn BLOCKED into PASS

1. Re-run `node OBD_DIAGNOSTICS_PREP/tools/live_online_check.mjs` when the
   keyless provider alias is valid, or set a real `AI_API_KEY` and select a keyed
   provider in Settings / send `x-ai-key` with the request.
2. Confirm a real JSON AI response with provider/model/time, hypotheses and
   limitations, and no fabricated confirmation.
3. Re-run CI and replace BLOCKED in this report only with that real output.

Do not substitute the mock tests above for this live provider PASS.
