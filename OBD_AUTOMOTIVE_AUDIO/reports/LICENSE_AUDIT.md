# Licence Audit

Generated: 2026-12-18 (initial seed state)

## Stored recordings by licence

| Licence | Recordings | Commercial use |
| --- | ---: | --- |
| CC0-1.0 | 29 | yes |
| CC-BY-4.0 | 11 | yes, attribution required |
| CC-BY-3.0 | 9 | yes, attribution required |
| CC-BY-SA-4.0 | 2 | yes, attribution and share-alike required for adaptations |
| Public-Domain (Mark 1.0) | 2 | yes |

All 53 stored recordings are on commercial-use-compatible licences. No paywall or authentication was bypassed: Openverse preview URLs were fetched publicly, and the 11 Phase 1 files came from public Internet Archive and Wikimedia Commons downloads.

## Attribution

- Attribution-required recordings: 22 (11 CC BY 4.0 + 9 CC BY 3.0 + 2 CC BY-SA 4.0).
- Missing attribution text: 0.
- Full lines for every recording are in `ATTRIBUTION.md`.

## Notes and corrections

- The Phase 1 metadata for the six Wikimedia Commons exhaust videos labelled `licence: CC-BY-4.0` but cited `LicenseShortName='CC BY 3.0'`; this manifest records the source evidence's **CC-BY-3.0** and its 3.0 licence URL.
- The two Lingua Libre WAV files (`LL-Q7976 ... Fuel-injector.wav`, `LL-Q7976 ... Wheel-bearing.wav`) are **CC BY-SA 4.0** per extmetadata; they are kept as `unknown` classification, not as faults.
- Freesound originals are CC0/CC BY as recorded on Freesound; the acquired files are public MP3 previews (about 128 kbit/s) from the Freesound CDN, which are transcodes of the original uploads. The original licence and attribution travel with the recording.

## Candidate rejections

The acquisition pipeline rejects candidates whose licence is unknown, NC, ND or RemArc; those candidates remain in `data/audio/candidates.json` with the rejection reason recorded. No unlicensed file is stored.
