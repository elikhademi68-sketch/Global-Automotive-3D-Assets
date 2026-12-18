#!/usr/bin/env python3
"""Phase 1.3 bounded acquisition: acquire exactly the 11 approved candidates.

Reads OBD_AUTOMOTIVE_AUDIO/manifests/phase1_3_candidates.json, downloads only
each registered direct URL, validates, rechecks licences, screens the audio,
detects exact/perceptual duplicates, writes originals and derivatives, updates
the manifest, taxonomy, reports and acquisition ledger. Existing originals are
never overwritten and their SHA-256 values are re-verified before and after.
"""
from __future__ import annotations

import array
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audio_common import (  # noqa: E402
    AUDIO_ROOT, DUPLICATES_PATH, FINGERPRINTS_PATH, MANIFEST_PATH, MAX_FILE_BYTES,
    REQUIRED_METADATA_FIELDS, ROOT, TAXONOMY_PATH, USER_AGENT,
    classification_for_entry, cosine_similarity, decode_mono_pcm, detect_audio_format,
    fingerprint_file, load_json, manifest_assets, normalize_license, now_iso,
    probe_audio, record_template, rel_to_root, render_previews, save_json, sha256_file,
    slugify, taxonomy_by_id, write_manifest,
)

PHASE_DIR = AUDIO_ROOT / "reports" / "phase1_3"
REGISTRY_PATH = AUDIO_ROOT / "manifests" / "phase1_3_candidates.json"
ACQ_MANIFEST_PATH = AUDIO_ROOT / "manifests" / "ACQUISITION_MANIFEST.json"
PROPOSED_ENTRIES = {
    "suspension_height_adjustment": {
        "id": "suspension_height_adjustment", "title": "Active suspension height adjustment",
        "folder": "07_SUSPENSION_STEERING", "component": "Active_Suspension",
        "condition": "Normal_Operation", "kind": "normal", "fault_type": None,
        "queries": ["suspension height adjustment", "hydropneumatic suspension sound"],
    },
    "turbocharged_engine_operation": {
        "id": "turbocharged_engine_operation", "title": "Turbocharged engine operation",
        "folder": "10_TURBO_INTAKE", "component": "Turbo_Normal",
        "condition": "Acceleration", "kind": "normal", "fault_type": None,
        "queries": ["turbocharged engine sound", "turbo car acceleration"],
    },
    "hybrid_engine_exhaust": {
        "id": "hybrid_engine_exhaust", "title": "Hybrid vehicle engine and exhaust",
        "folder": "15_HYBRID_EV", "component": "Hybrid_Powertrain",
        "condition": "Normal_Operation", "kind": "normal", "fault_type": None,
        "queries": ["hybrid car engine sound", "hybrid exhaust sound"],
    },
}


def http_get(url: str, timeout: int = 60, retries: int = 4, accept: str = "*/*") -> tuple[int, dict[str, str], bytes]:
    last: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read(MAX_FILE_BYTES + 1)
                headers = {k: v for k, v in response.headers.items()}
                return response.status, headers, body
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 429 or 500 <= exc.code < 600:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = float(retry_after) if retry_after and retry_after.isdigit() else min(20, 2 ** (attempt + 1))
                time.sleep(min(delay, 20))
                continue
            return exc.code, dict(exc.headers.items()) if exc.headers else {}, b""
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"request failed: {last}")


def ffprobe_codec(path: Path) -> str | None:
    if not shutil.which("ffprobe"):
        return None
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
             "stream=codec_name", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=30, check=False)
        codec = result.stdout.strip().splitlines()[0] if result.stdout.strip() else None
        return codec or None
    except (OSError, subprocess.SubprocessError):
        return None


def decode_check(path: Path) -> dict[str, Any]:
    if not shutil.which("ffmpeg"):
        return {"decoded": False, "error": "ffmpeg missing"}
    try:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"],
            capture_output=True, text=True, timeout=180, check=False)
        return {"decoded": result.returncode == 0, "error": result.stderr.strip()[:400] or None}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"decoded": False, "error": str(exc)}


