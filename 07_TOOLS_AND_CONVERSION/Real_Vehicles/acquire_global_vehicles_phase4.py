#!/usr/bin/env python3
"""Phase 4: autonomous mass global vehicle GLB acquisition campaign.

Reuses the validated Phase 3 stage engine (identify/license/convert/dedupe/
validate/classify/index) with Phase 4 storage paths, and adds bulk-source
discovery, archive extraction, a new release tag (global-vehicle-glb-v4),
preservation of every previous record, and the 10 Phase 4 reports.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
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
import phase4_engine as p4  # noqa: E402
import phase4_reports as p4r  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
MANIFEST_FILE = MANIFESTS / "global_vehicle_manifest.json"
INDEX_FILE = MANIFESTS / "global_vehicle_index.json"
CHECKPOINT_FILE = MANIFESTS / "global_phase4_checkpoint.json"
SNAPSHOT_FILE = MANIFESTS / "global_phase4_previous_manifest.json"
RECON_FILE = MANIFESTS / "global_phase0_reconciliation_phase4.json"
DISCOVERY_FILE = MANIFESTS / "global_phase4_discovery.json"
IDENTIFIED_FILE = MANIFESTS / "global_phase4_candidates.json"
LICENSED_FILE = MANIFESTS / "global_phase4_licensed.json"
DOWNLOADED_FILE = MANIFESTS / "global_phase4_downloaded.json"
ACQUIRED_FILE = MANIFESTS / "global_phase4_acquired.json"
VALIDATED_FILE = MANIFESTS / "global_phase4_validated.json"
CLASSIFIED_FILE = MANIFESTS / "global_phase4_classified.json"
DUPLICATES_FILE = MANIFESTS / "global_phase4_duplicates.json"
CATALOG_CACHE = MANIFESTS / "global_phase2_nhtsa_cache.json"
PHASE4_REPORT_JSON = REPORTS / "global_vehicle_phase4_report.json"
PHASE4_RELEASE_MANIFEST = REPORTS / "global_phase4_release_asset_manifest.json"
PHASE4_UPLOAD_FILES = REPORTS / "global_phase4_release_upload_files.json"
PHASE4_CHECKSUMS = REPORTS / "global_phase4_release_checksums.json"
BROWSER_CHECK_JSON = REPORTS / "global_phase4_browser_check.json"

STAGE_ORDER = ["discover", "identify", "license", "acquire", "convert", "dedupe",
               "validate", "classify", "index", "release", "report", "finalize"]
STAGE_OUTPUTS = {
    "discover": DISCOVERY_FILE, "identify": IDENTIFIED_FILE, "license": LICENSED_FILE,
    "acquire": DOWNLOADED_FILE, "convert": ACQUIRED_FILE, "dedupe": DUPLICATES_FILE,
    "validate": VALIDATED_FILE, "classify": CLASSIFIED_FILE, "index": INDEX_FILE,
    "release": PHASE4_RELEASE_MANIFEST, "report": PHASE4_REPORT_JSON, "finalize": CHECKPOINT_FILE,
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Any:
    return p3.load_json(path)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _configure_phase3_reuse() -> None:
    # Point the proven Phase 3 stage functions at the Phase 4 files and record origin.
    p3.PHASE3_ORIGIN = p4.PHASE4_ORIGIN
    p3.make_record = p4.make_record
    p3.build_global_index_v3 = p4.build_index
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
    p3a.PHASE3_REPORT_JSON = PHASE4_REPORT_JSON
    p3a.PHASE3_RELEASE_MANIFEST = PHASE4_RELEASE_MANIFEST
    p3a.PHASE3_UPLOAD_FILES = PHASE4_UPLOAD_FILES
    p3a.PHASE3_CHECKSUMS = PHASE4_CHECKSUMS
    p3a.MANIFEST_FILE = MANIFEST_FILE
    p3a.INDEX_FILE = INDEX_FILE
    p3a.CATALOG_CACHE = CATALOG_CACHE


def _stage_discover(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    previous = p3a._previous_records()
    base_manifest = p3a._previous_manifest()
    if not SNAPSHOT_FILE.is_file():
        write_json(SNAPSHOT_FILE, base_manifest)
    recon = p3a._initial_reconciliation(base_manifest)
    recon.update({"phase": "phase4_mass_acquisition", "status": "initial_phase4_published_before_acquisition",
                  "previous_manifest_count": len(base_manifest.get("vehicles") or []),
                  "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2", "global-vehicle-glb-v3"]})
    write_json(RECON_FILE, recon)
    known = v1.make_index()
    discovered = p4.collect_raw_discovery(known, previous, args.staging_dir,
                                            include_dynamic=not args.skip_dynamic_discovery)
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(),
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase4.py",
        "previous_record_count": len(previous), "meta": discovered["meta"],
        "sources": discovered["sources"], "candidates": discovered["candidates"],
    }
    write_json(DISCOVERY_FILE, payload)
    p3a._mark_stage(cp, "discover", detail={"raw_candidates": len(discovered["candidates"]),
                                             "sources": len(discovered["sources"]),
                                             "bulk_carros": discovered["meta"].get("bulk_carros_candidates", 0),
                                             "openx_release": discovered["meta"].get("openx_release_candidates", 0)})
    print(f"Stage A discover: {len(discovered['candidates'])} raw candidate(s), {len(discovered['sources'])} source checks; "
          f"carros={discovered['meta'].get('bulk_carros_candidates', 0)}, openx={discovered['meta'].get('openx_release_candidates', 0)}.")


def _download_one_phase4(cand: dict[str, Any], staging: Path, args: argparse.Namespace) -> dict[str, Any]:
    key = p3a._key(cand)
    ext = Path(str(cand.get("original_filename") or cand.get("file_path") or "asset.glb")).suffix.lower() or ".bin"
    raw_path = staging / ("raw_" + p3a._raw_stem(key) + ext)
    url = str(cand.get("download_url") or "")
    data: bytes | None = None
    errors: list[str] = []
    if cand.get("archive_url"):
        archive, archive_error = p4.ensure_archive(staging, str(cand["archive_url"]), timeout=args.timeout,
                                                   max_bytes=max(64 * 1024 * 1024, args.max_file_bytes))
        if archive_error or archive is None:
            errors.append(f"archive download failed: {archive_error or 'empty'}")
        else:
            try:
                with zipfile.ZipFile(archive) as zf:
                    data = zf.read(str(cand.get("archive_entry") or ""))
            except Exception as exc:  # noqa: BLE001
                errors.append(f"archive entry extraction failed: {exc}")
    else:
        for candidate_url in [url] + [str(x) for x in (cand.get("download_url_fallbacks") or []) if x]:
            if not candidate_url:
                continue
            got, error = base.request_bytes(candidate_url, max_bytes=args.max_file_bytes,
                                             timeout=args.timeout, retries=4)
            if error is None and got is not None:
                data = got
                url = candidate_url
                break
            errors.append(f"{candidate_url}: {error or 'empty response'}")
    if data is None:
        return {"ok": False, "rejection": {
            "source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
            "source_name": cand.get("source_name"), "brand": cand.get("brand"),
            "model": cand.get("model"), "download_url": cand.get("download_url"),
            "reason": "download failed: " + "; ".join(errors[:4]),
            "download_status": "download_failed", "validation_status": "rejected",
        }}
    raw_path.write_bytes(data)
    return {"ok": True, "item": {
        "candidate_key": key, "source_id": cand.get("source_id"),
        "source_candidate_id": cand.get("source_candidate_id"),
        "download_url": url, "raw_path": str(raw_path),
        "original_filename": cand.get("original_filename"),
        "file_path": cand.get("file_path"), "source_repo": cand.get("source_repo"),
        "source_branch": cand.get("source_branch"),
        "archive_url": cand.get("archive_url"), "archive_entry": cand.get("archive_entry"),
        "size_bytes": len(data), "sha256": base.sha256_bytes(data),
        "download_status": "downloaded", "downloaded_on": now_iso(),
    }}


def _stage_acquire(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    licensed = p3a._load_stage(LICENSED_FILE, "license")
    staging = Path(args.staging_dir).resolve()
    staging.mkdir(parents=True, exist_ok=True)
    downloaded = load_json(DOWNLOADED_FILE)
    if not isinstance(downloaded, dict):
        downloaded = {"schema_version": "1.0", "items": [], "rejections": [], "raw_bytes": 0}
    items: list[dict[str, Any]] = []
    have: set[str] = set()
    for x in downloaded.get("items") or []:
        if not isinstance(x, dict):
            continue
        raw = Path(str(x.get("raw_path") or ""))
        key = str(x.get("candidate_key") or "")
        if key and raw.is_file():
            items.append(x)
            have.add(key)
    rejections: list[dict[str, Any]] = [x for x in downloaded.get("rejections") or [] if isinstance(x, dict)]
    failed_keys = {str(x.get("source_id")) + "/" + str(x.get("source_candidate_id")) for x in rejections}
    pending: list[dict[str, Any]] = []
    for cand in licensed.get("candidates") or []:
        if not isinstance(cand, dict):
            continue
        key = p3a._key(cand)
        if key in have:
            continue
        if key in failed_keys and not args.retry_failed:
            continue
        pending.append(cand)
    print(f"Stage D acquire: {len(pending)} candidate(s) to download; {len(have)} already downloaded.")
    for start in range(0, len(pending), max(1, args.batch_size)):
        batch = pending[start:start + max(1, args.batch_size)]
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {pool.submit(_download_one_phase4, cand, staging, args): cand for cand in batch}
            for future in as_completed(futures):
                cand = futures[future]
                try:
                    result = future.result()
                except Exception as exc:  # noqa: BLE001
                    result = {"ok": False, "rejection": {
                        "source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                        "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                        "reason": f"download worker error: {exc}",
                        "download_status": "download_failed", "validation_status": "rejected",
                    }}
                if result.get("ok"):
                    item = result["item"]
                    items.append(item)
                    have.add(str(item.get("candidate_key")))
                    solved = (str(item.get("source_id")), str(item.get("source_candidate_id")))
                    rejections = [r for r in rejections
                                  if not (r.get("download_status") == "download_failed"
                                          and (str(r.get("source_id")), str(r.get("source_candidate_id"))) == solved)]
                else:
                    rej = result["rejection"]
                    rejections = [r for r in rejections
                                  if (str(r.get("source_id")), str(r.get("source_candidate_id")))
                                  != (str(rej.get("source_id")), str(rej.get("source_candidate_id")))]
                    rejections.append(rej)
        downloaded.update({"items": items, "rejections": rejections,
                           "raw_bytes": sum(int(x.get("size_bytes") or 0) for x in items),
                           "generated_on": now_iso()})
        write_json(DOWNLOADED_FILE, downloaded)
        print(f"  downloaded {len(items)} total; {len(rejections)} rejection(s) so far.")
    downloaded["items"] = items
    downloaded["rejections"] = rejections
    downloaded["next_raw_download_attempt"] = now_iso()
    write_json(DOWNLOADED_FILE, downloaded)
    p3a._mark_stage(cp, "acquire", detail={"downloaded": len(items), "rejections": len(rejections)})


def _stage_classify_phase4(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    p3a._stage_classify(args, cp)
    doc = load_json(CLASSIFIED_FILE)
    if isinstance(doc, dict):
        changed = False
        for r in doc.get("records") or []:
            if isinstance(r, dict) and r.get("asset_origin") == p4.PHASE4_ORIGIN:
                if r.get("phase") != "phase4_mass_acquisition":
                    r["phase"] = "phase4_mass_acquisition"
                    changed = True
                if not r.get("phase4_quality_grade"):
                    r["phase4_quality_grade"] = p4.phase4_quality_grade(r)
                    changed = True
        if changed:
            write_json(CLASSIFIED_FILE, doc)


def _stage_dedupe(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    previous = p3a._previous_records()
    acquired = p3a._load_stage(ACQUIRED_FILE, "convert")
    known_sources = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    known_shas = {str(r.get("sha256")) for r in previous if r.get("sha256")}
    fresh: list[dict[str, Any]] = []
    already_present = 0
    for r in acquired.get("records") or []:
        if not isinstance(r, dict):
            continue
        key = (str(r.get("source_id")), str(r.get("source_candidate_id")))
        if key in known_sources or str(r.get("sha256") or "") in known_shas:
            # A record already kept in the preserved manifest from an earlier run of this
            # release is not a new duplicate: it stays as it is in the manifest.
            already_present += 1
            continue
        fresh.append(r)
    accepted, new_duplicates, _unused = eng.deduplicate_new_records(previous, fresh)
    acquired["records"] = accepted
    acquired["duplicates"] = new_duplicates
    acquired["already_present_in_manifest"] = already_present
    acquired["generated_on"] = now_iso()
    write_json(ACQUIRED_FILE, acquired)
    write_json(DUPLICATES_FILE, {"schema_version": "1.0", "generated_on": now_iso(),
                                  "count": len(new_duplicates), "duplicates": new_duplicates})
    p3a._mark_stage(cp, "dedupe", detail={"accepted": len(accepted), "duplicates": len(new_duplicates),
                                           "already_present": already_present})
    print(f"Stage F deduplicate: {len(accepted)} new record(s) accepted; {len(new_duplicates)} duplicate(s) rejected; "
          f"{already_present} already present in the manifest.")


def _stage_release(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = p3a._load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    p4_records = [r for r in records if r.get("asset_origin") == p4.PHASE4_ORIGIN
                  and r.get("release_tag") == args.release_tag]

    def asset_entry(r: dict[str, Any]) -> dict[str, Any]:
        return {"asset_name": r.get("release_asset_name") or r.get("filename"),
                "vehicle_id": r.get("vehicle_id"), "sha256": r.get("sha256"),
                "size_bytes": r.get("size_bytes"), "asset_url": r.get("asset_url"),
                "source_id": r.get("source_id"), "release_tag": r.get("release_tag"),
                "filename": r.get("filename"), "asset_origin": r.get("asset_origin")}

    assets: list[dict[str, Any]] = []
    uploads: list[dict[str, Any]] = []
    for r in p4_records:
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
        "note": "New Phase 4 versioned Release; global-vehicle-glb-v3, global-vehicle-glb-v2, global-vehicle-glb-v1 and real-vehicle-glb-v1 are preserved and never overwritten.",
    }
    write_json(PHASE4_RELEASE_MANIFEST, manifest)
    write_json(REPORTS / "global_phase4_release_asset_manifest_v4.json", manifest)
    write_json(PHASE4_UPLOAD_FILES, {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "uploads": uploads, "count": len(uploads),
        "note": "Only Phase 4 records for the new release tag are listed. Previous releases are untouched.",
    })
    write_json(PHASE4_CHECKSUMS, {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "algorithm": "sha256", "count": len(assets),
        "checksums": {str(a.get("asset_name")): a.get("sha256") for a in assets if a.get("asset_name")},
    })
    p3a._mark_stage(cp, "release", detail={"assets": len(assets), "uploads": len(uploads)})
    print(f"Stage J release: {len(assets)} Phase 4 asset(s) for {args.release_tag}; {len(uploads)} upload file(s).")


def _stage_report(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = p3a._load_stage(CLASSIFIED_FILE, "classify")
    all_records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    base_manifest = p3a._previous_manifest()
    base_records = [r for r in base_manifest.get("vehicles") or [] if isinstance(r, dict)]
    phase4_records = [r for r in all_records if r.get("asset_origin") == p4.PHASE4_ORIGIN
                      and r.get("release_tag") == args.release_tag]
    phase4_ids = {str(r.get("vehicle_id")) for r in phase4_records}
    previous_records = [r for r in all_records if str(r.get("vehicle_id")) not in phase4_ids]
    known = v1.make_index()
    catalog, catalog_meta = eng.build_catalog_phase2(known, CATALOG_CACHE)
    _covered, missing = v1.match_catalog_to_assets(catalog, all_records)
    discovery = load_json(DISCOVERY_FILE) or {}
    if not isinstance(discovery, dict):
        discovery = {}
    base_rejected = [r for r in base_manifest.get("rejected") or [] if isinstance(r, dict)]
    base_duplicates = [r for r in base_manifest.get("duplicates") or [] if isinstance(r, dict)]
    phase4_rejections = [r for r in classified.get("rejections") or [] if isinstance(r, dict)]
    duplicates_doc = load_json(DUPLICATES_FILE) or {}
    phase4_duplicates = [d for d in (duplicates_doc.get("duplicates") or []) if isinstance(d, dict)] \
        if isinstance(duplicates_doc, dict) else []
    combined_rejections = p3a._combine_by_key(base_rejected, phase4_rejections,
                                              ("source_id", "source_candidate_id", "reason"))
    combined_duplicates = p3a._combine_by_key(base_duplicates, phase4_duplicates,
                                              ("source_id", "source_candidate_id", "duplicate_of"))
    base_source_health = [s for s in base_manifest.get("source_health") or [] if isinstance(s, dict)]
    phase4_source_health = [s for s in discovery.get("sources") or [] if isinstance(s, dict)]
    source_health = p3a._combine_source_health(base_source_health, phase4_source_health,
                                                phase4_records, phase4_rejections)
    thumb_count = p4.write_phase4_thumbnails(all_records)
    index = p4.build_index(all_records)
    write_json(INDEX_FILE, index)
    write_json(REPORTS / "global_vehicle_index.json", index)
    reconciliation = p3.build_reconciliation(
        {"vehicles": all_records, "counts": base_manifest.get("counts") or {}},
        catalog, missing, base_manifest.get("counts") or {})
    reconciliation.update({
        "status": "full_phase4_reconciliation_published", "phase": "phase4_mass_acquisition",
        "previous_manifest_count": len(base_records),
        "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2", "global-vehicle-glb-v3"],
    })
    reconciliation.setdefault("findings", []).append(
        f"Phase 4 preserves the previous {len(base_records)} records unchanged and adds {len(phase4_records)} new GLB records; "
        "all earlier release tags are preserved and the new release tag is " + args.release_tag + ".")
    write_json(RECON_FILE, reconciliation)
    generation_report = p3.generation_gaps(all_records, catalog, missing)
    release_url = "https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)
    payload = p4r.write_initial_reports(
        args=args, records=all_records, phase4_records=phase4_records,
        previous_records=previous_records, catalog=catalog, missing=missing,
        rejections=combined_rejections, duplicates=combined_duplicates,
        phase4_rejections=phase4_rejections, phase4_duplicates=phase4_duplicates,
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
    # Phase 4 never acquires Phase 3 records; keep the Phase 3 evidence fields and counts
    # exactly as the preserved Phase 3 manifest recorded them.
    base_counts = base_manifest.get("counts") if isinstance(base_manifest.get("counts"), dict) else {}
    manifest_counts = manifest.setdefault("counts", {})
    for key, value in base_counts.items():
        if str(key).startswith("phase3_"):
            manifest_counts[key] = value
    for key in ("phase3_report", "phase3_report_json"):
        manifest[key] = "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase3_report.json"
    for key in ("phase3_ci_status", "phase3_ci_run_url", "phase3_commit_sha", "phase3_phase_complete"):
        if key in base_manifest:
            manifest[key] = base_manifest.get(key)
    manifest_counts["new_acquired_this_run"] = len(phase4_records)
    stats = payload.get("counts") or {}
    manifest.update({
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase4.py",
        "title": "Global Vehicle GLB Acquisition — Phase 4 mass multi-source completion",
        "phase": "phase4_mass_acquisition",
        "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2", "global-vehicle-glb-v3"],
        "phase4_report": PHASE4_REPORT_JSON.as_posix(),
        "phase4_report_json": PHASE4_REPORT_JSON.as_posix(),
        "phase4_ci_status": args.ci_status, "phase4_ci_run_url": args.ci_run_url,
        "phase4_commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase4_phase_complete": bool(args.ci_status == "passed"),
        "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    counts = manifest.setdefault("counts", {})
    counts.update({
        "validated_glb_count": stats.get("validated_glb_count", len(all_records)),
        "real_vehicles_with_glb": stats.get("real_vehicles_with_glb", 0),
        "complete_exterior_production_vehicles": stats.get("complete_exterior_models", 0),
        "partial_production_vehicles": stats.get("partial_models", 0),
        "total_acquired_bytes": stats.get("total_acquired_bytes", 0),
        "total_acquired_bytes_mb": stats.get("total_acquired_bytes_mb", 0),
        "missing_generations": stats.get("missing_generations_count", 0),
        "x_ray_ready_actual": stats.get("x_ray_ready_actual", 0),
        "phase4_new_records": stats.get("phase4_new_records", 0),
        "phase4_new_real_vehicle_models": stats.get("phase4_new_real_vehicles", 0),
        "phase4_new_complete_real_vehicle_models": stats.get("phase4_new_complete_exterior_models", 0),
        "phase4_new_partial_real_vehicle_models": stats.get("phase4_new_partial_models", 0),
        "phase4_new_generic_vehicle_models": stats.get("phase4_new_generic_assets", 0),
        "phase4_new_concept_vehicle_models": stats.get("phase4_new_concept_assets", 0),
        "phase4_new_glb_bytes": stats.get("phase4_new_glb_bytes", 0),
        "phase4_new_brands": len(stats.get("phase4_new_brands") or []),
        "phase4_new_brands_list": stats.get("phase4_new_brands") or [],
        "phase4_new_models": len(stats.get("phase4_new_models") or []),
        "phase4_new_models_list": (stats.get("phase4_new_models") or [])[:500],
        "phase4_new_generations": len(stats.get("phase4_new_generations") or []),
        "phase4_new_generations_list": stats.get("phase4_new_generations") or [],
        "phase4_rejected": stats.get("phase4_rejected", 0),
        "phase4_failed_downloads": stats.get("phase4_failed_downloads", 0),
        "phase4_duplicates": stats.get("phase4_duplicates", 0),
        "phase4_quality_grade_A": stats.get("phase4_quality_grade_counts", {}).get("A", 0),
        "phase4_quality_grade_B": stats.get("phase4_quality_grade_counts", {}).get("B", 0),
        "phase4_quality_grade_C": stats.get("phase4_quality_grade_counts", {}).get("C", 0),
        "phase4_quality_grade_D": stats.get("phase4_quality_grade_counts", {}).get("D", 0),
        "phase4_commercial_allowed": stats.get("phase4_by_license_group", {}).get("COMMERCIAL_ALLOWED", 0),
        "phase4_non_commercial_only": stats.get("phase4_by_license_group", {}).get("NON_COMMERCIAL_ONLY", 0),
        "phase4_unknown_or_unverified": stats.get("phase4_by_license_group", {}).get("UNKNOWN_OR_UNVERIFIED", 0),
    })
    manifest["by_phase4_quality_grade"] = stats.get("all_phase4_quality_grade_counts") or {}
    manifest["reconciliation"] = reconciliation
    manifest["generation_report"] = generation_report
    manifest["phase4_thumbnail_count"] = thumb_count
    deliverables = dict(manifest.get("deliverables") or {})
    deliverables.update({name: f"GLOBAL_VEHICLE_ASSETS/REPORTS/{name}" for name in p4r.REPORT_FILES})
    deliverables.update({
        "phase4_report_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase4_report.json",
        "phase4_release_manifest": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase4_release_asset_manifest.json",
        "phase4_release_upload_files": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase4_release_upload_files.json",
        "phase4_release_checksums": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase4_release_checksums.json",
        "phase4_browser_check": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase4_browser_check.json",
        "phase4_reconciliation": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase0_reconciliation_phase4.json",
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
        "phase4_by_license_group": stats.get("phase4_by_license_group") or {},
        "phase4_by_licence_class": {
            "commercial_permitted": (stats.get("phase4_by_license_group") or {}).get("COMMERCIAL_ALLOWED", 0),
            "non_commercial_only": (stats.get("phase4_by_license_group") or {}).get("NON_COMMERCIAL_ONLY", 0),
            "unknown_or_unverified": (stats.get("phase4_by_license_group") or {}).get("UNKNOWN_OR_UNVERIFIED", 0),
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
    write_json(REPORTS / "global_duplicate_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(combined_duplicates), "duplicates": combined_duplicates,
        "rejected_count": len(combined_rejections),
        "rejected_by_reason": p3a.p2._rejection_reasons(combined_rejections),
    })
    write_json(MANIFESTS / "global_duplicate_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(combined_duplicates), "duplicates": combined_duplicates,
        "rejected_count": len(combined_rejections),
        "rejected_by_reason": p3a.p2._rejection_reasons(combined_rejections),
    })
    write_json(REPORTS / "global_source_health_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
        "http_403_policy": "HTTP 403 is source health evidence, never missing coverage.",
    })
    write_json(MANIFESTS / "global_source_health.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
    })
    payload.update({"release_url": release_url, "phase4_ci_status": args.ci_status,
                    "phase4_ci_run_url": args.ci_run_url,
                    "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
                    "phase4_phase_complete": bool(args.ci_status == "passed"),
                    "remaining_gaps": payload.get("remaining_limitations") or []})
    write_json(PHASE4_REPORT_JSON, payload)
    write_json(REPORTS / "global_phase4_run.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "release_url": release_url, "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase_complete": bool(args.ci_status == "passed"),
        "counts": payload.get("counts") or {}, "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    registry_path = TOOLS / "source_registry.json"
    registry = load_json(registry_path)
    if isinstance(registry, dict):
        registry["phase4_registry"] = {
            "generated_on": manifest["generated_on"], "release_tag": args.release_tag,
            "release_url": release_url,
            "source_families": ["GitHub repository mining", "open game asset mining",
                                "public 3D model archives", "automotive community repositories",
                                "bulk archive discovery"],
            "bulk_sources": [
                {"source_id": "github-pedrosoandre-carros", "url": "https://github.com/pedrosoandre/carros",
                 "declared_models": 532, "declared_bytes": 1883125972,
                 "license": "CC BY 4.0 (one model CC BY-SA 4.0)", "commercial_use": True},
                {"source_id": "github-vevalabs-openx-assets", "url": "https://github.com/vevalabs/openx-assets",
                 "release_tag": (discovery.get("meta") or {}).get("openx_release_candidates") and "openx-assets-glb.zip" or None,
                 "license": "MPL-2.0 unless otherwise noted; portions CC BY 4.0", "commercial_use": True},
                {"source_id": "github-coopercodes-bmwglb", "url": "https://github.com/coopercodes/bmwGLB",
                 "license": "CC BY 4.0", "commercial_use": True},
            ],
            "blocked_or_deferred_sources": p4.PHASE4_EXTRA_BLOCKED,
            "licence_classes": ["commercial_permitted", "non_commercial_only", "restricted", "unknown_or_unverified"],
            "quality_grades": ["A", "B", "C", "D"],
            "reports": [f"GLOBAL_VEHICLE_ASSETS/REPORTS/{name}" for name in p4r.REPORT_FILES],
            "notes": "Phase 4 adds bulk real-vehicle acquisition, archive extraction, Phase 4 quality grades, thumbnail metadata cards and documented failed/deferred sources. Existing records and releases are preserved.",
        }
        write_json(registry_path, registry)
    p3a._mark_stage(cp, "report", detail={"records": len(all_records), "phase4_records": len(phase4_records),
                                           "missing": len(missing), "thumbnails": thumb_count})
    print(f"Stage K report: {len(all_records)} record(s); {len(phase4_records)} Phase 4; catalog {len(catalog)}; missing {len(missing)}; thumbnails {thumb_count}.")


def _stage_finalize(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    payload = load_json(PHASE4_REPORT_JSON)
    if not isinstance(payload, dict):
        raise SystemExit(f"Phase 4 report JSON missing: {PHASE4_REPORT_JSON}")
    release_url = str(payload.get("release_url") or ("https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)))
    commit_sha = args.commit_sha or os.environ.get("GITHUB_SHA", "")
    browser_check = load_json(BROWSER_CHECK_JSON)
    if not isinstance(browser_check, dict):
        browser_check = None
    p4r.finalize_reports(payload, release_url=release_url, ci_status=args.ci_status,
                          ci_run_url=args.ci_run_url, commit_sha=commit_sha, browser_check=browser_check)
    payload.update({"ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
                    "commit_sha": commit_sha, "release_url": release_url,
                    "phase_complete": bool(args.ci_status == "passed"),
                    "coverage_complete": False, "browser_check": browser_check})
    write_json(PHASE4_REPORT_JSON, payload)
    manifest = p3a._previous_manifest()
    manifest.update({
        "phase4_ci_status": args.ci_status, "phase4_ci_run_url": args.ci_run_url,
        "phase4_commit_sha": commit_sha,
        "phase4_phase_complete": bool(args.ci_status == "passed"),
        "phase4_browser_check": browser_check,
        "validation_status": "passed" if args.ci_status == "passed" else manifest.get("validation_status"),
        "ci_status": args.ci_status,
        "milestone_status": "phase4_ci_validated_with_documented_gaps" if args.ci_status == "passed" else manifest.get("milestone_status"),
    })
    write_json(MANIFEST_FILE, manifest)
    write_json(REPORTS / "global_vehicle_manifest.json", manifest)
    write_json(REPORTS / "global_phase4_run.json", {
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
        "acquire": _stage_acquire, "convert": p3a._stage_convert, "dedupe": _stage_dedupe,
        "validate": p3a._stage_validate, "classify": _stage_classify_phase4,
        "index": p3a._stage_index, "release": _stage_release, "report": _stage_report,
        "finalize": _stage_finalize,
    }[stage]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--release-tag", default=p4.DEFAULT_RELEASE_TAG)
    parser.add_argument("--stage", default="all",
                        help="'all' or one/more stages joined by commas: " + ", ".join(STAGE_ORDER))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--force-stage", action="store_true")
    parser.add_argument("--staging-dir", default="/tmp/global_vehicle_phase4_staging")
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
    _configure_phase3_reuse()
    stages = STAGE_ORDER if args.stage == "all" else [s.strip() for s in args.stage.split(",") if s.strip()]
    unknown = [s for s in stages if s not in STAGE_ORDER]
    if unknown:
        raise SystemExit("Unknown stage(s): " + ", ".join(unknown) + ". Valid: " + ", ".join(STAGE_ORDER))
    cp = p3a._checkpoint_load(args.release_tag)
    if cp.get("release_tag") != args.release_tag:
        cp = {"schema_version": "1.0", "release_tag": args.release_tag, "stages": {}, "processed": {}, "failed": {}}
        p3a._checkpoint_save(cp)
    print(f"Phase 4 pipeline: release_tag={args.release_tag}; stages={','.join(stages)}; staging={args.staging_dir}; workers={args.workers}")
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
