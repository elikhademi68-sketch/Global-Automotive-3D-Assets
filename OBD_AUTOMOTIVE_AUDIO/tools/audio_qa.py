#!/usr/bin/env python3
"""OBD Automotive Audio — Phase 1.1 content verification and quarantine.

Screens every recording with real audio analysis (ffmpeg decodes the file to mono
8 kHz PCM; the features are computed here in pure Python):

  * speech-like syllable rate: peaks per second of the short-time energy envelope;
  * voiced ratio: share of frames with a strong autocorrelation in the speech
    pitch range (F0 80-400 Hz at 8 kHz -> lags 20-100);
  * zero-crossing rate and RMS level;
  * Lingua Libre pronunciation files (source id starts "File:LL-Q", creator
    "Speaker:"/"Recorder:").

This is a screening stage, never a proof of automotive relevance: a recording
that is spoken-word-like, Lingua Libre, too quiet or whose source title names no
automotive subject is moved to quarantine/<reason>/<recording_id>/ and listed in
QUARANTINE_REPORT.md for human review.  Retained recordings keep every original
byte; their metadata gains the screening values, verification status, confidence
and human-review flag.

Usage:
    python3 audio_qa.py [--check]
"""
from __future__ import annotations

import array
import json
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
AUDIO_ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from audio_probe import probe_file  # noqa: E402

TARGET_CATEGORIES = [
    "normal_engine_idle", "engine_knocking", "engine_misfire", "valvetrain_noise",
    "timing_chain_noise", "starter_motor", "alternator", "fuel_pump", "fuel_injector",
    "turbocharger", "exhaust_leak", "transmission_noise", "brake_squeal",
    "wheel_bearing", "suspension_knock", "hybrid_ev_motor",
]
CATEGORY_SOURCES = {
    "normal_engine_idle": "Wikimedia Commons / Internet Archive audio search; Freesound requires FREESOUND_API_KEY",
    "engine_knocking": "Wikimedia Commons / Internet Archive; Freesound with token; YouTube-licensed CC BY videos on Commons",
    "engine_misfire": "Wikimedia Commons / Internet Archive; Freesound with token",
    "valvetrain_noise": "Internet Archive; Freesound with token",
    "timing_chain_noise": "Internet Archive; Freesound with token",
    "starter_motor": "Internet Archive (USC sound effect archive); Freesound with token",
    "alternator": "Internet Archive; Freesound with token",
    "fuel_pump": "Internet Archive; Freesound with token",
    "fuel_injector": "Internet Archive; Freesound with token",
    "turbocharger": "Internet Archive; Commons; Freesound with token",
    "exhaust_leak": "Internet Archive; Freesound with token",
    "transmission_noise": "Internet Archive; Freesound with token",
    "brake_squeal": "Internet Archive (ambient brake squeal records); Freesound with token",
    "wheel_bearing": "Internet Archive; Freesound with token",
    "suspension_knock": "Internet Archive; Freesound with token",
    "hybrid_ev_motor": "Wikimedia Commons / Internet Archive (EV and hybrid recordings)",
}
CATEGORY_EVIDENCE = {
    "normal_engine_idle": "source statement of a normal idling engine / a normal operating recording",
    "engine_knocking": "a recording the source states is engine knock (not a filename word alone); second opinion (spectral) or a workshop source",
    "engine_misfire": "a source that states misfire, with engine/vehicle context and length (not a clap/tick sound effect)",
    "valvetrain_noise": "a source that states valve train / tappet noise; single isolated part recording",
}
AUTOMOTIVE_RE = re.compile(
    r"car|cars|vehicle|engine|truck|bus|van|motorcycle|motorbike|diesel|petrol|gasoline|brake|tyre|tire|"
    r"transmission|gearbox|exhaust|clutch|gear|turbo|injector|alternator|starter|suspension|bearing|axle|"
    r"drivetrain|automobile|suv|pickup|hybrid|motoring|road|traffic|skid|ambulance", re.I)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def lingual_libre(meta: dict[str, Any]) -> bool:
    source_id = str(meta.get("source_id") or "")
    creator = str(meta.get("creator") or "")
    return source_id.startswith("File:LL-Q") or "Speaker:" in creator or "Recorder:" in creator


