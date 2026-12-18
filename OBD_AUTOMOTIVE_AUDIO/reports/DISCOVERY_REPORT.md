# Discovery Report

Generated: 2026-12-18 (initial state; full scripted ledgers are rebuilt by `build_audio_reports.py`)

## Manual discovery completed for this seed

Openverse's audio API (`https://api.openverse.org/v1/audio/`) was queried for car engine, diesel idle, exhaust, brake squeal, door close, turn signal, gear shift, seat belt warning, car horn and related terms with the licence filter `cc0,by,by-sa,pdm`. 42 eligible recordings were downloaded directly from the returned preview URLs. Wikimedia Commons was also queried; CirrusSearch returned a "too busy" error during this session, so the scripted adapter retries it in CI. Openverse's anonymous rate limit was reached after eight queries; the scripted queue rotates across runs with backoff.

## Registered sources

| Source | Method | Auth | Policy |
| --- | --- | --- | --- |
| Openverse audio API | search + direct preview URL | optional token | acquire commercial-use licences only |
| Internet Archive | advancedsearch + metadata API | none | acquire when licenceurl is CC0/CC BY/CC BY-SA/PD; already produced 3 Phase 1 recordings |
| Wikimedia Commons | MediaWiki imageinfo + extmetadata | none | acquire when LicenseShortName permits commercial use; already produced 8 Phase 1 recordings |
| Freesound API v2 | search/text + preview URLs | API key / OAuth2 token | enabled when key is set |
| Hugging Face datasets | datasets API + resolve URL | optional token | dataset-level permissive licence only |
| GitHub repositories | repository search + git tree | optional token | CC0/CC BY/CC BY-SA/Unlicense repository licence only |
| BBC Sound Effects | discovery only | none | RemArc licence is not commercial-use; recorded, not acquired |

## Discovery-only and research sources

| Source | Licence | Why not acquired |
| --- | --- | --- |
| ESC-50 | CC BY-NC 3.0 | non-commercial |
| UrbanSound8K | CC BY-NC 3.0 | non-commercial |
| FSD50K | per-clip Freesound licences | per-clip check required |
| MIMII | CC BY-SA 4.0 | industrial machine sounds, not vehicles |
| Kaggle engine datasets | unknown | licence inspection and Kaggle login required |
| Academic papers | varies | research-only or on-request supplementary audio |

## Scripted discovery

`discover_sounds.py` reads the 175-sound taxonomy, rotates through its query queue using `data/audio/discovery_state.json`, queries each source through its documented public endpoint, filters by licence and keyword match, and writes `data/audio/candidates.json`. No source is bypassed; HTTP 429/5xx responses are retried with backoff and recorded in the run state.
