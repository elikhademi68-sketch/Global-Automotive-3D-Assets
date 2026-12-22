# Known Limitations

> **Phase 4 update (2026-12-22, version 4.0.0):** the generic DTC KB is now
> **3,768 records** (36 base preserved + 3,732 reviewed OBDex P0xx
> generic-range codes with a stated cause; 1 code without a stated cause was
> skipped). It is still a curated generic subset of 9,533 OBDex reviewed
> codes (P 3,704/7,355, B 20/323, C 22/626, U 22/1,229) and the KB JSON is
> 17.65 MB; the published site is 94.7 MB, under the 100 MB limit. Phase 4
> adds multi-provider keyed AI, API-token auth and evidence diagnostics; the
> public backend deployment, live keyed AI result, physical ELM327/vehicle and
> physical Android/iPhone validations remain **BLOCKED**. Residual risks
> (in-memory provider runtime/rate limits, optional API token, tab-memory
> keys, provider error bodies, runner-only container check, no independent
> penetration test) are in
> [PHASE_4_SECURITY_AUDIT.md](PHASE_4_SECURITY_AUDIT.md). Overall status:
> **IMPLEMENTATION COMPLETE / MISSION BLOCKED**. Later limitation items below
> from Phase 3 remain; the "454" figure in item 16 is now historical.

Verified implementation commit: `7cc589d`; merge/browser commit: `b738b84`.
Final CI job (PASS, all steps):
https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/actions/runs/51051099537/job/157623130829
Workflow: `.github/workflows/obd_diagnostics_prep.yml`.

This file lists only limitations that remain after the Phase 3 product work. No
simulator result is presented as real hardware, and no mock AI result is
presented as a live provider result.

## Hardware

1. **Real adapter/vehicle test is not performed.** No OBD adapter or vehicle was
   attached. Hardware validation is **BLOCKED**; the evidence template is
   `not_run`. See `REAL_HARDWARE_VALIDATION.md`.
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
   DID read and 0x19 ReadDTCInformation are tested as code/test fixtures only.
   The 0x19 parser decodes DTC records for positive subfunctions 0x02/0x42 and
   returns the availability mask with an empty DTC list for other positive
   subfunctions; snapshot/extended-data record parsing is not implemented.
   A real probe requires adapter/vehicle support and explicit confirmation.
6. **Mode 04 clear was not sent to a real ECU.** The 12.0 V guard, typed CLEAR
   confirmation, pre-clear snapshot and post-clear read are implemented and
   tested on the simulator only. Permanent codes may remain after a real clear.
7. **No physical fault was confirmed or repaired.** Generic causes stay
   unconfirmed until a user records a measured value and the vehicle-specific
   service limit; no such real measurement exists here.
8. **Reconnection is tested only with fake/mock/simulator transports.** The
   bounded reconnect lifecycle (fresh connect + fresh ECU read, explicit
   disconnect clears the target) is covered in software; a real adapter drop,
   OS-level port loss or BLE/wifi reconnect delay has not been tested on
   hardware.
9. **Timeout/malformed/partial/unsupported response handling is software-tested
   only.** The fake-transport timeout (`TIMEOUT`, 20 ms), 3-byte partial RPM
   payload and malformed/unsupported examples are not proof that every real
   adapter's timing or response format behaves identically.
10. **Multiple ECU-header reassembly (`7E8`/`7E9`) is software-tested only.**
    A real multi-ECU vehicle has not been read.

## Real AI

11. **Live keyless provider result is BLOCKED.** The real Pollinations Classic
    endpoint was reached and returned its own HTTP 400 for the invalid model
    alias `openai/gpt-6-luna:classic`; the default request now uses the live
    catalog name `openai-fast`. The real LLM7.io provider returned HTTP 429
    `quota_exceeded` with retry after 3600 s. No live AI JSON result is
    claimed. No keyed provider live call was made (no `AI_API_KEY`).
