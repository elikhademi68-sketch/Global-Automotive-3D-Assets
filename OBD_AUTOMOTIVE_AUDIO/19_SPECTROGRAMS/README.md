# 19_SPECTROGRAMS

Spectrogram preview PNGs named `<asset_id>.png`, rendered from the original recording by `acquire_sounds.py` using a log-magnitude STFT. The Phase 1 previews remain under `OBD_AUTOMOTIVE_AUDIO/previews/`.

The generated PNGs are **not stored in the git tree**: the 64 PNGs were 32.4 MB and pushed the published web app over FreeMilk's 100 MB site limit. `manifests/audio_manifest.json` and `manifests/records/<asset_id>.json` still record the `preview_spectrogram` path each recording renders to; run `acquire_sounds.py --verify-existing` with `numpy` and `Pillow` installed to regenerate the PNGs locally, or `phase1_3_acquire.py` for the Phase 1.3 recordings. A missing preview is a validation warning, not a recording error.
