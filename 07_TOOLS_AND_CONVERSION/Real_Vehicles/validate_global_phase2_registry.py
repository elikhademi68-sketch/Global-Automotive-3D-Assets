#!/usr/bin/env python3
"""Validate the Phase 2 global vehicle registry, strict licences and reports.

Runs offline against committed manifests/reports (never downloads a model).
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
DEFAULT_TAG = "global-vehicle-glb-v2"
ALLOWED_LICENCES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0",
                    "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN"}
COMMERCIAL = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "MIT", "Apache-2.0", "MPL-2.0"}
NON_COMMERCIAL = {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}
CLASSIFICATIONS = {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
                   "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE"}
REQUIRED_FILES = [
    "MANIFESTS/global_vehicle_manifest.json",
    "MANIFESTS/global_vehicle_index.json",
    "MANIFESTS/global_vehicle_catalog.json",
    "MANIFESTS/global_vehicle_missing.json",
    "MANIFESTS/global_asset_sources.json",
    "MANIFESTS/global_license_registry.json",
    "MANIFESTS/global_phase2_checkpoint.json",
    "MANIFESTS/global_phase2_discovery.json",
    "MANIFESTS/global_phase2_candidates.json",
    "MANIFESTS/global_phase2_licensed.json",
    "MANIFESTS/global_phase2_downloaded.json",
    "MANIFESTS/global_phase2_acquired.json",
    "MANIFESTS/global_phase2_validated.json",
    "MANIFESTS/global_phase2_classified.json",
    "MANIFESTS/global_phase2_duplicates.json",
    "MANIFESTS/global_phase2_previous_manifest.json",
    "REPORTS/GLOBAL_VEHICLE_DISCOVERY_REPORT.md",
    "REPORTS/GLOBAL_VEHICLE_ACQUISITION_REPORT.md",
    "REPORTS/GLOBAL_VEHICLE_COVERAGE_REPORT.md",
    "REPORTS/GLOBAL_VEHICLE_MISSING_MODELS.md",
    "REPORTS/GLOBAL_GLB_QUALITY_REPORT.md",
    "REPORTS/GLOBAL_LICENSE_REPORT.md",
    "REPORTS/GLOBAL_DUPLICATE_REPORT.md",
    "REPORTS/GLOBAL_SOURCE_HEALTH_REPORT.md",
    "REPORTS/GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md",
    "REPORTS/global_vehicle_discovery_report.json",
    "REPORTS/global_duplicate_report.json",
    "REPORTS/global_source_health_report.json",
    "REPORTS/global_vehicle_phase2_report.json",
    "REPORTS/global_release_asset_manifest.json",
    "REPORTS/global_release_asset_manifest_v1.json",
    "REPORTS/global_release_asset_manifest_v2.json",
    "REPORTS/global_release_upload_files.json",
    "REPORTS/global_release_checksums.json",
    "REPORTS/global_vehicle_manifest.json",
    "REPORTS/global_vehicle_index.json",
    "REPORTS/global_coverage_report.json",
    "REPORTS/global_license_report.json",
    "REPORTS/global_quality_report.json",
    "REPORTS/global_acquisition_report.json",
]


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


def validate(release_tag: str, staging_dir: Path | None) -> tuple[V, dict[str, Any] | None, dict[str, Any] | None]:
    v = V()
    for rel in REQUIRED_FILES:
        v.require((GLOBAL / rel).is_file(), f"deliverable:{rel}")
    try:
        manifest = load(MANIFESTS / "global_vehicle_manifest.json")
        snapshot = load(MANIFESTS / "global_phase2_previous_manifest.json")
        index = load(MANIFESTS / "global_vehicle_index.json")
        phase2 = load(REPORTS / "global_vehicle_phase2_report.json")
        release_v2 = load(REPORTS / "global_release_asset_manifest_v2.json")
        release_v1 = load(REPORTS / "global_release_asset_manifest_v1.json")
        release_uploads = load(REPORTS / "global_release_upload_files.json")
        health = load(REPORTS / "global_source_health_report.json")
        discovery = load(REPORTS / "global_vehicle_discovery_report.json")
        duplicate_report = load(REPORTS / "global_duplicate_report.json")
        license_registry = load(MANIFESTS / "global_license_registry.json")
        catalog_meta = (manifest.get("catalog") or {})
    except Exception as exc:  # noqa: BLE001
        v.require(False, "phase2_manifest_parse", str(exc))
        return v, None, None
    records = [r for r in manifest.get("vehicles", []) if isinstance(r, dict)]
    previous = [r for r in snapshot.get("vehicles", []) if isinstance(r, dict)]
    by_id = {str(r.get("vehicle_id")): r for r in records}
    counts = manifest.get("counts", {})
    phase2_records = [r for r in records if r.get("asset_origin") == "global_expansion_phase2"]
    new_real = [r for r in phase2_records if r.get("real_production_vehicle") is True]
    new_complete = [r for r in new_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    v.require(len(records) >= len(previous), "previous_record_count_not_lost",
              f"{len(records)} < {len(previous)}")
    v.require(len(previous) >= 342, "previous_342_baseline_present", str(len(previous)))
    # Every previous record and its file facts must be preserved.
    for old in previous:
        label = str(old.get("vehicle_id"))
        new = by_id.get(label)
        v.require(new is not None, f"previous_vehicle_preserved:{label}")
        if not new:
            continue
        for key in ("asset_id", "sha256", "size_bytes", "licence", "asset_url", "source_id",
                    "source_candidate_id", "release_tag", "filename", "classification",
                    "global_classification", "real_production_vehicle", "authenticity_evidence"):
            v.require(new.get(key) == old.get(key), f"previous_field_preserved:{label}:{key}",
                      f"{new.get(key)} != {old.get(key)}")
        v.require(new.get("availability_groups") == old.get("availability_groups"),
                  f"previous_groups_preserved:{label}")
        v.require(new.get("classifications") == old.get("classifications"),
                  f"previous_classifications_preserved:{label}")
        v.require(new.get("x_ray_ready") is False, f"previous_x_ray_false:{label}")
    prev_v1 = [r for r in previous if r.get("release_tag") == "global-vehicle-glb-v1"]
    v1_assets = {a.get("asset_name") for a in release_v1.get("assets", [])}
    v.require(len(v1_assets) == len(prev_v1), "v1_release_manifest_count", f"{len(v1_assets)} != {len(prev_v1)}")
    for r in prev_v1:
        name = str(r.get("release_asset_name") or r.get("filename"))
        v.require(name in v1_assets, f"v1_release_asset_preserved:{name}")
        v.require(str(r.get("asset_url")).startswith(RELEASE_PREFIX + "global-vehicle-glb-v1/"),
                  f"v1_release_url_unchanged:{name}")
    # Real Phase 2 expansion evidence.
    v.require(len(phase2_records) > 0, "phase2_has_new_records")
    v.require(len(new_real) > 0, "phase2_has_new_real_vehicles")
    v.require(len(new_complete) > 0, "phase2_has_new_complete_real_vehicles")
    v.require(int(counts.get("phase2_new_real_vehicle_models") or 0) == len(new_real), "phase2_new_real_count")
    v.require(int(counts.get("phase2_new_complete_real_vehicle_models") or 0) == len(new_complete), "phase2_new_complete_count")
    v.require(int(counts.get("phase2_new_records") or 0) == len(phase2_records), "phase2_new_records_count")
    v.require(int(counts.get("total_records") or 0) == len(records), "count_total_records")
    v.require(int(counts.get("valid_glb_files") or 0) == len(records), "count_valid_glb_files")
    v.require(int(counts.get("verified_glb_bytes") or 0) == sum(int(r.get("size_bytes") or 0) for r in records), "count_verified_bytes")
    v.require(int(counts.get("preserved_existing_records") or 0) >= 175, "preserved_175_count")
    v.require(int(counts.get("failed_downloads") or 0) == sum(1 for r in manifest.get("rejected", []) if r.get("download_status") == "download_failed"), "failed_download_count")
    v.require(int(counts.get("phase2_duplicates") or 0) == len(manifest.get("duplicates", [])), "duplicate_count")
    v.require(int(counts.get("phase2_rejected") or 0) == len(manifest.get("rejected", [])), "rejected_count")
    v.require(int(counts.get("missing_vehicles") or 0) > 0, "missing_models_nonempty")
    v.require(sum(manifest.get("by_brand", {}).values()) == int(counts.get("total_real_vehicle_models") or 0), "by_brand_sum")
    v.require(sum(manifest.get("by_license", {}).values()) == len(records), "by_license_sum")
    v.require(sum(manifest.get("by_license_group", {}).values()) == len(records), "by_license_group_sum")
    v.require(set(manifest.get("by_license_group", {}).keys()) <= STRICT_GROUPS, "by_license_group_known")
    # Record-level strict checks.
    seen_sha: set[str] = set()
    for r in records:
        label = str(r.get("vehicle_id"))
        for key in ("vehicle_id", "asset_id", "source_id", "source_candidate_id", "brand", "model",
                    "filename", "classification", "global_classification", "licence", "licence_evidence",
                    "source_url", "download_url", "sha256", "size_bytes", "asset_url", "release_tag",
                    "availability_groups", "classifications", "x_ray_ready", "license_group"):
            v.require(r.get(key) is not None and str(r.get(key)) != "", f"field:{label}:{key}")
        sha = str(r.get("sha256") or "")
        v.require(len(sha) == 64 and sha not in seen_sha, f"sha_unique:{label}", sha)
        seen_sha.add(sha)
        cls = str(r.get("global_classification") or "")
        v.require(cls in CLASSIFICATIONS, f"classification_known:{label}", cls)
        v.require(cls in (r.get("classifications") or []), f"classification_in_list:{label}", cls)
        licence = str(r.get("licence") or "")
        group = str(r.get("license_group") or "")
        v.require(licence in ALLOWED_LICENCES, f"licence_known:{label}", licence)
        v.require(group in STRICT_GROUPS, f"license_group_known:{label}", group)
        groups = r.get("availability_groups") or []
        if licence == "UNKNOWN":
            v.require(group == "UNKNOWN_OR_UNVERIFIED", f"unknown_group:{label}", group)
            v.require(r.get("commercial_use_allowed") is None, f"unknown_commercial:{label}", str(r.get("commercial_use_allowed")))
            v.require(r.get("redistribution_allowed") is None, f"unknown_redistribution:{label}", str(r.get("redistribution_allowed")))
            v.require("unknown_or_unverified" in groups, f"unknown_group_flag:{label}")
        else:
            v.require(group == ("NON_COMMERCIAL_ONLY" if licence in NON_COMMERCIAL else "COMMERCIAL_ALLOWED"),
                      f"license_group_consistent:{label}", f"{licence} -> {group}")
            v.require(r.get("redistribution_allowed") is True, f"redistribution:{label}")
            v.require(r.get("commercial_use_allowed") is (licence in COMMERCIAL), f"commercial_flag:{label}")
            if licence in COMMERCIAL:
                v.require("commercial_use_permitted" in groups, f"group_commercial:{label}")
            else:
                v.require("non_commercial_only" in groups, f"group_noncommercial:{label}")
        tag = str(r.get("release_tag") or "")
        v.require(str(r.get("asset_url") or "").startswith(RELEASE_PREFIX + tag + "/"),
                  f"release_tag_url:{label}", str(r.get("asset_url")))
        v.require(str(r.get("filename") or "").endswith(".glb"), f"glb_filename:{label}")
        v.require(str(r.get("source_url") or "").startswith("https://"), f"source_url:{label}")
        v.require(str(r.get("licence_evidence") or "").strip() != "", f"licence_evidence:{label}")
        v.require(r.get("x_ray_ready") is False, f"x_ray_false:{label}")
        real = r.get("real_production_vehicle")
        if real is True:
            v.require(cls in {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE"}, f"real_classification:{label}", cls)
            v.require(str(r.get("authenticity_evidence") or "").strip() != "", f"real_evidence:{label}")
        elif cls in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"}:
            v.require(real is False, f"not_real_flag:{label}", str(real))
    # Phase 2 record strict Complete validation and licence groups.
    for r in phase2_records:
        label = str(r.get("vehicle_id"))
        v.require(r.get("release_tag") == release_tag, f"phase2_release_tag:{label}", str(r.get("release_tag")))
        v.require(str(r.get("asset_url") or "").startswith(RELEASE_PREFIX + release_tag + "/"),
                  f"phase2_release_url:{label}")
        checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
        validation = r.get("complete_validation") if isinstance(r.get("complete_validation"), dict) else {}
        if r.get("real_production_vehicle") is True:
            all_true = bool(checks) and all(bool(v) for v in checks.values() if isinstance(v, bool))
            v.require(validation.get("applicable") is True, f"phase2_complete_applicable:{label}")
            v.require(validation.get("all_checks_passed") == all_true, f"phase2_complete_checks:{label}")
            expected = "COMPLETE_REAL_VEHICLE" if all_true else "PARTIAL_REAL_VEHICLE"
            v.require(r.get("global_classification") == expected, f"phase2_complete_classification:{label}",
                      f"{r.get('global_classification')} != {expected}")
            v.require(bool(checks.get("glb_container_valid")) and bool(checks.get("geometry_valid")),
                      f"phase2_geometry_check:{label}")
        else:
            v.require(r.get("global_classification") in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"},
                      f"phase2_nonreal_classification:{label}")
        v.require(str(r.get("quality_grade") or "") in {"excellent", "good", "fair", "low"},
                  f"phase2_quality_grade:{label}", str(r.get("quality_grade")))
        v.require("UNKNOWN" not in str(r.get("licence")) or r.get("license_group") == "UNKNOWN_OR_UNVERIFIED",
                  f"phase2_unknown_license_group:{label}")
        if r.get("licence") == "UNKNOWN":
            v.require(r.get("commercial_use_allowed") is None and r.get("redistribution_allowed") is None,
                      f"phase2_unknown_never_assumed_permitted:{label}")
    # Index shape.
    idx_vehicles = index.get("vehicles") if isinstance(index, dict) else None
    v.require(isinstance(idx_vehicles, list) and len(idx_vehicles) == len(records), "index_count")
    if isinstance(idx_vehicles, list):
        idx_by_id = {str(x.get("vehicle_id")): x for x in idx_vehicles if isinstance(x, dict)}
        for r in records:
            label = str(r.get("vehicle_id"))
            entry = idx_by_id.get(label)
            v.require(entry is not None, f"index_entry:{label}")
            if not entry:
                continue
            v.require(entry.get("license_group") == r.get("license_group"), f"index_license_group:{label}")
            v.require(entry.get("quality_grade") == r.get("quality_grade"), f"index_quality_grade:{label}")
            v.require(entry.get("availability_groups") == r.get("availability_groups"), f"index_groups:{label}")
            v.require(entry.get("global_classification") == r.get("global_classification"), f"index_class:{label}")
            glb = entry.get("glb") if isinstance(entry.get("glb"), dict) else {}
            v.require(glb.get("x_ray_ready") is False, f"index_x_ray_false:{label}")
            v.require(str(glb.get("asset_url") or "").startswith(RELEASE_PREFIX), f"index_asset_url:{label}")
            v.require(entry.get("polygon_count") == r.get("triangle_count"), f"index_polygon_count:{label}")
            v.require(entry.get("body_style") == r.get("body_style"), f"index_body_style:{label}")
    # Release manifests for the new version, preserving the old one.
    v2_assets = [a for a in release_v2.get("assets", []) if isinstance(a, dict)]
    v2_names = {str(a.get("asset_name")) for a in v2_assets}
    v.require(release_v2.get("release_tag") == release_tag, "v2_release_manifest_tag")
    v.require(len(v2_assets) == len(phase2_records), "v2_release_manifest_count",
              f"{len(v2_assets)} != {len(phase2_records)}")
    for r in phase2_records:
        name = str(r.get("release_asset_name") or r.get("filename"))
        v.require(name in v2_names, f"v2_release_asset:{name}")
        v.require(str(r.get("asset_url")).startswith(RELEASE_PREFIX + release_tag + "/"),
                  f"v2_release_url:{name}")
    upload_names = {str(u.get("asset_name")) for u in release_uploads.get("uploads", []) if isinstance(u, dict)}
    v.require(upload_names <= v2_names, "upload_names_subset_of_v2_release")
    for item in release_uploads.get("uploads", []):
        if not isinstance(item, dict):
            continue
        path = Path(str(item.get("path") or ""))
        if staging_dir is not None:
            v.require(path.is_file(), f"staging_file_exists:{item.get('asset_name')}", str(path))
            if path.is_file():
                v.require(sha_file(path) == str(item.get("sha256") or ""),
                          f"staging_file_sha:{item.get('asset_name')}")
        else:
            v.require(bool(item.get("asset_name")) and bool(item.get("sha256")),
                      f"upload_metadata:{item.get('asset_name')}")
    # Source health and discovery evidence.
    entries = health.get("entries") if isinstance(health, dict) else None
    v.require(isinstance(entries, list) and len(entries) >= 2, "source_health_entries")
    if isinstance(entries, list):
        for e in entries:
            if not isinstance(e, dict):
                continue
            v.require(e.get("treated_as_missing") is False, f"source_not_missing:{e.get('source_id')}")
            v.require(bool(e.get("health_status")), f"source_health_status:{e.get('source_id')}")
            v.require("rate_limit_policy" in e, f"source_rate_limit_policy:{e.get('source_id')}")
        nhtsa = next((e for e in entries if e.get("source_id") == "nhtsa_vpic"), None)
        v.require(nhtsa is not None, "nhtsa_source_health_present")
        if nhtsa and catalog_meta.get("nhtsa_errors"):
            v.require(bool(nhtsa.get("http_403_observed")) or bool(nhtsa.get("errors")),
                      "nhtsa_errors_not_treated_as_missing")
    v.require(isinstance(discovery, dict) and isinstance(discovery.get("discovery"), dict), "discovery_json_present")
    v.require(isinstance(duplicate_report, dict) and "duplicates" in duplicate_report, "duplicate_json_present")
    v.require(isinstance(license_registry, dict) and set(license_registry.get("by_license_group", {}).keys()) <= STRICT_GROUPS,
              "license_registry_strict_groups")
    # Reports must contain the required evidence tokens.
    texts = {}
    for name in ("GLOBAL_VEHICLE_DISCOVERY_REPORT.md", "GLOBAL_VEHICLE_ACQUISITION_REPORT.md",
                 "GLOBAL_VEHICLE_COVERAGE_REPORT.md", "GLOBAL_VEHICLE_MISSING_MODELS.md",
                 "GLOBAL_GLB_QUALITY_REPORT.md", "GLOBAL_LICENSE_REPORT.md",
                 "GLOBAL_DUPLICATE_REPORT.md", "GLOBAL_SOURCE_HEALTH_REPORT.md",
                 "GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md"):
        path = REPORTS / name
        texts[name] = path.read_text(encoding="utf-8") if path.is_file() else ""
        v.require(len(texts[name]) > 200, f"report_nonempty:{name}")
    final = texts["GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md"].lower()
    required_final = [
        "previous real vehicles", "new real vehicles", "previous complete real", "new complete real",
        "new glbs acquired", "new brands", "new generations", "commercial-allowed",
        "non-commercial", "unknown/unverified", "failed downloads", "rejected", "duplicates",
        "verified glb size", "release url", "commit sha", "ci run", "remaining gaps",
        "phase complete",
    ]
    for token in required_final:
        v.require(token in final, f"final_report_token:{token}")
    coverage = texts["GLOBAL_VEHICLE_COVERAGE_REPORT.md"]
    for token in ("Total real vehicle models", "Complete real vehicle models", "Partial real vehicle models",
                  "Generic models", "Concept/fictional models", "Unique manufacturers", "Unique generations",
                  "Unique model years", "Missing catalog vehicles", "Verified GLB bytes"):
        v.require(token in coverage, f"coverage_token:{token}")
    license_text = texts["GLOBAL_LICENSE_REPORT.md"]
    for token in ("COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED",
                  "commercial_use_permitted", "non_commercial_only", "attribution_required",
                  "share_alike_required", "never assumed permitted"):
        v.require(token in license_text, f"license_token:{token}")
    health_text = texts["GLOBAL_SOURCE_HEALTH_REPORT.md"]
    for token in ("HTTP 403", "never missing coverage", "UNKNOWN_OR_UNVERIFIED"):
        v.require(token in health_text, f"source_health_token:{token}")
    discovery_text = texts["GLOBAL_VEHICLE_DISCOVERY_REPORT.md"]
    for token in ("Raw candidates discovered", "source", "Coverage-driven queue", "ArnayG/redline", "tevy"):
        v.require(token.lower() in discovery_text.lower(), f"discovery_token:{token}")
    duplicate_text = texts["GLOBAL_DUPLICATE_REPORT.md"]
    for token in ("Duplicate records rejected", "SHA-256", "Filename alone"):
        v.require(token.lower() in duplicate_text.lower(), f"duplicate_token:{token}")
    # Phase 2 report JSON consistency.
    if isinstance(phase2, dict):
        v.require(phase2.get("release_tag") == release_tag, "phase2_report_release_tag")
        v.require(int((phase2.get("counts") or {}).get("phase2_new_real_vehicle_models") or 0) == len(new_real),
                  "phase2_report_real_count")
        v.require(isinstance(phase2.get("remaining_gaps"), list), "phase2_report_remaining_gaps")
        v.require(phase2.get("phase_complete") is bool(phase2.get("phase_complete")), "phase2_report_phase_complete_bool")
        if phase2.get("ci_status") == "passed":
            v.require(phase2.get("phase_complete") is True, "phase2_report_complete_after_ci_passed")
    else:
        v.require(False, "phase2_report_json")
    # Checkpoint stages should be completed after a full run (not when running a partial test).
    cp = load(MANIFESTS / "global_phase2_checkpoint.json")
    stages = cp.get("stages", {}) if isinstance(cp, dict) else {}
    v.require(isinstance(stages, dict) and bool(stages), "checkpoint_stages_present")
    return v, manifest, phase2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", default=DEFAULT_TAG)
    parser.add_argument("--staging-dir", default=None)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--ci-status", default=None)
    args = parser.parse_args()
    staging = Path(args.staging_dir).resolve() if args.staging_dir else None
    v, manifest, _phase2 = validate(args.release_tag, staging)
    passed = not v.errors
    payload = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_global_phase2_registry.py",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok),
        "checks_total": len(v.checks),
        "errors": v.errors,
        "release_tag": args.release_tag,
    }
    if args.write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "global_phase2_validation_report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if isinstance(manifest, dict) and (MANIFESTS / "global_vehicle_manifest.json").is_file():
            manifest["phase2_validation_status"] = payload["status"]
            manifest["phase2_validation_checks"] = {"passed": payload["checks_passed"],
                                                     "total": payload["checks_total"]}
            if args.ci_status:
                manifest["phase2_validation_ci_status"] = args.ci_status
            (MANIFESTS / "global_vehicle_manifest.json").write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Phase 2 registry validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for error in v.errors[:80]:
        print("ERROR: " + error)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
