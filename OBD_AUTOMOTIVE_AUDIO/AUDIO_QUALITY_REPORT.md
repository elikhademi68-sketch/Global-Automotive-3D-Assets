# OBD Automotive Audio — audio quality report

| Measure | Retained | Quarantined |
| --- | ---: | ---: |
| bytes_total | 28981399.0 | 7629097.0 |
| duration_s_total | 1228.4 | 254.1 |
| with waveform + spectrogram | 11 | 0 |
| duplicate SHA-256 groups | 0 | 0 |

## Limits

- Duration is read from the file (Xing header, FLAC STREAMINFO, WAV data chunk); OGG Opus duration stays null because no Opus granule parser is implemented.
- Screening relies on ffmpeg for decoding; a run without ffmpeg records `screened: false` and quarantines nothing by audio.
