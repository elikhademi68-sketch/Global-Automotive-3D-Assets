# Phase 1.2 Verification Record

Verified by `.github/workflows/audio_acquire.yml` on commit `8605abbbdc3f6e067cbde5998eb0b8fba468cfa1` (run 50292452733, audio job 155125741808, success, 1m 05s).

## Counts from the committed manifest

| Measure | Result |
| --- | ---: |
| Stored recordings | 53 |
| Verified SHA-256 | 53 |
| Pending SHA-256 | 0 |
| Quarantined recordings | 0 |
| Normal operation | 41 |
| Suspected fault | 2 |
| Confirmed fault | 0 |
| Unknown | 10 |
| Synthetic / recreated | 0 |
| Exact or perceptual duplicates | 0 |
| Waveform previews | 53 |
| Spectrogram previews | 53 |
| Normalized listening copies (48 kHz FLAC) | 53 |
| Mono 16 kHz analysis copies | 53 |
| Attribution-required recordings | 22 |
| Missing attribution text | 0 |

All 53 originals keep their original bytes (36,511,843 bytes, 34.82 MB). The 26 previously pending SHA-256 values were computed from the files and matched against the manifest; the 27 already verified values were re-checked. Licences: CC0 29, CC BY 4.0 11, CC BY 3.0 9, CC BY-SA 4.0 2, Public Domain 2 — all commercial-use compatible.

## Classification evidence

- 2 `suspected_fault`: `aud_fs_478593` (false start) and `aud_fs_82321` (squeaky brakes).
- 0 `confirmed_fault`: no source states a diagnosis; no filename/tag is treated as confirmation.
- 10 `unknown`: includes the two Lingua Libre pronunciation WAV files, which remain `unknown` and not faults.
- 41 `normal_operation`.

## Duplicates

Exact SHA-256 duplicates: 0. Perceptual duplicates above the 0.985 cosine threshold: 0.

## Coverage gaps

11 of 16 categories populated. Missing categories: `05_DRIVETRAIN`, `07_SUSPENSION_STEERING`, `10_TURBO_INTAKE`, `11_COOLING_HVAC`, `15_HYBRID_EV`. 21 of 175 taxonomy sounds covered; 3 of 84 fault sounds have any recording (2 suspected, 1 pronunciation recording classified unknown). Full lists are in `MISSING_SOUNDS.md` and `COVERAGE_MATRIX.md`.

## Separate, unrelated failures

The shared `Validate assets` workflow on the same commit fails in tests outside the expanded audio library: `test_acquisition_engine` (GitHub download count 17 vs 18), `test_audio_phase11` (Phase 1.1 QA reports not yet generated), and two `test_vehicle_collection` Passat GLB checks. The audio workflow's own validation and `tests.test_audio_library` passed; no Garage or Collection code was changed here.
