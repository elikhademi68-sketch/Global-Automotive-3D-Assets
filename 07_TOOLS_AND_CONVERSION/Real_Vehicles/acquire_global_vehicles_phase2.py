#!/usr/bin/env python3
"""Phase 2: staged, resumable, idempotent global vehicle acquisition.

Stages A–K are independently executable::

    discover identify license acquire convert dedupe validate classify index release report

The previous global manifest (342 records, including the 175 Milestone 2 records)
is never rewritten in place by the pipeline. New Phase 2 assets go to a NEW
versioned GitHub Release (default ``global-vehicle-glb-v2``); the old release
``global-vehicle-glb-v1`` and ``real-vehicle-glb-v1`` are never overwritten.

Only downloaded and validated GLBs are counted. Unknown licensing stays in
``UNKNOWN_OR_UNVERIFIED`` and is never assumed commercial. No placeholder GLB is
created and ``x_ray_ready`` stays false.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import time
import urllib.parse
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

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
BASELINE_MANIFEST = ROOT / "REAL_VEHICLE_ASSETS" / "MANIFESTS" / "real_vehicle_manifest.json"
MANIFEST_FILE = MANIFESTS / "global_vehicle_manifest.json"
INDEX_FILE = MANIFESTS / "global_vehicle_index.json"
CHECKPOINT_FILE = MANIFESTS / "global_phase2_checkpoint.json"
DISCOVERY_FILE = MANIFESTS / "global_phase2_discovery.json"
IDENTIFIED_FILE = MANIFESTS / "global_phase2_candidates.json"
LICENSED_FILE = MANIFESTS / "global_phase2_licensed.json"
DOWNLOADED_FILE = MANIFESTS / "global_phase2_downloaded.json"
ACQUIRED_FILE = MANIFESTS / "global_phase2_acquired.json"
VALIDATED_FILE = MANIFESTS / "global_phase2_validated.json"
CLASSIFIED_FILE = MANIFESTS / "global_phase2_classified.json"
DUPLICATES_FILE = MANIFESTS / "global_phase2_duplicates.json"
SNAPSHOT_FILE = MANIFESTS / "global_phase2_previous_manifest.json"
CATALOG_CACHE = MANIFESTS / "global_phase2_nhtsa_cache.json"
PHASE2_REPORT_JSON = REPORTS / "global_vehicle_phase2_report.json"
PHASE2_REPORT_MD = REPORTS / "GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md"
STAGE_ORDER = ["discover", "identify", "license", "acquire", "convert", "dedupe",
               "validate", "classify", "index", "release", "report", "finalize"]
STAGE_OUTPUTS = {
    "discover": DISCOVERY_FILE, "identify": IDENTIFIED_FILE, "license": LICENSED_FILE,
    "acquire": DOWNLOADED_FILE, "convert": ACQUIRED_FILE, "dedupe": DUPLICATES_FILE,
    "validate": VALIDATED_FILE, "classify": CLASSIFIED_FILE, "index": INDEX_FILE,
    "release": REPORTS / "global_release_asset_manifest.json", "report": MANIFEST_FILE,
    "finalize": PHASE2_REPORT_JSON,
}
OLD_CANDIDATE_NOTES = [
    {"repo": "ArnayG/redline", "status": "discovered_not_acquired",
     "reason": "53 real manufacturer names are JavaScript shape definitions, not exported GLBs; licence not stated and executing JS geometry builders is not a reliable standard-library conversion."},
    {"repo": "iruizsalinas/tevy", "status": "acquired_via_tevy_dev_catalogue",
     "reason": "README says models are CC0 1.0 for any use and assets are published on tevy.dev (not in git); vehicle-like slugs are acquired from the pinned v2 lod0.glb URLs."},
    {"repo": "Touhid-HZ/shooter-asset-library", "status": "acquired_generic_subset",
     "reason": "CC0 library; vehicle-like GLBs are acquired as GENERIC_VEHICLE, never counted as real production vehicles."},
    {"repo": "arnayg-redline-notes", "status": "queue",
     "reason": "Coverage queue item: converting JavaScript car shapes to verified GLBs needs an evidence-preserving converter; remains a documented gap."},
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_json(path: Path, payload: Any) -> None:
    eng.write_json(path, payload)


def write_text(path: Path, text: str) -> None:
    eng.write_text(path, text)


def _key(cand: dict[str, Any]) -> str:
    return f"{cand.get('source_id') or 'source'}/{cand.get('source_candidate_id') or 'candidate'}"


def _raw_stem(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]


def _checkpoint_load(release_tag: str) -> dict[str, Any]:
    doc = load_json(CHECKPOINT_FILE)
    if not isinstance(doc, dict):
        doc = {}
    doc.setdefault("schema_version", "1.0")
    doc.setdefault("release_tag", release_tag)
    doc.setdefault("stages", {})
    doc.setdefault("processed", {})
    doc.setdefault("failed", {})
    return doc


def _checkpoint_save(doc: dict[str, Any]) -> None:
    doc["updated_on"] = now_iso()
    write_json(CHECKPOINT_FILE, doc)


def _mark_stage(cp: dict[str, Any], stage: str, status: str = "completed", detail: object = None) -> None:
    cp.setdefault("stages", {})[stage] = {"status": status, "completed_on": now_iso(), "detail": detail}
    _checkpoint_save(cp)


def _previous_manifest() -> dict[str, Any]:
    manifest = load_json(MANIFEST_FILE)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("vehicles"), list):
        raise SystemExit(f"Previous global manifest missing or invalid: {MANIFEST_FILE}")
    return manifest


def _previous_records() -> list[dict[str, Any]]:
    return [copy.deepcopy(r) for r in _previous_manifest().get("vehicles", []) if isinstance(r, dict)]


def _base_previous_records(release_tag: str) -> list[dict[str, Any]]:
    """Previous records excluding Phase 2 records already acquired for this release.

    This keeps reruns idempotent: the current release's own records are revalidated
    from the acquisition checkpoint instead of being treated as duplicates of the
    previous baseline.
    """
    return [r for r in _previous_records()
            if not (r.get("release_tag") == release_tag
                    and r.get("asset_origin") == "global_expansion_phase2")]


def _load_stage(path: Path, stage: str) -> dict[str, Any]:
    doc = load_json(path)
    if not isinstance(doc, dict):
        raise SystemExit(f"Stage '{stage}' output not found: {path}. Run prerequisites first.")
    return doc


def _stage_discover(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    previous = _previous_records()
    known = v1.make_index()
    discovered = eng.collect_raw_discovery(known, include_dynamic=not args.skip_dynamic_discovery)
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(),
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase2.py",
        "previous_record_count": len(previous),
        "meta": discovered["meta"], "sources": discovered["sources"],
        "candidates": discovered["candidates"],
    }
    write_json(DISCOVERY_FILE, payload)
    _mark_stage(cp, "discover", detail={"raw_candidates": len(discovered["candidates"]),
                                        "sources": len(discovered["sources"])})
    print(f"Stage A discover: {len(discovered['candidates'])} raw candidate(s), "
          f"{len(discovered['sources'])} source adapter check(s).")


def _stage_identify(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    discovery = _load_stage(DISCOVERY_FILE, "discover")
    previous = _previous_records()
    known = v1.make_index()
    existing_sources = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    existing_downloads = {str(r.get("download_url")) for r in previous if r.get("download_url")}
    duplicate_doc = load_json(DUPLICATES_FILE) or {}
    duplicate_records = [x for x in (duplicate_doc.get("duplicates") or []) if isinstance(x, dict)] \
        if isinstance(duplicate_doc, dict) else []
    existing_duplicate_sources = {(str(d.get("source_id")), str(d.get("source_candidate_id")))
                                   for d in duplicate_records}
    existing_duplicate_downloads = {str(d.get("download_url")) for d in duplicate_records if d.get("download_url")}
    seen: set[tuple[str, str]] = set()
    candidates: list[dict[str, Any]] = []
    skipped_existing: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for raw in discovery.get("candidates") or []:
        if not isinstance(raw, dict):
            continue
        cand = eng.normalize_raw_candidate(raw, known)
        if not cand:
            skipped.append({"reason": "missing source name or identity", "raw_source_id": raw.get("source_id")})
            continue
        src_key = (str(cand.get("source_id")), str(cand.get("source_candidate_id")))
        if (src_key in existing_sources or src_key in existing_duplicate_sources
                or str(cand.get("download_url")) in existing_downloads
                or str(cand.get("download_url")) in existing_duplicate_downloads):
            skipped_existing.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                                     "reason": "already present in previous manifest or duplicate report"})
            continue
        if src_key in seen:
            skipped.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                            "reason": "duplicate candidate key in discovery output"})
            continue
        seen.add(src_key)
        if not str(cand.get("download_url") or "").startswith("https://"):
            skipped.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                            "reason": "download_url is not https"})
            continue
        if not str(cand.get("source_url") or "").startswith("https://"):
            skipped.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                            "reason": "source_url is not https"})
            continue
        if not str(cand.get("licence_evidence") or "").strip():
            skipped.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                            "reason": "missing licence evidence"})
            continue
        if not str(cand.get("authenticity_evidence") or "").strip():
            skipped.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                            "reason": "missing authenticity evidence"})
            continue
        if cand.get("file_exists_in_tree") is False:
            skipped.append({"source_id": src_key[0], "source_candidate_id": src_key[1],
                            "reason": "candidate file not found in the repository tree"})
            continue
        candidates.append(cand)
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(),
        "candidates": candidates, "skipped_existing": skipped_existing,
        "skipped": skipped, "counts": {"identified": len(candidates),
                                       "skipped_existing": len(skipped_existing),
                                       "skipped": len(skipped)},
    }
    write_json(IDENTIFIED_FILE, payload)
    _mark_stage(cp, "identify", detail=payload["counts"])
    print(f"Stage B identify: {len(candidates)} new candidate(s); "
          f"{len(skipped_existing)} already present; {len(skipped)} skipped.")


def _stage_license(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    identified = _load_stage(IDENTIFIED_FILE, "identify")
    licensed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for cand in identified.get("candidates") or []:
        if not isinstance(cand, dict):
            continue
        group = eng.license_group_for(cand.get("license_id"), cand.get("licence"))
        if group not in eng.STRICT_LICENSE_GROUPS:
            group = "UNKNOWN_OR_UNVERIFIED"
        if group == "UNKNOWN_OR_UNVERIFIED":
            info = eng.unknown_license_info(cand.get("license_raw_text") or "licence not stated",
                                            cand.get("licence_url") or cand.get("source_url"))
            cand.update({
                "licence": "UNKNOWN", "license_id": None,
                "licence_url": info.get("licence_url"), "license_raw_text": info.get("license_raw_text"),
                "commercial_use_allowed": None, "redistribution_allowed": None,
                "attribution_required": None, "share_alike_required": None,
                "licence_info": info,
            })
        elif group == "NON_COMMERCIAL_ONLY":
            if cand.get("commercial_use_allowed") is not False:
                cand["commercial_use_allowed"] = False
        elif group == "COMMERCIAL_ALLOWED":
            if cand.get("commercial_use_allowed") is not True:
                cand["commercial_use_allowed"] = True
        cand["license_group"] = group
        cand["strict_license_group"] = group
        cand["availability_groups"] = eng.availability_groups_for(
            cand.get("licence"), cand.get("licence_info") if isinstance(cand.get("licence_info"), dict) else {})
        if not str(cand.get("licence_evidence") or "").strip():
            rejected.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                             "reason": "licence evidence empty", "validation_status": "rejected"})
            continue
        licensed.append(cand)
    by_group: dict[str, int] = {}
    for c in licensed:
        by_group[c["license_group"]] = by_group.get(c["license_group"], 0) + 1
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(),
        "candidates": licensed, "rejected": rejected,
        "counts": {"licensed": len(licensed), "rejected": len(rejected),
                   "by_license_group": by_group},
    }
    write_json(LICENSED_FILE, payload)
    _mark_stage(cp, "license", detail=payload["counts"])
    print(f"Stage C licence check: {len(licensed)} licensed candidate(s); "
          f"groups {by_group}; {len(rejected)} rejected.")


def _download_one(cand: dict[str, Any], staging: Path, args: argparse.Namespace) -> dict[str, Any]:
    key = _key(cand)
    ext = Path(str(cand.get("original_filename") or cand.get("file_path") or "asset.glb")).suffix.lower() or ".bin"
    raw_path = staging / ("raw_" + _raw_stem(key) + ext)
    url = str(cand.get("download_url") or "")
    data, error = base.request_bytes(url, max_bytes=args.max_file_bytes, timeout=args.timeout, retries=4)
    if error is not None or data is None:
        return {"ok": False, "key": key, "rejection": {
            "source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
            "source_name": cand.get("source_name"), "brand": cand.get("brand"),
            "model": cand.get("model"), "download_url": url,
            "reason": f"download failed: {error or 'empty response'}",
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
        "size_bytes": len(data), "sha256": base.sha256_bytes(data),
        "download_status": "downloaded", "downloaded_on": now_iso(),
    }}


def _stage_acquire(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    licensed = _load_stage(LICENSED_FILE, "license")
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
        key = _key(cand)
        if key in have:
            continue
        if key in failed_keys and not args.retry_failed:
            continue
        pending.append(cand)
    print(f"Stage D acquire: {len(pending)} candidate(s) to download; "
          f"{len(have)} already downloaded.")
    for start in range(0, len(pending), max(1, args.batch_size)):
        batch = pending[start:start + max(1, args.batch_size)]
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {pool.submit(_download_one, cand, staging, args): cand for cand in batch}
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
                    # A previous download failure that has now succeeded is no longer a rejection.
                    solved = (str(item.get("source_id")), str(item.get("source_candidate_id")))
                    rejections = [r for r in rejections
                                  if not (r.get("download_status") == "download_failed"
                                          and (str(r.get("source_id")), str(r.get("source_candidate_id"))) == solved)]
                else:
                    rejections.append(result["rejection"])
        downloaded.update({"items": items, "rejections": rejections,
                           "raw_bytes": sum(int(x.get("size_bytes") or 0) for x in items),
                           "generated_on": now_iso()})
        write_json(DOWNLOADED_FILE, downloaded)
        print(f"  downloaded {len(items)} total; {len(rejections)} rejection(s) so far.")
    downloaded["items"] = items
    downloaded["rejections"] = rejections
    downloaded["next_raw_download_attempt"] = now_iso()
    write_json(DOWNLOADED_FILE, downloaded)
    _mark_stage(cp, "acquire", detail={"downloaded": len(items), "rejections": len(rejections)})


def _fetch_external(url: str, args: argparse.Namespace) -> tuple[bytes | None, str | None]:
    return base.request_bytes(url, max_bytes=args.max_file_bytes, timeout=args.timeout, retries=3)


def _record_asset_id_set(records: list[dict[str, Any]]) -> tuple[set[str], set[str], set[str]]:
    return ({str(r.get("asset_id")) for r in records if r.get("asset_id")},
            {str(r.get("vehicle_id")) for r in records if r.get("vehicle_id")},
            {str(r.get("filename")) for r in records if r.get("filename")})


def _stage_convert(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    licensed = _load_stage(LICENSED_FILE, "license")
    downloaded = _load_stage(DOWNLOADED_FILE, "acquire")
    acquired = load_json(ACQUIRED_FILE)
    if not isinstance(acquired, dict):
        acquired = {"schema_version": "1.0", "records": [], "rejections": []}
    records: list[dict[str, Any]] = [x for x in acquired.get("records") or [] if isinstance(x, dict)]
    downloaded_keys = {str(x.get("candidate_key")) for x in downloaded.get("items") or []
                       if isinstance(x, dict) and x.get("candidate_key")}
    record_keys = {str(r.get("source_id")) + "/" + str(r.get("source_candidate_id")) for r in records}
    # Preserve earlier conversion/validation rejections, but drop stale download
    # failures whose candidate is now downloaded or already in the registry.
    rejections: list[dict[str, Any]] = []
    for rej in acquired.get("rejections") or []:
        if not isinstance(rej, dict):
            continue
        key = str(rej.get("source_id")) + "/" + str(rej.get("source_candidate_id"))
        if rej.get("download_status") == "download_failed" and (key in downloaded_keys or key in record_keys):
            continue
        rejections.append(rej)
    seen_rej = {(str(x.get("source_id")), str(x.get("source_candidate_id"))) for x in rejections}
    for rej in downloaded.get("rejections") or []:
        if not isinstance(rej, dict):
            continue
        key = (str(rej.get("source_id")), str(rej.get("source_candidate_id")))
        if key in seen_rej:
            continue
        if rej.get("download_status") == "download_failed" and (
                str(rej.get("source_id")) + "/" + str(rej.get("source_candidate_id"))) in record_keys:
            continue
        rejections.append(rej)
        seen_rej.add(key)
    previous = _base_previous_records(args.release_tag)
    used_asset_ids, used_vehicle_ids, used_filenames = _record_asset_id_set(previous + records)
    by_key = {str(c.get("source_id")) + "/" + str(c.get("source_candidate_id")): c
              for c in licensed.get("candidates") or [] if isinstance(c, dict)}
    done_keys = {str(r.get("source_id")) + "/" + str(r.get("source_candidate_id")) for r in records}
    to_convert = []
    for item in downloaded.get("items") or []:
        if not isinstance(item, dict):
            continue
        key = str(item.get("candidate_key") or "")
        if key in done_keys or key not in by_key:
            continue
        to_convert.append((item, by_key[key]))
    staging = Path(args.staging_dir).resolve()
    staging.mkdir(parents=True, exist_ok=True)
    print(f"Stage E convert: {len(to_convert)} downloaded candidate(s) to convert and validate.")
    for start in range(0, len(to_convert), max(1, args.batch_size)):
        batch = to_convert[start:start + max(1, args.batch_size)]
        for item, cand in batch:
            key = str(item.get("candidate_key") or _key(cand))
            raw_path = Path(str(item.get("raw_path") or ""))
            if not raw_path.is_file():
                rejections.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                                   "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                                   "reason": "downloaded raw file is missing", "download_status": "downloaded_then_rejected",
                                   "validation_status": "rejected"})
                continue
            raw = raw_path.read_bytes()
            if base.sha256_bytes(raw) != str(item.get("sha256") or ""):
                rejections.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                                   "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                                   "reason": "raw file SHA-256 changed after download", "download_status": "downloaded_then_rejected",
                                   "validation_status": "rejected"})
                continue
            try:
                glb_bytes, conversion_status = eng.convert_source_to_glb(
                    raw, str(item.get("original_filename") or cand.get("original_filename") or ""),
                    str(cand.get("source_repo") or ""), str(cand.get("source_branch") or "main"),
                    str(cand.get("file_path") or ""),
                    lambda url: _fetch_external(url, args),
                )
            except Exception as exc:  # noqa: BLE001
                rejections.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                                   "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                                   "reason": f"conversion failed: {exc}", "download_status": "downloaded_then_rejected",
                                   "validation_status": "rejected"})
                continue
            glb = base.parse_glb_bytes(glb_bytes, f"{cand.get('brand')} {cand.get('model')}")
            if not glb.valid or glb.meshes == 0 or glb.triangles <= 0:
                rejections.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                                   "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                                   "sha256": base.sha256_bytes(glb_bytes), "size_bytes": len(glb_bytes),
                                   "reason": "GLB validation failed: " + "; ".join((glb.errors or [])[:3]),
                                   "glb_errors": glb.errors, "download_status": "downloaded_then_rejected",
                                   "validation_status": "rejected"})
                continue
            glb_path = staging / ("glb_" + _raw_stem(key) + ".glb")
            glb_path.write_bytes(glb_bytes)
            record = eng.make_record(glb_bytes, glb, cand, glb_path, args.release_tag,
                                     used_asset_ids, used_vehicle_ids, used_filenames, conversion_status)
            record["_raw_download_sha256"] = item.get("sha256")
            records.append(record)
        acquired.update({"records": records, "rejections": rejections, "generated_on": now_iso()})
        write_json(ACQUIRED_FILE, acquired)
        print(f"  converted/validated {len(records)} record(s); {len(rejections)} rejection(s) so far.")
    acquired["records"] = records
    acquired["rejections"] = rejections
    write_json(ACQUIRED_FILE, acquired)
    _mark_stage(cp, "convert", detail={"records": len(records), "rejections": len(rejections)})


def _stage_dedupe(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    previous = _base_previous_records(args.release_tag)
    acquired = _load_stage(ACQUIRED_FILE, "convert")
    existing_duplicates = [x for x in acquired.get("duplicates") or [] if isinstance(x, dict)]
    accepted, new_duplicates, _unused = eng.deduplicate_new_records(previous, acquired.get("records") or [])
    accepted_ids = {str(r.get("vehicle_id")) for r in previous + accepted}
    # Keep only valid earlier duplicate rejections: the rejected record must not
    # already be accepted and its canonical record must still be in the registry.
    valid_existing = [d for d in existing_duplicates
                      if str(d.get("vehicle_id")) not in accepted_ids
                      and str(d.get("duplicate_of")) in accepted_ids]
    duplicates_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for item in valid_existing + new_duplicates:
        key = (str(item.get("source_id")), str(item.get("source_candidate_id")),
               str(item.get("sha256") or item.get("duplicate_of")))
        duplicates_by_key.setdefault(key, item)
    duplicates = list(duplicates_by_key.values())
    acquired["records"] = accepted
    acquired["duplicates"] = duplicates
    acquired["generated_on"] = now_iso()
    write_json(ACQUIRED_FILE, acquired)
    write_json(DUPLICATES_FILE, {"schema_version": "1.0", "generated_on": now_iso(),
                                 "count": len(duplicates), "duplicates": duplicates})
    _mark_stage(cp, "dedupe", detail={"accepted": len(accepted), "duplicates": len(duplicates)})
    print(f"Stage F deduplicate: {len(accepted)} new record(s) accepted; {len(duplicates)} duplicate(s) rejected.")


def _resolve_glb(record: dict[str, Any], args: argparse.Namespace) -> tuple[bytes | None, str | None]:
    path = Path(str(record.get("_staging_glb") or ""))
    if path.is_file():
        data = path.read_bytes()
        if base.sha256_bytes(data) == str(record.get("sha256") or ""):
            return data, None
    url = str(record.get("download_url") or "")
    if not url:
        return None, "staging GLB missing and no download_url recorded"
    raw, error = base.request_bytes(url, max_bytes=args.max_file_bytes, timeout=args.timeout, retries=3)
    if error is not None or raw is None:
        return None, f"could not re-download GLB: {error or 'empty'}"
    try:
        glb_bytes, _status = eng.convert_source_to_glb(
            raw, str(record.get("original_filename") or record.get("filename") or ""),
            str(record.get("source_repo") or ""), str(record.get("source_branch") or "main"),
            str(record.get("original_file") or ""),
            lambda link: _fetch_external(link, args),
        )
    except Exception as exc:  # noqa: BLE001
        return None, f"could not re-convert GLB: {exc}"
    if base.sha256_bytes(glb_bytes) != str(record.get("sha256") or ""):
        return None, "re-downloaded/re-converted GLB SHA-256 differs from the acquired record"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(glb_bytes)
    return glb_bytes, None


def _stage_validate(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    acquired = _load_stage(ACQUIRED_FILE, "convert")
    records: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = [x for x in acquired.get("rejections") or [] if isinstance(x, dict)]
    for record in acquired.get("records") or []:
        if not isinstance(record, dict):
            continue
        glb_bytes, error = _resolve_glb(record, args)
        if error or glb_bytes is None:
            rejections.append({"source_id": record.get("source_id"), "source_candidate_id": record.get("source_candidate_id"),
                               "source_name": record.get("source_name"), "vehicle_id": record.get("vehicle_id"),
                               "reason": f"GLB integrity re-check failed: {error}",
                               "download_status": "downloaded_then_rejected", "validation_status": "rejected"})
            continue
        glb = base.parse_glb_bytes(glb_bytes, f"{record.get('brand')} {record.get('model')}")
        if not glb.valid or glb.meshes == 0 or glb.triangles <= 0:
            rejections.append({"source_id": record.get("source_id"), "source_candidate_id": record.get("source_candidate_id"),
                               "source_name": record.get("source_name"), "vehicle_id": record.get("vehicle_id"),
                               "reason": "GLB failed second validation: " + "; ".join((glb.errors or [])[:3]),
                               "download_status": "downloaded_then_rejected", "validation_status": "rejected"})
            continue
        metrics = base.bbox_metrics(glb.bounds_min, glb.bounds_max)
        checks = eng.strict_complete_checks(glb, metrics, len(glb_bytes))
        strict_all = eng.all_checks_true(checks)
        grade = eng.quality_grade(glb, checks, strict_all)
        record.update({
            "sha256": base.sha256_bytes(glb_bytes), "size_bytes": len(glb_bytes),
            "vertex_count": glb.vertices, "triangle_count": glb.triangles, "mesh_count": glb.meshes,
            "primitive_count": glb.primitives, "node_count": glb.nodes, "material_count": glb.materials,
            "texture_count": glb.textures, "image_count": glb.images,
            "texture_available": bool(glb.textures > 0 or glb.images > 0),
            "mesh_names_sample": glb.parts[:40], "part_groups_present": base.detect_parts(glb.parts),
            "glb_errors": glb.errors, "glb_warnings": glb.warnings[:30],
            "bounding_box": metrics, "bounding_box_m": metrics["dimensions_m"],
            "strict_complete_checks": checks, "quality_grade": grade,
            "visual_quality": eng.visual_quality_summary(glb, checks, grade),
            "validation_status": "valid", "geometry_valid": True,
            "partial_reasons": [k for k, v in checks.items() if isinstance(v, bool) and not v]
            if record.get("real_production_vehicle") is True and not strict_all else [],
            "x_ray_ready": False, "x_ray_status": "not_ready: interior/mechanical parts are not separated in Phase 2",
            "glb_report": {
                "valid": glb.valid, "gltf_version": glb.gltf_version, "generator": glb.generator,
                "extensions_used": glb.extensions_used, "extensions_required": glb.extensions_required,
                "scenes": glb.scenes, "nodes": glb.nodes, "meshes": glb.meshes,
                "primitives": glb.primitives, "materials": glb.materials, "textures": glb.textures,
                "images": glb.images, "vertices": glb.vertices, "triangles": glb.triangles,
                "embedded_binary_chunk": glb.embedded_binary_chunk,
            },
        })
        records.append(record)
    payload = {"schema_version": "1.0", "generated_on": now_iso(), "records": records,
               "rejections": rejections,
               "counts": {"validated": len(records), "rejected": len(rejections),
                          "verified_bytes": sum(int(r.get("size_bytes") or 0) for r in records)}}
    write_json(VALIDATED_FILE, payload)
    _mark_stage(cp, "validate", detail=payload["counts"])
    print(f"Stage G validate: {len(records)} GLB(s) re-verified; {len(rejections)} rejection(s); "
          f"{payload['counts']['verified_bytes']} bytes.")


def _stage_classify(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    validated = _load_stage(VALIDATED_FILE, "validate")
    previous = _base_previous_records(args.release_tag)
    new_records = [copy.deepcopy(r) for r in validated.get("records") or [] if isinstance(r, dict)]
    for r in new_records:
        is_real = r.get("real_production_vehicle") is True
        is_concept = r.get("global_classification") == "CONCEPT_VEHICLE"
        checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
        strict_all = eng.all_checks_true(checks)
        if is_concept:
            primary = "CONCEPT_VEHICLE"
        elif not is_real:
            primary = "GENERIC_VEHICLE"
        else:
            primary = "COMPLETE_REAL_VEHICLE" if strict_all else "PARTIAL_REAL_VEHICLE"
        tags = [primary]
        if is_real and int(r.get("triangle_count") or 0) <= v1.LOW_POLY_MAX_TRIANGLES:
            tags.append("LOW_POLY_REAL_VEHICLE")
        if r.get("source_id") in v1.GAME_READY_SOURCE_IDS:
            tags.append("GAME_READY_VEHICLE")
        r["classification"] = primary
        r["global_classification"] = primary
        r["classifications"] = tags
        r["complete_validation"] = {
            "applicable": bool(is_real), "all_checks_passed": bool(is_real and strict_all),
            "checks": checks,
            "note": "Phase 2 strict geometry/part/texture validation." if is_real
            else "Not a real production vehicle; strict Complete validation is not applicable.",
        }
        r["license_group"] = eng.license_group_for(r.get("license_id"), r.get("licence"))
        r["strict_license_group"] = r["license_group"]
        r["availability_groups"] = eng.availability_groups_for(
            r.get("licence"), r.get("licence_info") if isinstance(r.get("licence_info"), dict) else
            {"license_id": r.get("license_id"), "commercial_use_allowed": r.get("commercial_use_allowed"),
             "attribution_required": r.get("attribution_required"), "share_alike_required": r.get("share_alike_required")})
        r["x_ray_ready"] = False
    merged_previous: list[dict[str, Any]] = []
    for r in previous:
        rec = copy.deepcopy(r)
        rec["license_group"] = eng.license_group_for(rec.get("license_id") or None, rec.get("licence"))
        rec["strict_license_group"] = rec["license_group"]
        if not rec.get("license_group"):
            rec["license_group"] = "UNKNOWN_OR_UNVERIFIED"
        if "x_ray_ready" not in rec:
            rec["x_ray_ready"] = False
        rec.setdefault("quality_grade", "not_scored_legacy")
        rec.setdefault("complete_validation", {
            "applicable": rec.get("real_production_vehicle") is True, "all_checks_passed": None,
            "checks": {}, "note": "Legacy v1 classification preserved; not re-scored with Phase 2 strict checks.",
        })
        rec["phase"] = rec.get("phase") or ("milestone_2" if rec.get("asset_origin") == "existing_milestone_2" else "global_v1")
        merged_previous.append(rec)
    all_records = merged_previous + new_records
    payload = {"schema_version": "1.0", "generated_on": now_iso(),
               "records": all_records, "rejections": validated.get("rejections") or [],
               "previous_count": len(previous), "new_count": len(new_records)}
    write_json(CLASSIFIED_FILE, payload)
    _mark_stage(cp, "classify", detail={"previous": len(previous), "new": len(new_records),
                                        "total": len(all_records)})
    print(f"Stage H classify: {len(all_records)} total record(s); {len(new_records)} Phase 2 record(s).")


def build_global_index_v2(records: list[dict[str, Any]]) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for r in records:
        classification = r.get("global_classification") or r.get("classification")
        groups = r.get("availability_groups") or eng.availability_groups_for(
            r.get("licence"), {"license_id": r.get("license_id"),
                               "commercial_use_allowed": r.get("commercial_use_allowed"),
                               "attribution_required": r.get("attribution_required"),
                               "share_alike_required": r.get("share_alike_required")})
        year = r.get("year")
        model_years = r.get("model_years") or (str(year) if year is not None else None)
        licence_group = r.get("license_group") or eng.license_group_for(r.get("license_id"), r.get("licence"))
        strict_complete = bool((r.get("complete_validation") or {}).get("all_checks_passed")) \
            if isinstance(r.get("complete_validation"), dict) else False
        glb = {
            "file": r.get("local_path") or r.get("expected_local_path"),
            "local_path": r.get("local_path"), "asset_url": r.get("asset_url"),
            "licence": r.get("licence"), "licence_basis": "registered_source_licence_evidence",
            "licence_url": r.get("licence_url"), "licence_group": licence_group,
            "sha256": r.get("sha256"), "bytes": r.get("size_bytes"),
            "nodes": r.get("node_count"), "meshes": r.get("mesh_count"),
            "triangles": r.get("triangle_count"), "source": r.get("source_id"),
            "source_url": r.get("source_url"), "source_page": r.get("source_page") or r.get("source_url"),
            "asset_id": r.get("asset_id"), "match_kind": "source_catalog_real_brand" if r.get("real_production_vehicle") else "generic_or_concept_source",
            "classification": classification, "x_ray_ready": False,
            "quality_grade": r.get("quality_grade"), "strict_complete": strict_complete,
            "quality_class": r.get("quality_class"), "x_ray_score": r.get("x_ray_score"),
            "x_ray_stage": r.get("x_ray_stage"),
        }
        entries.append({
            "vehicle_id": r.get("vehicle_id"), "asset_id": r.get("asset_id"),
            "manufacturer": r.get("brand"), "brand": r.get("brand"), "model": r.get("model"),
            "generation": r.get("generation") or r.get("year_label") or "UNSPECIFIED",
            "variant": r.get("variant"),
            "model_years": model_years, "year": year,
            "body_style": r.get("body_style"), "category": r.get("vehicle_category") or r.get("category"),
            "category_folder": r.get("category_folder"),
            "fuel": "Electric / Hybrid" if r.get("category_folder") == "ELECTRIC_HYBRID" else "Not stated",
            "country": r.get("country"), "region": "Global", "catalog_vehicle": False,
            "availability": "glb_only", "images": [], "glb": glb,
            "metadata_path": r.get("metadata_path"), "detail_path": r.get("garage_detail_path"),
            "directory": r.get("storage_folder") or r.get("category_folder"),
            "name": r.get("vehicle_name") or f"{r.get('brand')} {r.get('model')}",
            "license": r.get("licence"), "licence": r.get("licence"), "license_id": r.get("license_id"),
            "license_group": licence_group, "strict_license_group": licence_group,
            "local_path": r.get("local_path"), "asset_url": r.get("asset_url"),
            "triangle_count": r.get("triangle_count"), "polygon_count": r.get("triangle_count"),
            "mesh_count": r.get("mesh_count"), "material_count": r.get("material_count"),
            "texture_count": r.get("texture_count"), "quality_grade": r.get("quality_grade"),
            "quality_class": r.get("quality_class"), "x_ray_score": r.get("x_ray_score"),
            "x_ray_stage": r.get("x_ray_stage"),
            "strict_complete": strict_complete,
            "strict_complete_checks": r.get("strict_complete_checks", {}),
            "complete_validation": r.get("complete_validation", {}),
            "license_url": r.get("licence_url"), "source_url": r.get("source_url"),
            "author": r.get("author"), "credit": r.get("credit"),
            "licence_evidence": r.get("licence_evidence"),
            "authenticity_evidence": r.get("authenticity_evidence"),
            "supported_feature_count": 0, "compatibility_score": 5,
            "thumbnail_path": r.get("thumbnail_path"), "thumbnail_url": r.get("thumbnail_url"),
            "classification": classification, "global_classification": classification,
            "classifications": r.get("classifications", [classification]),
            "availability_groups": groups,
            "source_id": r.get("source_id"),
            "x_ray_ready": False, "market_tags": r.get("markets", []),
            "asset_origin": r.get("asset_origin"), "phase": r.get("phase"),
        })
    entries.sort(key=lambda x: (str(x.get("brand") or ""), str(x.get("model") or ""), str(x.get("year") or "")))
    return {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase2.py",
        "note": "Combined global real + generic/concept vehicle index for Phase 2. Viewer and Garage read this index. X-Ray Ready is false everywhere.",
        "counts": {
            "vehicles": len(entries),
            "real": sum(1 for r in records if r.get("real_production_vehicle") is True),
            "complete_real": sum(1 for r in records if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"),
            "partial_real": sum(1 for r in records if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"),
            "generic": sum(1 for r in records if r.get("global_classification") == "GENERIC_VEHICLE"),
            "concept": sum(1 for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"),
            "commercial_allowed": sum(1 for e in entries if e.get("license_group") == "COMMERCIAL_ALLOWED"),
            "non_commercial_only": sum(1 for e in entries if e.get("license_group") == "NON_COMMERCIAL_ONLY"),
            "unknown_or_unverified": sum(1 for e in entries if e.get("license_group") == "UNKNOWN_OR_UNVERIFIED"),
            "x_ray_ready": 0,
        },
        "vehicles": entries,
    }


def _stage_index(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = _load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    index = build_global_index_v2(records)
    write_json(INDEX_FILE, index)
    write_json(REPORTS / "global_vehicle_index.json", index)
    _mark_stage(cp, "index", detail=index["counts"])
    print(f"Stage I index: {len(records)} vehicle(s) indexed for Viewer/Garage.")


def _stage_release(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = _load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    v1_tag = "global-vehicle-glb-v1"

    def asset_entry(r: dict[str, Any]) -> dict[str, Any]:
        return {"asset_name": r.get("release_asset_name") or r.get("filename"),
                "vehicle_id": r.get("vehicle_id"), "sha256": r.get("sha256"),
                "size_bytes": r.get("size_bytes"), "asset_url": r.get("asset_url"),
                "source_id": r.get("source_id"), "release_tag": r.get("release_tag")}

    v1_assets = [asset_entry(r) for r in records if r.get("release_tag") == v1_tag
                 and (r.get("release_asset_name") or r.get("filename"))]
    v2_assets = []
    uploads = []
    for r in records:
        if r.get("release_tag") != args.release_tag:
            continue
        name = r.get("release_asset_name") or r.get("filename")
        if not name:
            continue
        v2_assets.append(asset_entry(r))
        staging_path = Path(str(r.get("_staging_glb") or ""))
        if staging_path.is_file():
            uploads.append({"asset_name": name, "path": str(staging_path.resolve()),
                            "sha256": r.get("sha256"), "vehicle_id": r.get("vehicle_id"),
                            "source_id": r.get("source_id")})
    v1_doc = {"schema_version": "1.0", "generated_on": now_iso(), "release_tag": v1_tag,
              "count": len(v1_assets), "assets": v1_assets}
    v2_doc = {"schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
              "count": len(v2_assets), "assets": v2_assets,
              "checksum_algorithm": "sha256", "note": "New versioned Phase 2 Release; previous release assets are not overwritten."}
    write_json(REPORTS / "global_release_asset_manifest_v1.json", v1_doc)
    write_json(REPORTS / "global_release_asset_manifest_v2.json", v2_doc)
    write_json(REPORTS / "global_release_asset_manifest.json", v2_doc)
    write_json(REPORTS / "global_release_upload_files.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "uploads": uploads, "count": len(uploads), "repaired_asset_names": [],
        "note": "Only records for the new release tag are listed; old real-vehicle-glb-v1 and global-vehicle-glb-v1 assets are untouched.",
    })
    write_json(REPORTS / "global_release_checksums.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "algorithm": "sha256", "count": len(v2_assets),
        "checksums": {str(a.get("asset_name")): a.get("sha256") for a in v2_assets if a.get("asset_name")},
    })
    _mark_stage(cp, "release", detail={"v1_assets": len(v1_assets), "v2_assets": len(v2_assets),
                                       "uploads": len(uploads)})
    print(f"Stage J release: {len(v2_assets)} asset(s) for {args.release_tag}; "
          f"{len(v1_assets)} v1 asset(s) preserved; {len(uploads)} upload file(s).")


def _source_health(records: list[dict[str, Any]], discovery: dict[str, Any], catalog_meta: dict[str, Any],
                   rejections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    acquired_by_source: dict[str, int] = {}
    rejected_by_source: dict[str, int] = {}
    for r in records:
        sid = str(r.get("source_id") or "unknown")
        acquired_by_source[sid] = acquired_by_source.get(sid, 0) + 1
    for r in rejections:
        sid = str(r.get("source_id") or "unknown")
        rejected_by_source[sid] = rejected_by_source.get(sid, 0) + 1
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for src in discovery.get("sources") or []:
        if not isinstance(src, dict):
            continue
        sid = str(src.get("source_id") or src.get("repo") or "unknown")
        if sid in seen:
            continue
        seen.add(sid)
        errors = [x for x in (src.get("error"), src.get("tree_error"), src.get("repo_meta_error")) if x]
        evidence_text = " ".join(str(x) for x in errors)
        http_403 = "403" in evidence_text
        candidates = int(src.get("candidates") or 0)
        acquired = acquired_by_source.get(sid, 0)
        status = "ok" if not errors else "degraded"
        if http_403:
            status = "degraded_rate_limited"
        if not errors and candidates and acquired == 0 and sid not in ITERATED_SOURCE_IDS_HINT:
            status = "ok_candidate_only"
        entries.append({
            "source_id": sid, "repo": src.get("repo") or src.get("url") or sid,
            "url": src.get("url"), "kind": src.get("kind"),
            "health_status": status, "errors": errors,
            "http_403_observed": http_403, "treated_as_missing": False,
            "license_status": src.get("license_status", "unknown"),
            "license_evidence": src.get("license_evidence") or src.get("evidence"),
            "candidates_found": candidates, "acquired_models": acquired,
            "rejected": rejected_by_source.get(sid, 0),
            "checked_on": src.get("checked_on") or now_iso(),
            "rate_limit_policy": "retry with backoff, response cache; 403 recorded and never counted as missing coverage",
        })
    # NHTSA vPIC is a catalog source, not an asset download source.
    nhtsa_errors = catalog_meta.get("nhtsa_errors") or []
    entries.append({
        "source_id": "nhtsa_vpic", "repo": "nhtsa_vpic", "url": "https://vpic.nhtsa.dot.gov/api/",
        "kind": "catalog_only_source", "health_status": "degraded" if nhtsa_errors else "ok",
        "errors": nhtsa_errors[:40], "http_403_observed": bool(catalog_meta.get("http_403_observed")),
        "treated_as_missing": False, "license_status": "public_government_data",
        "license_evidence": "NHTSA vPIC API is used for vehicle catalog metadata only; HTTP 403 is a source-health error, not missing coverage.",
        "candidates_found": int(catalog_meta.get("entries") or 0), "acquired_models": 0,
        "rejected": 0, "checked_on": now_iso(),
        "rate_limit_policy": "persistent response cache, retries and backoff; 403 never treated as missing vehicle evidence",
        "cache_stats": catalog_meta.get("cache_stats") or {},
    })
    for sid, count in acquired_by_source.items():
        if sid not in seen:
            entries.append({
                "source_id": sid, "repo": sid, "url": "", "kind": "existing_manifest_source",
                "health_status": "ok", "errors": [], "http_403_observed": False, "treated_as_missing": False,
                "license_status": "per_record_evidence", "license_evidence": "Record-level licence evidence preserved from the previous manifest.",
                "candidates_found": count, "acquired_models": count, "rejected": 0,
                "checked_on": now_iso(), "rate_limit_policy": "not applicable (already acquired)",
            })
    return entries


ITERATED_SOURCE_IDS_HINT = {"ibnuyahya-pack1", "ibnuyahya-pack2", "ahnuchen-auto-atlas",
                            "kayquer-rally-cars", "cadusr-obd-car-models", "arnayg-redline"}


def _candidate_notes(records: list[dict[str, Any]], discovery: dict[str, Any]) -> list[dict[str, Any]]:
    notes = list(OLD_CANDIDATE_NOTES)
    notes.append({"repo": "tevy-dev", "status": "discovered_and_acquired_subset",
                  "reason": "All models are CC0 1.0; vehicle-like slugs from the sitemap are acquired with pinned v2 lod0.glb URLs; generic, not real."})
    notes.append({"repo": "KhronosGroup/glTF-Sample-Assets", "status": "acquired_single_generic_asset",
                  "reason": "ToyCar model files are CC0-1.0 per Models/ToyCar/LICENSE.md; generic toy car, not real."})
    notes.append({"repo": "github dynamic discovery", "status": "queue",
                  "reason": "Additional repositories discovered through GitHub search are queued and acquired only when license and vehicle evidence pass; coverage queue remains open."})
    return notes


def _by_real(records: list[dict[str, Any]], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in records:
        if r.get("real_production_vehicle") is not True:
            continue
        value = r.get(key)
        if value is None or value == "":
            continue
        out[str(value)] = out.get(str(value), 0) + 1
    return dict(sorted(out.items()))


def _by_all(records: list[dict[str, Any]], getter: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in records:
        for value in getter(r):
            if value is None or value == "":
                continue
            out[str(value)] = out.get(str(value), 0) + 1
    return dict(sorted(out.items()))


def _write_reports(records: list[dict[str, Any]], previous: list[dict[str, Any]],
                   catalog: list[dict[str, Any]], missing: list[dict[str, Any]],
                   rejections: list[dict[str, Any]], duplicates: list[dict[str, Any]],
                   discovery: dict[str, Any], catalog_meta: dict[str, Any],
                   source_health: list[dict[str, Any]], args: argparse.Namespace) -> dict[str, Any]:
    previous_counts = {}
    snapshot = load_json(SNAPSHOT_FILE)
    if isinstance(snapshot, dict):
        previous_counts = snapshot.get("counts") or {}
    phase2_records = [r for r in records if r.get("asset_origin") == "global_expansion_phase2"]
    previous_real = [r for r in previous if r.get("real_production_vehicle") is True]
    phase2_real = [r for r in phase2_records if r.get("real_production_vehicle") is True]
    complete = [r for r in records if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in records if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    phase2_complete = [r for r in phase2_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    phase2_partial = [r for r in phase2_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    phase2_generic = [r for r in phase2_records if r.get("global_classification") == "GENERIC_VEHICLE"]
    phase2_concept = [r for r in phase2_records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    previous_brands = {base.norm_text(r.get("brand")) for r in previous_real if r.get("brand")}
    previous_generations = {str(r.get("generation")) for r in previous if r.get("generation")}
    new_real_brands = sorted({str(r.get("brand")) for r in phase2_real if r.get("brand")
                              and base.norm_text(r.get("brand")) not in previous_brands})
    new_generations = sorted({str(r.get("generation")) for r in phase2_records
                              if r.get("generation") and str(r.get("generation")) not in previous_generations})
    by_brand = _by_real(records, "brand")
    catalog_by_brand: dict[str, int] = {}
    for entry in catalog:
        b = str(entry.get("brand") or "unknown")
        catalog_by_brand[b] = catalog_by_brand.get(b, 0) + 1
    missing_by_brand: dict[str, int] = {}
    for entry in missing:
        b = str(entry.get("brand") or "unknown")
        missing_by_brand[b] = missing_by_brand.get(b, 0) + 1
    by_license_group: dict[str, int] = {}
    phase2_by_license_group: dict[str, int] = {}
    for r in records:
        g = str(r.get("license_group") or eng.license_group_for(r.get("license_id"), r.get("licence")))
        by_license_group[g] = by_license_group.get(g, 0) + 1
    for r in phase2_records:
        g = str(r.get("license_group") or "UNKNOWN_OR_UNVERIFIED")
        phase2_by_license_group[g] = phase2_by_license_group.get(g, 0) + 1
    verified_bytes = sum(int(r.get("size_bytes") or 0) for r in records)
    phase2_verified_bytes = sum(int(r.get("size_bytes") or 0) for r in phase2_records)
    failed_downloads = sum(1 for r in rejections if r.get("download_status") == "download_failed")
    phase2_failed_downloads = sum(1 for r in rejections if r.get("download_status") == "download_failed"
                                  and r.get("download_status") == "download_failed")
    source_models: dict[str, int] = {}
    for r in records:
        sid = str(r.get("source_id") or "unknown")
        source_models[sid] = source_models.get(sid, 0) + 1
    release_url = "https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)
    old_baseline_tag = "real-vehicle-glb-v1"
    old_v1_tag = "global-vehicle-glb-v1"
    old_global_count = sum(1 for r in records if r.get("release_tag") == old_v1_tag)
    new_phase2_count = len(phase2_records)
    new_real_count = len(phase2_real)
    new_complete_count = len(phase2_complete)
    missing_count = len(missing)
    catalog_count = len(catalog)
    remaining_gaps = []
    if missing_count:
        remaining_gaps.append(f"{missing_count} catalog vehicle entries still have no acquired real GLB (catalog size {catalog_count}).")
    if phase2_by_license_group.get("UNKNOWN_OR_UNVERIFIED", 0):
        remaining_gaps.append(f"{phase2_by_license_group['UNKNOWN_OR_UNVERIFIED']} Phase 2 asset(s) remain UNKNOWN_OR_UNVERIFIED; commercial use and redistribution are not assumed.")
    if any("FBX" in str(r.get("reason")) for r in rejections):
        remaining_gaps.append("Some FBX candidates were not converted because the standard-library FBX converter is not reliable; they stay in the queue.")
    remaining_gaps.append("X-Ray Ready remains false: interior/mechanical parts are not separated in Phase 2.")
    remaining_gaps.append("ArnayG/redline real-name JavaScript shape definitions remain queued; no verified GLB conversion is counted.")
    if catalog_meta.get("nhtsa_error_count"):
        remaining_gaps.append(f"NHTSA vPIC returned {catalog_meta['nhtsa_error_count']} error(s) in this run; HTTP 403 is recorded as source health, not as missing coverage.")
    phase2_status = "evidence_recorded_ci_pending" if new_real_count else "incomplete_no_new_real_vehicle"
    phase_complete = bool(new_real_count > 0 and new_phase2_count > 0 and args.ci_status == "passed")
    if args.ci_status == "passed" and not phase_complete:
        phase2_status = "incomplete_ci_passed_but_no_new_real_vehicle"
    elif phase_complete:
        phase2_status = "complete_with_documented_gaps" if remaining_gaps else "complete"
    counts = {
        "total_records": len(records),
        "preserved_existing_records": int(previous_counts.get("preserved_existing_records") or
                                          sum(1 for r in previous if r.get("asset_origin") == "existing_milestone_2" or r.get("source_id") == "cadusr-obd-car-models")),
        "new_acquired_records": old_global_count + new_phase2_count,
        "new_acquired_this_run": new_phase2_count,
        "new_phase2_records": new_phase2_count,
        "new_phase2_from_previous_manifest": 0,
        "total_real_vehicle_models": len([r for r in records if r.get("real_production_vehicle") is True]),
        "complete_real_vehicle_models": len(complete),
        "partial_real_vehicle_models": len(partial),
        "generic_vehicle_models": len(generic),
        "concept_vehicle_models": len(concept),
        "unique_manufacturers": len({base.norm_text(r.get("brand")) for r in records if r.get("real_production_vehicle") is True and r.get("brand")}),
        "unique_generations": len({r.get("generation") for r in records if r.get("generation")}),
        "unique_model_years": len({r.get("year") for r in records if r.get("year") is not None}),
        "commercially_usable_assets": sum(1 for r in records if r.get("commercial_use_allowed") is True),
        "non_commercial_assets": sum(1 for r in records if r.get("commercial_use_allowed") is False),
        "unknown_license_assets": by_license_group.get("UNKNOWN_OR_UNVERIFIED", 0),
        "missing_vehicles": missing_count,
        "catalog_vehicles": catalog_count,
        "failed_downloads": failed_downloads,
        "broken_asset_urls": 0,
        "verified_glb_bytes": verified_bytes,
        "verified_glb_bytes_mb": round(verified_bytes / 1048576, 2),
        "valid_glb_files": len(records),
        "low_poly_real_vehicles": sum(1 for r in records if "LOW_POLY_REAL_VEHICLE" in (r.get("classifications") or [])),
        "game_ready_vehicles": sum(1 for r in records if "GAME_READY_VEHICLE" in (r.get("classifications") or [])),
        "phase2_new_records": new_phase2_count,
        "phase2_new_real_vehicle_models": new_real_count,
        "phase2_new_complete_real_vehicle_models": new_complete_count,
        "phase2_new_partial_real_vehicle_models": len(phase2_partial),
        "phase2_new_generic_vehicle_models": len(phase2_generic),
        "phase2_new_concept_vehicle_models": len(phase2_concept),
        "phase2_new_glb_bytes": phase2_verified_bytes,
        "phase2_new_brands": len(new_real_brands),
        "phase2_new_generations": len(new_generations),
        "phase2_new_real_brands_list": new_real_brands,
        "phase2_new_generations_list": new_generations,
        "phase2_rejected": len(rejections),
        "phase2_duplicates": len(duplicates),
        "phase2_failed_downloads": phase2_failed_downloads,
        "phase2_commercial_allowed": phase2_by_license_group.get("COMMERCIAL_ALLOWED", 0),
        "phase2_non_commercial_only": phase2_by_license_group.get("NON_COMMERCIAL_ONLY", 0),
        "phase2_unknown_or_unverified": phase2_by_license_group.get("UNKNOWN_OR_UNVERIFIED", 0),
        "previous_real_vehicle_models": len(previous_real),
        "previous_complete_real_vehicle_models": sum(1 for r in previous if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"),
        "previous_total_records": len(previous),
        "previous_verified_glb_bytes": sum(int(r.get("size_bytes") or 0) for r in previous),
        "previous_new_global_v1_records": old_global_count,
        "duplicate_files": len(duplicates),
    }
    by_license: dict[str, int] = {}
    by_availability: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_country: dict[str, int] = {}
    by_year: dict[str, int] = {}
    by_generation: dict[str, int] = {}
    by_classification: dict[str, int] = {}
    by_quality: dict[str, int] = {}
    for r in records:
        lic = str(r.get("licence") or "UNKNOWN")
        by_license[lic] = by_license.get(lic, 0) + 1
        for g in r.get("availability_groups") or []:
            by_availability[g] = by_availability.get(g, 0) + 1
        by_classification[str(r.get("global_classification") or "unknown")] = by_classification.get(str(r.get("global_classification") or "unknown"), 0) + 1
        by_quality[str(r.get("quality_grade") or "not_scored_legacy")] = by_quality.get(str(r.get("quality_grade") or "not_scored_legacy"), 0) + 1
    for r in records:
        if r.get("real_production_vehicle") is True:
            by_category[str(r.get("vehicle_category") or "unknown")] = by_category.get(str(r.get("vehicle_category") or "unknown"), 0) + 1
            country = str(r.get("country") or "unknown")
            by_country[country] = by_country.get(country, 0) + 1
            if r.get("year") is not None:
                by_year[str(r.get("year"))] = by_year.get(str(r.get("year")), 0) + 1
            if r.get("generation"):
                by_generation[str(r.get("generation"))] = by_generation.get(str(r.get("generation")), 0) + 1
    # Source entries use the current source health and record counts.
    src_entries = []
    seen_src = set()
    for entry in source_health:
        sid = str(entry.get("source_id") or "unknown")
        if sid in seen_src:
            continue
        seen_src.add(sid)
        src_entries.append({
            "source_id": sid, "url": entry.get("url"), "acquisition_used": bool(entry.get("acquired_models")),
            "license_evidence": entry.get("license_evidence"), "acquired_models": source_models.get(sid, 0),
            "health_status": entry.get("health_status"),
        })
    for sid, count in sorted(source_models.items()):
        if sid not in seen_src:
            src_entries.append({"source_id": sid, "url": None, "acquisition_used": True,
                                "license_evidence": "record-level licence evidence", "acquired_models": count,
                                "health_status": "ok"})
    manifest = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase2.py",
        "generated_on": now_iso(), "evidence_date": now_iso()[:10],
        "title": "Global Vehicle GLB Acquisition — Phase 2 global expansion",
        "phase": "phase2",
        "counts": counts, "by_brand": by_brand,
        "by_country": dict(sorted(by_country.items())), "by_category": dict(sorted(by_category.items())),
        "by_classification": dict(sorted(by_classification.items())),
        "by_license": dict(sorted(by_license.items())),
        "by_availability_group": dict(sorted(by_availability.items())),
        "by_license_group": dict(sorted(by_license_group.items())),
        "by_quality_grade": dict(sorted(by_quality.items())),
        "by_year": dict(sorted(by_year.items())), "by_generation": dict(sorted(by_generation.items())),
        "sources": src_entries, "source_discovery": discovery.get("meta", {}),
        "source_status": discovery.get("sources", []),
        "source_meta": discovery.get("meta", {}).get("source_errors", []),
        "source_health": source_health,
        "vehicles": [{k: v for k, v in r.items() if not str(k).startswith("_")} for r in records],
        "rejected": rejections, "duplicates": duplicates,
        "catalog": {"entries": len(catalog), "covered": catalog_count - len(missing),
                    "missing": len(missing), **catalog_meta},
        "release_tag": args.release_tag,
        "release_url": release_url,
        "previous_release_tags": [old_baseline_tag, old_v1_tag],
        "phase2_report": PHASE2_REPORT_MD.as_posix(),
        "phase2_report_json": PHASE2_REPORT_JSON.as_posix(),
        "deliverables": {
            "global_manifest": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json",
            "global_index": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json",
            "global_catalog": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_catalog.json",
            "global_missing": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_missing.json",
            "global_sources": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_asset_sources.json",
            "global_license_registry": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_license_registry.json",
            "global_duplicate_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_DUPLICATE_REPORT.md",
            "global_source_health": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_SOURCE_HEALTH_REPORT.md",
            "discovery_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_DISCOVERY_REPORT.md",
            "phase2_final_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md",
            "coverage_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_COVERAGE_REPORT.md",
            "missing_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_MISSING_MODELS.md",
            "source_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ASSET_SOURCE_REPORT.md",
            "quality_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_GLB_QUALITY_REPORT.md",
            "license_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_LICENSE_REPORT.md",
            "acquisition_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_ACQUISITION_REPORT.md",
            "acquisition_report_v1_name": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ACQUISITION_REPORT.md",
            "release_manifest": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_asset_manifest.json",
            "release_upload_files": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_upload_files.json",
            "release_manifest_v1": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_asset_manifest_v1.json",
            "release_manifest_v2": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_asset_manifest_v2.json",
            "release_checksums": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_release_checksums.json",
            "discovery_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_discovery_report.json",
            "duplicate_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_duplicate_report.json",
            "source_health_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_source_health_report.json",
            "phase2_report_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase2_report.json",
        },
        "phase_complete": phase_complete, "phase2_status": phase2_status,
        "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "remaining_gaps": remaining_gaps,
        "milestone_status": "phase2_evidence_recorded" if new_real_count else "phase2_pending_new_real_vehicles",
    }
    # Write machine-readable reports.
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
    write_json(MANIFESTS / "global_asset_sources.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "acquisition_sources": src_entries,
        "source_discovery": {**(discovery.get("meta") or {}), "github_search_queries":
                             ((discovery.get("meta") or {}).get("automated_discovery") or {}).get("github_search_queries")
                             or (discovery.get("meta") or {}).get("queries") or []},
        "catalog_build": catalog_meta, "candidate_notes": _candidate_notes(records, discovery),
        "source_health": source_health,
    })
    write_json(MANIFESTS / "global_license_registry.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "strict_groups": list(eng.STRICT_LICENSE_GROUPS),
        "by_license_group": by_license_group,
        "by_license": by_license,
        "records": [{"vehicle_id": r.get("vehicle_id"), "asset_id": r.get("asset_id"),
                     "brand": r.get("brand"), "model": r.get("model"),
                     "license_group": r.get("license_group"), "licence": r.get("licence"),
                     "licence_url": r.get("licence_url"), "commercial_use_allowed": r.get("commercial_use_allowed"),
                     "redistribution_allowed": r.get("redistribution_allowed"),
                     "licence_evidence": r.get("licence_evidence")} for r in records],
    })
    write_json(REPORTS / "global_acquisition_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"], "counts": counts,
        "rejections": rejections, "duplicates": duplicates,
    })
    write_json(REPORTS / "global_quality_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"], "counts": counts,
        "by_quality_grade": by_quality,
        "files": [{"vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
                   "source_id": r.get("source_id"), "classification": r.get("global_classification"),
                   "classifications": r.get("classifications", []), "quality_grade": r.get("quality_grade"),
                   "strict_complete_checks": r.get("strict_complete_checks", {}),
                   "complete_validation": r.get("complete_validation", {}),
                   "triangle_count": r.get("triangle_count"), "mesh_count": r.get("mesh_count"),
                   "material_count": r.get("material_count"), "texture_count": r.get("texture_count"),
                   "bounding_box": r.get("bounding_box"), "sha256": r.get("sha256"),
                   "size_bytes": r.get("size_bytes"), "x_ray_ready": r.get("x_ray_ready", False),
                   "storage": r.get("storage")} for r in records],
    })
    write_json(REPORTS / "global_license_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "by_license": by_license, "by_availability_group": by_availability,
        "by_license_group": by_license_group, "strict_groups": list(eng.STRICT_LICENSE_GROUPS),
        "phase2_by_license_group": phase2_by_license_group,
        "records": [{"vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
                     "brand": r.get("brand"), "model": r.get("model"), "source_id": r.get("source_id"),
                     "licence": r.get("licence"), "licence_url": r.get("licence_url"),
                     "author": r.get("author"), "source_url": r.get("source_url"),
                     "commercial_use_allowed": r.get("commercial_use_allowed"),
                     "redistribution_allowed": r.get("redistribution_allowed"),
                     "attribution_required": r.get("attribution_required"),
                     "share_alike_required": r.get("share_alike_required"),
                     "availability_groups": r.get("availability_groups", []),
                     "license_group": r.get("license_group"),
                     "licence_evidence": r.get("licence_evidence")} for r in records],
    })
    write_json(REPORTS / "global_coverage_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"], "counts": counts,
        "by_brand": by_brand, "by_manufacturer": by_brand, "by_country": manifest["by_country"],
        "by_category": manifest["by_category"], "by_classification": manifest["by_classification"],
        "by_year": manifest["by_year"], "by_generation": manifest["by_generation"],
        "by_market": manifest["by_country"], "by_license_group": by_license_group,
        "by_quality_grade": by_quality, "catalog_counts": catalog_meta,
        "catalog_by_brand": catalog_by_brand, "missing_by_brand": missing_by_brand,
        "missing_count": len(missing),
    })
    write_json(REPORTS / "global_vehicle_discovery_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "discovery": discovery, "candidate_notes": _candidate_notes(records, discovery),
        "identified": load_json(IDENTIFIED_FILE) if (IDENTIFIED_FILE).is_file() else None,
        "licensed_counts": (load_json(LICENSED_FILE) or {}).get("counts") if isinstance(load_json(LICENSED_FILE), dict) else None,
        "source_health": source_health,
    })
    write_json(REPORTS / "global_duplicate_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(duplicates), "duplicates": duplicates,
        "rejected_count": len(rejections),
        "rejected_by_reason": _rejection_reasons(rejections),
    })
    write_json(REPORTS / "global_source_health_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
        "http_403_policy": "HTTP 403 is source health evidence, never missing coverage.",
    })
    write_json(REPORTS / "global_vehicle_phase2_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "release_tag": args.release_tag, "release_url": release_url,
        "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase_complete": phase_complete, "phase2_status": phase2_status,
        "counts": counts, "remaining_gaps": remaining_gaps,
    })
    write_json(MANIFESTS / "global_duplicate_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(duplicates), "duplicates": duplicates,
        "rejected_count": len(rejections),
    })
    write_json(MANIFESTS / "global_source_health.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
    })
    # Keep the human-readable source registry in sync with the automated Phase 2 sources.
    registry_path = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles" / "source_registry.json"
    registry = load_json(registry_path)
    if isinstance(registry, dict):
        registry["phase2_registry"] = {
            "generated_on": manifest["generated_on"],
            "release_tag": args.release_tag,
            "sources": source_health,
            "license_groups": list(eng.STRICT_LICENSE_GROUPS),
            "discovery_queries": (discovery.get("meta") or {}).get("queries") or [],
            "notes": "Phase 2 adds automated multi-source discovery, conversion, strict Complete checks, strict licence groups and UNKNOWN_OR_UNVERIFIED handling. Unknown licensing is never assumed permitted.",
        }
        write_json(registry_path, registry)
    # Six existing Markdown reports plus the four Phase 2 reports.
    cov = [
        "# Global Vehicle Coverage Report", "",
        f"Generated: {manifest['generated_on']} · evidence date: {manifest['evidence_date']}", "",
        f"- Total real vehicle models: **{counts['total_real_vehicle_models']}**",
        f"- Complete real vehicle models: **{counts['complete_real_vehicle_models']}**",
        f"- Partial real vehicle models: **{counts['partial_real_vehicle_models']}**",
        f"- Generic models (separate): **{counts['generic_vehicle_models']}**",
        f"- Concept/fictional models (separate): **{counts['concept_vehicle_models']}**",
        f"- Unique manufacturers: **{counts['unique_manufacturers']}**",
        f"- Unique generations: **{counts['unique_generations']}**",
        f"- Unique model years: **{counts['unique_model_years']}**",
        f"- Commercially usable assets: **{counts['commercially_usable_assets']}**",
        f"- Non-commercial assets: **{counts['non_commercial_assets']}**",
        f"- Unknown/unverified licence assets: **{counts['unknown_license_assets']}**",
        f"- Missing catalog vehicles: **{missing_count}** of **{catalog_count}** catalog entries",
        f"- Failed downloads: **{counts['failed_downloads']}**",
        f"- Broken asset URLs: **{counts['broken_asset_urls']}** (verified by Release listing in CI)",
        f"- Verified GLB bytes: **{counts['verified_glb_bytes']}** ({counts['verified_glb_bytes_mb']:.2f} MiB)",
        f"- Phase 2 new real vehicles: **{new_real_count}** (Complete: **{new_complete_count}**, Partial: **{len(phase2_partial)}**)",
        f"- Phase 2 new generic/concept: **{len(phase2_generic)}** / **{len(phase2_concept)}**",
        "", "## Real vehicles by brand", "", "| Brand | Real models | Catalog | Missing |", "| --- | ---: | ---: | ---: |",
    ]
    for brand, n in sorted(by_brand.items()):
        cov.append(f"| {brand} | {n} | {catalog_by_brand.get(brand, 0)} | {missing_by_brand.get(brand, 0)} |")
    cov += ["", "## By country / market", "", "| Country | Models |", "| --- | ---: |"]
    for country, n in sorted(manifest["by_country"].items()):
        cov.append(f"| {country} | {n} |")
    cov += ["", "## By category", "", "| Category | Models |", "| --- | ---: |"]
    for category, n in sorted(manifest["by_category"].items()):
        cov.append(f"| {category} | {n} |")
    cov += ["", "## By classification", "", "| Classification | Models |", "| --- | ---: |"]
    for cls, n in sorted(manifest["by_classification"].items()):
        cov.append(f"| {cls} | {n} |")
    cov += ["", "## By licence group", "", "| Strict group | Models |", "| --- | ---: |"]
    for group, n in sorted(by_license_group.items()):
        cov.append(f"| {group} | {n} |")
    cov += ["", "## By model year", "", "| Year | Models |", "| --- | ---: |"]
    for y, n in sorted(manifest["by_year"].items()):
        cov.append(f"| {y} | {n} |")
    cov += ["", "## By generation", "", "| Generation | Models |", "| --- | ---: |"]
    for g, n in sorted(manifest["by_generation"].items()):
        cov.append(f"| {g} | {n} |")
    write_text(REPORTS / "GLOBAL_VEHICLE_COVERAGE_REPORT.md", "\n".join(cov) + "\n")

    miss_lines = ["# Global Vehicle Missing Models", "", f"Generated: {manifest['generated_on']}", "",
                  f"The discovery catalog contains **{catalog_count}** vehicle entries; **{missing_count}** have no acquired real GLB yet.",
                  "A missing entry is not claimed as covered. Catalog sources: " + ", ".join(catalog_meta.get("sources", [])),
                  "HTTP 403 from NHTSA vPIC is recorded in source health and is not treated as missing coverage.",
                  "", "| Brand | Model | Year | Category | Country | Catalog sources |", "| --- | --- | --- | --- | --- | --- |"]
    for m in missing:
        miss_lines.append(f"| {m.get('brand')} | {m.get('model')} | {m.get('year') or ''} | {m.get('category') or ''} | {m.get('country') or ''} | {', '.join(m.get('sources') or [])} |")
    write_text(REPORTS / "GLOBAL_VEHICLE_MISSING_MODELS.md", "\n".join(miss_lines) + "\n")

    src_lines = ["# Global Asset Source Report", "", f"Generated: {manifest['generated_on']}", "",
                 "## Acquisition sources", "", "| Source | URL | Used | Licence/evidence | Models acquired | Health |",
                 "| --- | --- | --- | --- | ---: | --- |"]
    for s in src_entries:
        src_lines.append(f"| {s.get('source_id')} | {s.get('url')} | {s.get('acquisition_used')} | {s.get('license_evidence')} | {s.get('acquired_models', 0)} | {s.get('health_status')} |")
    src_lines += ["", "## Automated discovery queries", "",
                  f"GitHub repository queries logged: **{len((discovery.get('meta') or {}).get('queries', []))}**.",
                  f"Hugging Face datasets returned: **{len(((discovery.get('meta') or {}).get('automated_discovery') or {}).get('huggingface', {}).get('datasets', []))}**.",
                  f"Sketchfab downloadable-car total reported: **{((discovery.get('meta') or {}).get('automated_discovery') or {}).get('sketchfab', {}).get('total_count')}**.",
                  "", "## Candidate sources not acquired or queued", ""]
    for item in _candidate_notes(records, discovery):
        src_lines.append(f"- `{item.get('repo')}` — {item.get('status')}: {item.get('reason')}")
    src_lines += ["", "## Source health", "", "| Source | Health | 403 observed | Treated as missing | Evidence |",
                  "| --- | --- | --- | --- | --- |"]
    for e in source_health:
        src_lines.append(f"| {e.get('source_id')} | {e.get('health_status')} | {e.get('http_403_observed')} | {e.get('treated_as_missing')} | {e.get('license_evidence')} |")
    write_text(REPORTS / "GLOBAL_ASSET_SOURCE_REPORT.md", "\n".join(src_lines) + "\n")

    q_lines = ["# Global GLB Quality Report", "", f"Generated: {manifest['generated_on']}", "",
               f"- Validated GLB files: **{counts['valid_glb_files']}**",
               f"- Complete real: **{counts['complete_real_vehicle_models']}**",
               f"- Partial real: **{counts['partial_real_vehicle_models']}**",
               f"- Generic: **{counts['generic_vehicle_models']}**; Concept/fictional: **{counts['concept_vehicle_models']}**",
               f"- Low-poly real tag: **{counts.get('low_poly_real_vehicles', 0)}**; Game-ready tag: **{counts.get('game_ready_vehicles', 0)}**",
               f"- X-Ray Ready: **0** (internal parts not separated yet)",
               f"- Verified bytes: **{counts['verified_glb_bytes']}**",
               f"- Phase 2 new real Complete/Partial: **{new_complete_count}** / **{len(phase2_partial)}**",
               "", "## Quality grades", "", "| Grade | Models |", "| --- | ---: |"]
    for grade, n in sorted(by_quality.items()):
        q_lines.append(f"| {grade} | {n} |")
    q_lines += ["", "Strict Complete checks require GLB validity, >=1000 triangles, plausible car bounding box,",
                "body/bodywork, wheels/tires, major exterior parts, textures/materials and render budget.",
                "`x_ray_ready` is false for every file; no hollow model is claimed X-Ray Ready.", "",
                "See `global_quality_report.json` for every file's triangle/mesh/material/texture/bounds and strict checks."]
    write_text(REPORTS / "GLOBAL_GLB_QUALITY_REPORT.md", "\n".join(q_lines) + "\n")

    lic_lines = ["# Global License Report", "", f"Generated: {manifest['generated_on']}", "",
                 "## Strict licence groups", "", "| Strict group | Models | Phase 2 models |", "| --- | ---: | ---: |"]
    for group in eng.STRICT_LICENSE_GROUPS:
        lic_lines.append(f"| {group} | {by_license_group.get(group, 0)} | {phase2_by_license_group.get(group, 0)} |")
    lic_lines += ["", "## Licences", "", "| Licence | Models |", "| --- | ---: |"]
    for lic, n in sorted(by_license.items()):
        lic_lines.append(f"| {lic} | {n} |")
    lic_lines += ["", "## Availability groups (non-exclusive)", "", "| Group | Models |", "| --- | ---: |"]
    for group, n in sorted(by_availability.items()):
        lic_lines.append(f"| {group} | {n} |")
    lic_lines += ["", "The viewer/garage filters also expose these availability groups:",
                  "`commercial_use_permitted`, `non_commercial_only`, `attribution_required`, `share_alike_required`.",
                  "", "Unknown licensing is never assumed permitted; unknown/unverified assets are kept in `UNKNOWN_OR_UNVERIFIED`",
                  "with `commercial_use_allowed` and `redistribution_allowed` left null.", "",
                  "Per-asset attribution, licence URL and evidence are in `global_license_report.json` and `global_license_registry.json`."]
    write_text(REPORTS / "GLOBAL_LICENSE_REPORT.md", "\n".join(lic_lines) + "\n")

    acq_lines = ["# Global Acquisition Report", "", f"Generated: {manifest['generated_on']} · release tag: `{manifest['release_tag']}`", "",
                 f"- Total records: **{len(records)}** (existing preserved: **{counts['preserved_existing_records']}**, new global assets: **{counts['new_acquired_records']}**)",
                 f"- New Phase 2 GLBs in this release: **{new_phase2_count}**; newly acquired Phase 2 records: **{new_phase2_count}**; failed downloads: **{counts['failed_downloads']}**; rejected: **{len(rejections)}**; duplicates: **{len(duplicates)}**",
                 f"- New real vehicles: **{new_real_count}**; new Complete real: **{new_complete_count}**; new Partial real: **{len(phase2_partial)}**",
                 f"- New brands: **{len(new_real_brands)}** ({', '.join(new_real_brands) or 'none'}); new generations: **{len(new_generations)}** ({', '.join(new_generations) or 'none'})",
                 f"- Total verified bytes: **{counts['verified_glb_bytes']}**; Phase 2 new bytes: **{counts['phase2_new_glb_bytes']}**",
                 "", "## Failed/rejected entries", ""]
    for item in rejections[:80]:
        acq_lines.append(f"- `{item.get('source_id')}/{item.get('source_candidate_id')}` ({item.get('source_name')}): {item.get('reason')}")
    if len(rejections) > 80:
        acq_lines.append(f"- … {len(rejections) - 80} more in global_acquisition_report.json")
    acq_lines += ["", "## Duplicate detection", ""]
    for item in duplicates[:60]:
        acq_lines.append(f"- `{item.get('source_id')}/{item.get('source_candidate_id')}` duplicate_of `{item.get('duplicate_of')}` ({item.get('duplicate_reason')})")
    if len(duplicates) > 60:
        acq_lines.append(f"- … {len(duplicates) - 60} more in global_acquisition_report.json")
    acq_lines += ["", "## Remaining gaps", ""] + [f"- {g}" for g in remaining_gaps]
    acq_text = "\n".join(acq_lines) + "\n"
    write_text(REPORTS / "GLOBAL_ACQUISITION_REPORT.md", acq_text)
    # Required Phase 2 deliverable name (the shorter v1 filename is kept for compatibility).
    write_text(REPORTS / "GLOBAL_VEHICLE_ACQUISITION_REPORT.md", acq_text)

    disc_lines = ["# Global Vehicle Discovery Report", "", f"Generated: {manifest['generated_on']}", "",
                  f"- Raw candidates discovered: **{(discovery.get('meta') or {}).get('raw_candidates', 0)}**",
                  f"- Source checks recorded: **{(discovery.get('meta') or {}).get('sources_checked', 0)}**",
                  f"- Phase 2 identified candidates: **{((load_json(IDENTIFIED_FILE) or {}).get('counts') or {}).get('identified', new_phase2_count)}**",
                  f"- Phase 2 candidates skipped as already present: **{((load_json(IDENTIFIED_FILE) or {}).get('counts') or {}).get('skipped_existing', 0)}**",
                  f"- Phase 2 new records acquired: **{new_phase2_count}**",
                  f"- New real vehicles: **{new_real_count}**; new generic: **{len(phase2_generic)}**; new concept: **{len(phase2_concept)}**",
                  "", "## Adapters and sources", ""]
    for item in discovery.get("sources") or []:
        if not isinstance(item, dict):
            continue
        disc_lines.append(f"- `{item.get('source_id') or item.get('repo')}` — {item.get('kind') or 'source'}; licence: {item.get('license_status')}; candidates: {item.get('candidates', 0)}"
                          + (f"; error: {item.get('error')}" if item.get("error") else ""))
    disc_lines += ["", "## Automated search queries logged", ""]
    queries = (discovery.get("meta") or {}).get("queries") or []
    if queries:
        for q in queries:
            disc_lines.append(f"- `{q.get('query')}` — repositories: {len(q.get('repositories') or [])}; error: {q.get('error')}")
    else:
        disc_lines.append("- No dynamic GitHub query log was produced (dynamic discovery skipped or API error).")
    auto = (discovery.get("meta") or {}).get("automated_discovery") or {}
    disc_lines += ["", "## Additional global discovery evidence", "",
                   f"- GitHub repository queries in base discovery: **{len(auto.get('github_search_queries', []))}**",
                   f"- Hugging Face datasets returned: **{len((auto.get('huggingface') or {}).get('datasets', []))}**",
                   f"- Sketchfab downloadable car total: **{(auto.get('sketchfab') or {}).get('total_count')}**",
                   f"- Wikimedia Commons hits: **{(auto.get('wikimedia_commons') or {}).get('total_hits')}**",
                   "", "## Candidate queue and notes", ""]
    for item in _candidate_notes(records, discovery):
        disc_lines.append(f"- `{item.get('repo')}` — {item.get('status')}: {item.get('reason')}")
    disc_lines += ["", "## Coverage-driven queue", "",
                   "The acquisition queue is driven by catalog coverage gaps: every acquired real make/model removes a",
                   "matching catalog entry from the missing list; failed or 403 requests stay in source health, not as",
                   "missing coverage. The remaining gap count is reported in `GLOBAL_VEHICLE_MISSING_MODELS.md`."]
    write_text(REPORTS / "GLOBAL_VEHICLE_DISCOVERY_REPORT.md", "\n".join(disc_lines) + "\n")

    dup_lines = ["# Global Duplicate Report", "", f"Generated: {manifest['generated_on']}", "",
                 f"- Duplicate records rejected: **{len(duplicates)}**",
                 f"- Rejected records (download/conversion/validation): **{len(rejections)}**",
                 "", "## Why duplicates are rejected", "",
                 "Deduplication compares SHA-256, source candidate identity and metadata plus geometry",
                 "(triangle count and bounding-box dimensions). Filename alone is never enough: two same-model GLBs with",
                 "different geometry can both be kept as variants.", ""]
    if duplicates:
        dup_lines += ["| Source | Candidate | Duplicate of | Reason |", "| --- | --- | --- | --- |"]
        for d in duplicates:
            dup_lines.append(f"| {d.get('source_id')} | {d.get('source_candidate_id')} | {d.get('duplicate_of')} | {d.get('duplicate_reason')} |")
    else:
        dup_lines.append("No duplicate record was recorded in this Phase 2 run.")
    dup_lines += ["", "## Rejections", ""]
    if rejections:
        for r in rejections[:100]:
            dup_lines.append(f"- `{r.get('source_id')}/{r.get('source_candidate_id')}`: {r.get('reason')}")
        if len(rejections) > 100:
            dup_lines.append(f"- … {len(rejections) - 100} more in global_duplicate_report.json")
    else:
        dup_lines.append("No rejected download/conversion/validation record in this Phase 2 run.")
    write_text(REPORTS / "GLOBAL_DUPLICATE_REPORT.md", "\n".join(dup_lines) + "\n")

    health_lines = ["# Global Source Health Report", "", f"Generated: {manifest['generated_on']}", "",
                    "## Policy", "",
                    "- HTTP 403, timeouts and rate limits are source-health events, never missing coverage.",
                    "- NHTSA vPIC catalog requests use retries and a persistent cache; cached makes/models are preserved.",
                    "- Unknown licensing is a separate `UNKNOWN_OR_UNVERIFIED` group and never assumed permitted.",
                    f"- Catalog cache stats: `{json.dumps(catalog_meta.get('cache_stats') or {}, ensure_ascii=False)}`",
                    f"- HTTP 403 observed in this run: **{catalog_meta.get('http_403_observed')}**",
                    "", "## Sources", "",
                    "| Source | Health | 403 observed | Treated as missing | Candidates | Acquired | Rejected | Evidence |",
                    "| --- | --- | --- | --- | ---: | ---: | ---: | --- |"]
    for e in source_health:
        health_lines.append(f"| {e.get('source_id')} | {e.get('health_status')} | {e.get('http_403_observed')} | {e.get('treated_as_missing')} | {e.get('candidates_found', 0)} | {e.get('acquired_models', 0)} | {e.get('rejected', 0)} | {e.get('license_evidence') or (e.get('errors') or [''])[0]} |")
    health_lines += ["", "## Errors observed", ""]
    any_error = False
    for e in source_health:
        for err in e.get("errors") or []:
            any_error = True
            health_lines.append(f"- `{e.get('source_id')}`: {err}")
    if not any_error:
        health_lines.append("No source error was observed in this run.")
    health_lines += ["", "## Rate-limit/retry handling", "", "The pipeline uses bounded retries with backoff, a 7-day response cache for NHTSA makes/models,",
                     "and never marks a 403 response as evidence that a model does not exist. Source health is re-checked on every run."]
    write_text(REPORTS / "GLOBAL_SOURCE_HEALTH_REPORT.md", "\n".join(health_lines) + "\n")

    final_lines = ["# Global Vehicle Phase 2 Final Report", "", f"Generated: {manifest['generated_on']}", "",
                   f"- Release URL: {release_url}", f"- Release tag: `{args.release_tag}`",
                   f"- Commit SHA: `{manifest.get('commit_sha') or 'not provided yet'}`",
                   f"- CI run: {args.ci_run_url or 'not provided yet'}",
                   f"- CI status: `{args.ci_status}`",
                   f"- Phase complete: **{phase_complete}**; status: `{phase2_status}`", "",
                   "## Before and after", "",
                   f"- Previous real vehicles: **{len(previous_real)}**; previous Complete real: **{counts['previous_complete_real_vehicle_models']}**; previous total records: **{len(previous)}**",
                   f"- New real vehicles: **{new_real_count}**; new Complete real: **{new_complete_count}**; new Partial real: **{len(phase2_partial)}**",
                   f"- New GLBs acquired: **{new_phase2_count}**; new generic: **{len(phase2_generic)}**; new concept: **{len(phase2_concept)}**",
                   f"- New brands: **{len(new_real_brands)}** ({', '.join(new_real_brands) or 'none'})",
                   f"- New generations: **{len(new_generations)}** ({', '.join(new_generations) or 'none'})",
                   f"- Total real vehicle models now: **{counts['total_real_vehicle_models']}**; Complete: **{counts['complete_real_vehicle_models']}**; Partial: **{counts['partial_real_vehicle_models']}**",
                   f"- Total records now: **{counts['total_records']}**", "",
                   "## Licence groups", "",
                   f"- Commercial-allowed: **{phase2_by_license_group.get('COMMERCIAL_ALLOWED', 0)}** new / **{by_license_group.get('COMMERCIAL_ALLOWED', 0)}** total",
                   f"- Non-commercial: **{phase2_by_license_group.get('NON_COMMERCIAL_ONLY', 0)}** new / **{by_license_group.get('NON_COMMERCIAL_ONLY', 0)}** total",
                   f"- Unknown/unverified: **{phase2_by_license_group.get('UNKNOWN_OR_UNVERIFIED', 0)}** new / **{by_license_group.get('UNKNOWN_OR_UNVERIFIED', 0)}** total", "",
                   "## Quality / failures", "",
                   f"- Failed downloads: **{counts['failed_downloads']}**; Rejected: **{len(rejections)}**; Duplicates: **{len(duplicates)}**",
                   f"- Verified GLB size: **{counts['verified_glb_bytes']}** bytes ({counts['verified_glb_bytes_mb']:.2f} MiB); Phase 2 new: **{counts['phase2_new_glb_bytes']}** bytes",
                   f"- Total valid GLB files: **{counts['valid_glb_files']}**; catalog vehicles: **{catalog_count}**; missing catalog vehicles: **{missing_count}**",
                   f"- Strict Complete validation: new real Complete **{new_complete_count}**; every new real GLB has `complete_validation` evidence; `x_ray_ready` false for every record.",
                   "", "## Previous baseline preservation", "",
                   f"- The previous 342-record manifest is snapshotted in `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase2_previous_manifest.json`.",
                   f"- Preserved existing records: **{counts['preserved_existing_records']}**; old `global-vehicle-glb-v1` records preserved: **{old_global_count}**; old `global-vehicle-glb-v1` release assets unchanged: **{len((load_json(REPORTS / 'global_release_asset_manifest_v1.json') or {}).get('assets') or [])}**.",
                   "", "## Remaining gaps", ""]
    final_lines += [f"- {g}" for g in remaining_gaps] or ["- No remaining gap was recorded."]
    final_lines += ["", "## Evidence files", ""]
    for key, rel in manifest["deliverables"].items():
        final_lines.append(f"- {key}: `{rel}`")
    write_text(PHASE2_REPORT_MD, "\n".join(final_lines) + "\n")
    return {"manifest": manifest, "counts": counts, "remaining_gaps": remaining_gaps}


def _rejection_reasons(rejections: list[dict[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rejections:
        reason = str(r.get("reason") or "unknown")
        out[reason] = out.get(reason, 0) + 1
    return dict(sorted(out.items()))


def _stage_report(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = _load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    # Snapshot the manifest that existed before Phase 2 so preservation can be proven on every rerun.
    if not SNAPSHOT_FILE.is_file():
        previous_manifest = _previous_manifest()
        write_json(SNAPSHOT_FILE, previous_manifest)
    snapshot = load_json(SNAPSHOT_FILE) if SNAPSHOT_FILE.is_file() else {}
    previous = [r for r in (snapshot or {}).get("vehicles", []) if isinstance(r, dict)] if isinstance(snapshot, dict) else []
    discovery = load_json(DISCOVERY_FILE) or {}
    if not isinstance(discovery, dict):
        discovery = {}
    acquired = load_json(ACQUIRED_FILE) or {}
    rejections = [r for r in (acquired.get("rejections") or []) if isinstance(r, dict)] \
        + [r for r in (classified.get("rejections") or []) if isinstance(r, dict)]
    # De-duplicate rejection records by source/candidate/reason.
    seen_rej = set()
    unique_rejections = []
    for r in rejections:
        key = (str(r.get("source_id")), str(r.get("source_candidate_id")), str(r.get("reason")))
        if key in seen_rej:
            continue
        seen_rej.add(key)
        unique_rejections.append(r)
    rejections = unique_rejections
    duplicates = [r for r in (acquired.get("duplicates") or []) if isinstance(r, dict)]
    known = v1.make_index()
    catalog, catalog_meta = eng.build_catalog_phase2(known, CATALOG_CACHE)
    covered, missing = v1.match_catalog_to_assets(catalog, records)
    source_health = _source_health(records, discovery, catalog_meta, rejections)
    report = _write_reports(records, previous, catalog, missing, rejections, duplicates,
                            discovery, catalog_meta, source_health, args)
    # Update the index now that classification is final; the index stage also writes it.
    index = build_global_index_v2(records)
    write_json(INDEX_FILE, index)
    write_json(REPORTS / "global_vehicle_index.json", index)
    _mark_stage(cp, "report", detail={"records": len(records), "new_real": report["counts"]["phase2_new_real_vehicle_models"],
                                      "missing": len(missing)})
    print("Stage K report:", json.dumps(report["counts"], ensure_ascii=False)[:900])
    print(f"  catalog entries: {len(catalog)}; missing: {len(missing)}; rejected: {len(rejections)}; duplicates: {len(duplicates)}")


def _final_report_markdown(manifest: dict[str, Any], payload: dict[str, Any]) -> str:
    counts = manifest.get("counts", {})
    release_url = manifest.get("release_url") or payload.get("release_url")
    phase2_status = manifest.get("phase2_status") or payload.get("phase2_status")
    lines = ["# Global Vehicle Phase 2 Final Report", "", f"Generated: {manifest.get('generated_on')}", "",
             f"- Release URL: {release_url}", f"- Release tag: `{manifest.get('release_tag')}`",
             f"- Commit SHA: `{manifest.get('commit_sha') or 'not provided yet'}`",
             f"- CI run: {manifest.get('ci_run_url') or 'not provided yet'}",
             f"- CI status: `{manifest.get('ci_status')}`",
             f"- Phase complete: **{manifest.get('phase_complete')}**; status: `{phase2_status}`", "",
             "## Before and after", "",
             f"- Previous real vehicles: **{counts.get('previous_real_vehicle_models')}**; previous Complete real: **{counts.get('previous_complete_real_vehicle_models')}**; previous total records: **{counts.get('previous_total_records')}**",
             f"- New real vehicles: **{counts.get('phase2_new_real_vehicle_models')}**; new Complete real: **{counts.get('phase2_new_complete_real_vehicle_models')}**; new Partial real: **{counts.get('phase2_new_partial_real_vehicle_models')}**",
             f"- New GLBs acquired: **{counts.get('phase2_new_records')}**; new generic: **{counts.get('phase2_new_generic_vehicle_models')}**; new concept: **{counts.get('phase2_new_concept_vehicle_models')}**",
             f"- New brands: **{counts.get('phase2_new_brands')}** ({', '.join(counts.get('phase2_new_real_brands_list') or []) or 'none'})",
             f"- New generations: **{counts.get('phase2_new_generations')}** ({', '.join(counts.get('phase2_new_generations_list') or []) or 'none'})",
             f"- Total real vehicle models now: **{counts.get('total_real_vehicle_models')}**; Complete: **{counts.get('complete_real_vehicle_models')}**; Partial: **{counts.get('partial_real_vehicle_models')}**",
             f"- Total records now: **{counts.get('total_records')}**", "",
             "## Licence groups", "",
             f"- Commercial-allowed: **{counts.get('phase2_commercial_allowed')}** new",
             f"- Non-commercial: **{counts.get('phase2_non_commercial_only')}** new",
             f"- Unknown/unverified: **{counts.get('phase2_unknown_or_unverified')}** new", "",
             "## Quality / failures", "",
             f"- Failed downloads: **{counts.get('failed_downloads')}**; Rejected: **{counts.get('phase2_rejected')}**; Duplicates: **{counts.get('phase2_duplicates')}**",
             f"- Verified GLB size: **{counts.get('verified_glb_bytes')}** bytes ({counts.get('verified_glb_bytes_mb')} MiB); Phase 2 new: **{counts.get('phase2_new_glb_bytes')}** bytes",
             f"- Total valid GLB files: **{counts.get('valid_glb_files')}**; catalog vehicles: **{counts.get('catalog_vehicles')}**; missing catalog vehicles: **{counts.get('missing_vehicles')}**", "",
             "## Previous baseline preservation", "",
             "- The previous manifest is snapshotted in `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase2_previous_manifest.json`.",
             f"- Preserved existing records: **{counts.get('preserved_existing_records')}**; old `global-vehicle-glb-v1` records preserved: **{counts.get('previous_new_global_v1_records')}**.",
             "", "## Remaining gaps", ""]
    gaps = manifest.get("remaining_gaps") or payload.get("remaining_gaps") or []
    lines += [f"- {g}" for g in gaps] or ["- No remaining gap was recorded."]
    lines += ["", "## Evidence files", ""]
    for key, rel in (manifest.get("deliverables") or {}).items():
        lines.append(f"- {key}: `{rel}`")
    return "\n".join(lines) + "\n"


def _stage_finalize(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    manifest = _previous_manifest()
    payload = load_json(PHASE2_REPORT_JSON)
    if not isinstance(payload, dict):
        payload = {}
    counts = manifest.get("counts", {})
    new_real = int(counts.get("phase2_new_real_vehicle_models") or 0)
    new_assets = int(counts.get("phase2_new_records") or 0)
    ci_status = args.ci_status
    phase_complete = bool(ci_status == "passed" and new_real > 0 and new_assets > 0)
    phase2_status = "complete_with_documented_gaps" if phase_complete and manifest.get("remaining_gaps") \
        else ("complete" if phase_complete else ("incomplete_ci_passed_but_no_new_real_vehicle"
                                                 if ci_status == "passed" else "evidence_recorded_ci_pending"))
    manifest.update({
        "ci_status": ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase_complete": phase_complete, "phase2_status": phase2_status,
        "validation_status": "passed",
        "milestone_status": "phase2_ci_validated_with_documented_gaps" if phase_complete else "phase2_ci_pending_or_incomplete",
    })
    payload.update({
        "ci_status": ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": manifest.get("commit_sha"), "phase_complete": phase_complete,
        "phase2_status": phase2_status, "counts": counts,
        "remaining_gaps": manifest.get("remaining_gaps") or [],
    })
    write_json(MANIFEST_FILE, manifest)
    write_json(REPORTS / "global_vehicle_manifest.json", manifest)
    write_json(PHASE2_REPORT_JSON, payload)
    write_text(PHASE2_REPORT_MD, _final_report_markdown(manifest, payload))
    # Update the final report JSON/MD with the actual CI evidence; run summary JSON is kept for audits.
    write_json(REPORTS / "global_phase2_run.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": manifest.get("release_tag"),
        "ci_status": ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": manifest.get("commit_sha"), "phase_complete": phase_complete,
        "counts": counts, "remaining_gaps": manifest.get("remaining_gaps") or [],
    })
    _mark_stage(cp, "finalize", status="completed", detail={"phase_complete": phase_complete,
                                                            "ci_status": ci_status})
    print(f"Stage finalize: ci_status={ci_status}; phase_complete={phase_complete}; "
          f"new_real={new_real}; new_assets={new_assets}.")


def _stage_fn(stage: str) -> Any:
    return {
        "discover": _stage_discover, "identify": _stage_identify, "license": _stage_license,
        "acquire": _stage_acquire, "convert": _stage_convert, "dedupe": _stage_dedupe,
        "validate": _stage_validate, "classify": _stage_classify, "index": _stage_index,
        "release": _stage_release, "report": _stage_report, "finalize": _stage_finalize,
    }[stage]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--release-tag", default=eng.DEFAULT_RELEASE_TAG)
    parser.add_argument("--stage", default="all",
                        help="'all' or one/more stages joined by commas: " + ", ".join(STAGE_ORDER))
    parser.add_argument("--resume", action="store_true",
                        help="Skip stages already marked completed in the checkpoint.")
    parser.add_argument("--force-stage", action="store_true",
                        help="Run stages even when the checkpoint says completed (overrides --resume).")
    parser.add_argument("--staging-dir", default="/tmp/global_vehicle_phase2_staging")
    parser.add_argument("--max-file-bytes", type=int, default=eng.MAX_FILE_BYTES)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--skip-dynamic-discovery", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--ci-status", default="pending")
    parser.add_argument("--ci-run-url", default="")
    parser.add_argument("--commit-sha", default=os.environ.get("GITHUB_SHA", ""))
    args = parser.parse_args()
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    Path(args.staging_dir).resolve().mkdir(parents=True, exist_ok=True)
    stages = STAGE_ORDER if args.stage == "all" else [s.strip() for s in args.stage.split(",") if s.strip()]
    unknown = [s for s in stages if s not in STAGE_ORDER]
    if unknown:
        raise SystemExit("Unknown stage(s): " + ", ".join(unknown) + ". Valid: " + ", ".join(STAGE_ORDER))
    cp = _checkpoint_load(args.release_tag)
    if cp.get("release_tag") != args.release_tag:
        # A new release tag should not reuse old stage checkpoints, but it must keep the old manifest untouched.
        cp = {"schema_version": "1.0", "release_tag": args.release_tag, "stages": {}, "processed": {}, "failed": {}}
        _checkpoint_save(cp)
    print(f"Phase 2 pipeline: release_tag={args.release_tag}; stages={','.join(stages)}; staging={args.staging_dir}")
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
