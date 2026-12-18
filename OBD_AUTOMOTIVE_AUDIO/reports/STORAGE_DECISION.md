# Storage Decision

## Decision

Audio recordings stay in the Git repository as normal blobs, bounded per file to 25 MB and per acquisition run to 120 MB (the expanded pipeline) / 90 MB in the Phase 1 runner. The current 53 recordings total about 34.8 MB.

## Why not Git LFS

- Every recording is a small public-library clip; most are 0.1–2 MB. LFS would add a second storage quota, and GitHub Actions checkouts without LFS pointers fetched would produce 130-byte pointer files that the validator would reject.
- The repository already stores 3D binaries directly; the audio library is small enough that cloning stays practical.
- A single `git add`/`git` workflow (Phase 1 and expanded pipelines) needs no LFS credentials and works on forks and GitHub Pages without extra setup.

## Limits and the point to move to LFS or Releases

- Per recording: hard cap 25 MB in discovery/acquisition (`MAX_FILE_BYTES` in `audio_common.py`).
- Per run: 120 MB in the expanded pipeline (`--max-run-bytes`), 90 MB in Phase 1.
- Trigger for migration: when the audio tree exceeds **500 MB**, or when lossless WAV/FLAC originals begin arriving in quantity, move `OBD_AUTOMOTIVE_AUDIO/` to Git LFS (`.gitattributes` patterns for `*.wav`, `*.flac`, `*.ogg`, `*.mp3`) or publish large lossless originals as GitHub Release assets and keep only the manifest and previews in git.
- Do not commit unbounded binary datasets: discovery keeps candidates in `data/audio/candidates.json` and only eligible originals, bounded by the caps above, are downloaded.

## Provenance

- Originals are stored untouched; normalized and mono analysis copies are separate files under `17_PROCESSED_AUDIO/`, never replacements. The normalized listening copy is FLAC at 48 kHz (not WAV) to keep each file well under GitHub's 50 MB warning threshold; the mono 16 kHz analysis copy is a small WAV.
- SHA-256 is recorded for every original once verified; per-file sizes are recorded in the manifest.
