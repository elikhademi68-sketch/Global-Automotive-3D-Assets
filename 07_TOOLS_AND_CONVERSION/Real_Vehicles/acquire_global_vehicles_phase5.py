#!/usr/bin/env python3
"""Phase 5: continued automatic multi-source global vehicle GLB acquisition.

Reuses the validated Phase 3/4 stage engine (identify/license/convert/dedupe/
validate/classify/index) with Phase 5 stage files, and runs a new round of
discovery: the verified bulk libraries are re-checked, the Khronos
glTF-Sample-Assets vehicle samples are read with their own model README licence
evidence as generic assets, and a wider dynamic GitHub search runs with new
queries. New assets go to the new release tag global-vehicle-glb-v5; every
previous record, release and report is preserved.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import acquire_real_vehicles as base  # noqa: E402
import acquire_global_vehicles as v1  # noqa: E402
import phase2_engine as eng  # noqa: E402
import phase3_engine as p3  # noqa: E402
import acquire_global_vehicles_phase3 as p3a  # noqa: E402
import acquire_global_vehicles_phase4 as p4a  # noqa: E402
import phase4_engine as p4  # noqa: E402
import phase5_engine as p5  # noqa: E402
import phase5_reports as p5r  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
MANIFEST_FILE = MANIFESTS / "global_vehicle_manifest.json"
INDEX_FILE = MANIFESTS / "global_vehicle_index.json"
CHECKPOINT_FILE = MANIFESTS / "global_phase5_checkpoint.json"
SNAPSHOT_FILE = MANIFESTS / "global_phase5_previous_manifest.json"
RECON_FILE = MANIFESTS / "global_phase0_reconciliation_phase5.json"
DISCOVERY_FILE = MANIFESTS / "global_phase5_discovery.json"
IDENTIFIED_FILE = MANIFESTS / "global_phase5_candidates.json"
LICENSED_FILE = MANIFESTS / "global_phase5_licensed.json"
DOWNLOADED_FILE = MANIFESTS / "global_phase5_downloaded.json"
ACQUIRED_FILE = MANIFESTS / "global_phase5_acquired.json"
VALIDATED_FILE = MANIFESTS / "global_phase5_validated.json"
CLASSIFIED_FILE = MANIFESTS / "global_phase5_classified.json"
DUPLICATES_FILE = MANIFESTS / "global_phase5_duplicates.json"
CATALOG_CACHE = MANIFESTS / "global_phase2_nhtsa_cache.json"
PHASE5_REPORT_JSON = REPORTS / "global_vehicle_phase5_report.json"
PHASE5_RELEASE_MANIFEST = REPORTS / "global_phase5_release_asset_manifest.json"
PHASE5_UPLOAD_FILES = REPORTS / "global_phase5_release_upload_files.json"
PHASE5_CHECKSUMS = REPORTS / "global_phase5_release_checksums.json"
BROWSER_CHECK_JSON = REPORTS / "global_phase5_browser_check.json"

STAGE_ORDER = ["discover", "identify", "license", "acquire", "convert", "dedupe",
               "validate", "classify", "index", "release", "report", "finalize"]
STAGE_OUTPUTS = {
    "discover": DISCOVERY_FILE, "identify": IDENTIFIED_FILE, "license": LICENSED_FILE,
    "acquire": DOWNLOADED_FILE, "convert": ACQUIRED_FILE, "dedupe": DUPLICATES_FILE,
    "validate": VALIDATED_FILE, "classify": CLASSIFIED_FILE, "index": INDEX_FILE,
    "release": PHASE5_RELEASE_MANIFEST, "report": PHASE5_REPORT_JSON, "finalize": CHECKPOINT_FILE,
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Any:
    return p3.load_json(path)


def write_json(path: Path, payload: Any) -> None:
    write_json_compact(path, payload)


def write_json_compact(path: Path, payload: Any) -> None:
    """Write JSON without indentation: the FreeMilk web-app upload counts the file bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")


