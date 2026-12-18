#!/usr/bin/env python3
"""Acquire eligible automotive recordings, verify existing files and render derivatives.

Safety rules:
  * only candidates with a commercial-use-compatible licence are downloaded;
  * an existing original is never overwritten;
  * exact (SHA-256) and perceptual duplicates are recorded, not re-stored;
  * corrupt, empty and oversized files are rejected;
  * unknown metadata stays null.

Run:
    python 07_TOOLS_AND_CONVERSION/Audio/acquire_sounds.py --max-downloads 20
    python 07_TOOLS_AND_CONVERSION/Audio/acquire_sounds.py --verify-existing
    python 07_TOOLS_AND_CONVERSION/Audio/acquire_sounds.py --render-only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_common import (  # noqa: E402
    ACQUISITION_STATE_PATH, ALLOWED_EXTENSIONS, AUDIO_ROOT, CANDIDATES_PATH,
    DUPLICATES_PATH, FINGERPRINTS_PATH, MAX_FILE_BYTES, RECORDS_DIR, ROOT,
    USER_AGENT, audio_folder_for, classification_for_entry, cosine_similarity,
    detect_audio_format, fingerprint_file, load_json, manifest_assets, normalize_license,
    now_iso, probe_audio, record_template, rel_to_root, render_previews, save_json,
    sha256_file, slugify, taxonomy_by_id, write_manifest,
)

LAST_REQUEST_BY_HOST: dict[str, float] = {}


def http_download(url: str, timeout: int = 60, retries: int = 3) -> bytes:
    host = urllib.parse.urlsplit(url).netloc
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        wait = time.monotonic() - LAST_REQUEST_BY_HOST.get(host, 0.0)
        if wait < 1.0:
            time.sleep(1.0 - wait)
        LAST_REQUEST_BY_HOST[host] = time.monotonic()
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read(MAX_FILE_BYTES + 1)
                if len(body) > MAX_FILE_BYTES:
                    raise ValueError(f"file exceeds {MAX_FILE_BYTES} bytes")
                return body
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or 500 <= exc.code < 600:
                last_error = exc
                time.sleep(min(20, 2 ** attempt))
                continue
            raise RuntimeError(f"HTTP {exc.code} for {url}") from exc
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(min(8, 2 ** attempt))
    raise RuntimeError(f"download failed after {retries} attempts: {last_error}")


def candidate_urls(candidate: dict[str, Any], prefer_lossless: bool) -> list[tuple[str, str]]:
    """Return (url, declared filetype) pairs in the order they should be tried."""
    token = os.environ.get("FREESOUND_ACCESS_TOKEN") or os.environ.get("FREESOUND_API_KEY")
    urls: list[tuple[str, str, int]] = []
    primary = candidate.get("download_url")
    if primary:
        urls.append((primary, candidate.get("filetype") or "", 5 if prefer_lossless else 0))
    alternates = list(candidate.get("alternate_urls") or [])
    alternates.sort(key=lambda alt: {"wav": 0, "flac": 1, "ogg": 2, "mp3": 3}.get(str(alt.get("filetype") or "").lower(), 9))
    for alt in alternates:
        url = alt.get("url")
        if not url:
            continue
        declared = str(alt.get("filetype") or "").lower()
        if declared not in {"wav", "flac", "ogg", "mp3"}:
            continue
        if "freesound.org/apiv2/" in url:
            if not token:
                continue
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}token={urllib.parse.quote(token)}"
        urls.append((url, declared, 1 if prefer_lossless else 4))
    urls.sort(key=lambda item: item[2])
    return [(url, declared) for url, declared, _ in urls]


def render_derivatives(original: Path, asset_id: str, record: dict[str, Any]) -> None:
    processed = AUDIO_ROOT / "17_PROCESSED_AUDIO"
    wave_dir = AUDIO_ROOT / "18_WAVEFORMS"
    spec_dir = AUDIO_ROOT / "19_SPECTROGRAMS"
    normalized = processed / f"{asset_id}_normalized.flac"
    mono = processed / f"{asset_id}_mono16k.wav"
    waveform = wave_dir / f"{asset_id}.png"
    spectrogram = spec_dir / f"{asset_id}.png"
    if shutil.which("ffmpeg"):
        if not normalized.exists():
            normalized.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(original),
                 "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000",
                 "-c:a", "flac", str(normalized)],
                capture_output=True, timeout=180, check=False,
            )
            if result.returncode != 0:
                normalized.unlink(missing_ok=True)
        if not mono.exists():
            mono.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(original),
                 "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(mono)],
                capture_output=True, timeout=180, check=False,
            )
            if result.returncode != 0:
                mono.unlink(missing_ok=True)
    if not waveform.exists() or not spectrogram.exists():
        ok_wave, ok_spec = render_previews(original, asset_id, waveform, spectrogram)
        if not ok_wave:
            waveform.unlink(missing_ok=True)
        if not ok_spec:
            spectrogram.unlink(missing_ok=True)
    record["normalized_copy"] = rel_to_root(normalized) if normalized.exists() else None
    record["mono_copy"] = rel_to_root(mono) if mono.exists() else None
    record["preview_waveform"] = rel_to_root(waveform) if waveform.exists() else None
    record["preview_spectrogram"] = rel_to_root(spectrogram) if spectrogram.exists() else None


PHASE1_CATEGORY_MAP = {
    "exhaust_sound": ("09_EXHAUST", "exhaust_revving"),
    "exhaust_leak": ("09_EXHAUST", "exhaust_leak"),
    "brake_operation": ("06_BRAKES", "normal_braking"),
    "brake_squeal": ("06_BRAKES", "brake_squealing"),
    "normal_engine_idle": ("01_ENGINE_NORMAL", "normal_idle"),
    "engine_start": ("01_ENGINE_NORMAL", "engine_start_generic"),
    "engine_revving": ("01_ENGINE_NORMAL", "engine_revving"),
    "starter_motor": ("08_ELECTRICAL", "starter_motor_operation"),
    "alternator": ("08_ELECTRICAL", "alternator_bearing_noise"),
    "fuel_pump": ("03_ENGINE_COMPONENTS", "fuel_pump_running"),
    "fuel_injector": ("03_ENGINE_COMPONENTS", "fuel_injector_operation"),
    "turbocharger": ("10_TURBO_INTAKE", "turbo_spool"),
    "transmission_noise": ("04_TRANSMISSION", "transmission_bearing_noise"),
    "wheel_bearing": ("12_TIRES_WHEELS", "wheel_bearing_noise"),
    "bearing_noise": ("12_TIRES_WHEELS", "wheel_bearing_noise"),
    "suspension_knock": ("07_SUSPENSION_STEERING", "suspension_knocking"),
    "hybrid_ev_motor": ("15_HYBRID_EV", "electric_motor_startup"),
    "engine_knocking": ("02_ENGINE_FAILURES", "engine_knocking"),
    "engine_misfire": ("02_ENGINE_FAILURES", "engine_misfire"),
    "valvetrain_noise": ("02_ENGINE_FAILURES", "valve_train_fault"),
    "timing_chain_noise": ("02_ENGINE_FAILURES", "timing_chain_rattle"),
}


def import_phase1_recordings(assets: list[dict[str, Any]]) -> int:
    """Import or relocate Phase 1 metadata.json records mapped into the expanded manifest."""
    taxonomy = taxonomy_by_id()
    known_paths = {str(asset.get("file_path") or "") for asset in assets}
    by_source_item = {
        str(asset.get("source_item_id")): asset
        for asset in assets if asset.get("source_item_id")
    }
    by_title = {
        str(asset.get("title")): asset
        for asset in assets if asset.get("title")
    }
    added = 0
    for root_name in ("recordings", "quarantine"):
        root = AUDIO_ROOT / root_name
        if not root.is_dir():
            continue
        for meta_path in sorted(root.rglob("metadata.json")):
            try:
                rec = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            local_path = str(rec.get("local_path") or "")
            if not local_path:
                continue
            full_rel = f"OBD_AUTOMOTIVE_AUDIO/{local_path}"
            if full_rel in known_paths:
                continue
            recording_id = str(rec.get("recording_id") or meta_path.parent.name)
            asset_id = "aud_p1_" + re.sub(r"[^a-z0-9]+", "_", recording_id.lower()).strip("_")[:56]
            if any(asset.get("asset_id") == asset_id for asset in assets):
                continue
            existing = by_source_item.get(str(rec.get("source_id") or "")) or by_title.get(str(rec.get("title") or ""))
            if existing is not None:
                # A Phase 1 recording was moved (for example to quarantine): follow it without
                # overwriting its bytes or licensing information.
                existing["file_path"] = full_rel
                existing["file_size"] = rec.get("bytes") or existing.get("file_size")
                existing["audio_format"] = rec.get("container") or existing.get("audio_format")
                existing["sample_rate"] = rec.get("sample_rate_hz") or existing.get("sample_rate")
                existing["channels"] = rec.get("channels") or existing.get("channels")
                existing["duration"] = rec.get("duration_s") or existing.get("duration")
                existing["bitrate_kbps"] = rec.get("bitrate_kbps") or existing.get("bitrate_kbps")
                if rec.get("sha256"):
                    existing["sha256"] = rec.get("sha256")
                    existing["validation_status"] = "hash_verified"
                preview_wave = rec.get("preview_waveform_png")
                preview_spec = rec.get("preview_spectrogram_png")
                if preview_wave:
                    existing["preview_waveform"] = f"OBD_AUTOMOTIVE_AUDIO/{preview_wave}"
                if preview_spec:
                    existing["preview_spectrogram"] = f"OBD_AUTOMOTIVE_AUDIO/{preview_spec}"
                if "relocated" not in str(existing.get("label_evidence") or ""):
                    existing["label_evidence"] = (str(existing.get("label_evidence") or "")
                                                  + f" [relocated to {local_path}; imported from Phase 1 metadata]")
                quarantine_reason = rec.get("quarantined_reason")
                existing["quarantined"] = bool(quarantine_reason)
                existing["quarantine_reason"] = quarantine_reason
                known_paths.add(full_rel)
                added += 1
                continue
            category = str(rec.get("category") or "other_automotive_sound")
            folder, taxonomy_id = PHASE1_CATEGORY_MAP.get(category, ("16_ENVIRONMENTAL", "traffic_ambience"))
            entry = taxonomy.get(taxonomy_id)
            if not entry:
                continue
            title = str(rec.get("title") or recording_id)
            source_id = str(rec.get("source_id") or "")
            is_lingua_libre = source_id.startswith("File:LL-Q") or "Speaker:" in str(rec.get("creator") or "")
            phase1_label = str(rec.get("label") or "unknown")
            if is_lingua_libre:
                classification = "unknown"
            elif phase1_label in ("normal_operation", "suspected_fault", "unknown"):
                classification = phase1_label
            elif phase1_label == "confirmed_fault":
                classification = "suspected_fault"
            else:
                classification = "unknown"
            fault_type = entry.get("fault_type") if classification == "suspected_fault" else None
            licence_url = rec.get("licence_url")
            licence = normalize_license(rec.get("licence"), None)
            if licence_url:
                url_licence = normalize_license(None, str(licence_url))
                if url_licence and not url_licence.endswith("-4.0"):
                    licence = url_licence
                elif url_licence and str(rec.get("licence_evidence") or "").lower().find("3.0") >= 0:
                    licence = url_licence
            creator = rec.get("creator")
            source_url = rec.get("source_url") or rec.get("download_url")
            attribution = rec.get("attribution") or (
                f"\"{title}\" by {creator or 'not stated'}; licence {licence or 'not stated'}; source: {source_url}"
            )
            preview_wave = rec.get("preview_waveform_png")
            preview_spec = rec.get("preview_spectrogram_png")
            date_added = str(rec.get("date_added") or "")[:10]
            record = record_template(
                asset_id=asset_id,
                title=title,
                sound_category=folder,
                category_folder=folder,
                taxonomy_sound_id=taxonomy_id,
                component=entry["component"],
                fault_type=fault_type,
                classification=classification,
                vehicle_make=None,
                vehicle_model=None,
                model_year=None,
                engine_type=None,
                operating_condition=(entry.get("condition") or "").lower().replace("_", " ") or None,
                recording_environment=None,
                audio_format=rec.get("container"),
                sample_rate=rec.get("sample_rate_hz"),
                bit_depth=None,
                channels=rec.get("channels"),
                bitrate_kbps=rec.get("bitrate_kbps"),
                duration=rec.get("duration_s"),
                file_size=rec.get("bytes"),
                source_name=rec.get("source"),
                source_item_id=source_id or recording_id,
                source_url=source_url,
                landing_url=rec.get("source_url") or source_url,
                creator=creator,
                license=licence,
                license_url=licence_url,
                attribution=attribution,
                sha256=rec.get("sha256"),
                confidence_level="low",
                validation_status="hash_verified" if rec.get("sha256") else "pending_verification",
                label_evidence=(str(rec.get("label_evidence") or "no evidence recorded")
                                + (" [Lingua Libre pronunciation; not verified as an operational recording]"
                                   if is_lingua_libre else "")
                                + " [imported dynamically from Phase 1 metadata]"),
                original_filename=rec.get("original_filename"),
                file_path=full_rel,
                acquired_at=(date_added + "T00:00:00Z") if date_added else None,
                preview_waveform=f"OBD_AUTOMOTIVE_AUDIO/{preview_wave}" if preview_wave else None,
                preview_spectrogram=f"OBD_AUTOMOTIVE_AUDIO/{preview_spec}" if preview_spec else None,
                normalized_copy=None,
                mono_copy=None,
            )
            record["quarantined"] = bool(rec.get("quarantined_reason"))
            record["quarantine_reason"] = rec.get("quarantined_reason")
            assets.append(record)
            known_paths.add(full_rel)
            added += 1
    return added


def refresh_existing(assets: list[dict[str, Any]], render: bool = True) -> dict[str, Any]:
    """Verify hashes for existing originals, backfill probe data and render previews."""
    stats = {"checked": 0, "hashed": 0, "missing": 0, "mismatch": 0, "probed": 0, "previews": 0}
    for asset in assets:
        asset_id = asset.get("asset_id")
        rel_path = asset.get("file_path")
        if not asset_id or not rel_path:
            continue
        path = ROOT / rel_path
        stats["checked"] += 1
        if not path.is_file() or path.stat().st_size == 0:
            stats["missing"] += 1
            asset["validation_status"] = "missing_file"
            continue
        digest = sha256_file(path)
        recorded = asset.get("sha256")
        if not recorded:
            asset["sha256"] = digest
            asset["validation_status"] = "hash_verified"
            stats["hashed"] += 1
        elif recorded != digest:
            asset["validation_status"] = "hash_mismatch"
            stats["mismatch"] += 1
        else:
            asset["validation_status"] = "hash_verified"
        asset["file_size"] = path.stat().st_size
        info = probe_audio(path)
        changed_probe = False
        for key, value in info.items():
            if value is not None and asset.get(key) in (None, ""):
                asset[key] = value
                changed_probe = True
        if info.get("duration") and asset.get("duration") is None:
            asset["duration"] = info["duration"]
        if changed_probe:
            stats["probed"] += 1
        if render:
            render_derivatives(path, asset_id, asset)
            stats["previews"] += 1
    return stats


def download_candidate(candidate: dict[str, Any], assets: list[dict[str, Any]],
                       duplicates: list[dict[str, Any]], fingerprints: dict[str, list[float]],
                       prefer_lossless: bool) -> tuple[dict[str, Any] | None, str]:
    asset_id = candidate.get("asset_id")
    if not asset_id:
        return None, "missing asset id"
    if any(item.get("asset_id") == asset_id for item in assets):
        return None, "already in manifest"
    taxonomy = taxonomy_by_id()
    entry = taxonomy.get(candidate.get("taxonomy_sound_id") or "")
    if not entry:
        return None, f"unknown taxonomy sound {candidate.get('taxonomy_sound_id')}"
    # A candidate may have been catalogued under a fault taxonomy sound.
    if entry.get("kind") == "fault" and candidate.get("classification") not in ("suspected_fault", "confirmed_fault"):
        candidate["classification"] = "suspected_fault"
    errors: list[str] = []
    body: bytes | None = None
    used_url = ""
    declared_type = ""
    for url, declared in candidate_urls(candidate, prefer_lossless):
        try:
            body = http_download(url)
            used_url, declared_type = url, declared
            break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{url}: {exc}")
    if body is None:
        return None, "download failed: " + " | ".join(errors[-2:])
    if len(body) < 128:
        return None, "corrupt/empty: fewer than 128 bytes"
    fmt = detect_audio_format(body[:16384], f"x.{declared_type}" if declared_type else "")
    if not fmt or fmt not in {"wav", "flac", "ogg", "mp3"}:
        return None, f"unrecognised audio container (declared {declared_type})"
    digest = hashlib.sha256(body).hexdigest()
    for existing in assets:
        if existing.get("sha256") == digest:
            duplicates.append({
                "type": "exact", "sha256": digest, "kept_asset_id": existing["asset_id"],
                "duplicate_asset_id": asset_id, "candidate_title": candidate.get("title"),
                "source_url": used_url, "detected_at": now_iso(),
            })
            candidate["acquisition_status"] = "duplicate"
            candidate["duplicate_of"] = existing["asset_id"]
            return None, f"exact duplicate of {existing['asset_id']}"

    extension = fmt if fmt != "ogg" else "ogg"
    slug = slugify(candidate.get("title") or asset_id)
    target_dir = audio_folder_for(entry)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{asset_id}_{slug}.{extension}"
    if target.exists():
        return None, f"target already exists (never overwritten): {rel_to_root(target)}"
    tmp_dir = Path(tempfile.mkdtemp(prefix="obd_audio_", dir=str(Path(tempfile.gettempdir()))))
    tmp_path = tmp_dir / target.name
    try:
        tmp_path.write_bytes(body)
        info = probe_audio(tmp_path)
        fingerprint = fingerprint_file(tmp_path)
        if fingerprint:
            for other_id, other_vector in fingerprints.items():
                similarity = cosine_similarity(fingerprint, other_vector)
                if similarity >= 0.985:
                    duplicates.append({
                        "type": "perceptual", "similarity": round(similarity, 4),
                        "kept_asset_id": other_id, "duplicate_asset_id": asset_id,
                        "candidate_title": candidate.get("title"), "source_url": used_url,
                        "detected_at": now_iso(),
                    })
                    candidate["acquisition_status"] = "duplicate"
                    candidate["duplicate_of"] = other_id
                    return None, f"perceptual duplicate of {other_id} ({similarity:.3f})"
        shutil.move(str(tmp_path), str(target))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    classification, fault_type, confidence = classification_for_entry(entry)
    record = record_template(
        asset_id=asset_id,
        title=candidate.get("title"),
        sound_category=entry["folder"],
        category_folder=entry["folder"],
        taxonomy_sound_id=entry["id"],
        component=entry["component"],
        fault_type=fault_type,
        classification=classification,
        operating_condition=(entry.get("condition") or "").lower().replace("_", " ") or None,
        audio_format=info.get("audio_format") or fmt,
        sample_rate=info.get("sample_rate") or candidate.get("sample_rate_hint"),
        bit_depth=info.get("bit_depth"),
        channels=info.get("channels"),
        bitrate_kbps=info.get("bitrate_kbps"),
        duration=info.get("duration") or candidate.get("duration"),
        file_size=len(body),
        source_name=candidate.get("source"),
        source_item_id=candidate.get("source_item_id"),
        source_url=used_url,
        landing_url=candidate.get("landing_url"),
        creator=candidate.get("creator"),
        license=candidate.get("license"),
        license_url=candidate.get("license_url"),
        attribution=candidate.get("attribution"),
        sha256=digest,
        confidence_level=candidate.get("confidence_level") or confidence,
        validation_status="hash_verified",
        label_evidence=candidate.get("label_evidence"),
        original_filename=candidate.get("original_filename") or candidate.get("title"),
        file_path=rel_to_root(target),
        acquired_at=now_iso(),
    )
    if classification == "confirmed_fault":
        record["confidence_level"] = "medium"
    render_derivatives(target, asset_id, record)
    if fingerprint:
        fingerprints[asset_id] = fingerprint
    candidate["acquisition_status"] = "acquired"
    candidate["acquired_asset_id"] = asset_id
    candidate["acquired_file_path"] = record["file_path"]
    return record, "acquired"


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire automotive recordings.")
    parser.add_argument("--candidates", default=str(CANDIDATES_PATH))
    parser.add_argument("--max-downloads", type=int, default=20)
    parser.add_argument("--max-run-bytes", type=int, default=200 * 1024 * 1024)
    parser.add_argument("--verify-existing", action="store_true",
                        help="verify existing originals, backfill SHA-256 and render previews")
    parser.add_argument("--render-only", action="store_true",
                        help="only verify/render existing assets; download nothing")
    parser.add_argument("--prefer-lossless", action="store_true",
                        help="try declared WAV/FLAC alternates before the default preview URL")
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args()

    DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "audio"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    assets = manifest_assets()
    state = load_json(ACQUISITION_STATE_PATH, {}) or {}
    duplicates_payload = load_json(DUPLICATES_PATH, {}) or {}
    duplicates = duplicates_payload.get("duplicates", []) if isinstance(duplicates_payload, dict) else []
    fingerprints = load_json(FINGERPRINTS_PATH, {}) or {}

    started = now_iso()
    stats = {"downloaded": 0, "duplicates": 0, "rejected": 0, "bytes_added": 0,
             "candidates_checked": 0, "verified_existing": {}, "phase1_imported": 0}

    stats["phase1_imported"] = import_phase1_recordings(assets)
    if args.verify_existing or args.render_only:
        stats["verified_existing"] = refresh_existing(assets, render=not args.no_render)

    if not args.render_only:
        candidates_path = Path(args.candidates)
        if not candidates_path.is_absolute():
            candidates_path = ROOT / candidates_path
        candidates_payload = load_json(candidates_path, {}) or {}
        candidates = candidates_payload.get("candidates", []) if isinstance(candidates_payload, dict) else []
        for candidate in candidates:
            if stats["downloaded"] >= args.max_downloads:
                break
            if stats["bytes_added"] >= args.max_run_bytes:
                break
            if not candidate.get("acquisition_allowed"):
                continue
            if candidate.get("acquisition_status") in ("acquired", "duplicate", "rejected"):
                continue
            if any(item.get("asset_id") == candidate.get("asset_id") for item in assets):
                candidate["acquisition_status"] = "acquired"
                continue
            stats["candidates_checked"] += 1
            record, reason = download_candidate(candidate, assets, duplicates, fingerprints, args.prefer_lossless)
            if record is None:
                if reason.startswith(("exact duplicate", "perceptual duplicate")):
                    stats["duplicates"] += 1
                elif reason == "already in manifest":
                    candidate["acquisition_status"] = "acquired"
                else:
                    stats["rejected"] += 1
                    candidate["acquisition_status"] = "rejected"
                    candidate["rejection_reason"] = reason
                print(f"skip {candidate.get('asset_id')}: {reason}")
                continue
            assets.append(record)
            stats["downloaded"] += 1
            stats["bytes_added"] += record["file_size"]
            print(f"acquired {record['asset_id']} -> {record['file_path']} ({record['file_size']} bytes)")
        save_json(candidates_path, {
            "schema_version": "1.0", "generated_at": now_iso(),
            "candidate_count": len(candidates),
            "acquirable_count": sum(1 for c in candidates if c.get("acquisition_allowed") and c.get("acquisition_status") not in ("acquired", "duplicate")),
            "candidates": sorted(candidates, key=lambda c: c.get("asset_id") or ""),
        })

    write_manifest(assets)
    save_json(FINGERPRINTS_PATH, fingerprints)
    save_json(DUPLICATES_PATH, {
        "schema_version": "1.0", "updated_at": now_iso(),
        "duplicate_count": len(duplicates), "duplicates": duplicates,
    })
    state["runs"] = (state.get("runs") or [])[-30:]
    state["runs"].append({"started_at": started, "finished_at": now_iso(), **{k: v for k, v in stats.items() if k != "verified_existing"}})
    state["last_verified_existing"] = stats.get("verified_existing")
    save_json(ACQUISITION_STATE_PATH, state)
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
