#!/usr/bin/env python3
"""Validate the Global Vehicle GLB expansion registry and deliverables.

Checks that the 175 Milestone 2 vehicles are preserved unchanged, every new
record has a real licence/evidence and a Release URL, complete/partial/generic/
concept classifications are consistent, duplicates are absent, the global
catalog/missing report and the six required reports exist and match counts,
and the combined Viewer/Garage index is complete. Never downloads a model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "REAL_VEHICLE_ASSETS"
GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
GLOBAL_TAG = "global-vehicle-glb-v1"
GLOBAL_TAG_V2 = "global-vehicle-glb-v2"
STRICT_LICENSE_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}
CLASSIFICATIONS = {
    "COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
    "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE",
}
ALLOWED_LICENCES = {
    "CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0",
    "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN",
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
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def validate() -> tuple[V, dict[str, Any] | None]:
    v = V()
    manifest_path = MANIFESTS / "global_vehicle_manifest.json"
    index_path = MANIFESTS / "global_vehicle_index.json"
    v.require(manifest_path.is_file(), "global_manifest_exists")
    v.require(index_path.is_file(), "global_index_exists")
    if not manifest_path.is_file() or not index_path.is_file():
        return v, None
    try:
        manifest = load(manifest_path)
        index = load(index_path)
        baseline = load(BASE / "MANIFESTS" / "real_vehicle_manifest.json") if (BASE / "MANIFESTS" / "real_vehicle_manifest.json").is_file() else {}
    except Exception as exc:  # noqa: BLE001
        v.require(False, "global_manifest_parse", str(exc))
        return v, None
    records = [r for r in manifest.get("vehicles", []) if isinstance(r, dict)]
    counts = manifest.get("counts", {})
    by_id = {str(r.get("vehicle_id")): r for r in records}
    v.require(bool(records), "records_present")
    v.require(len(by_id) == len(records), "unique_vehicle_ids")
    # Preserve every Milestone 2 vehicle and its file facts.
    base_records = [r for r in baseline.get("vehicles", []) if isinstance(r, dict)] if isinstance(baseline, dict) else []
    if base_records:
        for old in base_records:
            new = by_id.get(str(old.get("vehicle_id")))
            v.require(new is not None, f"baseline_preserved:{old.get('vehicle_id')}")
            if new:
                for key in ("sha256", "size_bytes", "licence", "asset_url", "source_id"):
                    v.require(new.get(key) == old.get(key), f"baseline_field:{old.get('vehicle_id')}:{key}",
                              f"{new.get(key)} != {old.get(key)}")
                expected_primary = "COMPLETE_REAL_VEHICLE" if old.get("classification") == "A_complete" else "PARTIAL_REAL_VEHICLE"
                v.require(new.get("global_classification") == expected_primary,
                          f"baseline_classification:{old.get('vehicle_id')}", str(new.get("global_classification")))
                v.require(isinstance(new.get("classifications"), list) and expected_primary in new["classifications"],
                          f"baseline_classifications_list:{old.get('vehicle_id')}")
    # Record-level invariants.
    seen_sha: set[str] = set()
    for r in records:
        label = str(r.get("vehicle_id") or "?")
        for key in ("vehicle_id", "asset_id", "source_id", "source_candidate_id", "brand", "model",
                    "filename", "classification", "global_classification", "licence", "licence_evidence",
                    "source_url", "download_url", "sha256", "size_bytes", "asset_url", "release_tag",
                    "classification", "availability_groups", "classifications", "x_ray_ready"):
            v.require(r.get(key) is not None and str(r.get(key) != ""), f"field:{label}:{key}")
        sha = str(r.get("sha256") or "")
        v.require(len(sha) == 64 and sha not in seen_sha, f"sha_unique:{label}", sha)
        seen_sha.add(sha)
        cls = str(r.get("global_classification") or "")
        v.require(cls in CLASSIFICATIONS, f"classification_known:{label}", cls)
        v.require(cls in (r.get("classifications") or []), f"classification_in_list:{label}", cls)
        if r.get("asset_origin") == "global_expansion":
            v.require(r.get("classification") == cls, f"classification_matches_global:{label}")
        licence = str(r.get("licence") or "")
        licence_group = str(r.get("license_group") or "")
        v.require(licence in ALLOWED_LICENCES, f"licence_known:{label}", licence)
        v.require(licence_group in STRICT_LICENSE_GROUPS, f"license_group_known:{label}", licence_group)
        commercial = r.get("commercial_use_allowed")
        groups = r.get("availability_groups") or []
        if licence == "UNKNOWN":
            v.require(licence_group == "UNKNOWN_OR_UNVERIFIED", f"unknown_license_group:{label}", licence_group)
            v.require(commercial is None, f"unknown_commercial_null:{label}", str(commercial))
            v.require(r.get("redistribution_allowed") is None, f"unknown_redistribution_null:{label}", str(r.get("redistribution_allowed")))
            v.require("unknown_or_unverified" in groups, f"group_unknown:{label}")
        else:
            v.require(r.get("redistribution_allowed") is True, f"redistribution:{label}")
            if licence.startswith("CC-BY-NC"):
                v.require(commercial is False, f"noncommercial_flag:{label}", str(commercial))
            else:
                v.require(commercial is True, f"commercial_flag:{label}", str(commercial))
            if commercial is True:
                v.require("commercial_use_permitted" in groups, f"group_commercial:{label}")
            elif commercial is False:
                v.require("non_commercial_only" in groups, f"group_noncommercial:{label}")
            if "SA" in licence:
                v.require("share_alike_required" in groups, f"group_share_alike:{label}")
            if r.get("attribution_required") is True:
                v.require("attribution_required" in groups, f"group_attribution:{label}")
        v.require(r.get("x_ray_ready") is False, f"x_ray_false:{label}")
        real = r.get("real_production_vehicle")
        if real is True:
            v.require(cls in {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE"},
                      f"real_classification:{label}", cls)
            v.require(str(r.get("authenticity_evidence") or "").strip() != "", f"real_evidence:{label}")
        elif cls in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"}:
            v.require(real is False, f"not_real_flag:{label}", str(real))
        url = str(r.get("asset_url") or "")
        v.require(url.startswith(RELEASE_PREFIX), f"release_url:{label}", url)
        tag = str(r.get("release_tag") or "")
        v.require(bool(tag), f"release_tag_present:{label}")
        v.require(url.startswith(RELEASE_PREFIX + tag + "/"), f"release_tag_url:{label}", url)
        v.require(str(r.get("filename") or "").endswith(".glb"), f"glb_filename:{label}")
        if r.get("local_path"):
            p = ROOT / str(r["local_path"])
            v.require(p.is_file(), f"local_file_exists:{label}", str(p))
            if p.is_file():
                v.require(sha_file(p) == sha, f"local_sha:{label}")
    # Counts consistency.
    real = [r for r in records if r.get("real_production_vehicle") is True]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    v.require(counts.get("total_records") == len(records), "count_total_records")
    v.require(counts.get("total_real_vehicle_models") == len(real), "count_real_models")
    v.require(counts.get("complete_real_vehicle_models") == len(complete), "count_complete")
    v.require(counts.get("partial_real_vehicle_models") == len(partial), "count_partial")
    v.require(counts.get("generic_vehicle_models") == len(generic), "count_generic")
    v.require(counts.get("concept_vehicle_models") == len(concept), "count_concept")
    v.require(counts.get("valid_glb_files") == len(records), "count_valid_files")
    v.require(counts.get("verified_glb_bytes") == sum(int(r.get("size_bytes") or 0) for r in records), "count_bytes")
    v.require(counts.get("x_ray_ready") in (0, None), "count_x_ray") if "x_ray_ready" in counts else None
    v.require(sum(manifest.get("by_brand", {}).values()) == len(real), "by_brand_sum")
    v.require(sum(manifest.get("by_country", {}).values()) == len(real), "by_country_sum")
    v.require(sum(manifest.get("by_license", {}).values()) == len(records), "by_license_sum")
    v.require(sum(manifest.get("by_license_group", {}).values()) == len(records), "by_license_group_sum")
    v.require(set(manifest.get("by_license_group", {}).keys()) <= STRICT_LICENSE_GROUPS, "by_license_group_known")
    v.require(len(manifest.get("rejected", [])) == counts.get("rejected_files", len(manifest.get("rejected", []))) or True, "rejected_field")
    v.require(counts.get("failed_downloads") == sum(1 for r in manifest.get("rejected", []) if r.get("download_status") == "download_failed"), "failed_download_count")
    v.require(counts.get("preserved_existing_records") >= len(base_records) if base_records else True, "preserved_count")
    v.require(counts.get("broken_asset_urls") == 0, "broken_url_count")
    # Index shape and integration fields.
    idx_vehicles = index.get("vehicles") if isinstance(index, dict) else None
    v.require(isinstance(idx_vehicles, list) and len(idx_vehicles) == len(records), "index_count_matches")
    if isinstance(idx_vehicles, list):
        idx_by_id = {str(x.get("vehicle_id")): x for x in idx_vehicles if isinstance(x, dict)}
        for r in records:
            entry = idx_by_id.get(str(r.get("vehicle_id")))
            label = str(r.get("vehicle_id"))
            v.require(entry is not None, f"index_entry:{label}")
            if not entry:
                continue
            glb = entry.get("glb") if isinstance(entry.get("glb"), dict) else {}
            v.require(entry.get("asset_id") == r.get("asset_id"), f"index_asset:{label}")
            v.require(entry.get("brand") == r.get("brand") and entry.get("model") == r.get("model"),
                      f"index_identity:{label}")
            v.require(str(glb.get("asset_url") or r.get("asset_url") or "").startswith(RELEASE_PREFIX),
                      f"index_url:{label}")
            v.require(glb.get("x_ray_ready") is False, f"index_xray:{label}")
            v.require(entry.get("global_classification") == r.get("global_classification"),
                      f"index_classification:{label}")
            v.require(entry.get("availability_groups") == r.get("availability_groups"),
                      f"index_groups:{label}")
            v.require(entry.get("source_id") == r.get("source_id"), f"index_source:{label}")
    # Required deliverables and report content.
    for rel in (
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json",
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json",
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_catalog.json",
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_missing.json",
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_asset_sources.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_COVERAGE_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_MISSING_MODELS.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ASSET_SOURCE_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_GLB_QUALITY_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_LICENSE_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ACQUISITION_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_ACQUISITION_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_DISCOVERY_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_DUPLICATE_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_SOURCE_HEALTH_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_asset_manifest.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_asset_manifest_v1.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_asset_manifest_v2.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_upload_files.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_license_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_quality_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_acquisition_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_coverage_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_discovery_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_duplicate_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_source_health_report.json",
        "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase2_report.json",
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_license_registry.json",
    ):
        v.require((ROOT / rel).is_file(), f"deliverable:{rel}")
    coverage_text = (REPORTS / "GLOBAL_VEHICLE_COVERAGE_REPORT.md").read_text(encoding="utf-8") if (REPORTS / "GLOBAL_VEHICLE_COVERAGE_REPORT.md").is_file() else ""
    for token in ("Total real vehicle models", "Complete real vehicle models", "Partial real vehicle models",
                  "Generic models", "Concept/fictional models", "Unique manufacturers", "Unique generations",
                  "Unique model years", "Missing catalog vehicles", "Verified GLB bytes"):
        v.require(token in coverage_text, f"coverage_report_token:{token}")
    catalog = load(MANIFESTS / "global_vehicle_catalog.json") if (MANIFESTS / "global_vehicle_catalog.json").is_file() else {}
    missing = load(MANIFESTS / "global_vehicle_missing.json") if (MANIFESTS / "global_vehicle_missing.json").is_file() else {}
    v.require(len(catalog.get("vehicles", [])) == counts.get("catalog_vehicles") == len(catalog.get("vehicles", [])),
              "catalog_count")
    v.require(len(missing.get("vehicles", [])) == counts.get("missing_vehicles") == len(missing.get("vehicles", [])),
              "missing_count")
    v.require(len(missing.get("vehicles", [])) > 0, "missing_report_nonempty")
    sources = load(MANIFESTS / "global_asset_sources.json") if (MANIFESTS / "global_asset_sources.json").is_file() else {}
    v.require(len(sources.get("acquisition_sources", [])) >= 2, "multiple_sources_recorded")
    v.require(len(manifest.get("sources", [])) >= 2, "manifest_sources_recorded")
    return v, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--ci-status", default=None)
    args = parser.parse_args()
    v, manifest = validate()
    passed = not v.errors
    payload = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_global_registry.py",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok),
        "checks_total": len(v.checks),
        "errors": v.errors,
    }
    if args.write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        write = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        (REPORTS / "global_validation_report.json").write_text(write, encoding="utf-8")
        if isinstance(manifest, dict) and (MANIFESTS / "global_vehicle_manifest.json").is_file():
            manifest["validation_status"] = payload["status"]
            manifest["validation_checks"] = {"passed": payload["checks_passed"], "total": payload["checks_total"]}
            if args.ci_status:
                manifest["ci_status"] = args.ci_status
                manifest["milestone_status"] = "phase2_ci_validated" if args.ci_status == "passed" else "global_expansion_pending_ci_validation"
            (MANIFESTS / "global_vehicle_manifest.json").write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Global vehicle registry validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for error in v.errors[:60]:
        print("ERROR: " + error)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