def _configure_reuse() -> None:
    # Phase 3/4 stages read these p3a/p4 module globals at call time.
    p3a.MANIFEST_FILE = MANIFEST_FILE
    p3a.INDEX_FILE = INDEX_FILE
    p3a.CHECKPOINT_FILE = CHECKPOINT_FILE
    p3a.SNAPSHOT_FILE = SNAPSHOT_FILE
    p3a.RECON_FILE = RECON_FILE
    p3a.DISCOVERY_FILE = DISCOVERY_FILE
    p3a.IDENTIFIED_FILE = IDENTIFIED_FILE
    p3a.LICENSED_FILE = LICENSED_FILE
    p3a.DOWNLOADED_FILE = DOWNLOADED_FILE
    p3a.ACQUIRED_FILE = ACQUIRED_FILE
    p3a.VALIDATED_FILE = VALIDATED_FILE
    p3a.CLASSIFIED_FILE = CLASSIFIED_FILE
    p3a.DUPLICATES_FILE = DUPLICATES_FILE
    p3a.PHASE3_REPORT_JSON = PHASE5_REPORT_JSON
    p3a.PHASE3_RELEASE_MANIFEST = PHASE5_RELEASE_MANIFEST
    p3a.PHASE3_UPLOAD_FILES = PHASE5_UPLOAD_FILES
    p3a.PHASE3_CHECKSUMS = PHASE5_CHECKSUMS
    p3a.CATALOG_CACHE = CATALOG_CACHE
    p4.LICENSED_FILE = LICENSED_FILE
    p4.DOWNLOADED_FILE = DOWNLOADED_FILE
    p4.ACQUIRED_FILE = ACQUIRED_FILE
    p4.DUPLICATES_FILE = DUPLICATES_FILE
    p4.CHECKPOINT_FILE = CHECKPOINT_FILE
    p4.PHASE4_RELEASE_MANIFEST = PHASE5_RELEASE_MANIFEST
    p4.PHASE4_UPLOAD_FILES = PHASE5_UPLOAD_FILES
    p4.PHASE4_CHECKSUMS = PHASE5_CHECKSUMS
    # The Phase 4 acquire/dedupe stages read these module globals at call time.
    p4a.LICENSED_FILE = LICENSED_FILE
    p4a.DOWNLOADED_FILE = DOWNLOADED_FILE
    p4a.ACQUIRED_FILE = ACQUIRED_FILE
    p4a.DUPLICATES_FILE = DUPLICATES_FILE
    p4a.CHECKPOINT_FILE = CHECKPOINT_FILE
    p4a.MANIFEST_FILE = MANIFEST_FILE
    p4a.INDEX_FILE = INDEX_FILE
    p4a.SNAPSHOT_FILE = SNAPSHOT_FILE
    p4a.RECON_FILE = RECON_FILE
    p4a.DISCOVERY_FILE = DISCOVERY_FILE
    p3.PHASE3_ORIGIN = p5.PHASE5_ORIGIN
    p4.PHASE4_ORIGIN = p5.PHASE5_ORIGIN
    p3.make_record = p5.make_record
    p3.build_global_index_v3 = p5.build_index


def _stage_discover(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    previous = p3a._previous_records()
    base_manifest = p3a._previous_manifest()
    if not SNAPSHOT_FILE.is_file():
        write_json(SNAPSHOT_FILE, base_manifest)
    recon = p3a._initial_reconciliation(base_manifest)
    recon.update({"phase": "phase5_mass_acquisition", "status": "initial_phase5_published_before_acquisition",
                  "previous_manifest_count": len(base_manifest.get("vehicles") or []),
                  "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2",
                                             "global-vehicle-glb-v3", "global-vehicle-glb-v4"]})
    write_json(RECON_FILE, recon)
    known = v1.make_index()
    discovered = p5.collect_raw_discovery_phase5(
        known, previous, args.staging_dir, include_dynamic=not args.skip_dynamic_discovery)
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(),
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase5.py",
        "previous_record_count": len(previous), "meta": discovered["meta"],
        "sources": discovered["sources"], "candidates": discovered["candidates"],
    }
    write_json(DISCOVERY_FILE, payload)
    p3a._mark_stage(cp, "discover", detail={
        "raw_candidates": len(discovered["candidates"]), "sources": len(discovered["sources"]),
        "khronos_samples": discovered["meta"].get("khronos_sample_candidates", 0),
        "dynamic_candidates": discovered["meta"].get("dynamic_candidates", 0)})
    print(f"Stage A discover: {len(discovered['candidates'])} raw candidate(s), "
          f"{len(discovered['sources'])} source check(s); "
          f"khronos={discovered['meta'].get('khronos_sample_candidates', 0)}, "
          f"dynamic={discovered['meta'].get('dynamic_candidates', 0)}.")


