#!/usr/bin/env python3
"""Phase 3: autonomous global vehicle GLB completion pipeline.

Stages (independently executable):

    discover identify license acquire convert dedupe validate classify index release report finalize

The existing global manifest (427 records at the start of Phase 3) is never
overwritten in place destructively: every existing record is preserved
unchanged, and only new Phase 3 records and their metadata are appended.
Phase 3 assets go to a NEW versioned GitHub Release (default
``global-vehicle-glb-v3``); earlier releases are never overwritten.

Only actually downloaded and validated GLBs are counted. Unknown licensing
stays in ``UNKNOWN_OR_UNVERIFIED`` and is never assumed commercial. No
placeholder GLB is created. If a conversion fails, the candidate is recorded
as rejected, never counted.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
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
import acquire_global_vehicles_phase2 as p2  # noqa: E402
import phase3_engine as p3  # noqa: E402
import phase3_reports as p3r  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
MANIFEST_FILE = MANIFESTS / "global_vehicle_manifest.json"
INDEX_FILE = MANIFESTS / "global_vehicle_index.json"
CHECKPOINT_FILE = MANIFESTS / "global_phase3_checkpoint.json"
SNAPSHOT_FILE = MANIFESTS / "global_phase3_previous_manifest.json"
RECON_FILE = MANIFESTS / "global_phase0_reconciliation.json"
DISCOVERY_FILE = MANIFESTS / "global_phase3_discovery.json"
IDENTIFIED_FILE = MANIFESTS / "global_phase3_candidates.json"
LICENSED_FILE = MANIFESTS / "global_phase3_licensed.json"
DOWNLOADED_FILE = MANIFESTS / "global_phase3_downloaded.json"
ACQUIRED_FILE = MANIFESTS / "global_phase3_acquired.json"
VALIDATED_FILE = MANIFESTS / "global_phase3_validated.json"
CLASSIFIED_FILE = MANIFESTS / "global_phase3_classified.json"
DUPLICATES_FILE = MANIFESTS / "global_phase3_duplicates.json"
CATALOG_CACHE = MANIFESTS / "global_phase2_nhtsa_cache.json"
PHASE3_REPORT_JSON = REPORTS / "global_vehicle_phase3_report.json"
PHASE3_RELEASE_MANIFEST = REPORTS / "global_phase3_release_asset_manifest.json"
PHASE3_UPLOAD_FILES = REPORTS / "global_phase3_release_upload_files.json"
PHASE3_CHECKSUMS = REPORTS / "global_phase3_release_checksums.json"
RELEASE_PREFIX = v1.RELEASE_PREFIX

STAGE_ORDER = ["discover", "identify", "license", "acquire", "convert", "dedupe",
               "validate", "classify", "index", "release", "report", "finalize"]
STAGE_OUTPUTS = {
    "discover": DISCOVERY_FILE, "identify": IDENTIFIED_FILE, "license": LICENSED_FILE,
    "acquire": DOWNLOADED_FILE, "convert": ACQUIRED_FILE, "dedupe": DUPLICATES_FILE,
    "validate": VALIDATED_FILE, "classify": CLASSIFIED_FILE, "index": INDEX_FILE,
    "release": PHASE3_RELEASE_MANIFEST, "report": PHASE3_REPORT_JSON,
    "finalize": CHECKPOINT_FILE,
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Any:
    return p3.load_json(path)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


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
    """Manifest records that are not Phase 3 records of this release."""
    return [r for r in _previous_records()
            if not (r.get("asset_origin") == p3.PHASE3_ORIGIN and r.get("release_tag") == release_tag)]


def _load_stage(path: Path, stage: str) -> dict[str, Any]:
    doc = load_json(path)
    if not isinstance(doc, dict):
        raise SystemExit(f"Stage '{stage}' output not found: {path}. Run prerequisites first.")
    return doc


def _initial_reconciliation(base_manifest: dict[str, Any]) -> dict[str, Any]:
    records = [r for r in base_manifest.get("vehicles") or [] if isinstance(r, dict)]
    baseline = load_json(ROOT / "REAL_VEHICLE_ASSETS" / "MANIFESTS" / "real_vehicle_manifest.json") or {}
    baseline_records = [r for r in baseline.get("vehicles") or [] if isinstance(r, dict)] if isinstance(baseline, dict) else []
    readme_text = (ROOT / "README.md").read_text(encoding="utf-8", errors="replace") if (ROOT / "README.md").is_file() else ""
    catalog = base_manifest.get("catalog") if isinstance(base_manifest.get("catalog"), dict) else {}
    counts = base_manifest.get("counts") if isinstance(base_manifest.get("counts"), dict) else {}
    phase2_report = load_json(REPORTS / "global_vehicle_phase2_report.json") or {}
    findings = [
        "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json is the authoritative source of truth for the global vehicle collection.",
        "REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_manifest.json is the preserved 175-record Milestone 2 baseline and is never rewritten by this pipeline.",
        "ASSET_INDEX.json / README component library is a separate component inventory, not the global complete-vehicle collection.",
        "data/collection/index.json, data/vehicles/index.json and data/iran_vehicles/index.json are the separate project catalog/photo collection sources used for catalog matching.",
        "Old release assets real-vehicle-glb-v1, global-vehicle-glb-v1 and global-vehicle-glb-v2 are preserved and never overwritten; Phase 3 publishes new release assets only.",
    ]
    if isinstance(phase2_report, dict) and int((phase2_report.get("counts") or {}).get("total_records") or 0) != len(records):
        findings.append("Phase 2 report counts differ from the current manifest; the manifest is authoritative and new records are Phase 3 additions.")
    return {
        "schema_version": "1.0", "status": "initial_published_before_acquisition",
        "generated_on": now_iso(),
        "authoritative_manifest": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json",
        "authoritative_index": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json",
        "canonical_id_rule": "vehicle_id is unique per acquired GLB; duplicate SHA-256 is rejected unless it is the same canonical record; brand/model aliases are matched for catalog coverage only.",
        "manifest_vehicle_count": len(records),
        "index_vehicle_count": len((load_json(INDEX_FILE) or {}).get("vehicles") or []) if isinstance(load_json(INDEX_FILE), dict) else 0,
        "milestone_2_baseline_count": len(baseline_records),
        "preserved_baseline_records": len(baseline_records),
        "counts": counts, "previous_manifest_counts": counts,
        "catalog_entries": int(catalog.get("entries") or counts.get("catalog_vehicles") or 0),
        "catalog_missing": int(catalog.get("missing") or counts.get("missing_vehicles") or 0),
        "project_collection_vehicles": len((load_json(ROOT / "data" / "collection" / "index.json") or {}).get("vehicles") or []),
        "project_vehicles": len((load_json(ROOT / "data" / "vehicles" / "index.json") or {}).get("vehicles") or []),
        "project_iran_vehicles": len((load_json(ROOT / "data" / "iran_vehicles" / "index.json") or {}).get("vehicles") or []),
        "asset_index_present": (ROOT / "ASSET_INDEX.json").is_file(),
        "asset_index_counts": {},
        "readme_mentions_global_vehicle_count": bool(__import__("re").search(r"(?i)global[^\n]{0,60}vehicle", readme_text)),
        "readme_status_note": "The older README describes the component library; it is not the global complete-vehicle count.",
        "preserved_previous_release_assets": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2"],
        "duplicate_vehicle_ids": len(records) - len({str(r.get("vehicle_id")) for r in records}),
        "duplicate_sha256_values": len(records) - len({str(r.get("sha256")) for r in records if r.get("sha256")}),
        "findings": findings,
    }


def _stage_discover(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    previous = _previous_records()
    base_manifest = _previous_manifest()
    if not SNAPSHOT_FILE.is_file():
        write_json(SNAPSHOT_FILE, base_manifest)
    write_json(RECON_FILE, _initial_reconciliation(base_manifest))
    known = v1.make_index()
    discovered = p3.collect_raw_discovery(known, previous, include_dynamic=not args.skip_dynamic_discovery)
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(),
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase3.py",
        "previous_record_count": len(previous),
        "meta": discovered["meta"], "sources": discovered["sources"],
        "candidates": discovered["candidates"],
    }
    write_json(DISCOVERY_FILE, payload)
    _mark_stage(cp, "discover", detail={"raw_candidates": len(discovered["candidates"]),
                                         "sources": len(discovered["sources"]),
                                         "queries": len(discovered["meta"].get("github_search_queries") or [])})
    print(f"Stage A discover: {len(discovered['candidates'])} raw candidate(s), "
          f"{len(discovered['sources'])} source check(s).")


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
                                     "reason": "already present in the preserved manifest or duplicate report"})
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
        "schema_version": "1.0", "generated_on": now_iso(), "candidates": candidates,
        "skipped_existing": skipped_existing, "skipped": skipped,
        "counts": {"identified": len(candidates), "skipped_existing": len(skipped_existing),
                   "skipped": len(skipped)},
    }
    write_json(IDENTIFIED_FILE, payload)
    _mark_stage(cp, "identify", detail=payload["counts"])
    print(f"Stage B identify: {len(candidates)} new candidate(s); {len(skipped_existing)} already present; {len(skipped)} skipped.")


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
            info = eng.unknown_license_info(cand.get("license_raw_text") or cand.get("license_raw") or "licence not stated",
                                             cand.get("licence_url") or cand.get("source_url"))
            cand.update({
                "licence": "UNKNOWN", "license_id": None,
                "licence_url": info.get("licence_url"), "license_raw_text": info.get("license_raw_text"),
                "commercial_use_allowed": None, "redistribution_allowed": None,
                "attribution_required": None, "share_alike_required": None, "licence_info": info,
            })
        elif group == "NON_COMMERCIAL_ONLY":
            cand["commercial_use_allowed"] = False
        else:
            cand["commercial_use_allowed"] = True
        cand["license_group"] = group
        cand["strict_license_group"] = group
        cand["availability_groups"] = eng.availability_groups_for(cand.get("licence"), cand.get("licence_info") if isinstance(cand.get("licence_info"), dict) else {})
        if not str(cand.get("licence_evidence") or "").strip():
            rejected.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                             "reason": "licence evidence empty", "validation_status": "rejected"})
            continue
        licensed.append(cand)
    by_group: dict[str, int] = {}
    for c in licensed:
        by_group[c["license_group"]] = by_group.get(c["license_group"], 0) + 1
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(), "candidates": licensed, "rejected": rejected,
        "counts": {"licensed": len(licensed), "rejected": len(rejected), "by_license_group": by_group},
    }
    write_json(LICENSED_FILE, payload)
    _mark_stage(cp, "license", detail=payload["counts"])
    print(f"Stage C licence classification: {len(licensed)} candidate(s); groups {by_group}; {len(rejected)} rejected.")


def _fetch_external(url: str, args: argparse.Namespace) -> tuple[bytes | None, str | None]:
    return base.request_bytes(url, max_bytes=args.max_file_bytes, timeout=args.timeout, retries=3)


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
    print(f"Stage D acquire: {len(pending)} candidate(s) to download; {len(have)} already downloaded.")
    for start in range(0, len(pending), max(1, args.batch_size)):
        batch = pending[start:start + max(1, args.batch_size)]
        from concurrent.futures import ThreadPoolExecutor, as_completed
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {pool.submit(p2._download_one, cand, staging, args): cand for cand in batch}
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
                    # A previous failure that now downloads successfully is no longer a rejection.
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
    _mark_stage(cp, "acquire", detail={"downloaded": len(items), "rejections": len(rejections)})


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
    previous = _previous_records()
    existing_keys = {str(r.get("source_id")) + "/" + str(r.get("source_candidate_id")) for r in previous}
    used_asset_ids = {str(r.get("asset_id")) for r in previous if r.get("asset_id")}
    used_vehicle_ids = {str(r.get("vehicle_id")) for r in previous if r.get("vehicle_id")}
    used_filenames = {str(r.get("filename")) for r in previous if r.get("filename")}
    by_key = {str(c.get("source_id")) + "/" + str(c.get("source_candidate_id")): c
              for c in licensed.get("candidates") or [] if isinstance(c, dict)}
    done_keys = {str(r.get("source_id")) + "/" + str(r.get("source_candidate_id")) for r in records} | existing_keys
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
    print(f"Stage E convert/validate: {len(to_convert)} downloaded candidate(s) to convert and validate.")
    for start in range(0, len(to_convert), max(1, args.batch_size)):
        batch = to_convert[start:start + max(1, args.batch_size)]
        for item, cand in batch:
            key = str(item.get("candidate_key") or _key(cand))
            raw_path = Path(str(item.get("raw_path") or ""))
            if not raw_path.is_file():
                rejections.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                                   "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                                   "reason": "downloaded raw file is missing",
                                   "download_status": "downloaded_then_rejected", "validation_status": "rejected"})
                continue
            raw = raw_path.read_bytes()
            if base.sha256_bytes(raw) != str(item.get("sha256") or ""):
                rejections.append({"source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                                   "source_name": cand.get("source_name"), "download_url": cand.get("download_url"),
                                   "reason": "raw file SHA-256 changed after download",
                                   "download_status": "downloaded_then_rejected", "validation_status": "rejected"})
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
                                   "reason": f"conversion failed: {exc}",
                                   "download_status": "downloaded_then_rejected", "validation_status": "rejected"})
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
            record = p3.make_record(glb_bytes, glb, cand, glb_path, args.release_tag,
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
    previous = _previous_records()
    acquired = _load_stage(ACQUIRED_FILE, "convert")
    accepted, new_duplicates, _unused = eng.deduplicate_new_records(previous, acquired.get("records") or [])
    acquired["records"] = accepted
    acquired["duplicates"] = new_duplicates
    acquired["generated_on"] = now_iso()
    write_json(ACQUIRED_FILE, acquired)
    write_json(DUPLICATES_FILE, {"schema_version": "1.0", "generated_on": now_iso(),
                                   "count": len(new_duplicates), "duplicates": new_duplicates})
    _mark_stage(cp, "dedupe", detail={"accepted": len(accepted), "duplicates": len(new_duplicates)})
    print(f"Stage F deduplicate: {len(accepted)} new record(s) accepted; {len(new_duplicates)} duplicate(s) rejected.")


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
        return None, f"could not re-download source: {error or 'empty'}"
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


def _refresh_record(record: dict[str, Any], glb_bytes: bytes, glb: Any) -> None:
    metrics = base.bbox_metrics(getattr(glb, "bounds_min", None), getattr(glb, "bounds_max", None))
    checks = eng.strict_complete_checks(glb, metrics, len(glb_bytes))
    strict_all = eng.all_checks_true(checks)
    is_real = record.get("real_production_vehicle") is True
    grade = eng.quality_grade(glb, checks, strict_all)
    mechanical = p3.mechanical_completeness_for(glb, strict_all)
    xray = p3.x_ray_assessment_for(glb, strict_all, mechanical)
    primary = record.get("global_classification")
    if is_real:
        primary = "COMPLETE_REAL_VEHICLE" if strict_all else "PARTIAL_REAL_VEHICLE"
    tags = [str(primary)]
    if is_real and int(getattr(glb, "triangles", 0) or 0) <= v1.LOW_POLY_MAX_TRIANGLES:
        tags.append("LOW_POLY_REAL_VEHICLE")
    if record.get("source_id") in v1.GAME_READY_SOURCE_IDS:
        tags.append("GAME_READY_VEHICLE")
    record.update({
        "sha256": base.sha256_bytes(glb_bytes), "size_bytes": len(glb_bytes),
        "vertex_count": getattr(glb, "vertices", 0), "triangle_count": getattr(glb, "triangles", 0),
        "mesh_count": getattr(glb, "meshes", 0), "primitive_count": getattr(glb, "primitives", 0),
        "node_count": getattr(glb, "nodes", 0), "material_count": getattr(glb, "materials", 0),
        "texture_count": getattr(glb, "textures", 0), "image_count": getattr(glb, "images", 0),
        "texture_available": bool(getattr(glb, "textures", 0) > 0 or getattr(glb, "images", 0) > 0),
        "mesh_names_sample": (getattr(glb, "parts", []) or [])[:40],
        "part_groups_present": base.detect_parts(getattr(glb, "parts", []) or []),
        "glb_errors": getattr(glb, "errors", []), "glb_warnings": getattr(glb, "warnings", [])[:30],
        "bounding_box": metrics, "bounding_box_m": metrics["dimensions_m"],
        "strict_complete_checks": checks, "quality_grade": grade,
        "quality_class": p3.quality_class_for(glb, checks, strict_all, is_real),
        "mechanical_completeness": mechanical,
        "x_ray_score": xray["x_ray_score"], "x_ray_stage": xray["x_ray_stage"],
        "x_ray_status": xray["x_ray_status"], "x_ray_ready": False,
        "x_ray_mechanical_groups": xray["x_ray_mechanical_groups"],
        "exterior_completeness": ("complete_exterior" if is_real and strict_all else
                                   "partial_exterior" if is_real else "not_applicable_generic_or_concept"),
        "classification": primary, "global_classification": primary, "classifications": tags,
        "partial_reasons": [k for k, v in checks.items() if isinstance(v, bool) and not v] if is_real and not strict_all else [],
        "complete_validation": {
            "applicable": bool(is_real), "all_checks_passed": bool(strict_all and is_real), "checks": checks,
            "note": "Complete exterior validation only: body, wheels, exterior parts, textures/materials and render budget; mechanical completeness is tracked separately." if is_real
            else "Not a real production vehicle; strict Complete exterior validation is not applicable.",
        },
        "visual_quality": eng.visual_quality_summary(glb, checks, grade),
        "validation_status": "valid", "geometry_valid": True, "model_verified": True,
    })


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
        _refresh_record(record, glb_bytes, glb)
        records.append(record)
    payload = {"schema_version": "1.0", "generated_on": now_iso(), "records": records,
               "rejections": rejections,
               "counts": {"validated": len(records), "rejected": len(rejections),
                          "verified_bytes": sum(int(r.get("size_bytes") or 0) for r in records)}}
    write_json(VALIDATED_FILE, payload)
    _mark_stage(cp, "validate", detail=payload["counts"])
    print(f"Stage G validate: {len(records)} GLB(s) re-verified; {len(rejections)} rejection(s); {payload['counts']['verified_bytes']} bytes.")


def _stage_classify(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    validated = _load_stage(VALIDATED_FILE, "validate")
    base_manifest = _previous_manifest()
    base_records = [copy.deepcopy(r) for r in base_manifest.get("vehicles") or [] if isinstance(r, dict)]
    base_ids = {str(r.get("vehicle_id")) for r in base_records}
    previous_preserved = [r for r in base_records
                          if not (r.get("asset_origin") == p3.PHASE3_ORIGIN and r.get("release_tag") == args.release_tag)]
    phase3_existing = [r for r in base_records
                       if r.get("asset_origin") == p3.PHASE3_ORIGIN and r.get("release_tag") == args.release_tag]
    new_records: list[dict[str, Any]] = []
    seen_ids = {str(r.get("vehicle_id")) for r in base_records}
    seen_sha = {str(r.get("sha256")) for r in base_records if r.get("sha256")}
    seen_src = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in base_records}
    for raw in validated.get("records") or []:
        if not isinstance(raw, dict):
            continue
        rec = copy.deepcopy(raw)
        vid = str(rec.get("vehicle_id") or "")
        sha = str(rec.get("sha256") or "")
        src = (str(rec.get("source_id")), str(rec.get("source_candidate_id")))
        if vid in seen_ids or (sha and sha in seen_sha) or src in seen_src:
            # Idempotent rerun: an already-present record is preserved, not duplicated.
            existing = next((r for r in base_records if str(r.get("vehicle_id")) == vid
                             or (sha and str(r.get("sha256")) == sha)), None)
            if existing is None and vid:
                new_records.append(rec)
                seen_ids.add(vid)
                if sha:
                    seen_sha.add(sha)
                seen_src.add(src)
            continue
        is_real = rec.get("real_production_vehicle") is True
        if is_real:
            rec["license_group"] = eng.license_group_for(rec.get("license_id"), rec.get("licence"))
            if rec["license_group"] not in eng.STRICT_LICENSE_GROUPS:
                rec["license_group"] = "UNKNOWN_OR_UNVERIFIED"
            rec["strict_license_group"] = rec["license_group"]
            rec["availability_groups"] = eng.availability_groups_for(
                rec.get("licence"), rec.get("licence_info") if isinstance(rec.get("licence_info"), dict) else
                {"license_id": rec.get("license_id"), "commercial_use_allowed": rec.get("commercial_use_allowed"),
                 "attribution_required": rec.get("attribution_required"), "share_alike_required": rec.get("share_alike_required")})
        rec["x_ray_ready"] = False
        rec["asset_origin"] = p3.PHASE3_ORIGIN
        rec["phase"] = "phase3_completion"
        rec["publication_status"] = "acquired_release_asset"
        rec["license_group"] = rec.get("license_group") or eng.license_group_for(rec.get("license_id"), rec.get("licence"))
        rec["strict_license_group"] = rec["license_group"]
        new_records.append(rec)
        seen_ids.add(vid)
        if sha:
            seen_sha.add(sha)
        seen_src.add(src)
    all_records = previous_preserved + phase3_existing + new_records
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(), "records": all_records,
        "rejections": [r for r in validated.get("rejections") or [] if isinstance(r, dict)],
        "previous_count": len(previous_preserved), "existing_phase3_count": len(phase3_existing),
        "new_count": len(new_records),
        "counts": {"previous": len(previous_preserved), "existing_phase3": len(phase3_existing),
                   "new": len(new_records), "total": len(all_records)},
    }
    write_json(CLASSIFIED_FILE, payload)
    _mark_stage(cp, "classify", detail=payload["counts"])
    print(f"Stage H classify: {len(all_records)} total record(s); {len(new_records)} new Phase 3 record(s); {len(previous_preserved)} preserved.")


def _stage_index(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = _load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    index = p3.build_global_index_v3(records)
    write_json(INDEX_FILE, index)
    write_json(REPORTS / "global_vehicle_index.json", index)
    _mark_stage(cp, "index", detail=index["counts"])
    print(f"Stage I index: {len(records)} vehicle(s) indexed for Viewer/Garage; counts {json.dumps(index['counts'])[:400]}")


def _stage_release(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = _load_stage(CLASSIFIED_FILE, "classify")
    records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    phase3_records = [r for r in records
                      if r.get("asset_origin") == p3.PHASE3_ORIGIN and r.get("release_tag") == args.release_tag]

    def asset_entry(r: dict[str, Any]) -> dict[str, Any]:
        return {"asset_name": r.get("release_asset_name") or r.get("filename"),
                "vehicle_id": r.get("vehicle_id"), "sha256": r.get("sha256"),
                "size_bytes": r.get("size_bytes"), "asset_url": r.get("asset_url"),
                "source_id": r.get("source_id"), "release_tag": r.get("release_tag"),
                "filename": r.get("filename"), "asset_origin": r.get("asset_origin")}

    assets: list[dict[str, Any]] = []
    uploads: list[dict[str, Any]] = []
    for r in phase3_records:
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
        "note": "New Phase 3 versioned Release; previous releases are preserved and never overwritten.",
    }
    write_json(PHASE3_RELEASE_MANIFEST, manifest)
    write_json(REPORTS / "global_phase3_release_asset_manifest_v3.json", manifest)
    write_json(PHASE3_UPLOAD_FILES, {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "uploads": uploads, "count": len(uploads),
        "note": "Only Phase 3 records for the new release tag are listed. Previous real-vehicle-glb-v1, global-vehicle-glb-v1 and global-vehicle-glb-v2 releases are untouched.",
    })
    write_json(PHASE3_CHECKSUMS, {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "algorithm": "sha256", "count": len(assets),
        "checksums": {str(a.get("asset_name")): a.get("sha256") for a in assets if a.get("asset_name")},
    })
    _mark_stage(cp, "release", detail={"assets": len(assets), "uploads": len(uploads)})
    print(f"Stage J release: {len(assets)} Phase 3 asset(s) for {args.release_tag}; {len(uploads)} upload file(s).")


def _combine_by_key(old: list[dict[str, Any]], new: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    for item in list(old) + list(new):
        if not isinstance(item, dict):
            continue
        key = tuple(str(item.get(k) or "") for k in keys)
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _combine_source_health(base_entries: list[dict[str, Any]], phase3_entries: list[dict[str, Any]],
                            phase3_records: list[dict[str, Any]], phase3_rejections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    phase3_acquired: dict[str, int] = {}
    phase3_rejected: dict[str, int] = {}
    for r in phase3_records:
        sid = str(r.get("source_id") or "unknown")
        phase3_acquired[sid] = phase3_acquired.get(sid, 0) + 1
    for r in phase3_rejections:
        sid = str(r.get("source_id") or "unknown")
        phase3_rejected[sid] = phase3_rejected.get(sid, 0) + 1
    by_sid: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for entry in list(base_entries) + list(phase3_entries):
        if not isinstance(entry, dict):
            continue
        sid = str(entry.get("source_id") or entry.get("repo") or "unknown")
        if sid not in by_sid:
            by_sid[sid] = copy.deepcopy(entry)
            order.append(sid)
        else:
            # Keep the preserved entry fields, but refresh its error/health if the new run has evidence.
            for key in ("branch", "url", "kind", "health_status", "errors", "license_status",
                        "license_evidence", "candidates_found", "rate_limit_policy"):
                if key in entry and entry.get(key) not in (None, "", []):
                    by_sid[sid][key] = entry.get(key)
    out: list[dict[str, Any]] = []
    for sid in order:
        entry = by_sid[sid]
        entry.setdefault("treated_as_missing", False)
        entry["treated_as_missing"] = False
        if not entry.get("rate_limit_policy"):
            entry["rate_limit_policy"] = "bounded retries; 403 recorded as source health, never missing coverage"
        entry.setdefault("http_403_observed", "403" in str(entry.get("errors") or ""))
        base_acquired = int(entry.get("acquired_models") or 0) if sid not in phase3_acquired else int(entry.get("acquired_models") or 0)
        # For a Phase 3 source entry the acquired_models starts at 0; for a preserved source entry it already has its count.
        entry["acquired_models"] = max(base_acquired, phase3_acquired.get(sid, 0))
        if sid in phase3_rejected:
            entry["rejected"] = int(entry.get("rejected") or 0) + phase3_rejected[sid]
        out.append(entry)
    return out


def _assemble_manifest(*, base_manifest: dict[str, Any], records: list[dict[str, Any]],
                       catalog: list[dict[str, Any]], missing: list[dict[str, Any]],
                       catalog_meta: dict[str, Any], discovery: dict[str, Any],
                       source_health: list[dict[str, Any]], reconciliation: dict[str, Any],
                       generation_report: dict[str, Any], phase3_records: list[dict[str, Any]],
                       phase3_rejections: list[dict[str, Any]], phase3_duplicates: list[dict[str, Any]],
                       combined_rejections: list[dict[str, Any]], combined_duplicates: list[dict[str, Any]],
                       index: dict[str, Any], payload: dict[str, Any], release_url: str,
                       args: argparse.Namespace) -> dict[str, Any]:
    stats = payload.get("counts") or {}
    real = [r for r in records if r.get("real_production_vehicle") is True]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    phase2_records = [r for r in records if r.get("asset_origin") == "global_expansion_phase2"]
    phase2_real = [r for r in phase2_records if r.get("real_production_vehicle") is True]
    phase2_complete = [r for r in phase2_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    phase2_partial = [r for r in phase2_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    old_counts = base_manifest.get("counts") if isinstance(base_manifest.get("counts"), dict) else {}
    snapshot = load_json(SNAPSHOT_FILE) or {}
    snapshot_records = [r for r in snapshot.get("vehicles") or [] if isinstance(r, dict)] if isinstance(snapshot, dict) else []
    snap_real = [r for r in snapshot_records if r.get("real_production_vehicle") is True]
    snap_brands = {base.norm_text(r.get("brand")) for r in snap_real if r.get("brand")}
    snap_generations = {str(r.get("generation")) for r in snapshot_records if r.get("generation")}
    p2_new_brands = sorted({str(r.get("brand")) for r in phase2_real
                            if r.get("brand") and base.norm_text(r.get("brand")) not in snap_brands})
    p2_new_gens = sorted({str(r.get("generation")) for r in phase2_records
                          if r.get("generation") and str(r.get("generation")) not in snap_generations})
    by_license_group: dict[str, int] = {}
    by_license: dict[str, int] = {}
    by_availability: dict[str, int] = {}
    by_quality: dict[str, int] = {}
    by_quality_class: dict[str, int] = {}
    by_xray: dict[str, int] = {}
    by_class: dict[str, int] = {}
    by_brand: dict[str, int] = {}
    by_country: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_year: dict[str, int] = {}
    by_generation: dict[str, int] = {}
    source_models: dict[str, int] = {}
    verified_bytes = 0
    for r in records:
        g = str(r.get("license_group") or eng.license_group_for(r.get("license_id"), r.get("licence")))
        by_license_group[g] = by_license_group.get(g, 0) + 1
        lic = str(r.get("licence") or "UNKNOWN")
        by_license[lic] = by_license.get(lic, 0) + 1
        for ag in r.get("availability_groups") or []:
            by_availability[str(ag)] = by_availability.get(str(ag), 0) + 1
        by_quality[str(r.get("quality_grade") or "not_scored_legacy")] = by_quality.get(str(r.get("quality_grade") or "not_scored_legacy"), 0) + 1
        qc = r.get("quality_class") if r.get("quality_class") in {"A", "B", "C", "D"} else (
            "D" if r.get("real_production_vehicle") is not True else
            ("C" if r.get("global_classification") == "COMPLETE_REAL_VEHICLE" else "D"))
        by_quality_class[qc] = by_quality_class.get(qc, 0) + 1
        xs = str(r.get("x_ray_score") if r.get("x_ray_score") is not None else 0)
        by_xray[xs] = by_xray.get(xs, 0) + 1
        cls = str(r.get("global_classification") or "unknown")
        by_class[cls] = by_class.get(cls, 0) + 1
        sid = str(r.get("source_id") or "unknown")
        source_models[sid] = source_models.get(sid, 0) + 1
        verified_bytes += int(r.get("size_bytes") or 0)
        if r.get("real_production_vehicle") is True:
            brand = str(r.get("brand") or "unknown")
            by_brand[brand] = by_brand.get(brand, 0) + 1
            country = str(r.get("country") or "unknown")
            by_country[country] = by_country.get(country, 0) + 1
            cat = str(r.get("vehicle_category") or "unknown")
            by_category[cat] = by_category.get(cat, 0) + 1
            if r.get("year") is not None:
                by_year[str(r.get("year"))] = by_year.get(str(r.get("year")), 0) + 1
            if r.get("generation"):
                by_generation[str(r.get("generation"))] = by_generation.get(str(r.get("generation")), 0) + 1
    src_entries: list[dict[str, Any]] = []
    seen_src: set[str] = set()
    for entry in source_health:
        sid = str(entry.get("source_id") or "unknown")
        if sid in seen_src:
            continue
        seen_src.add(sid)
        src_entries.append({
            "source_id": sid, "url": entry.get("url"), "acquisition_used": bool(entry.get("acquired_models")),
            "license_evidence": entry.get("license_evidence"), "acquired_models": source_models.get(sid, int(entry.get("acquired_models") or 0)),
            "health_status": entry.get("health_status"),
        })
    for sid, count in sorted(source_models.items()):
        if sid not in seen_src:
            src_entries.append({"source_id": sid, "url": None, "acquisition_used": True,
                                "license_evidence": "record-level licence evidence", "acquired_models": count,
                                "health_status": "ok"})
    failed_downloads = sum(1 for r in combined_rejections if r.get("download_status") == "download_failed")
    phase3_failed_downloads = sum(1 for r in phase3_rejections if r.get("download_status") == "download_failed")
    counts = dict(old_counts)
    counts.update({
        "total_records": len(records),
        "preserved_existing_records": int(old_counts.get("preserved_existing_records") or 175),
        "new_acquired_records": sum(1 for r in records if r.get("release_tag") in ("global-vehicle-glb-v1", "global-vehicle-glb-v2", args.release_tag)),
        "new_acquired_this_run": len(phase3_records),
        "total_real_vehicle_models": len(real),
        "complete_real_vehicle_models": len(complete),
        "partial_real_vehicle_models": len(partial),
        "generic_vehicle_models": len(generic),
        "concept_vehicle_models": len(concept),
        "unique_manufacturers": len({base.norm_text(r.get("brand")) for r in real if r.get("brand")}),
        "unique_generations": len({r.get("generation") for r in records if r.get("generation")}),
        "unique_model_years": len({r.get("year") for r in records if r.get("year") is not None}),
        "commercially_usable_assets": by_license_group.get("COMMERCIAL_ALLOWED", 0),
        "non_commercial_assets": by_license_group.get("NON_COMMERCIAL_ONLY", 0),
        "unknown_license_assets": by_license_group.get("UNKNOWN_OR_UNVERIFIED", 0),
        "missing_vehicles": len(missing),
        "catalog_vehicles": len(catalog),
        "failed_downloads": failed_downloads,
        "broken_asset_urls": 0,
        "verified_glb_bytes": verified_bytes,
        "verified_glb_bytes_mb": round(verified_bytes / 1048576, 2),
        "valid_glb_files": len(records),
        "low_poly_real_vehicles": sum(1 for r in records if "LOW_POLY_REAL_VEHICLE" in (r.get("classifications") or [])),
        "game_ready_vehicles": sum(1 for r in records if "GAME_READY_VEHICLE" in (r.get("classifications") or [])),
        "duplicate_files": len(combined_duplicates),
        "x_ray_ready": sum(1 for r in records if r.get("x_ray_ready") is True),
        "real_with_glb": len(real),
        "complete_exterior_models": len(complete),
        "partial_models": len(partial),
        "commercially_permitted_assets": by_license_group.get("COMMERCIAL_ALLOWED", 0),
        "unknown_licence_assets": by_license_group.get("UNKNOWN_OR_UNVERIFIED", 0),
        "strict_reverified_complete_real": sum(1 for r in real if eng.all_checks_true(r.get("strict_complete_checks") or {})),
        # Phase 2 compatibility counts (validated by the Phase 2 tests/validator).
        "phase2_new_records": len(phase2_records),
        "phase2_new_real_vehicle_models": len(phase2_real),
        "phase2_new_complete_real_vehicle_models": len(phase2_complete),
        "phase2_new_partial_real_vehicle_models": len(phase2_partial),
        "phase2_new_generic_vehicle_models": sum(1 for r in phase2_records if r.get("global_classification") == "GENERIC_VEHICLE"),
        "phase2_new_concept_vehicle_models": sum(1 for r in phase2_records if r.get("global_classification") == "CONCEPT_VEHICLE"),
        "phase2_new_glb_bytes": sum(int(r.get("size_bytes") or 0) for r in phase2_records),
        "phase2_new_brands": len(p2_new_brands),
        "phase2_new_generations": len(p2_new_gens),
        "phase2_new_real_brands_list": p2_new_brands,
        "phase2_new_generations_list": p2_new_gens,
        "phase2_rejected": len(combined_rejections),
        "phase2_duplicates": len(combined_duplicates),
        "phase2_failed_downloads": failed_downloads,
        "phase2_commercial_allowed": sum(1 for r in phase2_records if str(r.get("license_group") or "") == "COMMERCIAL_ALLOWED"),
        "phase2_non_commercial_only": sum(1 for r in phase2_records if str(r.get("license_group") or "") == "NON_COMMERCIAL_ONLY"),
        "phase2_unknown_or_unverified": sum(1 for r in phase2_records if str(r.get("license_group") or "") == "UNKNOWN_OR_UNVERIFIED"),
        # Phase 3 counts and actual coverage evidence.
        "phase3_new_records": len(phase3_records),
        "phase3_new_real_vehicle_models": stats.get("phase3_new_real_vehicles", 0),
        "phase3_new_complete_real_vehicle_models": stats.get("phase3_new_complete_exterior_models", 0),
        "phase3_new_partial_real_vehicle_models": stats.get("phase3_new_partial_models", 0),
        "phase3_new_generic_vehicle_models": stats.get("phase3_new_generic_assets", 0),
        "phase3_new_concept_vehicle_models": stats.get("phase3_new_concept_assets", 0),
        "phase3_new_glb_bytes": sum(int(r.get("size_bytes") or 0) for r in phase3_records),
        "phase3_rejected": len(phase3_rejections),
        "phase3_failed_downloads": phase3_failed_downloads,
        "phase3_duplicates": len(phase3_duplicates),
        "phase3_new_brands": len(stats.get("phase3_new_brands") or []),
        "phase3_new_generations": len(stats.get("phase3_new_generations") or []),
        "phase3_new_real_brands_list": stats.get("phase3_new_brands") or [],
        "phase3_new_generations_list": stats.get("phase3_new_generations") or [],
        "phase3_commercial_allowed": stats.get("phase3_by_license_group", {}).get("COMMERCIAL_ALLOWED", 0),
        "phase3_non_commercial_only": stats.get("phase3_by_license_group", {}).get("NON_COMMERCIAL_ONLY", 0),
        "phase3_unknown_or_unverified": stats.get("phase3_by_license_group", {}).get("UNKNOWN_OR_UNVERIFIED", 0),
        "phase3_quality_class_A": stats.get("phase3_quality_class_counts", {}).get("A", 0),
        "phase3_quality_class_B": stats.get("phase3_quality_class_counts", {}).get("B", 0),
        "phase3_quality_class_C": stats.get("phase3_quality_class_counts", {}).get("C", 0),
        "phase3_quality_class_D": stats.get("phase3_quality_class_counts", {}).get("D", 0),
        "phase3_x_ray_ready": stats.get("x_ray_ready_actual", 0),
        "missing_generations": stats.get("missing_generations_count", 0),
        "catalog_entries_without_generation_metadata": stats.get("catalog_entries_without_generation_metadata", 0),
        "catalog_entries_without_year": stats.get("catalog_entries_without_year", 0),
    })
    catalog_block = {"entries": len(catalog), "covered": len(catalog) - len(missing), "missing": len(missing), **catalog_meta}
    manifest = copy.deepcopy(base_manifest)
    manifest.update({
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase3.py",
        "generated_on": now_iso(), "evidence_date": now_iso()[:10],
        "title": "Global Vehicle GLB Acquisition — Phase 3 autonomous completion",
        "phase": "phase3_completion",
        "release_tag": args.release_tag, "release_url": release_url,
        "previous_release_tags": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2"],
        "counts": counts,
        "by_brand": dict(sorted(by_brand.items())),
        "by_country": dict(sorted(by_country.items())),
        "by_category": dict(sorted(by_category.items())),
        "by_classification": dict(sorted(by_class.items())),
        "by_license": dict(sorted(by_license.items())),
        "by_availability_group": dict(sorted(by_availability.items())),
        "by_license_group": dict(sorted(by_license_group.items())),
        "by_quality_grade": dict(sorted(by_quality.items())),
        "by_quality_class": dict(sorted(by_quality_class.items())),
        "by_x_ray_score": dict(sorted(by_xray.items())),
        "by_year": dict(sorted(by_year.items())),
        "by_generation": dict(sorted(by_generation.items())),
        "sources": src_entries,
        "source_discovery": discovery.get("meta", {}),
        "source_status": discovery.get("sources", []),
        "source_meta": discovery.get("meta", {}).get("source_errors", []),
        "source_health": source_health,
        "vehicles": [{k: v for k, v in r.items() if not str(k).startswith("_")} for r in records],
        "rejected": combined_rejections,
        "duplicates": combined_duplicates,
        "catalog": catalog_block,
        "reconciliation": reconciliation,
        "generation_report": generation_report,
        "phase3_report": PHASE3_REPORT_JSON.as_posix(),
        "phase3_report_json": PHASE3_REPORT_JSON.as_posix(),
        "phase3_ci_status": args.ci_status,
        "phase3_ci_run_url": args.ci_run_url,
        "phase3_commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase3_phase_complete": bool(args.ci_status == "passed"),
        "remaining_gaps": payload.get("remaining_limitations") or [],
        "milestone_status": "phase3_evidence_recorded" if args.ci_status != "passed" else "phase3_ci_validated_with_documented_gaps",
    })
    deliverables = dict(manifest.get("deliverables") or {})
    deliverables.update({
        "final_completion_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_AUTOMOTIVE_FINAL_COMPLETION_REPORT.md",
        "real_vehicle_coverage_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/REAL_VEHICLE_COVERAGE_REPORT.md",
        "missing_vehicle_generations_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/MISSING_VEHICLE_GENERATIONS_REPORT.md",
        "source_discovery_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/SOURCE_DISCOVERY_REPORT.md",
        "acquisition_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/ACQUISITION_REPORT.md",
        "glb_quality_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLB_QUALITY_REPORT.md",
        "licence_classification_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/LICENCE_CLASSIFICATION_REPORT.md",
        "x_ray_readiness_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/X_RAY_READINESS_REPORT.md",
        "viewer_garage_validation_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/VIEWER_GARAGE_VALIDATION_REPORT.md",
        "blocked_assets_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/BLOCKED_ASSETS_REPORT.md",
        "phase3_report_json": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase3_report.json",
        "phase3_release_manifest": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase3_release_asset_manifest.json",
        "phase3_release_upload_files": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase3_release_upload_files.json",
        "phase3_release_checksums": "GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase3_release_checksums.json",
        "phase0_reconciliation": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_phase0_reconciliation.json",
    })
    manifest["deliverables"] = deliverables
    return manifest


def _stage_report(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    classified = _load_stage(CLASSIFIED_FILE, "classify")
    all_records = [r for r in classified.get("records") or [] if isinstance(r, dict)]
    base_manifest = _previous_manifest()
    base_records = [r for r in base_manifest.get("vehicles") or [] if isinstance(r, dict)]
    base_ids = {str(r.get("vehicle_id")) for r in base_records}
    phase3_records = [r for r in all_records
                      if r.get("asset_origin") == p3.PHASE3_ORIGIN and r.get("release_tag") == args.release_tag]
    previous_records = [r for r in all_records if str(r.get("vehicle_id")) not in {str(x.get("vehicle_id")) for x in phase3_records}]
    known = v1.make_index()
    catalog, catalog_meta = eng.build_catalog_phase2(known, CATALOG_CACHE)
    _covered, missing = v1.match_catalog_to_assets(catalog, all_records)
    discovery = load_json(DISCOVERY_FILE) or {}
    if not isinstance(discovery, dict):
        discovery = {}
    base_rejected = [r for r in base_manifest.get("rejected") or [] if isinstance(r, dict)]
    base_duplicates = [r for r in base_manifest.get("duplicates") or [] if isinstance(r, dict)]
    phase3_rejections = [r for r in classified.get("rejections") or [] if isinstance(r, dict)]
    duplicates_doc = load_json(DUPLICATES_FILE) or {}
    phase3_duplicates = [d for d in (duplicates_doc.get("duplicates") or []) if isinstance(d, dict)] \
        if isinstance(duplicates_doc, dict) else []
    combined_rejections = _combine_by_key(base_rejected, phase3_rejections,
                                          ("source_id", "source_candidate_id", "reason"))
    combined_duplicates = _combine_by_key(base_duplicates, phase3_duplicates,
                                          ("source_id", "source_candidate_id", "duplicate_of"))
    base_source_health = [s for s in base_manifest.get("source_health") or [] if isinstance(s, dict)]
    phase3_source_health = [s for s in discovery.get("sources") or [] if isinstance(s, dict)]
    source_health = _combine_source_health(base_source_health, phase3_source_health,
                                            phase3_records, phase3_rejections)
    index = p3.build_global_index_v3(all_records)
    write_json(INDEX_FILE, index)
    write_json(REPORTS / "global_vehicle_index.json", index)
    reconciliation = p3.build_reconciliation(
        {"vehicles": all_records, "counts": base_manifest.get("counts") or {}},
        catalog, missing, base_manifest.get("counts") or {})
    reconciliation["status"] = "full_reconciliation_published"
    write_json(RECON_FILE, reconciliation)
    generation_report = p3.generation_gaps(all_records, catalog, missing)
    release_url = "https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)
    payload = p3r.write_initial_reports(
        args=args, records=all_records, phase3_records=phase3_records,
        previous_records=previous_records, catalog=catalog, missing=missing,
        rejections=combined_rejections, duplicates=combined_duplicates,
        phase3_rejections=phase3_rejections, phase3_duplicates=phase3_duplicates,
        discovery=discovery, catalog_meta=catalog_meta, source_health=source_health,
        generation_report=generation_report, index=index, reconciliation=reconciliation,
        release_url=release_url)
    manifest = _assemble_manifest(
        base_manifest=base_manifest, records=all_records, catalog=catalog, missing=missing,
        catalog_meta=catalog_meta, discovery=discovery, source_health=source_health,
        reconciliation=reconciliation, generation_report=generation_report,
        phase3_records=phase3_records, phase3_rejections=phase3_rejections,
        phase3_duplicates=phase3_duplicates, combined_rejections=combined_rejections,
        combined_duplicates=combined_duplicates, index=index, payload=payload,
        release_url=release_url, args=args)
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
        "source_discovery": {
            **(discovery.get("meta") or {}),
            "github_search_queries": queries,
        },
        "catalog_build": catalog_meta,
        "candidate_notes": p2._candidate_notes(all_records, discovery),
        "source_health": source_health,
    })
    write_json(MANIFESTS / "global_license_registry.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "strict_groups": list(eng.STRICT_LICENSE_GROUPS),
        "by_license_group": manifest["by_license_group"],
        "by_license": manifest["by_license"],
        "by_licence_class": {
            "commercial_permitted": manifest["by_license_group"].get("COMMERCIAL_ALLOWED", 0),
            "non_commercial_only": manifest["by_license_group"].get("NON_COMMERCIAL_ONLY", 0),
            "unknown_or_unverified": manifest["by_license_group"].get("UNKNOWN_OR_UNVERIFIED", 0),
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
    write_json(MANIFESTS / "global_duplicate_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(combined_duplicates), "duplicates": combined_duplicates,
        "rejected_count": len(combined_rejections),
        "rejected_by_reason": p2._rejection_reasons(combined_rejections),
    })
    write_json(REPORTS / "global_duplicate_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "duplicate_count": len(combined_duplicates), "duplicates": combined_duplicates,
        "rejected_count": len(combined_rejections),
        "rejected_by_reason": p2._rejection_reasons(combined_rejections),
    })
    write_json(MANIFESTS / "global_source_health.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
    })
    write_json(REPORTS / "global_source_health_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "entries": source_health, "catalog_build": catalog_meta,
        "http_403_policy": "HTTP 403 is source health evidence, never missing coverage.",
    })
    payload.update({
        "release_url": release_url, "phase3_ci_status": args.ci_status,
        "phase3_ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase3_phase_complete": bool(args.ci_status == "passed"),
        "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    write_json(PHASE3_REPORT_JSON, payload)
    write_json(REPORTS / "global_phase3_run.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "release_url": release_url, "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": args.commit_sha or os.environ.get("GITHUB_SHA", ""),
        "phase_complete": bool(args.ci_status == "passed"),
        "counts": payload.get("counts") or {},
        "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    registry_path = TOOLS / "source_registry.json"
    registry = load_json(registry_path)
    if isinstance(registry, dict):
        registry["phase3_registry"] = {
            "generated_on": manifest["generated_on"], "release_tag": args.release_tag,
            "release_url": release_url, "sources": source_health,
            "blocked_sources": p3.BLOCKED_SOURCES,
            "licence_classes": ["commercial_permitted", "non_commercial_only", "unknown_or_unverified"],
            "quality_classes": ["A", "B", "C", "D"],
            "x_ray_scores": "0-5 readiness score; x_ray_ready remains false until separated assembly is rig-verified",
            "reconciliation": RECON_FILE.as_posix(),
            "reports": [f"GLOBAL_VEHICLE_ASSETS/REPORTS/{name}" for name in p3r.REPORT_FILES],
            "notes": "Phase 3 adds autonomous discovery, actual acquisition, quality/licence/X-Ray classification and documented blocked sources. Unknown licensing is never assumed permitted.",
        }
        write_json(registry_path, registry)
    _mark_stage(cp, "report", detail={"records": len(all_records),
                                       "phase3_records": len(phase3_records),
                                       "missing": len(missing)})
    print(f"Stage K report: {len(all_records)} record(s); {len(phase3_records)} Phase 3; catalog {len(catalog)}; missing {len(missing)}.")


def _stage_finalize(args: argparse.Namespace, cp: dict[str, Any]) -> None:
    payload = load_json(PHASE3_REPORT_JSON)
    if not isinstance(payload, dict):
        raise SystemExit(f"Phase 3 report JSON missing: {PHASE3_REPORT_JSON}")
    release_url = str(payload.get("release_url") or ("https://github.com/" + base.OWN_REPO + "/releases/tag/" + urllib.parse.quote(args.release_tag)))
    commit_sha = args.commit_sha or os.environ.get("GITHUB_SHA", "")
    p3r.finalize_reports(payload, release_url=release_url, ci_status=args.ci_status,
                          ci_run_url=args.ci_run_url, commit_sha=commit_sha)
    payload.update({"ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
                    "commit_sha": commit_sha, "release_url": release_url,
                    "phase_complete": bool(args.ci_status == "passed"),
                    "coverage_complete": False})
    write_json(PHASE3_REPORT_JSON, payload)
    manifest = _previous_manifest()
    manifest.update({"phase3_ci_status": args.ci_status, "phase3_ci_run_url": args.ci_run_url,
                      "phase3_commit_sha": commit_sha, "phase3_phase_complete": bool(args.ci_status == "passed"),
                      "validation_status": "passed" if args.ci_status == "passed" else manifest.get("validation_status"),
                      "ci_status": args.ci_status,
                      "milestone_status": "phase3_ci_validated_with_documented_gaps" if args.ci_status == "passed" else manifest.get("milestone_status")})
    write_json(MANIFEST_FILE, manifest)
    write_json(REPORTS / "global_vehicle_manifest.json", manifest)
    write_json(REPORTS / "global_phase3_run.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "release_url": release_url, "ci_status": args.ci_status, "ci_run_url": args.ci_run_url,
        "commit_sha": commit_sha, "phase_complete": bool(args.ci_status == "passed"),
        "counts": payload.get("counts") or {},
        "remaining_gaps": payload.get("remaining_limitations") or [],
    })
    _mark_stage(cp, "finalize", status="completed",
                detail={"phase_complete": bool(args.ci_status == "passed"), "ci_status": args.ci_status})
    print(f"Stage finalize: ci_status={args.ci_status}; phase_complete={bool(args.ci_status == 'passed')}; commit={commit_sha[:12]}")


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
    parser.add_argument("--release-tag", default=p3.DEFAULT_RELEASE_TAG)
    parser.add_argument("--stage", default="all",
                        help="'all' or one/more stages joined by commas: " + ", ".join(STAGE_ORDER))
    parser.add_argument("--resume", action="store_true",
                        help="Skip stages already marked completed in the checkpoint.")
    parser.add_argument("--force-stage", action="store_true",
                        help="Run stages even when the checkpoint says completed (overrides --resume).")
    parser.add_argument("--staging-dir", default="/tmp/global_vehicle_phase3_staging")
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
        cp = {"schema_version": "1.0", "release_tag": args.release_tag, "stages": {}, "processed": {}, "failed": {}}
        _checkpoint_save(cp)
    print(f"Phase 3 pipeline: release_tag={args.release_tag}; stages={','.join(stages)}; staging={args.staging_dir}")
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
