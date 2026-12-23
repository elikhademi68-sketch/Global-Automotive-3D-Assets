#!/usr/bin/env python3
"""Validate the Phase 3 global automotive completion registry and deliverables.

Offline against committed manifests/reports and the Phase 3 stage files.
It never downloads a model. The only optional filesystem check is the staging
GLB existence/SHA check when --staging-dir is given.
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
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
DEFAULT_TAG = "global-vehicle-glb-v3"
ALLOWED_LICENCES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0",
                    "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN"}
COMMERCIAL = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "MIT", "Apache-2.0", "MPL-2.0"}
NON_COMMERCIAL = {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}
CLASSIFICATIONS = {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
                   "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE"}
PHASE3_ORIGIN = "global_completion_phase3"
REPORT_FILES = [
    "GLOBAL_AUTOMOTIVE_FINAL_COMPLETION_REPORT.md",
    "REAL_VEHICLE_COVERAGE_REPORT.md",
    "MISSING_VEHICLE_GENERATIONS_REPORT.md",
    "SOURCE_DISCOVERY_REPORT.md",
    "ACQUISITION_REPORT.md",
    "GLB_QUALITY_REPORT.md",
    "LICENCE_CLASSIFICATION_REPORT.md",
    "X_RAY_READINESS_REPORT.md",
    "VIEWER_GARAGE_VALIDATION_REPORT.md",
    "BLOCKED_ASSETS_REPORT.md",
]
REQUIRED = [
    "MANIFESTS/global_vehicle_manifest.json",
    "MANIFESTS/global_vehicle_index.json",
    "MANIFESTS/global_vehicle_catalog.json",
    "MANIFESTS/global_vehicle_missing.json",
    "MANIFESTS/global_asset_sources.json",
    "MANIFESTS/global_license_registry.json",
    "MANIFESTS/global_phase0_reconciliation.json",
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
    "REPORTS/global_vehicle_phase3_report.json",
    "REPORTS/global_phase3_release_asset_manifest.json",
    "REPORTS/global_phase3_release_upload_files.json",
    "REPORTS/global_phase3_release_checksums.json",
    "REPORTS/global_phase3_run.json",
    "REPORTS/global_vehicle_phase2_report.json",
    "REPORTS/global_release_asset_manifest_v1.json",
    "REPORTS/global_release_asset_manifest_v2.json",
    "REPORTS/global_release_upload_files.json",
]
REQUIRED += [f"REPORTS/{name}" for name in REPORT_FILES]
REPORT_TOKENS = {
    "GLOBAL_AUTOMOTIVE_FINAL_COMPLETION_REPORT.md": [
        "Total catalog vehicles", "Real vehicles with GLBs", "Complete exterior models", "Partial models",
        "Generic assets", "Concept assets", "Missing vehicles", "Missing generations",
        "Downloaded and validated GLB", "Commercially permitted", "Unknown-licence", "X-Ray Ready",
        "release URL", "Commit SHA", "CI", "remaining limitations", "reconciliation",
    ],
    "REAL_VEHICLE_COVERAGE_REPORT.md": [
        "Total catalog vehicles", "Real vehicles with GLBs", "Complete exterior models", "Partial models",
        "Generic assets", "Concept assets", "Missing vehicles", "Missing generations",
        "Coverage matrix", "Commercially permitted", "Unknown-licence", "Actual X-Ray Ready vehicles",
    ],
    "MISSING_VEHICLE_GENERATIONS_REPORT.md": [
        "Missing Vehicle Generations", "Missing generations", "Catalog entries without generation metadata",
        "generation coverage", "Missing catalog vehicles by manufacturer",
    ],
    "SOURCE_DISCOVERY_REPORT.md": [
        "Raw candidates discovered", "GitHub repository queries", "Curated verified candidates",
        "Blocked source rows", "UNKNOWN_OR_UNVERIFIED",
    ],
    "ACQUISITION_REPORT.md": [
        "Downloaded and validated GLB count", "Phase 3 new GLBs acquired", "Failed downloads",
        "Rejected", "Duplicates", "No simulated download",
    ],
    "GLB_QUALITY_REPORT.md": [
        "Quality classes", "A — Engineering-grade", "B — Manufacturer-grade detailed",
        "C — Complete visual exterior", "D — Generic/approximate", "Strict Complete exterior checks",
        "Mechanical completeness",
    ],
    "LICENCE_CLASSIFICATION_REPORT.md": [
        "Commercially permitted", "Non-commercial only", "Unknown/unverified",
        "never assumed commercial", "UNKNOWN_OR_UNVERIFIED",
    ],
    "X_RAY_READINESS_REPORT.md": [
        "Actual X-Ray Ready vehicles", "X-Ray Ready", "Readiness scale",
        "1 — complete exterior only", "5 — separated assembly threshold", "x_ray_ready: false",
    ],
    "VIEWER_GARAGE_VALIDATION_REPORT.md": [
        "Index integration", "Viewer filters and loading", "Garage filters and loading",
        "vQualityClass", "vXray", "gQualityClass", "gXray", "lazy", "Show more",
    ],
    "BLOCKED_ASSETS_REPORT.md": [
        "Blocked Assets Report", "blocked", "not missing coverage", "ArnayG/redline",
        "Sketchfab", "Poly Pizza", "FBX", "tevy",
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
        recon = load(MANIFESTS / "global_phase0_reconciliation.json")
        checkpoint = load(MANIFESTS / "global_phase3_checkpoint.json")
        snapshot = load(MANIFESTS / "global_phase3_previous_manifest.json")
        discovery = load(MANIFESTS / "global_phase3_discovery.json")
        phase3 = load(REPORTS / "global_vehicle_phase3_report.json")
        release = load(REPORTS / "global_phase3_release_asset_manifest.json")
        uploads = load(REPORTS / "global_phase3_release_upload_files.json")
        checksums = load(REPORTS / "global_phase3_release_checksums.json")
    except Exception as exc:  # noqa: BLE001
        v.require(False, "phase3_json_parse", str(exc))
        return v, None
    records = [r for r in manifest.get("vehicles") or [] if isinstance(r, dict)]
    counts = manifest.get("counts") or {}
    phase3_records = [r for r in records if r.get("asset_origin") == PHASE3_ORIGIN]
    phase3_real = [r for r in phase3_records if r.get("real_production_vehicle") is True]
    phase3_complete = [r for r in phase3_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    phase3_partial = [r for r in phase3_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    phase3_generic = [r for r in phase3_records if r.get("global_classification") == "GENERIC_VEHICLE"]
    phase3_concept = [r for r in phase3_records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    real = [r for r in records if r.get("real_production_vehicle") is True]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    missing = [e for e in missing_doc.get("vehicles") or [] if isinstance(e, dict)]
    catalog = [e for e in catalog_doc.get("vehicles") or [] if isinstance(e, dict)]
    # Previous snapshot is preserved unchanged and not lost.
    snap_records = [r for r in snapshot.get("vehicles") or [] if isinstance(r, dict)] if isinstance(snapshot, dict) else []
    v.require(len(snap_records) >= 427, "phase3_snapshot_present", str(len(snap_records)))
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
                    "licence_evidence", "x_ray_ready"):
            v.require(new.get(key) == old.get(key), f"snapshot_field_preserved:{label}:{key}",
                      f"{new.get(key)} != {old.get(key)}")
        v.require(new.get("availability_groups") == old.get("availability_groups"), f"snapshot_groups_preserved:{label}")
        v.require(new.get("classifications") == old.get("classifications"), f"snapshot_classifications_preserved:{label}")
    # Phase 3 records must actually exist, be valid and be consistent.
    v.require(len(phase3_records) > 0, "phase3_has_new_records")
    v.require(len(phase3_real) > 0, "phase3_has_new_real_vehicles")
    seen_sha: set[str] = set()
    for r in records:
        sha = str(r.get("sha256") or "")
        v.require(len(sha) == 64 and sha not in seen_sha, f"sha_unique:{r.get('vehicle_id')}", sha)
        seen_sha.add(sha)
        v.require(r.get("x_ray_ready") is False, f"x_ray_ready_false:{r.get('vehicle_id')}", str(r.get("x_ray_ready")))
        v.require(str(r.get("global_classification") or "") in CLASSIFICATIONS, f"classification_known:{r.get('vehicle_id')}")
        v.require(str(r.get("global_classification")) in (r.get("classifications") or []), f"classification_in_list:{r.get('vehicle_id')}")
        v.require(str(r.get("licence") or "") in ALLOWED_LICENCES, f"licence_known:{r.get('vehicle_id')}", str(r.get("licence")))
        v.require(str(r.get("license_group") or "") in STRICT_GROUPS, f"license_group_known:{r.get('vehicle_id')}")
        if r.get("licence") == "UNKNOWN":
            v.require(r.get("license_group") == "UNKNOWN_OR_UNVERIFIED", f"unknown_license_group:{r.get('vehicle_id')}")
            v.require(r.get("commercial_use_allowed") is None and r.get("redistribution_allowed") is None,
                      f"unknown_license_null_flags:{r.get('vehicle_id')}")
            v.require("unknown_or_unverified" in (r.get("availability_groups") or []), f"unknown_license_group_flag:{r.get('vehicle_id')}")
        url = str(r.get("asset_url") or "")
        v.require(url.startswith(RELEASE_PREFIX), f"asset_url_prefix:{r.get('vehicle_id')}", url)
        tag = str(r.get("release_tag") or "")
        v.require(bool(tag) and url.startswith(RELEASE_PREFIX + tag + "/"), f"release_tag_url:{r.get('vehicle_id')}")
        v.require(str(r.get("filename") or "").endswith(".glb"), f"glb_filename:{r.get('vehicle_id')}")
    for r in phase3_records:
        label = str(r.get("vehicle_id"))
        for key in ("vehicle_id", "asset_id", "source_id", "source_candidate_id", "source_repo",
                    "brand", "model", "filename", "classification", "global_classification",
                    "licence", "licence_evidence", "source_url", "download_url", "sha256",
                    "size_bytes", "asset_url", "release_tag", "availability_groups",
                    "classifications", "x_ray_ready", "license_group", "authenticity_evidence",
                    "quality_class", "quality_grade", "strict_complete_checks",
                    "mechanical_completeness", "x_ray_score", "x_ray_stage", "licence_class",
                    "exterior_completeness", "release_asset_name"):
            v.require(r.get(key) is not None and str(r.get(key)) != "", f"phase3_field:{label}:{key}")
        v.require(r.get("release_tag") == release_tag, f"phase3_release_tag:{label}", str(r.get("release_tag")))
        v.require(str(r.get("asset_url") or "").startswith(RELEASE_PREFIX + release_tag + "/"),
                  f"phase3_asset_url:{label}")
        is_real = r.get("real_production_vehicle") is True
        checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
        strict = all_true(checks)
        cls = str(r.get("global_classification") or "")
        qclass = str(r.get("quality_class") or "")
        v.require(qclass in {"A", "B", "C", "D"}, f"phase3_quality_class:{label}", qclass)
        v.require(checks.get("glb_container_valid") is True and checks.get("geometry_valid") is True,
                  f"phase3_geometry_valid:{label}")
        v.require(int(r.get("size_bytes") or 0) > 0, f"phase3_size_positive:{label}")
        v.require(int(r.get("triangle_count") or 0) > 0 and int(r.get("mesh_count") or 0) > 0,
                  f"phase3_glb_geometry_counts:{label}")
        v.require(r.get("x_ray_ready") is False, f"phase3_x_ray_false:{label}")
        try:
            score = int(r.get("x_ray_score"))
        except (TypeError, ValueError):
            score = -1
        v.require(0 <= score <= 5, f"phase3_x_ray_score_range:{label}", str(r.get("x_ray_score")))
        v.require(isinstance(r.get("mechanical_completeness"), dict), f"phase3_mechanical_dict:{label}")
        if is_real:
            expected_cls = "COMPLETE_REAL_VEHICLE" if strict else "PARTIAL_REAL_VEHICLE"
            v.require(cls == expected_cls, f"phase3_real_classification:{label}", f"{cls} != {expected_cls}")
            v.require((qclass in {"A", "B", "C"}) == strict, f"phase3_quality_class_threshold:{label}",
                      f"{qclass} strict={strict}")
            v.require(r.get("exterior_completeness") == ("complete_exterior" if strict else "partial_exterior"),
                      f"phase3_exterior_state:{label}")
            v.require(str(r.get("authenticity_evidence") or "").strip() != "", f"phase3_real_evidence:{label}")
            if strict:
                v.require(qclass in {"A", "B", "C"}, f"phase3_complete_quality_class:{label}")
        else:
            v.require(cls in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"}, f"phase3_nonreal_classification:{label}", cls)
            v.require(qclass == "D", f"phase3_nonreal_quality_class:{label}", qclass)
            v.require(r.get("exterior_completeness") == "not_applicable_generic_or_concept",
                      f"phase3_nonreal_exterior_state:{label}")
        licence = str(r.get("licence") or "")
        group = str(r.get("license_group") or "")
        if licence == "UNKNOWN":
            v.require(group == "UNKNOWN_OR_UNVERIFIED", f"phase3_unknown_group:{label}")
            v.require(r.get("commercial_use_allowed") is None and r.get("redistribution_allowed") is None,
                      f"phase3_unknown_flags:{label}")
        else:
            v.require(group == ("NON_COMMERCIAL_ONLY" if licence in NON_COMMERCIAL else "COMMERCIAL_ALLOWED"),
                      f"phase3_license_group_consistent:{label}", f"{licence} -> {group}")
            v.require(r.get("redistribution_allowed") is True, f"phase3_redistribution:{label}")
            v.require(r.get("commercial_use_allowed") is (licence in COMMERCIAL), f"phase3_commercial_flag:{label}")
    # Counts consistency (manifest and Phase 3 report JSON).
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
    v.require(sum((manifest.get("by_license_group") or {}).values()) == len(records), "manifest_by_license_group_sum")
    v.require(set((manifest.get("by_license_group") or {}).keys()) <= STRICT_GROUPS, "manifest_by_license_group_known")
    v.require(len(catalog) > len(records), "catalog_larger_than_records")
    v.require(len(missing) > 0, "missing_models_recorded")
    acquired_pairs = {(norm(r.get("brand")), norm(r.get("model"))) for r in real}
    missing_pairs = {(norm(m.get("brand")), norm(m.get("model"))) for m in missing}
    v.require(acquired_pairs.isdisjoint(missing_pairs), "acquired_not_listed_missing")
    stats = phase3.get("counts") if isinstance(phase3, dict) and isinstance(phase3.get("counts"), dict) else {}
    v.require(isinstance(phase3, dict), "phase3_report_present")
    # The Phase 3 report JSON is frozen Phase 3 evidence. A later phase (for example Phase 4)
    # only appends records, so the report figures are compared with the Phase 3-era records
    # (every record that is not a later-phase addition); coverage may only have grown since.
    phase3_scope = [r for r in records
                    if r.get("asset_origin") not in {"global_completion_phase4", "global_completion_phase5"}]
    scope_real = [r for r in phase3_scope if r.get("real_production_vehicle") is True]
    scope_complete = [r for r in scope_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    scope_partial = [r for r in scope_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    scope_generic = [r for r in phase3_scope if r.get("global_classification") == "GENERIC_VEHICLE"]
    scope_concept = [r for r in phase3_scope if r.get("global_classification") == "CONCEPT_VEHICLE"]
    v.require(int(stats.get("total_records") or 0) == len(phase3_scope), "phase3_report_total_records")
    v.require(int(stats.get("real_vehicles_with_glb") or 0) == len(scope_real), "phase3_report_real_with_glb")
    v.require(int(stats.get("complete_exterior_models") or 0) == len(scope_complete), "phase3_report_complete_exterior")
    v.require(int(stats.get("partial_models") or 0) == len(scope_partial), "phase3_report_partial")
    v.require(int(stats.get("generic_assets") or 0) == len(scope_generic), "phase3_report_generic")
    v.require(int(stats.get("concept_assets") or 0) == len(scope_concept), "phase3_report_concept")
    v.require(int(stats.get("missing_vehicles") or 0) >= len(missing), "phase3_report_missing",
              f"{stats.get('missing_vehicles')} < {len(missing)}")
    v.require(int(stats.get("missing_vehicles") or 0) <= int(stats.get("total_catalog_vehicles") or 0),
              "phase3_report_missing_within_catalog")
    v.require(int(stats.get("total_catalog_vehicles") or 0) == len(catalog), "phase3_report_catalog")
    v.require(int(stats.get("downloaded_and_validated_glb_count") or 0) == len(phase3_scope),
              "phase3_report_downloaded_validated")
    v.require(int(stats.get("x_ray_ready_actual") or 0) == sum(1 for r in phase3_scope if r.get("x_ray_ready") is True),
              "phase3_report_x_ray_actual")
    v.require(int(stats.get("phase3_new_records") or 0) == len(phase3_records), "phase3_report_new_records")
    v.require(int(stats.get("phase3_new_real_vehicles") or 0) == len(phase3_real), "phase3_report_new_real")
    v.require(int(stats.get("phase3_new_complete_exterior_models") or 0) == len(phase3_complete),
              "phase3_report_new_complete")
    v.require(int(stats.get("phase3_new_partial_models") or 0) == len(phase3_partial), "phase3_report_new_partial")
    v.require(int(stats.get("phase3_new_generic_assets") or 0) == len(phase3_generic), "phase3_report_new_generic")
    v.require(int(stats.get("phase3_new_concept_assets") or 0) == len(phase3_concept), "phase3_report_new_concept")
    v.require(int(stats.get("commercially_permitted_assets") or 0) == sum(
        1 for r in phase3_scope if r.get("license_group") == "COMMERCIAL_ALLOWED"), "phase3_report_commercial")
    v.require(int(stats.get("unknown_licence_assets") or 0) == sum(
        1 for r in phase3_scope if r.get("license_group") == "UNKNOWN_OR_UNVERIFIED"), "phase3_report_unknown_licence")
    v.require(int(stats.get("phase3_new_glb_bytes") or 0) == sum(int(r.get("size_bytes") or 0) for r in phase3_records),
              "phase3_report_new_bytes")
    v.require(int(stats.get("missing_generations_count") or 0) == len(
        ((phase3.get("generation_report") or {}).get("potential_generation_or_facelift_gaps") or [])),
        "phase3_report_missing_generations")
    # Index integration.
    idx_entries = [e for e in index.get("vehicles") or [] if isinstance(e, dict)]
    v.require(len(idx_entries) == len(records), "index_count_matches_manifest")
    idx_by_id = {str(e.get("vehicle_id")): e for e in idx_entries}
    for r in phase3_records:
        label = str(r.get("vehicle_id"))
        entry = idx_by_id.get(label)
        v.require(entry is not None, f"index_entry:{label}")
        if not entry:
            continue
        glb = entry.get("glb") if isinstance(entry.get("glb"), dict) else {}
        v.require(entry.get("quality_class") == r.get("quality_class"), f"index_quality_class:{label}")
        v.require(int(entry.get("x_ray_score") if entry.get("x_ray_score") is not None else -1) == int(r.get("x_ray_score") or 0),
                  f"index_x_ray_score:{label}")
        v.require(entry.get("x_ray_ready") is False and glb.get("x_ray_ready") is False, f"index_x_ray_false:{label}")
        v.require(glb.get("asset_url") == r.get("asset_url"), f"index_asset_url:{label}")
        v.require(entry.get("license_group") == r.get("license_group"), f"index_license_group:{label}")
        v.require(entry.get("global_classification") == r.get("global_classification"), f"index_classification:{label}")
        v.require(entry.get("polygon_count") == r.get("triangle_count"), f"index_polygon_count:{label}")
        v.require("vQualityClass" in (ROOT / "viewer" / "index.html").read_text(encoding="utf-8"), "viewer_quality_class_filter")
    viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
    garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
    for token in ("vQualityClass", "vXray", "vQuality", "vLicenseGroup", "vGeneration", "vModel", "vehicleSearch"):
        v.require(token in viewer, f"viewer_token:{token}")
    for token in ("gQualityClass", "gXray", "gQuality", "gLicenseGroup", "gBrand", "vehicleSearch"):
        v.require(token in garage, f"garage_token:{token}")
    # Discovery / source health / blocked evidence.
    disc_meta = discovery.get("meta") if isinstance(discovery, dict) and isinstance(discovery.get("meta"), dict) else {}
    queries = disc_meta.get("github_search_queries") or disc_meta.get("queries") or []
    v.require(isinstance(queries, list) and len(queries) >= 1, "discovery_queries_logged", str(len(queries)))
    v.require(len(discovery.get("candidates") or []) >= 1, "discovery_candidates_recorded")
    health_entries = [s for s in manifest.get("source_health") or [] if isinstance(s, dict)]
    v.require(len(health_entries) >= 8, "source_health_entries_present", str(len(health_entries)))
    v.require(sum(1 for s in health_entries if str(s.get("health_status") or "").startswith("blocked")) >= 5,
              "blocked_sources_recorded")
    for s in health_entries:
        v.require(s.get("treated_as_missing") is False, f"source_not_missing:{s.get('source_id')}")
        v.require(bool(s.get("health_status")), f"source_health_status:{s.get('source_id')}")
        v.require("rate_limit_policy" in s, f"source_rate_limit_policy:{s.get('source_id')}")
    v.require(isinstance(sources_doc.get("source_discovery"), dict), "sources_discovery_json")
    v.require(len(sources_doc.get("source_discovery", {}).get("github_search_queries") or []) >= 1,
              "sources_json_search_queries")
    v.require(isinstance(recon, dict) and recon.get("authoritative_manifest") ==
              "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json", "reconciliation_authoritative_source")
    v.require(isinstance(recon.get("findings"), list) and len(recon.get("findings") or []) >= 3,
              "reconciliation_findings_published")
    v.require(checkpoint.get("release_tag") == release_tag, "checkpoint_release_tag")
    v.require(isinstance(checkpoint.get("stages"), dict) and len(checkpoint.get("stages") or {}) >= 10,
              "checkpoint_stages_recorded")
    # Release manifest, uploads, checksums.
    v.require(release.get("release_tag") == release_tag, "release_manifest_tag")
    rel_assets = [a for a in release.get("assets") or [] if isinstance(a, dict)]
    v.require(len(rel_assets) == len(phase3_records), "release_manifest_count",
              f"{len(rel_assets)} != {len(phase3_records)}")
    rel_names = {str(a.get("asset_name")) for a in rel_assets}
    for r in phase3_records:
        name = str(r.get("release_asset_name") or r.get("filename"))
        v.require(name in rel_names, f"release_asset_listed:{name}")
    v.require(checksums.get("release_tag") == release_tag, "release_checksums_tag")
    checksum_map = checksums.get("checksums") if isinstance(checksums.get("checksums"), dict) else {}
    for r in phase3_records:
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
    # CI evidence gating.
    if ci_status == "passed" or phase3.get("ci_status") == "passed":
        v.require(phase3.get("ci_status") == "passed", "phase3_report_ci_passed")
        v.require(phase3.get("phase_complete") is True, "phase3_report_phase_complete")
        v.require(bool(str(phase3.get("ci_run_url") or "").strip()), "phase3_report_ci_run_url")
        v.require(bool(str(phase3.get("commit_sha") or "").strip()), "phase3_report_commit_sha")
        v.require(phase3.get("coverage_complete") is False, "phase3_report_coverage_not_overclaimed")
        final_text = (REPORTS / "GLOBAL_AUTOMOTIVE_FINAL_COMPLETION_REPORT.md").read_text(encoding="utf-8")
        v.require("CI: `passed`" in final_text, "final_report_ci_passed_evidence")
        v.require("NOT complete" in final_text or "not complete" in final_text.lower(),
                  "final_report_does_not_overclaim_completion")
    # Reports content.
    for name, tokens in REPORT_TOKENS.items():
        path = REPORTS / name
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        v.require(len(text) > 500, f"report_nonempty:{name}", str(len(text)))
        for token in tokens:
            v.require(token.lower() in text.lower(), f"report_token:{name}:{token}")
    deliverables = phase3.get("deliverables") if isinstance(phase3, dict) and isinstance(phase3.get("deliverables"), dict) else {}
    v.require(set(deliverables.keys()) == set(REPORT_FILES), "exact_10_report_deliverables",
              f"{sorted(deliverables.keys())}")
    return v, phase3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", default=DEFAULT_TAG)
    parser.add_argument("--staging-dir", default=None)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--ci-status", default=None)
    args = parser.parse_args()
    staging = Path(args.staging_dir).resolve() if args.staging_dir else None
    v, phase3 = validate(args.release_tag, staging, args.ci_status)
    passed = not v.errors
    payload = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_global_phase3_registry.py",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok),
        "checks_total": len(v.checks),
        "errors": v.errors,
        "release_tag": args.release_tag,
    }
    if args.write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "global_phase3_validation_report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        manifest_path = MANIFESTS / "global_vehicle_manifest.json"
        if manifest_path.is_file():
            manifest = load(manifest_path)
            manifest["phase3_validation_status"] = payload["status"]
            manifest["phase3_validation_checks"] = {"passed": payload["checks_passed"],
                                                     "total": payload["checks_total"]}
            if args.ci_status:
                manifest["phase3_validation_ci_status"] = args.ci_status
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Phase 3 registry validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for error in v.errors[:80]:
        print("ERROR: " + error)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