def _stage_classify_phase5(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    p3a._stage_classify(args, cp)
    doc = load_json(CLASSIFIED_FILE)
    if isinstance(doc, dict):
        changed = False
        for r in doc.get("records") or []:
            if isinstance(r, dict) and r.get("asset_origin") == p5.PHASE5_ORIGIN:
                if r.get("phase") != "phase5_mass_acquisition":
                    r["phase"] = "phase5_mass_acquisition"
                    changed = True
                if not r.get("phase5_quality_grade"):
                    r["phase5_quality_grade"] = p4.phase4_quality_grade(r)
                    changed = True
        if changed:
            write_json(CLASSIFIED_FILE, doc)


def _stage_release(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = p3a._load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    p5_records = [r for r in records if r.get("asset_origin") == p5.PHASE5_ORIGIN
                  and r.get("release_tag") == args.release_tag]

    def asset_entry(r: dict[str, Any]) -> dict[str, Any]:
        return {"asset_name": r.get("release_asset_name") or r.get("filename"),
                "vehicle_id": r.get("vehicle_id"), "sha256": r.get("sha256"),
                "size_bytes": r.get("size_bytes"), "asset_url": r.get("asset_url"),
                "source_id": r.get("source_id"), "release_tag": r.get("release_tag"),
                "filename": r.get("filename"), "asset_origin": r.get("asset_origin")}

    assets: list[dict[str, Any]] = []
    uploads: list[dict[str, Any]] = []
    for r in p5_records:
        name = r.get("release_asset_name") or r.get("filename")
        if not name:
            continue
        assets.append(asset_entry(r))
        staging_path = Path(str(r.get("_staging_glb") or ""))
        if staging_path.is_file():
            uploads.append({"asset_name": name, "path": str(staging_path.resolve()),
                             "sha256": r.get("sha256"), "vehicle_id": r.get("vehicle_id"),
                             "source_id": r.get("source_id"), "size_bytes": r.get("size_bytes")})
    manifest = {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "count": len(assets), "assets": assets, "checksum_algorithm": "sha256",
        "note": "New Phase 5 versioned Release; global-vehicle-glb-v4, global-vehicle-glb-v3, global-vehicle-glb-v2, global-vehicle-glb-v1 and real-vehicle-glb-v1 are preserved and never overwritten.",
    }
    write_json(PHASE5_RELEASE_MANIFEST, manifest)
    write_json(REPORTS / "global_phase5_release_asset_manifest_v5.json", manifest)
    write_json(PHASE5_UPLOAD_FILES, {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "uploads": uploads, "count": len(uploads),
        "note": "Only Phase 5 records for the new release tag are listed. Previous releases are untouched.",
    })
    write_json(PHASE5_CHECKSUMS, {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "algorithm": "sha256", "count": len(assets),
        "checksums": {str(a.get("asset_name")): a.get("sha256") for a in assets if a.get("asset_name")},
    })
    p3a._mark_stage(cp, "release", detail={"assets": len(assets), "uploads": len(uploads)})
    print(f"Stage J release: {len(assets)} Phase 5 asset(s) for {args.release_tag}; {len(uploads)} upload file(s).")


def _stage_report(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = p3a._load_stage(CLASSIFIED_FILE, "classify")
    all_records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    base_manifest = p3a._previous_manifest()
    # Preserve the Phase 4-era catalog and missing lists before this run replaces them:
    # the frozen Phase 4 report figures are checked against these snapshots.
    for snapshot_name, source_name in (("global_phase5_previous_catalog.json", "global_vehicle_catalog.json"),
                                        ("global_phase5_previous_missing.json", "global_vehicle_missing.json")):
        snapshot_path = MANIFESTS / snapshot_name
        source_path = MANIFESTS / source_name
        if not snapshot_path.is_file() and source_path.is_file():
            snapshot_path.write_bytes(source_path.read_bytes())
    base_records = [r for r in base_manifest.get("vehicles") or [] if isinstance(r, dict)]
    phase5_records = [r for r in all_records if r.get("asset_origin") == p5.PHASE5_ORIGIN
                      and r.get("release_tag") == args.release_tag]
    phase5_ids = {str(r.get("vehicle_id")) for r in phase5_records}
    previous_records = [r for r in all_records if str(r.get("vehicle_id")) not in phase5_ids]
    known = v1.make_index()
    catalog, catalog_meta = eng.build_catalog_phase2(known, CATALOG_CACHE)
    _covered, missing = v1.match_catalog_to_assets(catalog, all_records)
    discovery = load_json(DISCOVERY_FILE) or {}
    if not isinstance(discovery, dict):
        discovery = {}
    base_rejected = [r for r in base_manifest.get("rejected") or [] if isinstance(r, dict)]
    base_duplicates = [r for r in base_manifest.get("duplicates") or [] if isinstance(r, dict)]
    phase5_rejections = [r for r in classified.get("rejections") or [] if isinstance(r, dict)]
    duplicates_doc = load_json(DUPLICATES_FILE) or {}
    phase5_duplicates = [d for d in (duplicates_doc.get("duplicates") or []) if isinstance(d, dict)] \
        if isinstance(duplicates_doc, dict) else []
    combined_rejections = p3a._combine_by_key(base_rejected, phase5_rejections,
                                              ("source_id", "source_candidate_id", "reason"))
    combined_duplicates = p3a._combine_by_key(base_duplicates, phase5_duplicates,
                                              ("source_id", "source_candidate_id", "duplicate_of"))
    base_source_health = [s for s in base_manifest.get("source_health") or [] if isinstance(s, dict)]
    phase5_source_health = [s for s in discovery.get("sources") or [] if isinstance(s, dict)]
    source_health = p3a._combine_source_health(base_source_health, phase5_source_health,
                                               phase5_records, phase5_rejections)
    for s in source_health:
        s.setdefault("rate_limit_policy", "bounded retries; 403 recorded as source health, never missing coverage")
    # A re-checked bulk source only reports its NEW candidates in this run; keep the
    # source's known candidate count from the preserved entry (max of before and now)
    # so the health table never under-reports a source that was already mined.
    base_candidates_found = {str(s.get("source_id") or ""): int(s.get("candidates_found") or 0)
                              for s in base_source_health}
    this_run_candidates: dict[str, int] = {}
    for c in discovery.get("candidates") or []:
        if isinstance(c, dict):
            sid = str(c.get("source_id") or "")
            this_run_candidates[sid] = this_run_candidates.get(sid, 0) + 1
    for s in source_health:
        sid = str(s.get("source_id") or "")
        s["candidates_found"] = max(int(s.get("candidates_found") or 0), base_candidates_found.get(sid, 0))
        s["candidates_found_this_run"] = this_run_candidates.get(sid, 0)
    thumb_count = p5.write_phase5_thumbnails(all_records)
    index = p5.build_index(all_records)
    write_json(INDEX_FILE, index)
    write_json(REPORTS / "global_vehicle_index.json", index)
    reconciliation = p3.build_reconciliation(
        {"vehicles": all_records, "counts": base_manifest.get("counts") or {}},
        catalog, missing, base_manifest.get("counts") or {})
    reconciliation.update({
        "status": "full_phase5_reconciliation_published", "phase": "phase5_mass_acquisition",
        "previous_manifest_count": len(base_records),
        "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2",
                                   "global-vehicle-glb-v3", "global-vehicle-glb-v4"],
    })
    reconciliation.setdefault("findings", []).append(
        f"Phase 5 preserves the previous {len(base_records)} records unchanged and adds {len(phase5_records)} new GLB records; "
        "all earlier release tags are preserved and the new release tag is " + args.release_tag + ".")
    write_json(RECON_FILE, reconciliation)
    generation_report = p3.generation_gaps(all_records, catalog, missing)
    release_url = "https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)
    payload = p5r.write_initial_reports(
        args=args, records=all_records, phase5_records=phase5_records,
        previous_records=previous_records, catalog=catalog, missing=missing,
        rejections=combined_rejections, duplicates=combined_duplicates,
        phase5_rejections=phase5_rejections, phase5_duplicates=phase5_duplicates,
        discovery=discovery, catalog_meta=catalog_meta, source_health=source_health,
        generation_report=generation_report, index=index, reconciliation=reconciliation,
        release_url=release_url, thumbnail_count=thumb_count)
    manifest = p3a._assemble_manifest(
        base_manifest=base_manifest, records=all_records, catalog=catalog, missing=missing,
        catalog_meta=catalog_meta, discovery=discovery, source_health=source_health,
        reconciliation=reconciliation, generation_report=generation_report,
        phase3_records=[], phase3_rejections=[], phase3_duplicates=[],
        combined_rejections=combined_rejections, combined_duplicates=combined_duplicates,
        index=index, payload=payload, release_url=release_url, args=args)
    # Phase 5 never acquires Phase 3/4 records; preserve every earlier-phase evidence field
    # and count exactly as the preserved Phase 4 manifest recorded it.
    base_counts = base_manifest.get("counts") if isinstance(base_manifest.get("counts"), dict) else {}
    manifest_counts = manifest.setdefault("counts", {})
    for key, value in base_counts.items():
        if str(key).startswith(("phase3_", "phase4_")):
            manifest_counts[key] = value
    for key, value in base_manifest.items():
        if str(key).startswith(("phase3_", "phase4_", "by_phase4")):
            manifest[key] = value
    manifest_counts["new_acquired_this_run"] = len(phase5_records)
    stats = payload.get("counts") or {}
    manifest.update({
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase5.py",
        "title": "Global Vehicle GLB Acquisition — Phase 5 continued multi-source completion",
        "phase": "phase5_mass_acquisition",
        "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2",
                                   "global-vehicle-glb-v3", "global-vehicle-glb-v4"],
        "phase5_report": PHASE5_REPORT_JSON.as_posix(),
        "phase5_report_json": PHASE5_REPORT_JSON.as_posix(),
        "phase5_ci_status": args.ci_status, "phase5_ci_run_url": args.ci_run_url,
        "phase5_commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase5_phase_complete": bool(args.ci_status == "passed"),
        "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    manifest_counts.update({
        "validated_glb_count": stats.get("validated_glb_count", len(all_records)),
        "real_vehicles_with_glb": stats.get("real_vehicles_with_glb", 0),
        "complete_exterior_production_vehicles": stats.get("complete_exterior_models", 0),
        "partial_production_vehicles": stats.get("partial_models", 0),
        "generic_assets": stats.get("generic_assets", 0),
        "concept_assets": stats.get("concept_assets", 0),
        "total_acquired_bytes": stats.get("total_acquired_bytes", 0),
        "total_acquired_bytes_mb": stats.get("total_acquired_bytes_mb", 0),
        "missing_generations": stats.get("missing_generations_count", 0),
        "x_ray_ready_actual": stats.get("x_ray_ready_actual", 0),
        "geometric_mesh_structure_evidence_records": stats.get("geometric_mesh_structure_evidence_records", 0),
        "phase5_new_records": stats.get("phase5_new_records", 0),
        "phase5_new_real_vehicle_models": stats.get("phase5_new_real_vehicles", 0),
        "phase5_new_complete_real_vehicle_models": stats.get("phase5_new_complete_exterior_models", 0),
        "phase5_new_partial_real_vehicle_models": stats.get("phase5_new_partial_models", 0),
        "phase5_new_real_vehicle_models_generic": stats.get("phase5_new_generic_assets", 0),
        "phase5_new_real_vehicle_models_concept": stats.get("phase5_new_concept_assets", 0),
        "phase5_new_glb_bytes": stats.get("phase5_new_glb_bytes", 0),
        "phase5_new_brands": len(stats.get("phase5_new_brands") or []),
        "phase5_new_brands_list": stats.get("phase5_new_brands") or [],
        "phase5_new_models": len(stats.get("phase5_new_models") or []),
        "phase5_new_models_list": (stats.get("phase5_new_models") or [])[:500],
        "phase5_new_generations": len(stats.get("phase5_new_generations") or []),
        "phase5_new_generations_list": stats.get("phase5_new_generations") or [],
        "phase5_rejected": stats.get("phase5_rejected", 0),
        "phase5_failed_downloads": stats.get("phase5_failed_downloads", 0),
        "phase5_duplicates": stats.get("phase5_duplicates", 0),
        "phase5_quality_grade_A": stats.get("phase5_quality_grade_counts", {}).get("A", 0),
        "phase5_quality_grade_B": stats.get("phase5_quality_grade_counts", {}).get("B", 0),
        "phase5_quality_grade_C": stats.get("phase5_quality_grade_counts", {}).get("C", 0),
        "phase5_quality_grade_D": stats.get("phase5_quality_grade_counts", {}).get("D", 0),
        "phase5_commercial_allowed": stats.get("phase5_by_license_group", {}).get("COMMERCIAL_ALLOWED", 0),
        "phase5_non_commercial_only": stats.get("phase5_by_license_group", {}).get("NON_COMMERCIAL_ONLY", 0),
        "phase5_unknown_or_unverified": stats.get("phase5_by_license_group", {}).get("UNKNOWN_OR_UNVERIFIED", 0),
    })
    manifest["by_phase5_quality_grade"] = stats.get("all_phase5_quality_grade_counts") or {}
    manifest["reconciliation"] = reconciliation
    manifest["generation_report"] = generation_report
    manifest["phase5_thumbnail_count"] = thumb_count
    deliverables = dict(manifest.get("deliverables") or {})
    deliverables.update({name: f"GLOBAL_VEHICLE_ASSETS/REPORTS/{name}" for name in p5r.REPORT_FILES})
    deliverables.update({
        "phase5_report_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase5_report.json",
        "phase5_release_manifest": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_release_asset_manifest.json",
        "phase5_release_upload_files": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_release_upload_files.json",
        "phase5_release_checksums": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_release_checksums.json",
        "phase5_browser_check": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_browser_check.json",
        "phase5_reconciliation": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase0_reconciliation_phase5.json",
    })
    manifest["deliverables"] = deliverables
    write_json(MANIFEST_FILE, manifest)
    write_json(REPORTS / "global_vehicle_manifest.json", manifest)
    write_json(MANIFESTS / "global_vehicle_catalog.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "counts": {"vehicles": len(catalog), **catalog_meta}, "vehicles": catalog,
    })
    write_json(MANIFESTS / "global_vehicle_missing.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"], "count": len(missing),
        "vehicles": [{"brand": m.get("brand"), "model": m.get("model"), "year": m.get("year"),
                      "generation": m.get("generation"), "category": m.get("category"),
                      "country": m.get("country"), "sources": m.get("sources")} for m in missing],
    })
    queries = (discovery.get("meta") or {}).get("github_search_queries") or (discovery.get("meta") or {}).get("queries") or []
    write_json(MANIFESTS / "global_asset_sources.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "acquisition_sources": manifest["sources"],
        "source_discovery": {**(discovery.get("meta") or {}), "github_search_queries": queries},
        "catalog_build": catalog_meta,
        "candidate_notes": p3a.p2._candidate_notes(all_records, discovery),
        "source_health": source_health,
    })
    write_json(MANIFESTS / "global_license_registry.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "strict_groups": list(eng.STRICT_LICENSE_GROUPS),
        "by_license_group": manifest["by_license_group"], "by_license": manifest["by_license"],
        "by_licence_class": {
            "commercial_permitted": manifest["by_license_group"].get("COMMERCIAL_ALLOWED", 0),
            "non_commercial_only": manifest["by_license_group"].get("NON_COMMERCIAL_ONLY", 0),
            "unknown_or_unverified": manifest["by_license_group"].get("UNKNOWN_OR_UNVERIFIED", 0),
        },
        "phase4_by_license_group": base_counts.get("phase4_by_license_group") or {},
        "phase5_by_license_group": stats.get("phase5_by_license_group") or {},
        "phase5_by_licence_class": {
            "commercial_permitted": (stats.get("phase5_by_license_group") or {}).get("COMMERCIAL_ALLOWED", 0),
            "non_commercial_only": (stats.get("phase5_by_license_group") or {}).get("NON_COMMERCIAL_ONLY", 0),
            "unknown_or_unverified": (stats.get("phase5_by_license_group") or {}).get("UNKNOWN_OR_UNVERIFIED", 0),
        },
        "records": [{"vehicle_id": r.get("vehicle_id"), "asset_id": r.get("asset_id"),
                     "brand": r.get("brand"), "model": r.get("model"),
                     "license_group": r.get("license_group"), "licence": r.get("licence"),
                     "licence_url": r.get("licence_url"),
                     "licence_class": r.get("licence_class") or r.get("license_group"),
                     "commercial_use_allowed": r.get("commercial_use_allowed"),
                     "redistribution_allowed": r.get("redistribution_allowed"),
                     "licence_evidence": r.get("licence_evidence")} for r in all_records],
    })
    duplicate_payload = {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(combined_duplicates), "duplicates": combined_duplicates,
        "rejected_count": len(combined_rejections),
        "rejected_by_reason": p3a.p2._rejection_reasons(combined_rejections),
    }
    write_json(REPORTS / "global_duplicate_report.json", duplicate_payload)
    write_json(MANIFESTS / "global_duplicate_report.json", duplicate_payload)
    health_payload = {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
        "http_403_policy": "HTTP 403 is source health evidence, never missing coverage.",
    }
    write_json(REPORTS / "global_source_health_report.json", health_payload)
    write_json(MANIFESTS / "global_source_health.json", health_payload)
    payload.update({"release_url": release_url, "phase5_ci_status": args.ci_status,
                     "phase5_ci_run_url": args.ci_run_url,
                     "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
                     "phase5_phase_complete": bool(args.ci_status == "passed"),
                     "remaining_gaps": payload.get("remaining_limitations") or []})
    write_json(PHASE5_REPORT_JSON, payload)
    write_json(REPORTS / "global_phase5_run.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "release_url": release_url, "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase_complete": bool(args.ci_status == "passed"),
        "counts": payload.get("counts") or {}, "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    registry_path = TOOLS / "source_registry.json"
    registry = load_json(registry_path)
    if isinstance(registry, dict):
        registry["phase5_registry"] = {
            "generated_on": manifest["generated_on"], "release_tag": args.release_tag,
            "release_url": release_url,
            "source_families": ["GitHub repository mining", "open game asset mining",
                                "public 3D model archives", "automotive community repositories",
                                "bulk archive discovery"],
            "bulk_sources": [
                {"source_id": "github-pedrosoandre-carros", "url": "https://github.com/pedrosoandre/carros",
                 "declared_models": 532, "declared_bytes": 1883125972,
                 "license": "CC BY 4.0 (one model CC BY-SA 4.0)", "commercial_use": True,
                 "phase5_role": "re-checked; already-acquired candidates skipped"},
                {"source_id": "github-vevalabs-openx-assets", "url": "https://github.com/vevalabs/openx-assets",
                 "license": "MPL-2.0 unless otherwise noted; portions CC BY 4.0", "commercial_use": True,
                 "phase5_role": "re-checked; already-acquired candidates skipped"},
                {"source_id": "github-coopercodes-bmwglb", "url": "https://github.com/coopercodes/bmwGLB",
                 "license": "CC BY 4.0", "commercial_use": True,
                 "phase5_role": "re-checked; record already present"},
                {"source_id": "github-khronos-gltf-sample-assets",
                 "url": "https://github.com/KhronosGroup/glTF-Sample-Assets",
                 "license": "per-model README.md read in this run; unknown if not stated",
                 "commercial_use": "only where the model README states a commercial licence",
                 "phase5_role": "generic sample models acquired; never counted as real production vehicles"},
            ],
            "blocked_or_deferred_sources": p4.PHASE4_EXTRA_BLOCKED + p3.BLOCKED_SOURCES,
            "licence_classes": ["commercial_permitted", "non_commercial_only", "restricted", "unknown_or_unverified"],
            "quality_grades": ["A", "B", "C", "D"],
            "reports": [f"GLOBAL_VEHICLE_ASSETS/REPORTS/{name}" for name in p5r.REPORT_FILES],
            "notes": "Phase 5 continues the automatic multi-source discovery and acquisition. Every earlier record, report and release is preserved; generic assets are never counted as real, no incomplete model is marked Complete and X-Ray Ready stays false.",
        }
        write_json(registry_path, registry)
    p3a._mark_stage(cp, "report", detail={"records": len(all_records),
                                           "phase5_records": len(phase5_records),
                                           "missing": len(missing), "thumbnails": thumb_count})
    print(f"Stage K report: {len(all_records)} record(s); {len(phase5_records)} Phase 5; catalog {len(catalog)}; missing {len(missing)}; thumbnails {thumb_count}.")


def _stage_finalize(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    payload = load_json(PHASE5_REPORT_JSON)
    if not isinstance(payload, dict):
        raise SystemExit(f"Phase 5 report JSON missing: {PHASE5_REPORT_JSON}")
    release_url = str(payload.get("release_url") or ("https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)))
    commit_sha = args.commit_sha or os.environ.get("GITHUB_SHA", "")
    browser_check = load_json(BROWSER_CHECK_JSON)
    if not isinstance(browser_check, dict):
        browser_check = None
    p5r.finalize_reports(payload, release_url=release_url, ci_status=args.ci_status,
                         ci_run_url=args.ci_run_url, commit_sha=commit_sha,
                         browser_check=browser_check)
    payload.update({"ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
                     "commit_sha": commit_sha, "release_url": release_url,
                     "phase_complete": bool(args.ci_status == "passed"),
                     "coverage_complete": False, "browser_check": browser_check})
    write_json(PHASE5_REPORT_JSON, payload)
    manifest = p3a._previous_manifest()
    manifest.update({
        "phase5_ci_status": args.ci_status, "phase5_ci_run_url": args.ci_run_url,
        "phase5_commit_sha": commit_sha,
        "phase5_phase_complete": bool(args.ci_status == "passed"),
        "phase5_browser_check": browser_check,
        "validation_status": "passed" if args.ci_status == "passed" else manifest.get("validation_status"),
        "ci_status": args.ci_status,
        "milestone_status": "phase5_ci_validated_with_documented_gaps" if args.ci_status == "passed" else manifest.get("milestone_status"),
    })
    write_json(MANIFEST_FILE, manifest)
    write_json(REPORTS / "global_vehicle_manifest.json", manifest)
    write_json(REPORTS / "global_phase5_run.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "release_url": release_url, "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": commit_sha, "phase_complete": bool(args.ci_status == "passed"),
        "browser_check_status": (browser_check or {}).get("status"),
        "counts": payload.get("counts") or {}, "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    p3a._mark_stage(cp, "finalize", status="completed",
                    detail={"phase_complete": bool(args.ci_status == "passed"), "ci_status": args.ci_status,
                            "browser_check": (browser_check or {}).get("status")})
    print(f"Stage finalize: ci_status={args.ci_status}; phase_complete={bool(args.ci_status == 'passed')}; commit={commit_sha[:12]}")


def _stage_fn(stage: str) -> Any:
    return {
        "discover": _stage_discover, "identify": p3a._stage_identify, "license": p3a._stage_license,
        "acquire": p4a._stage_acquire, "convert": p3a._stage_convert, "dedupe": p4a._stage_dedupe,
        "validate": p3a._stage_validate, "classify": _stage_classify_phase5,
        "index": p3a._stage_index, "release": _stage_release, "report": _stage_report,
        "finalize": _stage_finalize,
    }[stage]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--release-tag", default=p5.DEFAULT_RELEASE_TAG)
    parser.add_argument("--stage", default="all",
                        help="'all' or one/more stages joined by commas: " + ", ".join(STAGE_ORDER))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--force-stage", action="store_true")
    parser.add_argument("--staging-dir", default="/tmp/global_vehicle_phase5_staging")
    parser.add_argument("--max-file-bytes", type=int, default=eng.MAX_FILE_BYTES)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=24)
    parser.add_argument("--skip-dynamic-discovery", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--ci-status", default="pending")
    parser.add_argument("--ci-run-url", default="")
    parser.add_argument("--commit-sha", default=os.environ.get("GITHUB_SHA", ""))
    args = parser.parse_args()
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    Path(args.staging_dir).resolve().mkdir(parents=True, exist_ok=True)
    _configure_reuse()
    stages = STAGE_ORDER if args.stage == "all" else [s.strip() for s in args.stage.split(",") if s.strip()]
    unknown = [s for s in stages if s not in STAGE_ORDER]
    if unknown:
        raise SystemExit("Unknown stage(s): " + ", ".join(unknown) + ". Valid: " + ", ".join(STAGE_ORDER))
    cp = p3a._checkpoint_load(args.release_tag)
    if cp.get("release_tag") != args.release_tag:
        cp = {"schema_version": "1.0", "release_tag": args.release_tag, "stages": {}, "processed": {}, "failed": {}}
        p3a._checkpoint_save(cp)
    print(f"Phase 5 pipeline: release_tag={args.release_tag}; stages={','.join(stages)}; staging={args.staging_dir}; workers={args.workers}")
    for stage in stages:
        if args.resume and not args.force_stage:
            stage_state = (cp.get("stages") or {}).get(stage) or {}
            output = STAGE_OUTPUTS.get(stage)
            if stage_state.get("status") == "completed" and (output is None or output.exists()):
                print(f"Stage {stage}: checkpoint completed; skipping (resume).")
                continue
        _stage_fn(stage)(args, cp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
