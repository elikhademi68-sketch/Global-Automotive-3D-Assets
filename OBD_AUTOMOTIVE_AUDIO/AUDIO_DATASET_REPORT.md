# OBD Automotive Audio — dataset report

Generated from the committed manifest and files by `OBD_AUTOMOTIVE_AUDIO/tools/audio_qa.py`.

| Measure | Value |
| --- | ---: |
| Stored recordings (valid files in the manifest) | 58 |
| Validated recordings (`--check` + audio content screen) | 53 |
| Accepted recordings (retained, licence verified) | 53 |
| Quarantined recordings (not training-ready) | 5 |
| Rejected candidates (last run) | 5 |
| Failed downloads (last run, transient) | 0 |
| HTTP 429 retries (last run) | 0 |
| Pending human reviews | 22 |

## Rules

- A discovered candidate is never counted as an acquired recording.
- A quarantined file keeps its bytes and is not counted as training-ready.
- A transient download failure is recorded in `download_failures.json` and never stops QA or the tests.
- All figures are recomputed from the committed manifest; no Phase 1 figure is carried over.

## Last acquisition run

- acquired: 7 · duplicates: 2 · rejected: 5 · failed downloads: 0 · pruned: 2
