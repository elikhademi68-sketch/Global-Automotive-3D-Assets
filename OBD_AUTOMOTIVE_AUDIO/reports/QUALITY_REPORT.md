# Audio Quality Report

Generated: 2026-12-18 (initial seed state; regenerated from the stored files by `build_audio_reports.py`)

| Metric | Value |
| --- | ---: |
| Stored recordings | 53 |
| Lossless originals (WAV/FLAC) | 2 |
| Lossy originals (OGG/MP3 preview) | 51 (6 OGG + 45 MP3) |
| SHA-256 verified | 27 |
| SHA-256 pending | 26 |
| Waveform previews | 11 |
| Spectrogram previews | 11 |
| Normalized listening copies | 0 (CI renders them) |
| Mono 16 kHz analysis copies | 0 (CI renders them) |
| Total original size | 36,511,843 bytes (about 34.8 MB) |

## Formats

| Format | Recordings |
| --- | ---: |
| mp3 | 45 |
| ogg | 6 |
| wav | 2 |

## Quality notes

- The 42 Freesound recordings are public HQ preview MP3s (128 kbit/s, 44.1 or 48 kHz, mono or stereo) transcoded from the original uploads. Original WAV/FLAC files require Freesound OAuth; `acquire_sounds.py --prefer-lossless` uses them when `FREESOUND_ACCESS_TOKEN` is set.
- The 6 exhaust videos are OGG Opus files from Wikimedia Commons (48 kHz stereo); duration is not parsed by the Phase 1 probe for OGG, so `duration` remains null until ffprobe fills it in CI.
- The 2 WAV files are Lingua Libre pronunciation recordings (48 kHz mono PCM); they are labelled `unknown`, not as mechanical faults.
- MP3 sample rate, channels and bitrate were read from the MPEG frame header; SHA-256 values were computed from the downloaded bytes. Unknown values remain null.

## Metadata completeness

Fields that are unknown remain null by design: `rpm_range` is null for every recording (no source states RPM), `microphone_distance` is null for every recording, and `model_year` is mostly null because the sources rarely state a year. See the generated `data/audio/reports.json` and the regenerated report for the full null-count table.