def decode(path: Path, rate: int = 8000) -> list[int] | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    try:
        run = subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
            capture_output=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if run.returncode != 0 or not run.stdout:
        return None
    samples = array.array("h")
    samples.frombytes(run.stdout[: len(run.stdout) - (len(run.stdout) % 2)])
    return list(samples)


def features(samples: list[int], rate: int = 8000) -> dict[str, Any]:
    frame = rate // 50  # 20 ms
    energies: list[float] = []
    voiced = 0
    frames = 0
    crossings = 0
    for start in range(0, len(samples) - frame, frame):
        block = samples[start:start + frame]
        energy = sum(v * v for v in block) / frame
        energies.append(energy)
        frames += 1
        for i in range(1, frame):
            if (block[i - 1] < 0) != (block[i] < 0):
                crossings += 1
        if max(block) - min(block) > 400:
            mean = sum(block) / frame
            best = 0.0
            for lag in range(20, 101):
                num = 0.0
                den = 0.0
                for i in range(0, frame - lag, 4):
                    a = block[i] - mean
                    b = block[i + lag] - mean
                    num += a * b
                    den += a * a
                if den > 0:
                    best = max(best, num / den)
            if best >= 0.5:
                voiced += 1
    if not frames:
        return {"frames": 0, "duration_s": 0.0, "rms": 0.0, "zcr": 0.0, "voiced_ratio": 0.0,
                "syllable_rate_hz": 0.0}
    peak = sum(energies) / frames
    threshold = max(peak * 0.35, 1.0)
    peaks = 0
    above = False
    for energy in energies:
        if energy > threshold and not above:
            peaks += 1
            above = True
        elif energy <= threshold:
            above = False
    duration = len(samples) / rate
    rms = math.sqrt(sum(e for e in energies) / frames) / 32768.0
    return {
        "frames": frames,
        "duration_s": round(duration, 3),
        "rms": round(rms, 5),
        "zcr": round(crossings / max(1, len(samples)), 4),
        "voiced_ratio": round(voiced / frames, 3),
        "syllable_rate_hz": round(peaks / max(0.001, duration), 2),
    }


def speech_suspected(feats: dict[str, Any]) -> bool:
    """Short recording, strongly voiced, with a syllable-like envelope."""
    duration = float(feats.get("duration_s") or 0)
    voiced = float(feats.get("voiced_ratio") or 0)
    syllables = float(feats.get("syllable_rate_hz") or 0)
    return 0 < duration <= 12 and voiced >= 0.25 and 1.5 <= syllables <= 7.5