12. **Keyless failover is verified only by real failure responses and mock
    upstreams.** The ordered provider list, per-provider failure recording,
    bounded retries, timeout and rate-limit states are covered, but there is no
    successful live failover result yet.
13. **AI quality is not vehicle-verified.** The model only sees the supplied
    evidence and retrieved sources; hypotheses need a user-recorded test and an
    OEM service limit. No OEM-specific AI diagnostic accuracy was measured.
14. **Classification is evidence-based, not a probability.** `CONFIRMED`,
    `STRONGLY_SUPPORTED`, `POSSIBLE` and `INSUFFICIENT_EVIDENCE` come from
    evidence IDs, freeze/live evidence and user confirmation; they are not
    numerical confidence percentages and have not been validated against a
    vehicle.
15. **Free-provider terms/limits can change.** Pollinations Classic is
    best-effort (about one request at a time, about 45 s apart, about 100
    replies a day per IP) and LLM7.io has an anonymous allowance that may
    report `quota_exceeded`. Provider availability can change; the app reports
    that state rather than hiding it. A provider's `Retry-After` may be absent,
    in which case `retryAfterSeconds` is null.

## Online knowledge and references

16. **Generic DTC KB is a curated subset.** It contains 454 generic codes out
    of 9,533 OBDex reviewed codes; it is not complete/OEM-specific and the
    official SAE J2012 text was not accessed. Every generic cause is
    unconfirmed.
17. **OEM/manufacturer-specific knowledge is not licensed/embedded.** Public
    online retrieval is used (NHTSA vPIC, NHTSA recalls, Wikipedia,
    DuckDuckGo; optional Tavily/Brave when keys exist). Provider availability,
    coverage and leakage of citations vary; a failure is shown as a warning and
    no source is invented.
18. **Iran-market compatibility evidence is secondary.** Only 11 of 37 matrix
    vehicles have any evidence, all low applicability, with 0 compatibility
    claims; the fixed 37-vehicle matrix is no longer loaded by the app as
    current vehicle data.
19. **3D component view is visual reference only.** Stored generic assets are
    not a fitment, wiring or physical fault-location claim; no fault location in
    a real vehicle is proven by the model. 16 expected diagnostic components
    have no stored visual asset.
20. **Source/query classification and relevance are heuristic.** Query
    classification uses recorded inputs/patterns (not an LLM); relevance is
    lexical term matching; provider reliability is a fixed provider-type
    classification. These can miss or mislabel sources and are not an accuracy
    benchmark.
21. **Source validation checks metadata, not truth.** `validateSource` checks
    title, HTTPS non-local URL, provider and a parseable retrieval timestamp;
    it does not establish that a page's content is correct or current.
22. **Potential conflicts are not resolved facts.** `detectSourceConflicts`
    compares numeric values for a small set of units (`°C`, kPa, rpm, km/h,
    MPa, bar, psi, V) in similar snippets; it can miss conflicts expressed
    differently or flag a false positive. It reports a verify note only.
23. **Public search snippets are not OEM service documents.** Exact
    manufacturer procedures, licensed standards, torque values and service
    limits require OEM/licensed review. Missing fields are null/`not returned`;
    no specification is guessed.
24. **No online source is claimed when providers fail.** A provider failure or
    rate limit returns a warning with an empty/missing source list.

## Browser and runtime

25. **Browser/runtime limits.** Web Serial is unavailable in the build browser
    and typically in iOS Safari; Web Bluetooth needs Android Chrome/Edge or
    Bluefy; a `ws://` bridge on an HTTPS page is rejected as mixed content. A
    static preview has no `/api/*` server; the product server (or Run/Docker)
    is needed for online AI/retrieval.
26. **Load validation is bounded.** Automated stability covers repeated
    simulator poll cycles with a 120-sample history cap and abrupt transport
    loss; no multi-hour or large user load test was performed. Provider rate
    limits are reported explicitly (`AI_RATE_LIMITED`, `AI_TIMEOUT`).
