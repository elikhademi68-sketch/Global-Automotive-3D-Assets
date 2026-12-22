# Known Limitations

Commit verified by CI: `71569d4`.
CI job: https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51041037748/job/157588977585

This file lists only limitations that remain after the final product work. No
simulator result is presented as real hardware, and no mock AI result is
presented as a live provider result.

## Hardware

1. **Real adapter/vehicle test is not performed.** No OBD adapter or vehicle was
   attached. The report shows `hardwareValidation: no_real_connection` or
   `simulator_only`; the evidence template is `not_run`.
2. **ELM327 variants have not been tested physically.** The parser and command
   layer cover the documented AT commands, protocols and ISO-TP forms, but clone
   behaviour, unusual adapters and voltage/baud/flow-control differences remain
   untested in hardware.
3. **Web Serial / Web Bluetooth actual adapters were not exercised.** Their
   browser APIs and error paths are covered with mocks; the build browser had
   neither hardware API available and said so. The WebSocket bridge was not
   connected to a real ELM327 WiFi device.
4. **No real VIN/CALID/CVN/ECU name, PID bitmap, DTC, freeze frame or live
   sample has been read from a vehicle.** Mode 09 identity can be unavailable
   on some ECUs; the app records that instead of inventing a VIN.
5. **Live UDS probe was not run.** The ISO-TP/UDS codec, Mode 09, Mode 0x22
   DID read and 0x19 ReadDTCInformation are tested as code only. A real probe
   requires adapter/vehicle support and explicit confirmation.
6. **Mode 04 clear was not sent to a real ECU.** The 12.0 V guard, typed CLEAR
   confirmation, pre-clear snapshot and post-clear read are implemented and
   tested on the simulator only. Permanent codes may remain after a real clear.
7. **No physical fault was confirmed or repaired.** Generic causes stay
   `possible — not confirmed` until a user records a measured value and the
   vehicle-specific service limit; no such real measurement exists here.

## Real AI

8. **Live keyless provider result is BLOCKED.** The real Pollinations Classic
   endpoint was reached by CI (`live_online_check.mjs`) but returned HTTP 400
   for its own invalid model alias `openai/gpt-6-luna:classic`. No live AI JSON
   result is claimed.
9. **No keyed provider live call was made.** No `AI_API_KEY` is available on
   this runner. `AI_KEY_MISSING`, timeout, rate-limit, invalid JSON, upstream
   HTTP error, body size, key non-echo and output shape are covered with
   deterministic mock providers (clearly labelled as mocks).
10. **AI quality is not vehicle-verified.** The model only sees the supplied
    evidence and retrieved sources; hypotheses need a user-recorded test and an
    OEM service limit. No OEM-specific AI diagnostic accuracy was measured.

## Online knowledge and references

11. **Generic DTC KB is a curated subset.** It contains 454 generic codes out of
    9,533 OBDex reviewed codes; it is not complete/OEM-specific and the
    official SAE J2012 text was not accessed. Every generic cause is unconfirmed.
12. **OEM/manufacturer-specific knowledge is not licensed/embedded.** Public
    online retrieval is used (NHTSA vPIC, NHTSA recalls, Wikipedia,
    DuckDuckGo; optional Tavily/Brave when keys exist). Provider availability,
    coverage and leakage of citations vary; a failure is shown as a warning and
    no source is invented.
13. **Iran-market compatibility evidence is secondary.** Only 11 of 37 matrix
    vehicles have any evidence, all low applicability, with 0 compatibility
    claims; the fixed 37-vehicle matrix is no longer loaded by the app as
    current vehicle data.
14. **3D component view is visual reference only.** Stored generic assets are
    not a fitment, wiring or physical fault-location claim; no fault location in
    a real vehicle is proven by the model. 16 expected diagnostic components
    have no stored visual asset.
15. **Browser/runtime limits.** Web Serial is unavailable in the build browser
    and typically in iOS Safari; Web Bluetooth needs Android Chrome/Edge or
    Bluefy; a `ws://` bridge on an HTTPS page is rejected as mixed content.
    A static preview has no `/api/*` server; Run (Docker) is needed for online
    AI/retrieval.
16. **Load validation is bounded.** Automated stability covers 130 simulator
    poll cycles with a 120-sample history cap and abrupt transport loss; no
    multi-hour or large user load test was performed. Provider rate limits are
    reported explicitly (`AI_RATE_LIMITED`, `Retry-After`).
17. **Consent-only local history is browser-local.** Saved sessions contain a
    snapshot on the device only; they are never uploaded, and the AI key is
    never written into them. Clearing browser storage loses saved history.
18. **No compatibility or repair claim.** OBD compatibility, vehicle-specific
    protocol support and component failure remain unverified until real hardware
    evidence is recorded.
