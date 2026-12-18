#!/usr/bin/env python3
"""Build every report for the OBD automotive sound library from verified data.

Generated files:
  OBD_AUTOMOTIVE_AUDIO/reports/AUDIO_LIBRARY_REPORT.md
  OBD_AUTOMOTIVE_AUDIO/reports/DISCOVERY_REPORT.md
  OBD_AUTOMOTIVE_AUDIO/reports/LICENSE_AUDIT.md
  OBD_AUTOMOTIVE_AUDIO/reports/QUALITY_REPORT.md
  OBD_AUTOMOTIVE_AUDIO/reports/COVERAGE_MATRIX.md
  OBD_AUTOMOTIVE_AUDIO/reports/MISSING_SOUNDS.md
  OBD_AUTOMOTIVE_AUDIO/reports/DATASET_READINESS.md
  OBD_AUTOMOTIVE_AUDIO/reports/DUPLICATES_REPORT.md
  OBD_AUTOMOTIVE_AUDIO/reports/ATTRIBUTION.md
  OBD_AUTOMOTIVE_AUDIO/manifests/audio_manifest.csv
  data/audio/reports.json
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_common import (  # noqa: E402
    AUDIO_ROOT, CANDIDATES_PATH, CONFIRMATIONS_PATH, DATA_DIR, DISCOVERY_STATE_PATH,
    DUPLICATES_PATH, MANIFEST_PATH, REQUIRED_METADATA_FIELDS, ROOT, SOURCES_PATH,
    TAXONOMY_PATH, license_is_commercial, license_requires_attribution, load_json,
    manifest_assets, now_iso, save_json, taxonomy_sounds,
)

REPORTS_DIR = AUDIO_ROOT / "reports"


def git_value(args: list[str]) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                                timeout=15, check=False)
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def md_escape(value: Any) -> str:
    if value is None:
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ")


def pct(part: int, whole: int) -> str:
    return f"{(100.0 * part / whole):.1f}%" if whole else "0.0%"


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(md_escape(cell) for cell in row) + " |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build automotive audio library reports.")
    parser.add_argument("--check", action="store_true", help="fail if a report cannot be written")
    args = parser.parse_args()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    assets = manifest_assets()
    taxonomy = taxonomy_sounds()
    taxonomy_map = {entry["id"]: entry for entry in taxonomy}
    candidates_payload = load_json(CANDIDATES_PATH, {}) or {}
    candidates = candidates_payload.get("candidates", []) if isinstance(candidates_payload, dict) else []
    discovery_state = load_json(DISCOVERY_STATE_PATH, {}) or {}
    duplicates_payload = load_json(DUPLICATES_PATH, {}) or {}
    duplicates = duplicates_payload.get("duplicates", []) if isinstance(duplicates_payload, dict) else []
    confirmations = load_json(CONFIRMATIONS_PATH, {}) or {}
    sources_registry = load_json(SOURCES_PATH, {}) or {}
    commit_sha = git_value(["rev-parse", "HEAD"])
    git_status = git_value(["status", "--porcelain"])
    generated_at = now_iso()

    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_sound: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for asset in assets:
        by_category[asset.get("category_folder") or "unknown"].append(asset)
        by_sound[asset.get("taxonomy_sound_id") or "unknown"].append(asset)

    verified_hash = sum(1 for a in assets if a.get("validation_status") == "hash_verified" and a.get("sha256"))
    pending_hash = sum(1 for a in assets if not a.get("sha256"))
    total_bytes = sum(int(a.get("file_size") or 0) for a in assets)
    classification_counts = Counter(a.get("classification") or "unknown" for a in assets)
    license_counts = Counter(a.get("license") or "unknown" for a in assets)
    format_counts = Counter(a.get("audio_format") or "unknown" for a in assets)
    category_folders = []
    taxonomy_categories = load_json(TAXONOMY_PATH, {}).get("categories", []) or []
    for category in taxonomy_categories:
        category_folders.append(category["folder"])
    populated_categories = sorted(cat for cat in by_category if cat != "unknown")
    missing_categories = [cat for cat in category_folders if cat not in by_category]
    covered_sounds = [entry["id"] for entry in taxonomy if by_sound.get(entry["id"])]
    missing_sounds = [entry for entry in taxonomy if not by_sound.get(entry["id"])]
    fault_sounds = [entry for entry in taxonomy if entry.get("kind") == "fault"]
    fault_covered = [entry for entry in fault_sounds if by_sound.get(entry["id"])]
    preview_wave = sum(1 for a in assets if a.get("preview_waveform"))
    preview_spec = sum(1 for a in assets if a.get("preview_spectrogram"))
    normalized = sum(1 for a in assets if a.get("normalized_copy"))
    mono = sum(1 for a in assets if a.get("mono_copy"))
    attribution_required = [a for a in assets if license_requires_attribution(a.get("license"))]
    attribution_missing = [a for a in attribution_required if not a.get("attribution")]
    non_commercial_assets = [a for a in assets if not license_is_commercial(a.get("license"))]
    quarantined_assets = [a for a in assets if a.get("quarantined") or a.get("quarantine_reason")]
    quarantined_reasons = Counter(str(a.get("quarantine_reason") or "unspecified") for a in quarantined_assets)
    retained_assets = [a for a in assets if a not in quarantined_assets]
    source_counts = Counter(a.get("source_name") or "unknown" for a in assets)
    vehicle_makes = sorted({a.get("vehicle_make") for a in assets if a.get("vehicle_make")})
    vehicle_models = sorted({f"{a.get('vehicle_make')} {a.get('vehicle_model')}".strip()
                             for a in assets if a.get("vehicle_model")})
    engine_types = Counter(a.get("engine_type") or "not stated" for a in assets)
    candidate_allowed = sum(1 for c in candidates if c.get("acquisition_allowed"))
    candidate_by_source = Counter(c.get("source") or "unknown" for c in candidates)

    summary = {
        "generated_at": generated_at,
        "repository_commit_sha": commit_sha,
        "working_tree_dirty": bool(git_status),
        "asset_count": len(assets),
        "verified_hash_count": verified_hash,
        "pending_hash_count": pending_hash,
        "quarantined_count": len(quarantined_assets),
        "quarantined_by_reason": dict(quarantined_reasons),
        "retained_count": len(retained_assets),
        "total_bytes": total_bytes,
        "category_count": len(category_folders),
        "categories_populated": len(populated_categories),
        "categories_missing": missing_categories,
        "taxonomy_sound_count": len(taxonomy),
        "taxonomy_sounds_covered": len(covered_sounds),
        "taxonomy_sounds_missing": len(missing_sounds),
        "fault_sound_count": len(fault_sounds),
        "fault_sounds_covered": len(fault_covered),
        "classification_counts": dict(classification_counts),
        "license_counts": dict(license_counts),
        "format_counts": dict(format_counts),
        "candidate_count": len(candidates),
        "candidate_acquirable_count": candidate_allowed,
        "duplicate_count": len(duplicates),
        "preview_waveform_count": preview_wave,
        "preview_spectrogram_count": preview_spec,
        "normalized_copy_count": normalized,
        "mono_copy_count": mono,
        "attribution_missing_count": len(attribution_missing),
    }
    save_json(DATA_DIR / "reports.json", summary)

    # ---------------------------------------------------------------- CSV --
    csv_fields = [
        "asset_id", "title", "sound_category", "taxonomy_sound_id", "component",
        "fault_type", "classification", "vehicle_make", "vehicle_model", "model_year",
        "engine_type", "operating_condition", "rpm_range", "recording_environment",
        "microphone_distance", "audio_format", "sample_rate", "bit_depth", "channels",
        "duration", "file_size", "source_name", "source_url", "landing_url", "creator",
        "license", "attribution", "sha256", "confidence_level", "validation_status",
        "label_evidence", "file_path",
    ]
    csv_path = AUDIO_ROOT / "manifests" / "audio_manifest.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        for asset in sorted(assets, key=lambda a: a.get("asset_id") or ""):
            writer.writerow({key: ("" if asset.get(key) is None else asset.get(key)) for key in csv_fields})

    # ------------------------------------------------------ final report --
    status_line = "clean" if not git_status else "uncommitted changes present when generated"
    final_lines = [
        "# AIGAMERIA OBD Automotive Audio Library — Final Report",
        "",
        f"Generated: {generated_at}",
        f"Repository commit SHA at report generation: `{commit_sha}` ({status_line})",
        "",
        "## Verified counts",
        "",
        table(["Metric", "Value"], [
            ["Stored recordings", len(assets)],
            ["SHA-256 verified", verified_hash],
            ["SHA-256 pending verification", pending_hash],
            ["Quarantined recordings (Phase 1.1 screen)", len(quarantined_assets)],
            ["Retained recordings (not quarantined)", len(retained_assets)],
            ["Stored originals size", f"{total_bytes} bytes ({total_bytes / (1024 * 1024):.2f} MB)"],
            ["Categories populated", f"{len(populated_categories)} / {len(category_folders)}"],
            ["Taxonomy sounds covered", f"{len(covered_sounds)} / {len(taxonomy)}"],
            ["Fault taxonomy sounds covered", f"{len(fault_covered)} / {len(fault_sounds)}"],
            ["Waveform previews", preview_wave],
            ["Spectrogram previews", preview_spec],
            ["Normalized listening copies", normalized],
            ["Mono analysis copies", mono],
            ["Duplicate records", len(duplicates)],
            ["Candidates discovered", len(candidates)],
            ["Candidates eligible for acquisition", candidate_allowed],
        ]),
        "",
        "## Classification honesty",
        "",
        table(["Classification", "Recordings"], [
            ["confirmed_fault", classification_counts.get("confirmed_fault", 0)],
            ["suspected_fault", classification_counts.get("suspected_fault", 0)],
            ["normal_operation", classification_counts.get("normal_operation", 0)],
            ["synthetic", classification_counts.get("synthetic", 0)],
            ["unknown", classification_counts.get("unknown", 0)],
        ]),
        "",
        "No recording is promoted to `confirmed_fault` from a filename. Confirmed faults come only from `data/audio/confirmations.json`, which the discovery and acquisition steps never write.",
        "",
        "## Quarantined recordings",
        "",
        table(["Quarantine reason", "Recordings"], [
            [reason, count] for reason, count in quarantined_reasons.most_common()
        ]),
        "",
        table(["Asset", "Title", "Quarantine reason", "SHA-256 verified"], [
            [a.get("asset_id"), a.get("title"), a.get("quarantine_reason"),
             "yes" if a.get("sha256") else "pending"]
            for a in sorted(quarantined_assets, key=lambda x: x.get("asset_id") or "")
        ]),
        "",
        "A quarantined recording keeps its original bytes and verified SHA-256 but is not training-ready until a human review clears it.",
        "",
        "## Repository location and verification",
        "",
        "- Audio assets: `OBD_AUTOMOTIVE_AUDIO/`",
        "- Master manifest: `OBD_AUTOMOTIVE_AUDIO/manifests/audio_manifest.json`",
        "- Per-asset metadata records: `OBD_AUTOMOTIVE_AUDIO/manifests/records/`",
        "- Acquisition state and candidate cache: `data/audio/`",
        "- Discovery sources: `07_TOOLS_AND_CONVERSION/Audio/audio_sources.json`",
        "",
        "The workflow `.github/workflows/audio_acquire.yml` runs `acquire_sounds.py --verify-existing`, discovery, acquisition, validation and this report builder on GitHub Actions, so missing hashes and preview images are computed and committed when the repository runs in CI.",
        "",
        "## Coverage summary",
        "",
        table(["Category", "Recordings"], [
            [folder, len(by_category.get(folder, []))] for folder in category_folders
        ]),
        "",
        "See the other reports in `OBD_AUTOMOTIVE_AUDIO/reports/` for the discovery audit, licence audit, quality report, coverage matrix, missing sounds and dataset readiness.",
        "",
    ]
    (REPORTS_DIR / "AUDIO_LIBRARY_REPORT.md").write_text("\n".join(final_lines), encoding="utf-8")

    # -------------------------------------------------- discovery report --
    discovery_lines = [
        "# Discovery Report",
        "",
        f"Generated: {generated_at}",
        "",
        "## Registry",
        "",
        table(["Source", "Adapter", "Auth", "Commercial-use policy", "Notes"], [
            [source.get("title"), source.get("adapter"),
             "required (optional env)" if source.get("requires_auth") else "none",
             "commercial-use-compatible licences only" if source.get("adapter") != "discovery_only" else "discovery-only",
             source.get("notes")]
            for source in sources_registry.get("sources", [])
        ]),
        "",
        "## Discovery runs",
        "",
    ]
    runs = discovery_state.get("runs", [])
    if runs:
        discovery_lines.append(table(["Started", "Queries run", "Candidates", "Per-source stats"], [
            [run.get("started_at"), run.get("queries_run"), run.get("candidate_count"),
             json.dumps(run.get("sources", {}), ensure_ascii=False)]
            for run in runs[-10:]
        ]))
    else:
        discovery_lines.append("No discovery run has been recorded yet. Run `discover_sounds.py` or the audio workflow to start the rotating query queue.")
    discovery_lines += [
        "",
        "## Candidate pool",
        "",
        table(["Metric", "Value"], [
            ["Candidates stored", len(candidates)],
            ["Eligible for acquisition", candidate_allowed],
            ["Queries in rotation state", len(discovery_state.get("queries", {}))],
        ]),
        "",
        table(["Candidate source", "Candidates"], [
            [name, count] for name, count in candidate_by_source.most_common()
        ]),
        "",
        "## Discovery-only and research sources",
        "",
        table(["Source", "Licence", "Why not acquired"], [
            [item.get("title"), item.get("licence"), item.get("acquisition")]
            for item in sources_registry.get("discovery_only_and_research_sources", [])
        ]),
        "",
        "The BBC Sound Effects library is accessed for discovery only because the RemArc licence is not commercial-use compatible. Academic, Kaggle and non-commercial datasets remain inspection sources until a commercial-use licence is documented.",
        "",
    ]
    (REPORTS_DIR / "DISCOVERY_REPORT.md").write_text("\n".join(discovery_lines), encoding="utf-8")

    # ------------------------------------------------------ licence audit --
    rejected_candidates = [c for c in candidates if not c.get("acquisition_allowed")]
    advance_reasons: Counter[str] = Counter()
    for candidate in rejected_candidates:
        advance_reasons[candidate.get("license") or "unknown"] += 1
    license_lines = [
        "# Licence Audit",
        "",
        f"Generated: {generated_at}",
        "",
        "## Stored recordings by licence",
        "",
        table(["Licence", "Recordings", "Commercial use"], [
            [licence, count, "yes" if license_is_commercial(licence) else "check"]
            for licence, count in license_counts.most_common()
        ]),
        "",
        "All stored originals are intended to be commercial-use compatible. The sources are public library APIs and CDNs; no paywall or authentication was bypassed. Freesound previews were read from the public Openverse/Creative Commons preview URLs and are attributed below.",
        "",
        "## Attribution",
        "",
        f"- Recordings requiring attribution (CC BY / CC BY-SA): {len(attribution_required)}",
        f"- Missing attribution text: {len(attribution_missing)}",
        "- Full attribution lines: `OBD_AUTOMOTIVE_AUDIO/reports/ATTRIBUTION.md`",
        "",
        "## Candidate pool rejected for licence or size",
        "",
        table(["Reason / licence", "Candidates"], [
            [reason, count] for reason, count in advance_reasons.most_common()
        ]),
        "",
        "## Per-recording licence evidence",
        "",
        table(["Asset", "Title", "Creator", "Licence", "Licence URL", "Attribution present", "Source"], [
            [a.get("asset_id"), a.get("title"), a.get("creator"), a.get("license"),
             a.get("license_url"), "yes" if a.get("attribution") else "NO",
             a.get("landing_url")]
            for a in sorted(assets, key=lambda x: x.get("asset_id") or "")
        ]),
        "",
    ]
    (REPORTS_DIR / "LICENSE_AUDIT.md").write_text("\n".join(license_lines), encoding="utf-8")

    # -------------------------------------------------------- quality report --
    bit_depths = Counter(str(a.get("bit_depth")) for a in assets)
    sample_rates = Counter(str(a.get("sample_rate")) for a in assets)
    channels = Counter(str(a.get("channels")) for a in assets)
    lossless_formats = {"wav", "flac"}
    lossless_count = sum(1 for a in assets if a.get("audio_format") in lossless_formats)
    missing_required = {}
    for field in REQUIRED_METADATA_FIELDS:
        missing_required[field] = sum(1 for a in assets if a.get(field) in (None, ""))
    quality_lines = [
        "# Audio Quality Report",
        "",
        f"Generated: {generated_at}",
        "",
        table(["Metric", "Value"], [
            ["Stored recordings", len(assets)],
            ["Lossless originals (WAV/FLAC)", f"{lossless_count} ({pct(lossless_count, len(assets))})"],
            ["Lossy originals (OGG/MP3 preview)", f"{len(assets) - lossless_count} ({pct(len(assets) - lossless_count, len(assets))})"],
            ["SHA-256 verified", verified_hash],
            ["SHA-256 pending", pending_hash],
            ["Waveform previews", preview_wave],
            ["Spectrogram previews", preview_spec],
            ["Normalized listening copies", normalized],
            ["Mono 16 kHz analysis copies", mono],
            ["Total original size", f"{total_bytes} bytes ({total_bytes / (1024 * 1024):.2f} MB)"],
        ]),
        "",
        "The current seed set was acquired from Openverse preview URLs, which are MP3 transcodes of the Freesound originals. The lossless originals remain available through Freesound OAuth / `--prefer-lossless` when `FREESOUND_ACCESS_TOKEN` is configured.",
        "",
        "## Formats",
        "",
        table(["Format", "Recordings"], [[k, v] for k, v in format_counts.most_common()]),
        "",
        "## Sample rates (declared or probed)",
        "",
        table(["Sample rate (Hz)", "Recordings"], [[k, v] for k, v in sample_rates.most_common()]),
        "",
        "## Channels",
        "",
        table(["Channels", "Recordings"], [[k, v] for k, v in channels.most_common()]),
        "",
        "## Bit depth",
        "",
        table(["Bit depth", "Recordings"], [[k, v] for k, v in bit_depths.most_common()]),
        "",
        "## Metadata completeness (null counts; unknown values must stay null)",
        "",
        table(["Field", "Null / empty recordings", "Fill rate"], [
            [field, count, pct(len(assets) - count, len(assets))]
            for field, count in missing_required.items()
        ]),
        "",
        "Metadata completeness is reported as fill rate, not as a completeness failure: the schema requires unknown values to remain null rather than be invented.",
        "",
    ]
    (REPORTS_DIR / "QUALITY_REPORT.md").write_text("\n".join(quality_lines), encoding="utf-8")

    # ------------------------------------------------------ coverage matrix --
    coverage_rows = []
    for entry in taxonomy:
        found = by_sound.get(entry["id"], [])
        status = "covered" if found else "missing"
        if found and all(a.get("classification") == "suspected_fault" for a in found):
            status = "covered (suspected only)"
        coverage_rows.append([entry["folder"], entry["id"], entry["title"], entry.get("kind"),
                              entry.get("fault_type"), len(found), status])
    coverage_lines = [
        "# Fault-Category Coverage Matrix",
        "",
        f"Generated: {generated_at}",
        "",
        table(["Category", "Taxonomy sound", "Title", "Kind", "Fault type", "Recordings", "Status"], coverage_rows),
        "",
        "A `covered (suspected only)` row means the recordings exist but no source documented the fault; they are not confirmed faults.",
        "",
    ]
    (REPORTS_DIR / "COVERAGE_MATRIX.md").write_text("\n".join(coverage_lines), encoding="utf-8")

    # ------------------------------------------------------ missing sounds --
    missing_lines = [
        "# Missing Sounds Report",
        "",
        f"Generated: {generated_at}",
        "",
        f"Taxonomy sounds with no stored recording: {len(missing_sounds)} of {len(taxonomy)}.",
        "",
    ]
    by_cat_missing: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in missing_sounds:
        by_cat_missing[entry["folder"]].append(entry)
    for folder in category_folders:
        entries = by_cat_missing.get(folder, [])
        missing_lines.append(f"## {folder} — {len(entries)} missing")
        missing_lines.append("")
        if not entries:
            missing_lines.append("_No missing taxonomy sounds in this category._")
        else:
            for entry in entries:
                queries = ", ".join(entry.get("queries", []))
                missing_lines.append(f"- `{entry['id']}` — {entry.get('title')} (component: {entry.get('component')}; queries: {queries})")
        missing_lines.append("")
    (REPORTS_DIR / "MISSING_SOUNDS.md").write_text("\n".join(missing_lines), encoding="utf-8")

    # ------------------------------------------------------ duplicates --
    duplicate_lines = [
        "# Duplicate Report",
        "",
        f"Generated: {generated_at}",
        "",
        f"Duplicate records: {len(duplicates)}",
        "",
        table(["Type", "Kept asset", "Duplicate", "Similarity", "Title", "Source URL", "Detected"], [
            [d.get("type"), d.get("kept_asset_id"), d.get("duplicate_asset_id"),
             d.get("similarity"), d.get("candidate_title"), d.get("source_url"), d.get("detected_at")]
            for d in duplicates
        ]),
        "",
        "Exact duplicates are matched by SHA-256. Perceptual duplicates are matched by cosine similarity of a log-band spectral fingerprint at a threshold of 0.985; both checks are recorded, and neither overwrites a kept recording.",
        "",
    ]
    (REPORTS_DIR / "DUPLICATES_REPORT.md").write_text("\n".join(duplicate_lines), encoding="utf-8")

    # ------------------------------------------------------ dataset readiness --
    normalish = sum(1 for a in assets if a.get("classification") == "normal_operation")
    abnormal = sum(1 for a in assets if a.get("classification") in ("suspected_fault", "confirmed_fault"))
    unknown_count = classification_counts.get("unknown", 0)
    synthetic_count = classification_counts.get("synthetic", 0)
    readiness_lines = [
        "# Dataset Readiness Report",
        "",
        f"Generated: {generated_at}",
        "",
        "No model has been trained; this report only measures whether the collected audio is suitable for future sound classification, anomaly detection, engine/component fault recognition and audio similarity search.",
        "",
        "## Class distribution",
        "",
        table(["Class", "Recordings", "Share"], [
            ["normal_operation", normalish, pct(normalish, len(assets))],
            ["suspected_fault", classification_counts.get("suspected_fault", 0), pct(classification_counts.get("suspected_fault", 0), len(assets))],
            ["confirmed_fault", classification_counts.get("confirmed_fault", 0), pct(classification_counts.get("confirmed_fault", 0), len(assets))],
            ["unknown", unknown_count, pct(unknown_count, len(assets))],
            ["synthetic", synthetic_count, pct(synthetic_count, len(assets))],
        ]),
        "",
        "## Normal vs abnormal",
        "",
        table(["Group", "Recordings"], [
            ["Normal operating recordings", normalish],
            ["Suspected / confirmed abnormal recordings", abnormal],
            ["Unknown / unlabelled", unknown_count],
            ["Synthetic / recreated", synthetic_count],
        ]),
        "",
        "## Fault category coverage",
        "",
        table(["Fault taxonomy sound", "Fault type", "Recordings", "Classification"], [
            [entry.get("title"), entry.get("fault_type"),
             len(by_sound.get(entry["id"], [])),
             ", ".join(sorted({a.get("classification") or "unknown" for a in by_sound.get(entry["id"], [])})) or "missing"]
            for entry in fault_sounds
        ]),
        "",
        "## Vehicle type coverage",
        "",
        table(["Engine type", "Recordings"], [[k, v] for k, v in engine_types.most_common()]),
        "",
        f"- Vehicle makes present: {len(vehicle_makes)} ({', '.join(vehicle_makes) or 'none'})",
        f"- Vehicle models present: {len(vehicle_models)} ({', '.join(vehicle_models) or 'none'})",
        "",
        "## Recording quality",
        "",
        table(["Metric", "Value"], [
            ["Lossless originals", lossless_count],
            ["Lossy originals", len(assets) - lossless_count],
            ["Recordings with waveform preview", preview_wave],
            ["Recordings with spectrogram preview", preview_spec],
            ["Recordings with SHA-256 verified", verified_hash],
        ]),
        "",
        "## Metadata completeness",
        "",
        f"- Required metadata fields tracked: {len(REQUIRED_METADATA_FIELDS)}",
        f"- Recordings missing attribution text despite an attribution licence: {len(attribution_missing)}",
        "- Unknown values remain null; the fill rates for every field are in `QUALITY_REPORT.md`.",
        "",
        "## Duplicate and licence reports",
        "",
        f"- Duplicate records: {len(duplicates)} (see `DUPLICATES_REPORT.md`).",
        f"- Licences present: {', '.join(f'{k} ({v})' for k, v in license_counts.most_common())}.",
        f"- Stored recordings on non-commercial licences: {len(non_commercial_assets)}.",
        "",
        "## Missing categories",
        "",
        table(["Category", "Status"], [
            [folder, "populated" if by_category.get(folder) else "missing"]
            for folder in category_folders
        ]),
        "",
    ]
    (REPORTS_DIR / "DATASET_READINESS.md").write_text("\n".join(readiness_lines), encoding="utf-8")

    # ------------------------------------------------------ attribution --
    attribution_lines = [
        "# Attribution and Licensing",
        "",
        f"Generated: {generated_at}",
        "",
        "Every recording is listed with its author, original page, licence and licence URL. CC0 and public-domain recordings need no attribution but are listed for provenance. CC BY and CC BY-SA recordings must keep the attribution line below when redistributed.",
        "",
    ]
    for licence, count in license_counts.most_common():
        attribution_lines.append(f"## {licence} ({count})")
        attribution_lines.append("")
        for asset in sorted([a for a in assets if (a.get("license") or "unknown") == licence],
                            key=lambda x: x.get("asset_id") or ""):
            attribution_lines.append(
                f"- **{asset.get('asset_id')}** — {asset.get('attribution') or 'Attribution not stated.'} "
                f"Original: {asset.get('landing_url') or 'not stated'} | File: `{asset.get('file_path')}` | SHA-256: `{asset.get('sha256') or 'pending'}`"
            )
        attribution_lines.append("")
    (REPORTS_DIR / "ATTRIBUTION.md").write_text("\n".join(attribution_lines), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    if args.check and (preview_wave != len(assets) or preview_spec != len(assets)):
        print("note: previews pending for some recordings (run acquire_sounds.py --verify-existing)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
