# OBD Automotive Audio — Phase 1: real sound dataset acquisition

A dedicated audio tree inside this repository for **real automotive audio
recordings** used by a future AI-powered OBD-II diagnostic platform. Only automotive
audio recordings are counted here: no 3D model, image, workshop equipment or
generic sound effect is part of the recording counts.

## Layout

```
OBD_AUTOMOTIVE_AUDIO/
├── recordings/<category>/<label>/<recording_id>/
│   ├── <audio file>          (original bytes, never re-encoded)
│   └── metadata.json         (source, licence, probe values, label evidence, SHA-256)
├── previews/                 (<recording_id>_waveform.png, <recording_id>_spectrogram.png)
├── MANIFEST.json             master audio manifest (generated)
├── SOURCE_LEDGER.json        discovery ledger per source: queries, results, restrictions (generated)
├── LICENSE_AUDIT.md          licence audit (generated)
├── AUDIO_QUALITY_REPORT.md   audio quality report (generated)
├── COVERAGE_MATRIX.md        category × label coverage (generated)
├── MISSING_DATA.md           missing-data report (generated)
└── tools/
    ├── audio_probe.py        stdlib audio parser (WAV, MP3, FLAC, OGG; M4A recognised)
    └── audio_acquire.py      discovery → download → verify → index → reports (stdlib only)
```

## Expanded automotive sound library (Phase 2 layer)

An expanded, taxonomy-driven layer sits alongside the Phase 1 pipeline and
shares the same audio tree:

```
OBD_AUTOMOTIVE_AUDIO/
├── 01_ENGINE_NORMAL/ … 16_ENVIRONMENTAL/   numbered categories, Component/Condition/recording.mp3
├── 17_PROCESSED_AUDIO/                     normalized listening copies and mono 16 kHz analysis copies
├── 18_WAVEFORMS/ 19_SPECTROGRAMS/          PNG waveform previews; 19_ spectrogram PNGs are rendered on demand (not stored: they would push the published site over the 100 MB limit)
├── manifests/
│   ├── taxonomy.json                       175 sounds in 16 categories, with search queries and folders
│   ├── audio_manifest.json                 master manifest (schema in the report builder)
│   ├── phase1_recordings.json              Phase 1 recordings mapped conservatively into this schema
│   ├── records/<asset_id>.json             per-recording metadata (generated)
│   └── audio_manifest.csv                  spreadsheet view (generated)
└── reports/
    ├── AUDIO_LIBRARY_REPORT.md             final report with commit SHA and verified counts
    ├── DISCOVERY_REPORT.md                 source discovery audit
    ├── LICENSE_AUDIT.md  ATTRIBUTION.md    per-recording licence evidence and attribution lines
    ├── QUALITY_REPORT.md                   format, rate, channels, size, hash and metadata fill report
    ├── COVERAGE_MATRIX.md  MISSING_SOUNDS.md
    ├── DATASET_READINESS.md                class distribution, fault coverage, readiness for ML
    └── DUPLICATES_REPORT.md  STORAGE_DECISION.md
```

Tools live in `07_TOOLS_AND_CONVERSION/Audio/`:

| Tool | Purpose |
| --- | --- |
| `audio_common.py` | paths, licence normalisation, hashing, MP3/WAV/ffprobe parsing, fingerprints, waveform/spectrogram rendering |
| `discover_sounds.py` | rotating taxonomy query queue across Openverse, Freesound, Internet Archive, Wikimedia, GitHub, Hugging Face; licence filter; retry/backoff; candidate cache in `data/audio/` |
| `acquire_sounds.py` | downloads eligible candidates, verifies magic/SHA-256, rejects corrupt/oversized files, detects exact + perceptual duplicates, writes metadata, renders previews and derivatives, and backfills existing recordings (`--verify-existing`) |
| `build_audio_reports.py` | regenerates every report from the manifest, candidates, duplicates and taxonomy |
| `validate_audio_repo.py` | strict structural, licence, metadata, hash and preview validation |

The scheduled `Acquire audio dataset` workflow runs both the Phase 1 runner and
the expanded pipeline, uploads candidates/reports as artifacts and commits the
audio tree. Unknown metadata values remain null; a fault is never confirmed from
a file name (`data/audio/confirmations.json` is the only way to confirm one).
See `OBD_AUTOMOTIVE_AUDIO/reports/STORAGE_DECISION.md` for the Git/LFS decision.

---

Pre-existing Freesound preview files (`aud_fs_<id>_<slug>.mp3`) stay where they
are and are listed in the manifest with `licence: Unverified`, because no source
metadata was recorded with them.

## Rules the pipeline enforces

- A recording is stored only after its bytes were downloaded and parsed from the
  file itself; the SHA-256, duration, sample rate and channel count come from the
  file, never from the file name.
- Only CC0 1.0, CC BY, CC BY-SA and Public Domain recordings are accepted, and
  each one keeps its source URL, download URL and licence evidence.
- Duplicate SHA-256 is refused; existing recordings are never overwritten.
- A fault label is never inferred from a file name: the source's own text is
  classified into `confirmed_fault`, `suspected_fault`, `normal_operation`,
  `synthetic_sound` or `unknown`, and the evidence is stored with the record.
- The pipeline is bounded (per-file, per-run byte budget and recording count)
  and incremental, and it never bypasses a login, paywall or API key.

## Sources

| Source | Status |
| --- | --- |
| Internet Archive audio | queried and acquired (licenceurl CC0 / CC BY / Public Domain) |
| Wikimedia Commons audio | queried and acquired (per-file LicenseShortName) |
| Hugging Face audio datasets | queried; only audio datasets with a CC0/CC BY licence tag and not gated |
| GitHub | queried; only repositories whose licence is CC0-1.0 |
| Freesound | API v2 requires a token: the key is read from the `FREESOUND_API_KEY` secret; without it the run records the HTTP 401 and acquires nothing |
| BBC Sound Effects | term-limited (RemArc) licence: probed and recorded, no file acquired |

## Run

The `Acquire audio dataset` workflow runs `tools/audio_acquire.py` and then
`tools/audio_acquire.py --check`. Locally (standard library only, ffmpeg
optional for previews):

```bash
python3 OBD_AUTOMOTIVE_AUDIO/tools/audio_acquire.py --max-files 40
python3 OBD_AUTOMOTIVE_AUDIO/tools/audio_acquire.py --check
python3 OBD_AUTOMOTIVE_AUDIO/tools/audio_probe.py SOME_RECORDING.mp3
```
