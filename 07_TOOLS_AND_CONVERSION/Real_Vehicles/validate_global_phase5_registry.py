#!/usr/bin/env python3
"""Validate the Phase 5 global multi-source acquisition registry, reports and evidence.

Runs offline against the committed manifests/reports and the Phase 5 stage files.
The only optional filesystem checks are the staging GLB SHA check (when
--staging-dir is given) and the browser check JSON written by the real Chromium
run in CI. Nothing is downloaded.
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
DEFAULT_TAG = "global-vehicle-glb-v5"
ALLOWED_LICENCES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0",
                    "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN"}
COMMERCIAL = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "MIT", "Apache-2.0", "MPL-2.0"}
NON_COMMERCIAL = {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}
CLASSIFICATIONS = {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
                   "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE"}
ALLOWED_FAMILIES = {"github_sample_assets_library", "github_dynamic_discovery", "bulk_archive_library",
                    "github_release_zip", "github_curated_repository"}
PHASE5_ORIGIN = "global_completion_phase5"
KHRONOS_SOURCE_ID = "github-khronos-gltf-sample-assets"
REPORT_FILES = [
    "PHASE5_FINAL_COMPLETION_REPORT.md",
    "PHASE5_VEHICLE_COVERAGE_REPORT.md",
    "PHASE5_BRAND_COVERAGE_REPORT.md",
    "PHASE5_GENERATION_COVERAGE_REPORT.md",
    "PHASE5_SOURCE_DISCOVERY_REPORT.md",
    "PHASE5_BULK_ACQUISITION_REPORT.md",
    "PHASE5_GLB_QUALITY_REPORT.md",
    "PHASE5_LICENCE_CLASSIFICATION_REPORT.md",
    "PHASE5_FAILED_ACQUISITION_REPORT.md",
    "PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md",
]
REQUIRED = [
    "MANIFESTS/global_vehicle_manifest.json",
    "MANIFESTS/global_vehicle_index.json",
    "MANIFESTS/global_vehicle_catalog.json",
    "MANIFESTS/global_vehicle_missing.json",
    "MANIFESTS/global_asset_sources.json",
    "MANIFESTS/global_license_registry.json",
    "MANIFESTS/global_source_health.json",
    "MANIFESTS/global_phase0_reconciliation.json",
    "MANIFESTS/global_phase0_reconciliation_phase4.json",
    "MANIFESTS/global_phase0_reconciliation_phase5.json",
    "MANIFESTS/global_phase3_checkpoint.json",
    "MANIFESTS/global_phase3_previous_manifest.json",
    "MANIFESTS/global_phase3_discovery.json",
    "MANIFESTS/global_phase3_candidates.json",
    "MANIFESTS/global_phase3_licensed.json",
    "MANIFESTS/global_phase3_downloaded.json",
    "MANIFESTS/global_phase3_acquired.json",
    "MANIFESTS/global_phase3_validated.json",
    "MANIFESTS/global_phase3_classified.json",
    "MANIFESTS/global_phase3_duplicates.json",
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
    "MANIFESTS/global_phase5_checkpoint.json",
    "MANIFESTS/global_phase5_previous_manifest.json",
    "MANIFESTS/global_phase5_previous_catalog.json",
    "MANIFESTS/global_phase5_previous_missing.json",
    "MANIFESTS/global_phase5_discovery.json",
    "MANIFESTS/global_phase5_candidates.json",
    "MANIFESTS/global_phase5_licensed.json",
    "MANIFESTS/global_phase5_downloaded.json",
    "MANIFESTS/global_phase5_acquired.json",
    "MANIFESTS/global_phase5_validated.json",
    "MANIFESTS/global_phase5_classified.json",
    "MANIFESTS/global_phase5_duplicates.json",
    "REPORTS/global_vehicle_phase5_report.json",
    "REPORTS/global_phase5_release_asset_manifest.json",
    "REPORTS/global_phase5_release_upload_files.json",
    "REPORTS/global_phase5_release_checksums.json",
    "REPORTS/global_phase5_run.json",
    "REPORTS/global_phase5_browser_check.json",
    "REPORTS/global_vehicle_phase3_report.json",
    "REPORTS/global_phase3_release_asset_manifest.json",
    "REPORTS/global_vehicle_phase2_report.json",
    "REPORTS/global_release_asset_manifest_v1.json",
    "REPORTS/global_release_asset_manifest_v2.json",
    "REPORTS/global_phase3_validation_report.json",
    "REPORTS/global_phase4_release_asset_manifest.json",
    "REPORTS/global_phase4_browser_check.json",
]
REQUIRED += [f"REPORTS/{name}" for name in REPORT_FILES]
REPORT_TOKENS = {
    "PHASE5_FINAL_COMPLETION_REPORT.md": [
        "Before and after", "Unique real vehicles with GLB", "Complete exterior production vehicles",
        "Partial production vehicles", "New manufacturers", "New vehicle models", "New generations and facelifts",
        "Generic assets", "Concept assets", "Total validated GLBs", "Total acquired bytes",
        "Commercially permitted assets", "Non-commercial assets", "Unknown licence assets",
        "Failed acquisitions", "Remaining missing vehicles", "Release URL", "CI", "Commit SHA",
        "Preview", "remaining limitations", "NOT complete",
    ],
    "PHASE5_VEHICLE_COVERAGE_REPORT.md": [
        "Total real vehicle models", "Complete real vehicle models", "Partial real vehicle models",
        "Generic models", "Concept/fictional models", "Unique manufacturers", "Unique generations",
        "Unique model years", "Missing catalog vehicles", "Verified GLB bytes",
        "Total catalog vehicles", "Real vehicles with GLBs", "Coverage matrix", "Actual X-Ray Ready vehicles",
    ],
    "PHASE5_BRAND_COVERAGE_REPORT.md": ["Brand coverage", "New manufacturers", "Total real", "Catalog", "Missing"],
    "PHASE5_GENERATION_COVERAGE_REPORT.md": ["Generation Coverage", "New generations/facelifts",
                                               "Missing generations", "Basis"],
    "PHASE5_SOURCE_DISCOVERY_REPORT.md": [
        "Source families explored", "GitHub Repository Mining", "Open Game Asset Mining",
        "Public 3D Model Archives", "Automotive Community Repositories", "Bulk Archive Discovery",
        "Raw candidates discovered", "Blocked", "Source health",
    ],
    "PHASE5_BULK_ACQUISITION_REPORT.md": [
        "Bulk Acquisition Report", "pedrosoandre/carros", "vevalabs/openx-assets", "coopercodes/bmwGLB",
        "KhronosGroup/glTF-Sample-Assets", "Release archive", "Total acquired bytes", "Duplicates",
        "Failed acquisitions",
    ],
    "PHASE5_GLB_QUALITY_REPORT.md": [
        "Quality grades", "A — Excellent production-ready exterior", "B — Good production-ready exterior",
        "C — Usable with limitations", "D — Poor quality or unsuitable", "Mechanical component",
        "Interior assembly", "Thumbnails", "Strict Complete exterior checks",
    ],
    "PHASE5_LICENCE_CLASSIFICATION_REPORT.md": [
        "Commercially permitted", "Non-commercial only", "Restricted", "Unknown/unverified",
        "never assumed commercial", "MPL-2.0", "CC-BY-4.0", "KhronosGroup/glTF-Sample-Assets",
    ],
    "PHASE5_FAILED_ACQUISITION_REPORT.md": [
        "Failed Acquisition Report", "Blocked", "Deferred", "Download", "not silently discarded",
    ],
    "PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md": [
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
        license_registry = load(MANIFESTS / "global_license_registry.json")
        recon = load(MANIFESTS / "global_phase0_reconciliation_phase5.json")
        checkpoint = load(MANIFESTS / "global_phase5_checkpoint.json")
        snapshot = load(MANIFESTS / "global_phase5_previous_manifest.json")
        prev_catalog = load(MANIFESTS / "global_phase5_previous_catalog.json")
        prev_missing = load(MANIFESTS / "global_phase5_previous_missing.json")
        discovery = load(MANIFESTS / "global_phase5_discovery.json")
        classified = load(MANIFESTS / "global_phase5_classified.json")
        phase5 = load(REPORTS / "global_vehicle_phase5_report.json")
        phase4 = load(REPORTS / "global_vehicle_phase4_report.json")
        release = load(REPORTS / "global_phase5_release_asset_manifest.json")
        uploads = load(REPORTS / "global_phase5_release_upload_files.json")
        checksums = load(REPORTS / "global_phase5_release_checksums.json")
        browser = load(REPORTS / "global_phase5_browser_check.json")
        release_v4 = load(REPORTS / "global_phase4_release_asset_manifest.json")
        release_v3 = load(REPORTS / "global_phase3_release_asset_manifest.json")
        release_v2 = load(REPORTS / "global_release_asset_manifest_v2.json")
        release_v1 = load(REPORTS / "global_release_asset_manifest_v1.json")
    except Exception as exc:  # noqa: BLE001
        v.require(False, "phase5_json_parse", str(exc))
        return v, None
    records = [r for r in manifest.get("vehicles") or [] if isinstance(r, dict)]
    counts = manifest.get("counts") or {}
    phase5_records = [r for r in records if r.get("asset_origin") == PHASE5_ORIGIN]
    phase5_real = [r for r in phase5_records if r.get("real_production_vehicle") is True]
    phase5_complete = [r for r in phase5_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    phase5_partial = [r for r in phase5_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    phase5_generic = [r for r in phase5_records if r.get("global_classification") == "GENERIC_VEHICLE"]
    phase5_concept = [r for r in phase5_records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    real = [r for r in records if r.get("real_production_vehicle") is True]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    missing = [e for e in missing_doc.get("vehicles") or [] if isinstance(e, dict)]
    catalog = [e for e in catalog_doc.get("vehicles") or [] if isinstance(e, dict)]
    snap_records = [r for r in snapshot.get("vehicles") or [] if isinstance(r, dict)] if isinstance(snapshot, dict) else []
    # The Phase 4 baseline (1002 records) is preserved unchanged.
    v.require(len(snap_records) >= 1002, "phase5_snapshot_present", str(len(snap_records)))
    by_id = {str(r.get("vehicle_id")): r for r in records}
    for old in snap_records:
        label = str(old.get("vehicle_id"))
        new = by_id.get(label)
        v.require(new is not None, f"snapshot_vehicle_preserved:{label}")
        if not new:
            continue
        for key in ("asset_id", "sha256", "size_bytes", "licence", "asset_url", "source_id",
                    "source_candidate_id", "release_tag", "filename", "classification",
                    "global_classification", "real_production_vehicle", "authenticity_evidence",
                    "licence_evidence", "x_ray_ready", "quality_class", "x_ray_score",
                    "availability_groups", "classifications", "phase4_quality_grade"):
            v.require(new.get(key) == old.get(key), f"snapshot_field_preserved:{label}:{key}",
                      f"{new.get(key)} != {old.get(key)}")
    # The Phase 4-era catalog and missing lists are preserved as snapshots.
    prev_catalog_entries = [e for e in prev_catalog.get("vehicles") or [] if isinstance(e, dict)]
    prev_missing_entries = [e for e in prev_missing.get("vehicles") or [] if isinstance(e, dict)]
    phase4_counts = phase4.get("counts") if isinstance(phase4, dict) and isinstance(phase4.get("counts"), dict) else {}
    v.require(len(prev_catalog_entries) == int(phase4_counts.get("total_catalog_vehicles") or -1),
              "phase4_catalog_snapshot_preserved",
              f"{len(prev_catalog_entries)} != {phase4_counts.get('total_catalog_vehicles')}")
    v.require(len(prev_missing_entries) == int(phase4_counts.get("missing_vehicles") or -1),
              "phase4_missing_snapshot_preserved",
              f"{len(prev_missing_entries)} != {phase4_counts.get('missing_vehicles')}")
    # Old release manifests remain present and are never replaced.
    v.require(release_v4.get("release_tag") == "global-vehicle-glb-v4", "old_v4_manifest_preserved")
    v.require(len(release_v4.get("assets") or []) == 563, "old_v4_asset_count_preserved",
              str(len(release_v4.get("assets") or [])))
    v.require(release_v3.get("release_tag") == "global-vehicle-glb-v3", "old_v3_manifest_preserved")
    v.require(len(release_v3.get("assets") or []) == 12, "old_v3_asset_count_preserved")
    v.require(release_v2.get("release_tag") == "global-vehicle-glb-v2", "old_v2_manifest_preserved")
    v.require(len(release_v2.get("assets") or []) == 85, "old_v2_asset_count_preserved")
    v.require(release_v1.get("release_tag") == "global-vehicle-glb-v1", "old_v1_manifest_preserved")
    v.require(len(release_v1.get("assets") or []) == 167, "old_v1_asset_count_preserved")
    # Phase 5 actually acquired new models: counts alone are never the success criterion.
    v.require(len(phase5_records) >= 1, "phase5_has_new_records")
    v.require(len(records) > len(snap_records), "total_records_grew")
    v.require(int(counts.get("phase5_new_records") or 0) == len(phase5_records),
              "manifest_phase5_new_records")
    v.require(int(counts.get("phase5_new_real_vehicle_models") or 0) == len(phase5_real),
              "manifest_phase5_new_real")
    v.require(isinstance(classified.get("records"), list), "phase5_classified_stage")
    # Every record in the manifest stays valid, unique and honest.
    seen_sha: set[str] = set()
    for r in records:
        sha = str(r.get("sha256") or "")
        v.require(len(sha) == 64 and sha not in seen_sha, f"sha_unique:{r.get('vehicle_id')}", sha)
        seen_sha.add(sha)
        v.require(r.get("x_ray_ready") is False, f"x_ray_ready_false:{r.get('vehicle_id')}")
        cls = str(r.get("global_classification") or "")
        v.require(cls in CLASSIFICATIONS, f"classification_known:{r.get('vehicle_id')}", cls)
        v.require(cls in (r.get("classifications") or []), f"classification_in_list:{r.get('vehicle_id')}")
        if cls == "GENERIC_VEHICLE":
            v.require(r.get("real_production_vehicle") is not True, f"generic_never_real:{r.get('vehicle_id')}")
        v.require(str(r.get("licence") or "") in ALLOWED_LICENCES, f"licence_known:{r.get('vehicle_id')}",
                  str(r.get("licence")))
        v.require(str(r.get("license_group") or "") in STRICT_GROUPS, f"license_group_known:{r.get('vehicle_id')}")
        url = str(r.get("asset_url") or "")
        tag = str(r.get("release_tag") or "")
        v.require(url.startswith(RELEASE_PREFIX + tag + "/"), f"release_tag_url:{r.get('vehicle_id')}")
        v.require(str(r.get("filename") or "").endswith(".glb"), f"glb_filename:{r.get('vehicle_id')}")
    # Per-record Phase 5 evidence: geometry/mesh structure, licence honesty, no overclaiming.
    families: set[str] = set()
    for r in phase5_records:
        label = str(r.get("vehicle_id"))
        for key in ("vehicle_id", "asset_id", "source_id", "source_candidate_id", "source_repo",
                    "brand", "model", "filename", "classification", "global_classification",
                    "licence", "licence_evidence", "source_url", "download_url", "sha256",
                    "size_bytes", "asset_url", "release_tag", "availability_groups",
                    "classifications", "x_ray_ready", "license_group", "authenticity_evidence",
                    "quality_class", "quality_grade", "phase5_quality_grade", "strict_complete_checks",
                    "mechanical_completeness", "x_ray_score", "x_ray_stage", "licence_class",
                    "exterior_completeness", "release_asset_name", "acquisition_source_family",
                    "thumbnail_path", "thumbnail_status"):
            v.require(r.get(key) is not None and str(r.get(key)) != "", f"phase5_field:{label}:{key}")
        v.require(r.get("release_tag") == release_tag, f"phase5_release_tag:{label}", str(r.get("release_tag")))
        v.require(str(r.get("asset_url") or "").startswith(RELEASE_PREFIX + release_tag + "/"),
                  f"phase5_asset_url:{label}")
        family = str(r.get("acquisition_source_family") or "")
        families.add(family)
        v.require(family in ALLOWED_FAMILIES, f"phase5_source_family:{label}", family)
        is_real = r.get("real_production_vehicle") is True
        checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
        strict = all_true(checks)
        cls = str(r.get("global_classification") or "")
        grade = str(r.get("phase5_quality_grade") or "")
        v.require(grade == p4.phase4_quality_grade(r), f"phase5_quality_grade_consistent:{label}",
                  f"{grade} != {p4.phase4_quality_grade(r)}")
        v.require(grade in {"A", "B", "C", "D"}, f"phase5_quality_grade_known:{label}", grade)
        v.require(checks.get("glb_container_valid") is True, f"phase5_glb_container_valid:{label}")
        if strict:
            v.require(checks.get("geometry_valid") is True, f"phase5_strict_geometry_valid:{label}")
        v.require(int(r.get("size_bytes") or 0) > 0 and int(r.get("triangle_count") or 0) > 0,
                  f"phase5_glb_counts:{label}")
        v.require(isinstance(r.get("bounding_box"), dict) and bool(r.get("bounding_box")),
                  f"phase5_bounding_box_evidence:{label}")
        v.require(int(r.get("mesh_count") or 0) > 0, f"phase5_mesh_count_evidence:{label}")
        v.require(r.get("x_ray_ready") is False, f"phase5_x_ray_false:{label}")
        v.require(0 <= int(r.get("x_ray_score") or 0) <= 5, f"phase5_x_ray_score:{label}")
        v.require(isinstance(r.get("mechanical_completeness"), dict), f"phase5_mechanical:{label}")
        if is_real:
            expected = "COMPLETE_REAL_VEHICLE" if strict else "PARTIAL_REAL_VEHICLE"
            v.require(cls == expected, f"phase5_real_classification:{label}", f"{cls} != {expected}")
            if strict:
                v.require(grade in {"A", "B"}, f"phase5_complete_quality_grade:{label}", grade)
        else:
            v.require(cls in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"}, f"phase5_nonreal_classification:{label}", cls)
            v.require(grade in {"C", "D"}, f"phase5_nonreal_quality_grade:{label}", grade)
            if cls == "GENERIC_VEHICLE":
                v.require(norm(r.get("brand")) in {"generic", "generico"}, f"phase5_generic_brand:{label}",
                          str(r.get("brand")))
        if r.get("source_id") == KHRONOS_SOURCE_ID:
            v.require(family == "github_sample_assets_library", f"phase5_khronos_family:{label}", family)
            v.require(r.get("real_production_vehicle") is False, f"phase5_khronos_never_real:{label}")
            v.require(norm(r.get("brand")) in {"generic", "generico"}, f"phase5_khronos_generic_brand:{label}")
            v.require(cls == "GENERIC_VEHICLE", f"phase5_khronos_classification:{label}", cls)
            v.require(str(r.get("source_kind") or "") == "github_curated_generic_sample_model",
                      f"phase5_khronos_source_kind:{label}", str(r.get("source_kind")))
            v.require("README.md" in str(r.get("licence_evidence") or ""),
                      f"phase5_khronos_licence_evidence:{label}")
            v.require("README.md" in str(r.get("authenticity_evidence") or ""),
                      f"phase5_khronos_authenticity_evidence:{label}")
        licence = str(r.get("licence") or "")
        group = str(r.get("license_group") or "")
        if licence == "UNKNOWN":
            v.require(group == "UNKNOWN_OR_UNVERIFIED", f"phase5_unknown_group:{label}")
            v.require(r.get("commercial_use_allowed") is None and r.get("redistribution_allowed") is None,
                      f"phase5_unknown_flags:{label}")
        else:
            v.require(group == ("NON_COMMERCIAL_ONLY" if licence in NON_COMMERCIAL else "COMMERCIAL_ALLOWED"),
                      f"phase5_license_group:{label}", f"{licence} -> {group}")
            v.require(r.get("redistribution_allowed") is True, f"phase5_redistribution:{label}")
            v.require(r.get("commercial_use_allowed") is (licence in COMMERCIAL), f"phase5_commercial_flag:{label}")
        if family == "github_release_zip":
            v.require(bool(str(r.get("archive_url") or "").startswith("https://")), f"phase5_archive_url:{label}")
            v.require(bool(str(r.get("archive_entry") or "").strip()), f"phase5_archive_entry:{label}")
        thumb = Path(str(r.get("thumbnail_path") or ""))
        if str(thumb):
            v.require((ROOT / thumb).is_file(), f"phase5_thumbnail_file:{label}", str(thumb))
            v.require("phase5" in str(thumb).replace("\\", "/"), f"phase5_thumbnail_location:{label}", str(thumb))
    v.require(bool(families), "phase5_source_families_recorded")
    # Counts and catalog honesty (current manifest vs current records).
    v.require(int(counts.get("total_records") or 0) == len(records), "manifest_total_records")
    v.require(int(counts.get("valid_glb_files") or 0) == len(records), "manifest_valid_glb_files")
    v.require(int(counts.get("total_real_vehicle_models") or 0) == len(real), "manifest_total_real")
    v.require(int(counts.get("complete_real_vehicle_models") or 0) == len(complete), "manifest_complete_real")
    v.require(int(counts.get("partial_real_vehicle_models") or 0) == len(partial), "manifest_partial_real")
    v.require(int(counts.get("generic_vehicle_models") or 0) == len(generic), "manifest_generic")
    v.require(int(counts.get("concept_vehicle_models") or 0) == len(concept), "manifest_concept")
    v.require(int(counts.get("verified_glb_bytes") or 0) == sum(int(r.get("size_bytes") or 0) for r in records),
              "manifest_verified_bytes")
    v.require(int(counts.get("missing_vehicles") or 0) == len(missing), "manifest_missing_count")
    v.require(int(counts.get("catalog_vehicles") or 0) == len(catalog), "manifest_catalog_count")
    v.require(sum((manifest.get("by_brand") or {}).values()) == len(real), "manifest_by_brand_sum")
    v.require(sum((manifest.get("by_license") or {}).values()) == len(records), "manifest_by_license_sum")
    v.require(sum((manifest.get("by_license_group") or {}).values()) == len(records),
              "manifest_by_license_group_sum")
    v.require(set((manifest.get("by_license_group") or {}).keys()) <= STRICT_GROUPS,
              "manifest_license_groups_known")
    v.require(len(catalog) > len(records), "catalog_larger_than_records")
    v.require(len(missing) > 0, "missing_models_recorded")
    acquired_pairs = {(norm(r.get("brand")), norm(r.get("model"))) for r in real}
    missing_pairs = {(norm(m.get("brand")), norm(m.get("model"))) for m in missing}
    v.require(acquired_pairs.isdisjoint(missing_pairs), "acquired_not_listed_missing")
    v.require(isinstance(license_registry.get("phase5_by_license_group"), dict), "license_registry_phase5")
    v.require(sum((license_registry.get("by_license_group") or {}).values()) == len(records),
              "license_registry_total")
    # Phase 5 report figures are computed from the same current state.
    stats = phase5.get("counts") if isinstance(phase5, dict) and isinstance(phase5.get("counts"), dict) else {}
    checks_pairs = [
        ("total_records", len(records)), ("validated_glb_count", len(records)),
        ("real_vehicles_with_glb", len(real)), ("complete_exterior_models", len(complete)),
        ("partial_models", len(partial)), ("generic_assets", len(generic)), ("concept_assets", len(concept)),
        ("missing_vehicles", len(missing)), ("total_catalog_vehicles", len(catalog)),
        ("phase5_new_records", len(phase5_records)), ("phase5_new_real_vehicles", len(phase5_real)),
        ("phase5_new_complete_exterior_models", len(phase5_complete)),
        ("phase5_new_partial_models", len(phase5_partial)),
        ("phase5_new_generic_assets", len(phase5_generic)), ("phase5_new_concept_assets", len(phase5_concept)),
        ("total_acquired_bytes", sum(int(r.get("size_bytes") or 0) for r in records)),
        ("phase5_new_glb_bytes", sum(int(r.get("size_bytes") or 0) for r in phase5_records)),
        ("commercially_permitted_assets", sum(1 for r in records if r.get("license_group") == "COMMERCIAL_ALLOWED")),
        ("non_commercial_assets", sum(1 for r in records if r.get("license_group") == "NON_COMMERCIAL_ONLY")),
        ("unknown_licence_assets", sum(1 for r in records if r.get("license_group") == "UNKNOWN_OR_UNVERIFIED")),
        ("x_ray_ready_actual", sum(1 for r in records if r.get("x_ray_ready") is True)),
        ("geometric_mesh_structure_evidence_records", sum(
            1 for r in phase5_records
            if isinstance(r.get("strict_complete_checks"), dict)
            and isinstance(r.get("bounding_box"), dict)
            and int(r.get("triangle_count") or 0) > 0
            and int(r.get("mesh_count") or 0) > 0)),
    ]
    for key, expected in checks_pairs:
        v.require(int(stats.get(key) or 0) == expected, f"phase5_report_{key}",
                  f"{stats.get(key)} != {expected}")
    v.require(int(stats.get("missing_generations_count") or 0) == len(
        ((phase5.get("generation_report") or {}).get("potential_generation_or_facelift_gaps") or [])),
        "phase5_report_missing_generations")
    v.require(phase5.get("coverage_complete") is False, "phase5_report_coverage_not_overclaimed")
    v.require(phase5.get("release_tag") == release_tag, "phase5_report_release_tag")
    # Index integration.
    idx_entries = [e for e in index.get("vehicles") or [] if isinstance(e, dict)]
    v.require(len(idx_entries) == len(records), "index_count_matches_manifest")
    idx_by_id = {str(e.get("vehicle_id")): e for e in idx_entries}
    for r in phase5_records:
        label = str(r.get("vehicle_id"))
        entry = idx_by_id.get(label)
        v.require(entry is not None, f"index_entry:{label}")
        if not entry:
            continue
        glb = entry.get("glb") if isinstance(entry.get("glb"), dict) else {}
        v.require(entry.get("phase5_quality_grade") == r.get("phase5_quality_grade"),
                  f"index_phase5_grade:{label}")
        v.require(entry.get("quality_class") == r.get("quality_class"), f"index_quality_class:{label}")
        v.require(int(entry.get("x_ray_score") or 0) == int(r.get("x_ray_score") or 0),
                  f"index_x_ray_score:{label}")
        v.require(entry.get("x_ray_ready") is False and glb.get("x_ray_ready") is False,
                  f"index_x_ray_false:{label}")
        v.require(glb.get("asset_url") == r.get("asset_url"), f"index_asset_url:{label}")
        v.require(entry.get("license_group") == r.get("license_group"), f"index_license_group:{label}")
        v.require(entry.get("global_classification") == r.get("global_classification"),
                  f"index_classification:{label}")
        v.require(entry.get("asset_origin") == PHASE5_ORIGIN, f"index_asset_origin:{label}")
        v.require(entry.get("acquisition_source_family") == r.get("acquisition_source_family"),
                  f"index_source_family:{label}")
    # Discovery / source health / blocked evidence.
    disc_meta = discovery.get("meta") if isinstance(discovery, dict) and isinstance(discovery.get("meta"), dict) else {}
    queries = disc_meta.get("github_search_queries") or disc_meta.get("queries") or []
    v.require(isinstance(queries, list) and len(queries) >= 1, "discovery_queries_logged", str(len(queries)))
    v.require(len(discovery.get("candidates") or []) >= 1, "discovery_candidates_recorded")
    v.require(len(discovery.get("sources") or []) >= 4, "discovery_sources_checked",
              str(len(discovery.get("sources") or [])))
    # Khronos samples were discovered and acquired once: a later run reports 0 NEW Khronos
    # candidates because the already-acquired models are skipped by their download URL, so
    # the evidence is the Khronos source check plus the acquired Khronos records themselves.
    khronos_acquired = [r for r in phase5_records if r.get("source_id") == KHRONOS_SOURCE_ID]
    v.require(len(khronos_acquired) >= 1, "khronos_samples_acquired", str(len(khronos_acquired)))
    v.require("khronos_sample_candidates" in disc_meta, "khronos_samples_checked",
              str(disc_meta.get("khronos_sample_candidates")))
    health_entries = [s for s in manifest.get("source_health") or [] if isinstance(s, dict)]
    v.require(len(health_entries) >= 10, "source_health_entries_present", str(len(health_entries)))
    blocked_count = sum(1 for s in health_entries
                        if str(s.get("health_status") or "").startswith(("blocked", "deferred"))
                        or "blocked" in str(s.get("health_status") or "")
                        or "deferred" in str(s.get("health_status") or ""))
    v.require(blocked_count >= 5, "blocked_sources_recorded", str(blocked_count))
    for s in health_entries:
        v.require(s.get("treated_as_missing") is False, f"source_not_missing:{s.get('source_id')}")
        v.require(bool(s.get("health_status")), f"source_health_status:{s.get('source_id')}")
        v.require("rate_limit_policy" in s, f"source_rate_limit_policy:{s.get('source_id')}")
    khronos_health = next((s for s in health_entries if s.get("source_id") == KHRONOS_SOURCE_ID), None)
    v.require(khronos_health is not None, "khronos_source_health_recorded")
    if khronos_health:
        v.require(int(khronos_health.get("candidates_found") or 0) >= 1, "khronos_candidates_found",
                  str(khronos_health.get("candidates_found")))
    v.require(isinstance(sources_doc.get("source_discovery"), dict), "sources_discovery_json")
    v.require(isinstance(recon, dict) and recon.get("authoritative_manifest") ==
              "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json",
              "reconciliation_authoritative_source")
    v.require(isinstance(recon.get("findings"), list) and len(recon.get("findings") or []) >= 3,
              "reconciliation_findings_published")
    v.require(checkpoint.get("release_tag") == release_tag, "checkpoint_release_tag")
    v.require(isinstance(checkpoint.get("stages"), dict) and len(checkpoint.get("stages") or {}) >= 10,
              "checkpoint_stages_recorded")
    # Release manifest, checksums and uploads for the new versioned release.
    v.require(release.get("release_tag") == release_tag, "release_manifest_tag")
    rel_assets = [a for a in release.get("assets") or [] if isinstance(a, dict)]
    v.require(len(rel_assets) == len(phase5_records), "release_manifest_count",
              f"{len(rel_assets)} != {len(phase5_records)}")
    rel_names = {str(a.get("asset_name")) for a in rel_assets}
    v4_names = {str(a.get("asset_name")) for a in release_v4.get("assets") or [] if isinstance(a, dict)}
    v.require(not (rel_names & v4_names), "release_asset_names_new_for_v5",
              str(sorted(rel_names & v4_names)[:5]))
    for r in phase5_records:
        name = str(r.get("release_asset_name") or r.get("filename"))
        v.require(name in rel_names, f"release_asset_listed:{name}")
    v.require(checksums.get("release_tag") == release_tag, "release_checksums_tag")
    checksum_map = checksums.get("checksums") if isinstance(checksums.get("checksums"), dict) else {}
    for r in phase5_records:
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
    # Real headless-browser rendering evidence for the Phase 5 release GLB.
    v.require(isinstance(browser, dict) and browser.get("status") == "passed", "browser_check_passed")
    if isinstance(browser, dict):
        vehicle_id = str(browser.get("vehicle_id"))
        v.require(bool(vehicle_id) and vehicle_id in by_id, "browser_check_vehicle_id", vehicle_id)
        selected = by_id.get(vehicle_id) or {}
        v.require(selected.get("asset_origin") == PHASE5_ORIGIN, "browser_check_phase5_record", vehicle_id)
        v.require(browser.get("asset_id") == selected.get("asset_id"), "browser_check_asset_id", vehicle_id)
        v.require(browser.get("asset_url") == selected.get("asset_url"), "browser_check_asset_url", vehicle_id)
        for surface in ("viewer", "garage"):
            item = browser.get(surface) if isinstance(browser.get(surface), dict) else {}
            v.require(item.get("loaded") is True, f"browser_{surface}_loaded")
            v.require(item.get("contextLost") is False, f"browser_{surface}_context")
            v.require(int(item.get("triangles") or 0) > 0, f"browser_{surface}_triangles", str(item.get("triangles")))
            v.require(int(item.get("uniqueColors") or 0) >= 4, f"browser_{surface}_colors", str(item.get("uniqueColors")))
            v.require(int(item.get("nonBlankPixels") or 0) >= 100, f"browser_{surface}_pixels",
                      str(item.get("nonBlankPixels")))
        v.require(int((browser.get("garage") or {}).get("vehicleMeshes") or 0) > 0, "browser_garage_vehicle_meshes")
        v.require(bool(str(browser.get("viewer_screenshot") or "").strip()), "browser_viewer_screenshot")
        v.require(bool(str(browser.get("garage_screenshot") or "").strip()), "browser_garage_screenshot")
    # CI evidence gating.
    if ci_status == "passed" or phase5.get("ci_status") == "passed":
        v.require(phase5.get("ci_status") == "passed", "phase5_report_ci_passed")
        v.require(phase5.get("phase_complete") is True, "phase5_report_phase_complete")
        v.require(bool(str(phase5.get("ci_run_url") or "").strip()), "phase5_report_ci_run_url")
        v.require(bool(str(phase5.get("commit_sha") or "").strip()), "phase5_report_commit_sha")
        v.require(phase5.get("coverage_complete") is False, "phase5_report_coverage_not_overclaimed_ci")
        final_text = (REPORTS / "PHASE5_FINAL_COMPLETION_REPORT.md").read_text(encoding="utf-8")
        v.require("CI: `passed`" in final_text, "final_ci_passed_evidence")
        v.require("NOT complete" in final_text or "not complete" in final_text.lower(), "final_not_overclaimed")
        v.require("Headless-browser" in final_text or "headless-browser" in final_text.lower(),
                  "final_browser_evidence")
        v.require(bool(phase5.get("browser_check")), "phase5_report_browser_check_embedded")
    # Report content and exact 10 deliverables.
    for name, tokens in REPORT_TOKENS.items():
        path = REPORTS / name
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        v.require(len(text) > 500, f"report_nonempty:{name}", str(len(text)))
        for token in tokens:
            v.require(token.lower() in text.lower(), f"report_token:{name}:{token}")
    deliverables = phase5.get("deliverables") if isinstance(phase5, dict) and isinstance(phase5.get("deliverables"), dict) else {}
    v.require(set(deliverables.keys()) == set(REPORT_FILES), "exact_10_report_deliverables",
              str(sorted(deliverables.keys())))
    # Viewer/garage integration tokens remain present.
    viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
    garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
    for token in ("vQualityClass", "vXray", "vQuality", "vLicenseGroup", "vehicleSearch"):
        v.require(token in viewer, f"viewer_token:{token}")
    for token in ("gQualityClass", "gXray", "gQuality", "gLicenseGroup", "vehicleSearch"):
        v.require(token in garage, f"garage_token:{token}")
    return v, phase5


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", default=DEFAULT_TAG)
    parser.add_argument("--staging-dir", default=None)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--ci-status", default=None)
    args = parser.parse_args()
    staging = Path(args.staging_dir).resolve() if args.staging_dir else None
    v, phase5 = validate(args.release_tag, staging, args.ci_status)
    passed = not v.errors
    payload = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_global_phase5_registry.py",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok),
        "checks_total": len(v.checks),
        "errors": v.errors,
        "release_tag": args.release_tag,
    }
    if args.write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "global_phase5_validation_report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        manifest_path = MANIFESTS / "global_vehicle_manifest.json"
        if manifest_path.is_file():
            manifest = load(manifest_path)
            manifest["phase5_validation_status"] = payload["status"]
            manifest["phase5_validation_checks"] = {"passed": payload["checks_passed"],
                                                     "total": payload["checks_total"]}
            if args.ci_status:
                manifest["phase5_validation_ci_status"] = args.ci_status
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Phase 5 registry validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for error in v.errors[:100]:
        print("ERROR: " + error)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
