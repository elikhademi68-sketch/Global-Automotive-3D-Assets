# Advanced Diagnostics Validation — Phase 3

Starting commit: `2170d03fe3881c5f014f8dc4de23fce56b59bc77`.
Verified implementation commit: `7cc589d` (Phase 3 code + CSS fix).
Merge commit: `b738b84`.
CI job (PASS, all steps):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829

**Verdict: software implementation PASS for the evidence-classification engine,
reconnect lifecycle, protocol hardening and UDS codec; physical UDS probe and
real-vehicle confirmation remain BLOCKED.** Nothing in this report is a physical
ECU measurement or a confirmed repair.

## 1. Evidence classification model (Workstream D)

`OBD_DIAGNOSTICS_PREP/app/core/analysis.mjs` and
`OBD_DIAGNOSTICS_PREP/app/core/session.mjs` no longer show unsupported
numerical confidence percentages. Each local or online-AI hypothesis carries an
evidence classification, supporting evidence, contradicting evidence,
source references, supporting/contradicting IDs, a confirming test and gaps.

| Classification | Rule in local triage (`local-evidence-v2`) | Rule applied to online AI output (`evidence-level-v2`) |
| --- | --- | --- |
| `CONFIRMED` | A user-recorded confirmation exists with `confirmsFault === true`, a finite measured `value`, a non-empty `serviceLimit`, and a matching `dtcCode` when the hypothesis names a code. | The AI's `confirmed: true` is accepted only when the same user-recorded measured test + service limit exists; otherwise it is forced to `false` with a warning and kept as a possible cause. |
| `STRONGLY_SUPPORTED` | A successful freeze frame **and** at least 2 related live PID samples are present. | Supporting evidence includes `freeze` type and at least 2 `live` type evidence IDs from the supplied evidence index. |
| `POSSIBLE` | A freeze frame, at least 1 related live sample, or a correlated attention anomaly exists. | At least one supplied evidence ID other than `ev-connection` supports the hypothesis. |
| `INSUFFICIENT_EVIDENCE` | No generic DTC record/no cause, or no freeze/live/anomaly/user test supports the hypothesis. | No supplied supporting evidence ID remains after cleaning. |

Additional rules verified:

- Unknown AI evidence/source IDs are removed with a warning; AI self-confirmed
  hypotheses without a recorded test are downgraded and warned about.
- The AI cannot cite a source that was not supplied in the retrieved knowledge set
  (it is marked `unverified` instead of being treated as a retrieved source).
- The browser/session enforces `CONFIRMED` again after `recordConfirmation`, so
  the AI cannot keep `confirmed: true` after a failed/absent user test.
- Hypotheses carry `classificationBasis`, `supportingEvidence`,
  `contradictingEvidence`, `confirmingTest`, `evidenceGaps`, `confirmed`,
  `confirmationNote` and `sourceReferences`; the summary contains
  `classificationCounts` and `confirmedFaults = classificationCounts.CONFIRMED`.
- Sorting uses classification order (`CONFIRMED` > `STRONGLY_SUPPORTED` >
  `POSSIBLE` > `INSUFFICIENT_EVIDENCE`), then supporting-evidence count, then
  the prior rank. No numeric confidence value is shown.
- Reports (`core/report.mjs`) render evidence classification, supporting and
  contradicting evidence instead of percentages.

`CONFIRMED` means "confirmed by a user-recorded measured test and service limit".
It does not mean the ECU DTC status byte is set, and it does not mean the app
performed the measurement itself.

## 2. DTC statuses kept separate from confirmed faults

- Stored, pending and permanent DTC modes (03/07/0A) are ECU **statuses**
  (`stored`, `pending`, `permanent`) attached to codes; they are not a confirmed
  failed component.
- `NO DATA`, unsupported and malformed answers remain explicit and are never
  counted as zero codes.
- The local triage `rootCause.status` is
  `confirmed_by_user_recorded_test` only when a `CONFIRMED` classification
  exists; otherwise it is `possible_hypotheses_only`,
  `dtc_present_no_hypothesis` or `no_confirmed_root_cause`.
- Simulator session tests are labelled `SIMULATED PASS`; no real vehicle values
  are claimed.

## 3. UDS 0x19 ReadDTCInformation and ISO-TP codec audit

The existing `OBD_DIAGNOSTICS_PREP/app/core/uds.mjs` codec was audited against
the Phase 3 diagnostic requirements. The codec is read-only and is not auto-sent
as a live UDS probe.

- **ISO-TP** — `encodeIsoTp` handles single-frame and multi-frame encoding;
  CAN multi-frame reassembly is covered in the protocol tests, including
  `7E8`/`7E9` multiple ECU header isolation without merging payloads across
  ECUs.
- **UDS 0x22 ReadDataByIdentifier** — `encodeReadDataByIdentifier` and
  `decodeUdsResponse` cover positive response and negative response (`0x7F` +
  NRC name).
- **UDS 0x19 ReadDTCInformation request** —
  `encodeReadDtcInformation({subfunction = 0x02, statusMask = 0xff})` returns
  `[0x19, subfunction & 0x7f, statusMask & 0xff]`; the default test expects
  `[0x19, 0x02, 0xff]`.
- **UDS 0x19 positive response** — `parseReadDtcInformation` requires a
  `0x59` response; a `0x7F` response is decoded as a negative response; empty
  or short (< 3 bytes) input returns `ok: false` with
  `Empty or short UDS 0x19 response`; any other service byte returns
  `Expected positive ReadDTCInformation response 0x59`.
