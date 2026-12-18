# Dataset Readiness Report

Generated: 2026-12-18 (initial seed state)

No model has been trained. This report measures whether the collected audio is usable for future sound classification, anomaly detection, engine/component fault recognition and audio similarity search.

## Class distribution

| Class | Recordings | Share |
| --- | ---: | ---: |
| normal_operation | 41 | 77.4% |
| suspected_fault | 2 | 3.8% |
| confirmed_fault | 0 | 0.0% |
| unknown | 10 | 18.9% |
| synthetic_sound | 0 | 0.0% |

## Normal vs abnormal

- Normal operating recordings: 41.
- Suspected / confirmed abnormal recordings: 2 (one false start, one brake squeal).
- Unknown / unlabelled: 10 (including two Lingua Libre pronunciation files).
- Synthetic / recreated: 0; no synthetic sounds are mixed into the real recordings.

## Fault category coverage

3 of 84 fault taxonomy sounds have any recording; only 2 are labelled `suspected_fault`, and 0 are `confirmed_fault`. This is the largest readiness gap for anomaly detection: the dataset is strong on engine/exhaust/idle normal audio and weak on fault audio.

## Vehicle coverage

- 14 makes and about 16 models are named in source titles or tags (Renault, Maserati, Jaguar, Opel, Ford, Toyota, Volkswagen, Subaru, Honda, Mitsubishi, BMW, Lamborghini, Kia, Porsche).
- Most recordings have `vehicle_make`/`vehicle_model` null because the source does not identify the vehicle; no identity is invented.
- Engine types are present only where the source states them (diesel, petrol, electric); otherwise null.

## Recording quality

- 2 lossless WAV files (the two Lingua Libre pronunciation files); 6 OGG Opus and 45 MP3 previews.
- 27 recordings have a verified SHA-256; 26 are pending the first CI verification pass.
- 11 recordings have waveform and spectrogram previews; 11 have no preview yet; 0 have normalized/mono derivatives yet.
- Freesound MP3s are transcoded 128 kbit/s previews, not lossless originals.

## Metadata completeness

- Required fields exist for every record.
- `rpm_range`, `microphone_distance` and usually `model_year` remain null because sources do not state them.
- Verified SHA-256, waveform/spectrogram previews and normalized/mono copies are filled by the workflow.

## Duplicate and licence reports

- Duplicate records: 0; exact SHA-256 and perceptual duplicate checks are implemented.
- All 53 recordings are on commercial-use-compatible licences: CC0 29, CC BY 4.0 11, CC BY 3.0 9, CC BY-SA 4.0 2, Public Domain 2.
- Attribution is present for all 22 attribution-required recordings.

## Missing categories

`05_DRIVETRAIN`, `07_SUSPENSION_STEERING`, `10_TURBO_INTAKE`, `11_COOLING_HVAC`, `15_HYBRID_EV` have no recordings yet. See `MISSING_SOUNDS.md`.