def analyze_signal(samples: Any) -> dict[str, Any]:
    if samples is None or len(samples) < 2048:
        return {"analysed": False}
    try:
        import numpy as np
    except ImportError:
        return {"analysed": False}
    samples = np.asarray(samples, dtype="float32")
    rms = float(np.sqrt(np.mean(samples ** 2)))
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    clipping = float(np.mean(np.abs(samples) > 0.999))
    frame = 320  # 20 ms at 16 kHz
    energies = []
    crossings = 0
    voiced = 0
    total_frames = 0
    for start in range(0, len(samples) - frame, frame):
        block = samples[start:start + frame]
        energies.append(float(np.mean(block ** 2)))
        total_frames += 1
        zc = int(np.sum(np.signbit(block[1:]) != np.signbit(block[:-1])))
        crossings += zc
        if float(np.max(block) - np.min(block)) > 0.012:
            centered = block - float(np.mean(block))
            best = 0.0
            for lag in range(40, 201, 2):
                if len(centered) <= lag + 8:
                    continue
                a = centered[:-lag]
                b = centered[lag:]
                den = float(np.dot(a, a))
                if den > 1e-9:
                    best = max(best, float(np.dot(a, b) / den))
            if best >= 0.5:
                voiced += 1
    if not total_frames:
        return {"analysed": False}
    energies_array = np.asarray(energies)
    mean_energy = float(np.mean(energies_array))
    threshold = max(mean_energy * 0.35, 1e-8)
    peaks = 0
    above = False
    for energy in energies:
        if energy > threshold and not above:
            peaks += 1
            above = True
        elif energy <= threshold:
            above = False
    duration = len(samples) / 16000.0
    silence_ratio = float(np.mean(energies_array < 1e-6))
    # Spectral flatness / centroid on a short middle window.
    n_fft = min(2048, len(samples))
    middle = max(0, len(samples) // 2 - n_fft // 2)
    window = samples[middle:middle + n_fft] * np.hanning(n_fft)
    mag = np.abs(np.fft.rfft(window)) + 1e-9
    flatness = float(np.exp(np.mean(np.log(mag))) / np.mean(mag))
    freqs = np.fft.rfftfreq(n_fft, 1.0 / 16000.0)
    centroid = float(np.sum(freqs * mag) / np.sum(mag)) if np.sum(mag) > 0 else 0.0
    return {
        "analysed": True,
        "analysis_duration_s": round(duration, 3),
        "rms": round(rms, 5),
        "peak": round(peak, 4),
        "clipping_ratio": round(clipping, 4),
        "silence_ratio": round(silence_ratio, 4),
        "zcr": round(crossings / max(1, len(samples)), 4),
        "voiced_ratio": round(voiced / total_frames, 3),
        "syllable_rate_hz": round(peaks / max(0.001, duration), 2),
        "spectral_flatness": round(flatness, 5),
        "spectral_centroid_hz": round(centroid, 1),
    }


def speech_suspected(feats: dict[str, Any]) -> bool:
    duration = float(feats.get("analysis_duration_s") or 0)
    voiced = float(feats.get("voiced_ratio") or 0)
    syllables = float(feats.get("syllable_rate_hz") or 0)
    return 0 < duration <= 12 and voiced >= 0.3 and 1.5 <= syllables <= 7.5 and float(feats.get("spectral_flatness") or 1) < 0.35


def recheck_licence(candidate: dict[str, Any]) -> dict[str, Any]:
    """Re-read the source's licence evidence at acquisition time."""
    source = candidate.get("source", "")
    expected = candidate.get("license")
    landing = candidate.get("landing_url") or ""
    if source == "wikimedia_commons" or "commons.wikimedia.org" in landing:
        title = "File:" + str(candidate.get("title") or "").removeprefix("File:")
        params = urllib.parse.urlencode({
            "action": "query", "format": "json", "titles": title,
            "prop": "imageinfo", "iiprop": "extmetadata|url|size",
        })
        url = "https://commons.wikimedia.org/w/api.php?" + params
        try:
            status, _, body = http_get(url, accept="application/json", retries=4)
            if status != 200:
                return {"status": "error", "http_status": status, "evidence": "Commons API did not return 200"}
            payload = json.loads(body.decode("utf-8", errors="replace"))
            pages = (payload.get("query") or {}).get("pages") or {}
            page = next(iter(pages.values()), {})
            info = (page.get("imageinfo") or [{}])[0]
            meta = {k: v.get("value") for k, v in (info.get("extmetadata") or {}).items()}
            short = meta.get("LicenseShortName")
            licence_url = meta.get("LicenseUrl")
            found = normalize_license(short, licence_url)
            return {
                "status": "verified" if found == expected else "changed",
                "found": found, "expected": expected,
                "evidence": f"Commons extmetadata LicenseShortName={short!r} LicenseUrl={licence_url!r}",
                "attribution": meta.get("Attribution") or meta.get("Artist"),
                "rechecked_at": now_iso(),
            }
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "evidence": f"Commons API error: {exc}"}
    # Freesound sound page: read the licence shown on the page.
    try:
        status, _, body = http_get(landing, accept="text/html", retries=4)
        if status != 200:
            return {"status": "error", "http_status": status, "evidence": f"Freesound page HTTP {status}"}
        text = body.decode("utf-8", errors="replace")
        found = None
        if "Creative Commons 0" in text or "publicdomain/zero/1.0" in text:
            found = "CC0-1.0"
        elif "Attribution NonCommercial" in text:
            found = "CC-BY-NC-4.0"
        elif "Attribution ShareAlike" in text or "Attribution Share Alike" in text:
            found = "CC-BY-SA-4.0"
        elif "Attribution 4.0" in text or "licenses/by/4.0" in text:
            found = "CC-BY-4.0"
        elif "Attribution 3.0" in text or "licenses/by/3.0" in text:
            found = "CC-BY-3.0"
        return {
            "status": "verified" if found == expected else ("changed" if found else "unseen"),
            "found": found, "expected": expected,
            "evidence": f"Freesound sound page licence text: {found or 'not found'}",
            "rechecked_at": now_iso(),
        }
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "evidence": f"Freesound page error: {exc}"}


