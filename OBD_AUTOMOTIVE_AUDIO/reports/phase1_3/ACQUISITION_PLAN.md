# Phase 1.3 — Acquisition Plan (Not Started)

Discovery is complete; **acquisition has not started**. The plan below is ready for approval and is bounded to the discovered candidates.

## Exact candidate counts

| Bucket | Count |
| --- | ---: |
| Total inspected | 35 |
| Acquisition-eligible | **11** |
| Deferred / rejected | 24 |
| Eligible for the five missing categories | **10** |
| Eligible for fault coverage (existing 04 category) | **1** |
| Eligible CC0 | 5 |
| Eligible CC BY 3.0 (attribution required) | 6 |
| Eligible for 05_DRIVETRAIN | **0** |

After the planned acquisition of **11** recordings: stored originals 53 → **64**; categories populated 11 → **15/16**; existing taxonomy sounds covered 21 → **27/175**; with the 3 proposed taxonomy additions, **30/178**; fault sounds covered 3 → **5/84**; suspected_fault 2 → **4**; confirmed_fault remains **0**; quarantined count unchanged at 5 unless the QA screen quarantines a new candidate.

## Step-by-step plan

1. **Approve the three taxonomy additions** (or reject them and remap the two turbocharged engine recordings and the Citroën BX recording):
   - `suspension_height_adjustment` → `07_SUSPENSION_STEERING/Active_Suspension/Normal_Operation`
   - `turbocharged_engine_operation` → `10_TURBO_INTAKE/Turbo_Normal/Acceleration`
   - `hybrid_engine_exhaust` → `15_HYBRID_EV/Hybrid_Powertrain/Normal_Operation`
2. **Protect the baseline**: verify the 53 existing files and their SHA-256 values before any write; never overwrite, replace or delete an original.
3. **Acquire exactly the 11 eligible candidates** from `manifests/phase1_3_candidates.json`:
   - Batch A (CC0, 5): p13_fs_86234, p13_fs_431817, p13_fs_431842, p13_fs_50901, p13_fs_481675.
   - Batch B (CC BY 3.0, 6): p13_wm_citroen_bx_suspension, p13_wm_peugeot_406_turbo_blowoff, p13_wm_fiat_coupe_turbo, p13_wm_ford_mondeo_turbo, p13_wm_renault_zoe_pedestrian, p13_wm_bmw_i8_exhaust.
   - For p13_fs_481675, prefer the HD preview URL resolved through the Freesound API; the confirmed discovery URL is the `-lq.mp3` preview. Record the actual URL used.
4. **Per file**: reject empty/corrupt/oversized files; compute SHA-256; parse real format, codec, duration, sample rate, channels and bit depth; check exact and perceptual duplicates; generate waveform/spectrogram previews, 48 kHz FLAC normalized listening copy and 16 kHz mono WAV analysis copy; keep original bytes untouched.
5. **Labels**: `normal_operation` for the 9 non-fault candidates; `suspected_fault` for p13_fs_86234 (suspension_creaking) and p13_fs_481675 (gear_grinding); `fault_type` set accordingly; no `confirmed_fault`.
6. **Attribution**: write attribution lines for all 6 CC BY 3.0 candidates (Commons artists and URLs); keep the “License review needed (audio)” flag on the four flagged Commons files until reviewed.
7. **Validation and reports**: run `validate_audio_repo.py --require-reports`, `tests.test_audio_library`, duplicate/licence audit, coverage matrix, missing-sounds report and dataset readiness report; confirm 53 originals still match their recorded SHA-256; report the exact new manifest count and new coverage.
8. **Do not acquire** the 24 deferred/rejected entries or any Internet Archive item with unknown licence.

## 05_DRIVETRAIN follow-up (outside this 11-file acquisition)

0 drivetrain candidates were found. A separate discovery pass should use API tokens and the query set: `differential whine`, `differential noise`, `driveshaft vibration`, `driveshaft noise`, `CV joint clicking`, `transfer case noise`, `axle whine`; if still empty, inspect Freesound vehicle packs and academic/gated libraries and record them as discovery-only. Do not substitute unrelated engine or exhaust recordings for drivetrain coverage.

## Rate limits and controls

Openverse anonymous quota, Freesound HTML throttling and Wikimedia CirrusSearch busy errors affected discovery. The acquisition/discovery run should be spaced (existing rate limiter/backoff) with optional `OPENVERSE_ACCESS_TOKEN` / `FREESOUND_API_KEY`; no large campaign is planned — only 11 files.