- **Supported positive subfunctions** — for `subfunction` `0x02` (and its
  suppress-positive-response form `0x42`), the parser reads 4-byte DTC records
  (3-byte UDS DTC + status byte). For other positive subfunctions it returns
  the `statusAvailabilityMask` with an empty DTC list; it does not claim to
  parse a record format it does not decode.
- **UDS DTC formatting** — `P/C/B/U` system letter + 4 hex digits from the
  24-bit DTC value; status flags exposed are `testFailed` (0x01),
  `pendingDtc` (0x04), `confirmedDtc` (0x08), `testFailedThisOperationCycle`
  (0x40) and `testNotCompletedThisOperationCycle` (0x80).
- **Test evidence** — `protocol.test.mjs` test
  `ISO-TP / UDS codecs encode and decode single and multi-frame payloads`
  covers 0x22 and 0x19 request/positive/negative handling; the 0x19 codec
  carries the note "Codec/test only; a live UDS probe was not necessarily run on
  this vehicle."
- **No live probe** — a physical UDS 0x19/0x22 probe to an ECU was not run in
  this environment; it is **BLOCKED** on real adapter/vehicle support and
  explicit confirmation.

| UDS / advanced item | Status | Evidence |
| --- | --- | --- |
| ISO-TP / UDS codec unit tests (0x22, 0x19, negative response, malformed/short/unsupported) | **PASS (codec tests)** | `protocol.test.mjs`; CI job 157623130829 passed the Node suite. |
| Live physical UDS 0x19 probe | **BLOCKED** | No adapter/vehicle; no physical probe was sent. |
| Live UDS 0x22 probe | **BLOCKED** | No adapter/vehicle; not claimed. |
| Real ECU support confirmation | **BLOCKED** | No real ECU read. |
| UDS snapshot/extended-data parsing beyond 0x02/0x42 | **NOT IMPLEMENTED** | The parser returns the mask and empty DTC list for other positive subfunctions; this is a documented limit, not a failure. |

## 4. Protocol hardening and reconnection (Workstream C)

These are software tests with fake/mock transports and the labelled simulator;
they are not physical ELM327 results.

| Check | Status | Exact evidence |
| --- | --- | --- |
| ECU timeout is explicit | **PASS (software)** | Test `ELM327 reports an ECU timeout explicitly and keeps malformed responses distinguishable`: a no-response transport rejects `elm.send('ATZ', { timeoutMs: 20 })` with `err.code === 'TIMEOUT'` and message containing `within 20 ms`. |
| Partial/malformed/unsupported response handling | **PASS (software)** | Same test: `41 0C 0D` parses as 3 bytes and `decodePid('0C', ...)` returns `value: null`; malformed `41 0C XY` is kept distinguishable; unsupported `61 00` has status `ok` but is not decoded as data. |
| Multiple ECU headers (`7E8`/`7E9`) | **PASS (software)** | Test `multi-frame Mode 09 VIN and CAN framed payloads reassemble without inventing bytes` now also reassembles two ECU headers separately and asserts headers `['7E8','7E9']` and their separate bytes. |
| Reconnect after abrupt adapter loss | **PASS (software)** | `session.test.mjs` test `adapter can reconnect after an abrupt loss but not after an explicit user disconnect`: unexpected loss leaves `lastDisconnect.canReconnect = true`; `reconnect()` produces a fresh connect + fresh ECU read and `lastReconnect.status = 'ok'`. |
| No reconnect after explicit user disconnect | **PASS (software)** | Same test: user disconnect clears the reconnect target, `canReconnect = false`, and `reconnect()` rejects with "No previous connection is available to reconnect." |
| Reconnect is not a stored vehicle profile | **PASS (design/software)** | `reconnect()` reconnects the previous transport and rebuilds the ephemeral session from a fresh ECU read; the log notes it is not restored from a stored vehicle profile. |
| Reconnect attempt bounds | **PASS (software)** | `attempts` is clamped to 1–5 (default 2), `delayMs` to 0–5000 ms; failed attempts set `lastReconnect.status = 'failed'` and emit `reconnect-failed`. |
| Live polling bounded/abrupt loss cleanup | **PASS (SIMULATED PASS)** | `session.test.mjs` live-polling test over repeated cycles with a bounded 120-sample history; abrupt transport loss clears ephemeral data. |
| Mode 04 clear guard + snapshot/re-read | **PASS (SIMULATED PASS)** | `session.test.mjs` Mode 04 test: typed `CLEAR`, connected adapter, voltage >= 12.0 V, stored/pending codes, pre-clear snapshot and a re-read; no auto clear and no claim of repair. |
| Real adapter/vehicle operation | **BLOCKED** | No hardware; see `REAL_HARDWARE_VALIDATION.md`. |

## 5. Status summary

- Advanced evidence classification: **PASS (software)**.
- UDS 0x19 codec audit and tests: **PASS (codec tests)**.
- Protocol timeout/malformed/partial/multiple-ECU handling: **PASS (software)**.
- Reconnect lifecycle: **PASS (software)**.
- Live physical UDS probe / real ECU confirmation: **BLOCKED**.
- Real-vehicle confirmed fault or repair: **BLOCKED** until a user-recorded
  measured test with a vehicle-specific service limit is entered and a real
  adapter/vehicle test is recorded.

See `PHASE3_TEST_REPORT.md` for exact commands, the 35/35 Node test result and
CI job evidence; `KNOWN_LIMITATIONS.md` for the remaining limits.