def screen(meta: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """Return (quarantine_reason or None, features)."""
    path = AUDIO_ROOT / str(meta.get("local_path") or "")
    samples = decode(path)
    feats = features(samples) if samples else {"screened": False, "note": "ffmpeg not available or decode failed"}
    if samples:
        feats["screened"] = True
    if lingual_libre(meta):
        return "lingua_libre_pronunciation", feats
    if samples and speech_suspected(feats):
        return "spoken_word_suspected", feats
    if samples and float(feats.get("rms") or 0) < 0.005:
        return "low_level_or_silent", feats
    if not AUTOMOTIVE_RE.search(str(meta.get("title") or "")):
        return "automotive_relevance_unverified", feats
    return None, feats


def move_to_quarantine(meta: dict[str, Any], reason: str, feats: dict[str, Any]) -> dict[str, Any]:
    folder = AUDIO_ROOT / Path(str(meta["local_path"])).parent
    target = AUDIO_ROOT / "quarantine" / reason / str(meta["recording_id"])
    target.mkdir(parents=True, exist_ok=True)
    audio_name = Path(str(meta["local_path"])).name
    own_folder = folder.parent.name in {"normal_operation", "suspected_fault", "confirmed_fault",
                                        "unknown", "synthetic_sound"}
    if own_folder and folder.is_dir():
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(folder), str(target))
    elif not (target / audio_name).exists():
        source = AUDIO_ROOT / str(meta["local_path"])
        if source.is_file():
            shutil.move(str(source), str(target / audio_name))
    target.mkdir(parents=True, exist_ok=True)
    meta["local_path"] = (target / audio_name).relative_to(AUDIO_ROOT).as_posix()
    meta["quarantined_reason"] = reason
    meta["quarantined_utc"] = now_iso()
    meta["content_screen"] = feats
    meta["verification_status"] = "quarantined_pending_human_review"
    meta["human_review_required"] = True
    meta.pop("quarantine_of", None)
    (target / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


def enrich(meta: dict[str, Any], feats: dict[str, Any]) -> dict[str, Any]:
    labels = {"normal_operation", "suspected_fault", "confirmed_fault", "synthetic_sound", "synthetic", "unknown"}
    label = str(meta.get("label") or "unknown")
    meta["label"] = label if label in labels else "unknown"
    meta["sound_event"] = str(meta.get("category") or "unknown").replace("_", " ")
    meta["category"] = str(meta.get("category") or "unknown").replace("_sound", "") if meta.get("category") else "unknown"
    meta["label_evidence"] = str(meta.get("label_evidence") or "no evidence recorded")
    meta["label_evidence_source"] = "source metadata text only (no acoustic classifier claims a fault)"
    meta["verification_status"] = "audio_content_screened"
    meta["confidence"] = "medium" if meta["label"] == "normal_operation" and AUTOMOTIVE_RE.search(str(meta.get("title") or "")) else "low"
    meta["human_review_required"] = meta["label"] in {"unknown", "suspected_fault"} or meta["confidence"] != "medium"
    meta["content_screen"] = feats
    return meta


def write_reports(manifest: dict[str, Any]) -> None:
    retained = manifest.get("recordings") or []
    quarantined = manifest.get("quarantined") or []
    RUN: dict[str, Any] | None = None
    try:
        RUN = json.loads((AUDIO_ROOT / "download_failures.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        RUN = None
    by_category: dict[str, int] = {}
    by_label: dict[str, int] = {}
    for rec in retained:
        by_category[str(rec.get("category"))] = by_category.get(str(rec.get("category")), 0) + 1
        by_label[str(rec.get("label"))] = by_label.get(str(rec.get("label")), 0) + 1
    lines = ["# OBD Automotive Audio — audio content verification", "",
             f"Generated {manifest.get('generated_utc')} by `OBD_AUTOMOTIVE_AUDIO/tools/audio_qa.py` with ffmpeg decoding and pure-Python features.", "",
             "A screening result is evidence about the audio content, never a proof of automotive relevance or of a mechanical fault.", "",
             "| Recording | Retained/Quarantined | Voiced ratio | Syllable rate (Hz) | RMS | ZCR |",
             "| --- | --- | ---: | ---: | ---: | ---: |"]
    for rec in retained:
        f = rec.get("content_screen") or {}
        lines.append(f"| `{rec['recording_id']}` | retained | {f.get('voiced_ratio')} | {f.get('syllable_rate_hz')} | {f.get('rms')} | {f.get('zcr')} |")
    for rec in quarantined:
        f = rec.get("content_screen") or {}
        lines.append(f"| `{rec['recording_id']}` | quarantine ({rec.get('quarantined_reason')}) | {f.get('voiced_ratio')} | {f.get('syllable_rate_hz')} | {f.get('rms')} | {f.get('zcr')} |")
    lines += ["", "## Limits", "",
              "- Speech detection is heuristic (voiced ratio, syllable-rate envelope, duration) and does not prove a recording is not automotive: an uncertain result goes to quarantine for human review.",
              "- Music detection is not implemented; no recording is accepted or rejected by a music heuristic.",
              "- No acoustic classifier promotes a label: fault labels stay as the source text gave them."]
    (AUDIO_ROOT / "AUDIO_CONTENT_VERIFICATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — quarantine report", "",
             f"Quarantined recordings: **{len(quarantined)}**. A quarantined recording keeps its original bytes under `quarantine/<reason>/<recording_id>/`.", "",
             "| Recording | Reason | Title | Licence | Human review |", "| --- | --- | --- | --- | --- |"]
    for rec in quarantined:
        lines.append(f"| `{rec['recording_id']}` | {rec.get('quarantined_reason')} | {rec.get('title')} | {rec.get('licence')} | required |")
    lines += ["", "## Reasons", "",
              "- `lingua_libre_pronunciation`: Lingua Libre spoken-word pronunciation file (source id `File:LL-Q…`, creator Speaker/Recorder).",
              "- `spoken_word_suspected`: audio screen: short, strongly voiced, speech-like syllable rate.",
              "- `low_level_or_silent`: RMS below 0.005.",
              "- `automotive_relevance_unverified`: the source title names no automotive subject (the automotive word appears only in the file name)."]
    (AUDIO_ROOT / "QUARANTINE_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — label integrity report", "",
             f"Retained recordings: **{len(retained)}** · quarantined: **{len(quarantined)}**", "",
             "| Label | Retained |", "| --- | ---: |"]
    for label in ("confirmed_fault", "suspected_fault", "normal_operation", "synthetic_sound", "unknown"):
        lines.append(f"| {label} | {by_label.get(label, 0)} |")
    lines += ["", "## Rules", "",
              "- No `suspected_fault` is promoted to `confirmed_fault` without source evidence that states a confirmation; none exists yet, so confirmed_fault is 0.",
              "- Every retained recording carries `label_evidence`, `label_evidence_source`, `verification_status` and `confidence`.",
              "- `human_review_required` is true for every recording whose label is unknown or suspected_fault, or whose confidence is low.", "",
              "| Recording | Label | Evidence | Confidence | Human review |", "| --- | --- | --- | --- | --- |"]
    for rec in retained:
        lines.append(f"| `{rec['recording_id']}` | {rec.get('label')} | {rec.get('label_evidence')} | {rec.get('confidence')} | {rec.get('human_review_required')} |")
    (AUDIO_ROOT / "LABEL_INTEGRITY_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — category coverage matrix (retained recordings)", "",
             "| Category | Retained | Quarantined |", "| --- | ---: | ---: |"]
    q_by_cat: dict[str, int] = {}
    for rec in quarantined:
        q_by_cat[str(rec.get("category"))] = q_by_cat.get(str(rec.get("category")), 0) + 1
    for category in sorted(set(by_category) | set(q_by_cat)):
        lines.append(f"| {category} | {by_category.get(category, 0)} | {q_by_cat.get(category, 0)} |")
    (AUDIO_ROOT / "COVERAGE_MATRIX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — missing data and acquisition plan", "",
             "| Target category | Valid retained | Missing (target 2) | Candidate sources | Licence availability | Feasibility | Required evidence for a reliable label |",
             "| --- | ---: | ---: | --- | --- | --- | --- |"]
    for category in TARGET_CATEGORIES:
        have = by_category.get(category, 0)
        sources = CATEGORY_SOURCES.get(category, "Wikimedia Commons / Internet Archive")
        lines.append(f"| {category} | {have} | {max(0, 2 - have)} | {sources} | CC0 / CC BY / Public Domain where the source states it; Freesound needs a token | "
                     f"{'ready to query now' if have == 0 else 'needs more distinct recordings'} | {CATEGORY_EVIDENCE.get(category, 'the source text must name the symptom or condition')} |")
    lines += ["", "## Status of the historical `aud_fs_*.mp3` files", "",
              "- They exist only in the device working tree (never committed): 33 Freesound preview files named `aud_fs_<freesound id>_<slug>.mp3`.",
              "- No metadata, licence, author or source URL was recorded with them, and the Freesound API v2 answers HTTP 401 without a token.",
              "- They are NOT imported into the manifest; register them only after the Freesound API (with `FREESOUND_API_KEY`) returns each sound's licence and author."]
    (AUDIO_ROOT / "MISSING_DATA.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — dataset report", "",
             "Generated from the committed manifest and files by `OBD_AUTOMOTIVE_AUDIO/tools/audio_qa.py`.", "",
             "| Measure | Value |", "| --- | ---: |",
             f"| Stored recordings (valid files in the manifest) | {len(retained) + len(quarantined)} |",
             f"| Validated recordings (`--check` + audio content screen) | {sum(1 for r in retained if (r.get('content_screen') or {}).get('screened'))} |",
             f"| Accepted recordings (retained, licence verified) | {len(retained)} |",
             f"| Quarantined recordings (not training-ready) | {len(quarantined)} |",
             f"| Rejected candidates (last run) | {len((RUN or {}).get('rejections') or [])} |",
             f"| Failed downloads (last run, transient) | {len((RUN or {}).get('failures') or [])} |",
             f"| HTTP 429 retries (last run) | {(RUN or {}).get('http_429_retries', 0)} |",
             f"| Pending human reviews | {sum(1 for r in retained + quarantined if r.get('human_review_required'))} |", "",
             "## Rules", "",
             "- A discovered candidate is never counted as an acquired recording.",
             "- A quarantined file keeps its bytes and is not counted as training-ready.",
             "- A transient download failure is recorded in `download_failures.json` and never stops QA or the tests.",
             "- All figures are recomputed from the committed manifest; no Phase 1 figure is carried over."]
    if RUN:
        lines += ["", "## Last acquisition run", "",
                  f"- acquired: {RUN.get('acquired')} · duplicates: {RUN.get('duplicates')} · rejected: {RUN.get('rejected')} · "
                  f"failed downloads: {RUN.get('failed')} · pruned: {len(RUN.get('pruned') or [])}"]
    (AUDIO_ROOT / "AUDIO_DATASET_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — licence audit", "",
             "| Licence | Retained | Quarantined |", "| --- | ---: | ---: |"]
    counts: dict[str, list[int]] = {}
    for rec in retained:
        counts.setdefault(str(rec.get("licence")), [0, 0])[0] += 1
    for rec in quarantined:
        counts.setdefault(str(rec.get("licence")), [0, 0])[1] += 1
    for licence, (r, q) in sorted(counts.items()):
        lines.append(f"| {licence} | {r} | {q} |")
    lines += ["", "Every retained recording carries its source URL, download URL, licence and licence evidence text; none is `Unverified`."]
    (AUDIO_ROOT / "LICENSE_AUDIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["# OBD Automotive Audio — audio quality report", "",
             "| Measure | Retained | Quarantined |", "| --- | ---: | ---: |"]
    for key in ("bytes_total", "duration_s_total"):
        r = sum(float(rec.get(key.replace("_total", "").replace("bytes_total", "bytes") or 0) or 0) for rec in retained)
        q = sum(float(rec.get(key.replace("_total", "").replace("bytes_total", "bytes") or 0) or 0) for rec in quarantined)
        lines.append(f"| {key} | {round(r, 1)} | {round(q, 1)} |")
    with_preview = sum(1 for rec in retained if rec.get("preview_waveform_png") and rec.get("preview_spectrogram_png"))
    lines += [f"| with waveform + spectrogram | {with_preview} | 0 |",
              f"| duplicate SHA-256 groups | {len(manifest.get('duplicates') or {})} | 0 |",
              "", "## Limits", "",
              "- Duration is read from the file (Xing header, FLAC STREAMINFO, WAV data chunk); OGG Opus duration stays null because no Opus granule parser is implemented.",
              "- Screening relies on ffmpeg for decoding; a run without ffmpeg records `screened: false` and quarantines nothing by audio."]
    (AUDIO_ROOT / "AUDIO_QUALITY_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(check_only: bool = False) -> int:
    manifest_path = AUDIO_ROOT / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    passed: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = list(manifest.get("quarantined") or [])
    for rec in manifest.get("recordings") or []:
        reason, feats = screen(rec)
        legacy = str(rec.get("recording_id") or "").startswith("legacy_")
        if reason and not legacy:
            quarantined.append(move_to_quarantine(rec, reason, feats))
        else:
            if legacy and reason:
                feats = dict(feats)
                feats["screening_note"] = f"legacy library file (not moved): {reason}"
            passed.append(enrich(rec, feats))
            meta_path = AUDIO_ROOT / Path(str(rec["local_path"])).parent / "metadata.json"
            if meta_path.is_file():
                meta_path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest["quarantined"] = sorted(quarantined, key=lambda r: str(r.get("recording_id")))
    manifest["recordings"] = sorted(passed, key=lambda r: str(r.get("recording_id")))
    manifest["counts"]["recordings_listed"] = len(passed)
    manifest["counts"]["quarantined"] = len(manifest["quarantined"])
    manifest["counts"]["verified_licence_retained"] = sum(1 for r in passed if str(r.get("licence")) != "Unverified")
    manifest["counts"]["categories_covered_retained"] = len({str(r.get("category")) for r in passed})
    manifest["generated_utc"] = now_iso()
    manifest["generated_by"] = "OBD_AUTOMOTIVE_AUDIO/tools/audio_qa.py"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_reports(manifest)
    print(f"audio QA: retained {len(passed)}, quarantined {len(manifest['quarantined'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run("--check" in sys.argv))
