# OBD Automotive Audio — licence audit

Generated from `MANIFEST.json` and `SOURCE_LEDGER.json`. A licence is recorded only from the source's own record.

| Licence | Recordings |
| --- | ---: |
| CC-BY-4.0 | 7 |
| CC0-1.0 | 2 |
| Public-Domain | 2 |
| CC-BY-SA-4.0 | 1 |

## Sources

### internet_archive

- Method: advancedsearch + metadata API
- Licence availability: CC0 1.0, CC BY (2.0-4.0), Public Domain (source licenseurl)
- Restrictions: none for public items; licence must be CC0/CC BY/Public Domain
- Queries: 18 · accessible recordings: 20 · downloadable: 6

### wikimedia_commons

- Method: MediaWiki API (search + imageinfo extmetadata)
- Licence availability: CC0, CC BY, Public domain (per-file extmetadata)
- Restrictions: only files whose own LicenseShortName is CC0/CC BY/Public domain are accepted
- Queries: 18 · accessible recordings: 8 · downloadable: 6

### huggingface_datasets

- Method: datasets search API + tree API
- Licence availability: cc0-1.0, cc-by-4.0, cc-by-sa-4.0 tags only
- Restrictions: only datasets tagged audio with a cc0-1.0/cc-by-4.0 licence tag and not gated
- Queries: 8 · accessible recordings: 0 · downloadable: 0

### github

- Method: GitHub repository search + git tree + raw download
- Licence availability: CC0-1.0 repository licence only
- Restrictions: only repositories whose detected licence is CC0-1.0 are accepted
- Queries: 10 · accessible recordings: 0 · downloadable: 0

### freesound

- Method: Freesound API v2 (search/text) + HQ preview MP3
- Licence availability: CC0 1.0 and CC BY 4.0 per sound (field 'license')
- Restrictions: API v2 requires an authentication token; the HQ preview MP3 on cdn.freesound.org is openly served
- Queries: 1 · accessible recordings: 0 · downloadable: 0
- Note: Freesound API v2 without a token: HTTP 401 (401 = credentials required)

### bbc_sound_effects

- Method: public site probe only (no file acquired)
- Licence availability: RemArc licence (personal, educational and research use); commercial use is not clearly granted by that licence
- Restrictions: the terms page is not machine-readable (JavaScript-rendered) and commercial use is not granted by the published licence; no BBC recording is acquired until the licence is verified
- Queries: 1 · accessible recordings: None · downloadable: None

## Unverified licences

These files were already present in the audio folder when this pipeline ran. Their Freesound id is visible in the file name only, so no licence was verified from the source and they are not counted as licence-approved.

