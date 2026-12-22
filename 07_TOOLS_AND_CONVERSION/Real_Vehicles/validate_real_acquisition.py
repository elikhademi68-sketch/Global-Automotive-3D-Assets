#!/usr/bin/env python3
"""Validate the Milestone 2 real vehicle acquisition registry and repository files.

Checks every manifest record against the actual files in the repository: GLB
container validity, SHA-256, triangle/mesh counts, classification rules,
licence permissions, duplicate quarantine, the viewer/garage index and the
presence of real (non-placeholder) files. It does not download anything and
does not claim X-Ray Ready for any model.

Run with ``--write`` to write ``REAL_VEHICLE_ASSETS/REPORTS/validation_report.json``.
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
REAL = ROOT / "REAL_VEHICLE_ASSETS"
MANIFESTS = REAL / "MANIFESTS"
REPORTS = REAL / "REPORTS"
GLB_DIR = ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"
if str(GLB_DIR) not in sys.path:
    sys.path.insert(0, str(GLB_DIR))
from glb_parser import parse_glb  # noqa: E402

ALLOWED_LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
MIN_TRIANGLES = 1000


class Validator:
    def __init__(self) -> None:
        self.checks: list[tuple[str, bool]] = []
        self.errors: list[str] = []

    def require(self, condition: bool, name: str, detail: str = "") -> None:
        ok = bool(condition)
        self.checks.append((name, ok))
        if not ok:
            self.errors.append(name + (": " + detail if detail else ""))

    def info(self, name: str, ok: bool = True) -> None:
        self.checks.append((name, ok))


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def validate() -> tuple[Validator, dict[str, Any]]:
    v = Validator()
    manifest_path = MANIFESTS / "real_vehicle_manifest.json"
    index_path = MANIFESTS / "real_vehicle_index.json"
    v.require(manifest_path.is_file(), "manifest_exists", str(manifest_path))
    v.require(index_path.is_file(), "viewer_garage_index_exists", str(index_path))
    if not manifest_path.is_file() or not index_path.is_file():
        return v, {}
    try:
        manifest = load(manifest_path)
        index = load(index_path)
    except Exception as exc:  # noqa: BLE001
        v.require(False, "manifest_and_index_parse", str(exc))
        return v, {}
    v.require(isinstance(manifest, dict), "manifest_is_object")
    v.require(isinstance(index, dict), "index_is_object")
    vehicles = manifest.get("vehicles") if isinstance(manifest, dict) else None
    rejected = manifest.get("rejected") if isinstance(manifest, dict) else None
    duplicates = manifest.get("duplicates") if isinstance(manifest, dict) else None
    counts = manifest.get("counts") if isinstance(manifest, dict) else None
    v.require(isinstance(vehicles, list) and len(vehicles) > 0, "vehicles_have_real_files", str(len(vehicles or [])))
    v.require(isinstance(rejected, list), "rejected_is_list")
    v.require(isinstance(duplicates, list), "duplicates_is_list")
    v.require(isinstance(counts, dict), "counts_is_object")
    if not isinstance(vehicles, list) or not isinstance(counts, dict):
        return v, manifest
    vehicles = [r for r in vehicles if isinstance(r, dict)]
    seen_vid: set[str] = set()
    seen_aid: set[str] = set()
    seen_sha: set[str] = set()
    seen_cov: set[str] = set()
    seen_filename: set[str] = set()
    local_paths: set[str] = set()
    required_fields = (
        "vehicle_id", "asset_id", "source_candidate_id", "brand", "model", "filename",
        "classification", "licence", "license_id", "licence_evidence", "licence_evidence_date",
        "commercial_use_allowed", "redistribution_allowed", "source_url", "download_url",
        "author", "credit", "sha256", "size_bytes", "triangle_count", "mesh_count",
        "material_count", "texture_count", "bounding_box", "conversion_status",
        "validation_status", "download_status", "storage", "asset_url", "release_asset_name",
        "metadata_path", "garage_detail_path", "x_ray_ready", "model_verified",
        "real_production_vehicle", "authenticity_evidence", "category_folder",
    )
    for i, r in enumerate(vehicles):
        vid = str(r.get("vehicle_id") or "")
        aid = str(r.get("asset_id") or "")
        label = vid or f"vehicle[{i}]"
        for field in required_fields:
            v.require(field in r and r.get(field) is not None, f"required_field:{label}:{field}")
        v.require(bool(vid) and vid not in seen_vid, f"unique_vehicle_id:{label}", vid)
        v.require(bool(aid) and aid not in seen_aid, f"unique_asset_id:{label}", aid)
        seen_vid.add(vid)
        seen_aid.add(aid)
        sha = str(r.get("sha256") or "")
        v.require(bool(re.fullmatch(r"[0-9a-f]{64}", sha)), f"sha256_format:{label}", sha)
        v.require(sha not in seen_sha, f"sha256_unique:{label}", sha)
        seen_sha.add(sha)
        cov = str(r.get("coverage_id") or "")
        v.require(bool(cov) and cov not in seen_cov, f"coverage_unique:{label}", cov)
        seen_cov.add(cov)
        filename = str(r.get("filename") or "")
        v.require(bool(filename) and filename.endswith(".glb") and filename not in seen_filename,
                  f"filename_unique_and_glb:{label}", filename)
        v.require("placeholder" not in filename.lower(), f"no_placeholder_filename:{label}", filename)
        seen_filename.add(filename)
        licence = r.get("licence")
        v.require(licence in ALLOWED_LICENSES, f"licence_allowed:{label}", str(licence))
        v.require(r.get("redistribution_allowed") is True, f"licence_redistribution:{label}",
                  str(r.get("redistribution_allowed")))
        if str(licence).startswith("CC-BY-NC"):
            v.require(r.get("commercial_use_allowed") is False, f"licence_noncommercial:{label}",
                      str(r.get("commercial_use_allowed")))
        else:
            v.require(r.get("commercial_use_allowed") is True, f"licence_commercial:{label}",
                      str(r.get("commercial_use_allowed")))
        v.require(str(r.get("licence_evidence") or "").strip() != "", f"licence_evidence:{label}")
        v.require(str(r.get("source_url") or "").startswith("https://"), f"source_url_https:{label}", str(r.get("source_url")))
        v.require(str(r.get("download_url") or "").startswith("https://"), f"download_url_https:{label}", str(r.get("download_url")))
        v.require(bool(str(r.get("author") or "").strip()), f"author_recorded:{label}")
        v.require(bool(str(r.get("authenticity_evidence") or "").strip()), f"authenticity_evidence:{label}")
        v.require(r.get("x_ray_ready") is False, f"x_ray_not_claimed:{label}", str(r.get("x_ray_ready")))
        v.require(r.get("validation_status") == "valid", f"validation_status_valid:{label}", str(r.get("validation_status")))
        cls = r.get("classification")
        v.require(cls in {"A_complete", "B_partial"}, f"classification_known:{label}", str(cls))
        if cls == "B_partial":
            v.require(bool(r.get("partial_reasons")), f"partial_has_reason:{label}")
        v.require(bool(r.get("model_verified")), f"model_verified_only_valid:{label}")
        v.require(r.get("real_production_vehicle") is True, f"real_production_vehicle_recorded:{label}")
        storage = r.get("storage")
        v.require(storage in {"repository", "github_release"}, f"storage_known:{label}", str(storage))
        asset_url = str(r.get("asset_url") or "")
        v.require(asset_url.startswith(RELEASE_PREFIX), f"release_asset_url:{label}", asset_url)
        local_path = r.get("local_path")
        if storage == "repository":
            v.require(isinstance(local_path, str) and bool(local_path), f"inline_local_path:{label}")
            if isinstance(local_path, str) and local_path:
                file_path = ROOT / local_path
                v.require(file_path.is_file(), f"inline_file_exists:{label}", str(file_path))
                if file_path.is_file():
                    local_paths.add(local_path)
                    actual_sha = sha256_file(file_path)
                    v.require(actual_sha == sha, f"inline_sha256_matches:{label}", actual_sha)
                    v.require(file_path.stat().st_size == int(r.get("size_bytes") or -1),
                              f"inline_size_matches:{label}", str(file_path.stat().st_size))
                    report = parse_glb(file_path)
                    v.require(report.valid, f"inline_glb_valid:{label}", "; ".join(report.errors[:3]))
                    v.require(report.meshes == int(r.get("mesh_count") if r.get("mesh_count") is not None else -1),
                              f"inline_mesh_count_matches:{label}")
                    v.require(report.triangles == int(r.get("triangle_count") if r.get("triangle_count") is not None else -1),
                              f"inline_triangle_count_matches:{label}")
                    v.require(report.materials == int(r.get("material_count") if r.get("material_count") is not None else -1),
                              f"inline_material_count_matches:{label}")
                    v.require(report.textures == int(r.get("texture_count") if r.get("texture_count") is not None else -1),
                              f"inline_texture_count_matches:{label}")
                    if cls == "A_complete":
                        v.require(report.triangles >= MIN_TRIANGLES, f"complete_has_geometry:{label}",
                                  str(report.triangles))
        else:
            v.require(local_path is None, f"release_only_has_no_local_path:{label}", str(local_path))
            v.require(str(r.get("expected_local_path") or "").endswith(filename), f"expected_layout_standard:{label}")
        meta_path = str(r.get("metadata_path") or "")
        detail_path = str(r.get("garage_detail_path") or "")
        v.require(meta_path.startswith("REAL_VEHICLE_ASSETS/MANIFESTS/vehicles/") and (ROOT / meta_path).is_file(),
                  f"per_vehicle_metadata_exists:{label}", meta_path)
        v.require(detail_path.startswith("REAL_VEHICLE_ASSETS/MANIFESTS/garage/") and (ROOT / detail_path).is_file(),
                  f"garage_detail_exists:{label}", detail_path)
        thumb_path = r.get("thumbnail_path")
        if thumb_path:
            v.require((ROOT / str(thumb_path)).is_file(), f"thumbnail_exists:{label}", str(thumb_path))
            thumb_url = str(r.get("thumbnail_url") or "")
            v.require(thumb_url.startswith(RELEASE_PREFIX), f"thumbnail_release_url:{label}", thumb_url)

    # All inline GLBs under REAL_VEHICLE_ASSETS must be accounted for (no stray placeholder file).
    for file_path in sorted(REAL.rglob("*.glb")):
        rel = file_path.relative_to(ROOT).as_posix()
        v.require(rel in local_paths, "no_unlisted_glb_file", rel)

    # Counts must match the files/manifest, not a fabricated total.
    complete = sum(1 for r in vehicles if r.get("classification") == "A_complete")
    partial = sum(1 for r in vehicles if r.get("classification") == "B_partial")
    inline = [r for r in vehicles if r.get("storage") == "repository"]
    release = [r for r in vehicles if r.get("storage") == "github_release"]
    v.require(counts.get("valid_glb_files") == len(vehicles), "count_valid_files", str(counts.get("valid_glb_files")))
    v.require(counts.get("complete_vehicles") == complete, "count_complete_vehicles", str(counts.get("complete_vehicles")))
    v.require(counts.get("partial_vehicles") == partial, "count_partial_vehicles", str(counts.get("partial_vehicles")))
    v.require(counts.get("glb_files_acquired") == len(vehicles), "count_acquired_files", str(counts.get("glb_files_acquired")))
    v.require(counts.get("rejected_files") == len(rejected), "count_rejected_files", str(counts.get("rejected_files")))
    v.require(counts.get("duplicate_files") == len(duplicates), "count_duplicate_files", str(counts.get("duplicate_files")))
    v.require(counts.get("inline_files") == len(inline), "count_inline_files")
    v.require(counts.get("release_only_files") == len(release), "count_release_files")
    v.require(counts.get("total_bytes_acquired") == sum(int(r.get("size_bytes") or 0) for r in vehicles),
              "count_total_bytes")
    v.require(counts.get("inline_bytes") == sum(int(r.get("size_bytes") or 0) for r in inline),
              "count_inline_bytes")
    v.require(counts.get("x_ray_ready") == 0, "count_x_ray_ready_zero")
    v.require(counts.get("converted_files") == sum(
        1 for r in vehicles if r.get("conversion_status") == "converted_gltf_to_glb"),
        "count_converted_files")
    v.require(sum(manifest.get("by_brand", {}).values()) == len(vehicles), "by_brand_sum_matches")
    v.require(sum(manifest.get("by_country", {}).values()) == len(vehicles), "by_country_sum_matches")
    v.require(sum(manifest.get("by_category", {}).values()) == len(vehicles), "by_category_sum_matches")
    v.require(manifest.get("phase_complete") is False, "phase_stays_open")
    v.require(len(duplicates) >= 0 and all(isinstance(d, dict) and d.get("duplicate_of") for d in duplicates),
              "duplicates_have_canonical_reference")
    v.require(all(isinstance(r, dict) and r.get("validation_status") == "rejected" for r in rejected),
              "rejected_not_counted_as_complete")
    # Duplicate entries must not be in the complete list.
    duplicate_ids = {str(d.get("vehicle_id")) for d in duplicates if isinstance(d, dict)}
    v.require(not any(str(r.get("vehicle_id")) in duplicate_ids for r in vehicles),
              "duplicates_not_in_vehicles")

    # Viewer and Garage index shape.
    idx_vehicles = index.get("vehicles") if isinstance(index, dict) else None
    v.require(isinstance(idx_vehicles, list) and len(idx_vehicles) == len(vehicles),
              "index_vehicle_count_matches", str(len(idx_vehicles or [])))
    if isinstance(idx_vehicles, list):
        index_by_id = {str(x.get("vehicle_id")): x for x in idx_vehicles if isinstance(x, dict)}
        for r in vehicles:
            entry = index_by_id.get(str(r.get("vehicle_id")))
            v.require(entry is not None, f"index_entry_exists:{r.get('vehicle_id')}")
            if entry:
                glb = entry.get("glb") if isinstance(entry.get("glb"), dict) else {}
                v.require(entry.get("asset_id") == r.get("asset_id"), f"index_asset_id:{r.get('asset_id')}")
                v.require(entry.get("brand") == r.get("brand") and entry.get("model") == r.get("model"),
                          f"index_identity:{r.get('vehicle_id')}")
                v.require(str(glb.get("asset_url") or "").startswith(RELEASE_PREFIX),
                          f"index_glb_asset_url:{r.get('vehicle_id')}")
                v.require(glb.get("classification") == r.get("classification"),
                          f"index_classification:{r.get('vehicle_id')}")
                v.require(glb.get("x_ray_ready") is False, f"index_x_ray_false:{r.get('vehicle_id')}")
                v.require(entry.get("detail_path") == r.get("garage_detail_path"),
                          f"index_detail_path:{r.get('vehicle_id')}")
                v.require(entry.get("thumbnail_url") == r.get("thumbnail_url"),
                          f"index_thumbnail:{r.get('vehicle_id')}")

    for rel in (
        "REAL_VEHICLE_ASSETS/README.md",
        "REAL_VEHICLE_ASSETS/REPORTS/MILESTONE_2_REPORT.md",
        "REAL_VEHICLE_ASSETS/REPORTS/downloaded_sources.md",
        "REAL_VEHICLE_ASSETS/REPORTS/licence_report.json",
        "REAL_VEHICLE_ASSETS/REPORTS/coverage_report.json",
        "REAL_VEHICLE_ASSETS/REPORTS/quality_report.json",
        "REAL_VEHICLE_ASSETS/REPORTS/incomplete_models_report.json",
        "REAL_VEHICLE_ASSETS/REPORTS/release_upload_files.json",
        "REAL_VEHICLE_ASSETS/REPORTS/release_asset_manifest.json",
        "REAL_VEHICLE_ASSETS/MANIFESTS/acquisition_sources.json",
    ):
        v.require((ROOT / rel).is_file(), f"deliverable_exists:{rel}")
    report_text = (REPORTS / "MILESTONE_2_REPORT.md").read_text(encoding="utf-8") if (REPORTS / "MILESTONE_2_REPORT.md").is_file() else ""
    for marker in ("Sources checked", "GLB files actually downloaded", "Coverage by brand",
                   "Viewer and Garage connection", "CI status", "Real download sources"):
        v.require(marker in report_text, f"report_section:{marker}")
    return v, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    v, manifest = validate()
    passed = not v.errors
    payload = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_real_acquisition.py",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok),
        "checks_total": len(v.checks),
        "errors": v.errors,
        "checks": [{"name": n, "status": "passed" if ok else "failed"} for n, ok in v.checks],
    }
    if args.write:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / "validation_report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if isinstance(manifest, dict) and (MANIFESTS / "real_vehicle_manifest.json").is_file():
            manifest["validation_status"] = payload["status"]
            manifest["validation_checks"] = {
                "passed": payload["checks_passed"], "total": payload["checks_total"]
            }
            manifest["validated_on"] = payload["generated_on"]
            (MANIFESTS / "real_vehicle_manifest.json").write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Real vehicle acquisition validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for error in v.errors[:60]:
        print("ERROR: " + error)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
