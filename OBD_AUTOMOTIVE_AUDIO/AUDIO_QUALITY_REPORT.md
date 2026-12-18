# OBD Automotive Audio — audio quality report

Every figure is computed from the stored files by `tools/audio_probe.py` (container bytes, not file names).

| Measure | Value |
| --- | ---: |
| verified valid | 12 |
| with duration | 7 |
| with sample rate | 12 |
| mono | 0 |
| stereo | 12 |
| multi channel | 0 |
| with waveform | 0 |
| with spectrogram | 0 |
| under 10s | 1 |
| over 600s | 0 |

- Duplicate SHA-256 groups: **0**
- Total duration: **650.4 s**
- Total bytes: **19383159**

## Quality limitations

- Duration for MP3 files is taken from the Xing/Info header or estimated from the first frame bitrate and file size.
- M4A/MP4 containers are recognised but their duration and sample rate are not parsed.
- Waveform and spectrogram PNGs are rendered with ffmpeg when the acquisition runner has it; a recording without them is listed with null paths.
- Freesound HQ preview MP3s are transcoded previews (about 128 kbit/s), not the original upload.
