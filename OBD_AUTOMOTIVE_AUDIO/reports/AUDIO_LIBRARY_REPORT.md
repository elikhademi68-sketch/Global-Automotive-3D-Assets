# AIGAMERIA OBD Automotive Audio Library — Final Report

Generated: 2026-12-18T15:07:14Z
Repository commit SHA at report generation: `bc936720d79dc2baf862fcface64eefbc318af4f` (uncommitted changes present when generated)

## Verified counts

| Metric | Value |
| --- | --- |
| Stored recordings | 64 |
| SHA-256 verified | 64 |
| SHA-256 pending verification | 0 |
| Stored originals size | 45039089 bytes (42.95 MB) |
| Categories populated | 15 / 16 |
| Taxonomy sounds covered | 30 / 178 |
| Fault taxonomy sounds covered | 5 / 84 |
| Waveform previews | 64 |
| Spectrogram previews | 64 |
| Normalized listening copies | 64 |
| Mono analysis copies | 64 |
| Duplicate records | 0 |
| Candidates discovered | 0 |
| Candidates eligible for acquisition | 0 |

## Classification honesty

| Classification | Recordings |
| --- | --- |
| confirmed_fault | 0 |
| suspected_fault | 4 |
| normal_operation | 50 |
| synthetic | 0 |
| unknown | 10 |

No recording is promoted to `confirmed_fault` from a filename. Confirmed faults come only from `data/audio/confirmations.json`, which the discovery and acquisition steps never write.

## Repository location and verification

- Audio assets: `OBD_AUTOMOTIVE_AUDIO/`
- Master manifest: `OBD_AUTOMOTIVE_AUDIO/manifests/audio_manifest.json`
- Per-asset metadata records: `OBD_AUTOMOTIVE_AUDIO/manifests/records/`
- Acquisition state and candidate cache: `data/audio/`
- Discovery sources: `07_TOOLS_AND_CONVERSION/Audio/audio_sources.json`

The workflow `.github/workflows/audio_acquire.yml` runs `acquire_sounds.py --verify-existing`, discovery, acquisition, validation and this report builder on GitHub Actions, so missing hashes and preview images are computed and committed when the repository runs in CI.

## Coverage summary

| Category | Recordings |
| --- | --- |
| 01_ENGINE_NORMAL | 23 |
| 02_ENGINE_FAILURES | 1 |
| 03_ENGINE_COMPONENTS | 1 |
| 04_TRANSMISSION | 4 |
| 05_DRIVETRAIN | 0 |
| 06_BRAKES | 3 |
| 07_SUSPENSION_STEERING | 2 |
| 08_ELECTRICAL | 1 |
| 09_EXHAUST | 8 |
| 10_TURBO_INTAKE | 3 |
| 11_COOLING_HVAC | 3 |
| 12_TIRES_WHEELS | 3 |
| 13_BODY_INTERIOR | 5 |
| 14_WARNING_ALERTS | 4 |
| 15_HYBRID_EV | 2 |
| 16_ENVIRONMENTAL | 1 |

See the other reports in `OBD_AUTOMOTIVE_AUDIO/reports/` for the discovery audit, licence audit, quality report, coverage matrix, missing sounds and dataset readiness.
