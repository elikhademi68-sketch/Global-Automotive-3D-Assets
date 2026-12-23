#!/usr/bin/env python3
"""Validate the Phase 4 global mass-acquisition registry, reports and browser evidence.

Runs offline against committed manifests/reports and Phase 4 stage files.
The only optional filesystem checks are the staging SHA check and the browser
check JSON (which is written by the real Chromium run in CI).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import acquire_real_vehicles as base  # noqa: E402
import phase2_engine as eng  # noqa: E402
import phase4_engine as p4  # noqa: E402

RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
DEFAULT_TAG = "global-vehicle-glb-v4"
ALLOWED_LICENCES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0",
                    "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN"}
COMMERCIAL = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "MIT", "Apache-2.0", "MPL-2.0"}
NON_COMMERCIAL = {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}
CLASSIFICATIONS = {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
                   "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE"}
PHASE4_ORIGIN = "global_completion_phase4"
REPORT_FILES = [
    "PHASE4_FINAL_COMPLETION_REPORT.md",
    "GLOBAL_VEHICLE_COVERAGE_REPORT.md",
    "BRAND_COVERAGE_REPORT.md",
    "GENERATION_COVERAGE_REPORT.md",
    "SOURCE_DISCOVERY_REPORT.md",
    "BULK_ACQUISITION_REPORT.md",
    "GLB_QUALITY_REPORT.md",
    "LICENCE_CLASSIFICATION_REPORT.md",
    "FAILED_ACQUISITION_REPORT.md",
    "REMAINING_MISSING_VEHICLES_REPORT.md",
]
REQUIRED = [
    "MANIFESTS/global_vehicle_manifest.json",
    "MANIFESTS/global_vehicle_index.json",
    "MANIFESTS/global_vehicle_catalog.json",
    "MANIFESTS/global_vehicle_missing.json",
    "MANIFESTS/global_asset_sources.json",
    "MANIFESTS/global_license_registry.json",
    "MANIFESTS/global_source_health.json",
    "MANIFESTS/global_phase0_reconciliation_phase4.json",
    "MANIFESTS/global_phase4_checkpoint.json",
    "MANIFESTS/global_phase4_previous_manifest.json",
    "MANIFESTS/global_phase4_discovery.json",
    "MANIFESTS/global_phase4_candidates.json",
    "MANIFESTS/global_phase4_licensed.json",
    "MANIFESTS/global_phase4_downloaded.json",
    "MANIFESTS/global_phase4_acquired.json",
    "MANIFESTS/global_phase4_validated.json",
    "MANIFESTS/global_phase4_classified.json",
    "MANIFESTS/global_phase4_duplicates.json",
    "REPORTS/global_vehicle_phase4_report.json",
    "REPORTS/global_phase4_release_asset_manifest.json",
    "REPORTS/global_phase4_release_upload_files.json",
    "REPORTS/global_phase4_release_checksums.json",
    "REPORTS/global_phase4_run.json",
    "REPORTS/global_phase4_browser_check.json",
    "REPORTS/global_vehicle_phase3_report.json",
    "REPORTS/global_phase3_release_asset_manifest.json",
    "REPORTS/global_vehicle_phase2_report.json",
    "REPORTS/global_release_asset_manifest_v1.json",
    "REPORTS/global_release_asset_manifest_v2.json",
    "REPORTS/global_phase3_validation_report.json",
]
REQUIRED += [f"REPORTS/{name}" for name in REPORT_FILES]
REPORT_TOKENS = {
    "PHASE4_FINAL_COMPLETION_REPORT.md": [
        "Before and after", "Unique real vehicles with GLB", "Complete exterior production vehicles",
        "Partial production vehicles", "New manufacturers", "New vehicle models", "New generations and facelifts",
        "Generic assets", "Concept assets", "Total validated GLBs", "Total acquired bytes",
        "Commercially permitted assets", "Non-commercial assets", "Unknown licence assets",
        "Failed acquisitions", "Remaining missing vehicles", "Release URL", "CI", "Commit SHA",
        "Preview", "remaining limitations", "NOT complete",
    ],
    "GLOBAL_VEHICLE_COVERAGE_REPORT.md": [
        "Total real vehicle models", "Complete real vehicle models", "Partial real vehicle models",
        "Generic models", "Concept/fictional models", "Unique manufacturers", "Unique generations",
        "Unique model years", "Missing catalog vehicles", "Verified GLB bytes",
        "Total catalog vehicles", "Real vehicles with GLBs", "Coverage matrix", "Actual X-Ray Ready vehicles",
    ],
    "BRAND_COVERAGE_REPORT.md": ["Brand coverage", "New manufacturers", "Total real", "Catalog", "Missing"],
    "GENERATION_COVERAGE_REPORT.md": ["Generation Coverage", "New generations/facelifts", "Missing generations", "Basis"],
    "SOURCE_DISCOVERY_REPORT.md": [
        "Source families explored", "GitHub Repository Mining", "Open Game Asset Mining",
        "Public 3D Model Archives", "Automotive Community Repositories", "Bulk Archive Discovery",
        "Raw candidates discovered", "Blocked", "Source health",
    ],
    "BULK_ACQUISITION_REPORT.md": [
        "Bulk Acquisition Report", "pedrosoandre/carros", "vevalabs/openx-assets", "coopercodes/bmwGLB",
        "Release archive", "Total acquired bytes", "Duplicates", "Failed acquisitions",
    ],
    "GLB_QUALITY_REPORT.md": [
        "Quality grades", "A — Excellent production-ready exterior", "B — Good production-ready exterior",
        "C — Usable with limitations", "D — Poor quality or unsuitable", "Mechanical component",
        "Interior assembly", "Thumbnails", "Strict Complete exterior checks",
    ],
    "LICENCE_CLASSIFICATION_REPORT.md": [
        "Commercially permitted", "Non-commercial only", "Restricted", "Unknown/unverified",
        "never assumed", "MPL-2.0", "CC-BY-4.0",
    ],
    "FAILED_ACQUISITION_REPORT.md": [
        "Failed Acquisition Report", "Blocked", "Deferred", "Download", "not silently discarded",
    ],
    "REMAINING_MISSING_VEHICLES_REPORT.md": [
        "Remaining Missing Vehicles Report", "Remaining missing vehicles", "Missing catalog vehicles",
        "Missing generations", "not claimed complete", "queue",
    ],
}


class V:
    def __init__(self) -> None:
        self.checks: list[tuple[str, bool]] = []
        self.errors: list[str] = []

    def require(self, ok: bool, name: str, detail: str = "") -> None:
        ok = bool(ok)
        self.checks.append((name, ok))
        if not ok:
            self.errors.append(name + (": " + detail if detail else ""))


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def all_true(checks: dict[str, Any]) -> bool:
    return bool(checks) and all(bool(v) for v in checks.values() if isinstance(v, bool))


def validate(release_tag: str, staging_dir: Path | None, ci_status: str | None) -> tuple[V, dict[str, Any] | None]:
    v = V()
    for rel in REQUIRED:
        v.require((GLOBAL / rel).is_file(), f"deliverable:{rel}")
    try:
        manifest = load(MANIFESTS / "global_vehicle_manifest.json")
        index = load(MANIFESTS / "global_vehicle_index.json")
        catalog_doc = load(MANIFESTS / "global_vehicle_catalog.json")
        missing_doc = load(MANIFESTS / "global_vehicle_missing.json")
        sources_doc = load(MANIFESTS / "global_asset_sources.json")
        recon = load(MANIFESTS / "global_phase0_reconciliation_phase4.json")
        checkpoint = load(MANIFESTS / "global_phase4_checkpoint.json")
        snapshot = load(MANIFESTS / "global_phase4_previous_manifest.json")
        discovery = load(MANIFESTS / "global_phase4_discovery.json")
        phase4 = load(REPORTS / "global_vehicle_phase4_report.json")
        release = load(REPORTS / "global_phase4_release_asset_manifest.json")
        uploads = load(REPORTS / "global_phase4_release_upload_files.json")
        checksums = load(REPORTS / "global_phase4_release_checksums.json")
        browser = load(REPORTS / "global_phase4_browser_check.json")
        release_v3 = load(REPORTS / "global_phase3_release_asset_manifest.json")
        release_v2 = load(REPORTS / "global_release_asset_manifest_v2.json")
        release_v1 = load(REPORTS / "global_release_asset_manifest_v1.json")
    except Exception as exc:  # noqa: BLE001
        v.require(False, "phase4_json_parse", str(exc))
        return v, None
    records = [r for r in manifest.get("vehicles") or [] if isinstance(r, dict)]
    counts = manifest.get("counts") or {}
    phase4_records = [r for r in records if r.get("asset_origin") == PHASE4_ORIGIN]
    phase4_real = [r for r in phase4_records if r.get("real_production_vehicle") is True]
    phase4_complete = [r for r in phase4_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    phase4_partial = [r for r in phase4_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    phase4_generic = [r for r in phase4_records if r.get("global_classification") == "GENERIC_VEHICLE"]
    phase4_concept = [r for r in phase4_records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    real = [r for r in records if r.get("real_production_vehicle") is True]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    missing = [e for e in missing_doc.get("vehicles") or [] if isinstance(e, dict)]
    catalog = [e for e in catalog_doc.get("vehicles") or [] if isinstance(e, dict)]
    # Preservation of the 439-record Phase 3 baseline.
    snap = [r for r in snapshot.get("vehicles") or [] if isinstance(r, dict)] if isinstance(snapshot, dict) else []
    v.require(len(snap) >= 439, "phase4_snapshot_present", str(len(snap)))
    by_id = {str(r.get("vehicle_id")): r for r in records}
    for old in snap:
        label = str(old.get("vehicle_id"))
        new = by_id.get(label)
        v.require(new is not None, f"snapshot_vehicle_preserved:{label}")
        if not new:
            continue
        for key in ("asset_id", "sha256", "size_bytes", "licence", "asset_url", "source_id",
                    "source_candidate_id", "release_tag", "filename", "classification",
                    "global_classification", "real_production_vehicle", "authenticity_evidence",
                    "licence_evidence", "x_ray_ready", "quality_class", "x_ray_score",
                    "availability_groups", "classifications"):
            v.require(new.get(key) == old.get(key), f"snapshot_field_preserved:{label}:{key}",
                      f"{new.get(key)} != {old.get(key)}")
    # Old release manifests remain present and are not replaced.
    v.require(release_v3.get("release_tag") == "global-vehicle-glb-v3", "old_v3_manifest_preserved")
    v.require(len(release_v3.get("assets") or []) == 12, "old_v3_asset_count_preserved",
              str(len(release_v3.get("assets") or [])))
    v.require(release_v2.get("release_tag") == "global-vehicle-glb-v2", "old_v2_manifest_preserved")
    v.require(len(release_v2.get("assets") or []) == 85, "old_v2_asset_count_preserved")
    v.require(release_v1.get("release_tag") == "global-vehicle-glb-v1", "old_v1_manifest_preserved")
    v.require(len(release_v1.get("assets") or []) == 167, "old_v1_asset_count_preserved")
    # Actual campaign growth and consistency.
    v.require(len(phase4_records) >= 200, "phase4_bulk_record_count", str(len(phase4_records)))
    v.require(len(phase4_real) >= 100, "phase4_bulk_real_count", str(len(phase4_real)))
    v.require(len(records) > len(snap), "total_records_grew")
    seen_sha: set[str] = set()
    for r in records:
        sha = str(r.get("sha256") or "")
        v.require(len(sha) == 64 and sha not in seen_sha, f"sha_unique:{r.get('vehicle_id')}", sha)
        seen_sha.add(sha)
        v.require(r.get("x_ray_ready") is False, f"x_ray_ready_false:{r.get('vehicle_id')}")
        v.require(str(r.get("global_classification") or "") in CLASSIFICATIONS, f"classification_known:{r.get('vehicle_id')}")
        v.require(str(r.get("global_classification")) in (r.get("classifications") or []), f"classification_in_list:{r.get('vehicle_id')}")
        v.require(str(r.get("licence") or "") in ALLOWED_LICENCES, f"licence_known:{r.get('vehicle_id')}", str(r.get("licence")))
        v.require(str(r.get("license_group") or "") in STRICT_GROUPS, f"license_group_known:{r.get('vehicle_id')}")
        url = str(r.get("asset_url") or "")
        tag = str(r.get("release_tag") or "")
        v.require(url.startswith(RELEASE_PREFIX + tag + "/"), f"release_tag_url:{r.get('vehicle_id')}")
        v.require(str(r.get("filename") or "").endswith(".glb"), f"glb_filename:{r.get('vehicle_id')}")
    for r in phase4_records:
        label = str(r.get("vehicle_id"))
        for key in ("vehicle_id", "asset_id", "source_id", "source_candidate_id", "source_repo",
                    "brand", "model", "filename", "classification", "global_classification",
                    "licence", "licence_evidence", "source_url", "download_url", "sha256",
                    "size_bytes", "asset_url", "release_tag", "availability_groups",
                    "classifications", "x_ray_ready", "license_group", "authenticity_evidence",
                    "quality_class", "quality_grade", "phase4_quality_grade", "strict_complete_checks",
                    "mechanical_completeness", "x_ray_score", "x_ray_stage", "licence_class",
                    "exterior_completeness", "release_asset_name", "acquisition_source_family",
                    "thumbnail_path", "thumbnail_status"):
            v.require(r.get(key) is not None and str(r.get(key)) != "", f"phase4_field:{label}:{key}")
        v.require(r.get("release_tag") == release_tag, f"phase4_release_tag:{label}", str(r.get("release_tag")))
        v.require(str(r.get("asset_url") or "").startswith(RELEASE_PREFIX + release_tag + "/"), f"phase4_asset_url:{label}")
        is_real = r.get("real_production_vehicle") is True
        checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
        strict = all_true(checks)
        cls = str(r.get("global_classification") or "")
        grade = str(r.get("phase4_quality_grade") or "")
        v.require(grade == p4.phase4_quality_grade(r), f"phase4_quality_grade_consistent:{label}",
                  f"{grade} != {p4.phase4_quality_grade(r)}")
        v.require(grade in {"A", "B", "C", "D"}, f"phase4_quality_grade_known:{label}", grade)
        v.require(checks.get("glb_container_valid") is True, f"phase4_glb_container_valid:{label}")
        if strict:
            v.require(checks.get("geometry_valid") is True, f"phase4_strict_geometry_valid:{label}")
        v.require(int(r.get("size_bytes") or 0) > 0 and int(r.get("triangle_count") or 0) > 0,
                  f"phase4_glb_counts:{label}")
        v.require(r.get("x_ray_ready") is False, f"phase4_x_ray_false:{label}")
        v.require(0 <= int(r.get("x_ray_score") or 0) <= 5, f"phase4_x_ray_score:{label}")
        v.require(isinstance(r.get("mechanical_completeness"), dict), f"phase4_mechanical:{label}")
        if is_real:
            expected = "COMPLETE_REAL_VEHICLE" if strict else "PARTIAL_REAL_VEHICLE"
            v.require(cls == expected, f"phase4_real_classification:{label}", f"{cls} != {expected}")
            if strict:
                v.require(grade in {"A", "B"}, f"phase4_complete_quality_grade:{label}", grade)
        else:
            v.require(cls in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"}, f"phase4_nonreal_classification:{label}", cls)
            v.require(grade in {"C", "D"}, f"phase4_nonreal_quality_grade:{label}", grade)
        licence = str(r.get("licence") or "")
        group = str(r.get("license_group") or "")
        if licence == "UNKNOWN":
            v.require(group == "UNKNOWN_OR_UNVERIFIED", f"phase4_unknown_group:{label}")
            v.require(r.get("commercial_use_allowed") is None and r.get("redistribution_allowed") is None,
                      f"phase4_unknown_flags:{label}")
        else:
            v.require(group == ("NON_COMMERCIAL_ONLY" if licence in NON_COMMERCIAL else "COMMERCIAL_ALLOWED"),
                      f"phase4_license_group:{label}", f"{licence} -> {group}")
            v.require(r.get("redistribution_allowed") is True, f"phase4_redistribution:{label}")
            v.require(r.get("commercial_use_allowed") is (licence in COMMERCIAL), f"phase4_commercial_flag:{label}")
        if r.get("acquisition_source_family") == "github_release_zip":
            v.require(bool(str(r.get("archive_url") or "").startswith("https://")), f"phase4_archive_url:{label}")
            v.require(bool(str(r.get("archive_entry") or "").strip()), f"phase4_archive_entry:{label}")
        thumb = Path(str(r.get("thumbnail_path") or ""))
        if str(thumb):
            v.require((ROOT / thumb).is_file(), f"phase4_thumbnail_file:{label}", str(thumb))
    # Source family diversity.
    families = {str(r.get("acquisition_source_family") or "") for r in phase4_records}
    v.require(len(families) >= 2, "phase4_multiple_source_families", str(sorted(families)))
    v.require("bulk_archive_library" in families, "phase4_bulk_carros_family")
    v.require("github_release_zip" in families, "phase4_release_archive_family")
    # Counts and catalog honesty.
    v.require(int(counts.get("total_records") or 0) == len(records), "manifest_total_records")
    v.require(int(counts.get("valid_glb_files") or 0) == len(records), "manifest_valid_glb_files")
    v.require(int(counts.get("total_real_vehicle_models") or 0) == len(real), "manifest_total_real")
    v.require(int(counts.get("complete_real_vehicle_models") or 0) == len(complete), "manifest_complete_real")
    v.require(int(counts.get("partial_real_vehicle_models") or 0) == len(partial), "manifest_partial_real")
    v.require(int(counts.get("generic_vehicle_models") or 0) == len(generic), "manifest_generic")
    v.require(int(counts.get("concept_vehicle_models") or 0) == len(concept), "manifest_concept")
    v.require(int(counts.get("verified_glb_bytes") or 0) == sum(int(r.get("size_bytes") or 0) for r in records),
              "manifest_verified_bytes")
    v.require(int(counts.get("phase4_new_records") or 0) == len(phase4_records), "manifest_phase4_new_records")
    v.require(int(counts.get("phase4_new_real_vehicle_models") or 0) == len(phase4_real), "manifest_phase4_new_real")
    v.require(int(counts.get("missing_vehicles") or 0) == len(missing), "manifest_missing_count")
    v.require(int(counts.get("catalog_vehicles") or 0) == len(catalog), "manifest_catalog_count")
    v.require(sum((manifest.get("by_brand") or {}).values()) == len(real), "manifest_by_brand_sum")
    v.require(sum((manifest.get("by_license") or {}).values()) == len(records), "manifest_by_license_sum")
    v.require(sum((manifest.get("by_license_group") or {}).values()) == len(records), "manifest_by_license_group_sum")
    v.require(set((manifest.get("by_license_group") or {}).keys()) <= STRICT_GROUPS, "manifest_license_groups_known")
    v.require(len(catalog) > len(records), "catalog_larger_than_records")
    v.require(len(missing) > 0, "missing_models_recorded")
    acquired_pairs = {(norm(r.get("brand")), norm(r.get("model"))) for r in real}
    missing_pairs = {(norm(m.get("brand")), norm(m.get("model"))) for m in missing}
    v.require(acquired_pairs.isdisjoint(missing_pairs), "acquired_not_listed_missing")
    stats = phase4.get("counts") if isinstance(phase4, dict) and isinstance(phase4.get("counts"), dict) else {}
    # The Phase 4 report JSON is frozen Phase 4 evidence. A later phase (Phase 5) only
    # appends records, so the report figures are compared with the Phase 4-era records
    # (every record that is not a Phase 5 addition) and with the Phase 4-era catalog and
    # missing snapshots that Phase 5 preserves before it replaces those lists.
    phase4_scope = [r for r in records if r.get("asset_origin") != "global_completion_phase5"]
    scope_real = [r for r in phase4_scope if r.get("real_production_vehicle") is True]
    scope_complete = [r for r in scope_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    scope_partial = [r for r in scope_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    scope_generic = [r for r in phase4_scope if r.get("global_classification") == "GENERIC_VEHICLE"]
    scope_concept = [r for r in phase4_scope if r.get("global_classification") == "CONCEPT_VEHICLE"]
    prev_missing_path = MANIFESTS / "global_phase5_previous_missing.json"
    prev_catalog_path = MANIFESTS / "global_phase5_previous_catalog.json"
    report_missing = len([e for e in (load(prev_missing_path).get("vehicles") or []) if isinstance(e, dict)]) \
        if prev_missing_path.is_file() else len(missing)
    report_catalog = len([e for e in (load(prev_catalog_path).get("vehicles") or []) if isinstance(e, dict)]) \
        if prev_catalog_path.is_file() else len(catalog)
    checks_pairs = [
        ("total_records", len(phase4_scope)), ("validated_glb_count", len(phase4_scope)),
        ("real_vehicles_with_glb", len(scope_real)), ("complete_exterior_models", len(scope_complete)),
        ("partial_models", len(scope_partial)), ("generic_assets", len(scope_generic)), ("concept_assets", len(scope_concept)),
        ("missing_vehicles", report_missing), ("total_catalog_vehicles", report_catalog),
        ("phase4_new_records", len(phase4_records)), ("phase4_new_real_vehicles", len(phase4_real)),
        ("phase4_new_complete_exterior_models", len(phase4_complete)),
        ("phase4_new_partial_models", len(phase4_partial)),
        ("phase4_new_generic_assets", len(phase4_generic)), ("phase4_new_concept_assets", len(phase4_concept)),
        ("total_acquired_bytes", sum(int(r.get("size_bytes") or 0) for r in phase4_scope)),
        ("phase4_new_glb_bytes", sum(int(r.get("size_bytes") or 0) for r in phase4_records)),
        ("commercially_permitted_assets", sum(1 for r in phase4_scope if r.get("license_group") == "COMMERCIAL_ALLOWED")),
        ("non_commercial_assets", sum(1 for r in phase4_scope if r.get("license_group") == "NON_COMMERCIAL_ONLY")),
        ("unknown_licence_assets", sum(1 for r in phase4_scope if r.get("license_group") == "UNKNOWN_OR_UNVERIFIED")),
        ("x_ray_ready_actual", sum(1 for r in phase4_scope if r.get("x_ray_ready") is True)),
    ]
    for key, expected in checks_pairs:
        v.require(int(stats.get(key) or 0) == expected, f"phase4_report_{key}", f"{stats.get(key)} != {expected}")
    v.require(int(stats.get("missing_generations_count") or 0) == len(
        ((phase4.get("generation_report") or {}).get("potential_generation_or_facelift_gaps") or [])),
        "phase4_report_missing_generations")
    # Index integration.
    idx_entries = [e for e in index.get("vehicles") or [] if isinstance(e, dict)]
    v.require(len(idx_entries) == len(records), "index_count_matches_manifest")
    idx_by_id = {str(e.get("vehicle_id")): e for e in idx_entries}
    for r in phase4_records:
        label = str(r.get("vehicle_id"))
        entry = idx_by_id.get(label)
        v.require(entry is not None, f"index_entry:{label}")
        if not entry:
            continue
        glb = entry.get("glb") if isinstance(entry.get("glb"), dict) else {}
        v.require(entry.get("phase4_quality_grade") == r.get("phase4_quality_grade"), f"index_phase4_grade:{label}")
        v.require(entry.get("quality_class") == r.get("quality_class"), f"index_quality_class:{label}")
        v.require(int(entry.get("x_ray_score") or 0) == int(r.get("x_ray_score") or 0), f"index_x_ray_score:{label}")
        v.require(entry.get("x_ray_ready") is False and glb.get("x_ray_ready") is False, f"index_x_ray_false:{label}")
        v.require(glb.get("asset_url") == r.get("asset_url"), f"index_asset_url:{label}")
        v.require(entry.get("license_group") == r.get("license_group"), f"index_license_group:{label}")
        v.require(entry.get("global_classification") == r.get("global_classification"), f"index_classification:{label}")
    # Discovery/source health/blocked evidence.
    disc_meta = discovery.get("meta") if isinstance(discovery, dict) and isinstance(discovery.get("meta"), dict) else {}
    queries = disc_meta.get("github_search_queries") or disc_meta.get("queries") or []
    v.require(isinstance(queries, list) and len(queries) >= 1, "discovery_queries_logged", str(len(queries)))
    v.require(len(discovery.get("candidates") or []) >= 200, "discovery_candidates_recorded")
    health_entries = [s for s in manifest.get("source_health") or [] if isinstance(s, dict)]
    v.require(len(health_entries) >= 10, "source_health_entries_present", str(len(health_entries)))
    blocked_count = sum(1 for s in health_entries if str(s.get("health_status") or "").startswith(("blocked", "deferred")) or "blocked" in str(s.get("health_status") or "") or "deferred" in str(s.get("health_status") or ""))
    v.require(blocked_count >= 5, "blocked_sources_recorded", str(blocked_count))
    for s in health_entries:
        v.require(s.get("treated_as_missing") is False, f"source_not_missing:{s.get('source_id')}")
        v.require(bool(s.get("health_status")), f"source_health_status:{s.get('source_id')}")
        v.require("rate_limit_policy" in s, f"source_rate_limit_policy:{s.get('source_id')}")
    v.require(isinstance(sources_doc.get("source_discovery"), dict), "sources_discovery_json")
    v.require(isinstance(recon, dict) and recon.get("authoritative_manifest") ==
              "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json", "reconciliation_authoritative_source")
    v.require(isinstance(recon.get("findings"), list) and len(recon.get("findings") or []) >= 3,
              "reconciliation_findings_published")
    v.require(checkpoint.get("release_tag") == release_tag, "checkpoint_release_tag")
    v.require(isinstance(checkpoint.get("stages"), dict) and len(checkpoint.get("stages") or {}) >= 10,
              "checkpoint_stages_recorded")
    # Release manifest, checksums, uploads.
    v.require(release.get("release_tag") == release_tag, "release_manifest_tag")
    rel_assets = [a for a in release.get("assets") or [] if isinstance(a, dict)]
    v.require(len(rel_assets) == len(phase4_records), "release_manifest_count",
              f"{len(rel_assets)} != {len(phase4_records)}")
    rel_names = {str(a.get("asset_name")) for a in rel_assets}
    for r in phase4_records:
        name = str(r.get("release_asset_name") or r.get("filename"))
        v.require(name in rel_names, f"release_asset_listed:{name}")
    v.require(checksums.get("release_tag") == release_tag, "release_checksums_tag")
    checksum_map = checksums.get("checksums") if isinstance(checksums.get("checksums"), dict) else {}
    for r in phase4_records:
        name = str(r.get("release_asset_name") or r.get("filename"))
        v.require(checksum_map.get(name) == r.get("sha256"), f"release_checksum:{name}")
    upload_list = [u for u in uploads.get("uploads") or [] if isinstance(u, dict)]
    v.require({str(u.get("asset_name")) for u in upload_list} <= rel_names, "upload_names_subset_of_release")
    for item in upload_list:
        name = str(item.get("asset_name") or "")
        path = Path(str(item.get("path") or ""))
        if staging_dir is not None:
            v.require(path.is_file(), f"upload_staging_file:{name}", str(path))
            if path.is_file():
                v.require(sha_file(path) == str(item.get("sha256") or ""), f"upload_staging_sha:{name}")
        else:
            v.require(bool(name) and bool(item.get("sha256")), f"upload_metadata:{name}")
    # Real headless-browser rendering evidence.
    v.require(isinstance(browser, dict) and browser.get("status") == "passed", "browser_check_passed")
    if isinstance(browser, dict):
        v.require(bool(browser.get("vehicle_id")) and str(browser.get("vehicle_id")) in by_id,
                  "browser_check_vehicle_id", str(browser.get("vehicle_id")))
        for surface in ("viewer", "garage"):
            item = browser.get(surface) if isinstance(browser.get(surface), dict) else {}
            v.require(item.get("loaded") is True, f"browser_{surface}_loaded")
            v.require(item.get("contextLost") is False, f"browser_{surface}_context")
            v.require(int(item.get("triangles") or 0) > 0, f"browser_{surface}_triangles", str(item.get("triangles")))
            v.require(int(item.get("uniqueColors") or 0) >= 4, f"browser_{surface}_colors", str(item.get("uniqueColors")))
            v.require(int(item.get("nonBlankPixels") or 0) >= 100, f"browser_{surface}_pixels", str(item.get("nonBlankPixels")))
    # CI evidence gating.
    if ci_status == "passed" or phase4.get("ci_status") == "passed":
        v.require(phase4.get("ci_status") == "passed", "phase4_report_ci_passed")
        v.require(phase4.get("phase_complete") is True, "phase4_report_phase_complete")
        v.require(bool(str(phase4.get("ci_run_url") or "").strip()), "phase4_report_ci_run_url")
        v.require(bool(str(phase4.get("commit_sha") or "").strip()), "phase4_report_commit_sha")
        v.require(phase4.get("coverage_complete") is False, "phase4_report_coverage_not_overclaimed")
        final_text = (REPORTS / "PHASE4_FINAL_COMPLETION_REPORT.md").read_text(encoding="utf-8")
        v.require("CI: `passed`" in final_text, "final_ci_passed_evidence")
        v.require("NOT complete" in final_text or "not complete" in final_text.lower(), "final_not_overclaimed")
        v.require("Headless-browser" in final_text or "headless-browser" in final_text.lower(),
                  "final_browser_evidence")
    # Report content and exact deliverables.
    for name, tokens in REPORT_TOKENS.items():
        path = REPORTS / name
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        v.require(len(text) > 500, f"report_nonempty:{name}", str(len(text)))
        for token in tokens:
            v.require(token.lower() in text.lower(), f"report_token:{name}:{token}")
    deliverables = phase4.get("deliverables") if isinstance(phase4, dict) and isinstance(phase4.get("deliverables"), dict) else {}
    v.require(set(deliverables.keys()) == set(REPORT_FILES), "exact_10_report_deliverables", str(sorted(deliverables.keys())))
    # Viewer/garage tokens remain present.
    viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
    garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
    for token in ("vQualityClass", "vXray", "vQuality", "vLicenseGroup", "vehicleSearch"):
        v.require(token in viewer, f"viewer_token:{token}")
    for token in ("gQualityClass", "gXray", "gQuality", "gLicenseGroup", "vehicleSearch"):
        v.require(token in garage, f"garage_token:{token}")
    return v, phase4


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", default=DEFAULT_TAG)
    parser.add_argument("--staging-dir", default=None)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--ci-status", default=None)
    args = parser.parse_args()
    staging = Path(args.staging_dir).resolve() if args.staging_dir else None
    v, phase4 = validate(args.release_tag, staging, args.ci_status)
    passed = not v.errors
    payload = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_global_phase4_registry.py",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok),
        "checks_total": len(v.checks),
        "errors": v.errors,
        "release_tag": args.release_tag,
    }
    if args.write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "global_phase4_validation_report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        manifest_path = MANIFESTS / "global_vehicle_manifest.json"
        if manifest_path.is_file():
            manifest = load(manifest_path)
            manifest["phase4_validation_status"] = payload["status"]
            manifest["phase4_validation_checks"] = {"passed": payload["checks_passed"],
                                                     "total": payload["checks_total"]}
            if args.ci_status:
                manifest["phase4_validation_ci_status"] = args.ci_status
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Phase 4 registry validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for error in v.errors[:100]:
        print("ERROR: " + error)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
