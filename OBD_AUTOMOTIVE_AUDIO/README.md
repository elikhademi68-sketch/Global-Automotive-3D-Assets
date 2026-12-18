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