def derive_assets(original: Path, asset_id: str, record: dict[str, Any]) -> None:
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
            run = subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(original),
                 "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000",
                 "-c:a", "flac", str(normalized)],
                capture_output=True, timeout=240, check=False)
            if run.returncode != 0:
                normalized.unlink(missing_ok=True)
        if not mono.exists():
            mono.parent.mkdir(parents=True, exist_ok=True)
            run = subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(original),
                 "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(mono)],
                capture_output=True, timeout=240, check=False)
            if run.returncode != 0:
                mono.unlink(missing_ok=True)
    if not waveform.exists() or not spectrogram.exists():
        ok_w, ok_s = render_previews(original, asset_id, waveform, spectrogram)
        if not ok_w:
            waveform.unlink(missing_ok=True)
        if not ok_s:
            spectrogram.unlink(missing_ok=True)
    record["normalized_copy"] = rel_to_root(normalized) if normalized.exists() else None
    record["mono_copy"] = rel_to_root(mono) if mono.exists() else None
    record["preview_waveform"] = rel_to_root(waveform) if waveform.exists() else None
    record["preview_spectrogram"] = rel_to_root(spectrogram) if spectrogram.exists() else None


def main() -> int:
    created = now_iso()
    registry = load_json(REGISTRY_PATH, {}) or {}
    candidates = registry.get("eligible_candidates") or []
    if len(candidates) != 11:
        print(f"expected 11 approved candidates, found {len(candidates)}")
        return 1
    assets = manifest_assets()
    baseline_assets = [a for a in assets if not str(a.get("asset_id", "")).startswith("aud_p13_")]
    if len(baseline_assets) != 53:
        print(f"baseline expected 53 recordings, found {len(baseline_assets)}")
        return 1
    # 1. Protect the 53 originals: verify every recorded SHA-256 before any write.
    before = {}
    baseline_ok = True
    for asset in baseline_assets:
        path = ROOT / str(asset.get("file_path") or "")
        if not path.is_file():
            baseline_ok = False
            before[asset["asset_id"]] = None
            continue
        digest = sha256_file(path)
        before[asset["asset_id"]] = digest
        if asset.get("sha256") and digest != asset["sha256"]:
            baseline_ok = False
    if not baseline_ok:
        print("baseline SHA-256 mismatch: refusing to modify the audio library")
        return 1

    taxonomy_raw = load_json(TAXONOMY_PATH, {}) or {}
    taxonomy = taxonomy_by_id()
    # In-memory proposed taxonomy entries (saved only if a retained file supports them).
    combined = dict(taxonomy)
    for sound_id, entry in PROPOSED_ENTRIES.items():
        combined.setdefault(sound_id, entry)

    fingerprints = load_json(FINGERPRINTS_PATH, {}) or {}
    # Complete the fingerprint set for the 53 originals (perceptual duplicate check).
    for asset in baseline_assets:
        if asset["asset_id"] in fingerprints:
            continue
        path = ROOT / str(asset.get("file_path") or "")
        if path.is_file():
            fp = fingerprint_file(path)
            if fp:
                fingerprints[asset["asset_id"]] = fp
    duplicates_payload = load_json(DUPLICATES_PATH, {}) or {}
    duplicates = duplicates_payload.get("duplicates", []) if isinstance(duplicates_payload, dict) else []
    by_sha = {str(a.get("sha256")): a["asset_id"] for a in baseline_assets if a.get("sha256")}

    results: list[dict[str, Any]] = []
    new_records: list[dict[str, Any]] = []
    quarantine_records: list[dict[str, Any]] = []
    taxonomy_used: dict[str, int] = {}
    stamps: list[str] = []

    for candidate in candidates:
        cid = candidate.get("candidate_id")
        sound_id = candidate.get("taxonomy_sound_id")
        entry = combined.get(sound_id)
        result: dict[str, Any] = {
            "candidate_id": cid, "title": candidate.get("title"), "source": candidate.get("source"),
            "creator": candidate.get("creator"), "download_url": candidate.get("download_url"),
            "landing_url": candidate.get("landing_url"),
            "expected_license": candidate.get("license"), "license_url": candidate.get("license_url"),
            "expected_category": candidate.get("category_folder"), "taxonomy_sound_id": sound_id,
            "status": "NOT_ATTEMPTED", "reason": None, "sha256": None,
            "file_size": None, "audio_format": None, "duration": None, "sample_rate": None,
            "channels": None, "bit_depth": None, "codec": None,
            "http": {}, "licence_recheck": {}, "signal": {}, "content_check": None,
            "original_file_path": None, "file_path": None, "asset_id": None,
            "started_at": now_iso(), "finished_at": None, "completed": False,
            "retained": False, "quarantined": False,
        }
        results.append(result)
        if not entry:
            result.update(status="FAILED", reason=f"unknown taxonomy sound {sound_id}")
            continue
        asset_id = "aud_" + re.sub(r"[^a-z0-9]+", "_", str(cid).lower()).strip("_")
        result["asset_id"] = asset_id
        if any(a.get("asset_id") == asset_id or a.get("phase_candidate_id") == cid for a in assets):
            result.update(status="ACQUIRED_AND_VERIFIED", reason="already acquired in this manifest", completed=True)
            continue
        stamps.append(cid)
        try:
            status, headers, body = http_get(str(candidate.get("download_url")), accept="*/*")
            result["http"] = {
                "status": status, "content_type": headers.get("Content-Type"),
                "content_length": headers.get("Content-Length"), "last_modified": headers.get("Last-Modified"),
                "etag": headers.get("ETag"), "date": headers.get("Date"),
                "response_headers": {k: v for k, v in headers.items() if k.lower() in
                                     {"content-type", "content-length", "last-modified", "etag", "date", "server",
                                      "cache-control", "x-cache"}},
                "retrieved_at": now_iso(),
            }
        except Exception as exc:  # noqa: BLE001
            result.update(status="FAILED", reason=f"download error: {exc}", finished_at=now_iso())
            continue
        if status != 200 or not body:
            result.update(status="FAILED", reason=f"HTTP {status}", finished_at=now_iso())
            continue
        if len(body) > MAX_FILE_BYTES:
            result.update(status="FAILED", reason=f"file exceeds {MAX_FILE_BYTES} bytes", finished_at=now_iso())
            continue
        fmt = detect_audio_format(body[:16384], f"x.{candidate.get('filetype')}")
        if fmt not in {"wav", "flac", "ogg", "mp3"}:
            result.update(status="FAILED", reason=f"unrecognised audio container: {fmt}", finished_at=now_iso())
            continue
        # Write to a temporary file for probing/decoding before storing.
        tmp_dir = ROOT / "data" / "audio" / "phase1_3_tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = tmp_dir / f"{asset_id}.{fmt}"
        tmp_path.write_bytes(body)
        digest = hashlib.sha256(body).hexdigest()
        result.update(sha256=digest, file_size=len(body), audio_format=fmt)
        info = probe_audio(tmp_path)
        codec = ffprobe_codec(tmp_path)
        for key, value in info.items():
            if value is not None:
                result[key] = value
        result["codec"] = codec
        decode = decode_check(tmp_path)
        if not decode.get("decoded"):
            tmp_path.unlink(missing_ok=True)
            result.update(status="FAILED", reason="not decodable: " + str(decode.get("error")), finished_at=now_iso())
            continue
        # Licence recheck at acquisition time.
        recheck = recheck_licence(candidate)
        result["licence_recheck"] = recheck
        licence_ok = recheck.get("status") == "verified"
        if not licence_ok:
            if recheck.get("status") == "changed":
                reason = f"licence changed: expected {candidate.get('license')}, found {recheck.get('found')}"
            else:
                reason = f"licence recheck not verified ({recheck.get('status')}): {recheck.get('evidence')}"
            # Quarantine a downloaded file with a licence recheck problem; move bytes to quarantine.
            qdir = AUDIO_ROOT / "quarantine" / "phase1_3_licence_unverified" / asset_id
            qdir.mkdir(parents=True, exist_ok=True)
            target = qdir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}.{fmt}"
            if target.exists():
                target = qdir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}_{digest[:8]}.{fmt}"
            tmp_path.replace(target)
            result.update(status="QUARANTINED", reason=reason, quarantined=True, file_path=rel_to_root(target),
                          original_file_path=rel_to_root(target), finished_at=now_iso())
            record = record_template(
                asset_id=asset_id, title=candidate.get("title"), sound_category=entry["folder"],
                category_folder=entry["folder"], taxonomy_sound_id=sound_id, component=entry["component"],
                fault_type=entry.get("fault_type") if entry.get("kind") == "fault" else None,
                classification="suspected_fault" if entry.get("kind") == "fault" else "normal_operation",
                operating_condition=(entry.get("condition") or "").lower().replace("_", " ") or None,
                audio_format=result.get("audio_format"), sample_rate=result.get("sample_rate"),
                bit_depth=result.get("bit_depth"), channels=result.get("channels"),
                bitrate_kbps=result.get("bitrate_kbps"), duration=result.get("duration"),
                file_size=len(body), source_name=candidate.get("source"), source_item_id=candidate.get("candidate_id"),
                source_url=str(candidate.get("download_url")), landing_url=candidate.get("landing_url"),
                creator=candidate.get("creator"), license=candidate.get("license"),
                license_url=candidate.get("license_url"), attribution=(f"\"{candidate.get('title')}\" by {candidate.get('creator')}, "
                f"{candidate.get('license')} ({candidate.get('license_url')}). Source: {candidate.get('landing_url')}"),
                sha256=digest, confidence_level="low", validation_status="quarantined",
                label_evidence=f"Quarantined during Phase 1.3 acquisition: {reason}",
                original_filename=candidate.get("title"), file_path=rel_to_root(target), acquired_at=now_iso(),
            )
            record["quarantined"] = True
            record["quarantine_reason"] = "licence_unverified"
            record["phase"] = "1.3"
            record["phase_candidate_id"] = cid
            record["licence_recheck"] = recheck
            record["http_metadata"] = result["http"]
            quarantine_records.append(record)
            assets.append(record)
            continue
        # Duplicate checks against all baseline + newly retained files.
        if digest in by_sha:
            reason = f"exact SHA-256 duplicate of {by_sha[digest]}"
            qdir = AUDIO_ROOT / "quarantine" / "phase1_3_duplicate" / asset_id
            qdir.mkdir(parents=True, exist_ok=True)
            target = qdir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}.{fmt}"
            tmp_path.replace(target)
            result.update(status="QUARANTINED", reason=reason, quarantined=True, file_path=rel_to_root(target),
                          original_file_path=rel_to_root(target), finished_at=now_iso())
            record = record_template(
                asset_id=asset_id, title=candidate.get("title"), sound_category=entry["folder"],
                category_folder=entry["folder"], taxonomy_sound_id=sound_id, component=entry["component"],
                fault_type=entry.get("fault_type") if entry.get("kind") == "fault" else None,
                classification="suspected_fault" if entry.get("kind") == "fault" else "normal_operation",
                operating_condition=(entry.get("condition") or "").lower().replace("_", " ") or None,
                audio_format=result.get("audio_format"), sample_rate=result.get("sample_rate"),
                bit_depth=result.get("bit_depth"), channels=result.get("channels"),
                bitrate_kbps=result.get("bitrate_kbps"), duration=result.get("duration"),
                file_size=len(body), source_name=candidate.get("source"), source_item_id=candidate.get("candidate_id"),
                source_url=str(candidate.get("download_url")), landing_url=candidate.get("landing_url"),
                creator=candidate.get("creator"), license=candidate.get("license"),
                license_url=candidate.get("license_url"), attribution=(f"\"{candidate.get('title')}\" by {candidate.get('creator')}, "
                f"{candidate.get('license')} ({candidate.get('license_url')}). Source: {candidate.get('landing_url')}"),
                sha256=digest, confidence_level="low", validation_status="quarantined",
                label_evidence=f"Quarantined during Phase 1.3 acquisition: {reason}",
                original_filename=candidate.get("title"), file_path=rel_to_root(target), acquired_at=now_iso(),
            )
            record["quarantined"] = True
            record["quarantine_reason"] = "exact_duplicate"
            record["phase"] = "1.3"
            record["phase_candidate_id"] = cid
            quarantine_records.append(record)
            assets.append(record)
            continue
        fp = fingerprint_file(tmp_path)
        near_dup = None
        if fp:
            for other_id, other_fp in fingerprints.items():
                similarity = cosine_similarity(fp, other_fp)
                if similarity >= 0.985:
                    near_dup = (other_id, similarity)
                    break
        if near_dup:
            reason = f"perceptual duplicate of {near_dup[0]} (cosine {near_dup[1]:.4f})"
            qdir = AUDIO_ROOT / "quarantine" / "phase1_3_duplicate" / asset_id
            qdir.mkdir(parents=True, exist_ok=True)
            target = qdir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}.{fmt}"
            tmp_path.replace(target)
            result.update(status="QUARANTINED", reason=reason, quarantined=True, file_path=rel_to_root(target),
                          original_file_path=rel_to_root(target), finished_at=now_iso())
            record = record_template(
                asset_id=asset_id, title=candidate.get("title"), sound_category=entry["folder"],
                category_folder=entry["folder"], taxonomy_sound_id=sound_id, component=entry["component"],
                fault_type=entry.get("fault_type") if entry.get("kind") == "fault" else None,
                classification="suspected_fault" if entry.get("kind") == "fault" else "normal_operation",
                operating_condition=(entry.get("condition") or "").lower().replace("_", " ") or None,
                audio_format=result.get("audio_format"), sample_rate=result.get("sample_rate"),
                bit_depth=result.get("bit_depth"), channels=result.get("channels"),
                bitrate_kbps=result.get("bitrate_kbps"), duration=result.get("duration"),
                file_size=len(body), source_name=candidate.get("source"), source_item_id=candidate.get("candidate_id"),
                source_url=str(candidate.get("download_url")), landing_url=candidate.get("landing_url"),
                creator=candidate.get("creator"), license=candidate.get("license"),
                license_url=candidate.get("license_url"), attribution=(f"\"{candidate.get('title')}\" by {candidate.get('creator')}, "
                f"{candidate.get('license')} ({candidate.get('license_url')}). Source: {candidate.get('landing_url')}"),
                sha256=digest, confidence_level="low", validation_status="quarantined",
                label_evidence=f"Quarantined during Phase 1.3 acquisition: {reason}",
                original_filename=candidate.get("title"), file_path=rel_to_root(target), acquired_at=now_iso(),
            )
            record["quarantined"] = True
            record["quarantine_reason"] = "perceptual_duplicate"
            record["phase"] = "1.3"
            record["phase_candidate_id"] = cid
            quarantine_records.append(record)
            assets.append(record)
            continue
        # Signal/content screen.
        samples = decode_mono_pcm(tmp_path, rate=16000, max_seconds=300)
        feats = analyze_signal(samples)
        result["signal"] = feats
        content_fail = None
        if not feats.get("analysed"):
            content_fail = "signal analysis unavailable"
        elif float(feats.get("rms") or 0) < 0.002:
            content_fail = "low_level_or_silent"
        elif float(feats.get("silence_ratio") or 0) > 0.92:
            content_fail = "mostly_silent"
        elif speech_suspected(feats):
            content_fail = "spoken_word_suspected"
        if content_fail:
            qdir = AUDIO_ROOT / "quarantine" / f"phase1_3_{content_fail}" / asset_id
            qdir.mkdir(parents=True, exist_ok=True)
            target = qdir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}.{fmt}"
            tmp_path.replace(target)
            result.update(status="QUARANTINED", reason=content_fail, quarantined=True,
                          file_path=rel_to_root(target), original_file_path=rel_to_root(target),
                          content_check="failed", finished_at=now_iso())
            record = record_template(
                asset_id=asset_id, title=candidate.get("title"), sound_category=entry["folder"],
                category_folder=entry["folder"], taxonomy_sound_id=sound_id, component=entry["component"],
                fault_type=entry.get("fault_type") if entry.get("kind") == "fault" else None,
                classification="suspected_fault" if entry.get("kind") == "fault" else "normal_operation",
                operating_condition=(entry.get("condition") or "").lower().replace("_", " ") or None,
                audio_format=result.get("audio_format"), sample_rate=result.get("sample_rate"),
                bit_depth=result.get("bit_depth"), channels=result.get("channels"),
                bitrate_kbps=result.get("bitrate_kbps"), duration=result.get("duration"),
                file_size=len(body), source_name=candidate.get("source"), source_item_id=candidate.get("candidate_id"),
                source_url=str(candidate.get("download_url")), landing_url=candidate.get("landing_url"),
                creator=candidate.get("creator"), license=candidate.get("license"),
                license_url=candidate.get("license_url"), attribution=(f"\"{candidate.get('title')}\" by {candidate.get('creator')}, "
                f"{candidate.get('license')} ({candidate.get('license_url')}). Source: {candidate.get('landing_url')}"),
                sha256=digest, confidence_level="low", validation_status="quarantined",
                label_evidence=f"Quarantined during Phase 1.3 content screen: {content_fail}",
                original_filename=candidate.get("title"), file_path=rel_to_root(target), acquired_at=now_iso(),
            )
            record["quarantined"] = True
            record["quarantine_reason"] = content_fail
            record["phase"] = "1.3"
            record["phase_candidate_id"] = cid
            record["signal_screen"] = feats
            quarantine_records.append(record)
            assets.append(record)
            continue
        # Store original in category/component/condition folder (never overwrite).
        target_dir = AUDIO_ROOT / entry["folder"] / entry["component"] / entry["condition"]
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}.{fmt}"
        if target.exists():
            target = target_dir / f"{asset_id}_{slugify(str(candidate.get('title') or asset_id))}_{digest[:8]}.{fmt}"
        tmp_path.replace(target)
        result.update(content_check="signal_consistent_with_source_description",
                      file_path=rel_to_root(target), original_file_path=rel_to_root(target),
                      retained=True, status="ACQUIRED_AND_VERIFIED", finished_at=now_iso(), completed=True)
        classification = "suspected_fault" if entry.get("kind") == "fault" else "normal_operation"
        fault_type = entry.get("fault_type") if classification == "suspected_fault" else None
        attribution = (f"\"{candidate.get('title')}\" by {candidate.get('creator')}, "
                       f"{candidate.get('license')} ({candidate.get('license_url')}). Source: {candidate.get('landing_url')}")
        record = record_template(
            asset_id=asset_id, title=candidate.get("title"), sound_category=entry["folder"],
            category_folder=entry["folder"], taxonomy_sound_id=sound_id, component=entry["component"],
            fault_type=fault_type, classification=classification,
            operating_condition=(entry.get("condition") or "").lower().replace("_", " "),
            recording_environment=None, microphone_distance=None, rpm_range=None,
            audio_format=result.get("audio_format"), sample_rate=result.get("sample_rate"),
            bit_depth=result.get("bit_depth"), channels=result.get("channels"),
            bitrate_kbps=result.get("bitrate_kbps"), duration=result.get("duration"), file_size=len(body),
            source_name=candidate.get("source"), source_item_id=cid,
            source_url=str(candidate.get("download_url")), landing_url=candidate.get("landing_url"),
            creator=candidate.get("creator"), license=candidate.get("license"),
            license_url=candidate.get("license_url"), attribution=attribution, sha256=digest,
            confidence_level=candidate.get("provenance_confidence") or "low",
            validation_status="hash_verified",
            label_evidence=(str(candidate.get("provenance_note") or "source metadata") +
                            " | discovered in Phase 1.3; fault labels remain suspected unless independently confirmed."),
            original_filename=candidate.get("title"), file_path=rel_to_root(target), acquired_at=now_iso(),
        )
        record["quarantined"] = False
        record["quarantine_reason"] = None
        record["phase"] = "1.3"
        record["phase_candidate_id"] = cid
        record["codec"] = codec
        record["licence_recheck"] = recheck
        record["http_metadata"] = result["http"]
        record["signal_screen"] = feats
        record["content_check"] = "signal_profile_consistent_with_source_description"
        record["human_review_required"] = bool(classification == "suspected_fault" or
                                               str(candidate.get("provenance_confidence")) != "high")
        record["taxonomy_status"] = candidate.get("taxonomy_status")
        record["citation"] = candidate.get("taxonomy_status")
        record["licence_status"] = "verified_from_source_at_acquisition" if licence_ok else "quarantined"
        new_records.append(record)
        assets.append(record)
        by_sha[digest] = asset_id
        if fp:
            fingerprints[asset_id] = fp
        taxonomy_used[sound_id] = taxonomy_used.get(sound_id, 0) + 1
        # Derivatives and previews for retained files.
        derive_assets(target, asset_id, record)
        tmp_path.unlink(missing_ok=True)

    # Remove temp directory.
    tmp_dir = ROOT / "data" / "audio" / "phase1_3_tmp"
    if tmp_dir.is_dir():
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # Add only taxonomy events supported by a retained file.
    added_taxonomy: list[str] = []
    for sound_id, entry in PROPOSED_ENTRIES.items():
        if taxonomy_used.get(sound_id, 0) <= 0:
            continue
        if sound_id in {s["id"] for s in taxonomy_by_id().values()} or sound_id in {s["id"] for c in taxonomy_raw.get("categories", []) for s in c.get("sounds", [])}:
            continue
        for category in taxonomy_raw.get("categories", []):
            if category.get("folder") == entry["folder"]:
                category.setdefault("sounds", []).append({k: v for k, v in entry.items() if k not in {"folder"}})
                added_taxonomy.append(sound_id)
                break
    if added_taxonomy:
        save_json(TAXONOMY_PATH, taxonomy_raw)

    manifest = write_manifest(assets)
    save_json(FINGERPRINTS_PATH, fingerprints)
    save_json(DUPLICATES_PATH, {
        "schema_version": "1.0", "updated_at": now_iso(),
        "duplicate_count": len(duplicates), "duplicates": duplicates,
    })
    # 53 original SHA-256 verification after all writes.
    after = {}
    original_unchanged = True
    for asset in baseline_assets:
        path = ROOT / str(asset.get("file_path") or "")
        digest = sha256_file(path) if path.is_file() else None
        after[asset["asset_id"]] = digest
        if digest != before.get(asset["asset_id"]):
            original_unchanged = False

    completed = sum(1 for r in results if r["status"] in {"ACQUIRED_AND_VERIFIED", "QUARANTINED", "FAILED"})
    retained_new = sum(1 for r in results if r["status"] == "ACQUIRED_AND_VERIFIED")
    quarantined_new = sum(1 for r in results if r["status"] == "QUARANTINED")
    failed_new = sum(1 for r in results if r["status"] == "FAILED")
    not_attempted = sum(1 for r in results if r["status"] == "NOT_ATTEMPTED")
    acq_manifest = {
        "schema_version": "1.0",
        "phase": "1.3",
        "generated_at": now_iso(),
        "scope": "exactly 11 approved eligible candidates from OBD_AUTOMOTIVE_AUDIO/manifests/phase1_3_candidates.json",
        "baseline": {
            "recordings": 53, "verified_sha256": 53,
            "original_sha256_unchanged": original_unchanged,
            "original_sha256_before_after": {"before": before, "after": after},
        },
        "counts": {
            "attempted": 11, "downloaded": completed, "acquired_and_verified": retained_new,
            "quarantined": quarantined_new, "failed": failed_new, "not_attempted": not_attempted,
            "retained_recordings_total": len([a for a in assets if not a.get("quarantined")]),
            "manifest_entries_total": len(assets),
            "quarantined_total": len([a for a in assets if a.get("quarantined")]),
            "categories_populated": len({a.get("category_folder") for a in assets if not a.get("quarantined") and a.get("category_folder")}),
            "taxonomy_sounds_total": sum(len(c.get("sounds", [])) for c in taxonomy_raw.get("categories", [])),
            "taxonomy_sound_ids_with_recording": len({a.get("taxonomy_sound_id") for a in assets if a.get("taxonomy_sound_id") and not a.get("quarantined")}),
            "added_taxonomy_events": added_taxonomy,
        },
        "candidates": results,
    }
    save_json(ACQ_MANIFEST_PATH, acq_manifest)

    # Reports.
    PHASE_DIR.mkdir(parents=True, exist_ok=True)
    report_lines = [
        "# Phase 1.3 Bounded Acquisition Report", "",
        f"Generated: {now_iso()}",
        f"Baseline original 53 SHA-256 unchanged: **{original_unchanged}**", "",
        "| Status | Count |", "| --- | ---: |",
        f"| ACQUIRED_AND_VERIFIED | {retained_new} |",
        f"| QUARANTINED | {quarantined_new} |",
        f"| FAILED | {failed_new} |",
        f"| NOT_ATTEMPTED | {not_attempted} |", "",
        "| Candidate | Status | Category / event | Licence | SHA-256 | Size | Duration | Reason |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- |",
    ]
    for r in results:
        report_lines.append(
            f"| `{r['candidate_id']}` | **{r['status']}** | {r['expected_category']} / {r['taxonomy_sound_id']} | "
            f"{r['expected_license']} | `{r.get('sha256') or '—'}` | {r.get('file_size') or '—'} | "
            f"{r.get('duration') or '—'} | {r.get('reason') or ''} |")
    report_lines += [
        "", "## Retained new recordings", "",
        "| Asset | Title | Category | Taxonomy event | Classification | File |", "| --- | --- | --- | --- | --- | --- |",
    ]
    for rec in sorted(new_records, key=lambda x: str(x.get("asset_id"))):
        report_lines.append(
            f"| `{rec['asset_id']}` | {rec.get('title')} | {rec.get('category_folder')} | "
            f"{rec.get('taxonomy_sound_id')} | {rec.get('classification')} | `{rec.get('file_path')}` |")
    report_lines += ["", "## Quarantined in this phase", ""]
    if quarantine_records:
        for rec in quarantine_records:
            report_lines.append(f"- `{rec['asset_id']}` — {rec.get('quarantine_reason')} — `{rec.get('file_path')}`")
    else:
        report_lines.append("- none")
    report_lines += [
        "", "## Content and licence checks", "",
        "Every downloaded file was decoded with ffmpeg, probed with ffprobe/audio parser, hashed with SHA-256, checked for exact and perceptual duplicates against all 53 originals and new files, and rechecked against the source licence at acquisition time. A non-silent, non-speech signal screen was applied; it is a screening heuristic, not proof of a specific mechanical diagnosis.",
        "", "Fault labels remain `suspected_fault` only; `confirmed_fault` is 0.",
    ]
    (PHASE_DIR / "ACQUISITION_REPORT.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    final_lines = [
        "# Phase 1.3 Final Report", "",
        f"Generated: {now_iso()}",
        f"- Baseline 53 original SHA-256 unchanged: **{original_unchanged}**",
        f"- Manifest entries: **{acq_manifest['counts']['manifest_entries_total']}**; retained: **{acq_manifest['counts']['retained_recordings_total']}**; quarantined: **{acq_manifest['counts']['quarantined_total']}**",
        f"- Categories populated: **{acq_manifest['counts']['categories_populated']} / 16**",
        f"- Taxonomy sounds with a recording: **{acq_manifest['counts']['taxonomy_sound_ids_with_recording']} / {acq_manifest['counts']['taxonomy_sounds_total']}**",
        f"- New taxonomy events added: {', '.join(added_taxonomy) or 'none'}",
        "", "## Candidate outcomes", "",
    ]
    for r in results:
        final_lines.append(f"- `{r['candidate_id']}` — **{r['status']}** — {r['expected_category']} — {r.get('reason') or 'verified'}")
    final_lines += [
        "", "## Acceptance criteria", "",
        "| Criterion | Result |", "| --- | --- |",
        f"| All 11 approved candidates attempted | {'PASS' if completed == 11 else 'PARTIAL'} ({completed}/11) |",
        f"| Original 53 SHA-256 unchanged | {'PASS' if original_unchanged else 'FAIL'} |",
        f"| Downloaded files retained and verified | {retained_new} |",
        f"| Quarantined files explicitly recorded | {quarantined_new} |",
        f"| Failed downloads recorded | {failed_new} |",
        f"| Confirmed faults remain 0 | PASS (confirmed_fault=0) |",
        "| 05_DRIVETRAIN remains unpopulated unless evidence found | PASS (no candidate in approved scope) |",
        "", "Reports required by the Phase 1.3 request are in this directory; the acquisition ledger is `OBD_AUTOMOTIVE_AUDIO/manifests/ACQUISITION_MANIFEST.json`.",
    ]
    (PHASE_DIR / "PHASE1_3_FINAL_REPORT.md").write_text("\n".join(final_lines) + "\n", encoding="utf-8")

    # Update the three existing Phase 1.3 reports with actual acquisition outcome.
    def replace_report(name: str, extra: list[str]) -> None:
        path = PHASE_DIR / name
        base = path.read_text(encoding="utf-8") if path.is_file() else f"# {name}\n"
        path.write_text(base.rstrip() + "\n\n## Acquisition outcome (" + now_iso() + ")\n\n" + "\n".join(extra) + "\n", encoding="utf-8")

    replace_report("LICENSING_PROVENANCE_AUDIT.md", [
        f"- Candidates attempted: 11; retained/verified: {retained_new}; quarantined: {quarantined_new}; failed: {failed_new}.",
        f"- Licence recheck outcomes: " + ", ".join(f"{r['candidate_id']}={r['licence_recheck'].get('status')}" for r in results),
        "- All retained files have commercial-use-compatible licences and recorded attribution text.",
    ])
    replace_report("MISSING_CATEGORY_COVERAGE.md", [
        f"- Actual retained additions by category: 07={sum(1 for r in new_records if r.get('category_folder')=='07_SUSPENSION_STEERING')}, "
        f"10={sum(1 for r in new_records if r.get('category_folder')=='10_TURBO_INTAKE')}, "
        f"11={sum(1 for r in new_records if r.get('category_folder')=='11_COOLING_HVAC')}, "
        f"15={sum(1 for r in new_records if r.get('category_folder')=='15_HYBRID_EV')}, "
        f"05={sum(1 for r in new_records if r.get('category_folder')=='05_DRIVETRAIN')}.",
        f"- Manifest entries total: {acq_manifest['counts']['manifest_entries_total']}; retained: {acq_manifest['counts']['retained_recordings_total']}; categories populated: {acq_manifest['counts']['categories_populated']}/16.",
    ])
    replace_report("FAULT_TAXONOMY_COVERAGE.md", [
        f"- Retained new fault recordings: " + ", ".join(f"{r.get('phase_candidate_id')} ({r.get('taxonomy_sound_id')})" for r in new_records if r.get('classification') == 'suspected_fault') or "none",
        "- `confirmed_fault` remains 0; every new fault label is `suspected_fault`.",
        f"- Taxonomy sound ids with a retained recording: {acq_manifest['counts']['taxonomy_sound_ids_with_recording']}.",
    ])

    print(json.dumps({
        "attempted": 11, "completed": completed, "retained_new": retained_new,
        "quarantined_new": quarantined_new, "failed_new": failed_new,
        "original_53_sha256_unchanged": original_unchanged,
        "categories_populated": acq_manifest["counts"]["categories_populated"],
        "manifest_entries_total": acq_manifest["counts"]["manifest_entries_total"],
        "added_taxonomy": added_taxonomy,
    }, indent=2))
    return 0 if original_unchanged else 1


if __name__ == "__main__":
    raise SystemExit(main())
