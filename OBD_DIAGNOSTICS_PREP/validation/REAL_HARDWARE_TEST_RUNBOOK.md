# Real OBD adapter and vehicle test runbook

Status: **NOT YET PERFORMED in this build environment.** No OBD adapter or
vehicle is attached to the phone/build host used for this change. Automated
tests, server mock tests and the labelled simulator are not a substitute for
this test. A simulator run must be recorded as `simulator_only`, never as
hardware validation.

## What is needed

- A real OBD-II adapter supported by the browser:
  - USB/serial ELM327 on Chrome, Edge or Android Chrome (Web Serial), or
  - Bluetooth LE ELM327 on Android Chrome, Edge or Bluefy (Web Bluetooth), or
  - an ELM327 WiFi adapter behind a `wss://` WebSocket bridge (a `ws://`
    bridge is blocked on an HTTPS page by mixed-content rules).
- A vehicle with a working OBD-II port and the ignition in the position
  required for OBD communication (engine running if the procedure needs live
  data; otherwise ignition on, engine off, as the OEM procedure allows).
- A network connection and, for online AI, an OpenAI-compatible API key (entered
  in Settings for this tab, or set as `AI_API_KEY` on the server). Online VIN
  decoding and knowledge retrieval need only the server and network.
- The product server running (Docker `Dockerfile` or
  `node OBD_DIAGNOSTICS_PREP/app/server.mjs`). A static-only preview cannot
  reach `/api/*`.

If the in-app browser does not expose Web Serial or Web Bluetooth, open the
published product URL in Chrome/Edge (desktop or Android) with the adapter
attached. A browser without the API shows an explicit "not available" state;
that is not a failed adapter test.

## Steps that must be recorded

1. **Open the product and check the server state.** Home → Reference data &
   server should show the server reachable. If AI has no key, record
   `AI key missing` (do not invent an AI result).
2. **Connect a real adapter.** Home → choose Web Serial, Web Bluetooth or the
   WebSocket bridge. Record: browser, transport, adapter identity from `ATI`,
   `ATDPN` raw protocol value, protocol name, battery voltage from `ATRV`, and
   the time. If the adapter does not connect, record the exact error code and
   stop; a simulator run does not qualify.
3. **Verify ECU identity.** Vehicle screen: record whether VIN was returned by
   Mode 09 PID 02; record CALID, CVN and ECU name if returned. Press "Decode
   VIN online (NHTSA vPIC)" and record the decoded values, source URL and
   retrieval time, or the exact error.
4. **Verify DTC reads.** Commands → "Read DTCs + freeze frames now". Record
   each of stored/pending/permanent status and codes. `NO DATA` is recorded as
   unknown/unsupported, not as zero. Record whether a freeze frame was
   returned and which PIDs it contained.
5. **Verify live data.** Live screen: record supported PID count, at least one
   fresh value with unit and sample count, and any `NO DATA` / stale PID.
   Do not record a stale or unsupported value as zero.
6. **Verify online retrieval.** AI screen → "Retrieve online technical
   sources". Record the provider list, number of sources and each source URL
   and retrieval time; if offline, record `online: false` and the warnings.
7. **Verify online AI.** AI screen → "Analyse with online AI". Record whether
   it returned, provider/model/time, hypothesis count, and whether any cause
   was confirmed. A hypothesis must stay `possible — not confirmed` unless a
   user-recorded measured test was entered on the Recheck screen. Record the
   exact error if the key is missing or the provider is unavailable.
8. **Verify guarded commands.** If a clear is appropriate, Commands → "Clear
   DTCs (Mode 04)…". Record voltage, typed confirmation, pre-clear codes,
   post-clear stored/pending/permanent codes, and whether permanent codes
   remained. Remember: clearing is not a repair.
9. **Verify recheck and confirmation.** Recheck → "Run post-repair recheck";
   record before/after codes. If a real measured test was performed (for
   example compression, smoke test, resistance measurement), enter its title,
   measured value, unit and the service limit on the Recheck form. Record the
   result as user-recorded, not as an app measurement.
10. **Export the session report.** Session Report → Download JSON and Markdown.
    Record the file names and the report's `hardwareValidation` block.

## Pass criteria for hardware validation

Record `passed` only when all of the following are true in one real-transport
session (not the simulator):

- transport kind is `webserial`, `bluetooth` or `wsbridge`;
- the adapter answered `ATI` and `ATDPN` (protocol detected or explicitly
  unsupported);
- battery voltage was read;
- Mode 09 identity was requested and its result recorded (VIN may be
  unavailable; the absence is recorded, not guessed);
- Mode 03 and at least one of Mode 07/0A were requested and their status
  recorded (NO DATA is allowed and must be labelled, not converted to zero);
- at least one supported Mode 01 live PID returned a fresh numeric sample;
- online retrieval and online AI each returned a real result or an explicit
  failure (missing key/offline is a recorded result, not a fabricated one);
- the exported report's `hardwareValidation.status` is
  `recorded_in_this_session`, with `isSimulator: false`.

If any item is missing, record the session as incomplete and list the exact
gap. Do not mark hardware validation passed.

## Evidence file

Copy [`hardware_validation_evidence.template.json`](hardware_validation_evidence.template.json)
to `hardware_validation_evidence.json` only after the real run and fill it from
the exported report and notes. The template itself is not evidence. Never put
the AI API key in the evidence file, screenshots or commit.
