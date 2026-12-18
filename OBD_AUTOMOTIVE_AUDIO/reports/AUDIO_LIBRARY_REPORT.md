# AIGAMERIA OBD Automotive Audio Library — Final Report

Generated: 2026-12-18T12:30:22Z
Repository commit SHA at report generation: `ca4be82dbc4fdf96fcdc42b74d3da3d2b67782ba` (uncommitted changes present when generated)

## Verified counts

| Metric | Value |
| --- | --- |
| Stored recordings | 53 |
| SHA-256 verified | 53 |
| SHA-256 pending verification | 0 |
| Quarantined recordings (Phase 1.1 screen) | 5 |
| Retained recordings (not quarantined) | 48 |
| Stored originals size | 36511843 bytes (34.82 MB) |
| Categories populated | 11 / 16 |
| Taxonomy sounds covered | 21 / 175 |
| Fault taxonomy sounds covered | 3 / 84 |
| Waveform previews | 53 |
| Spectrogram previews | 53 |
| Normalized listening copies | 53 |
| Mono analysis copies | 53 |
| Duplicate records | 0 |
| Candidates discovered | 0 |
| Candidates eligible for acquisition | 0 |

## Classification honesty

| Classification | Recordings |
| --- | --- |
| confirmed_fault | 0 |
| suspected_fault | 2 |
| normal_operation | 41 |
| synthetic | 0 |
| unknown | 10 |

No recording is promoted to `confirmed_fault` from a filename. Confirmed faults come only from `data/audio/confirmations.json`, which the discovery and acquisition steps never write.

## Quarantined recordings

| Quarantine reason | Recordings |
| --- | --- |
| automotive_relevance_unverified | 2 |
| lingua_libre_pronunciation | 2 |
| low_level_or_silent | 1 |

| Asset | Title | Quarantine reason | SHA-256 verified |
| --- | --- | --- | --- |
| aud_p1_ia_aporee_71363_83256 | Khitrovskaya Square, Moscow, Russia - Small urban square | automotive_relevance_unverified | yes |
| aud_p1_ia_aporee_71365_83258 | Sokolinaya Gora district, Moscow, Russia - Near railway station | automotive_relevance_unverified | yes |
| aud_p1_wm_fuel_injector | LL-Q7976 (mis)-Wu Xielong-Fuel-injector.wav | lingua_libre_pronunciation | yes |
| aud_p1_wm_lamborghini_countach_exhaust | Lamborghini Countach - engine and exhaust sound (YouTube uYv1l31kgKc).opus | low_level_or_silent | yes |
| aud_p1_wm_wheel_bearing | LL-Q7976 (mis)-Wu Xielong-Wheel-bearing.wav | lingua_libre_pronunciation | yes |

A quarantined recording keeps its original bytes and verified SHA-256 but is not training-ready until a human review clears it.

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
| 04_TRANSMISSION | 3 |
| 05_DRIVETRAIN | 0 |
| 06_BRAKES | 3 |
| 07_SUSPENSION_STEERING | 0 |
| 08_ELECTRICAL | 1 |
| 09_EXHAUST | 8 |
| 10_TURBO_INTAKE | 0 |
| 11_COOLING_HVAC | 0 |
| 12_TIRES_WHEELS | 3 |
| 13_BODY_INTERIOR | 5 |
| 14_WARNING_ALERTS | 4 |
| 15_HYBRID_EV | 0 |
| 16_ENVIRONMENTAL | 1 |

See the other reports in `OBD_AUTOMOTIVE_AUDIO/reports/` for the discovery audit, licence audit, quality report, coverage matrix, missing sounds and dataset readiness.
