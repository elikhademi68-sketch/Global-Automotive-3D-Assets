# Online Knowledge Validation — Phase 3

Verified implementation commit: `7cc589d`; merge commit: `b738b84`.
Final CI job (PASS, all steps):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829
Live-retrieval evidence CI job (PASS, Node 35/35):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51049191819/job/157616671480
Workflow: `.github/workflows/obd_diagnostics_prep.yml`.

**Verdict: PASS for online retrieval and architecture; no fixed vehicle database
was introduced.** Real public sources were retrieved with URLs and timestamps. A
successful live retrieval does not prove a vehicle is compatible or that a DTC
cause is confirmed.

## Implemented pipeline

`OBD_DIAGNOSTICS_PREP/app/server.mjs` now implements the Phase 3 pipeline:

1. **Query classification** — `classifyKnowledgeQuery`: VIN decode, DTC
   diagnostic, vehicle information, symptom diagnostic, technical query or general,
   with labels/recorded inputs.
2. **Vehicle-context resolution** — optional make/model/year; no local vehicle
   profile or fixed 37-car database.
3. **Source discovery** — NHTSA vPIC VIN decode, NHTSA recalls, Wikipedia search,
   DuckDuckGo Instant Answer, optional Tavily/Brave when keys are configured.
4. **Online retrieval** — real HTTPS requests with bounded timeout and no invented
   source on failure.
5. **Source validation** — `validateSource`: HTTPS URL, non-local host, title,
   provider and parseable `retrievedAt`; invalid sources are marked and warned.
6. **Evidence extraction** — each source has an excerpt, retrieval time, provider
   and source URL.
7. **Evidence ranking** — `rankAndAnnotateSources`: provider reliability level
   (high/medium/unrated) and lexical relevance level, no unsupported diagnostic
   confidence percentage.
8. **Conflict detection** — `detectSourceConflicts`: different numeric values for
   the same unit in similar snippets are reported as a potential conflict with
   source IDs and a verify note; it is not resolved automatically.
9. **AI-assisted interpretation** — the source set is supplied to the online AI;
   live AI is currently BLOCKED (see `REAL_AI_VALIDATION.md`).
10. **Final evidence-backed response** — sources, validation, reliability,
    relevance, conflicts, providers, retrieval timestamp and warnings are returned;
    the UI shows the sources and that missing data is not fabricated.

## Status table

| Requirement / check | Status | Evidence |
| --- | --- | --- |
| Current public information retrieved | **PASS** | CI live check retrieved 2 real sources; Wikipedia/DuckDuckGo/NHTSA providers answered. |
| Official government vehicle information | **PASS** | NHTSA vPIC VIN decode (`1HGCM82633A004352`) and NHTSA recalls answered and are recorded with source URLs. |
| DTC/diagnostic procedure knowledge | **PASS (covered retrieval)** | Query `OBD-II P0300 diagnostic trouble code misfire` classified as `dtc_diagnostic`; returned provider sources include DTC/recall/Wikipedia pages. This is generic/secondary knowledge, not OEM completeness. |
| Vehicle-specific information | **PASS (online decode)** | VIN is decoded by NHTSA vPIC when the user requests it; VIN decoding is not claimed as complete vehicle compatibility. |
| UDS documentation | **PASS (retrieval query + codec)** | Online retrieval can query UDS; the local UDS codec is separately tested. No physical UDS probe was claimed. |
| Source URLs captured | **PASS** | Every returned source has `url`; Node tests assert it; CI printed the two real URLs. |
| Retrieval timestamps captured | **PASS** | Every source has `retrievedAt`; CI output has `2026-12-22T11:46:28.714Z`. |
| Reliability/relevance recorded | **PASS (software)** | `reliability` and `relevance` levels plus basis are attached to every source. |
| Conflict detection | **PASS (unit test)** | Node test with two Wikipedia fixture snippets (`88 °C` vs `105 °C`) reports one potential `°C` conflict and warning; no automatic resolution. |
| Stale/unavailable sources detected | **PASS (failure paths)** | Provider errors are returned as warnings with an empty source list; no stale source is fabricated. Retrieval timestamp is always explicit. |
| Fixed vehicle database avoided | **PASS** | `DATA_PATHS` has no `vehicles`/`matrix`/`coverage`; `validate_app.py` checks it; no fixed vehicle records in the app. |
| VIN decode is not compatibility proof | **PASS (policy)** | Classification note says VIN decode is vehicle information, not complete compatibility; report/UI do not claim a compatibility. |
| No invented specification | **PASS (policy)** | Missing fields are null/`not returned`; provider failure produces no source; no spec is guessed. |
| Real retrieved sources supplied to AI | **PASS** | Live AI request carried the two real source URLs/timestamps. Live AI result itself is BLOCKED; see `REAL_AI_VALIDATION.md`. |

## Exact test and CI evidence

- Node tests: **35 PASS / 0 FAIL** on job `157616671480`, and also passed in
  the final job `157623130829` on `b738b84`, including
  classification/validation/ranking/conflict and provider-failure paths.
- `tests/obd_product/server.test.mjs` asserts VIN validation, provider URLs,
  timestamps, providers, failure honesty, source validation and conflict fields.
- `tests/test_diagnostics_app.py` and `validate_app.py` reject fixed vehicle
  database paths from the app.
- CI live output (job `157616671480`):

```
LIVE VIN DECODE OK: HONDA Accord 2003 from
https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/1HGCM82633A004352?format=json
retrieved 2026-12-22T11:46:28.714Z
LIVE ONLINE RETRIEVAL OK: 2 sources; providers: tavily=skipped, brave=skipped,
duckduckgo=ok, nhtsa-vpic=ok, wikipedia=ok, nhtsa-recalls=ok
Sources: NHTSA vPIC https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/1HGCM82633A004352?format=json
| NHTSA recalls https://api.nhtsa.gov/recalls/recallsByVehicle?make=HONDA&model=Accord&modelYear=2003
```

## Limits

- The returned public search snippets are not OEM service documents; exact
  manufacturer procedures, licensed standards, torque values and service limits
  require OEM/licensed review.
- NHTSA vPIC can return missing fields; missing is not a claim that a feature is
  unavailable on a vehicle.
- Search providers can refuse/ratelimit/return no sources; that state is explicit.
- Retrieved facts can be outdated or contradictory; potential conflicts are shown,
  not silently resolved.
- No vehicle-specific compatibility claim is made from a VIN or name.
