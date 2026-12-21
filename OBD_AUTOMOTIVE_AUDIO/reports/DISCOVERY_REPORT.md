# Discovery Report

Generated: 2026-12-21T18:44:04Z

## Registry

| Source | Adapter | Auth | Commercial-use policy | Notes |
| --- | --- | --- | --- | --- |
| Openverse audio index (aggregates Freesound, Jamendo, Wikimedia and others) | openverse | none | commercial-use-compatible licences only | Returns a direct preview URL (cdn.freesound.org for Freesound recordings) plus alt_files. The direct URL is fetched only when the licence is commercial-use compatible. Original lossless files on Freesound need OAuth; the acquire script can use FREESOUND_ACCESS_TOKEN when present. |
| Freesound API v2 | freesound | required (optional env) | commercial-use-compatible licences only | Enabled automatically when FREESOUND_API_KEY is set. Uses the public preview URLs returned by the API; original download endpoints require OAuth2. Licences are mapped from Freesound's names to CC identifiers. |
| Internet Archive audio collection | internet_archive | none | commercial-use-compatible licences only | Only items whose metadata names a commercial-use-compatible licence are acquired. Files are checked for WAV/FLAC/OGG/MP3 formats and the 25 MB per-file limit. |
| Wikimedia Commons audio files | wikimedia | none | commercial-use-compatible licences only | Uses the imageinfo extmetadata licence fields. Files with NC/ND licences remain candidates but are not acquired. |
| GitHub repositories with automotive sound datasets | github | none | commercial-use-compatible licences only | Only repositories whose GitHub licence metadata is a permissive licence (CC0, CC-BY, CC-BY-SA, Unlicense) are acquisition-eligible; MIT/Apache audio is recorded as discovery-only because the repository licence may cover code only. Audio files are selected from the git tree and capped at 25 MB. |
| Hugging Face audio datasets | huggingface | none | commercial-use-compatible licences only | Datasets with a known permissive licence are inspected for audio files; per-clip licences are not assumed when the dataset card gives only a dataset-level licence, so candidates are labelled 'suspected' and require review before fault use. |
| BBC Sound Effects (bbcrewind.co.uk) | discovery_only | none | discovery-only | The BBC Sound Effects library uses the RemArc licence: personal, educational and research use; commercial use is not permitted without a separate licence. It is recorded as a discovery-only source and its audio is not acquired into this commercially usable library. |

## Discovery runs

No discovery run has been recorded yet. Run `discover_sounds.py` or the audio workflow to start the rotating query queue.

## Candidate pool

| Metric | Value |
| --- | --- |
| Candidates stored | 0 |
| Eligible for acquisition | 0 |
| Queries in rotation state | 0 |

| Candidate source | Candidates |
| --- | --- |

## Discovery-only and research sources

| Source | Licence | Why not acquired |
| --- | --- | --- |
| ESC-50 environmental sound classification dataset | CC-BY-NC-3.0 | discovery-only (non-commercial licence) |
| UrbanSound8K | CC-BY-NC-3.0 | discovery-only (non-commercial licence) |
| FSD50K (Freesound Dataset 50K) | per-clip Freesound licences; dataset metadata CC-BY-4.0 | pointer to Freesound clips; each clip must be checked against its own licence |
| MIMII industrial machine sound dataset | CC-BY-SA-4.0 | not acquired as automotive; documented for anomaly-detection reference only |
| Engine and vehicle sound datasets published on Kaggle | unknown until each dataset page is inspected | discovery-only pending licence inspection; requires Kaggle authentication |
| University and automotive-engineering research publications | varies by paper, repository and supplementary dataset | discovery-only pending explicit commercial-use licence |

The BBC Sound Effects library is accessed for discovery only because the RemArc licence is not commercial-use compatible. Academic, Kaggle and non-commercial datasets remain inspection sources until a commercial-use licence is documented.