27. **Consent-only local history is browser-local.** Saved sessions contain a
    snapshot on the device only; they are never uploaded, and the AI key is
    never written into them. Clearing browser storage loses saved history.
28. **No compatibility or repair claim.** OBD compatibility, vehicle-specific
    protocol support and component failure remain unverified until real hardware
    evidence is recorded.

## Security residuals

29. The low-impact residuals in `SECURITY_AUDIT.md` remain: first
    `X-Forwarded-For` value is used for rate limiting; a tab-entered AI key
    lives in page JavaScript memory; the server `AI_API_KEY` can be spent by
    unauthenticated callers of `/api/ai/analyze` within the per-IP limit;
    `window.__obdApp` is exposed for browser verification; CORS is opt-in
    (`CORS_ORIGINS`, same-origin by default, wildcard only if configured); there
    is no product authentication; Action/base-image pinning is tag-level; no
    independent penetration test was run. The provider-health endpoint can
    spend free-provider requests within its rate limit.

## Mobile PWA, install and public backend

30. **Same-origin public backend is not deployed from this environment.**
    The verified public HTTPS URL is a raw.githack app-shell preview; `/api/*`
    and `/ws/health` return 404 there. The top-level `Dockerfile` is ready for
    FreeMilk Publish or any Docker HTTPS host, but no host account/Publish
    action was available here. Static-preview Settings can set an HTTPS API base
    when a separate backend is deployed; the backend must allow the page origin
    in `CORS_ORIGINS`.
31. **Physical Android and iPhone install validation is BLOCKED.** No physical
    Android Chrome device/Home Screen install or physical iPhone Safari/Share →
    Add to Home Screen install was performed. The current phone check is an iOS
    WebKit WebView browser check, not Safari; it reports Service Worker
    **UNSUPPORTED** and no Home Screen install state. The manifest and all four
    icon requests did pass the in-app self-check over HTTPS.
32. **Service Worker registration is not verified in Chrome/Safari.** The
    worker is implemented and its shell/API caching policy is reviewed/tested by
    source checks, but the preview WebView did not expose the API. The cached
    offline app shell is therefore not demonstrated on a real installed PWA;
    live ECU data and online AI/retrieval still need the adapter/network.
33. **Automatic reconnect is verified on the simulator only.** Browser and Node
    tests cover bounded waiting/reconnect, fresh ECU read and explicit-disconnect
    cancellation; no physical adapter drop/OS port loss/BLE or Wi-Fi reconnect
    was tested on hardware.
34. **Provider-side AI block remains.** Pollinations Classic returned HTTP 403
    `Missing Turnstile token` for the server-side anonymous request and LLM7
    returned HTTP 429 `quota_exceeded` (retry 3600 s) during this mission. No
    keyed provider key was available; no live AI JSON result is claimed.
    Free-provider Turnstile/quota/terms can change.
35. **WebSocket health is not an adapter bridge.** `/ws/health` only sends
    server health frames and answers ping; it does not tunnel ELM327 traffic.
    The ELM327 WiFi bridge URL is separate user infrastructure, and BLE in
    Safari still needs Bluefy (when its API is exposed) or a BLE-to-`wss://`
    bridge. No BLE bridge is bundled.
36. **QR code reflects the current page URL.** On the raw.githack preview it
    encodes the static app-shell URL; the backend status next to it says whether
    a backend is reachable. Once published at a same-origin HTTPS URL, the
    in-app QR encodes that URL. The QR is not proof of backend/PWA install
    success.
37. **PWA installability depends on the browser.** Manifest fields, HTTPS,
    icons and a registered Service Worker are browser-dependent; an unsupported
    API is shown as UNSUPPORTED, not PASS. iOS Safari has no install prompt
    event, so the app shows Share → Add to Home Screen instructions.
38. **No large-scale/multi-hour PWA or provider-load test was run.** The
    provider probes are tiny real requests with a 12/min per-IP limit; they are
    not a diagnostic AI result and do not prove provider capacity.
