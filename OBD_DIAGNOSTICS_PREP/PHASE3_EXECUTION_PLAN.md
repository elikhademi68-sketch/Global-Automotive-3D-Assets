# Phase 3 Execution Plan

Starting commit: `2170d03fe3881c5f014f8dc4de23fce56b59bc77`.
Branch: `workstream/obd-ai-diagnostics-prep`.
Scope: `OBD_DIAGNOSTICS_PREP/` only, plus its tests and dedicated workflow.
Garage, Audio, the asset catalog and unrelated projects are not redesigned.

This checklist was executed for Phase 3. Every result below is software evidence
unless it explicitly says real hardware; simulator and mock results are labelled as
such and are never promoted to real-device validation.

## Inspect first

- [x] Read the current architecture, application, server, tests and reports.
- [x] Completed a Phase 3 implementation against the existing working product
  instead of replacing it.
- [x] Recorded the remaining hardware and live-AI dependencies separately.

## Workstream A — Real AI provider integration

- [x] Verified the current Pollinations documentation and endpoint/catalog.
- [x] Reproduced the real HTTP 400: `Invalid model or alias:
  "openai/gpt-6-luna:classic"`.
- [x] Identified the live model catalog name `openai-fast` and removed the
  deprecated alias `openai` from the default keyless request.
- [x] Recognised that Pollinations Classic itself is currently returning that
  provider-side error for the current model/config.
- [x] Preserved the OpenAI-compatible keyed architecture and alternatives.
- [x] Added a second real keyless provider (LLM7.io anonymous allowance) and
  automatic ordered failover; no fabricated fallback result.
- [x] Added configurable timeout, bounded retries (`AI_MAX_RETRIES`) with delay,
  rate-limit reporting, strict JSON/shape validation and empty/malformed rejection.
- [x] Sent an actual automotive diagnostic evidence request with DTC/live/simulator
  label, retrieved sources, user evidence and source IDs through the real server.
- [x] Verified or explicitly BLOCKED the live keyless AI result; see
  [REAL_AI_VALIDATION.md](REAL_AI_VALIDATION.md).

## Workstream B — Real online automotive knowledge

- [x] Query classification (DTC diagnostic, VIN decode, vehicle information,
  symptom diagnostic, technical query, general).
- [x] Vehicle-context resolution without a fixed vehicle database.
- [x] Public-source discovery (NHTSA vPIC, NHTSA recalls, Wikipedia,
  DuckDuckGo; optional Tavily/Brave).
- [x] Source validation (HTTPS, provider, title, retrieval time).
- [x] Source reliability/relevance annotations and evidence excerpts.
- [x] Potential conflict detection with source IDs/values and a verify note.
- [x] Ranking and response assembly; provider failures explicit, no invented
  sources.
- [x] Live public VIN decode and retrieval executed in CI; see
  [ONLINE_KNOWLEDGE_VALIDATION.md](ONLINE_KNOWLEDGE_VALIDATION.md).

## Workstream C — Real OBD-II adapter integration

- [x] Audited ELM327 init/AT handling, OBD encoding/response parsing, PID/DTC
  decoding, ISO-TP/UDS codec and transport boundaries.
- [x] Added bounded reconnection after an unexpected adapter loss; an explicit user
  disconnect clears the reconnect target.
- [x] Tested adapter initialization, protocol detection, PID discovery, live
  polling, DTC read, clear guard, malformed/partial responses, ECU timeout,
  abrupt disconnection/reconnection, multiple ECU headers and unsupported
  responses.
- [x] Kept mock, simulator and real tests explicitly separate.
- [x] Prepared the real ELM327/vehicle runbook and evidence template.
- [ ] Physical adapter/vehicle test — **BLOCKED** (no hardware in this
  environment). See [REAL_HARDWARE_VALIDATION.md](REAL_HARDWARE_VALIDATION.md).

## Workstream D — Advanced diagnostics engine

- [x] Added `CONFIRMED`, `STRONGLY_SUPPORTED`, `POSSIBLE`,
  `INSUFFICIENT_EVIDENCE` classifications to local and AI hypotheses.
- [x] Each cause carries supporting evidence, contradicting evidence (or explicit
  empty), next tests and source references; no unsupported numerical confidence
  percentages are shown.
- [x] Audited/expanded UDS 0x19 ReadDTCInformation codec; tested service and
  subfunction handling, request encoding, positive/negative responses and malformed
  payloads; no physical UDS probe was claimed.
- [x] Kept stored DTC status separate from a confirmed failed component.
- [x] Kept Mode 04 clear behind explicit user confirmation and the voltage/code
  guard; no auto destructive command.
- [x] Live UDS probe is **BLOCKED** on hardware; codec/tests pass.

## Workstream E — Live diagnostic UX

- [x] Audited the 10 existing screens instead of replacing them:
  1 Adapter Connection & Diagnostics, 2 Vehicle Identification, 3 Live Vehicle
  Data, 4 AI Diagnostic Analysis, 5 Recommended Next Actions, 6 3D Evidence &
  Component View, 7 Repair Guidance, 8 DTC Scanning & OBD Commands, 9 Recheck &
  Verification, 10 Diagnostic Report.
- [x] Connection status, real/simulated/unavailable labels, loading/provider
  failure states, provider/model/time, source URLs/timestamps, uncertainty notes,
  safety and advanced details remain visible.
- [x] Added Reconnect UI after an unexpected disconnect; explicit disconnect does
  not claim reconnect.
- [x] Phone (440×956) and desktop (1280×800) browser checks; see
  [PHASE3_TEST_REPORT.md](PHASE3_TEST_REPORT.md).

## Workstream F — Security and reliability

- [x] Audited API keys, frontend exposure, server credentials, input validation,
  injection, CORS, rate limiting, size limits, logging, VIN privacy, consent,
  transport security and dependencies.
- [x] Automated checks cover key non-echo, report absence, traversal, CSP,
  allowlist, body limit, rate limit, timeout, consent cleanup and retries.
- [x] No critical/high finding; residual low-impact risks are listed in
  [SECURITY_AUDIT.md](SECURITY_AUDIT.md).

## Completion rules

- [x] No provider result is fabricated; response validation and classification
  keep AI hypotheses possible unless a user test confirms a cause.
- [x] No fixed vehicle database was introduced; vehicle facts are retrieved or
  read from the ECU.
- [x] No simulation is described as real hardware.
- [x] Existing OBD functions and unrelated projects are preserved.
- [x] Full available tests, build, browser validation, documentation and CI were
  run; exact results are in [PHASE3_TEST_REPORT.md](PHASE3_TEST_REPORT.md).

## Remaining work

Only genuinely hardware/external-key-dependent acceptance remains:

1. A real ELM327 adapter and vehicle connection, ECU/PID/DTC/live read and
   recorded hardware evidence (`REAL_HARDWARE_VALIDATION.md`).
2. A real live keyed AI call with a real provider key, or a successful keyless
   provider response when one of the free providers is available
   (`REAL_AI_VALIDATION.md`).
3. Live UDS probe on a vehicle that supports it.
