#!/usr/bin/env python3
"""Validate the OBD automotive audio library.

Checks:
  * taxonomy and manifest structure;
  * every recording has all required metadata keys (unknowns may be null);
  * file exists, is a real audio container, is not empty and is within the size cap;
  * SHA-256 matches when recorded (and is required unless --allow-unverified-hash);
  * licence is commercial-use compatible and attribution is present where required;
  * classification never confirms a fault without a confirmation record;
  * no duplicate SHA-256 values among stored originals;
  * no unregistered audio file sits in the category folders;
  * preview/derivative paths that are recorded actually exist.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_common import (  # noqa: E402
    ALLOWED_EXTENSIONS, AUDIO_ROOT, CONFIRMATIONS_PATH, MANIFEST_PATH, MAX_FILE_BYTES,
    REQUIRED_METADATA_FIELDS, ROOT, TAXONOMY_PATH, detect_audio_format,
    iter_audio_files, load_json, license_is_commercial, license_requires_attribution,
    manifest_assets, rel_to_root, sha256_file, taxonomy_by_id,
)

REPORTS_DIR = AUDIO_ROOT / "reports"
CLASSIFICATIONS = {"confirmed_fault", "suspected_fault", "normal_operation", "synthetic", "unknown"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the automotive audio library.")
    parser.add_argument("--allow-unverified-hash", action="store_true",
                        help="permit recordings whose SHA-256 has not been computed yet")
    parser.add_argument("--require-reports", action="store_true",
                        help="require the generated report files and matching summary counts")
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []

    taxonomy_raw = load_json(TAXONOMY_PATH)
    if not isinstance(taxonomy_raw, dict) or not taxonomy_raw.get("categories"):
        errors.append(f"taxonomy missing or empty: {TAXONOMY_PATH}")
    taxonomy = taxonomy_by_id()
    valid_folders = {entry["folder"] for entry in taxonomy.values()}
    confirmations = load_json(CONFIRMATIONS_PATH, {}) or {}

    manifest = load_json(MANIFEST_PATH)
    if not isinstance(manifest, dict):
        errors.append(f"manifest missing or invalid JSON: {MANIFEST_PATH}")
        manifest = {}
    assets = manifest.get("assets", [])
    if manifest.get("asset_count") not in (None, len(assets)):
        errors.append(f"manifest asset_count {manifest.get('asset_count')} != {len(assets)}")

    seen_ids: set[str] = set()
    seen_hashes: Counter[str] = Counter()
    registered_paths: set[str] = set()
    hash_verified = 0
    pending_hash = 0

    for index, asset in enumerate(assets):
        label = asset.get("asset_id") or f"asset[{index}]"
        asset_id = asset.get("asset_id")
        if not asset_id or not str(asset_id).startswith("aud_"):
            errors.append(f"{label}: missing or malformed asset_id")
        elif asset_id in seen_ids:
            errors.append(f"{label}: duplicate asset_id")
        else:
            seen_ids.add(asset_id)
        for field in REQUIRED_METADATA_FIELDS:
            if field not in asset:
                errors.append(f"{label}: required metadata key '{field}' is absent")
        category = asset.get("category_folder")
        if category not in valid_folders:
            errors.append(f"{label}: unknown category_folder '{category}'")
        taxonomy_id = asset.get("taxonomy_sound_id")
        if taxonomy_id and taxonomy_id not in taxonomy:
            errors.append(f"{label}: taxonomy_sound_id '{taxonomy_id}' is not in taxonomy.json")
        elif taxonomy_id:
            entry = taxonomy[taxonomy_id]
            if category and entry["folder"] != category:
                errors.append(f"{label}: category '{category}' differs from taxonomy folder '{entry['folder']}'")
            if asset.get("component") != entry.get("component"):
                errors.append(f"{label}: component '{asset.get('component')}' differs from taxonomy '{entry.get('component')}'")
        elif asset.get("classification") != "unknown":
            warnings.append(f"{label}: non-unknown classification without a taxonomy sound id")

        classification = asset.get("classification")
        if classification not in CLASSIFICATIONS:
            errors.append(f"{label}: invalid classification '{classification}'")
        if classification in ("suspected_fault", "confirmed_fault") and not asset.get("fault_type"):
            errors.append(f"{label}: {classification} without a fault_type")
        if classification in ("normal_operation", "unknown", "synthetic") and asset.get("fault_type"):
            errors.append(f"{label}: fault_type set on a {classification} recording")
        if classification == "suspected_fault" and not asset.get("label_evidence"):
            errors.append(f"{label}: suspected fault without label_evidence")
        if classification == "confirmed_fault":
            confirmation = confirmations.get(asset_id)
            if not isinstance(confirmation, dict) or not confirmation.get("evidence") or not confirmation.get("fault_type"):
                errors.append(f"{label}: confirmed_fault requires an entry in data/audio/confirmations.json with fault_type and evidence")
            elif confirmation.get("fault_type") != asset.get("fault_type"):
                errors.append(f"{label}: confirmed fault_type {asset.get('fault_type')} differs from confirmation {confirmation.get('fault_type')}")

        licence = asset.get("license")
        if licence and not license_is_commercial(licence):
            errors.append(f"{label}: stored under non-commercial/unverified licence '{licence}'")
        if license_requires_attribution(licence) and not asset.get("attribution"):
            errors.append(f"{label}: attribution licence '{licence}' without attribution text")

        rel_path = asset.get("file_path")
        if not rel_path:
            errors.append(f"{label}: missing file_path")
            continue
        registered_paths.add(rel_path)
        path = ROOT / rel_path
        if not path.is_file():
            errors.append(f"{label}: audio file missing: {rel_path}")
            continue
        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            errors.append(f"{label}: unsupported extension {path.suffix}")
        size = path.stat().st_size
        if size <= 128:
            errors.append(f"{label}: file is empty or corrupt ({size} bytes)")
        if size > MAX_FILE_BYTES:
            errors.append(f"{label}: file exceeds size cap ({size} bytes)")
        if asset.get("file_size") not in (None, size):
            errors.append(f"{label}: recorded file_size {asset.get('file_size')} != actual {size}")
        if not rel_to_root(path).startswith("OBD_AUTOMOTIVE_AUDIO/"):
            errors.append(f"{label}: file is outside OBD_AUTOMOTIVE_AUDIO: {rel_path}")
        try:
            with path.open("rb") as handle:
                head = handle.read(16384)
            detected = detect_audio_format(head, path.name)
            if not detected:
                errors.append(f"{label}: unrecognised audio container: {rel_path}")
            elif asset.get("audio_format") and detected != asset.get("audio_format"):
                errors.append(f"{label}: audio_format '{asset.get('audio_format')}' != detected '{detected}'")
        except OSError as exc:
            errors.append(f"{label}: cannot read file: {exc}")

        recorded_sha = asset.get("sha256")
        if recorded_sha:
            actual_sha = sha256_file(path)
            if actual_sha != recorded_sha:
                errors.append(f"{label}: SHA-256 mismatch (recorded {recorded_sha}, actual {actual_sha})")
            else:
                hash_verified += 1
                seen_hashes[actual_sha] += 1
        else:
            pending_hash += 1
            if not args.allow_unverified_hash:
                errors.append(f"{label}: SHA-256 not computed (run acquire_sounds.py --verify-existing)")

        if asset.get("duration") is not None and float(asset["duration"]) <= 0:
            errors.append(f"{label}: non-positive duration")
        if asset.get("sample_rate") is not None and int(asset["sample_rate"]) <= 0:
            errors.append(f"{label}: non-positive sample_rate")
        for key in ("preview_waveform", "preview_spectrogram", "normalized_copy", "mono_copy"):
            preview_rel = asset.get(key)
            if preview_rel and not (ROOT / preview_rel).is_file():
                warnings.append(f"{label}: {key} path recorded but file is missing: {preview_rel}")

    for sha, count in seen_hashes.items():
        if count > 1:
            errors.append(f"duplicate SHA-256 stored {count} times: {sha}")

    for path in iter_audio_files():
        rel = rel_to_root(path)
        if rel in registered_paths:
            continue
        # The Phase 1 runner owns recordings/ and quarantine/ entries through its
        # own metadata.json files; they are imported into this manifest on the
        # next verification run and must not fail validation in the meantime.
        if path.parent.name in ("recordings", "quarantine") or any(
                part in ("recordings", "quarantine") for part in path.parts):
            if (path.parent / "metadata.json").is_file():
                warnings.append(f"Phase 1 recording not yet imported into the expanded manifest: {rel}")
                continue
        errors.append(f"unregistered audio file not in manifest: {rel}")

    if args.require_reports:
        for report in ("AUDIO_LIBRARY_REPORT.md", "DISCOVERY_REPORT.md", "LICENSE_AUDIT.md",
                       "QUALITY_REPORT.md", "COVERAGE_MATRIX.md", "MISSING_SOUNDS.md",
                       "DATASET_READINESS.md", "DUPLICATES_REPORT.md", "ATTRIBUTION.md"):
            if not (REPORTS_DIR / report).is_file():
                errors.append(f"report missing: {report}")
        report_summary = load_json(ROOT / "data" / "audio" / "reports.json", {}) or {}
        if report_summary.get("asset_count") not in (None, len(assets)):
            errors.append(f"reports.json asset_count {report_summary.get('asset_count')} != {len(assets)}")

    summary = {
        "asset_count": len(assets),
        "hash_verified": hash_verified,
        "pending_hash": pending_hash,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }
    print(json.dumps(summary, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
