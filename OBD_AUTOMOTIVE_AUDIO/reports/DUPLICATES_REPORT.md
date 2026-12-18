# Duplicate Report

Generated: 2026-12-18

Duplicate records: 0.

No two stored originals share a SHA-256 value. Exact duplicates are checked by SHA-256 before a download is stored; perceptual duplicates are checked after decoding with a log-band spectral fingerprint at cosine similarity ≥ 0.985. Both checks are recorded in `data/audio/duplicates.json`; a duplicate is recorded but never stored, and an existing recording is never overwritten.
